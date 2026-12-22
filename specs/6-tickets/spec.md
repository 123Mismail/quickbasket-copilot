# Spec: Feature 6 — Tickets, Handover and Staff Desk

## Goal
Build the ticket system so the customer assistant can hand problems to the staff team,
staff can manage those tickets from the terminal, and all tickets and refunds survive
a server restart.

---

## Acceptance criteria

### Tickets (T1–T3)

| ID | Criterion |
|---|---|
| T1 | Tickets and refunds are saved in a SQLite database file named in the settings (`DB_PATH`) |
| T2 | A ticket has: number (`T-0001`), customer ID, order ID (optional), category, priority, status, reason, summary (1–200 chars), chat summary (max 500 chars with PII hidden), created and updated times, staff reply, internal note. A refund ticket also has the SKU and the amount |
| T3 | Allowed status changes: `open` → `in_progress`, `waiting_on_customer`, `resolved`; `in_progress` → `waiting_on_customer`, `resolved`; `waiting_on_customer` → `in_progress`, `resolved`; `resolved` → `closed`, `in_progress`; `closed` → nothing (final) |

---

### Handover (T4–T7)

| ID | Criterion |
|---|---|
| T4 | A ticket is created with these reasons and default priorities: `not_found`=normal, `asked_for_human`=normal, `refund_review`=high, `safety`=urgent, `legal`=high, `chat_flagged`=high, `tool_error`=normal |
| T5 | A message asks for a human when it contains any of (case-insensitive, extra spaces OK): human · real person · talk to someone · talk to a person · customer care · manager · agent se baat · insaan se baat · kisi se baat · banday se baat |
| T6 | Every new ticket is triaged — category, priority, language, order ID, summary, needs a human. The higher of the T4 default priority and the triage priority is kept. If triage fails the ticket keeps its defaults and is never lost |
| T7 | A customer has at most one open ticket per order (or per reason when there is no order). A second handover about the same thing adds a note to the existing ticket and returns the same ticket number |

---

### Refunds (T8)

| ID | Criterion |
|---|---|
| T8 | Eligible refunds of Rs 1,000 or less are paid at once. Eligible refunds over Rs 1,000 create a staff review ticket. When staff approve a refund ticket, all refund rules are checked again before paying — if no longer eligible, nothing is paid and the reason is shown |

---

### What the customer sees (T9–T10)

| ID | Criterion |
|---|---|
| T9 | When a ticket is created the reply gives its number and status and says "Our team replies within 24 hours." |
| T10 | Customers can see their own tickets — number, status, summary, staff reply only. Never internal notes, never other customers' tickets |

---

### Staff desk (T11–T13)

| ID | Criterion |
|---|---|
| T11 | Staff can from the terminal: list open tickets (urgent first, then oldest first); view one ticket with all its details; reply to a ticket (status becomes `waiting_on_customer`); change a ticket's status (T3); approve or reject a refund ticket |
| T12 | New log events: `ticket_created`, `ticket_updated`, `escalated` (with reason), `refund_paid`, `refund_ticket` |
| T13 | Customers can never approve refunds or change a ticket's status — only staff via the terminal |

---

### Persistence (X3)

| ID | Criterion |
|---|---|
| X3 | When `db_path` is set, refunds persist in SQLite and survive a restart. Each item line can still only be refunded once after a restart (R13). Without `db_path`, Phase 1 in-memory behaviour is unchanged |

---

### Triage (R19–R23, X4)

| ID | Criterion |
|---|---|
| R19 | Triage reads one customer message and returns: category, priority, language, order ID, one-line summary, and whether a human must handle it |
| R20 | The order ID in triage is always in the form `QB-0001` or none. If the AI misses it but the message contains one, the one from the message is used |
| R21 | Safety words make priority `urgent` and need a human: fire, smoke, spark, sparks, shock, burn, burnt, poison, poisoning, vomit, vomiting, sick, hospital, aag, dhuan, dhuaan, bimar, bimaar, ulti |
| R22 | Legal or public complaint words make priority at least `high` and need a human: lawyer, wakeel, court, police, legal, viral, social media, facebook, tiktok |
| R23 | The triage summary is at most 120 characters |
| X4 | Triage is no longer a bonus — every new customer ticket is triaged |

---

## Files changed

| File | Change |
|---|---|
| `copilot/tickets.py` | New — ticket constants, handover detection, TicketDesk, approve/reject helpers |
| `copilot/triage.py` | New — triage model, priority rules, triage runner |
| `copilot/store.py` | Add optional `db_path` for SQLite refund persistence (X3) |
| `copilot/api.py` | Wire handover detection before agent runs; use real TicketDesk |
| `copilot/customer_agent.py` | Wire triage after ticket creation in tools |
| `copilot/cli.py` | Add staff terminal commands |
| `tests/test_tickets.py` | New — minimum 12 tests covering T1–T13 |

Phase 1 files (`agent.py`, `safety.py`, `logs.py`, `knowledge.py`) are **not touched**.
All 104 existing tests must stay green.
