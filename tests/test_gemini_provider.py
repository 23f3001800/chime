import asyncio

import pytest
from google.genai import types

from backend.app.providers import gemini
from backend.app.providers.gemini import create_client
from backend.app.voice.events import AgentAudio, Interrupted, Transcript, TurnComplete


def test_create_client_requires_gemini_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        create_client()


def test_create_live_client_uses_v1alpha(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    client = gemini.create_live_client()
    assert client._api_client._http_options.api_version == "v1alpha"


class _FakeSession:
    def __init__(self, messages):
        self._messages = messages
        self.sent = []

    async def send_client_content(self, **kwargs):
        self.sent.append(kwargs)

    async def receive(self):
        for message in self._messages:
            yield message


class _FakeConnect:
    def __init__(self, session):
        self.session = session
        self.model = None

    def __call__(self, *, model, config):
        self.model = model
        return self

    async def __aenter__(self):
        return self.session

    async def __aexit__(self, *exc):
        return False


def _audio_message(data: bytes) -> types.LiveServerMessage:
    part = types.Part(inline_data=types.Blob(data=data, mime_type="audio/pcm"))
    return types.LiveServerMessage(
        server_content=types.LiveServerContent(
            model_turn=types.Content(role="model", parts=[part])
        )
    )


def test_speak_reply_yields_audio_until_turn_complete(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    done = types.LiveServerMessage(
        server_content=types.LiveServerContent(turn_complete=True)
    )
    session = _FakeSession(
        [_audio_message(b"ab"), _audio_message(b"cd"), done, _audio_message(b"zz")]
    )
    connect = _FakeConnect(session)
    client = gemini.create_live_client()
    monkeypatch.setattr(client.aio.live, "connect", connect)
    monkeypatch.setattr(gemini, "create_live_client", lambda: client)

    async def collect():
        return [chunk async for chunk in gemini.speak_reply("hi", model="m")]

    assert asyncio.run(collect()) == [b"ab", b"cd"]
    assert connect.model == "m"
    assert session.sent[0]["turn_complete"] is True


def _content_message(**content) -> types.LiveServerMessage:
    return types.LiveServerMessage(server_content=types.LiveServerContent(**content))


def test_events_from_message_maps_gemini_content_to_chime_events():
    message = _content_message(
        input_transcription=types.Transcription(text="hi there"),
        output_transcription=types.Transcription(text="Hello"),
        model_turn=types.Content(
            role="model",
            parts=[
                types.Part(inline_data=types.Blob(data=b"pcm", mime_type="audio/pcm"))
            ],
        ),
        interrupted=True,
        turn_complete=True,
    )
    assert gemini.events_from_message(message) == [
        Transcript("user", "hi there"),
        Transcript("agent", "Hello"),
        AgentAudio(b"pcm"),
        Interrupted(),
        TurnComplete(),
    ]


def test_events_from_message_ignores_non_content_messages():
    assert gemini.events_from_message(types.LiveServerMessage()) == []


class _MultiTurnSession:
    """receive() ends after each turn, like the real SDK; then closes."""

    def __init__(self, turns):
        self.turns = list(turns)
        self.sent = []

    async def receive(self):
        if self.turns:
            for message in self.turns.pop(0):
                yield message

    async def send_realtime_input(self, **kwargs):
        self.sent.append(kwargs)


def test_live_session_keeps_receiving_across_turns_until_closed():
    done = _content_message(turn_complete=True)
    raw = _MultiTurnSession(
        [[_audio_message(b"a"), done], [_audio_message(b"b"), done]]
    )
    session = gemini.GeminiLiveSession(raw)

    async def collect():
        return [event async for event in session.events()]

    assert asyncio.run(collect()) == [
        AgentAudio(b"a"),
        TurnComplete(),
        AgentAudio(b"b"),
        TurnComplete(),
    ]


def test_live_session_sends_audio_with_16k_mime_type():
    raw = _MultiTurnSession([])
    asyncio.run(gemini.GeminiLiveSession(raw).send_audio(b"\x00\x00"))
    blob = raw.sent[0]["audio"]
    assert blob.data == b"\x00\x00"
    assert blob.mime_type == "audio/pcm;rate=16000"
