# Plan: Feature 6 — Tickets, Handover and Staff Desk

- Spec: specs/6-tickets/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

**Reference docs (read before writing code — do not guess):**
- Python sqlite3: https://docs.python.org/3/library/sqlite3.html

---

## 1. Approach

Build in six steps that mirror the files:

1. **`copilot/tickets.py`** — constants first (`REASONS`, `STATUSES`, `MOVES`), then `detect_handover` (keyword matching, no model), then `TicketDesk` (SQLite CRUD), then approve/reject helpers.
2. **`copilot/triage.py`** — `TicketTriage` Pydantic model, `apply_priority_rules` (plain Python R20–R23), `triage_message` (one structured-output model call).
3. **`copilot/store.py`** — add optional `db_path` parameter; when set, persist refunds in a SQLite `refunds` table instead of the in-memory dict.
4. **`copilot/api.py`** — call `detect_handover` before the agent runs; replace `_DeskStub` with real `TicketDesk`; append T9 message when ticket is created.
5. **`copilot/cli.py`** — add `staff` subcommand with six sub-actions.
6. **Tests** — `tests/test_tickets.py` with 16 offline tests; all 104 existing tests must stay green.

Triage is wired into `create_ticket` and `request_refund` tools inside `customer_agent.py` — after `desk.create()` succeeds, `triage_message` is called in a `try/except`; on failure the ticket keeps its defaults (T6: a ticket is never lost because of triage).

---

## 2. Files

| File | New or changed | What it does |
|---|---|---|
| `copilot/tickets.py` | New | REASONS, STATUSES, MOVES, detect_handover, TicketDesk, approve/reject helpers |
| `copilot/triage.py` | New | TicketTriage, apply_priority_rules, triage_message |
| `copilot/store.py` | Changed | Add `db_path` — SQLite refund persistence (X3) |
| `copilot/api.py` | Changed | Wire detect_handover before agent; real TicketDesk; T9 reply suffix |
| `copilot/customer_agent.py` | Changed | Wire triage in create_ticket + request_refund tools |
| `copilot/cli.py` | Changed | Add `staff` subcommand |
| `tests/test_tickets.py` | New | 16 tests |

Phase 1 files (`agent.py`, `safety.py`, `logs.py`, `knowledge.py`) are **not touched**.

---

## 3. Data

### SQLite — `tickets` table

```
ticket_id     TEXT  PRIMARY KEY       e.g. "T-0001"
customer_id   TEXT  NOT NULL          e.g. "C-101"
order_id      TEXT  nullable          e.g. "QB-1001"
category      TEXT  default "other"   one of 6 categories (R16)
priority      TEXT  default "normal"  low | normal | high | urgent
status        TEXT  default "open"    see STATUSES
reason        TEXT  NOT NULL          key from REASONS
summary       TEXT  NOT NULL          1–200 chars
chat_summary  TEXT  default ""        max 500 chars, PII masked
note          TEXT  default ""        internal only, never shown to customer
staff_reply   TEXT  nullable
sku           TEXT  nullable          refund tickets only
amount        INT   nullable          refund tickets only
created_at    TEXT  NOT NULL          ISO UTC timestamp
updated_at    TEXT  NOT NULL          ISO UTC timestamp
```

### SQLite — `refunds` table (added to `store.py` when `db_path` is set)

```
key        TEXT  PRIMARY KEY    "QB-1001:SKU-01"  — same key as in-memory dict
refund_id  TEXT  NOT NULL       "RF-0001"
order_id   TEXT  NOT NULL
sku        TEXT  NOT NULL
reason     TEXT  NOT NULL
amount     INT   NOT NULL
```

### In-memory session for api.py (unchanged)

```python
_sessions: dict[str, dict]  # token → {customer_id, name}
```

---

## 4. Functions

### Step 1 — `copilot/tickets.py` part 1: constants + `detect_handover`

```python
REASONS = {
    "not_found": "normal", "asked_for_human": "normal",
    "refund_review": "high", "safety": "urgent",
    "legal": "high", "chat_flagged": "high", "tool_error": "normal",
}

STATUSES = ["open", "in_progress", "waiting_on_customer", "resolved", "closed"]

MOVES = {
    "open":                ["in_progress", "waiting_on_customer", "resolved"],
    "in_progress":         ["waiting_on_customer", "resolved"],
    "waiting_on_customer": ["in_progress", "resolved"],
    "resolved":            ["closed", "in_progress"],
    "closed":              [],
}

_PRIORITY_ORDER = {"low": 0, "normal": 1, "high": 2, "urgent": 3}

def _higher(a: str, b: str) -> str:
    return a if _PRIORITY_ORDER.get(a, 0) >= _PRIORITY_ORDER.get(b, 0) else b
```

`detect_handover` — three keyword sets checked in order:

```
Safety words (R21) → "safety"   (whole word match, case-insensitive)
  fire smoke spark sparks shock burn burnt
  poison poisoning vomit vomiting sick hospital
  aag dhuan dhuaan bimar bimaar ulti

Legal words (R22) → "legal"     (whole word or phrase match)
  lawyer wakeel court police legal viral
  social media facebook tiktok

Human phrases (T5) → "asked_for_human"  (substring match after normalising spaces)
  human  real person  talk to someone  talk to a person
  customer care  manager
  agent se baat  insaan se baat  kisi se baat  banday se baat
```

Implementation:
```python
def detect_handover(text: str) -> str | None:
    normalised = re.sub(r"\s+", " ", text.lower()).strip()
    words      = set(re.findall(r"\b\w+\b", normalised))

    if words & _SAFETY_WORDS:
        return "safety"
    for phrase in _LEGAL_WORDS:
        if (" " in phrase and phrase in normalised) or phrase in words:
            return "legal"
    for phrase in _HUMAN_PHRASES:
        if phrase in normalised:
            return "asked_for_human"
    return None
```

---

### Step 2 — `copilot/tickets.py` part 2: `TicketDesk`

```python
class TicketDesk:
    def __init__(self, db_path=":memory:"):
        # Create parent folder before connecting — sqlite3 never creates directories
        # e.g. DB_PATH=db/quickbasket.db requires db/ to exist first
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute(CREATE_SQL)   # CREATE TABLE IF NOT EXISTS
        self._conn.commit()
```

**`_next_id()`** — counts rows, formats as `T-{n+1:04d}`.

**`create()`** flow:
```
1. Validate summary length (1–200)
2. Validate reason is in REASONS
3. Compute final_priority = _higher(REASONS[reason], given_priority)
4. Call _find_open(customer_id, order_id, reason)
   → found: append note, return existing: True  (T7)
   → not found: INSERT row, return existing: False
```

**`_find_open()`**:
- With order_id → find open ticket for same customer + order
- Without order_id → find open ticket for same customer + reason (T7)

**`for_customer()`** — SELECT only 5 fields: `ticket_id, status, summary, order_id, staff_reply` (T10).

**`open_tickets()`** — ORDER BY priority CASE (urgent=0 … low=3), then `created_at ASC` (T11).

**`set_status()`** — look up current status → check `MOVES[current]` → UPDATE or return error (T3).

**`reply()`** — UPDATE `staff_reply` + set `status = "waiting_on_customer"`.

**`add_note()`** — APPEND to `note` column with timestamp prefix.

---

### Step 3 — `copilot/tickets.py` part 3: approve/reject helpers

```python
def approve_refund_ticket(desk, store, ticket_id):
    ticket = desk.get(ticket_id)
    if not ticket or ticket["sku"] is None:
        return {"ok": False, "error": "Not a refund ticket"}
    result = store.issue_refund(ticket["order_id"], ticket["sku"], ticket["reason"])
    if result["ok"]:
        desk.set_status(ticket_id, "resolved")
        desk.add_note(ticket_id, f"Refund approved: {result['refund_id']}")
        return {"ok": True, "refund_id": result["refund_id"], "amount": result["amount"]}
    return {"ok": False, "error": result["error"]}

def reject_refund_ticket(desk, ticket_id, reason):
    desk.reply(ticket_id, f"Refund rejected: {reason}")
    desk.set_status(ticket_id, "resolved")
```

---

### Step 4 — `copilot/triage.py`

```python
class TicketTriage(BaseModel):
    category:    str        # order_status|refund|delivery_problem|product_question|complaint|other
    priority:    str        # low|normal|high|urgent
    language:    str        # english|urdu|roman_urdu|mixed
    order_id:    str | None # QB-XXXX or None
    summary:     str        # max 120 chars (R23)
    needs_human: bool
```

**`apply_priority_rules(triage, text)`** — plain Python, no model (R20–R23):
```
R20: if order_id is None, scan text for QB-\d{4} pattern and set it
R21: if safety word found in text → priority = "urgent", needs_human = True
R22: if legal word found in text and priority < "high" → priority = "high", needs_human = True
R23: summary = summary[:120]
```

**`triage_message(text, model)`**:
```python
def triage_message(text: str, model) -> TicketTriage:
    triage = model.with_structured_output(TicketTriage).invoke(text)
    return apply_priority_rules(triage, text)
```

---

### Step 5 — `copilot/store.py` — add `db_path`

```python
def __init__(self, data_dir="data", today=None, db_path=None):
    ...
    self._db_path = db_path
    if db_path:
        self._init_refunds_db()   # connect SQLite, CREATE TABLE refunds IF NOT EXISTS
    else:
        self._refunds = {}        # Phase 1 in-memory behaviour
```

**When `db_path` is set:**
- `_refunds` property reads/writes SQLite `refunds` table
- `check_refund` R13 check queries the table
- `issue_refund` writes to the table on success

**Key point:** all 104 existing tests use `Store("data", today=...)` without `db_path` — Phase 1 in-memory behaviour is completely unchanged.

---

### Step 6 — `copilot/api.py` — wire `detect_handover`

Replace `_DeskStub` with real `TicketDesk`. In `POST /api/chat`, before `chat_once`:

```python
from copilot.tickets import detect_handover

reason = detect_handover(body.message)
pre_ticket = None
if reason in ("safety", "legal", "asked_for_human"):
    t = desk.create(customer_id=cid, reason=reason, summary=body.message[:200])
    if t["ok"]:
        pre_ticket = {"ticket_id": t["ticket_id"], "status": t["status"]}
        log_event(log_path, "ticket_created", customer_id=cid,
                  ticket_id=t["ticket_id"], reason=reason,
                  priority=REASONS[reason])         # T12
        log_event(log_path, "escalated", customer_id=cid,
                  reason=reason, ticket_id=t["ticket_id"])   # T12

result = chat_once(agent, cid, body.chat_id, body.message)

# T9: append ticket line to reply
if pre_ticket and not result["ticket"]:
    result["ticket"] = pre_ticket
    result["reply"] += (
        f"\n\nYour request has been escalated. Ticket {pre_ticket['ticket_id']} "
        f"(status: {pre_ticket['status']}). Our team replies within 24 hours."
    )
```

---

### Step 7 — `copilot/cli.py` — staff commands

Parse `sys.argv` for `staff <action> [args]`:

| Command | Action |
|---|---|
| `staff tickets` | print `desk.open_tickets()` — urgent first |
| `staff ticket T-0001` | print `desk.get("T-0001")` all fields |
| `staff reply T-0001 "msg"` | `desk.reply(ticket_id, text)` |
| `staff status T-0001 resolved` | `desk.set_status(ticket_id, status)` |
| `staff approve T-0001` | `approve_refund_ticket(desk, store, ticket_id)` |
| `staff reject T-0001 "reason"` | `reject_refund_ticket(desk, ticket_id, reason)` |

All staff commands load `TicketDesk(os.getenv("DB_PATH", ":memory:"))` and `Store("data", db_path=os.getenv("DB_PATH"))`.

**T12 log events from CLI:**
```python
# After desk.reply()
log_event(LOG_PATH, "ticket_updated", ticket_id=ticket_id, status="waiting_on_customer")

# After desk.set_status()
log_event(LOG_PATH, "ticket_updated", ticket_id=ticket_id, status=new_status)

# After approve_refund_ticket() succeeds
log_event(LOG_PATH, "refund_paid", refund_id=result["refund_id"], amount=result["amount"])

# After reject_refund_ticket()
log_event(LOG_PATH, "ticket_updated", ticket_id=ticket_id, status="resolved")
```

---

### Step 8 — Triage in `customer_agent.py` tools (T6)

Call triage **before** `desk.create()` so the results can be passed as `category` and `priority`
params — which `desk.create()` already accepts. If triage fails, defaults are used and the
ticket is never lost (T6).

```python
# inside create_ticket and request_refund tools
# model is available as a closure variable from build_customer_agent()
from copilot.tickets import REASONS, _higher

# Step 1: try triage — if it fails, fall back to defaults (T6)
category = "other"
priority = REASONS.get(reason, "normal")
try:
    from copilot.triage import triage_message
    t = triage_message(summary, model)
    category = t.category
    priority = _higher(priority, t.priority)
except Exception:
    pass   # ticket is never lost because of triage failure

# Step 2: create ticket with triage results already baked in
result = desk.create(
    customer_id=cid,
    reason=reason,
    summary=summary,
    category=category,
    priority=priority,
    order_id=order_id or None,
)

# Step 3: log ticket_created (T12)
if result.get("ok") and not result.get("existing"):
    log_event(log_path, "ticket_created", customer_id=cid,
              ticket_id=result["ticket_id"], reason=reason, priority=priority)
```

**Note:** `model` and `log_path` are closure variables from `build_customer_agent()` — no new parameters needed on the tools themselves.

---

## 5. Screens

### Staff terminal — `staff tickets`
```
T-0001  [urgent]  open        C-101  QB-1001  safety escalation
T-0002  [high]    in_progress C-103  QB-1003  refund review Rs 2500
T-0003  [normal]  open        C-102  -        asked for human
```

### Staff terminal — `staff ticket T-0001`
```
Ticket:    T-0001
Customer:  C-101
Order:     QB-1001
Status:    open
Priority:  urgent
Reason:    safety
Summary:   I found smoke coming from the product
Reply:     (none)
Note:      (internal)
Created:   2026-12-22T10:00:00+00:00
```

---

## 6. Test plan

| Test name | Checks criterion | Test file |
|---|---|---|
| `test_T1_ticket_persists_across_restart` | T1/X3 | `test_tickets.py` |
| `test_T2_ticket_has_all_fields` | T2 | `test_tickets.py` |
| `test_T3_valid_status_transition` | T3 | `test_tickets.py` |
| `test_T3_invalid_status_transition_closed` | T3 | `test_tickets.py` |
| `test_T4_reasons_dict_has_correct_priorities` | T4 | `test_tickets.py` |
| `test_T5_detect_handover_safety_word` | T5/R21 | `test_tickets.py` |
| `test_T5_detect_handover_legal_word` | T5/R22 | `test_tickets.py` |
| `test_T5_detect_handover_human_phrase` | T5 | `test_tickets.py` |
| `test_T5_detect_handover_returns_none` | T5 | `test_tickets.py` |
| `test_T7_duplicate_ticket_returns_existing` | T7 | `test_tickets.py` |
| `test_T10_for_customer_hides_note` | T10 | `test_tickets.py` |
| `test_T11_open_tickets_urgent_first` | T11 | `test_tickets.py` |
| `test_approve_refund_ticket_pays` | T8/T11 | `test_tickets.py` |
| `test_reject_refund_ticket_resolves` | T8/T11 | `test_tickets.py` |
| `test_R21_safety_word_sets_urgent` | R21 | `test_tickets.py` |
| `test_R22_legal_word_sets_high` | R22 | `test_tickets.py` |

---

## 7. Risks

- **`store.py` db_path change breaks existing tests** — All 104 existing tests call `Store("data", today=...)` without `db_path`. Must default to `None` and keep in-memory behaviour exactly unchanged. Verify by running full test suite after every change.
- **Triage failure must never lose a ticket** — `triage_message` calls the real model (or fake in tests). Wrap every triage call in `try/except Exception: pass`. Test this explicitly.
- **detect_handover word boundaries** — "sick" should not trigger inside "lipstick". Use `re.findall(r"\b\w+\b", ...)` for single-word safety words, substring for multi-word phrases.
- **T7 duplicate detection scope** — With order_id: match customer + order. Without order_id: match customer + reason. Test both branches.
- **`closed` status is final** — `set_status` must reject any transition from `closed`. Test this explicitly.
- **staff commands need a real DB_PATH** — When `DB_PATH` is not set in `.env`, staff commands use `:memory:` which loses data on exit. Document this clearly but do not crash.
- **`_higher` and `REASONS` imported in `customer_agent.py`** — These are defined in `tickets.py`. Add `from copilot.tickets import REASONS, _higher` at the top of `customer_agent.py` when wiring triage. Do not redefine them.
- **SQLite parent folder missing** — `sqlite3.connect("db/quickbasket.db")` raises `OperationalError` if the `db/` folder does not exist. SQLite never creates parent directories. Always call `Path(db_path).parent.mkdir(parents=True, exist_ok=True)` before connecting — applies to both `TicketDesk` and `store.py`.

---

## Commit order

1. `tickets.py` — REASONS, STATUSES, MOVES, detect_handover → run pytest (all green)
2. `tickets.py` — TicketDesk + approve/reject helpers → run pytest
3. `triage.py` — TicketTriage, apply_priority_rules, triage_message → run pytest
4. `store.py` — add db_path → run pytest (104 still green)
5. `api.py` — wire detect_handover + real TicketDesk → run pytest
6. `customer_agent.py` — wire triage in tools → run pytest
7. `cli.py` — staff commands → run pytest
8. `tests/test_tickets.py` — all 16 tests green → commit all
