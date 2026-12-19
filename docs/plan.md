# Plan: Agentic Voice Customer Support

Status: **proposed** (19 Dec 2026). Technology trade-offs are in
[tech-stack.md](tech-stack.md). Decisions are recorded in
[decisions.md](decisions.md).

## Goal

A browser-based, 1:1 voice agent for customer support. It answers FAQs, looks
up a customer's order after checking their identity, creates support tickets,
and hands off to a human when it can't help. It builds on Steps 1–5, which
already stream browser audio to Gemini Live and back.

## Where we are

- Done: browser mic capture, the `/ws/voice` bridge to Gemini Live, captions,
  interruptions (Steps 1–5).
- AWS: CLI 2.44.5 installed in the project `.venv` (`uv run aws`). The selected
  Region is ap-southeast-2. **The login has expired**, so run
  `uv run aws login --profile chime` and check the plan with
  `uv run aws freetier get-account-plan-state`.

## Target architecture (hybrid, option C)

```text
Browser (React)
   │  HTTPS + WebSocket
   ▼
CloudFront ──► S3 (static frontend)
   │  /ws/voice, /health
   ▼
EC2 t4g.small (Docker: FastAPI backend)          ap-southeast-2
   │            │                 │
   │            │ tools           │ logs
   ▼            ▼                 ▼
Gemini Live   DynamoDB          CloudWatch Logs
(voice)       orders, tickets,  (7-day retention)
              transcripts (TTL)
                │
                └─► SNS email on human handoff
```

## Build order

1. **Setup and voice decision.** Log in, check the FREE/PAID plan and the spend
   limit. Make one test call to Nova 2.5 Sonic through Global inference. Record
   the result in decisions.md.
2. **Support tools, locally.** Gemini function calls for `lookup_order`,
   `create_ticket` and `escalate_to_human`, backed by DynamoDB tables in Sydney,
   with seeded demo data.
3. **Knowledge and identity.** FAQ search; check order ID + email before any
   account action; save the transcript and a summary per call.
4. **Support UI.** Call state, captions, the ticket shown at the end of the call,
   an "agent is looking this up" indicator.
5. **Cost guards.** Browser speech detection (don't stream silence), a 10-minute
   call cap, a 60-second idle hang-up, at most 2–3 calls at once, AWS Budget
   alerts at $10 and $25.
6. **Deploy.** CDK stack (EC2 + CloudFront + S3 + DynamoDB + SNS, no NAT
   gateway), a test, then decide whether to keep it running or tear it down.

## Budget (estimates)

| Phase | Monthly cost |
|---|---|
| Steps 1–5, running locally | ~$0 hosting; voice ~$0.08–0.15 per 5-min call; DynamoDB pennies |
| Deployed, lean, always on | ~$15–20 hosting + voice usage |
| Deployed, lean, stopped between demos | ~$2–5 hosting + voice usage |
| 100 demo calls a month | ~$8–17 voice |

Kafka (MSK) and Kubernetes (EKS) would add roughly $100–540 and $120+ a month;
see [tech-stack.md](tech-stack.md) for why they're deferred.

## Ways to save money

- Stream audio only while someone is speaking.
- Keep the system prompt and tool list short; summarise old turns, because the
  whole conversation is billed again on each turn.
- Cap call length and the number of calls at once.
- Record fixed phrases once (greeting, hold message) and store them in S3.
- Turn off captions if they aren't needed, because transcription is billed
  separately.
- No NAT gateways, no OpenSearch Serverless, Graviton instances, scheduled stop.
- AWS Budgets, a spend limit in AWS Settings > Billing, and `cdk destroy` after
  demos.

## Open questions

- Is the AWS account on the FREE or PAID plan? Is a spend limit set?
- What does the demo company sell? That decides the tools and FAQ content.
- Is dropping group calls (up to 4 people) for 1:1 support OK?
