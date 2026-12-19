"""LiveKit voice worker: speech in -> LangGraph orchestrator -> speech out.

One worker process joins each new LiveKit room (one room = one support call)
and runs a cascade pipeline:

    caller mic ─► Silero VAD + turn detector ─► Gemini STT (speech to text)
               ─► LangGraph orchestrator (router + specialists + tools)
               ─► Amazon Polly in ap-southeast-2 (text to speech) ─► caller

Run it (with `livekit-server --dev` running):
    uv run --env-file .env python -m backend.app.voice.livekit_agent dev
"""

import asyncio
import logging
import os

from livekit.agents import Agent, AgentServer, AgentSession, JobContext, JobProcess, cli
from livekit.plugins import aws, langchain, silero
from livekit.plugins.google import beta as google_beta
from livekit.plugins.turn_detector.english import EnglishModel

# Imported up front (not lazily during a call) so the first call doesn't block
# the event loop while the model libraries load.
import backend.app.agents.llm  # noqa: F401
from backend.app.agents.orchestrator import build_default_graph
from backend.app.config import get_settings

logger = logging.getLogger("chime.voice")

GREETING = "Hi, you're through to Chime Electronics support. How can I help today?"
POLLY_VOICE = "Ruth"
POLLY_ENGINE = "neural"  # about half the price of "generative"
ROUTE_ATTRIBUTE = "chime.route"  # shown in the browser: which specialist is active


def prewarm(proc: JobProcess) -> None:
    """Load the voice-activity model once per process, not once per call."""
    proc.userdata["vad"] = silero.VAD.load()


server = AgentServer(setup_fnc=prewarm)


@server.rtc_session()
async def support_call(ctx: JobContext) -> None:
    graph = build_default_graph()
    # One LangGraph thread per call, so each call keeps its own memory.
    graph_config = {"configurable": {"thread_id": ctx.room.name}}

    session = AgentSession(
        vad=ctx.proc.userdata["vad"],
        stt=google_beta.GeminiSTT(api_key=get_settings().gemini_api_key),
        # Speak only the graph's custom stream (the specialist's words).
        llm=langchain.LLMAdapter(graph, config=graph_config, stream_mode="custom"),
        tts=aws.TTS(
            voice=POLLY_VOICE,
            speech_engine=POLLY_ENGINE,
            region=os.getenv("AWS_REGION", "ap-southeast-2"),
        ),
        turn_handling={"turn_detection": EnglishModel()},
    )

    async def publish_route() -> None:
        state = await graph.aget_state(graph_config)
        route = state.values.get("route")
        if route:
            await ctx.room.local_participant.set_attributes({ROUTE_ATTRIBUTE: route})
            logger.info("call %s routed to %s", ctx.room.name, route)

    @session.on("agent_state_changed")
    def _on_state(event) -> None:
        # The route is decided before the agent speaks, so show it then.
        if event.new_state == "speaking":
            asyncio.create_task(publish_route())

    # The orchestrator supplies all instructions, so the LiveKit agent has none.
    await session.start(room=ctx.room, agent=Agent(instructions=""))
    await session.say(GREETING)


if __name__ == "__main__":
    cli.run_app(server)
