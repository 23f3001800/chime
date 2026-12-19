# Chime

A small-group voice-agent experiment, built in stages.

## Problem

Group conversations can be hard to coordinate. Chime explores how a voice agent
could help a small group have a useful, natural conversation.

## Demo goal

Build toward a browser-based demo for up to four people, in English, with a
Gemini-powered voice agent.

## Current experiment

Start with Gemini to learn the voice, streaming, and agent patterns. Keep
provider-specific code behind `backend/app/providers/` so the same application
can support another provider later. Do not add Bedrock/AWS integration or
infrastructure until the Gemini experiment is complete.

## Not building

- Phone numbers or telephone calling
- A mobile app
- Calls with more than four people
- Languages other than English in the first version
- Bedrock/AWS integration during the Gemini experiment

The legacy Bedrock access check remains in `scripts/check_access.py` for later;
do not run it during the Gemini experiment.

## Project structure

```text
frontend/                 Browser UI and audio client
backend/app/              API and application code
  providers/               Gemini first; Bedrock remains a placeholder
  voice/                   Audio and session lifecycle
  agents/                  Agent orchestration and tools
  retrieval/               Reserved for later
  database/                Reserved for later
  api/                     HTTP API routes
tests/                     Backend tests
docs/                      Architecture and decisions
infra/                     Reserved; no infrastructure during the experiment
```

## Configuration

Install Python dependencies into the project virtual environment with uv:

```sh
uv sync --all-groups
```

Copy `.env.example` to `.env` and set `GEMINI_API_KEY`. `.env` is ignored by
Git. Do not put API keys in source files or commit them.

Run the backend locally with:

```sh
uv run --env-file .env uvicorn backend.app.main:app --reload
```

The backend exposes `/health` and two WebSockets:

- `/ws/voice` bridges the browser to a Gemini Live session. The browser sends
  16 kHz PCM16 mic audio; the server sends back 24 kHz PCM16 agent audio plus
  JSON events (`ready`, `transcript`, `interrupted`, `turn_complete`, `error`).
- `/ws/echo` sends audio frames straight back, for testing the audio path
  without Gemini.

Try the Gemini Live API from the command line; it saves the spoken reply as a
WAV file:

```sh
uv run --env-file .env python -m scripts.gemini_live_demo "Say hello"
```

The Live model defaults to `gemini-live-1`; override it with
`GEMINI_LIVE_MODEL` in `.env`. The Live API is served under `v1alpha` only. Run the frontend (React + Vite) in a second terminal, with the backend running:

```sh
cd frontend
npm install
npm run dev      # http://localhost:5173 — proxies /ws and /health to :8000
npm test         # audio unit tests (Node's built-in test runner)
```

Press **Start conversation** and talk: Chime answers out loud and shows live
captions. Talk over it to interrupt. Use headphones, and Chrome or Edge (Firefox can't capture at
16 kHz without manual resampling).

## Development checks

```sh
uv run ruff check .
uv run ruff format --check .
uv run pytest
```