"""Orchestrator tests with scripted fake models (no network, no API key)."""

import asyncio
from datetime import date

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda

from backend.app.agents.data import SupportStore
from backend.app.agents.orchestrator import RouteDecision, build_graph
from backend.app.agents.tools import NOT_VERIFIED, make_tools


class ScriptedChatModel(BaseChatModel):
    """Replies with pre-scripted AIMessages, in order."""

    replies: list[AIMessage]

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        return ChatResult(generations=[ChatGeneration(message=self.replies.pop(0))])


class ScriptedRouter(BaseChatModel):
    routes: list[str]

    @property
    def _llm_type(self) -> str:
        return "scripted-router"

    def _generate(self, *args, **kwargs):  # pragma: no cover - not used
        raise NotImplementedError

    def with_structured_output(self, schema, **kwargs):
        return RunnableLambda(lambda _messages: RouteDecision(route=self.routes.pop(0)))


def _run_turn(graph, text, thread="t1"):
    """Stream one turn exactly like the LiveKit adapter (stream_mode="custom")."""

    async def go():
        spoken = []
        async for piece in graph.astream(
            {"messages": [HumanMessage(text)]},
            {"configurable": {"thread_id": thread}},
            stream_mode="custom",
        ):
            spoken.append(piece)  # the adapter speaks everything in this stream
        state = await graph.aget_state({"configurable": {"thread_id": thread}})
        return "".join(spoken), state.values

    return asyncio.run(go())


def test_tool_results_are_never_spoken():
    agent = ScriptedChatModel(
        replies=[
            AIMessage(
                "",
                tool_calls=[
                    {
                        "name": "lookup_order",
                        "args": {"order_id": "A1001", "email": "maya@example.com"},
                        "id": "call-1",
                    }
                ],
            ),
            AIMessage("Your earbuds are on the way."),
        ]
    )
    graph = build_graph(agent_llm=agent, router_llm=ScriptedRouter(routes=["orders"]))

    spoken, state = _run_turn(graph, "Where is A1001? maya@example.com")

    assert spoken == "Your earbuds are on the way."
    assert "Australia Post" not in spoken  # that text lives only in the tool result
    assert state["route"] == "orders"
    assert any(
        m.type == "tool" and "Australia Post" in m.content for m in state["messages"]
    )


def test_router_choice_is_not_spoken_and_route_is_sticky_per_call():
    agent = ScriptedChatModel(
        replies=[AIMessage("Hi! How can I help?"), AIMessage("Sure.")]
    )
    router = ScriptedRouter(routes=["front_desk", "billing"])
    graph = build_graph(agent_llm=agent, router_llm=router)

    spoken1, state1 = _run_turn(graph, "Hello")
    spoken2, state2 = _run_turn(graph, "I want a refund")

    assert (spoken1, state1["route"]) == ("Hi! How can I help?", "front_desk")
    assert (spoken2, state2["route"]) == ("Sure.", "billing")
    assert len(state2["messages"]) == 4  # both turns kept in this call's thread


def test_router_failure_keeps_current_route():
    class BrokenRouter(ScriptedRouter):
        def with_structured_output(self, schema, **kwargs):
            def fail(_):
                raise RuntimeError("router down")

            return RunnableLambda(fail)

    graph = build_graph(
        agent_llm=ScriptedChatModel(replies=[AIMessage("Hello!")]),
        router_llm=BrokenRouter(routes=[]),
    )
    spoken, state = _run_turn(graph, "Hi")
    assert spoken == "Hello!"
    assert state["route"] == "front_desk"


# --- tools -------------------------------------------------------------------


def test_lookup_order_requires_matching_email():
    tools = make_tools(SupportStore())
    good = tools["lookup_order"].invoke(
        {"order_id": "a1001", "email": "MAYA@example.com"}
    )
    bad = tools["lookup_order"].invoke(
        {"order_id": "A1001", "email": "eve@example.com"}
    )
    assert "Australia Post" in good
    assert bad == NOT_VERIFIED


def test_refund_rules_and_ticket_creation():
    store = SupportStore()
    tools = make_tools(store, today=date(2026, 12, 19))
    refund = tools["request_refund"]

    ok = refund.invoke(
        {"order_id": "A1003", "email": "maya@example.com", "reason": "drops out"}
    )
    not_delivered = refund.invoke(
        {"order_id": "A1001", "email": "maya@example.com", "reason": "changed mind"}
    )
    late = make_tools(SupportStore(), today=date(2027, 2, 1))["request_refund"].invoke(
        {"order_id": "A1003", "email": "maya@example.com", "reason": "late"}
    )

    assert "Refund started" in ok and store.tickets[0].category == "billing"
    assert "not delivered yet" in not_delivered
    assert "outside the 30-day return window" in late


def test_escalation_creates_high_priority_ticket():
    store = SupportStore()
    reply = make_tools(store)["escalate_to_human"].invoke({"reason": "angry caller"})
    assert "human agent will call back" in reply
    assert store.tickets[0].priority == "high"


def test_faq_search_matches_keywords():
    tools = make_tools(SupportStore())
    assert "2.4 gigahertz" in tools["search_faq"].invoke({"question": "speaker wifi"})
    assert "No help article" in tools["search_faq"].invoke({"question": "zzz"})
