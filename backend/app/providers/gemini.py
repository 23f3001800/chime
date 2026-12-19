"""Gemini-specific client setup for the first voice experiment."""

from collections.abc import AsyncIterator

from google import genai
from google.genai import types

from backend.app.config import get_settings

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
