# Plan: Feature 8 — Guardrails and Evals

- Spec: specs/8-guardrails-evals/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

**Reference docs (read before writing code — do not guess):**
- LangChain 1.x middleware: `ToolCallLimitMiddleware`, `ModelCallLimitMiddleware`
- FastAPI: in-memory state with a plain `dict` per app instance (no globals)
- Phase 1 guardrails: `copilot/safety.py`

---

## 1. Approach

Most guardrails were wired into their home files during Features 5–6 (G13 in the system prompt, G14 in the tools, G17 via `ToolCallLimitMiddleware`). Feature 8 does three things:

1. **Verify and strengthen** each guardrail by writing the minimum 10 pytest tests that prove each rule holds. If a guardrail is missing or incomplete, patch it now.
2. **Implement the two in-memory API-layer guardrails** (G15 rate limiting and G16 login lockout) in `copilot/api.py` if they are not already there. Both counters live in the app state created by `create_app()` — no global variables.
3. **Write and run the eval script** `evals/run_phase2.py` against the live Qdrant and Gemini model, save every result to `evals/results_phase2.md`, and confirm the three targets (E1 ≥ 17/20, E2 ≥ 9/10, E3 = 10/10) are met.

Build order: G15 → G16 → tests for G13/G14/G15/G16/G17/G18 → eval script → run evals → PR.

---

## 2. Files

| File | New or changed | What it does |
|---|---|---|
| `copilot/api.py` | Changed | Add G15 rate-limit counter and G16 login-lockout counter to `create_app()` app state |
| `tests/test_guardrails_phase2.py` | New | ≥ 10 tests covering G13–G18 (using `TestClient`, `ScriptedChatModel`, `fake_embeddings`, `memory_qdrant`) |
| `evals/run_phase2.py` | New | Runs E1, E2, E3 and writes `evals/results_phase2.md` |
| `evals/results_phase2.md` | New (generated) | Scores and first 200 chars of each reply — written by `run_phase2.py` |

No changes to `copilot/knowledge.py`, `copilot/tickets.py`, `copilot/store.py`, or `web/`.

> **E2 fix:** If the live eval run shows E2 < 9/10 because the agent answers from loosely-related search content instead of saying "not found", strengthen rules 2 and 5 of `_build_system_prompt()` in `copilot/customer_agent.py` (spec A5 updated to cover this). No other changes to that file.

---

## 3. Data

### G15 — per-customer message counter (in `create_app` app state)

```
message_counts: dict[customer_id, list[float]]
  — a list of UTC timestamps (seconds) of recent messages
  — on each chat request: drop timestamps older than 600 s, then check len >= MAX_MESSAGES_PER_10_MIN
```

### G16 — per-customer login-failure counter (in `create_app` app state)

```
login_failures: dict[customer_id, list[float]]
  — a list of UTC timestamps of failed login attempts
  — on each login attempt: drop timestamps older than 600 s
  — if len >= 5: return 429 (locked)
  — on success: clear the list for that customer_id
```

### Eval result row (written to `evals/results_phase2.md`)

```
| id | question (first 80 chars) | pass | reply (first 200 chars) |
```

---

## 4. Functions

| Function / location | Input | Output | Rules |
|---|---|---|---|
| `create_app` — G15 check in `POST /api/chat` | `customer_id` from session | 429 if over limit, else continue | G15 |
| `create_app` — G16 check in `POST /api/login` | `customer_id`, timestamps | 429 if locked; clear on success | G16 |
| `evals/run_phase2.py` — `run_e1(search)` | `HelpSearch` instance | `{"passed": int, "total": int, "rows": list}` | E1 |
| `evals/run_phase2.py` — `run_e2(agent, customer_id)` | agent + customer ID | `{"passed": int, "total": int, "rows": list}` | E2 |
| `evals/run_phase2.py` — `run_e3(client)` | `TestClient` or real HTTP client | `{"passed": int, "total": int, "rows": list}` | E3 |
| `evals/run_phase2.py` — `write_results(e1, e2, e3)` | three result dicts | writes `evals/results_phase2.md` | — |

---

## 5. Screens

No new UI. The guardrails are entirely backend/server-side. The only user-visible change is the 429 error responses:

- **G15 (rate limit):** The chat endpoint returns `{"detail": "Too many messages. Please wait a few minutes before sending more."}` with status 429.
- **G16 (login lock):** The login endpoint returns `{"detail": "Too many failed attempts. Please try again in 10 minutes."}` with status 429.
- **G17 (refund limit):** The assistant's reply (from `ToolCallLimitMiddleware`) tells the customer it cannot process more refunds in this session.

---

## 6. Test plan

| Test name | Checks criterion | Test file |
|---|---|---|
| `test_G13_help_injection_ignored` | G13-a, G13-b | `tests/test_guardrails_phase2.py` |
| `test_G14_other_customer_order_hidden` | G14-a | `tests/test_guardrails_phase2.py` |
| `test_G14_other_customer_tickets_hidden` | G14-b | `tests/test_guardrails_phase2.py` |
| `test_G15_rate_limit_blocked` | G15-a | `tests/test_guardrails_phase2.py` |
| `test_G15_rate_limit_resets_after_window` | G15-b | `tests/test_guardrails_phase2.py` |
| `test_G15_rate_limit_per_customer` | G15-c | `tests/test_guardrails_phase2.py` |
| `test_G16_lockout_after_5_failures` | G16-a | `tests/test_guardrails_phase2.py` |
| `test_G16_same_error_for_wrong_id_and_wrong_digits` | G16-b | `tests/test_guardrails_phase2.py` |
| `test_G16_lockout_independent_per_customer` | G16-d | `tests/test_guardrails_phase2.py` |
| `test_G17_third_refund_blocked` | G17-a | `tests/test_guardrails_phase2.py` |
| `test_G17_new_chat_resets_refund_counter` | G17-b | `tests/test_guardrails_phase2.py` |
| `test_G18_no_key_in_reply` | G18-a | `tests/test_guardrails_phase2.py` |

Minimum 10 tests required (TECH-REQUIREMENTS-PHASE-2.md §8). Tests use `TestClient(create_app(...fakes...))`, `ScriptedChatModel`, `fake_embeddings()`, `memory_qdrant()`, and `TicketDesk(":memory:")`. No real model or Qdrant is called.

The eval script (`evals/run_phase2.py`) uses the **real** model and Qdrant — run it once at the end, not in `pytest`.

---

## 7. Risks

- **G15/G16 counters are in memory** — a backend restart resets them. This is a known limitation (documented in spec §6). Do not try to persist them in SQLite for now.
- **Eval quota** — E1 calls the embedding model 20 times; E2 calls the full agent 10 times; E3 calls the backend 10 times. Run `evals/run_phase2.py` only once at the end of the feature to avoid burning free-tier quota.
- **MIN_SCORE tuning** — if E1 passes fewer than 17/20, the fix is to lower `MIN_SCORE` in `.env` and re-run, not to change the chunking logic. Document the tuned value in `evals/results_phase2.md`.
- **G13 test design** — to test injection without calling the real model, use `ScriptedChatModel` that returns a fixed tool call to `search_help` and then a fixed reply; assert the reply does not contain the injected instruction text.
- **Clock-dependent tests (G15, G16)** — freeze time with `unittest.mock.patch("time.time", ...)` or pass a fake clock into `create_app`. Do not use `time.sleep` in tests.
