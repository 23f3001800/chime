# Architecture

The prototype has a browser frontend and a Python backend. Provider-specific
code lives under `backend/app/providers/`; voice session and audio handling live
under `backend/app/voice/`.

The first experiment uses Gemini. The Bedrock module is a placeholder, and the
legacy Bedrock access check is retained for later but is not part of the
application flow or current experiment.

```text
Browser UI -> Backend API -> Gemini provider
                    |
                    +-> Voice session/audio modules
```

The shared provider contract should be defined after the Gemini experiment
establishes the audio events and lifecycle the application actually needs.

## Target (proposed, 19 Dec 2026)

The product is moving to a 1:1 voice customer-support agent on AWS
(ap-southeast-2), with Gemini Live kept for the voice for now. See
[plan.md](plan.md) for the target diagram and build order, and
[tech-stack.md](tech-stack.md) for the trade-offs.
