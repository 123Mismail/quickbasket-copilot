# Spec: Support chat agent and logs

- Feature: 02 Support chat agent and logs
- Status: Checked

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

---

## 1. Goal

Connect the plain-Python store layer (Feature 1) to a real AI agent that staff can chat with in the terminal. The agent uses exactly five tools to answer customer questions, remembers earlier messages in the same chat, requires staff approval before paying any refund, and logs every event to a file so nothing is ever lost. No real API key is needed to run the tests.

---

## 2. User stories

- As a staff member, I want to type a customer question in the terminal and get a helpful reply, so that I can serve customers faster.
- As a staff member, I want the copilot to show me which tools it is running while it thinks, so that I can follow what it is doing.
- As a staff member, I want to approve or reject every refund before money moves, so that I stay in control.
- As a staff member, I want to type `new` to start a fresh chat and `exit` to quit, so that I can reset between customers easily.
- As a staff member, I want the copilot to never crash — even when a tool breaks — so that the chat always continues.
- As a manager, I want every event written to a log file I can read with a program, so that I can audit chats and count refunds.
- As a manager, I want personal data hidden in every log line, so that the log file never stores a customer's phone, email or card number.
- As a manager, I want a summary of counts (messages, tool calls, refunds, errors) from the terminal, so that I can spot problems quickly.

---

## 3. Rules

- **R24:** The copilot has exactly five tools: `get_order`, `find_products`, `check_refund`, `issue_refund`, `create_ticket`. Each calls the matching store method and returns the result to the model. `issue_refund` requires staff approval before it runs (G8).
- **R25:** The system prompt includes the full text of `data/policies.md` and these behaviour rules: use tools for every order fact and never invent one; always check a refund before promising it; reply in the customer's language (English, Urdu, or Roman Urdu); talk only about QuickBasket; create a ticket when the problem cannot be solved.
- **R26:** The agent remembers all earlier messages in the same chat. Two different chats share nothing. Staff can start a new chat at any time.
- **R27:** Staff chat in the terminal. Tool calls are shown while the agent works. The final reply is printed only after the agent finishes. In Feature 2 the reply prints immediately after the agent finishes; the full output gate (prompt-leak check G6 and PII mask G7) is added in Feature 3. Typing `new` starts a new chat. Typing `exit` ends the program.
- **R28:** If a tool raises an exception, the agent catches it, apologises to the customer, offers to create a support ticket, and continues. The program never crashes because of a tool error.
- **R29:** The model name and API key come from environment variables only — never written in the code.
- **G8:** Before `issue_refund` runs, the agent pauses and shows the staff member the order ID, SKU, reason, and expected amount. Staff type `approve` or `reject` with a reason. Only an `approve` lets the tool run. A `reject` sends a polite message to the customer. The decision is logged.
- **L1:** Every event is written to one log file, one JSON object per line (JSON Lines format).
- **L2:** Every log line has: `time` (ISO format), `level` (`INFO`, `WARNING`, or `ERROR`), `event` name, and `thread_id` when there is an active chat.
- **L3:** Eight event types are logged: `message_in`, `message_out`, `tool_call`, `approval`, `guardrail_blocked`, `prompt_leak_blocked`, `chat_flagged`, `error`.
- **L4:** Personal data is hidden in every log line using the R5 rules. The API key is never logged. Message text is cut to at most 500 characters before logging.
- **L5:** Each `tool_call` line includes the tool name, its inputs (PII-masked), whether it succeeded (`ok`), and how long it took in milliseconds (`ms`).
- **L6:** Each `approval` line includes the tool name, the decision (`approve`, `reject`, or `auto`), and the reason given by staff.
- **L7:** A summary function counts: messages in, messages out, tool calls, tool errors (tool calls where `ok` is false), blocked messages (guardrail_blocked + prompt_leak_blocked), refunds approved, refunds rejected, errors (lines at ERROR level).
- **L8:** Staff can print the summary and the last N log lines in a human-readable form from the terminal.

---

## 4. Acceptance criteria

- **R24-a:** The agent has exactly the five tools listed in R24, with the exact input names from the tech requirements.
- **R24-b:** Each tool calls the matching store method and returns its result to the model.
- **R25-a:** The system prompt contains the text from `data/policies.md`.
- **R25-b:** The system prompt tells the model to use tools for every fact and never invent one.
- **R26-a:** When a second message is sent in the same chat, the agent remembers the first message.
- **R26-b:** Two `Store` instances used in two separate chats do not share tickets or refunds.
- **R27-a:** Typing `new` in the CLI starts a fresh chat with a new thread ID.
- **R27-b:** Typing `exit` ends the program cleanly.
- **R27-c:** In Feature 2, the reply is printed immediately after the agent finishes (no output gate yet); G6 and G7 output checks are wired in Feature 3.
- **R28-a:** When a tool raises an exception, the agent returns a reply that apologises and does not crash.
- **G8-a:** When the agent calls `issue_refund`, it pauses and asks staff to approve or reject before the tool runs.
- **G8-b:** A `reject` decision injects a "Refund rejected by staff" message so the model can reply politely; `issue_refund` is never actually called.
- **L1-a:** After an agent run, the log file exists and each line is valid JSON.
- **L2-a:** Every log line has `time`, `level`, `event` keys; lines from a chat also have `thread_id`.
- **L4-a:** A phone number in a customer message is replaced with `[PHONE]` in the log line.
- **L4-b:** `message_in` and `message_out` text is truncated to 500 characters in the log.
- **L5-a:** A `tool_call` log line has `tool`, `args`, `ok`, and `ms` keys.
- **L7-a:** `summarize_logs` returns a dict with keys: `messages_in`, `messages_out`, `tool_calls`, `tool_errors`, `blocked`, `refunds_approved`, `refunds_rejected`, `errors`.
- **L7-b:** `summarize_logs` on a missing file returns all zeros.
- **L7-c:** A tool call with `ok: false` increments `tool_errors`.

---

## 5. Edge cases

- Tool raises an exception mid-run → agent catches it, never crashes (R28).
- `issue_refund` called more than twice in one chat → second call onwards auto-rejected (G9, implemented in Feature 3; for now just follow G8 approval).
- Empty reply from model → return an empty string rather than crashing.
- Log folder does not exist → `log_event` creates it automatically.
- Log file is missing when `summarize_logs` is called → all counts return 0.
- PII in tool `args` dict → masked recursively before logging.
- Message longer than 500 characters → truncated in the log but the full message still goes to the model.

---

## 6. Not included in Feature 2

- G1–G7, G9–G12 guardrails — these are Feature 3. G6 (prompt-leak check) and G7 (PII mask on output) are what gate the reply in R27; they are added in Feature 3.
- Ticket triage — bonus feature after Feature 3.
- Evals (`evals/run_evals.py`) — Feature 3.
- Persistent log storage — logs live only in the file for the life of the program run.

---

## 7. Change log

- v1 (2026-12-19): first version
