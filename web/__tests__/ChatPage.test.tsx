/**
 * T6 — Chat screen tests (W2–W4, W6–W7)
 */
import "@testing-library/jest-dom";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import ChatPage from "@/app/chat/page";

jest.mock("@/lib/api", () => ({
  sendMessage: jest.fn(),
  logout:      jest.fn(),
}));

const mockPush = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush }),
}));

jest.mock("@/context/AuthContext", () => ({
  useAuth: () => ({
    token:      "tok_abc",
    customerId: "C-101",
    name:       "Ayesha",
    clearAuth:  jest.fn(),
  }),
}));

import { sendMessage, logout } from "@/lib/api";

// jsdom does not implement scrollIntoView
window.HTMLElement.prototype.scrollIntoView = jest.fn();

beforeEach(() => {
  jest.clearAllMocks();
});

// ── W2a: conversation shown ───────────────────────────────────────────────

it("W2a — shows user message in conversation after sending", async () => {
  (sendMessage as jest.Mock).mockResolvedValueOnce({
    chat_id: "chat-1",
    reply:   "Here is the answer.",
    sources: [],
    ticket:  null,
  });

  render(<ChatPage />);

  fireEvent.change(screen.getByPlaceholderText(/type a message/i) as HTMLTextAreaElement, {
    target: { value: "hello" },
  });
  fireEvent.click(screen.getByRole("button", { name: /send/i }));

  await waitFor(() => {
    expect(screen.getByText("hello")).toBeInTheDocument();
    expect(screen.getByText("Here is the answer.")).toBeInTheDocument();
  });
});

// ── W2c: typing indicator ─────────────────────────────────────────────────

it("W2c — shows typing indicator while waiting for reply", async () => {
  let resolve: (v: unknown) => void;
  (sendMessage as jest.Mock).mockReturnValueOnce(
    new Promise((r) => { resolve = r; })
  );

  render(<ChatPage />);

  fireEvent.change(screen.getByPlaceholderText(/type a message/i) as HTMLTextAreaElement, {
    target: { value: "hello" },
  });
  fireEvent.click(screen.getByRole("button", { name: /send/i }));

  expect(await screen.findByText(/typing/i)).toBeInTheDocument();

  resolve!({
    chat_id: "chat-1", reply: "Done.", sources: [], ticket: null,
  });
});

// ── W3: sources shown ─────────────────────────────────────────────────────

it("W3 — shows sources under the assistant reply", async () => {
  (sendMessage as jest.Mock).mockResolvedValueOnce({
    chat_id: "chat-1",
    reply:   "Refunds take 7 days.",
    sources: ["Refund policy › How to request a refund"],
    ticket:  null,
  });

  render(<ChatPage />);

  fireEvent.change(screen.getByPlaceholderText(/type a message/i) as HTMLTextAreaElement, {
    target: { value: "refund?" },
  });
  fireEvent.click(screen.getByRole("button", { name: /send/i }));

  await waitFor(() => {
    expect(
      screen.getByText(/Refund policy › How to request a refund/i)
    ).toBeInTheDocument();
  });
});

// ── W4: ticket shown ──────────────────────────────────────────────────────

it("W4 — shows ticket number and status when ticket is created", async () => {
  (sendMessage as jest.Mock).mockResolvedValueOnce({
    chat_id: "chat-1",
    reply:   "A ticket has been created.",
    sources: [],
    ticket:  { ticket_id: "T-0001", status: "open" },
  });

  render(<ChatPage />);

  fireEvent.change(screen.getByPlaceholderText(/type a message/i) as HTMLTextAreaElement, {
    target: { value: "I got a shock" },
  });
  fireEvent.click(screen.getByRole("button", { name: /send/i }));

  await waitFor(() => {
    expect(screen.getByText(/T-0001/i)).toBeInTheDocument();
    expect(screen.getByText(/open/i)).toBeInTheDocument();
  });
});

// ── W6: talk to a person button ───────────────────────────────────────────

it("W6 — Talk to a person button sends a handover message", async () => {
  (sendMessage as jest.Mock).mockResolvedValueOnce({
    chat_id: "chat-1",
    reply:   "Ticket created.",
    sources: [],
    ticket:  { ticket_id: "T-0002", status: "open" },
  });

  render(<ChatPage />);

  fireEvent.click(screen.getByRole("button", { name: /talk to a person/i }));

  await waitFor(() => {
    expect(sendMessage).toHaveBeenCalledWith(
      "tok_abc",
      expect.any(String),
      "I want to talk to a real person"
    );
  });
});

// ── W7a: new chat button ──────────────────────────────────────────────────

it("W7a — New chat button clears the conversation", async () => {
  (sendMessage as jest.Mock).mockResolvedValueOnce({
    chat_id: "chat-1", reply: "Hello!", sources: [], ticket: null,
  });

  render(<ChatPage />);

  fireEvent.change(screen.getByPlaceholderText(/type a message/i) as HTMLTextAreaElement, {
    target: { value: "hi" },
  });
  fireEvent.click(screen.getByRole("button", { name: /send/i }));

  expect(await screen.findByText(/Hello!/i)).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: /new chat/i }));

  expect(screen.queryByText(/Hello!/i)).not.toBeInTheDocument();
});

// ── W7b: log out button ───────────────────────────────────────────────────

it("W7b — Log out button calls logout and redirects to /", async () => {
  (logout as jest.Mock).mockResolvedValueOnce(undefined);

  render(<ChatPage />);

  fireEvent.click(screen.getByRole("button", { name: /log out/i }));

  await waitFor(() => {
    expect(logout).toHaveBeenCalledWith("tok_abc");
    expect(mockPush).toHaveBeenCalledWith("/");
  });
});
