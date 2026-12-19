"""Gemini-specific client setup for the first voice experiment."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from google import genai
from google.genai import types

from backend.app.config import get_settings
from backend.app.voice.events import (
    AgentAudio,
    Interrupted,
    Transcript,
    TurnComplete,
    VoiceEvent,
)

# Live API audio formats: raw 16-bit little-endian mono PCM.
LIVE_INPUT_SAMPLE_RATE = 16_000
LIVE_OUTPUT_SAMPLE_RATE = 24_000

# The Live WebSocket endpoint is only served under v1alpha; v1 returns HTTP 404.
LIVE_API_VERSION = "v1alpha"


def create_client() -> genai.Client:
    api_key = get_settings().gemini_api_key
    if not api_key:
        raise RuntimeError("Set GEMINI_API_KEY before creating the Gemini client.")
    return genai.Client(api_key=api_key)


def create_live_client() -> genai.Client:
    api_key = get_settings().gemini_api_key
    if not api_key:
        raise RuntimeError("Set GEMINI_API_KEY before creating the Gemini client.")
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(api_version=LIVE_API_VERSION),
    )


async def speak_reply(prompt: str, model: str | None = None) -> AsyncIterator[bytes]:
    """Send one text turn to a Live session and yield the spoken reply as PCM.

    Chunks are 24 kHz, 16-bit, mono PCM. The iterator ends when Gemini marks
    the turn complete.
    """
    client = create_live_client()
    config = types.LiveConnectConfig(response_modalities=[types.Modality.AUDIO])
    model = model or get_settings().gemini_live_model

    async with client.aio.live.connect(model=model, config=config) as session:
        await session.send_client_content(
            turns=types.Content(role="user", parts=[types.Part(text=prompt)]),
            turn_complete=True,
        )
        async for message in session.receive():
            content = message.server_content
            if content and content.model_turn:
                for part in content.model_turn.parts or []:
                    if part.inline_data and part.inline_data.data:
                        yield part.inline_data.data
            if content and content.turn_complete:
                return


SYSTEM_INSTRUCTION = """\
You are Chime, a friendly voice assistant taking part in a small group \
conversation of up to four people, in English. Speak naturally and keep each \
reply short: one to three sentences, unless someone asks for more detail. \
Help the group move forward: answer questions, summarise when asked, and \
invite quieter people in. Do not use markdown, lists or emoji; everything you \
say is spoken aloud."""


def live_connect_config() -> types.LiveConnectConfig:
    return types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        system_instruction=SYSTEM_INSTRUCTION,
        # Ask Gemini to caption both sides, so the UI can show what was heard.
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
    )


def events_from_message(message: types.LiveServerMessage) -> list[VoiceEvent]:
    """Translate one Gemini Live message into Chime's provider-neutral events."""
    content = message.server_content
    if content is None:
        return []

    events: list[VoiceEvent] = []
    if content.input_transcription and content.input_transcription.text:
        events.append(Transcript("user", content.input_transcription.text))
    if content.output_transcription and content.output_transcription.text:
        events.append(Transcript("agent", content.output_transcription.text))
    if content.model_turn:
        for part in content.model_turn.parts or []:
            if part.inline_data and part.inline_data.data:
                events.append(AgentAudio(part.inline_data.data))
    if content.interrupted:
        events.append(Interrupted())
    if content.turn_complete:
        events.append(TurnComplete())
    return events


class GeminiLiveSession:
    """A running Gemini Live conversation, seen through Chime's own types."""

    def __init__(self, session) -> None:
        self._session = session

    async def send_audio(self, pcm: bytes) -> None:
        """Stream 16 kHz PCM16 mic audio; Gemini's voice detection finds turns."""
        await self._session.send_realtime_input(
            audio=types.Blob(
                data=pcm, mime_type=f"audio/pcm;rate={LIVE_INPUT_SAMPLE_RATE}"
            )
        )

    async def events(self) -> AsyncIterator[VoiceEvent]:
        """Yield events for every turn until Gemini closes the connection."""
        while True:
            received_any = False
            # The SDK's receive() stops after each turn, so keep re-entering it.
            async for message in self._session.receive():
                received_any = True
                for event in events_from_message(message):
                    yield event
            if not received_any:
                return  # connection closed


@asynccontextmanager
async def open_live_session(model: str | None = None):
    """Open a Gemini Live session for a streaming voice conversation."""
    client = create_live_client()
    model = model or get_settings().gemini_live_model
    async with client.aio.live.connect(
        model=model, config=live_connect_config()
    ) as session:
        yield GeminiLiveSession(session)
