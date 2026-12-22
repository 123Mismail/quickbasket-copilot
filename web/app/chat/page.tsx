"use client";

import { useState, useRef, useEffect, FormEvent } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { sendMessage, logout } from "@/lib/api";

interface Message {
  role:    "user" | "assistant";
  content: string;
  sources: string[];
  ticket:  { ticket_id: string; status: string } | null;
}

export default function ChatPage() {
  const router              = useRouter();
  const { token, clearAuth } = useAuth();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput]       = useState("");
  const [loading, setLoading]   = useState(false);
  const [chatId, setChatId]     = useState("");   // empty on server, UUID on client
  const bottomRef               = useRef<HTMLDivElement>(null);

  // Generate chatId only on the client to avoid SSR hydration mismatch
  useEffect(() => {
    setChatId(crypto.randomUUID());
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function handleSend(text: string) {
    if (!text.trim() || !token) return;
    const userMsg: Message = { role: "user", content: text, sources: [], ticket: null };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);
    try {
      const res = await sendMessage(token, chatId, text);
      const assistantMsg: Message = {
        role:    "assistant",
        content: res.reply,
        sources: res.sources ?? [],
        ticket:  res.ticket ?? null,
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err: unknown) {
      const errMsg = err instanceof Error ? err.message : "Something went wrong.";
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: errMsg, sources: [], ticket: null },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    handleSend(input);
  }

  function handleNewChat() {
    setMessages([]);
    setInput("");
    setChatId(crypto.randomUUID());
  }

  async function handleLogout() {
    if (token) {
      try { await logout(token); } catch { /* ignore */ }
    }
    clearAuth();
    router.push("/");
  }

  return (
    <div className="flex flex-col h-screen max-w-2xl mx-auto">
      {/* Header */}
      <header className="flex items-center justify-between border-b bg-white px-4 py-3 shrink-0">
        <h1 className="font-semibold text-gray-900">QuickBasket Support</h1>
        <div className="flex gap-2">
          <a href="/tickets" className="text-sm text-blue-600 hover:underline">
            My Tickets
          </a>
          <button
            onClick={handleNewChat}
            className="rounded px-3 py-1 text-sm font-medium text-gray-600
                       hover:bg-gray-100 border border-gray-300"
          >
            New chat
          </button>
          <button
            onClick={handleLogout}
            className="rounded px-3 py-1 text-sm font-medium text-red-600
                       hover:bg-red-50 border border-red-300"
          >
            Log out
          </button>
        </div>
      </header>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-4 bg-gray-50">
        {messages.length === 0 && (
          <p className="text-center text-sm text-gray-400 mt-8">
            Start a conversation with QuickBasket support.
          </p>
        )}
        {messages.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
            <div className={`max-w-[80%] rounded-2xl px-4 py-2 text-sm ${
              msg.role === "user"
                ? "bg-blue-600 text-white"
                : "bg-white border border-gray-200 text-gray-800"
            }`}>
              <p className="whitespace-pre-wrap">{msg.content}</p>

              {/* W3: sources */}
              {msg.sources.length > 0 && (
                <div className="mt-2 space-y-1">
                  {msg.sources.map((src, j) => (
                    <p key={j} className="text-xs text-gray-500 italic">
                      From: {src}
                    </p>
                  ))}
                </div>
              )}

              {/* W4: ticket info */}
              {msg.ticket && (
                <div className="mt-2 rounded bg-yellow-50 border border-yellow-200 px-2 py-1 text-xs text-yellow-800">
                  🎫 Ticket {msg.ticket.ticket_id} — {msg.ticket.status}
                </div>
              )}
            </div>
          </div>
        ))}

        {/* W2c: typing indicator */}
        {loading && (
          <div className="flex justify-start">
            <div className="rounded-2xl bg-white border border-gray-200 px-4 py-2 text-sm text-gray-500 italic">
              typing…
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Footer */}
      <div className="border-t bg-white px-4 py-3 space-y-2 shrink-0">
        {/* W6: Talk to a person */}
        <button
          onClick={() => handleSend("I want to talk to a real person")}
          disabled={loading}
          className="text-sm text-blue-600 hover:underline disabled:text-gray-400"
        >
          Talk to a person
        </button>

        {/* W2b: message input */}
        <form onSubmit={handleSubmit} className="flex gap-2">
          <input
            type="text"
            placeholder="Type a message…"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={loading}
            className="flex-1 rounded-full border border-gray-300 px-4 py-2 text-sm
                       focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-gray-100"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="rounded-full bg-blue-600 px-5 py-2 text-sm font-medium text-white
                       hover:bg-blue-700 disabled:bg-blue-300"
          >
            Send
          </button>
        </form>
      </div>
    </div>
  );
}
