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
uv run uvicorn backend.app.main:app --reload
```

The current backend only exposes a health route; Gemini voice streaming is not
implemented yet. Frontend dependencies are declared in `frontend/package.json`
and have not been installed.

## Development checks

```sh
uv run ruff check .
uv run ruff format --check .
uv run pytest
```