# Plan: Feature 7 — Customer Web Chat

- Spec: specs/7-web-chat/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

**Reference docs (read before writing code — do not guess):**
- Next.js App Router: https://nextjs.org/docs/app
- Next.js Client Components: https://nextjs.org/docs/app/building-your-application/rendering/client-components

---

## 1. Approach

Build a Next.js app in `web/` using the App Router. Three client-side pages: login, chat, tickets.
Token is stored in a React Context (memory only — gone when tab closes, never in localStorage).
All API calls go through a thin `lib/api.ts` file that reads the backend URL from
`NEXT_PUBLIC_BACKEND_URL`. The backend already allows `http://localhost:3000` via
`FRONTEND_ORIGIN` in `.env`. No backend files are changed.

Build order:
1. Scaffold Next.js app + configure backend URL
2. `lib/api.ts` — all 5 API call functions
3. `context/AuthContext.tsx` — token + customer info in React Context
4. `app/page.tsx` — login screen
5. `app/chat/page.tsx` — chat screen
6. `app/tickets/page.tsx` — My Tickets view
7. Manual browser test of all W1–W8 criteria

---

## 2. Files

| File | New or changed | What it does |
|---|---|---|
| `web/` | New | Next.js app root |
| `web/package.json` | New | Dependencies: next, react, react-dom, typescript, tailwindcss |
| `web/.env.local` | New | `NEXT_PUBLIC_BACKEND_URL=http://localhost:8000` — no secrets |
| `web/app/layout.tsx` | New | Root layout — responsive viewport meta, font, global styles |
| `web/app/page.tsx` | New | Login screen (W1) |
| `web/app/chat/page.tsx` | New | Chat screen (W2–W4, W6–W7) |
| `web/app/tickets/page.tsx` | New | My Tickets view (W5) |
| `web/lib/api.ts` | New | All backend API calls — login, logout, chat, tickets, health |
| `web/context/AuthContext.tsx` | New | Token + customer stored in memory via React Context |

No Python files changed. All 126 existing tests stay green.

---

## 3. Data

### Auth context (in memory — never persisted)
```
token:       string | null    — Bearer token from POST /api/login
customerId:  string | null    — e.g. "C-101"
name:        string | null    — e.g. "Ayesha Siddiqui"
```

### Message shape (chat screen state)
```
{
  role:    "user" | "assistant"
  content: string
  sources: string[]              — e.g. ["Refund policy › How to request"]
  ticket:  { ticket_id: string, status: string } | null
}
```

### Chat session
```
chatId: string   — crypto.randomUUID() — new one on "New chat"
```

### Ticket shape (My Tickets view)
```
{
  ticket_id:   string
  status:      string
  summary:     string
  order_id:    string | null
  staff_reply: string | null
}
```

---

## 4. Functions (`web/lib/api.ts`)

| Function | Input | Output | Calls |
|---|---|---|---|
| `login(customerId, last4)` | strings | `{token, customer_id, name}` or throws | `POST /api/login` |
| `logout(token)` | token string | void | `POST /api/logout` |
| `sendMessage(token, chatId, message)` | strings | `{chat_id, reply, sources, ticket}` | `POST /api/chat` |
| `getTickets(token)` | token string | `{tickets: [...]}` | `GET /api/tickets` |
| `healthCheck()` | — | `{status: "ok"}` | `GET /api/health` |

All functions throw on non-2xx so the caller can show an error message.

---

## 5. Screens

### Login screen (`app/page.tsx`) — W1

```
┌─────────────────────────────┐
│      QuickBasket            │
│                             │
│  Customer ID  [C-101      ] │
│  Last 4 digits [4567      ] │
│                             │
│       [ Log in ]            │
│                             │
│  ⚠ Wrong customer ID or     │
│    digits. (on failure)     │
└─────────────────────────────┘
```

- On submit → call `login()` → store token in AuthContext → push to `/chat`
- Error message shown below the button on 401
- Input disabled + button shows "Logging in…" while request is in flight

---

### Chat screen (`app/chat/page.tsx`) — W2–W4, W6–W7

```
┌─────────────────────────────┐
│ QuickBasket  [Tickets] [Out]│
├─────────────────────────────┤
│                             │
│  You: what is refund policy │
│                             │
│  QB: Our refund policy...   │
│  From: Refund policy › ...  │  ← W3: sources
│                             │
│  🎫 Ticket T-0001 (open)   │  ← W4: ticket info
│                             │
├─────────────────────────────┤
│ [Talk to a person]  [New ↺] │  ← W6, W7a
├─────────────────────────────┤
│ [Type a message...  ] [Send]│  ← W2b
│         typing…             │  ← W2c (while waiting)
└─────────────────────────────┘
```

**Send flow:**
1. User types → presses Enter or Send
2. Add user message to messages list
3. Disable Send, show "typing…"
4. Call `sendMessage(token, chatId, text)`
5. Add assistant reply with sources and ticket to messages list
6. Enable Send, hide "typing…"

**"Talk to a person" (W6):**
- Calls `sendMessage(token, chatId, "I want to talk to a real person")`
- Backend's `detect_handover` picks it up → creates ticket
- Reply appears in chat with ticket info

**"New chat" (W7a):**
- `chatId = crypto.randomUUID()`
- `messages = []`

**"Log out" (W7b):**
- Calls `logout(token)`
- Resets `messages = []` and `chatId = crypto.randomUUID()` before navigating — Next.js App Router caches page components in memory, so without this reset the next customer would see the previous customer's history
- Clears AuthContext
- Redirects to `/`

---

### My Tickets view (`app/tickets/page.tsx`) — W5

```
┌─────────────────────────────┐
│ QuickBasket  [Chat] [Out]   │
├─────────────────────────────┤
│ My Tickets                  │
│                             │
│ T-0001  open                │
│ Safety escalation           │
│ Staff: We are investigating │
│ ─────────────────────────── │
│ T-0002  resolved            │
│ Refund review               │
│ Staff: Refund approved      │
└─────────────────────────────┘
```

- On mount → call `getTickets(token)` → render list
- Each ticket shows: ticket_id, status, summary, staff_reply (if any)
- "Chat" button returns to `/chat`

---

## 6. Test plan

Feature 7 is frontend — no pytest tests. Manual browser testing:

| Test | Checks criterion |
|---|---|
| Login with C-101 / 4567 → reaches chat screen | W1a, W1c |
| Login with wrong digits → error message shown | W1b |
| Send a message → reply appears in chat | W2a, W2b |
| Send button disabled while reply loading | W2c |
| Enter key sends message | W2d |
| Reply shows sources below answer | W3 |
| Send safety word → ticket shown in chat | W4 |
| Click "My Tickets" → tickets list loads | W5a, W5b, W5c |
| Click "Talk to a person" → ticket created, appears in chat | W6 |
| Click "New chat" → conversation cleared, new chat starts | W7a |
| Click "Log out" → returns to login, token gone | W7b |
| Inspect page source → no API key visible | W8a |
| Resize browser to 375px wide → layout still usable | W8c |

---

## 7. Risks

- **CORS** — The backend only allows `FRONTEND_ORIGIN=http://localhost:3000`. If this is not set in `.env`, all browser requests from Next.js will be blocked with a CORS error. Confirm it is set before testing. It is already in `.env.example`.
- **Token lost on page refresh** — Token is in React Context (memory). If the user refreshes, they are logged out. This is expected behaviour (W8a, G18) — do not store in localStorage.
- **Backend URL hardcoded risk** — All API calls must read from `NEXT_PUBLIC_BACKEND_URL`. Never hardcode `http://localhost:8000` directly in components.
- **"typing…" stuck** — If `sendMessage` throws, the UI must still re-enable the Send button and hide "typing…". Always use `try/finally` around the API call.
- **Router cache leaks chat state between users** — Next.js App Router keeps page components alive in memory across client-side navigations. If `messages` and `chatId` are not explicitly reset before logout, the next customer who logs in will see the previous customer's chat history. Fix: reset both in `handleLogout` before calling `clearAuth()` and `router.push("/")`.
- **W6 phrase must trigger handover** — "I want to talk to a real person" must match one of the `_HUMAN_PHRASES` in `detect_handover`. Confirm the phrase is in the list before wiring the button.

---

## Commit order

1. Scaffold Next.js app + `.env.local` + `lib/api.ts`
2. `context/AuthContext.tsx` + `app/layout.tsx`
3. `app/page.tsx` — login screen
4. `app/chat/page.tsx` — chat screen
5. `app/tickets/page.tsx` — My Tickets view
6. Manual test all W1–W8 → commit all green
