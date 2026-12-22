"""
Feature 5: FastAPI backend for the customer assistant.

Endpoints:
  GET  /api/health   — health check, no auth
  POST /api/login    — returns session token
  POST /api/logout   — invalidates session token
  POST /api/chat     — sends a message to the customer agent
  GET  /api/tickets  — lists the customer's own tickets
"""
from __future__ import annotations

import os
import secrets
import time
from typing import Any

from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel

from copilot.logs import log_event
from copilot.customer_agent import load_customers, check_login, build_customer_agent, chat_once


# ── Pydantic request models ───────────────────────────────────────────────────

class LoginRequest(BaseModel):
    customer_id: str
    last4: str


class ChatRequest(BaseModel):
    chat_id: str
    message: str


# ── App factory ───────────────────────────────────────────────────────────────

_bearer = HTTPBearer(auto_error=False)


def create_app(
    model: Any = None,
    store: Any = None,
    desk: Any = None,
    search: Any = None,
    customers: dict | None = None,
    log_path: str = "logs/copilot.jsonl",
    frontend_origin: str | None = None,
    max_messages: int | None = None,
) -> FastAPI:
    """Create and return the FastAPI application.

    Any argument left as None is built from settings (.env).
    Tests pass fakes directly so no real API calls are made.
    """
    from copilot.config import get_model as _get_model
    from copilot.store import Store

    # Resolve None → real objects from settings
    if model is None:
        model = _get_model()
    if store is None:
        store = Store("data")
    if desk is None:
        from copilot.tickets import TicketDesk
        desk = TicketDesk(os.getenv("DB_PATH", ":memory:"))
    if search is None:
        from copilot.config import get_embeddings, get_vector_client
        from copilot.knowledge import HelpSearch
        search = HelpSearch(get_vector_client(), get_embeddings())
    if customers is None:
        customers = load_customers()
    if max_messages is None:
        max_messages = int(os.getenv("MAX_MESSAGES_PER_10_MIN", "20"))
    if frontend_origin is None:
        frontend_origin = os.getenv("FRONTEND_ORIGIN", "")

    app = FastAPI(title="QuickBasket Customer Assistant")

    # CORS — only the configured frontend origin may call from a browser (A10)
    if frontend_origin:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[frontend_origin],
            allow_methods=["*"],
            allow_headers=["*"],
            allow_credentials=True,
        )

    # ── In-memory state (fresh per create_app() call — never shared) ──────────
    _sessions:    dict[str, dict]        = {}   # token → {customer_id, name}
    _msg_times:   dict[str, list[float]] = {}   # customer_id → [timestamps]  G15
    _login_fails: dict[str, list[float]] = {}   # customer_id → [timestamps]  G16

    agent = build_customer_agent(
        model=model,
        store=store,
        desk=desk,
        search=search,
        customers=customers,
        log_path=log_path,
    )

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _prune(d: dict, key: str, window: int = 600) -> None:
        """Remove timestamps older than window seconds from d[key]."""
        cutoff = time.time() - window
        d[key]  = [t for t in d.get(key, []) if t > cutoff]

    def _get_session(
        creds: HTTPAuthorizationCredentials = Depends(_bearer),
    ) -> dict:
        """FastAPI dependency: resolve Bearer token → session dict or raise 401."""
        if creds is None:
            raise HTTPException(status_code=401, detail="Not authenticated")
        session = _sessions.get(creds.credentials)
        if session is None:
            raise HTTPException(status_code=401, detail="Invalid or expired token")
        return session

    # ── Endpoints ─────────────────────────────────────────────────────────────

    @app.get("/api/health")
    def health():
        """Health check — no auth required."""
        return {"status": "ok"}

    @app.post("/api/login")
    def login(body: LoginRequest):
        """Log in with customer ID and last 4 digits of phone number.

        Returns a session token on success (A2).
        Wrong ID and wrong digits return the same 401 message (A1).
        After 5 wrong attempts for one ID in 10 minutes, that ID is locked (G16).
        """
        cid = body.customer_id

        # G16: check lockout before anything else
        _prune(_login_fails, cid)
        if len(_login_fails.get(cid, [])) >= 5:
            log_event(log_path, "rate_limited", customer_id=cid, level="WARNING")
            raise HTTPException(status_code=429,
                                detail="Wrong customer ID or digits.")

        if not check_login(customers, cid, body.last4):
            _login_fails.setdefault(cid, []).append(time.time())
            log_event(log_path, "login", customer_id=cid, ok=False, level="WARNING")
            raise HTTPException(status_code=401,
                                detail="Wrong customer ID or digits.")

        # Successful login — generate unguessable token (A2)
        token = secrets.token_urlsafe()
        name  = customers[cid]["name"]
        _sessions[token] = {"customer_id": cid, "name": name}
        log_event(log_path, "login", customer_id=cid, ok=True)
        return {"token": token, "customer_id": cid, "name": name}

    @app.post("/api/logout")
    def logout(request: Request, session: dict = Depends(_get_session)):
        """Invalidate the current session token."""
        auth  = request.headers.get("Authorization", "")
        token = auth.removeprefix("Bearer ").strip()
        _sessions.pop(token, None)
        return {"ok": True}

    @app.post("/api/chat")
    def chat(body: ChatRequest, session: dict = Depends(_get_session)):
        """Send a message to the customer assistant.

        Returns reply text, sources used, and ticket info if one was created (A9).
        Rate-limited to max_messages per 10 minutes per customer (G15).
        """
        cid = session["customer_id"]

        # G15: rate limit per customer ID
        _prune(_msg_times, cid)
        if len(_msg_times.get(cid, [])) >= max_messages:
            log_event(log_path, "rate_limited", customer_id=cid, level="WARNING")
            raise HTTPException(status_code=429,
                                detail="Too many messages. Please wait a moment.")

        _msg_times.setdefault(cid, []).append(time.time())

        # T4/T5: detect handover BEFORE the agent runs
        from copilot.tickets import detect_handover, REASONS
        pre_ticket = None
        reason = detect_handover(body.message)
        if reason:
            t = desk.create(customer_id=cid, reason=reason,
                            summary=body.message[:200])
            if t.get("ok"):
                pre_ticket = {"ticket_id": t["ticket_id"], "status": t["status"]}
                log_event(log_path, "ticket_created", customer_id=cid,
                          ticket_id=t["ticket_id"], reason=reason,
                          priority=REASONS[reason])    # T12
                log_event(log_path, "escalated", customer_id=cid,
                          reason=reason, ticket_id=t["ticket_id"])  # T12

        # A11: never crash — wrap agent call in try/except
        try:
            result = chat_once(agent, cid, body.chat_id, body.message)
        except Exception as exc:
            log_event(log_path, "error", customer_id=cid, error=str(exc))
            result = {
                "reply":   "Sorry, something went wrong. Would you like me to create a support ticket?",
                "sources": [],
                "ticket":  None,
            }

        # T9: if pre-agent ticket was created and agent didn't create one, merge it
        if pre_ticket and not result.get("ticket"):
            result["ticket"] = pre_ticket
            result["reply"] = (
                result.get("reply", "") +
                f"\n\nYour request has been escalated. "
                f"Ticket {pre_ticket['ticket_id']} (status: {pre_ticket['status']}). "
                "Our team replies within 24 hours."
            )

        return {"chat_id": body.chat_id, **result}

    @app.get("/api/tickets")
    def tickets(session: dict = Depends(_get_session)):
        """List the current customer's own tickets (A8, T10)."""
        cid = session["customer_id"]
        return {"tickets": desk.for_customer(cid)}

    return app
