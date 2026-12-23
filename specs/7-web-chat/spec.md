# Spec: Feature 7 — Customer Web Chat

## Goal
Build a Next.js web chat in `web/` so customers can log in, chat with the assistant,
see sources, view their tickets, and hand off to staff — all from a browser without
any API keys in the page.

---

## Acceptance criteria

### Login screen (W1)

| ID | Criterion |
|---|---|
| W1a | A login screen asks for customer ID (e.g. `C-101`) and the last 4 digits of their phone number |
| W1b | When login fails, a clear error message is shown — the same message for wrong ID and wrong digits |
| W1c | On success the customer is taken to the chat screen |

---

### Chat screen (W2–W4, W6–W7)

| ID | Criterion |
|---|---|
| W2a | The chat screen shows the full conversation history — customer messages on one side, assistant replies on the other |
| W2b | A message input box and a Send button are always visible |
| W2c | While the assistant is working, the Send button is disabled and a "typing…" indicator is shown |
| W2d | Pressing Enter sends the message (same as clicking Send) |
| W3 | Under each assistant reply, the sources used are shown (e.g. "From: Refund policy › How to request a refund") |
| W4 | When a ticket is created, the chat shows its number and status |
| W6 | A "Talk to a person" button sends a message that triggers the `asked_for_human` handover |
| W7a | A "New chat" button starts a fresh conversation (new chat ID, history cleared from screen) |
| W7b | A "Log out" button calls the logout endpoint, clears the session token, clears chat history and chat ID from the screen, and returns to the login screen — so the next customer who logs in starts with a completely fresh chat |

---

### My Tickets view (W5)

| ID | Criterion |
|---|---|
| W5a | A "My Tickets" view lists the customer's own tickets |
| W5b | Each ticket shows: ticket number, status, summary and staff reply (if any) |
| W5c | The customer can switch between the chat and the My Tickets view |

---

### Security and mobile (W8)

| ID | Criterion |
|---|---|
| W8a | No API keys or secrets appear anywhere in the page source or JavaScript |
| W8b | The page only calls the backend (`http://localhost:8000`) — never any external service directly |
| W8c | The page works correctly on a phone-sized screen (responsive layout) |

---

## What the web chat calls

All calls go to the existing FastAPI backend — no new backend code needed:

| Action | Endpoint |
|---|---|
| Login | `POST /api/login` |
| Logout | `POST /api/logout` |
| Send message | `POST /api/chat` |
| Load tickets | `GET /api/tickets` |
| Health check | `GET /api/health` |

The session token is stored in memory (JavaScript variable) — never in `localStorage` or cookies — so it is gone when the tab closes (W8a, G18).

---

## Files

| File / Folder | Change |
|---|---|
| `web/` | New — Next.js app |
| `web/app/page.tsx` | Login screen |
| `web/app/chat/page.tsx` | Chat screen |
| `web/app/tickets/page.tsx` | My Tickets view |
| `web/app/layout.tsx` | Root layout — font, viewport, responsive meta tag |

No backend files are changed. All 126 existing tests must stay green.
