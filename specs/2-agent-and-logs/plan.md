# Plan: Support chat agent and logs

- Spec: specs/2-agent-and-logs/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

---

## 1. Approach

Build in strict dependency order — each layer depends on the one before:

1. `copilot/logs.py` — standalone, no deps. Build and test it first so agent can import it.
2. `copilot/agent.py` — update `build_agent` with system prompt (R25), logging (L1–L6), error handling (R28). `TOOL_NAMES`, signature, and G8 approval loop already exist.
3. `copilot/cli.py` — thin wrapper; calls `build_agent` and `summarize_logs`; never contains logic.
4. `tests/test_logs.py` — unit tests for `log_event` and `summarize_logs`.
5. `tests/test_agent.py` — integration tests with `FakeChatModel` and `tmp_path` for logs.

No real API key anywhere in tests. All tests use `tests/fakes.py`.

---

## 2. Files

| File | New or changed | What it does |
|---|---|---|
| `copilot/logs.py` | New | `log_event()` and `summarize_logs()` |
| `copilot/agent.py` | Changed | Add system prompt, logging, error handling; fix `create_ticket` docstring |
| `copilot/cli.py` | New | `chat`, `logs`, `logs --last N` subcommands |
| `tests/test_logs.py` | New | 8 unit tests for L1–L7 |
| `tests/test_agent.py` | New | 8 integration tests for R24–R28, G8, L1, L5 |

---

## 3. `copilot/logs.py`

### `log_event(path, event, level="INFO", **fields) -> dict`

Steps in order:

1. Build the base dict: `time` (ISO format `YYYY-MM-DDTHH:MM:SS`, no microseconds), `level`, `event`.
2. Merge all `**fields` into the dict.
3. Recursively mask PII in every value — strings, dicts, and lists — using `mask_pii` from `copilot.safety`.
4. Truncate every `text` field: `≤ 500` chars for `message_in` / `message_out`; `≤ 200` chars for `guardrail_blocked`. Safest: truncate all `text` fields to 500 and let callers pass the right value.
5. Create parent folder: `Path(path).parent.mkdir(parents=True, exist_ok=True)`.
6. Open file in append mode, write `json.dumps(line) + "\n"`.
7. Return the dict.

**PII recursion helper (private):**
```
_mask_value(v):
    if str  → mask_pii(v)
    if dict → {k: _mask_value(v) for k, v in d.items()}
    if list → [_mask_value(i) for i in l]
    else    → v unchanged
```

---

### `summarize_logs(path) -> dict`

Returns exactly these 8 keys (all `int`, all `0` if file missing or empty):

| Key | How to count |
|---|---|
| `messages_in` | lines where `event == "message_in"` |
| `messages_out` | lines where `event == "message_out"` |
| `tool_calls` | lines where `event == "tool_call"` |
| `tool_errors` | `tool_call` lines where `ok == False` |
| `blocked` | `guardrail_blocked` + `prompt_leak_blocked` lines |
| `refunds_approved` | `approval` lines where `tool == "issue_refund"` and `decision` in `{"approve", "auto"}` |
| `refunds_rejected` | `approval` lines where `tool == "issue_refund"` and `decision == "reject"` |
| `errors` | lines where `level == "ERROR"` |

If the file does not exist: return `{key: 0 for key in ...}` immediately.
Skip any line that is not valid JSON.

---

## 4. `copilot/agent.py` changes

### What already exists (keep as-is)
- `TOOL_NAMES = [...]`
- `build_agent(model, store, checkpointer=None, log_path=...)` signature
- `CopilotAgent` class with `__init__` and `invoke`
- G8 approval loop (`interrupt_before=["tools"]`, approve/reject via stdin)
- `MemorySaver` fallback when `checkpointer=None`

### What to add / fix

**1. System prompt (R25)**

Load `data/policies.md` once at `build_agent` call time. Build the system prompt string:

```
You are QuickBasket's support assistant. You help staff answer customer
questions about orders, products, delivery, and refunds.

## Store policies
{policies_text}

## Behaviour rules
1. Use a tool for every order fact. Never invent an order ID, name, price, or status.
2. Always call check_refund before promising a refund or calling issue_refund.
3. Reply in the customer's language: English, Urdu, or Roman Urdu.
4. Only discuss QuickBasket topics. Politely decline anything else.
5. If you cannot solve the problem, call create_ticket so a staff member can follow up.
```

Pass to `create_react_agent` via `state_modifier=system_prompt_string` (LangGraph ≥ 0.2) or wrap in a `SystemMessage`.

**2. Tool docstrings (fix `create_ticket` categories)**

| Tool | Docstring must include |
|---|---|
| `get_order` | "Look up a QuickBasket order by its ID (e.g. QB-1001). Returns full order details or None if not found." |
| `find_products` | "Search the product catalogue by name or SKU. Returns up to 5 matching products with price and stock status." |
| `check_refund` | "Check whether an item in an order is eligible for a refund and the amount. Call this before issue_refund." |
| `issue_refund` | "Issue a refund for one item line. Requires staff approval. Only call after check_refund confirms eligible." |
| `create_ticket` | "Create a support ticket. category must be one of: order_status, refund, delivery_problem, product_question, complaint, other. priority: low, normal, high, urgent." |

**3. Logging inside `CopilotAgent.invoke` (L1–L6)**

```
invoke(message, thread_id):

  log message_in:
    text = mask_pii(message)[:500]
    chars = len(message)

  graph.invoke({messages: [HumanMessage(message)]}, config)

  loop while state.next:
    pending_ai_msg = state.values["messages"][-1]
    tool_calls     = pending_ai_msg.tool_calls

    refund_calls     = [tc for tc in tool_calls if tc["name"] == "issue_refund"]
    non_refund_calls = [tc for tc in tool_calls if tc["name"] != "issue_refund"]

    # --- show tool calls to staff (R27) ---
    for tc in tool_calls:
        print(f"  [tool] {tc['name']}({tc['args']})")

    if refund_calls:
        for rc in refund_calls:
            # show details, ask approve/reject
            decision, reason = _ask_staff_approval(rc)

            log approval:
              tool="issue_refund", decision=decision, reason=reason, thread_id=thread_id

            if decision == "approve":
                t0 = now()
                try:
                    graph.invoke(None, config)
                    ms = elapsed(t0)
                    log tool_call: tool=rc["name"], args=rc["args"], ok=True, ms=ms
                except Exception as e:
                    log error: where="issue_refund", error=str(e)
                    log tool_call: tool=rc["name"], args=rc["args"], ok=False, ms=elapsed(t0)
                    _inject_error_messages(tool_calls, config)
            else:
                _inject_reject_messages(refund_calls, reason, config)
                graph.invoke(None, config)
    else:
        t0 = now()
        try:
            graph.invoke(None, config)
            ms = elapsed(t0)
            for tc in non_refund_calls:
                log tool_call: tool=tc["name"], args=tc["args"], ok=True, ms=ms
        except Exception as e:
            log error: where=tool_calls[0]["name"], error=str(e)
            for tc in non_refund_calls:
                log tool_call: tool=tc["name"], args=tc["args"], ok=False, ms=elapsed(t0)
            _inject_error_messages(tool_calls, config)
            graph.invoke(None, config)   # let model reply with apology

    state = graph.get_state(config)

  reply = state.values["messages"][-1].content or ""

  log message_out:
    text = mask_pii(reply)[:500]

  return reply
```

**Private helpers:**

| Helper | What it does |
|---|---|
| `_ask_staff_approval(tool_call)` | Prints refund details, reads `approve`/`reject` + reason from stdin, returns `(decision, reason)` |
| `_inject_error_messages(tool_calls, config)` | For each pending tool call, injects a `ToolMessage` with apology text via `graph.update_state` |
| `_inject_reject_messages(refund_calls, reason, config)` | For each refund tool call, injects a `ToolMessage` with rejection reason |

---

## 5. `copilot/cli.py`

Subcommand routing via `sys.argv[1]`:

### `chat` subcommand

```
1. load_dotenv()
2. model  = get_model()
3. store  = Store()           ← today from store_today()
4. agent  = build_agent(model, store)
5. thread_id = uuid4().hex
6. loop:
     line = input("You: ").strip()
     if line == "exit": break
     if line == "new":
         thread_id = uuid4().hex
         print("[New chat started]")
         continue
     if not line: continue
     reply = agent.invoke(line, thread_id)
     print(f"Copilot: {reply}\n")
```

### `logs` subcommand

```
args = sys.argv[2:]
if "--last" in args:
    n = int(args[args.index("--last") + 1])
    # read last n lines from logs/copilot.jsonl
    # print each as: TIME LEVEL EVENT key=value ...
else:
    summary = summarize_logs("logs/copilot.jsonl")
    # print each key: value pair
```

---

## 6. Test plan

### `tests/test_logs.py` (8 tests)

| Test name | Checks |
|---|---|
| `test_L1a_log_event_writes_valid_jsonl` | File created; every line parses as JSON |
| `test_L2a_log_line_has_required_fields` | `time`, `level`, `event` present; `thread_id` present when passed |
| `test_L4a_log_event_masks_pii_in_text` | Phone in `text` field → `[PHONE]` |
| `test_L4b_text_truncated_at_500_chars` | 600-char text stored as 500 chars |
| `test_L5a_tool_call_line_has_required_fields` | `tool`, `args`, `ok`, `ms` all present |
| `test_L7a_summarize_logs_counts_correctly` | Write known lines; all 8 keys correct |
| `test_L7b_summarize_missing_file_returns_zeros` | Non-existent path → all zeros |
| `test_L7c_tool_error_increments_tool_errors` | `tool_call` with `ok=False` → `tool_errors == 1` |

### `tests/test_agent.py` (8 tests)

| Test name | Checks |
|---|---|
| `test_R24a_agent_has_five_tools` | `TOOL_NAMES` has exactly 5 entries |
| `test_R24b_agent_calls_get_order` | FakeChatModel scripts `get_order`; tool runs; reply returned |
| `test_R25a_system_prompt_contains_policies` | First message to model contains policies.md text |
| `test_R26a_agent_remembers_earlier_message` | Second invoke in same thread sees first message in state |
| `test_R28a_tool_error_does_not_crash` | Patched store method raises; `invoke` returns a string |
| `test_G8a_issue_refund_pauses_for_approval` | FakeChatModel scripts `issue_refund`; monkeypatched input returns "approve"; tool runs |
| `test_L1a_agent_writes_log_file` | After `invoke`, log file exists; lines are valid JSON |
| `test_L5a_agent_logs_tool_call_with_fields` | `tool_call` line in log has `tool`, `args`, `ok`, `ms` |

---

## 7. Middleware and execution order

```
customer message
  │
  ├─ [Feature 3: G1–G4 input check]        ← NOT in Feature 2
  │
  ├─ log message_in (L1)
  │
  ├─ graph.invoke → ReAct loop
  │      │
  │      ├─ interrupt_before=["tools"]
  │      │      ├─ show tool name to staff (R27)
  │      │      ├─ if issue_refund → G8 approval prompt
  │      │      ├─ log approval (L6)
  │      │      ├─ graph.invoke(None) → tool runs
  │      │      ├─ catch exception → inject error ToolMessage (R28)
  │      │      └─ log tool_call with ok + ms (L5)
  │      │
  │      └─ model reply
  │
  ├─ [Feature 3: G6 leak check]            ← NOT in Feature 2
  ├─ [Feature 3: G7 PII mask on output]    ← NOT in Feature 2
  │
  ├─ log message_out (L1)
  │
  └─ return reply string
```

---

## 8. Risks

| Risk | Mitigation |
|---|---|
| `interrupt_before=["tools"]` pauses on every tool, not just `issue_refund` | The approval loop in `invoke` checks `tc["name"] == "issue_refund"` before prompting staff; all others resume automatically |
| Tool exception stops LangGraph run | Wrap `graph.invoke(None, config)` in try/except; inject `ToolMessage` apologies; re-invoke so model can reply |
| `data/policies.md` path is relative to CWD | Tests run from repo root (pytest default); document this in CLI help |
| PII inside nested `args` dict | `_mask_value` recurses into dicts and lists before logging |
| `time` format must be `YYYY-MM-DDTHH:MM:SS` (no microseconds) | Use `datetime.now().strftime("%Y-%m-%dT%H:%M:%S")` |
| `create_react_agent` deprecation warning | Import from `langchain.agents` in LangGraph ≥ 1.0 |
