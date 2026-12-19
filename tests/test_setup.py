"""
Setup tests (S7) — 3 tests required.
These never call the real model and never need .env.
"""
import pytest


def test_S7a_data_loads_25_orders_20_products():
    """Data files load and have exactly 25 orders and 20 products."""
    from copilot.store import Store

    store = Store(data_dir="data", today="2026-12-21")
    assert len(store._orders) == 25
    assert len(store._products) == 20


def test_S7b_fake_model_works_in_agent():
    """FakeChatModel scripts a tool call and the agent invokes the tool."""
    from copilot.store import Store
    from copilot.agent import build_agent
    from tests.fakes import FakeChatModel, tool_call

    store = Store(data_dir="data", today="2026-12-21")
    fake = FakeChatModel(responses=[
        tool_call("get_order", {"order_id": "QB-1001"}),
        "Your order QB-1001 has been delivered.",
    ])
    agent = build_agent(model=fake, store=store)
    reply = agent.invoke("Where is my order QB-1001?", thread_id="setup-test")

    assert isinstance(reply, str)
    assert len(reply) > 0
    assert fake.call_count >= 1


def test_S7c_settings_read_from_environment(monkeypatch):
    """store_today() returns the value of STORE_TODAY from the environment."""
    monkeypatch.setenv("STORE_TODAY", "2026-12-21")
    from copilot.config import store_today

    assert store_today() == "2026-12-21"
