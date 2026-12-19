"""Chat-model factory for the LangGraph agents.

This is the one place the agents' LLM provider is chosen:

- "gemini" (default): Google Gemini via the Gemini API key.
- "bedrock" (later): Amazon Nova on Bedrock in ap-southeast-2. Not enabled yet:
  the account's FREE plan has a 0 tokens/day Bedrock quota. Once the quota is
  raised, add a ChatBedrockConverse branch here (langchain-aws) with
  model "amazon.nova-lite-v1:0", which runs on-demand in Sydney.
"""

import os

from langchain_core.language_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI

from backend.app.config import get_settings

# Lite models answer in ~1-2 s. The full Flash models are "thinking" models that
# took 10-40 s per reply in testing (Dec 2026), far too slow for a voice call.
DEFAULT_AGENT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_ROUTER_MODEL = "gemini-3.1-flash-lite"  # cheapest; only classifies


def _provider() -> str:
    return os.getenv("CHIME_LLM_PROVIDER", "gemini")


def create_chat_model(model: str) -> BaseChatModel:
    provider = _provider()
    if provider == "gemini":
        api_key = get_settings().gemini_api_key
        if not api_key:
            raise RuntimeError("Set GEMINI_API_KEY to use the Gemini agents.")
        # Default temperature on purpose: Google advises against lowering it
        # for Gemini 3 models. A request timeout keeps a stuck call from
        # freezing the voice session.
        return ChatGoogleGenerativeAI(
            model=model, google_api_key=api_key, timeout=20, max_retries=1
        )
    raise ValueError(f"Unsupported CHIME_LLM_PROVIDER: {provider!r}")


def agent_model() -> BaseChatModel:
    return create_chat_model(os.getenv("CHIME_AGENT_MODEL", DEFAULT_AGENT_MODEL))


def router_model() -> BaseChatModel:
    return create_chat_model(os.getenv("CHIME_ROUTER_MODEL", DEFAULT_ROUTER_MODEL))
