"""Step 3: WebSocket audio echo.

The browser sends binary frames of 16 kHz, 16-bit mono PCM and gets the same
bytes back. This proves the browser <-> backend audio path before Gemini is
connected. Text frames are answered with a JSON error so mistakes are visible.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()

MAX_FRAME_BYTES = 64 * 1024  # ~2s of 16 kHz PCM16; browsers send far smaller


@router.websocket("/ws/voice")
async def voice_echo(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                return
            data = message.get("bytes")
            if data is None:
                await websocket.send_json(
                    {"type": "error", "message": "Send audio as binary frames."}
                )
                continue
            if len(data) > MAX_FRAME_BYTES:
                await websocket.send_json(
                    {"type": "error", "message": "Audio frame too large."}
                )
                continue
            await websocket.send_bytes(data)
    except WebSocketDisconnect:
        return
