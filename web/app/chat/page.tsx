"use client";

import { useState, useRef, useEffect, FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/context/AuthContext";
import { sendMessage, logout } from "@/lib/api";

interface Message {
  role:    "user" | "assistant";
  content: string;
  sources: string[];
  ticket:  { ticket_id: string; status: string } | null;
}

export default function ChatPage() {
  const router               = useRouter();
  const { token, name, clearAuth } = useAuth();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput]       = useState("");
  const [loading, setLoading]   = useState(false);
  const [chatId, setChatId]     = useState("");
  const bottomRef               = useRef<HTMLDivElement>(null);

  useEffect(() => { setChatId(crypto.randomUUID()); }, []);
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, loading]);

  async function handleSend(text: string) {
    if (!text.trim() || !token) return;
    setMessages((prev) => [...prev, { role: "user", content: text, sources: [], ticket: null }]);
    setInput("");
    setLoading(true);
    try {
      const res = await sendMessage(token, chatId, text);
      setMessages((prev) => [...prev, {
        role: "assistant", content: res.reply,
        sources: res.sources ?? [], ticket: res.ticket ?? null,
      }]);
    } catch (err: unknown) {
      setMessages((prev) => [...prev, {
        role: "assistant",
        content: err instanceof Error ? err.message : "Something went wrong.",
        sources: [], ticket: null,
      }]);
    } finally {
      setLoading(false);
    }
  }

  function handleNewChat() {
    setMessages([]);
    setInput("");
    setChatId(crypto.randomUUID());
  }

  async function handleLogout() {
    if (token) { try { await logout(token); } catch { /* ignore */ } }
    // Reset chat state before navigating — Next.js router cache keeps this
    // component alive in memory, so without this the next customer would see
    // the previous customer's messages and inherit their chatId.
    setMessages([]);
    setInput("");
    setChatId(crypto.randomUUID());
    clearAuth();
    router.push("/");
  }

  return (
    <div style={{ display: "flex", height: "100vh", background: "var(--canvas)", overflow: "hidden" }}>

      {/* ── Sidebar ───────────────────────────────────────────────── */}
      <aside className="sidebar" style={{
        width: "240px", flexShrink: 0,
        background: "var(--surface)",
        borderRight: "1px solid var(--border)",
        flexDirection: "column",
        padding: "16px 12px",
      }}>
        {/* Logo */}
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

        {/* New chat */}
        <button
          onClick={handleNewChat}
          aria-label="New chat"
          style={{
            display: "flex", alignItems: "center", gap: "8px",
            width: "100%", padding: "8px 10px",
            fontSize: "13px", fontWeight: 500, color: "var(--text)",
            background: "transparent", border: "1px solid var(--border)",
            borderRadius: "8px", cursor: "pointer", marginBottom: "8px",
            transition: "background 0.1s",
          }}
        >
          <span style={{ fontSize: "16px" }}>✏️</span> New chat
        </button>

        {/* Nav links */}
        <nav style={{ display: "flex", flexDirection: "column", gap: "2px" }}>
          <Link href="/chat" style={{
            display: "flex", alignItems: "center", gap: "8px",
            padding: "8px 10px", borderRadius: "8px",
            fontSize: "13px", color: "var(--text)",
            background: "var(--paper)", textDecoration: "none",
            fontWeight: 500,
          }}>
            <span>💬</span> Chat
          </Link>
          <Link href="/tickets" style={{
            display: "flex", alignItems: "center", gap: "8px",
            padding: "8px 10px", borderRadius: "8px",
            fontSize: "13px", color: "var(--muted)",
            textDecoration: "none", transition: "background 0.1s",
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

      {/* ── Main chat area ────────────────────────────────────────── */}
      <main style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>

        {/* Mobile top bar */}
        <div className="mobile-topbar">
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <div style={{
              width: "26px", height: "26px", borderRadius: "6px",
              background: "var(--accent)",
              display: "flex", alignItems: "center", justifyContent: "center",
              fontSize: "13px",
            }}>⚡</div>
            <span style={{ fontSize: "14px", fontWeight: 600, color: "var(--text)" }}>QuickBasket</span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
            <Link href="/tickets" style={{ fontSize: "13px", color: "var(--muted)", textDecoration: "none" }}>Tickets</Link>
            <button onClick={handleNewChat} aria-label="New chat" style={{ background: "none", border: "none", cursor: "pointer", color: "var(--muted)", fontSize: "16px", padding: "2px" }}>✏️</button>
            <button onClick={handleLogout} aria-label="Log out" style={{ background: "none", border: "none", cursor: "pointer", color: "var(--muted)", fontSize: "16px", padding: "2px" }}>↩</button>
          </div>
        </div>

        {/* Messages */}
        <div style={{
          flex: 1, overflowY: "auto", padding: "32px 24px",
          display: "flex", flexDirection: "column",
        }}>
          {messages.length === 0 && (
            <div style={{
              flex: 1, display: "flex", flexDirection: "column",
              alignItems: "center", justifyContent: "center", textAlign: "center",
            }}>
              <div style={{
                width: "56px", height: "56px", borderRadius: "16px",
                background: "var(--accent)", marginBottom: "20px",
                display: "flex", alignItems: "center", justifyContent: "center",
                fontSize: "26px",
              }}>⚡</div>
              <h2 style={{ fontSize: "22px", fontWeight: 600, color: "var(--text)", margin: "0 0 8px" }}>
                How can I help you today?
              </h2>
              <p style={{ fontSize: "14px", color: "var(--muted)", maxWidth: "380px", lineHeight: 1.6 }}>
                Ask about your orders, refund policy, or anything QuickBasket.
              </p>

              {/* Quick action chips */}
              <div style={{ display: "flex", gap: "8px", marginTop: "24px", flexWrap: "wrap", justifyContent: "center" }}>
                {["Track my order", "Refund policy", "What is your return policy?", "My tickets"].map((chip) => (
                  <button key={chip}
                    onClick={() => handleSend(chip)}
                    style={{
                      padding: "7px 14px", fontSize: "13px",
                      color: "var(--text)", background: "var(--paper)",
                      border: "1px solid var(--border)", borderRadius: "20px",
                      cursor: "pointer", transition: "background 0.1s",
                    }}
                  >{chip}</button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg, i) => (
            <div key={i} style={{
              display: "flex",
              justifyContent: msg.role === "user" ? "flex-end" : "flex-start",
              marginBottom: "20px",
            }}>
              {/* Assistant avatar */}
              {msg.role === "assistant" && (
                <div style={{
                  width: "28px", height: "28px", borderRadius: "50%",
                  background: "var(--accent)", flexShrink: 0, marginRight: "10px", marginTop: "2px",
                  display: "flex", alignItems: "center", justifyContent: "center",
                  fontSize: "13px",
                }}>⚡</div>
              )}

              <div style={{ maxWidth: "72%", display: "flex", flexDirection: "column", gap: "6px" }}>
                {/* Bubble */}
                <div style={{
                  padding: "12px 16px",
                  borderRadius: msg.role === "user" ? "18px 18px 4px 18px" : "4px 18px 18px 18px",
                  background: msg.role === "user" ? "var(--accent)" : "var(--paper)",
                  border: msg.role === "user" ? "none" : "1px solid var(--border)",
                  color: msg.role === "user" ? "#fff" : "var(--text)",
                  fontSize: "14px",
                  lineHeight: 1.6,
                  // Serif font for assistant — editorial Claude-like style
                  fontFamily: msg.role === "assistant"
                    ? "Georgia, 'Times New Roman', serif"
                    : "inherit",
                }}>
                  <p style={{ margin: 0, whiteSpace: "pre-wrap" }}>{msg.content}</p>
                </div>

                {/* Sources (W3) */}
                {msg.sources.length > 0 && (
                  <div style={{ display: "flex", flexDirection: "column", gap: "4px", paddingLeft: "4px" }}>
                    {msg.sources.map((src, j) => (
                      <span key={j} style={{
                        fontSize: "12px", color: "var(--muted)",
                        display: "flex", alignItems: "center", gap: "4px",
                      }}>
                        <span style={{ color: "var(--accent)" }}>↗</span> {src}
                      </span>
                    ))}
                  </div>
                )}

                {/* Ticket info (W4) */}
                {msg.ticket && (
                  <div style={{
                    padding: "8px 12px",
                    background: "var(--accent-2)", borderRadius: "10px",
                    fontSize: "12px", color: "var(--text)",
                    display: "flex", alignItems: "center", gap: "6px",
                  }}>
                    <span>🎫</span>
                    <span>Ticket <strong>{msg.ticket.ticket_id}</strong> — {msg.ticket.status}</span>
                  </div>
                )}
              </div>
            </div>
          ))}

          {/* Typing indicator (W2c) */}
          {loading && (
            <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "20px" }}>
              <div style={{
                width: "28px", height: "28px", borderRadius: "50%",
                background: "var(--accent)", flexShrink: 0,
                display: "flex", alignItems: "center", justifyContent: "center", fontSize: "13px",
              }}>⚡</div>
              <div style={{
                padding: "12px 16px",
                background: "var(--paper)", border: "1px solid var(--border)",
                borderRadius: "4px 18px 18px 18px",
                fontSize: "13px", color: "var(--muted)",
                fontStyle: "italic",
              }}>
                typing…
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Input area */}
        <div style={{
          borderTop: "1px solid var(--border)",
          background: "var(--paper)",
          padding: "16px 24px 20px",
        }}>
          {/* Talk to a person (W6) */}
          <div style={{ marginBottom: "10px" }}>
            <button
              onClick={() => handleSend("I want to talk to a real person")}
              disabled={loading}
              aria-label="Talk to a person"
              style={{
                fontSize: "12px", color: "var(--muted)",
                background: "none", border: "none", cursor: "pointer",
                padding: 0, textDecoration: "underline",
                textDecorationStyle: "dotted",
              }}
            >
              Talk to a person
            </button>
          </div>

          {/* Input row */}
          <form onSubmit={(e: FormEvent) => { e.preventDefault(); handleSend(input); }}
            style={{
              display: "flex", alignItems: "flex-end", gap: "10px",
              background: "var(--surface)",
              border: "1px solid var(--border)",
              borderRadius: "14px", padding: "10px 10px 10px 16px",
            }}
          >
            <textarea
              rows={1}
              placeholder="Type a message…"
              value={input}
              disabled={loading}
              onChange={(e) => {
                setInput(e.target.value);
                e.target.style.height = "auto";
                e.target.style.height = Math.min(e.target.scrollHeight, 120) + "px";
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleSend(input);
                }
              }}
              style={{
                flex: 1, resize: "none", border: "none", outline: "none",
                background: "transparent", fontSize: "14px",
                color: "var(--text)", lineHeight: 1.5,
                fontFamily: "inherit", overflow: "hidden",
                minHeight: "22px",
              }}
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              aria-label="Send"
              style={{
                width: "34px", height: "34px", borderRadius: "50%",
                background: input.trim() && !loading ? "var(--text)" : "var(--border)",
                border: "none", cursor: input.trim() && !loading ? "pointer" : "not-allowed",
                display: "flex", alignItems: "center", justifyContent: "center",
                flexShrink: 0, transition: "background 0.15s",
              }}
            >
              <svg width="14" height="14" viewBox="0 0 16 16" fill="none">
                <path d="M8 1L15 8L8 15M15 8H1" stroke="#FAF9F5" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
            </button>
          </form>

          <p style={{ fontSize: "11px", color: "var(--muted)", textAlign: "center", marginTop: "8px" }}>
            QuickBasket Support · Karachi
          </p>
        </div>
      </main>
    </div>
  );
}
