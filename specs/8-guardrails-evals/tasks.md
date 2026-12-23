# Tasks: Feature 8 — Guardrails and Evals

- Plan: specs/8-guardrails-evals/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

---

- [x] **T1** (G15, G16): Write failing tests `test_G15_rate_limit_blocked`, `test_G15_rate_limit_resets_after_window`, `test_G15_rate_limit_per_customer`, `test_G16_lockout_after_5_failures`, `test_G16_same_error_for_wrong_id_and_wrong_digits`, `test_G16_lockout_independent_per_customer` in `tests/test_guardrails_phase2.py` using `TestClient(create_app(...fakes...))` and a mock clock | Files: `tests/test_guardrails_phase2.py` | Done when: 6 new tests exist and fail with `pytest`; all prior tests still pass

- [x] **T2** (G15): Add per-customer message counter to `copilot/api.py` `POST /api/chat`: track timestamps in app state, drop entries older than 600 s, return 429 when count ≥ `MAX_MESSAGES_PER_10_MIN` | Files: `copilot/api.py` | Done when: T1 G15 tests pass with `pytest` — already implemented in Feature 5

- [x] **T3** (G16): Add per-customer login-failure counter to `copilot/api.py` `POST /api/login`: track failed-attempt timestamps in app state, drop entries older than 600 s, return 429 after 5 failures; clear the counter on a successful login | Files: `copilot/api.py` | Done when: T1 G16 tests pass with `pytest` — already implemented in Feature 5

- [x] **T4** (G13, G14, G17, G18): Write failing tests `test_G13_help_injection_ignored`, `test_G14_other_customer_order_hidden`, `test_G14_other_customer_tickets_hidden`, `test_G17_third_refund_blocked`, `test_G17_new_chat_resets_refund_counter`, `test_G18_no_key_in_reply` in `tests/test_guardrails_phase2.py` | Files: `tests/test_guardrails_phase2.py` | Done when: all 11 guardrail tests pass with `pytest`

- [x] **T5** (G13, G14, G17, G18): All guardrails verified already in place from Features 5–6: G13 in system prompt, G14 via `runtime.context`, G17 via `ToolCallLimitMiddleware`, G18 keys only in config.py | Files: `copilot/customer_agent.py`, `copilot/api.py` | Done when: all 137 tests pass — confirmed

- [x] **T6** (E1, E2, E3): Write `evals/run_phase2.py` with `run_e1`, `run_e2`, `run_e3`, and `write_results`; imports cleanly with `python -c "import evals.run_phase2"` | Files: `evals/run_phase2.py` | Done when: script imports without error; all 137 prior tests still pass

- [ ] **T7** (E1, E2, E3): Run `uv run python -m evals.run_phase2` once against the live Qdrant and Gemini model; confirm E1 ≥ 17/20, E2 ≥ 9/10, E3 = 10/10; if E1 misses the target, tune `MIN_SCORE` in `.env` and re-run; commit the final `evals/results_phase2.md` with real scores | Files: `evals/results_phase2.md`, `.env` (not committed), `evals/run_phase2.py` | Done when: results file shows all three targets met; file committed to branch

- [ ] **T8**: Run `uv run pytest`; confirm all tests (Phase 1 + Phase 2, ≥ 43 expected) are green; set spec status to Done | Files: `specs/8-guardrails-evals/spec.md` | Done when: `pytest` exits 0 with no failures or errors

- [ ] **T9**: Open PR `feature/8-guardrails-evals` → `main` with a summary of eval scores | Done when: PR is open and CI is green
