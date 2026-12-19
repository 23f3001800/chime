"""LangGraph orchestrator: a front desk that routes callers to specialist agents.

    START ─► router ─► specialist ─┬─► END            (spoken reply)
                          ▲        └─► tools ─┐      (tool calls)
                          └──────────────────┘

- router: a small, fast model picks which specialist handles this turn. It
  never writes to the custom stream, so its choice is never spoken.
- specialist: one node whose system prompt and tools depend on the route.
  It writes its words to the graph's *custom* stream, which is the only
  thing the voice layer speaks (stream_mode="custom").
- tools: runs the tool calls the specialist asked for, then returns to it.
  Tool results stay in the state, so they are never spoken.

Conversation state is kept per call by the checkpointer (thread_id = call id).
"""

import logging
from typing import Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import SystemMessage
from langchain_core.messages.utils import message_chunk_to_message
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.config import get_stream_writer
from langgraph.constants import TAG_NOSTREAM
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from pydantic import BaseModel, Field

from backend.app.agents.data import SupportStore
from backend.app.agents.tools import make_tools

logger = logging.getLogger(__name__)

Route = Literal["front_desk", "orders", "billing", "tech_support"]

VOICE_RULES = """\
You are speaking on a phone-style voice call for Chime Electronics, an online \
electronics shop in Australia. Everything you write is read aloud, so:
- Keep replies to one to three short sentences.
- No markdown, lists, emoji or URLs.
- Say prices in Australian dollars, like "89 dollars".
- Before sharing any order or account details, get the order number (like A1001) \
and the email on the order, then use your tools. Never guess order details.
- If a tool says the details don't match, ask the caller to check them; never \
reveal whether an order number exists.
- If the caller asks for a person, is upset, or you can't help, use \
escalate_to_human.
"""

SPECIALISTS: dict[str, dict] = {
    "front_desk": {
        "prompt": "You are the front desk. Greet callers, answer general questions "
        "about policies with search_faq, and help them say what they need.",
        "tools": ["search_faq", "create_ticket", "escalate_to_human"],
    },
    "orders": {
        "prompt": "You are the orders specialist: order status, delivery dates, "
        "missing or late parcels.",
        "tools": ["lookup_order", "search_faq", "create_ticket", "escalate_to_human"],
    },
    "billing": {
        "prompt": "You are the billing specialist: refunds, returns and charges. "
        "Use request_refund for refunds; confirm the reason first.",
        "tools": [
            "lookup_order",
            "request_refund",
            "search_faq",
            "create_ticket",
            "escalate_to_human",
        ],
    },
    "tech_support": {
        "prompt": "You are the tech support specialist for earbuds, monitors and "
        "smart speakers. Walk the caller through one troubleshooting step at a "
        "time using search_faq. If nothing works, create a tech_support ticket.",
        "tools": ["search_faq", "create_ticket", "escalate_to_human"],
    },
}

ROUTER_PROMPT = """\
You route a customer-support call to the right specialist. Read the conversation \
and choose who should answer the caller's latest message:
- orders: order status, delivery, tracking, late or missing parcels
- billing: refunds, returns, charges, payments
- tech_support: a product isn't working, setup, pairing, connection problems
- front_desk: greetings, general policy questions, anything else
The current specialist is {current}. Keep it unless the caller clearly changes topic.
"""


class RouteDecision(BaseModel):
    route: Route = Field(description="Which specialist answers the latest message.")


class SupportState(MessagesState):
    route: Route


def build_graph(
    *,
    agent_llm: BaseChatModel,
    router_llm: BaseChatModel,
    store: SupportStore | None = None,
    checkpointer=None,
):
    """Compile the support graph. Models are injected so tests can use fakes."""
    tools = make_tools(store or SupportStore())
    router = router_llm.with_structured_output(RouteDecision).with_config(
        tags=[TAG_NOSTREAM]
    )
    bound = {
        name: agent_llm.bind_tools([tools[t] for t in spec["tools"]])
        for name, spec in SPECIALISTS.items()
    }

    async def route(state: SupportState) -> dict:
        current = state.get("route", "front_desk")
        prompt = SystemMessage(ROUTER_PROMPT.format(current=current))
        try:
            decision = await router.ainvoke([prompt, *state["messages"]])
            return {"route": decision.route}
        except Exception:
            # Routing must never break the call: keep the current specialist.
            logger.exception("Router failed; keeping route %s", current)
            return {"route": current}

    async def specialist(state: SupportState) -> dict:
        name = state.get("route", "front_desk")
        system = SystemMessage(f"{VOICE_RULES}\n{SPECIALISTS[name]['prompt']}")
        # Speak only what the specialist says: its text goes to the custom
        # stream, which is the one stream the voice layer reads.
        say = get_stream_writer()
        reply = None
        async for chunk in bound[name].astream([system, *state["messages"]]):
            if chunk.text:
                say(chunk.text)
            reply = chunk if reply is None else reply + chunk
        return {"messages": [message_chunk_to_message(reply)]}

    graph = StateGraph(SupportState)
    graph.add_node("router", route)
    graph.add_node("specialist", specialist)
    graph.add_node("tools", ToolNode(list(tools.values()), handle_tool_errors=True))
    graph.add_edge(START, "router")
    graph.add_edge("router", "specialist")
    graph.add_conditional_edges(
        "specialist", tools_condition, {"tools": "tools", END: END}
    )
    graph.add_edge("tools", "specialist")
    return graph.compile(checkpointer=checkpointer or InMemorySaver())


def build_default_graph(store: SupportStore | None = None):
    """The graph with the configured providers (see agents/llm.py)."""
    from backend.app.agents.llm import agent_model, router_model

    return build_graph(agent_llm=agent_model(), router_llm=router_model(), store=store)
