"""Verify Converse access to the configured Nova foundation models."""

import os
from typing import Any

import boto3

MODELS = (
    ("Nova 2 Lite", "us.amazon.nova-2-lite-v1:0"),
    ("Nova Micro", "amazon.nova-micro-v1:0"),
)


def check_access(client: Any) -> None:
    for name, model_id in MODELS:
        client.converse(
            modelId=model_id,
            messages=[{"role": "user", "content": [{"text": "Reply with OK."}]}],
            inferenceConfig={"maxTokens": 16},
        )
        print(f"{name}: OK")


def main() -> None:
    session = boto3.Session(
        profile_name=os.getenv("AWS_PROFILE") or None,
        region_name=os.getenv("AWS_REGION", "us-east-1"),
    )
    check_access(session.client("bedrock-runtime"))


if __name__ == "__main__":
    main()
