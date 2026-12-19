import asyncio
from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient

from backend.app.api import voice
from backend.app.api.voice import MAX_FRAME_BYTES
from backend.app.main import app
from backend.app.voice.events import AgentAudio, Interrupted, Transcript, TurnComplete

# --- /ws/echo -------------------------------------------------------------


def test_echo_ws_echoes_binary_audio():
    chunk = bytes(range(256)) * 4
    with TestClient(app).websocket_connect("/ws/echo") as ws:
        ws.send_bytes(chunk)
        assert ws.receive_bytes() == chunk


def test_echo_ws_rejects_text_frames():
    with TestClient(app).websocket_connect("/ws/echo") as ws:
        ws.send_text("hello")
        assert ws.receive_json()["type"] == "error"


def test_echo_ws_rejects_oversized_frames():
    with TestClient(app).websocket_connect("/ws/echo") as ws:
        ws.send_bytes(b"\x00" * (MAX_FRAME_BYTES + 1))
        assert ws.receive_json()["message"] == "Audio frame too large."


# --- /ws/voice with a fake provider ----------------------------------------


class FakeLiveSession:
    """Plays scripted events, then reports each audio frame it receives."""

    def __init__(self, scripted):
        self.scripted = scripted
        self.audio = []
        self.queue = asyncio.Queue()

    async def send_audio(self, pcm):
        self.audio.append(pcm)
        await self.queue.put(Transcript("user", f"got {len(pcm)} bytes"))

    async def events(self):
        for event in self.scripted:
            yield event
        while True:
            yield await self.queue.get()


@pytest.fixture
def fake_sessions(monkeypatch):
    sessions = []

    def install(scripted=()):
        @asynccontextmanager
        async def fake_open():
            session = FakeLiveSession(list(scripted))
            sessions.append(session)
            yield session

        monkeypatch.setattr(voice, "open_live_session", fake_open)
        return sessions

    return install


def test_voice_ws_relays_agent_events_to_browser(fake_sessions):
    fake_sessions(
        [
            Transcript("agent", "Hello"),
            AgentAudio(b"\x01\x02"),
            Interrupted(),
            TurnComplete(),
        ]
    )
    with TestClient(app).websocket_connect("/ws/voice") as ws:
        assert ws.receive_json() == {"type": "ready"}
        assert ws.receive_json() == {
            "type": "transcript",
            "role": "agent",
            "text": "Hello",
        }
        assert ws.receive_bytes() == b"\x01\x02"
        assert ws.receive_json() == {"type": "interrupted"}
        assert ws.receive_json() == {"type": "turn_complete"}


def test_voice_ws_forwards_mic_audio_to_agent(fake_sessions):
    sessions = fake_sessions()
    with TestClient(app).websocket_connect("/ws/voice") as ws:
        assert ws.receive_json()["type"] == "ready"
        ws.send_bytes(b"\x00" * 3200)
        assert ws.receive_json()["text"] == "got 3200 bytes"
    assert sessions[0].audio == [b"\x00" * 3200]


def test_voice_ws_rejects_text_frames_without_ending_session(fake_sessions):
    fake_sessions()
    with TestClient(app).websocket_connect("/ws/voice") as ws:
        ws.receive_json()  # ready
        ws.send_text("hi")
        assert ws.receive_json()["type"] == "error"
        ws.send_bytes(b"\x00\x00")
        assert ws.receive_json()["text"] == "got 2 bytes"


def test_voice_ws_reports_provider_failure(monkeypatch):
    @asynccontextmanager
    async def failing_open():
        raise RuntimeError("bad key")
        yield  # pragma: no cover

    monkeypatch.setattr(voice, "open_live_session", failing_open)
    with TestClient(app).websocket_connect("/ws/voice") as ws:
        assert ws.receive_json() == {
            "type": "error",
            "message": "Could not reach the voice agent.",
        }
