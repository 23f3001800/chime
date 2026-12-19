"""Talk to the support orchestrator by text, streamed the way voice will be.

Interactive:
    uv run --env-file .env python -m scripts.chat_agent
Scripted (one argument per caller turn):
    uv run --env-file .env python -m scripts.chat_agent "Hi" "Where is my order?"
"""

import asyncio
import sys
import time
import uuid

from langchain_core.messages import HumanMessage

from backend.app.agents.orchestrator import build_default_graph


async def say(graph, config, text: str) -> None:
    print(f"\nCaller: {text}")
    started = time.monotonic()
    spoken = []
    # stream_mode="custom" is what the LiveKit adapter speaks.
    async for piece in graph.astream(
        {"messages": [HumanMessage(text)]}, config, stream_mode="custom"
    ):
        spoken.append(piece)
    state = await graph.aget_state(config)
    tools = [
        call["name"]
        for m in state.values["messages"]
        for call in getattr(m, "tool_calls", []) or []
    ]
    took = time.monotonic() - started
    print(f"  [route: {state.values.get('route')}, tools so far: {tools}, {took:.1f}s]")
    print(f"Chime: {''.join(spoken).strip()}")


async def main(turns: list[str]) -> None:
    graph = build_default_graph()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    if turns:
        for text in turns:
            await say(graph, config, text)
        return
    while text := input("\nYou: ").strip():
        await say(graph, config, text)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
