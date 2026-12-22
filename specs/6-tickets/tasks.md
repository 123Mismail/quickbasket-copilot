# Tasks: Feature 6 — Tickets, Handover and Staff Desk

## Task list

- [ ] **T1** — Create `copilot/tickets.py` with `REASONS`, `STATUSES`, `MOVES` and `detect_handover`; run pytest (all green)
- [ ] **T2** — Add `TicketDesk` and approve/reject helpers to `tickets.py`; run pytest (all green)
- [ ] **T3** — Create `copilot/triage.py` with `TicketTriage`, `apply_priority_rules`, `triage_message`; run pytest (all green)
- [ ] **T4** — Add `db_path` parameter to `copilot/store.py` for SQLite refund persistence (X3); run pytest (104 still green)
- [ ] **T5** — Update `copilot/api.py` — wire `detect_handover` before agent runs and replace `_DeskStub` with real `TicketDesk`; run pytest (all green)
- [ ] **T6** — Update `copilot/customer_agent.py` — wire triage in `create_ticket` and `request_refund` tools; run pytest (all green)
- [ ] **T7** — Add `staff` subcommands to `copilot/cli.py`; run pytest (all green)
- [ ] **T8** — Write tests in `tests/test_tickets.py`; run pytest (all green)
- [ ] **T9** — Open PR `feature/6-tickets` → `main`
