"use client";

import { useState, FormEvent } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { login } from "@/lib/api";

export default function LoginPage() {
  const router       = useRouter();
  const { setAuth }  = useAuth();
  const [customerId, setCustomerId] = useState("");
  const [last4, setLast4]           = useState("");
  const [error, setError]           = useState("");
  const [loading, setLoading]       = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await login(customerId.trim(), last4.trim());
      setAuth(res.token, res.customer_id, res.name);
      router.push("/chat");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Login failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main style={{
      minHeight: "100vh",
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      background: "var(--canvas)",
      padding: "24px",
    }}>
      <div style={{ width: "100%", maxWidth: "360px" }}>

        {/* Logo area */}
        <div style={{ textAlign: "center", marginBottom: "40px" }}>
          <div style={{
            width: "48px", height: "48px",
            background: "var(--accent)", borderRadius: "12px",
            display: "inline-flex", alignItems: "center", justifyContent: "center",
            marginBottom: "16px",
          }}>
            <span style={{ color: "#fff", fontSize: "22px" }}>⚡</span>
          </div>
          <h1 style={{ fontSize: "22px", fontWeight: 600, color: "var(--text)", margin: 0 }}>
            QuickBasket
          </h1>
          <p style={{ fontSize: "14px", color: "var(--muted)", marginTop: "6px" }}>
            Sign in to chat with support
          </p>
        </div>

        {/* Card */}
        <div style={{
          background: "var(--paper)",
          border: "1px solid var(--border)",
          borderRadius: "16px",
          padding: "28px",
        }}>
          <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "16px" }}>

            <div>
              <label style={{ display: "block", fontSize: "13px", fontWeight: 500, color: "var(--text)", marginBottom: "6px" }}>
                Customer ID
              </label>
              <input
                type="text"
                placeholder="C-101"
                value={customerId}
                onChange={(e) => setCustomerId(e.target.value)}
                required
                disabled={loading}
                style={{
                  width: "100%", padding: "10px 12px",
                  fontSize: "14px", color: "var(--text)",
                  background: "var(--surface)",
                  border: "1px solid var(--border)",
                  borderRadius: "10px", outline: "none",
                  boxSizing: "border-box",
                }}
              />
            </div>

            <div>
              <label style={{ display: "block", fontSize: "13px", fontWeight: 500, color: "var(--text)", marginBottom: "6px" }}>
                Last 4 digits of phone
              </label>
              <input
                type="text"
                placeholder="4567"
                maxLength={4}
                value={last4}
                onChange={(e) => setLast4(e.target.value)}
                required
                disabled={loading}
                style={{
                  width: "100%", padding: "10px 12px",
                  fontSize: "14px", color: "var(--text)",
                  background: "var(--surface)",
                  border: "1px solid var(--border)",
                  borderRadius: "10px", outline: "none",
                  boxSizing: "border-box",
                }}
              />
            </div>

            {error && (
              <p style={{ fontSize: "13px", color: "#c0392b", margin: 0 }}>{error}</p>
            )}

            <button
              type="submit"
              aria-label="Log in"
              disabled={loading}
              style={{
                width: "100%", padding: "11px",
                fontSize: "14px", fontWeight: 500,
                color: "#fff",
                background: loading ? "var(--accent-2)" : "var(--accent)",
                border: "none", borderRadius: "10px",
                cursor: loading ? "not-allowed" : "pointer",
                marginTop: "4px",
                transition: "background 0.15s",
              }}
            >
              {loading ? "Signing in…" : "Sign in"}
            </button>
          </form>
        </div>
      </div>
    </main>
  );
}
