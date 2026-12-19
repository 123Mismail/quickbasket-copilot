# Tasks: Store tools and privacy

- Plan: specs/1-store-tools/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

---

- [x] 1 (S1): Create package markers | Files: `copilot/__init__.py`, `tests/__init__.py` | Done when: `uv run pytest` runs without import errors

- [x] 2 (S4): Write `store_today()` and `get_model()` in config.py | Files: `copilot/config.py` | Done when: `store_today()` returns `STORE_TODAY` env value; `get_model()` raises a clear error when `MODEL` or `GOOGLE_API_KEY` is missing

- [x] 3 (S6): Write `FakeChatModel` and `tool_call()` helper in fakes.py | Files: `tests/fakes.py` | Done when: `FakeChatModel` accepts scripted replies, records message lists in `.calls`, returns `self` from `bind_tools()`

- [x] 4 (S7): Write 3 setup tests | Files: `tests/test_setup.py` | Done when: `test_data_loads` (25 orders, 20 products), `test_fake_model_calls_tool`, `test_store_today_from_env` all pass

- [x] 5 (R5): Write tests for `mask_pii`, then implement `mask_pii()` in safety.py | Files: `tests/test_store.py`, `copilot/safety.py` | Done when: R5-a (phone), R5-b (CNIC), R5-c (email), R5-d (card), R5-e (non-PII unchanged) all pass

- [x] 6 (R5): Add `check_input()` stub to safety.py | Files: `copilot/safety.py` | Done when: `check_input("any text")` returns `None`

- [x] 7 (R1): Write tests for `normalize_order_id`, then implement it in store.py | Files: `tests/test_store.py`, `copilot/store.py` | Done when: R1-a (`qb1001` → `QB-1001`), R1-b (`QB 1001`), R1-c (`#qb-1001`), R1-d (`hello` → `None`), R1-e (5 digits → `None`) all pass

- [x] 8 (R2/R18): Write `Store.__init__` — load orders and products from `data_dir`, set `_today`, start with empty tickets and refunds | Files: `copilot/store.py` | Done when: `Store()` loads 25 orders and 20 products; two separate instances do not share state

- [x] 9 (R2/R3/R4): Write tests for `get_order`, then implement it | Files: `tests/test_store.py`, `copilot/store.py` | Done when: R2-a (all keys returned), R2-b (unknown → `None`), R3-a (phone masked as `0300-*****67`), R4-a (delivery note PII masked) all pass


- [x] 10 (R6): Write tests for `find_products`, then implement it | Files: `tests/test_store.py`, `copilot/store.py` | Done when: R6-a (name match case-insensitive), R6-b (empty query → `[]`), R6-c (at most 5 results) all pass

- [x] 11 (R7/R8/R9): Write tests for `check_refund` basic checks, then implement R7–R9 logic | Files: `tests/test_store.py`, `copilot/store.py` | Done when: R7-a (non-delivered → ineligible), R8-a (SKU not in order → ineligible), R8-b (SKU case-insensitive match works), R9-a (reason normalised from caps/spaces), R9-b (invalid reason refused) all pass

- [x] 12 (R10/R11/R12/R13): Write tests for `check_refund` category-reason and time-window logic | Files: `tests/test_store.py`, `copilot/store.py` | Done when: R10-a (`changed_mind` refused for fresh), R10-b (`not_working` allowed for electronics), R11-a (day 7 fine), R11-b (day 8 too late), R11-c (fresh day 1 fine), R11-d (fresh day 2 too late), R12-a (amount = qty × price) all pass

- [x] 13 (R13/R14): Write tests for `issue_refund`, then implement it | Files: `tests/test_store.py`, `copilot/store.py` | Done when: R13-a (duplicate SKU refused), R14-a (passes all checks → `RF-0001`), R14-b (fails a check → `ok: False`), R14-c (refused attempt does not increment counter) all pass

- [x] 14 (R15/R16/R17): Write tests for `create_ticket`, then implement it | Files: `tests/test_store.py`, `copilot/store.py` | Done when: R15-a (summary > 200 chars → `ok: False`), R15-b (unknown order ID → `ok: False`), R15-c (empty summary → `ok: False`), R16-a (invalid category → `ok: False`), R16-b (invalid priority → `ok: False`), R17-a (sequential IDs `T-0001`, `T-0002`) all pass

- [x] 15 (R18): Implement `list_tickets()` and `list_refunds()`, write isolation test | Files: `tests/test_store.py`, `copilot/store.py` | Done when: R18-a (two separate `Store` instances do not share tickets or refunds) passes

- [x] 16 (final): Run full test suite and update spec status | Files: `specs/1-store-tools/spec.md` | Done when: `uv run pytest` is green (minimum: 3 setup + 18 store tests), spec status set to `Checked`
