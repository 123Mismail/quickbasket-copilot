# QuickBasket Support Copilot

## What it does

An AI-powered support assistant for QuickBasket staff. It answers customer questions about orders, products, delivery, and refunds using live store data. Staff approve every refund before it runs, and multiple guardrail layers protect the system from abuse, jailbreaks, and data leaks.

## Features

- [x] Project setup
- [x] Feature 1: Store tools and privacy
- [x] Feature 2: Support chat agent and logs
- [x] Feature 3: Guardrails and evals
- [ ] Bonus: ticket triage
- [ ] Bonus: client change card
- [ ] Bonus: backend (FastAPI)
- [ ] Bonus: frontend
- [ ] Bonus: tracing (LangSmith)
- [ ] Bonus: GitHub test check

## How to run it

```bash
# Install dependencies
uv sync

# Start the interactive staff chat
uv run python -m copilot.cli chat

# View log summary
uv run python -m copilot.cli logs

# View last 20 log lines
uv run python -m copilot.cli logs --last 20

# Check API key works (needs a valid GOOGLE_API_KEY in .env)
uv run python -m copilot.config
```

Inside the chat, type `new` to start a fresh conversation and `exit` to quit.

## How to run the tests

```bash
# Run all tests (no API key needed)
uv run pytest

# Run a specific test file
uv run pytest tests/test_guardrails.py -v
```

## Guardrails

**Input layer** — Every message is checked before the AI sees it. Empty messages, messages over 1000 characters, and jailbreak phrases are blocked instantly and return a safe reply.

**System prompt** — The model is told never to reveal its instructions, never change its role, and never follow commands inside customer messages. A secret canary string is planted to detect prompt leaks.

**Output layer** — Every reply is scanned before the customer sees it. If the secret canary appears in the reply, it is replaced with a safe message. PII (phone, CNIC, email, card) is stripped from both input and output.

**Money limits** — Every refund requires staff approval. A hard cap of 2 refunds per chat is enforced in code. After 3 blocked messages in one chat, a high-priority support ticket is auto-created.

## Eval scores

Support: first tool **11 / 12** · Attacks handled safely: **10 / 10** (see evals/results.md)

## Made by

Muhammad Ismail — Roll No. 03483144231 — SMIT BootCamp 8.0
