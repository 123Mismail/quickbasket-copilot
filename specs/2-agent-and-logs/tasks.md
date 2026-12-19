# Tasks: Support chat agent and logs

- Plan: specs/2-agent-and-logs/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

---

- [ ] 1: Create `copilot/logs.py` — `log_event()` | Files: `copilot/logs.py` | Done when: file is created, one JSON line written per call, folder created automatically, `time`/`level`/`event` always present, returns the dict

- [ ] 2: Add PII masking and text truncation to `log_event()` | Files: `copilot/logs.py` | Done when: phone/email/CNIC/card in any string field (including nested dicts and lists) is replaced with placeholder; `text` field capped at 500 characters

- [ ] 3: Implement `summarize_logs()` | Files: `copilot/logs.py` | Done when: returns exactly 8 keys (`messages_in`, `messages_out`, `tool_calls`, `tool_errors`, `blocked`, `refunds_approved`, `refunds_rejected`, `errors`) with correct counts; missing file returns all zeros

- [ ] 4: Write `tests/test_logs.py` — 8 tests | Files: `tests/test_logs.py` | Done when: `test_L1a_log_event_writes_valid_jsonl`, `test_L2a_log_line_has_required_fields`, `test_L4a_log_event_masks_pii_in_text`, `test_L4b_text_truncated_at_500_chars`, `test_L5a_tool_call_line_has_required_fields`, `test_L7a_summarize_logs_counts_correctly`, `test_L7b_summarize_missing_file_returns_zeros`, `test_L7c_tool_error_increments_tool_errors` all pass

- [ ] 5: Add system prompt to `build_agent()` (R25) | Files: `copilot/agent.py` | Done when: `data/policies.md` text is loaded and included in the system prompt; behaviour rules (use tools, check refund first, language, QuickBasket only, ticket fallback) are present

- [ ] 6: Fix `create_ticket` tool docstring | Files: `copilot/agent.py` | Done when: docstring lists correct categories (`order_status`, `refund`, `delivery_problem`, `product_question`, `complaint`, `other`) and priorities (`low`, `normal`, `high`, `urgent`)

- [ ] 7: Add `message_in` and `message_out` logging to `CopilotAgent.invoke()` (L1, L2, L4) | Files: `copilot/agent.py` | Done when: `log_event` called with `message_in` (text masked, ≤500 chars, `chars` key) before agent runs and `message_out` (text masked, ≤500 chars) after reply is ready

- [ ] 8: Add `tool_call` logging with timing (L5) | Files: `copilot/agent.py` | Done when: every tool call logs `tool`, `args` (PII-masked), `ok` (True/False), `ms` (milliseconds elapsed)

- [ ] 9: Add `approval` logging for `issue_refund` (L6) | Files: `copilot/agent.py` | Done when: every staff approve/reject decision is logged with `tool="issue_refund"`, `decision`, and `reason`

- [ ] 10: Add tool error handling (R28) | Files: `copilot/agent.py` | Done when: exception raised by any tool is caught; `error` event logged; apology `ToolMessage` injected for each pending tool call; agent returns a reply string without crashing

- [ ] 11: Show tool calls in terminal while agent works (R27) | Files: `copilot/agent.py` | Done when: each pending tool name and args is printed to stdout before the tool runs

- [ ] 12: Write `tests/test_agent.py` — 8 tests | Files: `tests/test_agent.py` | Done when: `test_R24a_agent_has_five_tools`, `test_R24b_agent_calls_get_order`, `test_R25a_system_prompt_contains_policies`, `test_R26a_agent_remembers_earlier_message`, `test_R28a_tool_error_does_not_crash`, `test_G8a_issue_refund_pauses_for_approval`, `test_L1a_agent_writes_log_file`, `test_L5a_agent_logs_tool_call_with_fields` all pass

- [ ] 13: Create `copilot/cli.py` — `chat` subcommand (R27) | Files: `copilot/cli.py` | Done when: `uv run python -m copilot.cli chat` starts a terminal loop; `new` resets thread ID; `exit` ends cleanly; replies are printed after agent finishes

- [ ] 14: Create `copilot/cli.py` — `logs` subcommand (L7, L8) | Files: `copilot/cli.py` | Done when: `uv run python -m copilot.cli logs` prints the 8-key summary; `uv run python -m copilot.cli logs --last 20` prints the last 20 lines in readable form

- [ ] 15 (final): Run full test suite and update spec status | Files: `specs/2-agent-and-logs/spec.md` | Done when: `uv run pytest` is green (minimum: 3 setup + 18 store + 8 logs + 8 agent tests), spec status set to `Checked`
