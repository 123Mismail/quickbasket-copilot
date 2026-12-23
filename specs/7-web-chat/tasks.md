
# Tasks: Feature 7 — Customer Web Chat

## Task list

- [ ] **T1** — Scaffold Next.js app in `web/` with TypeScript and Tailwind; add `NEXT_PUBLIC_BACKEND_URL=http://localhost:8000` to `web/.env.local`; install Jest + React Testing Library; confirm `npm run dev` starts on port 3000
- [ ] **T2** — Write tests in `web/__tests__/api.test.ts` for all 5 API functions; run `npm test` (T2 tests fail — no implementation yet; all prior tests still pass)
- [ ] **T3** — Create `web/lib/api.ts` with `login`, `logout`, `sendMessage`, `getTickets`, `healthCheck`; run `npm test` (all T2 tests pass)
- [ ] **T4** — Write tests in `web/__tests__/LoginPage.test.tsx` for the login screen (W1a, W1b, W1c); run `npm test` (T4 tests fail; T2+T3 tests still pass)
- [ ] **T5** — Build `web/app/page.tsx` — login screen: customer ID + last 4 input, error message on failure, redirect on success; run `npm test` (all T2+T4 tests pass)
- [ ] **T6** — Write tests in `web/__tests__/ChatPage.test.tsx` for the chat screen (W2–W4, W6–W7); run `npm test` (T6 tests fail; all prior tests still pass)
- [ ] **T7** — Build `web/app/chat/page.tsx` — chat screen: conversation, typing indicator, sources, ticket info, Talk to person + New chat + Logout buttons; run `npm test` (all T2+T4+T6 tests pass)
- [ ] **T8** — Write tests in `web/__tests__/TicketsPage.test.tsx` for the My Tickets view (W5a, W5b, W5c); run `npm test` (T8 tests fail; all prior tests still pass)
- [ ] **T9** — Build `web/app/tickets/page.tsx` — My Tickets view: list own tickets with status and staff reply; run `npm test` (all T2+T4+T6+T8 tests pass)
- [ ] **T10** — Manual browser test all W1–W8 criteria; confirm mobile layout at 375px; confirm no API key in page source (W8a)
- [ ] **T11** — Open PR `feature/7-web-chat` → `main`
