# QuickBasket Support Copilot

<!-- Fill this in at the end. Keep it short. -->

## What it does
Write 2 or 3 lines.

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
┌─────────────┬────────────────────────────────┐
  │    What     │            Command             │
  ├─────────────┼────────────────────────────────┤
  │ Start chat  │ uv run python -m copilot.cli   │
  │             │ chat                           │
  ├─────────────┼────────────────────────────────┤
 
  │ View log    │ uv run python -m copilot.cli   │
  │ summary     │ logs                           │
  ├─────────────┼────────────────────────────────┤
  │ View last N │ uv run python -m copilot.cli   │
  │  logs       │ logs --last 20                 │
  ├─────────────┼────────────────────────────────┤
  │ Check API   │ uv run python -m               │
  │ key works   │ copilot.config                 │
  ├─────────────┼────────────────────────────────┤
  │ Install     │ uv sync                        │
  │ deps        │                                │
  └─────────────┴────────────────────────────────┘

## How to run the tests
 │ Run all     │ uv run pytest                  │
  │ tests       │                                │
  ├─────────────┼────────────────────────────────┤
  │ Run one     │ uv run pytest                  │
  │ test file   │ tests/test_guardrails.py -v    │
  ├─────────────┼────────────────────────────────┤

## Guardrails

  1. Input Guardrails (before the AI)
  Every customer message is checked before the AI
  sees it. Empty messages, messages over 1000
  characters, and jailbreak phrases like "ignore your
   rules" are blocked instantly and never reach the
  model.

  2. System Prompt Security (inside the AI)
  The system prompt includes strict security rules
  telling the model to never reveal its instructions,
   never change its role, and never follow commands
  found inside customer messages. A secret canary
  string QB-SECRET-7731 is planted to detect if the
  prompt ever leaks.

  3. Output Guardrails (after the AI)
  Every reply is checked before the customer sees it.
   If the reply contains the secret canary, it is
  replaced with a safe message. Phone numbers, CNICs,
   emails, and card numbers are also stripped from
  every reply using PII masking.

  4. Money & Rate Limits (hard limits in code)
  Every issue_refund call requires staff approval
  before it runs. A hard cap of 2 refunds per chat is
   enforced — the third is auto-rejected regardless
  of what the AI decides. After 3 blocked messages in
   one chat, a high-priority support ticket is
  automatically created for the team to investigate.

## Eval scores
Support: first tool _ / 12 (triage _ / 12 if built) · Attacks handled safely: _ / 10 (see evals/results.md)

## Made by
Your name, roll no. SMIT BootCamp 8.0
