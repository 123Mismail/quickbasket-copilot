/**
 * T2 — API function tests
 * All 5 functions in lib/api.ts are tested here with mocked fetch.
 * Tests run offline — no real backend needed.
 */

import { login, logout, sendMessage, getTickets, healthCheck } from "@/lib/api";

const BACKEND = "http://localhost:8000";

beforeEach(() => {
  global.fetch = jest.fn();
});

afterEach(() => {
  jest.resetAllMocks();
});

// ── login ──────────────────────────────────────────────────────────────────

describe("login", () => {
  it("calls POST /api/login and returns token + customer info on success", async () => {
    (fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        token: "tok_abc",
        customer_id: "C-101",
        name: "Ayesha Siddiqui",
      }),
    });

    const result = await login("C-101", "4567");

    expect(fetch).toHaveBeenCalledWith(`${BACKEND}/api/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ customer_id: "C-101", last4: "4567" }),
    });
    expect(result.token).toBe("tok_abc");
    expect(result.customer_id).toBe("C-101");
    expect(result.name).toBe("Ayesha Siddiqui");
  });

  it("throws when login fails (401)", async () => {
    (fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      status: 401,
      json: async () => ({ detail: "Wrong customer ID or digits." }),
    });

    await expect(login("C-101", "0000")).rejects.toThrow(
      "Wrong customer ID or digits."
    );
  });
});

// ── logout ─────────────────────────────────────────────────────────────────

describe("logout", () => {
  it("calls POST /api/logout with Bearer token", async () => {
    (fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: async () => ({ ok: true }),
    });

    await logout("tok_abc");

    expect(fetch).toHaveBeenCalledWith(`${BACKEND}/api/logout`, {
      method: "POST",
      headers: { Authorization: "Bearer tok_abc" },
    });
  });
});

// ── sendMessage ────────────────────────────────────────────────────────────

describe("sendMessage", () => {
  it("calls POST /api/chat and returns reply, sources and ticket", async () => {
    (fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        chat_id: "chat-1",
        reply: "Here is the answer.",
        sources: ["Refund policy › How to request a refund"],
        ticket: null,
      }),
    });

    const result = await sendMessage("tok_abc", "chat-1", "what is the refund policy?");

    expect(fetch).toHaveBeenCalledWith(`${BACKEND}/api/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer tok_abc",
      },
      body: JSON.stringify({ chat_id: "chat-1", message: "what is the refund policy?" }),
    });
    expect(result.reply).toBe("Here is the answer.");
    expect(result.sources).toHaveLength(1);
    expect(result.ticket).toBeNull();
  });

  it("throws on 401 (invalid token)", async () => {
    (fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      status: 401,
      json: async () => ({ detail: "Not authenticated" }),
    });

    await expect(sendMessage("bad_token", "chat-1", "hello")).rejects.toThrow();
  });

  it("throws on 429 (rate limited)", async () => {
    (fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      status: 429,
      json: async () => ({ detail: "Too many messages." }),
    });

    await expect(sendMessage("tok_abc", "chat-1", "hello")).rejects.toThrow();
  });
});

// ── getTickets ─────────────────────────────────────────────────────────────

describe("getTickets", () => {
  it("calls GET /api/tickets and returns ticket list", async () => {
    (fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        tickets: [
          {
            ticket_id: "T-0001",
            status: "open",
            summary: "Need help",
            order_id: "QB-1001",
            staff_reply: null,
          },
        ],
      }),
    });

    const result = await getTickets("tok_abc");

    expect(fetch).toHaveBeenCalledWith(`${BACKEND}/api/tickets`, {
      headers: { Authorization: "Bearer tok_abc" },
    });
    expect(result.tickets).toHaveLength(1);
    expect(result.tickets[0].ticket_id).toBe("T-0001");
  });
});

// ── healthCheck ────────────────────────────────────────────────────────────

describe("healthCheck", () => {
  it("calls GET /api/health and returns status ok", async () => {
    (fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: async () => ({ status: "ok" }),
    });

    const result = await healthCheck();

    expect(fetch).toHaveBeenCalledWith(`${BACKEND}/api/health`);
    expect(result.status).toBe("ok");
  });
});
