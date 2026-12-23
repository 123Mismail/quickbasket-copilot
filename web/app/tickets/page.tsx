"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/context/AuthContext";
import { getTickets, logout, Ticket } from "@/lib/api";

const STATUS_STYLE: Record<string, { bg: string; color: string; label: string }> = {
  open:                { bg: "#FEF3C7", color: "#92400E", label: "Open" },
  in_progress:         { bg: "#DBEAFE", color: "#1E40AF", label: "In progress" },
  waiting_on_customer: { bg: "#EDE9FE", color: "#5B21B6", label: "Waiting" },
  resolved:            { bg: "#D1FAE5", color: "#065F46", label: "Resolved" },
  closed:              { bg: "#F3F4F6", color: "#6B7280", label: "Closed" },
};

export default function TicketsPage() {
  const { token, name, clearAuth }   = useAuth();
  const router                       = useRouter();
  const [tickets, setTickets]        = useState<Ticket[]>([]);
  const [loading, setLoading]        = useState(true);
  const [error, setError]            = useState("");

  async function handleLogout() {
    if (token) { try { await logout(token); } catch { /* ignore */ } }
    clearAuth();
    router.push("/");
  }

  useEffect(() => {
    if (!token) {
      // Token lost (e.g. page refresh) — redirect to login
      router.replace("/");
      return;
    }
    getTickets(token)
      .then((res) => setTickets(res.tickets))
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Failed to load tickets.")
      )
      .finally(() => setLoading(false));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  return (
    <div style={{ display: "flex", height: "100vh", background: "var(--canvas)", overflow: "hidden" }}>

      {/* Sidebar */}
      <aside style={{
        width: "240px", flexShrink: 0,
        background: "var(--surface)",
        borderRight: "1px solid var(--border)",
        display: "flex", flexDirection: "column",
        padding: "16px 12px",
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "24px", padding: "0 4px" }}>
          <div style={{
            width: "32px", height: "32px", borderRadius: "8px",
            background: "var(--accent)", flexShrink: 0,
            display: "flex", alignItems: "center", justifyContent: "center",
          }}>
            <span style={{ color: "#fff", fontSize: "16px" }}>⚡</span>
          </div>
          <span style={{ fontSize: "15px", fontWeight: 600, color: "var(--text)" }}>QuickBasket</span>
        </div>

        <nav style={{ display: "flex", flexDirection: "column", gap: "2px" }}>
          <Link href="/chat" style={{
            display: "flex", alignItems: "center", gap: "8px",
            padding: "8px 10px", borderRadius: "8px",
            fontSize: "13px", color: "var(--muted)",
            textDecoration: "none",
          }}>
            <span>💬</span> Chat
          </Link>
          <Link href="/tickets" style={{
            display: "flex", alignItems: "center", gap: "8px",
            padding: "8px 10px", borderRadius: "8px",
            fontSize: "13px", color: "var(--text)",
            background: "var(--paper)", textDecoration: "none",
            fontWeight: 500,
          }}>
            <span>🎫</span> My Tickets
          </Link>
        </nav>

        {/* Spacer */}
        <div style={{ flex: 1 }} />

        {/* User + logout */}
        <div style={{
          borderTop: "1px solid var(--border)", paddingTop: "12px",
          display: "flex", alignItems: "center", justifyContent: "space-between",
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <div style={{
              width: "28px", height: "28px", borderRadius: "50%",
              background: "var(--accent-2)",
              display: "flex", alignItems: "center", justifyContent: "center",
              fontSize: "12px", fontWeight: 600, color: "var(--accent)",
            }}>
              {name?.[0] ?? "?"}
            </div>
            <span style={{ fontSize: "12px", color: "var(--muted)", maxWidth: "120px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              {name ?? "Guest"}
            </span>
          </div>
          <button
            onClick={handleLogout}
            title="Log out"
            aria-label="Log out"
            style={{
              background: "none", border: "none", cursor: "pointer",
              color: "var(--muted)", fontSize: "16px", padding: "4px",
              borderRadius: "6px",
            }}
          >
            ↩
          </button>
        </div>
      </aside>

      {/* Main */}
      <main style={{ flex: 1, overflowY: "auto", padding: "40px 32px" }}>
        <div style={{ maxWidth: "680px", margin: "0 auto" }}>

          {/* Header */}
          <div style={{ marginBottom: "28px" }}>
            <h1 style={{ fontSize: "22px", fontWeight: 600, color: "var(--text)", margin: "0 0 4px" }}>
              My Tickets
            </h1>
            <p style={{ fontSize: "13px", color: "var(--muted)", margin: 0 }}>
              Your support requests and their current status
            </p>
          </div>

          {loading && (
            <p style={{ fontSize: "14px", color: "var(--muted)" }}>Loading…</p>
          )}


          {error && (
            <p style={{ fontSize: "14px", color: "#c0392b" }}>{error}</p>
          )}

          {!loading && !error && tickets.length === 0 && (
            <div style={{
              textAlign: "center", padding: "60px 24px",
              background: "var(--paper)", border: "1px solid var(--border)",
              borderRadius: "16px",
            }}>
              <div style={{ fontSize: "36px", marginBottom: "12px" }}>🎫</div>
              <p style={{ fontSize: "15px", fontWeight: 500, color: "var(--text)", margin: "0 0 6px" }}>
                No tickets yet
              </p>
              <p style={{ fontSize: "13px", color: "var(--muted)", margin: "0 0 20px" }}>
                Your support tickets will appear here.
              </p>
              <Link href="/chat" style={{
                display: "inline-block", padding: "8px 20px",
                background: "var(--accent)", color: "#fff",
                borderRadius: "10px", fontSize: "13px", fontWeight: 500,
                textDecoration: "none",
              }}>
                Start a chat
              </Link>
            </div>
          )}

          {/* Ticket list */}
          <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
            {tickets.map((t) => {
              const st = STATUS_STYLE[t.status] ?? STATUS_STYLE["closed"];
              return (
                <div key={t.ticket_id} style={{
                  background: "var(--paper)",
                  border: "1px solid var(--border)",
                  borderRadius: "14px", padding: "18px 20px",
                }}>
                  {/* Top row */}
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "8px" }}>
                    <span style={{ fontFamily: "monospace", fontSize: "12px", fontWeight: 600, color: "var(--muted)" }}>
                      {t.ticket_id}
                    </span>
                    <span style={{
                      padding: "3px 10px", borderRadius: "20px",
                      fontSize: "11px", fontWeight: 500,
                      background: st.bg, color: st.color,
                    }}>
                      {st.label}
                    </span>
                  </div>

                  {/* Summary */}
                  <p style={{ fontSize: "14px", color: "var(--text)", margin: "0 0 6px", lineHeight: 1.5 }}>
                    {t.summary}
                  </p>

                  {t.order_id && (
                    <p style={{ fontSize: "12px", color: "var(--muted)", margin: "0 0 6px" }}>
                      Order: {t.order_id}
                    </p>
                  )}

                  {/* Staff reply */}
                  {t.staff_reply && (
                    <div style={{
                      marginTop: "12px", padding: "10px 14px",
                      background: "var(--accent-2)", borderRadius: "10px",
                    }}>
                      <p style={{ fontSize: "11px", fontWeight: 600, color: "var(--accent)", margin: "0 0 4px" }}>
                        Staff reply
                      </p>
                      <p style={{ fontSize: "13px", color: "var(--text)", margin: 0, lineHeight: 1.5 }}>
                        {t.staff_reply}
                      </p>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Back link */}
          <div style={{ marginTop: "24px" }}>
            <Link href="/chat" style={{
              fontSize: "13px", color: "var(--muted)",
              textDecoration: "none", display: "inline-flex", alignItems: "center", gap: "4px",
            }}>
              ← Back to chat
            </Link>
          </div>
        </div>
      </main>
    </div>
  );
}
