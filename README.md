# Chime

An agentic voice customer-support agent for a demo online electronics shop,
"Chime Electronics". A caller talks to it in the browser; a LangGraph
orchestrator routes them to specialist agents (front desk, orders, billing,
tech support) that use tools to look up orders, start refunds, create tickets
and hand off to a human.

## How a call works

```text
Browser (React + livekit-client, WebRTC)
   │  POST /api/call → room + token (FastAPI)
   ▼
LiveKit server (local dev: livekit-server --dev)
   ▼
Voice worker (LiveKit Agents, Python)
   Silero VAD + turn detector
   → Gemini STT (speech to text)
   → LangGraph orchestrator: router → specialist ⇄ tools
   → Amazon Polly in ap-southeast-2 (text to speech)
```

| Piece | Provider | Where in the code |
|---|---|---|
| Speech to text | Gemini (`gemini-3.5-transcribe-live`) | `backend/app/voice/livekit_agent.py` |
| Agent LLMs | Gemini Lite models; Bedrock Nova once the AWS quota allows | `backend/app/agents/llm.py` |
| Orchestration | LangGraph | `backend/app/agents/orchestrator.py` |
| Tools and demo data | In-memory; DynamoDB later | `backend/app/agents/tools.py`, `data.py` |
| Text to speech | Amazon Polly (neural, voice Ruth), ap-southeast-2 | `backend/app/voice/livekit_agent.py` |
| Realtime audio | LiveKit (WebRTC) | worker + `frontend/src/call/` |

Plan, trade-offs and decisions: [docs/plan.md](docs/plan.md),
[docs/tech-stack.md](docs/tech-stack.md), [docs/decisions.md](docs/decisions.md).

## Not building (for now)

- Phone numbers or telephone calling
- A mobile app
- Group calls (the earlier group-of-four idea was dropped for 1:1 support)
- Languages other than English

## Setup

Everything installs into the project, not system-wide:

```sh
uv sync --all-groups                       # Python deps into .venv
cd frontend && npm install && cd ..        # frontend deps into frontend/node_modules
```

Tools that aren't pip packages also live in `.venv`:

- AWS CLI v2: `.venv/aws-cli`, run as `uv run aws …`
- LiveKit server: `.venv/bin/livekit-server`

Copy `.env.example` to `.env` and set `GEMINI_API_KEY`. `.env` is ignored by
Git. AWS credentials come from `uv run aws login --profile chime`. Download the
voice models once:

```sh
uv run --env-file .env python -m backend.app.voice.livekit_agent download-files
```

## Run locally (four terminals)

```sh
.venv/bin/livekit-server --dev                                        # 1. LiveKit (localhost only)
uv run --env-file .env uvicorn backend.app.main:app --reload          # 2. API (:8000)
uv run --env-file .env python -m backend.app.voice.livekit_agent dev  # 3. voice worker
cd frontend && npm run dev                                            # 4. UI (:5173)
```

Open http://localhost:5173 in Chrome or Edge, use headphones, press **Call
support**. Try "Where is my order? It's A1001, maya@example.com" or "My smart
speaker won't connect to Wi-Fi".

Test the orchestrator by text, without voice:

```sh
uv run --env-file .env python -m scripts.chat_agent "Hi, where is my order?"
```

Demo orders: `A1001` (shipped), `A1002` (processing, sam@example.com),
`A1003` (delivered), with `maya@example.com` for A1001 and A1003.

## Earlier experiments (still in the repo)

- `/ws/voice` and `/ws/echo` in `backend/app/api/voice.py`: the Gemini Live
  speech-to-speech bridge from Steps 2–5, kept as a fallback and for reference.
- `scripts/gemini_live_demo.py`: saves a Gemini Live spoken reply as WAV.

## Development checks

```sh
uv run ruff check .
uv run ruff format --check .
uv run pytest
cd frontend && npm test && npm run build
```
