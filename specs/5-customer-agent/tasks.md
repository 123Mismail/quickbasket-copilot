# Tasks: Feature 5 — Customer Agent and Backend

## Task list

- [x] **T1** — Add `DeskStub` to `tests/fakes.py`; run pytest (all green)
- [x] **T2** — Create `copilot/customer_agent.py` with `load_customers`, `check_login`, `CustomerContext`, `CUSTOMER_TOOL_NAMES`; run pytest (all green)
- [x] **T3** — Add all 8 tools + `build_customer_agent` + `chat_once` to `customer_agent.py`; run pytest (all green)
- [x] **T4** — Create `copilot/api.py` with `create_app` and all 5 endpoints (`/api/health`, `/api/login`, `/api/logout`, `/api/chat`, `/api/tickets`); run pytest (all green)
- [x] **T5** — Write 16 tests in `tests/test_customer_agent.py`; 104/104 passed
- [x] **T6** — Open PR `feature/5-customer-agent` → `main` (PR #9)
