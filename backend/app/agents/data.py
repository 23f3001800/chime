"""Demo customer-support data for "Chime Electronics", an online electronics shop.

`SupportStore` is the boundary the tools use. This in-memory version is seeded
with demo data for local development; a DynamoDB-backed store with the same
methods replaces it when we deploy.
"""

import itertools
from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Order:
    order_id: str
    email: str
    items: tuple[str, ...]
    total_aud: float
    status: str  # processing | shipped | delivered | cancelled
    ordered_on: date
    carrier: str | None = None
    eta: date | None = None
    delivered_on: date | None = None


@dataclass(frozen=True)
class FaqEntry:
    topic: str
    question: str
    answer: str
    keywords: tuple[str, ...]


@dataclass
class Ticket:
    ticket_id: str
    category: str  # orders | billing | tech_support | general
    summary: str
    priority: str = "normal"  # normal | high
    order_id: str | None = None
    email: str | None = None
    status: str = "open"


DEMO_ORDERS = (
    Order(
        "A1001",
        "maya@example.com",
        ("Wireless earbuds",),
        89.00,
        "shipped",
        date(2026, 12, 15),
        carrier="Australia Post",
        eta=date(2026, 12, 23),
    ),
    Order(
        "A1002",
        "sam@example.com",
        ("27-inch monitor", "HDMI cable"),
        349.00,
        "processing",
        date(2026, 12, 18),
    ),
    Order(
        "A1003",
        "maya@example.com",
        ("Smart speaker",),
        129.00,
        "delivered",
        date(2026, 12, 1),
        carrier="Australia Post",
        delivered_on=date(2026, 12, 5),
    ),
)

DEMO_FAQ = (
    FaqEntry(
        "returns",
        "What is the return policy?",
        "You can return most items within 30 days of delivery for a full refund, "
        "as long as they're in their original packaging.",
        ("return", "refund", "send back", "policy", "exchange"),
    ),
    FaqEntry(
        "shipping",
        "How long does shipping take?",
        "Standard shipping in Australia takes 3 to 7 business days. Express takes "
        "1 to 2 business days.",
        ("shipping", "delivery", "how long", "express", "arrive"),
    ),
    FaqEntry(
        "warranty",
        "What warranty do products have?",
        "All products have a 12-month manufacturer warranty, on top of your rights "
        "under Australian Consumer Law.",
        ("warranty", "guarantee", "faulty", "broken"),
    ),
    FaqEntry(
        "earbuds_pairing",
        "My wireless earbuds won't pair.",
        "Put both earbuds in the case, hold the case button for 10 seconds until "
        "the light flashes white, then pick them again in your phone's Bluetooth "
        "settings.",
        ("earbuds", "pair", "pairing", "bluetooth", "connect"),
    ),
    FaqEntry(
        "monitor_no_signal",
        "My monitor says no signal.",
        "Check the cable is firmly connected at both ends, then use the monitor's "
        "input button to select the port you're using, for example HDMI 1.",
        ("monitor", "no signal", "screen", "display", "black"),
    ),
    FaqEntry(
        "speaker_wifi",
        "My smart speaker won't connect to Wi-Fi.",
        "Restart the speaker and your router, keep the speaker within a few metres "
        "of the router, and use the 2.4 gigahertz network during setup.",
        ("speaker", "wifi", "wi-fi", "internet", "network"),
    ),
)

RETURN_WINDOW_DAYS = 30


@dataclass
class SupportStore:
    """In-memory support data. Tickets are kept for the life of the process."""

    orders: dict[str, Order] = field(
        default_factory=lambda: {o.order_id: o for o in DEMO_ORDERS}
    )
    faq: tuple[FaqEntry, ...] = DEMO_FAQ
    tickets: list[Ticket] = field(default_factory=list)
    _ids: itertools.count = field(default_factory=lambda: itertools.count(5001))

    def find_order(self, order_id: str, email: str) -> Order | None:
        """Return the order only if the email matches (identity check)."""
        order = self.orders.get(order_id.strip().upper())
        if order and order.email.lower() == email.strip().lower():
            return order
        return None

    def search_faq(self, query: str, limit: int = 2) -> list[FaqEntry]:
        text = query.lower()
        scored = [
            (sum(keyword in text for keyword in entry.keywords), entry)
            for entry in self.faq
        ]
        scored = [(score, entry) for score, entry in scored if score > 0]
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [entry for _, entry in scored[:limit]]

    def create_ticket(self, **fields) -> Ticket:
        ticket = Ticket(ticket_id=f"T{next(self._ids)}", **fields)
        self.tickets.append(ticket)
        return ticket
