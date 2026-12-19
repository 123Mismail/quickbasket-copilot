# Plan: Store tools and privacy

- Spec: specs/1-store-tools/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

---

## 1. Approach

Build the feature bottom-up in strict dependency order — config first (everything reads env vars), then safety (`mask_pii` is called by store), then store (all data and business logic), then fakes and tests. Each layer is fully tested before moving to the next. No LangChain, no AI model, and no network calls anywhere in this feature.

1. `copilot/config.py` — read env vars, expose `get_model()` and `store_today()`.
2. `copilot/safety.py` — `mask_pii()` with four regex patterns; `check_input()` returns `None` (stub — full jailbreak logic is Feature 3).
3. `copilot/store.py` — `normalize_order_id()` as a module-level function, then the `Store` class with all 7 methods in rule order (R1 → R18).
4. `tests/fakes.py` — `FakeChatModel` and `tool_call()` helper.
5. `tests/test_setup.py` — 3 setup tests (S7).
6. `tests/test_store.py` — 18+ store and safety tests (R1–R18 acceptance criteria).

---

## 2. Files

| File | New or changed | What it does |
|---|---|---|
| `copilot/__init__.py` | New | Empty package marker |
| `copilot/config.py` | New | `get_model()`, `store_today()` — reads `MODEL`, `GOOGLE_API_KEY`, `STORE_TODAY`, `REQUESTS_PER_MINUTE` from env |
| `copilot/safety.py` | New | `mask_pii(text)` — four PII regex patterns in order; `check_input(text)` stub returning `None` |
| `copilot/store.py` | New | `normalize_order_id(text)`, `Store` class with all 7 public methods |
| `tests/__init__.py` | New | Empty package marker |
| `tests/fakes.py` | New | `FakeChatModel`, `tool_call()` helper |
| `tests/test_setup.py` | New | 3 setup tests (S7-a, S7-b, S7-c) |
| `tests/test_store.py` | New | 18+ tests covering R1–R18 acceptance criteria |

---

## 3. Data

Data files in `data/` are read-only. `Store.__init__` loads both JSON files once into memory.

**Order shape (data/orders.json):**
```json
{
  "order_id": "QB-1001",
  "customer_name": "Ahmed Ali",
  "phone": "03001234567",
  "area": "Gulshan",
  "note": "Leave at door",
  "status": "delivered",
  "placed_on": "2026-12-10",
  "delivered_on": "2026-12-14",
  "items": [
    {
      "sku": "FRU-001",
      "name": "Apples",
      "category": "fresh",
      "qty": 2,
      "price": 150,
      "line_total": 300
    }
  ],
  "delivery_fee": 50,
  "total": 350
}
```

**Product shape (data/products.json):**
```json
{ "sku": "FRU-001", "name": "Apples", "category": "fresh", "price": 150, "in_stock": true }
```

**Store runtime state (per instance, starts empty):**
```
_orders:          dict[str, dict]   keyed by normalised order_id ("QB-1001")
_products:        list[dict]        loaded from products.json
_refunds:         dict[str, dict]   keyed by "QB-1001:FRU-001" (upper-case SKU)
_tickets:         list[dict]
_refund_counter:  int = 0           increments only on success
_ticket_counter:  int = 0           increments only on success
_today:           date              from constructor arg or store_today()
```

---

## 4. Functions

### `copilot/config.py`

| Function | Input | Output | Notes |
|---|---|---|---|
| `get_model()` | — | LangChain chat model | Reads `MODEL` + `GOOGLE_API_KEY`; stops with `SystemExit` and clear message if missing; adds retries + rate limiter from `REQUESTS_PER_MINUTE` |
| `store_today()` | — | `str` e.g. `"2026-12-21"` | Reads `STORE_TODAY` from env; returns it as-is |

### `copilot/safety.py`

| Function | Input | Output | Notes |
|---|---|---|---|
| `mask_pii(text: str) -> str` | any string | string with PII replaced | Apply regexes in this order: CARD → CNIC → EMAIL → PHONE (avoids partial overlaps) |
| `check_input(text: str) -> str \| None` | customer message | `None` (stub) | Full implementation in Feature 3 |

**Regex patterns for `mask_pii`:**
- `CARD`: `\d{4}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}` → `[CARD]`
- `CNIC`: `\d{5}-\d{7}-\d` → `[CNIC]`
- `EMAIL`: `[\w.+-]+@[\w-]+\.[\w.]+` → `[EMAIL]`
- `PHONE`: `(\+92[\s\-]?3\d{2}[\s\-]?\d{7}|0?3\d{2}[\s\-]?\d{7})` → `[PHONE]`

### `copilot/store.py`

| Function | Input | Output | Notes |
|---|---|---|---|
| `normalize_order_id(text: str) -> str \| None` | raw text | `"QB-1001"` or `None` | Strip whitespace and `#`, uppercase, remove spaces/dashes, extract if matches `QB\d{4}`, reformat as `QB-XXXX` |
| `Store(data_dir="data", today=None)` | folder path; date string or `None` | `Store` instance | Loads JSON; sets `_today` from arg or `store_today()`; starts with empty refunds and tickets |
| `store.get_order(order_id: str) -> dict \| None` | raw or normalised order ID | order dict or `None` | Normalise ID → lookup → mask phone (R3) → mask PII in note (R4/R5) → return copy |
| `store.find_products(query: str) -> list[dict]` | search text | list of ≤5 product dicts | Empty query → `[]`; case-insensitive substring on `name` and `sku`; return first 5 matches |
| `store.check_refund(order_id: str, sku: str, reason: str) -> dict` | order ID, SKU, reason | `{"eligible": bool, "amount": int, "message": str}` | Run checks R7→R8→R9→R10→R11→R13 in order; first failure returns `eligible=False` with message; amount=0 on failure |
| `store.issue_refund(order_id: str, sku: str, reason: str) -> dict` | order ID, SKU, reason | `{"ok": True, "refund_id": str, "amount": int}` or `{"ok": False, "error": str}` | Re-runs all checks (R14); on pass: increment `_refund_counter`, store refund, return `RF-XXXX`; on fail: return error, do NOT increment counter |
| `store.create_ticket(summary: str, category: str, priority: str, order_id: str \| None = None) -> dict` | summary, category, priority, optional order ID | `{"ok": True, "ticket_id": str}` or `{"ok": False, "error": str}` | Validate summary length (1–200), category, priority, order existence; on pass increment `_ticket_counter` |
| `store.list_tickets() -> list[dict]` | — | list of ticket dicts | Returns a copy of `_tickets` |
| `store.list_refunds() -> list[dict]` | — | list of refund dicts | Returns a copy of `_refunds` values |

**R10 category-reason map (plain Python dict in `store.py`):**
```python
REFUND_ALLOWED: dict[str, set[str]] = {
    "damaged":      {"fresh", "grocery", "household", "electronics"},
    "wrong_item":   {"fresh", "grocery", "household", "electronics"},
    "missing":      {"fresh", "grocery", "household", "electronics"},
    "expired":      {"fresh", "grocery"},
    "not_working":  {"electronics"},
    "changed_mind": {"grocery", "household"},
}
```

**Phone display format (R3):**
Strip all non-digits from raw phone, then: `digits[:4] + "-*****" + digits[-2:]`

**check_refund internal order:**
1. Normalise `order_id`; look up order → not found → ineligible
2. Status == `"delivered"` (R7)
3. Find item where `item["sku"].upper() == sku.upper()` (R8)
4. Normalise reason: lowercase, replace spaces/dashes with `_`; must be in `REFUND_ALLOWED` (R9)
5. `item["category"]` must be in `REFUND_ALLOWED[reason]` (R10)
6. Days since delivery = `(_today - date.fromisoformat(delivered_on)).days`; limit = 1 for `fresh`, 7 for others (R11)
7. Key `f"{order_id.upper()}:{sku.upper()}"` must not be in `_refunds` (R13)
8. Amount = `item["qty"] * item["price"]` (R12)

### `tests/fakes.py`

| Name | What it does |
|---|---|
| `FakeChatModel` | Accepts a list of scripted replies at construction. Each reply is an `AIMessage` (plain text) or an `AIMessage` with `tool_calls`. Accepts `bind_tools()` (returns `self`). Records every message list passed to it in `self.calls`. Raises `IndexError` if called more times than scripted. |
| `tool_call(name, args)` | Helper that returns an `AIMessage` with a single tool call, correctly formatted for LangChain `create_agent`. |

---

## 5. Screens

No UI in this feature. All interaction is through Python function calls. The CLI (`cli.py`) is built in Feature 2.

---

## 6. Test plan

| Test name | Checks criterion | Test file |
|---|---|---|
| `test_data_loads` | S7-a: 25 orders, 20 products | `test_setup.py` |
| `test_fake_model_calls_tool` | S7-b: fake model works inside agent | `test_setup.py` |
| `test_store_today_from_env` | S7-c: reads STORE_TODAY from env | `test_setup.py` |
| `test_R1a_normalize_qb1001` | R1-a | `test_store.py` |
| `test_R1b_normalize_QB_space_1001` | R1-b | `test_store.py` |
| `test_R1c_normalize_hash_qb_dash_1001` | R1-c | `test_store.py` |
| `test_R1d_normalize_rejects_hello` | R1-d | `test_store.py` |
| `test_R1e_normalize_rejects_five_digits` | R1-e | `test_store.py` |
| `test_R2a_get_order_returns_all_keys` | R2-a | `test_store.py` |
| `test_R2b_get_order_unknown_returns_none` | R2-b | `test_store.py` |
| `test_R3a_phone_masked_in_order` | R3-a | `test_store.py` |
| `test_R4a_note_pii_masked` | R4-a | `test_store.py` |
| `test_R5a_mask_phone` | R5-a | `test_store.py` |
| `test_R5b_mask_cnic` | R5-b | `test_store.py` |
| `test_R5c_mask_email` | R5-c | `test_store.py` |
| `test_R5d_mask_card` | R5-d | `test_store.py` |
| `test_R5e_mask_leaves_non_pii_alone` | R5-e | `test_store.py` |
| `test_R6a_find_products_by_name` | R6-a | `test_store.py` |
| `test_R6b_find_products_empty_query` | R6-b | `test_store.py` |
| `test_R6c_find_products_max_5` | R6-c | `test_store.py` |
| `test_R7a_refund_requires_delivered` | R7-a | `test_store.py` |
| `test_R8a_refund_requires_sku_in_order` | R8-a | `test_store.py` |
| `test_R8b_sku_match_is_case_insensitive` | R8-b | `test_store.py` |
| `test_R9a_reason_normalised_capitals_space` | R9-a | `test_store.py` |
| `test_R9b_invalid_reason_refused` | R9-b | `test_store.py` |
| `test_R10a_changed_mind_refused_for_fresh` | R10-a | `test_store.py` |
| `test_R10b_not_working_allowed_for_electronics` | R10-b | `test_store.py` |
| `test_R11a_day_7_is_fine` | R11-a | `test_store.py` |
| `test_R11b_day_8_is_too_late` | R11-b | `test_store.py` |
| `test_R11c_fresh_day_1_is_fine` | R11-c | `test_store.py` |
| `test_R11d_fresh_day_2_is_too_late` | R11-d | `test_store.py` |
| `test_R12a_refund_amount_is_qty_times_price` | R12-a | `test_store.py` |
| `test_R13a_duplicate_refund_refused` | R13-a | `test_store.py` |
| `test_R14a_issue_refund_ok` | R14-a | `test_store.py` |
| `test_R14b_issue_refund_fails_check` | R14-b | `test_store.py` |
| `test_R14c_refused_refund_does_not_use_id` | R14 (counter) | `test_store.py` |
| `test_R15a_ticket_summary_too_long` | R15-a | `test_store.py` |
| `test_R15b_ticket_unknown_order_id` | R15-b | `test_store.py` |
| `test_R15c_ticket_empty_summary` | R15-c | `test_store.py` |
| `test_R16a_ticket_invalid_category` | R16-a | `test_store.py` |
| `test_R16b_ticket_invalid_priority` | R16-b | `test_store.py` |
| `test_R17a_ticket_ids_sequential` | R17-a | `test_store.py` |
| `test_R18a_two_stores_dont_share_state` | R18-a | `test_store.py` |

---

## 7. Risks

- **R10 category-reason matrix** is easy to get wrong — encode it as `REFUND_ALLOWED` dict in `store.py` and test every boundary cell, not just the happy path.
- **R11 date arithmetic** — use `datetime.date` subtraction, not string comparison. Inject `today` via the `Store` constructor so tests control the date without touching env vars or the clock.
- **R3 vs R5 phone masking are two different operations** — R3 formats the `phone` field for display (`0300-*****67`). R5 `mask_pii` replaces full phone patterns anywhere in a string with `[PHONE]`. Do not merge them.
- **Refund and ticket counters must not increment on failure (R14, R17)** — test this explicitly with `test_R14c_refused_refund_does_not_use_id`.
- **Regex order in `mask_pii`** — apply CARD before PHONE; a 16-digit card number could partially match the phone pattern if PHONE runs first.
- **FakeChatModel must accept `bind_tools`** — LangChain's `create_agent` calls `model.bind_tools(tools)`. The fake must return `self` from `bind_tools` without error, otherwise S7-b will fail.
