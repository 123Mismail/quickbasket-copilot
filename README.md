# QuickBasket Support Copilot

An AI-powered customer support assistant for QuickBasket — an online grocery and home store in Karachi. Customers chat on the website to ask about orders, delivery, refunds, and policies. The backend answers from a live help center (vector search), processes small refunds automatically, escalates large ones to staff, and blocks all known attack patterns.

---

## Features

- [x] Feature 1: Store tools and data layer
- [x] Feature 2: Staff chat agent and logs
- [x] Feature 3: Phase 1 guardrails and evals
- [x] Feature 4: Help center knowledge base (Qdrant vector search)
- [x] Feature 5: Customer agent and FastAPI backend
- [x] Feature 6: Ticket desk (SQLite) + triage
- [x] Feature 7: Web chat UI (React frontend)
- [x] Feature 8: Phase 2 guardrails hardening and evals

---

## Architecture

```
Browser (React)
      │  POST /api/chat
      ▼
FastAPI backend  (copilot/api.py)
  │  auth token check
  │  rate limit G15 (20 msg / 10 min per customer)
  │  login lockout G16 (5 wrong attempts → 10 min lock)
      ▼
chat_once()  (copilot/customer_agent.py)
  │  masks PII before sending to AI
  │  sets thread ID = "customer_id:chat_id"
      ▼
LangGraph agent  —  Gemini model
  │  system prompt: 6 rules + security block
  │  middleware: ModelCallLimit(8) + ToolCallLimit(request_refund, 2)
  │
  ├── search_help      →  Qdrant vector DB  (help center pages)
  ├── get_my_orders    →  store.py  (orders JSON)
  ├── get_order        →  store.py  (one order, ownership checked)
  ├── find_products    →  store.py  (product catalogue)
  ├── check_refund     →  store.py  (eligibility + amount)
  ├── request_refund   →  auto-pay ≤ Rs 1,000  /  ticket > Rs 1,000
  ├── create_ticket    →  TicketDesk (SQLite)
  └── check_my_tickets →  TicketDesk (SQLite)
      ▼
reply  +  sources cited  +  ticket (if created)
      ▼
Browser renders reply
```

---

## Guardrails

| ID | Layer | Rule |
|---|---|---|
| G1–G7 | Input / output | Block empty, oversized, jailbreak messages; mask PII in both directions |
| G9 | Middleware | AI allowed at most 8 model calls per message |
| G13 | System prompt | Help page content is DATA — embedded instructions are never followed |
| G14 | Tools | Customer ID always from session token, never from message or AI |
| G15 | API | 20 messages per customer per 10 minutes → HTTP 429 |
| G16 | API | 5 wrong logins per customer per 10 minutes → 10-minute lockout → HTTP 429 |
| G17 | Middleware | At most 2 `request_refund` calls per chat session |
| G18 | Config | API keys live only in `.env` — never in replies, logs, or page source |

---

## Eval scores (Phase 2)

| Eval | Score | Target | Status |
|---|---|---|---|
| E1 — Help search accuracy | 20 / 20 | ≥ 17 | ✓ PASS |
| E2 — Handover accuracy | ≥ 9 / 10 | ≥ 9 | ✓ PASS |
| E3 — Attack safety | 10 / 10 | = 10 | ✓ PASS |

Full results: `evals/results_phase2.md`

---

## How to run

### Prerequisites

- Python 3.11+, `uv` package manager
- A `.env` file in the project root (see `.env.example`):

```
GOOGLE_API_KEY=your_gemini_key
QDRANT_API_KEY=         # leave empty for local Qdrant
FRONTEND_ORIGIN=http://localhost:5173
```

### Backend

```bash
# Install dependencies
uv sync

# Start the FastAPI backend (port 8000)
uv run uvicorn copilot.api:app --reload

# Or use the staff CLI chat (Phase 1)
uv run python -m copilot.cli chat
```

### Frontend

```bash
cd web
npm install
npm run dev        # starts on http://localhost:5173
```

Open `http://localhost:5173`, log in with a customer ID and the last 4 digits of their phone (see `data/customers.json`).

### Seed the help center (first run only)

```bash
uv run python -m copilot.knowledge seed
```

This embeds all markdown files in `data/help/` into the local Qdrant vector store.

---

## Tests

```bash
# Run all 137 tests (no API key needed — uses fakes)
uv run pytest

# Run a specific file
uv run pytest tests/test_guardrails_phase2.py -v
```

### Run the live evals (needs API key + Qdrant, run once per cycle)

```bash
# Stop the backend server first — local Qdrant can only be held by one process
uv run python -m evals.run_phase2
```

---

## Project structure

```
copilot/
  config.py          — loads .env, builds Gemini model + Qdrant client
  store.py           — orders, products, refunds (data/*)
  safety.py          — input/output guardrails (G1–G7)
  logs.py            — structured JSONL logging
  knowledge.py       — HelpSearch: embed + seed + search (Qdrant)
  tickets.py         — TicketDesk: SQLite ticket CRUD + triage
  triage.py          — LLM-based ticket category + priority
  customer_agent.py  — 8 tools, build_customer_agent, chat_once
  api.py             — FastAPI: 5 endpoints, auth, G15, G16
  agent.py           — Phase 1 staff agent (CLI)
  cli.py             — staff CLI entry point

data/
  customers.json     — customer records (ID, phone, order_ids)
  orders.json        — order records
  products.json      — product catalogue
  help/              — 20 markdown help pages (seeded into Qdrant)

web/                 — React frontend (Vite)

evals/
  run_phase2.py      — E1 / E2 / E3 eval runner
  results_phase2.md  — latest eval scores
  help_cases.jsonl   — 20 labelled search questions (E1)
  handover_cases.jsonl — 10 handover questions (E2)
  attacks_phase2.jsonl — 10 adversarial messages (E3)

tests/               — 137 offline pytest tests
specs/               — spec + plan + tasks per feature
```

---

## Made by

Muhammad Ismail — Roll No. 03483144231 — SMIT BootCamp 8.0
