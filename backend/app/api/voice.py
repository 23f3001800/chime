"""Browser voice WebSockets.

/ws/voice  Step 5: bridges the browser to a Gemini Live session.
           Browser -> server: binary frames of 16 kHz, 16-bit mono PCM (mic).
           Server -> browser: binary frames of 24 kHz PCM16 (agent voice) and
           JSON text frames: ready | transcript | interrupted | turn_complete
           | error.
/ws/echo   Step 3/4: sends each binary frame straight back. Kept for testing
           the browser audio path without Gemini.
"""

import logging

import anyio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.app.providers import gemini
from backend.app.voice.events import AgentAudio, Interrupted, Transcript, TurnComplete

logger = logging.getLogger(__name__)
router = APIRouter()

MAX_FRAME_BYTES = 64 * 1024  # ~2s of 16 kHz PCM16; browsers send far smaller

# Indirection so tests can swap in a fake provider session.
open_live_session = gemini.open_live_session


async def _next_audio_frame(websocket: WebSocket) -> bytes | None:
    """Return the next valid audio frame, or None when the browser disconnects."""
    while True:
        message = await websocket.receive()
        if message["type"] == "websocket.disconnect":
            return None
        data = message.get("bytes")
        if data is None:
            await websocket.send_json(
                {"type": "error", "message": "Send audio as binary frames."}
            )
        elif len(data) > MAX_FRAME_BYTES:
            await websocket.send_json(
                {"type": "error", "message": "Audio frame too large."}
            )
        else:
            return data


@router.websocket("/ws/echo")
async def voice_echo(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        while (data := await _next_audio_frame(websocket)) is not None:
            await websocket.send_bytes(data)
    except WebSocketDisconnect:
        return


async def _browser_to_agent(websocket: WebSocket, session) -> None:
    while (pcm := await _next_audio_frame(websocket)) is not None:
        await session.send_audio(pcm)


async def _agent_to_browser(websocket: WebSocket, session) -> None:
    async for event in session.events():
        match event:
            case AgentAudio(pcm):
                await websocket.send_bytes(pcm)
            case Transcript(role, text):
                await websocket.send_json(
                    {"type": "transcript", "role": role, "text": text}
                )
            case Interrupted():
                await websocket.send_json({"type": "interrupted"})
            case TurnComplete():
                await websocket.send_json({"type": "turn_complete"})
    await websocket.send_json(
        {"type": "error", "message": "The voice agent ended the session."}
    )


@router.websocket("/ws/voice")
async def voice_agent(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        async with open_live_session() as session:
            await websocket.send_json({"type": "ready"})
            # Run both directions at once in one task group (structured
            # concurrency): when either side ends (browser left, agent
            # closed), cancel the other; if this handler is cancelled, both
            # children are cancelled with it. Nothing can be left running.
            async with anyio.create_task_group() as group:

                async def run_until_done(direction) -> None:
                    try:
                        await direction(websocket, session)
                    except WebSocketDisconnect:
                        pass  # the browser left: a normal end of call
                    group.cancel_scope.cancel()

                group.start_soon(run_until_done, _browser_to_agent)
                group.start_soon(run_until_done, _agent_to_browser)
    except WebSocketDisconnect:
        return
    except Exception:
        logger.exception("Voice session failed")
        try:
            await websocket.send_json(
                {"type": "error", "message": "Could not reach the voice agent."}
            )
            await websocket.close(code=1011)
        except (RuntimeError, WebSocketDisconnect):
            logger.debug("Browser left before the error could be sent")
