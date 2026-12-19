"""Step 2: ask Gemini Live a question in text and save the spoken reply.

Run:
    uv run --env-file .env python -m scripts.gemini_live_demo "Say hello to the group"
"""

import argparse
import asyncio
import time

from backend.app.providers.gemini import LIVE_OUTPUT_SAMPLE_RATE, speak_reply
from backend.app.voice.audio import pcm_duration_seconds, write_wav


async def main(prompt: str, output: str) -> None:
    started = time.perf_counter()
    first_chunk_at: float | None = None
    chunks: list[bytes] = []

    async for chunk in speak_reply(prompt):
        if first_chunk_at is None:
            first_chunk_at = time.perf_counter() - started
        chunks.append(chunk)

    pcm = b"".join(chunks)
    write_wav(output, pcm, LIVE_OUTPUT_SAMPLE_RATE)
    seconds = pcm_duration_seconds(pcm, LIVE_OUTPUT_SAMPLE_RATE)
    print(f"Saved {output}: {seconds:.1f}s of audio in {len(chunks)} chunks")
    if first_chunk_at is not None:
        print(f"First audio after {first_chunk_at:.2f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("prompt", nargs="?", default="Say hello to the group.")
    parser.add_argument("-o", "--output", default="gemini_reply.wav")
    args = parser.parse_args()
    asyncio.run(main(args.prompt, args.output))
