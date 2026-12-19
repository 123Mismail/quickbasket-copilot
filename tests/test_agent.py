"""
Agent tests (R24–R28, G8, L1, L5).
Never calls the real model — uses FakeChatModel from tests/fakes.py.
All log files go to pytest's tmp_path.
"""
import json
from pathlib import Path
import pytest

from copilot.store import Store
from copilot.agent import build_agent, TOOL_NAMES
from tests.fakes import FakeChatModel, tool_call

DATA  = "data"
TODAY = "2026-12-21"


def make_store():
    return Store(DATA, today=TODAY)


def make_agent(fake, tmp_path):
    return build_agent(fake, make_store(), log_path=str(tmp_path / "log.jsonl"))


# ── R24: five tools ─────────────────────────────────────────────────────────

def test_R24a_agent_has_five_tools():
    assert len(TOOL_NAMES) == 5
    assert set(TOOL_NAMES) == {
        "get_order", "find_products", "check_refund", "issue_refund", "create_ticket"
    }


# ── R25: system prompt contains policies ────────────────────────────────────

def test_R25a_system_prompt_contains_policies(tmp_path):
    from langchain_core.messages import SystemMessage

    fake  = FakeChatModel(responses=["How can I help you today?"])
    agent = build_agent(fake, make_store(), log_path=str(tmp_path / "log.jsonl"))

    agent.invoke("hello", thread_id="t-r25")

    # The first call to the model must include a SystemMessage with policies text
    assert len(fake.recorded_inputs) >= 1
    messages = fake.recorded_inputs[0]
    system_texts = [m.content for m in messages if isinstance(m, SystemMessage)]

    assert system_texts, "No SystemMessage found in messages sent to model"
    system_content = system_texts[0]

    # Key phrases from data/policies.md
    assert "QuickBasket" in system_content
    assert "Refunds" in system_content


# ── R24-b: agent calls get_order tool ───────────────────────────────────────

def test_R24b_agent_calls_get_order(tmp_path):
    fake = FakeChatModel(responses=[
        tool_call("get_order", {"order_id": "QB-1001"}),
        "Your order QB-1001 has been delivered.",
    ])
    agent = make_agent(fake, tmp_path)
    reply = agent.invoke("Where is my order QB-1001?", thread_id="t-r24b")

    assert isinstance(reply, str)
    assert len(reply) > 0
    assert fake.call_count >= 2


# ── R26: memory across messages ──────────────────────────────────────────────

def test_R26a_agent_remembers_earlier_message(tmp_path):
    fake = FakeChatModel(responses=[
        "Got it, I will look that up.",
        "Your order QB-1001 has been delivered.",
    ])
    agent = make_agent(fake, tmp_path)

    agent.invoke("My order is QB-1001", thread_id="t-r26")
    agent.invoke("What is its status?",  thread_id="t-r26")

    # Second call's messages must include the first human message
    second_call_messages = fake.recorded_inputs[1]
    contents = [m.content for m in second_call_messages]
    assert any("QB-1001" in c for c in contents)


# ── R28: tool error does not crash ───────────────────────────────────────────

def test_R28a_tool_error_does_not_crash(tmp_path, monkeypatch):
    # Script model to call get_order, then give a final reply
    fake = FakeChatModel(responses=[
        tool_call("get_order", {"order_id": "QB-1001"}),
        "Sorry, I encountered an issue. I can create a ticket if you like.",
    ])
    # Patch store.get_order to raise
    store = make_store()
    monkeypatch.setattr(store, "get_order", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("DB error")))

    agent = build_agent(fake, store, log_path=str(tmp_path / "log.jsonl"))
    reply = agent.invoke("Look up QB-1001", thread_id="t-r28")

    assert isinstance(reply, str)   # must not crash


# ── G8: issue_refund pauses for staff approval ───────────────────────────────

def test_G8a_issue_refund_pauses_for_approval(tmp_path, monkeypatch):
    fake = FakeChatModel(responses=[
        tool_call("issue_refund", {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"}),
        "Your refund RF-0001 has been issued.",
    ])
    # Auto-approve via monkeypatched input
    monkeypatch.setattr("builtins.input", lambda _: "approve")

    agent = make_agent(fake, tmp_path)
    reply = agent.invoke("Please refund F-102 on QB-1001", thread_id="t-g8")

    assert isinstance(reply, str)
    assert len(reply) > 0


# ── L1: agent writes log file ────────────────────────────────────────────────

def test_L1a_agent_writes_log_file(tmp_path):
    fake  = FakeChatModel(responses=["Hello!"])
    log_p = str(tmp_path / "log.jsonl")
    agent = build_agent(fake, make_store(), log_path=log_p)

    agent.invoke("hi", thread_id="t-l1")

    assert Path(log_p).exists()
    lines = Path(log_p).read_text().strip().splitlines()
    assert len(lines) >= 1
    for line in lines:
        json.loads(line)   # each line must be valid JSON


# ── L5: tool_call log line has required fields ───────────────────────────────

def test_L5a_agent_logs_tool_call_with_fields(tmp_path):
    fake  = FakeChatModel(responses=[
        tool_call("get_order", {"order_id": "QB-1001"}),
        "Order found.",
    ])
    log_p = str(tmp_path / "log.jsonl")
    agent = build_agent(fake, make_store(), log_path=log_p)

    agent.invoke("Where is QB-1001?", thread_id="t-l5")

    lines = [json.loads(l) for l in Path(log_p).read_text().strip().splitlines()]
    tool_lines = [l for l in lines if l.get("event") == "tool_call"]

    assert tool_lines, "No tool_call event found in log"
    tc = tool_lines[0]
    assert "tool"  in tc
    assert "args"  in tc
    assert "ok"    in tc
    assert "ms"    in tc
