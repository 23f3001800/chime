"""Provider-neutral events a live voice session produces.

Providers (Gemini now, maybe another later) translate their own wire messages
into these, so the API layer and the browser never see provider types.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class AgentAudio:
    """A chunk of the agent's spoken reply: 24 kHz, 16-bit, mono PCM."""

    pcm: bytes


@dataclass(frozen=True)
class Transcript:
    """A piece of live captioning. Pieces arrive word by word, not as whole lines."""

    role: Literal["user", "agent"]
    text: str


@dataclass(frozen=True)
class Interrupted:
    """The user started talking over the agent; queued agent audio must stop."""


@dataclass(frozen=True)
class TurnComplete:
    """The agent finished its reply."""


VoiceEvent = AgentAudio | Transcript | Interrupted | TurnComplete
