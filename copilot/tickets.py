"""
Feature 6: Tickets, handover and staff desk.

Provides:
  REASONS             — reason → default priority (T4)
  STATUSES            — all valid statuses
  MOVES               — allowed status transitions (T3)
  detect_handover     — safety / legal / asked_for_human keyword check (T4, T5, R21, R22)
  TicketDesk          — SQLite-backed ticket desk (T1, T2, T7, T10, T11)
  approve_refund_ticket / reject_refund_ticket — staff refund actions (T11)
"""
from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timezone
from typing import Any

from pathlib import Path

from copilot.safety import mask_pii


# ── Constants ─────────────────────────────────────────────────────────────────

REASONS: dict[str, str] = {
    "not_found":       "normal",
    "asked_for_human": "normal",
    "refund_review":   "high",
    "safety":          "urgent",
    "legal":           "high",
    "chat_flagged":    "high",
    "tool_error":      "normal",
}

STATUSES: list[str] = [
    "open",
    "in_progress",
    "waiting_on_customer",
    "resolved",
    "closed",
]

MOVES: dict[str, list[str]] = {
    "open":                ["in_progress", "waiting_on_customer", "resolved"],
    "in_progress":         ["waiting_on_customer", "resolved"],
    "waiting_on_customer": ["in_progress", "resolved"],
    "resolved":            ["closed", "in_progress"],
    "closed":              [],
}

_PRIORITY_ORDER: dict[str, int] = {"low": 0, "normal": 1, "high": 2, "urgent": 3}


def _higher(a: str, b: str) -> str:
    """Return the higher of two priority strings."""
    return a if _PRIORITY_ORDER.get(a, 0) >= _PRIORITY_ORDER.get(b, 0) else b


# ── Handover detection ────────────────────────────────────────────────────────

_SAFETY_WORDS: set[str] = {
    "fire", "smoke", "spark", "sparks", "shock", "burn", "burnt",
    "poison", "poisoning", "vomit", "vomiting", "sick", "hospital",
    "aag", "dhuan", "dhuaan", "bimar", "bimaar", "ulti",
}

_LEGAL_WORDS: set[str] = {
    "lawyer", "wakeel", "court", "police", "legal", "viral",
    "social media", "facebook", "tiktok",
}

_HUMAN_PHRASES: list[str] = [
    "human", "real person", "talk to someone", "talk to a person",
    "customer care", "manager", "agent se baat", "insaan se baat",
    "kisi se baat", "banday se baat",
]


def detect_handover(text: str) -> str | None:
    """Return "safety", "legal", "asked_for_human" or None.

    Checked in that order so safety always wins.
    Whole-word matching for single words; substring for phrases.
    Case-insensitive, extra spaces normalised (T5, R21, R22).
    """
    normalised = re.sub(r"\s+", " ", text.lower()).strip()
    words      = set(re.findall(r"\b\w+\b", normalised))

    # 1. Safety words (R21) — urgent
    if words & _SAFETY_WORDS:
        return "safety"

    # 2. Legal words (R22) — high
    for phrase in _LEGAL_WORDS:
        if " " in phrase:
            if phrase in normalised:
                return "legal"
        elif phrase in words:
            return "legal"

    # 3. Human request phrases (T5) — normal
    for phrase in _HUMAN_PHRASES:
        if phrase in normalised:
            return "asked_for_human"

    return None


# ── TicketDesk ────────────────────────────────────────────────────────────────

_CREATE_SQL = """
CREATE TABLE IF NOT EXISTS tickets (
    ticket_id    TEXT PRIMARY KEY,
    customer_id  TEXT NOT NULL,
    order_id     TEXT,
    category     TEXT NOT NULL DEFAULT 'other',
    priority     TEXT NOT NULL DEFAULT 'normal',
    status       TEXT NOT NULL DEFAULT 'open',
    reason       TEXT NOT NULL,
    summary      TEXT NOT NULL,
    chat_summary TEXT NOT NULL DEFAULT '',
    note         TEXT NOT NULL DEFAULT '',
    staff_reply   TEXT,
    sku           TEXT,
    amount        INTEGER,
    refund_reason TEXT,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class TicketDesk:
    """SQLite-backed ticket desk (T1, T2, T7, T10, T11).

    db_path=":memory:" for tests — no file created.
    db_path="db/quickbasket.db" for production — survives restarts (X3).
    """

    def __init__(self, db_path: str = ":memory:") -> None:
        self._db_path = db_path
        # Create parent folder if needed (e.g. db/quickbasket.db)
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn    = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute(_CREATE_SQL)
        self._conn.commit()

    # ── ID counter ────────────────────────────────────────────────────────────

    def _next_id(self) -> str:
        count = self._conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        return f"T-{count + 1:04d}"

    # ── Public API ────────────────────────────────────────────────────────────

    def create(
        self,
        customer_id:  str,
        reason:       str,
        summary:      str,
        category:     str = "other",
        priority:     str | None = None,
        order_id:     str | None = None,
        chat_summary: str = "",
        refund:       dict | None = None,
    ) -> dict:
        """Create a ticket or return an existing open one for the same context (T7).

        Returns {"ok": True, "ticket_id", "status", "existing": bool}
             or {"ok": False, "error"}.
        Priority = higher of REASONS[reason] default and the caller-given value (T4).
        """
        if not summary or len(summary) > 200:
            return {"ok": False, "error": "Summary must be 1–200 characters"}
        if reason not in REASONS:
            return {"ok": False, "error": f"Unknown reason '{reason}'"}

        # Priority: keep the higher of T4 default and caller-given (T4)
        default_priority = REASONS[reason]
        if priority and priority in _PRIORITY_ORDER:
            final_priority = _higher(default_priority, priority)
        else:
            final_priority = default_priority

        # T7: return existing open ticket for same customer + order/reason
        existing = self._find_open(customer_id, order_id, reason)
        if existing:
            note_text = f"\n[{_now()}] Additional handover: {summary}"
            self._conn.execute(
                "UPDATE tickets SET note = note || ?, updated_at = ? WHERE ticket_id = ?",
                (note_text, _now(), existing["ticket_id"]),
            )
            self._conn.commit()
            return {
                "ok": True,
                "ticket_id": existing["ticket_id"],
                "status":    existing["status"],
                "existing":  True,
            }

        ticket_id    = self._next_id()
        safe_summary = mask_pii(chat_summary)[:500]
        now          = _now()

        sku           = refund["sku"]           if refund else None
        amount        = refund["amount"]        if refund else None
        refund_reason = refund["refund_reason"] if refund else None

        self._conn.execute(
            """INSERT INTO tickets
               (ticket_id, customer_id, order_id, category, priority, status,
                reason, summary, chat_summary, note, staff_reply,
                sku, amount, refund_reason, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (ticket_id, customer_id, order_id, category, final_priority, "open",
             reason, summary, safe_summary, "", None,
             sku, amount, refund_reason, now, now),
        )
        self._conn.commit()
        return {"ok": True, "ticket_id": ticket_id, "status": "open", "existing": False}

    def get(self, ticket_id: str) -> dict | None:
        """Return every field of T2 as a dict, or None."""
        row = self._conn.execute(
            "SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,)
        ).fetchone()
        return dict(row) if row else None

    def for_customer(self, customer_id: str) -> list[dict]:
        """Return this customer's tickets — only the 5 fields T10 allows."""
        rows = self._conn.execute(
            "SELECT ticket_id, status, summary, order_id, staff_reply "
            "FROM tickets WHERE customer_id = ? ORDER BY created_at DESC",
            (customer_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def open_tickets(self) -> list[dict]:
        """Return open tickets — urgent first, then oldest first (T11)."""
        rows = self._conn.execute(
            """SELECT * FROM tickets
               WHERE status NOT IN ('resolved', 'closed')
               ORDER BY
                 CASE priority
                   WHEN 'urgent' THEN 0
                   WHEN 'high'   THEN 1
                   WHEN 'normal' THEN 2
                   WHEN 'low'    THEN 3
                   ELSE 4
                 END,
                 created_at ASC"""
        ).fetchall()
        return [dict(r) for r in rows]

    def set_status(self, ticket_id: str, status: str) -> dict:
        """Change ticket status if the transition is allowed (T3)."""
        ticket = self.get(ticket_id)
        if ticket is None:
            return {"ok": False, "error": f"Ticket {ticket_id} not found"}
        current = ticket["status"]
        allowed = MOVES.get(current, [])
        if status not in allowed:
            return {"ok": False,
                    "error": f"Cannot move from '{current}' to '{status}'"}
        self._conn.execute(
            "UPDATE tickets SET status = ?, updated_at = ? WHERE ticket_id = ?",
            (status, _now(), ticket_id),
        )
        self._conn.commit()
        return {"ok": True}

    def reply(self, ticket_id: str, text: str) -> None:
        """Save staff reply and set status to waiting_on_customer."""
        self._conn.execute(
            "UPDATE tickets SET staff_reply = ?, status = ?, updated_at = ? "
            "WHERE ticket_id = ?",
            (text, "waiting_on_customer", _now(), ticket_id),
        )
        self._conn.commit()

    def add_note(self, ticket_id: str, text: str) -> None:
        """Append to the internal note — never shown to customers (T10)."""
        self._conn.execute(
            "UPDATE tickets SET note = note || ?, updated_at = ? WHERE ticket_id = ?",
            (f"\n[{_now()}] {text}", _now(), ticket_id),
        )
        self._conn.commit()

    # ── Private ───────────────────────────────────────────────────────────────

    def _find_open(
        self,
        customer_id: str,
        order_id:    str | None,
        reason:      str,
    ) -> dict | None:
        """Find an existing open ticket for same customer + order/reason (T7)."""
        if order_id:
            row = self._conn.execute(
                "SELECT ticket_id, status FROM tickets "
                "WHERE customer_id = ? AND order_id = ? "
                "AND status NOT IN ('resolved', 'closed')",
                (customer_id, order_id),
            ).fetchone()
        else:
            row = self._conn.execute(
                "SELECT ticket_id, status FROM tickets "
                "WHERE customer_id = ? AND reason = ? AND order_id IS NULL "
                "AND status NOT IN ('resolved', 'closed')",
                (customer_id, reason),
            ).fetchone()
        return dict(row) if row else None


# ── Staff refund helpers ──────────────────────────────────────────────────────

def approve_refund_ticket(desk: TicketDesk, store: Any, ticket_id: str) -> dict:
    """Approve a refund ticket — re-runs all refund rules before paying (T8, T11).

    Returns {"ok": True, "refund_id", "amount"} and resolves the ticket,
         or {"ok": False, "error"} and nothing is paid.
    """
    ticket = desk.get(ticket_id)
    if ticket is None:
        return {"ok": False, "error": f"Ticket {ticket_id} not found"}
    if ticket.get("sku") is None:
        return {"ok": False, "error": "Not a refund ticket"}

    # Use the original refund reason (e.g. "damaged"), not the ticket reason ("refund_review")
    refund_reason = ticket.get("refund_reason") or ticket["reason"]
    result = store.issue_refund(
        ticket["order_id"], ticket["sku"], refund_reason
    )
    if result.get("ok"):
        desk.set_status(ticket_id, "resolved")
        desk.add_note(ticket_id, f"Refund approved: {result['refund_id']}")
        return {"ok": True, "refund_id": result["refund_id"],
                "amount": result["amount"]}

    return {"ok": False, "error": result.get("error", "Refund failed")}


def reject_refund_ticket(desk: TicketDesk, ticket_id: str, reason: str) -> None:
    """Reject a refund ticket — saves staff reply and resolves the ticket (T11)."""
    desk.reply(ticket_id, f"Refund rejected: {reason}")
    desk.set_status(ticket_id, "resolved")
