"""Gemini-specific client setup for the first voice experiment."""

from google import genai

from backend.app.config import get_settings


def create_client() -> genai.Client:
    api_key = get_settings().gemini_api_key
    if not api_key:
        raise RuntimeError("Set GEMINI_API_KEY before creating the Gemini client.")
    return genai.Client(api_key=api_key)
