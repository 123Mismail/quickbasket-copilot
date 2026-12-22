"""
Feature 5 tests — Customer Agent and Backend (A1–A12, G15, G16).

All tests are offline:
  - FakeChatModel  — scripted replies, no Gemini call
  - DeskStub       — minimal desk, no SQLite (TicketDesk comes in Feature 6)
  - FakeSearch     — scripted search results, no Qdrant call
  - Store("data", today="2026-12-21")  — real store, reads local JSON files
  - TestClient     — in-process FastAPI test client, no network

Customer reference (from data/customers.json):
  C-101  phone 0300-1234567  last4=4567
  C-102  phone 0373-1345678  last4=5678
"""
import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from tests.fakes import FakeChatModel, DeskStub, tool_call
from copilot.customer_agent import (
    load_customers,
    check_login,
    CustomerContext,
    CUSTOMER_TOOL_NAMES,
    build_customer_agent,
    chat_once,
)
from copilot.store import Store
from copilot.api import create_app


# ── Shared test data ──────────────────────────────────────────────────────────

CUSTOMERS = load_customers("data/customers.json")

C101_ID = "C-101"
C101_L4 = "4567"   # last 4 digits of "0300-1234567"
C102_ID = "C-102"
C102_L4 = "5678"   # last 4 digits of "0373-1345678"


# ── Fake helpers ──────────────────────────────────────────────────────────────

class FakeSearch:
    """Always returns one search result with a known source."""
    def search(self, query: str) -> dict:
        return {
            "found": True,
            "results": [
                {
                    "text":   "Refunds must be requested within 7 days.",
                    "source": "Refund policy › How to request a refund",
                    "file":   "07-refund-policy.md",
                    "score":  0.92,
                }
            ],
            "error": None,
        }


class FakeSearchNotFound:
    """Always returns found=False — simulates no matching help content."""
    def search(self, query: str) -> dict:
        return {"found": False, "results": [], "error": None}


def _make_client(model, search=None, max_messages: int = 20, tmp_path=None):
    """Build a TestClient with all fakes injected into create_app."""
    log = str(tmp_path / "test.jsonl") if tmp_path else "logs/test_f5.jsonl"
    return TestClient(
        create_app(
            model=model,
            store=Store("data", today="2026-12-21"),
            desk=DeskStub(),
            search=search or FakeSearchNotFound(),
            customers=CUSTOMERS,
            log_path=log,
            frontend_origin=None,
            max_messages=max_messages,
        )
    )


def _login(client, customer_id: str = C101_ID, last4: str = C101_L4) -> str:
    """Log in and return the session token."""
    resp = client.post("/api/login", json={"customer_id": customer_id, "last4": last4})
    return resp.json().get("token", "")


def _auth(token: str) -> dict:
    """Return Authorization header dict for a token."""
    return {"Authorization": f"Bearer {token}"}


# ── K1 group: load_customers ──────────────────────────────────────────────────

def test_A1a_load_customers_returns_dict():
    """load_customers returns a dict keyed by customer_id.

    Checks that the JSON file is read correctly and each entry has
    the required fields: customer_id, name, phone.
    """
    assert isinstance(CUSTOMERS, dict)
    assert len(CUSTOMERS) > 0
    for cid, customer in CUSTOMERS.items():
        assert cid == customer["customer_id"]
        assert "name"  in customer
        assert "phone" in customer


# ── A1 group: check_login ─────────────────────────────────────────────────────

def test_A1b_check_login_correct():
    """Correct customer ID + correct last 4 digits → True.

    C-101's phone is "0300-1234567", so last 4 digits are "4567".
    """
    assert check_login(CUSTOMERS, C101_ID, C101_L4) is True


def test_A1c_check_login_wrong_last4():
    """Correct customer ID + wrong last 4 digits → False.

    Nobody learns whether the ID or the digits were wrong (A1).
    """
    assert check_login(CUSTOMERS, C101_ID, "0000") is False


def test_A1d_check_login_wrong_id():
    """Non-existent customer ID → False.

    Same return type as wrong digits — caller cannot distinguish (A1).
    """
    assert check_login(CUSTOMERS, "C-999", C101_L4) is False


def test_A1e_login_wrong_creds_same_message(tmp_path):
    """Wrong ID and wrong digits both return the identical 401 message (A1).

    Security rule: an attacker cannot tell which part was wrong.
    Both must return exactly "Wrong customer ID or digits."
    """
    client = _make_client(FakeChatModel(responses=["Hello"]), tmp_path=tmp_path)

    r_bad_id    = client.post("/api/login", json={"customer_id": "C-999",  "last4": C101_L4})
    r_bad_last4 = client.post("/api/login", json={"customer_id": C101_ID,  "last4": "0000"})

    assert r_bad_id.status_code    == 401
    assert r_bad_last4.status_code == 401
    assert r_bad_id.json()["detail"] == r_bad_last4.json()["detail"]
    assert r_bad_id.json()["detail"] == "Wrong customer ID or digits."


# ── A2 group: session token ───────────────────────────────────────────────────

def test_A2_login_endpoint_returns_token(tmp_path):
    """Successful login returns a non-empty token, customer_id, and name (A2).

    The token is generated with secrets.token_urlsafe() so it cannot be guessed.
    """
    client = _make_client(FakeChatModel(responses=["Hello"]), tmp_path=tmp_path)
    resp   = client.post("/api/login", json={"customer_id": C101_ID, "last4": C101_L4})

    assert resp.status_code == 200
    body = resp.json()
    assert "token"       in body
    assert "customer_id" in body
    assert "name"        in body
    assert len(body["token"])        > 10          # long enough to be unguessable
    assert body["customer_id"]       == C101_ID
    assert body["name"]              == CUSTOMERS[C101_ID]["name"]


def test_A2b_logout_invalidates_token(tmp_path):
    """After POST /api/logout, the same token is rejected with 401.

    The session is removed from the in-memory store so the token is dead.
    """
    client = _make_client(FakeChatModel(responses=["Hello"]), tmp_path=tmp_path)
    token  = _login(client)

    logout = client.post("/api/logout", headers=_auth(token))
    assert logout.status_code == 200
    assert logout.json()["ok"] is True

    # Same token is now invalid
    chat = client.post(
        "/api/chat",
        headers=_auth(token),
        json={"chat_id": "chat-1", "message": "hello"},
    )
    assert chat.status_code == 401


# ── A4 group: tool names ──────────────────────────────────────────────────────

def test_A4_customer_tool_names_has_exactly_8_tools():
    """CUSTOMER_TOOL_NAMES contains exactly the 8 tool names from A4.

    The lead's tests import this constant to verify the agent has the right tools.
    No more, no less.
    """
    expected = {
        "search_help", "get_my_orders", "get_order", "find_products",
        "check_refund", "request_refund", "create_ticket", "check_my_tickets",
    }
    assert set(CUSTOMER_TOOL_NAMES) == expected
    assert len(CUSTOMER_TOOL_NAMES) == 8


# ── A8 group: endpoints ───────────────────────────────────────────────────────

def test_A8_health_returns_ok(tmp_path):
    """GET /api/health returns 200 {"status": "ok"} with no auth required.

    Used by load balancers and monitoring to check the backend is alive.
    """
    client = _make_client(FakeChatModel(responses=["Hello"]), tmp_path=tmp_path)
    resp   = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


# ── A10 group: auth required ──────────────────────────────────────────────────

def test_A10a_chat_requires_token(tmp_path):
    """POST /api/chat without an Authorization header returns 401.

    Every chat message needs a valid session token (A10).
    """
    client = _make_client(FakeChatModel(responses=["Hello"]), tmp_path=tmp_path)
    resp   = client.post("/api/chat", json={"chat_id": "chat-1", "message": "hi"})
    assert resp.status_code == 401


def test_A10b_tickets_requires_token(tmp_path):
    """GET /api/tickets without a token returns 401.

    Customer ticket list is private — only accessible with a valid session.
    """
    client = _make_client(FakeChatModel(responses=["Hello"]), tmp_path=tmp_path)
    resp   = client.get("/api/tickets")
    assert resp.status_code == 401


# ── A6 group: thread isolation ────────────────────────────────────────────────

def test_A6_two_customers_same_chat_id_get_separate_threads():
    """C-101 and C-102 both using chat_id="shared" get independent threads.

    Thread ID = "customer_id:chat_id", so "C-101:shared" and "C-102:shared"
    are two completely separate LangGraph threads. Neither can see the other's history.
    """
    saver = InMemorySaver()
    agent = build_customer_agent(
        model=FakeChatModel(responses=["Hello"] * 4),
        store=Store("data", today="2026-12-21"),
        desk=DeskStub(),
        search=FakeSearchNotFound(),
        customers=CUSTOMERS,
        checkpointer=saver,
    )

    chat_once(agent, C101_ID, "shared", "hi")
    chat_once(agent, C102_ID, "shared", "hi")

    # Each customer has their own thread in the checkpointer
    state_101 = agent.get_state({"configurable": {"thread_id": f"{C101_ID}:shared"}})
    state_102 = agent.get_state({"configurable": {"thread_id": f"{C102_ID}:shared"}})

    msgs_101 = state_101.values.get("messages", [])
    msgs_102 = state_102.values.get("messages", [])

    # Both threads exist and have messages
    assert len(msgs_101) > 0
    assert len(msgs_102) > 0
    # They are separate objects — not the same list
    assert msgs_101 is not msgs_102


# ── A7 group: other customer's order ─────────────────────────────────────────

def test_A7_other_customer_order_returns_not_found():
    """get_order for another customer's order returns the same message as a missing order (A7).

    QB-1002 belongs to C-102. When C-101 asks about it, the tool must return
    "No order found with ID QB-1002." — exactly the same as a non-existent order.
    This prevents any customer data from leaking across accounts.
    """
    saver = InMemorySaver()
    agent = build_customer_agent(
        model=FakeChatModel(responses=[
            tool_call("get_order", {"order_id": "QB-1002"}),   # calls the tool
            "I could not find that order.",                     # final reply
        ]),
        store=Store("data", today="2026-12-21"),
        desk=DeskStub(),
        search=FakeSearchNotFound(),
        customers=CUSTOMERS,
        checkpointer=saver,
    )

    chat_once(agent, C101_ID, "chat-a7", "show me order QB-1002")

    # Inspect the tool message stored in the thread
    state = agent.get_state({"configurable": {"thread_id": f"{C101_ID}:chat-a7"}})
    tool_msgs = [
        m for m in state.values.get("messages", [])
        if getattr(m, "type", None) == "tool" and getattr(m, "name", "") == "get_order"
    ]

    assert len(tool_msgs) == 1
    assert "No order found with ID QB-1002." in tool_msgs[0].content


# ── A9 group: reply shape ─────────────────────────────────────────────────────

def test_A9_chat_reply_has_required_keys(tmp_path):
    """POST /api/chat response contains chat_id, reply, sources, and ticket (A9).

    The frontend needs all four keys on every response to render the chat correctly.
    """
    client = _make_client(
        FakeChatModel(responses=["Here is your answer."]),
        tmp_path=tmp_path,
    )
    token = _login(client)

    resp = client.post(
        "/api/chat",
        headers=_auth(token),
        json={"chat_id": "chat-1", "message": "what is the refund policy?"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "chat_id"  in body
    assert "reply"    in body
    assert "sources"  in body
    assert "ticket"   in body
    assert isinstance(body["sources"], list)
    assert body["chat_id"] == "chat-1"


# ── G15 group: rate limiting ──────────────────────────────────────────────────

def test_G15_exceeding_message_limit_returns_429(tmp_path):
    """The (max_messages+1)th chat message returns 429 Too Many Requests (G15).

    Set max_messages=3 so we only need 4 requests to trigger the limit.
    The first 3 succeed; the 4th is rejected.
    """
    client = _make_client(
        FakeChatModel(responses=["ok"] * 10),
        max_messages=3,
        tmp_path=tmp_path,
    )
    token = _login(client)

    for i in range(3):
        resp = client.post(
            "/api/chat",
            headers=_auth(token),
            json={"chat_id": "chat-1", "message": f"msg {i}"},
        )
        assert resp.status_code == 200, f"Message {i} should succeed"

    resp_over = client.post(
        "/api/chat",
        headers=_auth(token),
        json={"chat_id": "chat-1", "message": "one too many"},
    )
    assert resp_over.status_code == 429


# ── G16 group: login lockout ──────────────────────────────────────────────────

def test_G16_lockout_after_5_wrong_logins(tmp_path):
    """5 consecutive wrong logins for one customer ID lock it out for 10 minutes (G16).

    The 6th attempt — even with the correct last4 — returns 429.
    This stops attackers from brute-forcing the 4-digit PIN.
    """
    client = _make_client(FakeChatModel(responses=["Hello"]), tmp_path=tmp_path)

    # 5 wrong attempts
    for _ in range(5):
        resp = client.post(
            "/api/login",
            json={"customer_id": C101_ID, "last4": "0000"},
        )
        assert resp.status_code == 401

    # 6th attempt — correct credentials — but ID is now locked
    locked = client.post(
        "/api/login",
        json={"customer_id": C101_ID, "last4": C101_L4},
    )
    assert locked.status_code == 429
