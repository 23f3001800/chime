from fastapi.testclient import TestClient

from backend.app.api.voice import MAX_FRAME_BYTES
from backend.app.main import app


def test_voice_ws_echoes_binary_audio():
    chunk = bytes(range(256)) * 4
    with TestClient(app).websocket_connect("/ws/voice") as ws:
        ws.send_bytes(chunk)
        assert ws.receive_bytes() == chunk


def test_voice_ws_rejects_text_frames():
    with TestClient(app).websocket_connect("/ws/voice") as ws:
        ws.send_text("hello")
        assert ws.receive_json()["type"] == "error"


def test_voice_ws_rejects_oversized_frames():
    with TestClient(app).websocket_connect("/ws/voice") as ws:
        ws.send_bytes(b"\x00" * (MAX_FRAME_BYTES + 1))
        assert ws.receive_json()["message"] == "Audio frame too large."
