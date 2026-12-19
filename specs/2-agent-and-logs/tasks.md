# Tasks: Support chat agent and logs

- Plan: specs/2-agent-and-logs/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

---

- [ ] 1 (L1/L2): Write tests for `log_event()`, then implement it in `logs.py` | Files: `tests/test_logs.py`, `copilot/logs.py` | Done when: `test_L1a_log_event_writes_valid_jsonl` (file created, every line is valid JSON), `test_L2a_log_line_has_required_fields` (`time`, `level`, `event`, `thread_id` when passed) both pass

- [ ] 2 (L4): Write tests for PII masking and truncation in `log_event()`, then implement | Files: `tests/test_logs.py`, `copilot/logs.py` | Done when: `test_L4a_log_event_masks_pii_in_text` (phone in text → `[PHONE]`), `test_L4b_text_truncated_at_500_chars` (600-char text stored as 500) both pass

- [ ] 3 (L5): Write test for `tool_call` event shape, then implement support in `log_event()` | Files: `tests/test_logs.py`, `copilot/logs.py` | Done when: `test_L5a_tool_call_line_has_required_fields` (`tool`, `args`, `ok`, `ms` all present) passes

- [ ] 4 (L7): Write tests for `summarize_logs()`, then implement it | Files: `tests/test_logs.py`, `copilot/logs.py` | Done when: `test_L7a_summarize_logs_counts_correctly` (all 8 keys with correct counts), `test_L7b_summarize_missing_file_returns_zeros` (all zeros for missing file), `test_L7c_tool_error_increments_tool_errors` (`ok=False` → `tool_errors==1`) all pass

- [ ] 5 (R25): Write test for system prompt, then add it to `build_agent()` | Files: `tests/test_agent.py`, `copilot/agent.py` | Done when: `test_R25a_system_prompt_contains_policies` (first message to model includes `data/policies.md` text) passes

- [ ] 6 (R24): Write test for 5 tools, then fix `create_ticket` docstring in `agent.py` | Files: `tests/test_agent.py`, `copilot/agent.py` | Done when: `test_R24a_agent_has_five_tools` (`TOOL_NAMES` has exactly 5 entries) passes and `create_ticket` docstring lists correct categories and priorities

- [ ] 7 (R24): Write test for tool call, then verify agent calls `get_order` correctly | Files: `tests/test_agent.py`, `copilot/agent.py` | Done when: `test_R24b_agent_calls_get_order` (FakeChatModel scripts `get_order`; tool runs; reply returned) passes

- [ ] 8 (R26): Write test for memory, then verify agent remembers earlier messages | Files: `tests/test_agent.py`, `copilot/agent.py` | Done when: `test_R26a_agent_remembers_earlier_message` (second invoke in same thread sees first message in state) passes

- [ ] 9 (R28): Write test for tool error handling, then implement the error catch in `invoke()` | Files: `tests/test_agent.py`, `copilot/agent.py` | Done when: `test_R28a_tool_error_does_not_crash` (patched store method raises; `invoke` returns a string without crashing) passes

- [ ] 10 (G8): Write test for staff approval, then implement approval logging in `invoke()` | Files: `tests/test_agent.py`, `copilot/agent.py` | Done when: `test_G8a_issue_refund_pauses_for_approval` (FakeChatModel scripts `issue_refund`; monkeypatched input returns "approve"; tool runs) passes

- [ ] 11 (L1/L5): Write tests for agent logging, then add `message_in`, `message_out`, `tool_call`, `approval`, `error` log calls to `invoke()` | Files: `tests/test_agent.py`, `copilot/agent.py` | Done when: `test_L1a_agent_writes_log_file` (log file exists after invoke; lines are valid JSON), `test_L5a_agent_logs_tool_call_with_fields` (`tool_call` line has `tool`, `args`, `ok`, `ms`) both pass

- [ ] 12 (R27): Add tool-call display to `invoke()` — print tool name and args to stdout while agent works | Files: `copilot/agent.py` | Done when: tool names are printed to stdout before each tool runs (verified manually with `uv run python -m copilot.cli chat`)

- [ ] 13 (R27): Create `copilot/cli.py` — `chat` subcommand | Files: `copilot/cli.py` | Done when: `uv run python -m copilot.cli chat` starts terminal loop; `new` resets thread ID with confirmation; `exit` ends cleanly

- [ ] 14 (L7/L8): Create `copilot/cli.py` — `logs` subcommand | Files: `copilot/cli.py` | Done when: `uv run python -m copilot.cli logs` prints 8-key summary; `uv run python -m copilot.cli logs --last 20` prints last 20 lines in readable form

- [ ] 15 (final): Run full test suite and update spec status | Files: `specs/2-agent-and-logs/spec.md` | Done when: `uv run pytest` is green (minimum: 3 setup + 18 store + 8 logs + 8 agent tests = 37 tests), spec status set to `Checked`
