# Decisions

## Gemini first

Use Gemini for the initial experiment to learn voice streaming and agent
behavior before evaluating Bedrock. Do not add AWS/Bedrock code or infrastructure
until the experiment is complete.

## One application

Keep the UI, room/session lifecycle, and agent orchestration provider-neutral.
Keep model-specific SDK code in provider modules so a later provider can be
added without creating a second application.

## Initial product scope

- English first
- Up to four people per call
- No phone numbers or mobile app

## 2026-12-19: Move to AWS, hybrid voice (proposed)

The Gemini experiment proved the voice loop (Steps 1–5). The product becomes a
1:1 agentic voice customer-support agent built on AWS in ap-southeast-2.

- Voice: keep Gemini Live for now (hybrid). Amazon Nova 2 Sonic is not offered
  in-Region in Sydney; Nova 2.5 Sonic only through Global cross-Region
  inference, which the project rules may block. One test call decides whether
  to move the voice to AWS. The fallback is Transcribe + Bedrock + Polly.
- Everything else on AWS: DynamoDB, CloudFront + S3, one EC2 instance running
  Docker, CloudWatch, SNS, CDK.
- Kafka (MSK) and Kubernetes (EKS) are deferred: their monthly baseline cost and
  complexity don't fit demo scale. Use SQS/EventBridge and Docker on EC2/ECS
  instead.
- Group calls are dropped for 1:1 support, pending confirmation.

See [plan.md](plan.md) and [tech-stack.md](tech-stack.md).

## 2026-12-19: LiveKit + LangGraph cascade (accepted)

AWS findings on the FREE plan in ap-southeast-2: Bedrock daily token quota is 0
for every model (Nova and Claude); Amazon Transcribe is denied by the plan's
service control policy; Nova Sonic isn't offered in Sydney; Amazon Polly works.
The Region can't be changed (single selected Region per project).

Decision:

- Voice transport: LiveKit Agents (open source), a local server in dev mode
  now; LiveKit Cloud or self-hosted on EC2 when deployed.
- Pipeline: a cascade (STT → LangGraph → TTS), so the orchestrator is an
  explicit, testable graph and the LLM can move to Bedrock later.
- STT: Gemini (`gemini-3.5-transcribe-live`), because Transcribe is blocked.
- LLM: Gemini Lite models. The full Flash models took 10–40 s per reply,
  too slow for voice. Bedrock Nova Lite (on-demand in Sydney) replaces them in
  `backend/app/agents/llm.py` once the quota is raised.
- TTS: Amazon Polly neural in ap-southeast-2: the first AWS service in the app.
- Only the specialist's words are spoken: the graph writes them to LangGraph's
  custom stream and the voice adapter reads only that stream, so router
  decisions and raw tool output are never read aloud.
- AgentCore (Runtime, Memory) and DynamoDB come at deployment.
