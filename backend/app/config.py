import os
from dataclasses import dataclass

DEFAULT_GEMINI_LIVE_MODEL = "gemini-live-1"


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str | None
    gemini_live_model: str = DEFAULT_GEMINI_LIVE_MODEL


def get_settings() -> Settings:
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY"),
        gemini_live_model=os.getenv("GEMINI_LIVE_MODEL", DEFAULT_GEMINI_LIVE_MODEL),
    )
