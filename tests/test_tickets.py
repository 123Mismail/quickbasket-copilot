"""
Feature 6 tests — Tickets, Handover and Staff Desk (T1–T13, R21–R23).
All tests are offline — no Gemini, no Qdrant, no .env needed.
"""
import pytest
from copilot.tickets import (
    REASONS, STATUSES, MOVES,
    detect_handover,
    TicketDesk,
    approve_refund_ticket,
    reject_refund_ticket,
)
from copilot.triage import TicketTriage, apply_priority_rules
from copilot.store import Store


# ── T1/X3: persistence ────────────────────────────────────────────────────────

def test_T1_ticket_persists_across_restart(tmp_path):
    """A ticket written to a file-backed TicketDesk survives a new instance (T1, X3)."""
    db = str(tmp_path / "tickets.db")
    desk1 = TicketDesk(db)
    result = desk1.create(customer_id="C-101", reason="not_found",
                          summary="Help center had no answer")
    assert result["ok"] is True
    ticket_id = result["ticket_id"]

    # New instance — same file
    desk2 = TicketDesk(db)
    ticket = desk2.get(ticket_id)
    assert ticket is not None
    assert ticket["ticket_id"] == ticket_id
    assert ticket["customer_id"] == "C-101"


# ── T2: ticket fields ─────────────────────────────────────────────────────────

def test_T2_ticket_has_all_required_fields():
    """desk.get() returns all required T2 fields."""
    desk   = TicketDesk()
    result = desk.create(customer_id="C-101", reason="not_found",
                         summary="Cannot find delivery info",
                         order_id="QB-1001", chat_summary="customer asked about delivery")
    ticket = desk.get(result["ticket_id"])

    assert ticket is not None
    for field in ["ticket_id", "customer_id", "order_id", "category", "priority",
                  "status", "reason", "summary", "chat_summary", "note",
                  "staff_reply", "created_at", "updated_at"]:
        assert field in ticket, f"Missing field: {field}"
    assert ticket["status"]      == "open"
    assert ticket["customer_id"] == "C-101"
    assert ticket["order_id"]    == "QB-1001"


def test_T2_refund_ticket_has_sku_and_amount():
    """A refund ticket also stores sku and amount (T2)."""
    desk   = TicketDesk()
    result = desk.create(
        customer_id="C-101", reason="refund_review",
        summary="Refund request: F-102 from QB-1001",
        order_id="QB-1001",
        refund={"sku": "F-102", "amount": 1500, "refund_reason": "damaged"},
    )
    ticket = desk.get(result["ticket_id"])
    assert ticket["sku"]    == "F-102"
    assert ticket["amount"] == 1500


# ── T3: status transitions ────────────────────────────────────────────────────

def test_T3_valid_status_transition():
    """open → in_progress is an allowed transition (T3)."""
    desk   = TicketDesk()
    result = desk.create(customer_id="C-101", reason="not_found", summary="Test")
    tid    = result["ticket_id"]

    r = desk.set_status(tid, "in_progress")
    assert r["ok"] is True
    assert desk.get(tid)["status"] == "in_progress"


def test_T3_invalid_status_transition_closed():
    """closed → open is not allowed — closed is final (T3)."""
    desk = TicketDesk()
    r    = desk.create(customer_id="C-101", reason="not_found", summary="Test")
    tid  = r["ticket_id"]
    desk.set_status(tid, "resolved")
    desk.set_status(tid, "closed")

    result = desk.set_status(tid, "open")
    assert result["ok"]    is False
    assert "Cannot move"   in result["error"]


# ── T4: REASONS dict ──────────────────────────────────────────────────────────

def test_T4_reasons_dict_has_correct_priorities():
    """REASONS maps every reason to the correct default priority (T4)."""
    assert REASONS["not_found"]       == "normal"
    assert REASONS["asked_for_human"] == "normal"
    assert REASONS["refund_review"]   == "high"
    assert REASONS["safety"]          == "urgent"
    assert REASONS["legal"]           == "high"
    assert REASONS["chat_flagged"]    == "high"
    assert REASONS["tool_error"]      == "normal"


# ── T5/R21/R22: detect_handover ───────────────────────────────────────────────

def test_T5_detect_handover_safety_word():
    """A safety word returns "safety" (T5, R21)."""
    assert detect_handover("the product caught fire") == "safety"
    assert detect_handover("I feel sick after eating this") == "safety"
    assert detect_handover("aag lag gayi") == "safety"


def test_T5_detect_handover_legal_word():
    """A legal word returns "legal" (T5, R22)."""
    assert detect_handover("I will call my lawyer") == "legal"
    assert detect_handover("I am going to court") == "legal"
    assert detect_handover("I will post on facebook") == "legal"


def test_T5_detect_handover_human_phrase():
    """Human request phrases return "asked_for_human" (T5)."""
    assert detect_handover("I want to talk to a real person") == "asked_for_human"
    assert detect_handover("Please let me talk to a manager") == "asked_for_human"
    assert detect_handover("agent se baat karni hai") == "asked_for_human"
    assert detect_handover("kisi se baat karo") == "asked_for_human"


def test_T5_detect_handover_returns_none():
    """A normal message returns None (T5)."""
    assert detect_handover("what is your refund policy?") is None
    assert detect_handover("show me my orders")            is None


def test_T5_safety_wins_over_legal():
    """Safety words take priority over legal words (checked first)."""
    assert detect_handover("I got a shock and I will call my lawyer") == "safety"


def test_T5_no_false_match_on_substrings():
    """Single safety words must not match inside longer words."""
    # "lipstick" contains "sick" — must not trigger
    assert detect_handover("I bought a lipstick") is None


# ── T7: duplicate ticket ──────────────────────────────────────────────────────

def test_T7_duplicate_ticket_same_order_returns_existing():
    """Second handover for same customer + order returns existing: True (T7)."""
    desk = TicketDesk()
    r1   = desk.create(customer_id="C-101", reason="not_found",
                       summary="First issue", order_id="QB-1001")
    r2   = desk.create(customer_id="C-101", reason="asked_for_human",
                       summary="Second issue", order_id="QB-1001")

    assert r1["ok"] is True
    assert r2["ok"] is True
    assert r2["existing"]   is True
    assert r2["ticket_id"]  == r1["ticket_id"]


def test_T7_duplicate_without_order_matches_reason():
    """Without order_id, duplicate is matched by customer + reason (T7)."""
    desk = TicketDesk()
    r1   = desk.create(customer_id="C-101", reason="asked_for_human",
                       summary="First request")
    r2   = desk.create(customer_id="C-101", reason="asked_for_human",
                       summary="Second request")

    assert r2["existing"]  is True
    assert r2["ticket_id"] == r1["ticket_id"]


# ── T10: for_customer ─────────────────────────────────────────────────────────

def test_T10_for_customer_hides_internal_note():
    """for_customer never returns the internal note (T10)."""
    desk = TicketDesk()
    desk.create(customer_id="C-101", reason="not_found", summary="Help needed")
    tid  = desk.open_tickets()[0]["ticket_id"]
    desk.add_note(tid, "Internal staff note")

    tickets = desk.for_customer("C-101")
    assert len(tickets) == 1
    assert "note" not in tickets[0]


def test_T10_for_customer_only_own_tickets():
    """for_customer never returns another customer's tickets (T10)."""
    desk = TicketDesk()
    desk.create(customer_id="C-101", reason="not_found", summary="C-101 issue")
    desk.create(customer_id="C-102", reason="not_found", summary="C-102 issue")

    tickets = desk.for_customer("C-101")
    assert len(tickets) == 1
    assert tickets[0]["summary"] == "C-101 issue"


# ── T11: open_tickets ordering ────────────────────────────────────────────────

def test_T11_open_tickets_urgent_first():
    """open_tickets returns urgent tickets before normal ones (T11)."""
    desk = TicketDesk()
    desk.create(customer_id="C-101", reason="not_found",  summary="Normal ticket")
    desk.create(customer_id="C-102", reason="safety",     summary="Urgent ticket")
    desk.create(customer_id="C-103", reason="chat_flagged", summary="High ticket")

    tickets = desk.open_tickets()
    assert tickets[0]["priority"] == "urgent"
    assert tickets[1]["priority"] == "high"
    assert tickets[2]["priority"] == "normal"


# ── T8/T11: approve and reject ────────────────────────────────────────────────

def test_approve_refund_ticket_pays_and_resolves(tmp_path):
    """approve_refund_ticket runs issue_refund and resolves the ticket (T8, T11)."""
    store = Store("data", today="2026-12-21")
    desk  = TicketDesk()

    result = desk.create(
        customer_id="C-101", reason="refund_review",
        summary="Refund: F-102 from QB-1001",
        order_id="QB-1001",
        refund={"sku": "F-102", "amount": 520, "refund_reason": "damaged"},
    )
    tid = result["ticket_id"]

    approved = approve_refund_ticket(desk, store, tid)
    assert approved["ok"] is True
    assert "refund_id"    in approved
    assert approved["amount"] == 520
    assert desk.get(tid)["status"] == "resolved"


def test_reject_refund_ticket_resolves():
    """reject_refund_ticket saves reply and resolves the ticket (T8, T11)."""
    desk   = TicketDesk()
    result = desk.create(
        customer_id="C-101", reason="refund_review",
        summary="Refund: G-201 from QB-1001",
        order_id="QB-1001",
        refund={"sku": "G-201", "amount": 2350, "refund_reason": "changed_mind"},
    )
    tid = result["ticket_id"]

    reject_refund_ticket(desk, tid, "Changed mind is not eligible for this category")
    ticket = desk.get(tid)
    assert ticket["status"]                        == "resolved"
    assert "Refund rejected"                       in ticket["staff_reply"]


# ── R21/R22: apply_priority_rules ────────────────────────────────────────────

def test_R21_safety_word_in_text_sets_urgent():
    """apply_priority_rules sets priority urgent on safety words (R21)."""
    triage = TicketTriage(
        category="other", priority="normal", language="english",
        order_id=None, summary="I feel sick", needs_human=False,
    )
    result = apply_priority_rules(triage, "I feel sick after eating")
    assert result.priority    == "urgent"
    assert result.needs_human is True


def test_R22_legal_word_sets_at_least_high():
    """apply_priority_rules sets priority at least high on legal words (R22)."""
    triage = TicketTriage(
        category="other", priority="normal", language="english",
        order_id=None, summary="Lawyer involved", needs_human=False,
    )
    result = apply_priority_rules(triage, "I will contact my lawyer")
    assert result.priority    in ("high", "urgent")
    assert result.needs_human is True


def test_R23_summary_truncated_to_120():
    """apply_priority_rules truncates summary to 120 characters (R23)."""
    long_summary = "x" * 200
    triage = TicketTriage(
        category="other", priority="normal", language="english",
        order_id=None, summary=long_summary, needs_human=False,
    )
    result = apply_priority_rules(triage, "some message")
    assert len(result.summary) == 120
