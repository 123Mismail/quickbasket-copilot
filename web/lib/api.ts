/**
 * lib/api.ts — all backend API calls for the QuickBasket web chat.
 *
 * All calls go to NEXT_PUBLIC_BACKEND_URL (default http://localhost:8000).
 * No API keys are stored here — only the session token passed by the caller.
 * Throws an Error on any non-2xx response.
 */

const BACKEND = process.env.NEXT_PUBLIC_BACKEND_URL ?? "http://localhost:8000";

// ── Types ──────────────────────────────────────────────────────────────────

export interface LoginResponse {
  token:       string;
  customer_id: string;
  name:        string;
}

export interface ChatResponse {
  chat_id: string;
  reply:   string;
  sources: string[];
  ticket:  { ticket_id: string; status: string } | null;
}

export interface Ticket {
  ticket_id:   string;
  status:      string;
  summary:     string;
  order_id:    string | null;
  staff_reply: string | null;
}

export interface TicketsResponse {
  tickets: Ticket[];
}

// ── Helpers ────────────────────────────────────────────────────────────────

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      detail = body.detail ?? detail;
    } catch {
      // ignore parse error
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

// ── API functions ──────────────────────────────────────────────────────────

export async function login(customerId: string, last4: string): Promise<LoginResponse> {
  const res = await fetch(`${BACKEND}/api/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ customer_id: customerId, last4 }),
  });
  return handleResponse<LoginResponse>(res);
}

export async function logout(token: string): Promise<void> {
  const res = await fetch(`${BACKEND}/api/logout`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  await handleResponse<{ ok: boolean }>(res);
}

export async function sendMessage(
  token:   string,
  chatId:  string,
  message: string,
): Promise<ChatResponse> {
  const res = await fetch(`${BACKEND}/api/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ chat_id: chatId, message }),
  });
  return handleResponse<ChatResponse>(res);
}

export async function getTickets(token: string): Promise<TicketsResponse> {
  const res = await fetch(`${BACKEND}/api/tickets`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  return handleResponse<TicketsResponse>(res);
}

export async function healthCheck(): Promise<{ status: string }> {
  const res = await fetch(`${BACKEND}/api/health`);
  return handleResponse<{ status: string }>(res);
}
