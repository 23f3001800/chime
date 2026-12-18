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
