"use client";

import { useState, useEffect } from "react";
import { useAuth } from "@/context/AuthContext";
import { getTickets, Ticket } from "@/lib/api";

const STATUS_COLOURS: Record<string, string> = {
  open:                 "bg-blue-100 text-blue-800",
  in_progress:          "bg-yellow-100 text-yellow-800",
  waiting_on_customer:  "bg-purple-100 text-purple-800",
  resolved:             "bg-green-100 text-green-800",
  closed:               "bg-gray-100 text-gray-600",
};

export default function TicketsPage() {
  const { token }                   = useAuth();
  const [tickets, setTickets]       = useState<Ticket[]>([]);
  const [loading, setLoading]       = useState(true);
  const [error, setError]           = useState("");

  useEffect(() => {
    if (!token) return;
    getTickets(token)
      .then((res) => setTickets(res.tickets))
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Failed to load tickets.")
      )
      .finally(() => setLoading(false));
  }, [token]);

  return (
    <div className="max-w-2xl mx-auto px-4 py-6">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-semibold text-gray-900">My Tickets</h1>
        <a href="/chat" className="text-sm text-blue-600 hover:underline">
          ← Back to chat
        </a>
      </div>

      {/* Loading */}
      {loading && (
        <p className="text-sm text-gray-500">Loading tickets…</p>
      )}

      {/* Error */}
      {error && (
        <p className="text-sm text-red-600">{error}</p>
      )}

      {/* Empty state (W5a) */}
      {!loading && !error && tickets.length === 0 && (
        <p className="text-sm text-gray-500">No tickets yet.</p>
      )}

      {/* Ticket list (W5a, W5b) */}
      {tickets.length > 0 && (
        <ul className="space-y-4">
          {tickets.map((t) => (
            <li
              key={t.ticket_id}
              className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm"
            >
              <div className="flex items-center justify-between mb-1">
                <span className="font-mono text-sm font-semibold text-gray-900">
                  {t.ticket_id}
                </span>
                <span className={`rounded-full px-2 py-0.5 text-xs font-medium
                  ${STATUS_COLOURS[t.status] ?? "bg-gray-100 text-gray-600"}`}>
                  {t.status.replace(/_/g, " ")}
                </span>
              </div>

              <p className="text-sm text-gray-700">{t.summary}</p>

              {t.order_id && (
                <p className="mt-1 text-xs text-gray-500">Order: {t.order_id}</p>
              )}

              {/* Staff reply (W5b) */}
              {t.staff_reply && (
                <div className="mt-2 rounded bg-green-50 border border-green-200 px-3 py-2">
                  <p className="text-xs font-medium text-green-700 mb-0.5">Staff reply</p>
                  <p className="text-sm text-green-900">{t.staff_reply}</p>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
