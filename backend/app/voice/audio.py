"""Audio capture and format handling."""

import wave
from pathlib import Path

PCM16_SAMPLE_WIDTH = 2  # bytes per sample


def write_wav(
    path: str | Path, pcm: bytes, sample_rate: int, channels: int = 1
) -> None:
    """Wrap raw 16-bit PCM in a WAV header so ordinary players can open it."""
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(PCM16_SAMPLE_WIDTH)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm)


def pcm_duration_seconds(pcm: bytes, sample_rate: int, channels: int = 1) -> float:
    return len(pcm) / (PCM16_SAMPLE_WIDTH * channels * sample_rate)
