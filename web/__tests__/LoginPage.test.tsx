/**
 * T4 — Login screen tests (W1a, W1b, W1c)
 */
import "@testing-library/jest-dom";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import LoginPage from "@/app/page";

// Mock the api module
jest.mock("@/lib/api", () => ({
  login: jest.fn(),
}));

// Mock next/navigation
const mockPush = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush }),
}));

// Mock AuthContext
const mockSetAuth = jest.fn();
jest.mock("@/context/AuthContext", () => ({
  useAuth: () => ({ setAuth: mockSetAuth, token: null }),
}));

import { login } from "@/lib/api";

beforeEach(() => {
  jest.clearAllMocks();
});

// ── W1a: inputs shown ─────────────────────────────────────────────────────

it("W1a — shows customer ID and last 4 digits input fields", () => {
  render(<LoginPage />);
  expect(screen.getByPlaceholderText(/C-101/i)).toBeInTheDocument();
  expect(screen.getByPlaceholderText(/4567/i)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /log in/i })).toBeInTheDocument(); // aria-label="Log in"
});

// ── W1b: error shown on failure ───────────────────────────────────────────

it("W1b — shows error message when login fails", async () => {
  (login as jest.Mock).mockRejectedValueOnce(
    new Error("Wrong customer ID or digits.")
  );

  render(<LoginPage />);

  fireEvent.change(screen.getByPlaceholderText(/C-101/i), {
    target: { value: "C-101" },
  });
  fireEvent.change(screen.getByPlaceholderText(/4567/i), {
    target: { value: "0000" },
  });
  fireEvent.click(screen.getByRole("button", { name: /log in/i }));

  await waitFor(() => {
    expect(
      screen.getByText(/Wrong customer ID or digits/i)
    ).toBeInTheDocument();
  });
});

// ── W1c: redirect on success ──────────────────────────────────────────────

it("W1c — redirects to /chat on successful login", async () => {
  (login as jest.Mock).mockResolvedValueOnce({
    token:       "tok_abc",
    customer_id: "C-101",
    name:        "Ayesha Siddiqui",
  });

  render(<LoginPage />);

  fireEvent.change(screen.getByPlaceholderText(/C-101/i), {
    target: { value: "C-101" },
  });
  fireEvent.change(screen.getByPlaceholderText(/4567/i), {
    target: { value: "4567" },
  });
  fireEvent.click(screen.getByRole("button", { name: /log in/i }));

  await waitFor(() => {
    expect(mockSetAuth).toHaveBeenCalledWith("tok_abc", "C-101", "Ayesha Siddiqui");
    expect(mockPush).toHaveBeenCalledWith("/chat");
  });
});
