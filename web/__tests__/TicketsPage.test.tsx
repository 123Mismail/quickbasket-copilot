/**
 * T8 — My Tickets view tests (W5a, W5b, W5c)
 */
import "@testing-library/jest-dom";
import { render, screen, waitFor } from "@testing-library/react";
import TicketsPage from "@/app/tickets/page";

jest.mock("@/lib/api", () => ({
  getTickets: jest.fn(),
}));

const mockReplace = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn(), replace: mockReplace }),
}));

jest.mock("@/context/AuthContext", () => ({
  useAuth: () => ({ token: "tok_abc", customerId: "C-101" }),
}));

import { getTickets } from "@/lib/api";

beforeEach(() => {
  jest.clearAllMocks();
});

// ── W5a: list loads ───────────────────────────────────────────────────────

it("W5a — loads and shows the customer's own tickets", async () => {
  (getTickets as jest.Mock).mockResolvedValueOnce({
    tickets: [
      {
        ticket_id:   "T-0001",
        status:      "open",
        summary:     "Need help with order",
        order_id:    "QB-1001",
        staff_reply: null,
      },
    ],
  });

  render(<TicketsPage />);

  await waitFor(() => {
    expect(screen.getByText("T-0001")).toBeInTheDocument();
    expect(screen.getByText(/open/i)).toBeInTheDocument();
    expect(screen.getByText(/Need help with order/i)).toBeInTheDocument();
  });
});

// ── W5b: ticket fields shown ──────────────────────────────────────────────

it("W5b — shows ticket_id, status, summary and staff reply", async () => {
  (getTickets as jest.Mock).mockResolvedValueOnce({
    tickets: [
      {
        ticket_id:   "T-0002",
        status:      "resolved",
        summary:     "Refund request",
        order_id:    "QB-1001",
        staff_reply: "Refund approved.",
      },
    ],
  });

  render(<TicketsPage />);

  await waitFor(() => {
    expect(screen.getByText("T-0002")).toBeInTheDocument();
    expect(screen.getByText(/resolved/i)).toBeInTheDocument();
    expect(screen.getByText(/Refund request/i)).toBeInTheDocument();
    expect(screen.getByText(/Refund approved/i)).toBeInTheDocument();
  });
});

// ── W5c: link back to chat ────────────────────────────────────────────────

it("W5c — shows a link back to the chat screen", async () => {
  (getTickets as jest.Mock).mockResolvedValueOnce({ tickets: [] });

  render(<TicketsPage />);

  await waitFor(() => {
    expect(screen.getByRole("link", { name: /back to chat/i })).toBeInTheDocument();
  });
});

// ── Empty state ───────────────────────────────────────────────────────────

it("shows empty state when customer has no tickets", async () => {
  (getTickets as jest.Mock).mockResolvedValueOnce({ tickets: [] });

  render(<TicketsPage />);

  await waitFor(() => {
    expect(screen.getByText(/no tickets/i)).toBeInTheDocument();
  });
});
