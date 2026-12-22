"""
Feature 6: Ticket triage (R19–R23, X4).

Triage is no longer a bonus — every new customer ticket is triaged.

Provides:
  TicketTriage        — Pydantic model with triage fields
  apply_priority_rules — applies R20–R23 in plain Python (no model call)
  triage_message      — calls model once with structured output, then applies rules
"""
from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel

from copilot.store import normalize_order_id


# ── Triage model ──────────────────────────────────────────────────────────────

class TicketTriage(BaseModel):
    """Structured output shape for ticket triage (R19)."""
    category:    str        # order_status|refund|delivery_problem|product_question|complaint|other
    priority:    str        # low|normal|high|urgent
    language:    str        # english|urdu|roman_urdu|mixed
    order_id:    str | None # QB-XXXX or None
    summary:     str        # max 120 chars (R23)
    needs_human: bool


# ── Priority words (same lists as detect_handover — R21/R22) ─────────────────

_SAFETY_WORDS: set[str] = {
    "fire", "smoke", "spark", "sparks", "shock", "burn", "burnt",
    "poison", "poisoning", "vomit", "vomiting", "sick", "hospital",
    "aag", "dhuan", "dhuaan", "bimar", "bimaar", "ulti",
}

_LEGAL_WORDS: set[str] = {
    "lawyer", "wakeel", "court", "police", "legal", "viral",
    "social media", "facebook", "tiktok",
}

_PRIORITY_ORDER: dict[str, int] = {"low": 0, "normal": 1, "high": 2, "urgent": 3}


def _higher(a: str, b: str) -> str:
    return a if _PRIORITY_ORDER.get(a, 0) >= _PRIORITY_ORDER.get(b, 0) else b


# ── Rules ─────────────────────────────────────────────────────────────────────

def apply_priority_rules(triage: TicketTriage, text: str) -> TicketTriage:
    """Apply R20–R23 to the triage result in plain Python — no model call.

    R20: If order_id is None, extract it from the message text.
    R21: Safety words → priority urgent, needs_human True.
    R22: Legal words → priority at least high, needs_human True.
    R23: Summary truncated to 120 characters.
    """
    normalised = re.sub(r"\s+", " ", text.lower()).strip()
    words      = set(re.findall(r"\b\w+\b", normalised))

    # Work on a mutable copy
    data = triage.model_dump()

    # R20: extract order_id from text if AI missed it
    if not data["order_id"]:
        match = re.search(r"\bqb[-\s]?\d{4}\b", normalised)
        if match:
            raw = re.sub(r"\s", "", match.group()).upper()
            data["order_id"] = normalize_order_id(raw) or None

    # R21: safety words → urgent + needs_human
    if words & _SAFETY_WORDS:
        data["priority"]    = "urgent"
        data["needs_human"] = True

    # R22: legal words → at least high + needs_human
    elif any(
        (phrase in normalised if " " in phrase else phrase in words)
        for phrase in _LEGAL_WORDS
    ):
        data["priority"]    = _higher(data["priority"], "high")
        data["needs_human"] = True

    # R23: truncate summary
    data["summary"] = data["summary"][:120]

    return TicketTriage(**data)


# ── Runner ────────────────────────────────────────────────────────────────────

def triage_message(text: str, model: Any) -> TicketTriage:
    """Call the model once with structured output, then apply priority rules (R19).

    Never create a model here — always use the model passed in (AGENTS.md rule).
    """
    triage = model.with_structured_output(TicketTriage).invoke(text)
    return apply_priority_rules(triage, text)
