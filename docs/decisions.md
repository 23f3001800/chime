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
