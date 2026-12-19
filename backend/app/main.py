from fastapi import FastAPI

from backend.app.api.health import router as health_router
from backend.app.api.livekit_token import router as call_router
from backend.app.api.voice import router as voice_router

app = FastAPI(title="Chime voice-agent experiment")
app.include_router(health_router)
app.include_router(call_router)
app.include_router(voice_router)
