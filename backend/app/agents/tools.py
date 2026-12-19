"""Customer-support tools the specialist agents can call.

Each tool returns plain text written to be read aloud. Account tools need the
order number AND the email on the order, so details are never shared with
someone who only knows an order number.
"""

from datetime import date

from langchain_core.tools import BaseTool, tool

from backend.app.agents.data import RETURN_WINDOW_DAYS, SupportStore

NOT_VERIFIED = (
    "I couldn't find an order with that order number and email. Ask the caller "
    "to check both and try again. Don't reveal whether the order number exists."
)


def make_tools(store: SupportStore, today: date | None = None) -> dict[str, BaseTool]:
    """Build the tools, bound to one store. `today` is injectable for tests."""

    def _today() -> date:
        return today or date.today()

    @tool
    def search_faq(question: str) -> str:
        """Search the help centre for policies (returns, shipping, warranty) and
        troubleshooting steps for earbuds, monitors and smart speakers."""
        entries = store.search_faq(question)
        if not entries:
            return "No help article matches. Offer to create a support ticket."
        return "\n".join(f"{e.question} {e.answer}" for e in entries)

    @tool
    def lookup_order(order_id: str, email: str) -> str:
        """Look up an order's status, items and delivery date. Needs the order
        number (like A1001) and the email address used for the order."""
        order = store.find_order(order_id, email)
        if order is None:
            return NOT_VERIFIED
        items = ", ".join(order.items)
        parts = [f"Order {order.order_id}: {items}, total {order.total_aud:.2f} AUD."]
        parts.append(f"Status: {order.status}.")
        if order.status == "shipped" and order.eta:
            parts.append(
                f"Shipped with {order.carrier}, expected {order.eta:%A %d %B}."
            )
        if order.status == "delivered" and order.delivered_on:
            parts.append(f"Delivered on {order.delivered_on:%A %d %B}.")
        return " ".join(parts)

    @tool
    def request_refund(order_id: str, email: str, reason: str) -> str:
        """Start a refund for a delivered order, within the 30-day return window.
        Needs the order number, the order's email and the reason."""
        order = store.find_order(order_id, email)
        if order is None:
            return NOT_VERIFIED
        if order.status != "delivered" or order.delivered_on is None:
            return (
                f"Order {order.order_id} is {order.status}, not delivered yet, so it "
                "can't be refunded. Offer to help with the order instead."
            )
        days = (_today() - order.delivered_on).days
        if days > RETURN_WINDOW_DAYS:
            return (
                f"Order {order.order_id} was delivered {days} days ago, outside the "
                f"{RETURN_WINDOW_DAYS}-day return window. Offer a warranty ticket or "
                "a human agent."
            )
        ticket = store.create_ticket(
            category="billing",
            summary=f"Refund request: {reason}",
            order_id=order.order_id,
            email=order.email,
        )
        return (
            f"Refund started for order {order.order_id}, ticket {ticket.ticket_id}. "
            f"{order.total_aud:.2f} AUD goes back to the original payment method "
            "within 5 business days after the item is returned. A return label is "
            "emailed to the caller."
        )

    @tool
    def create_ticket(
        category: str, summary: str, order_id: str = "", email: str = ""
    ) -> str:
        """Create a support ticket. category is one of: orders, billing,
        tech_support, general. summary describes the problem in one sentence."""
        ticket = store.create_ticket(
            category=category,
            summary=summary,
            order_id=order_id or None,
            email=email or None,
        )
        return f"Ticket {ticket.ticket_id} created. The team replies by email within one business day."

    @tool
    def escalate_to_human(reason: str, email: str = "") -> str:
        """Hand the caller to a human agent, when they ask for one, are upset, or
        the problem can't be solved here."""
        ticket = store.create_ticket(
            category="general",
            summary=f"Human callback requested: {reason}",
            priority="high",
            email=email or None,
        )
        return (
            f"High-priority ticket {ticket.ticket_id} created. A human agent will "
            "call back within 2 business hours."
        )

    tools = [search_faq, lookup_order, request_refund, create_ticket, escalate_to_human]
    return {t.name: t for t in tools}
