import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str | None


def get_settings() -> Settings:
    return Settings(gemini_api_key=os.getenv("GEMINI_API_KEY"))
