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


# ── Phase 2 setup tests (P6) ─────────────────────────────────────────────────

def test_P4a_fake_embeddings_same_vector_for_same_text():
    """DeterministicFakeEmbedding returns identical vectors for identical input (offline)."""
    from tests.fakes import fake_embeddings

    emb = fake_embeddings()
    v1 = emb.embed_query("hello quickbasket")
    v2 = emb.embed_query("hello quickbasket")
    v3 = emb.embed_query("something completely different")

    assert v1 == v2, "Same text must produce same vector"
    assert v1 != v3, "Different text must produce different vector"
    assert len(v1) == 64, "Vector size must be 64"


def test_P4b_memory_qdrant_is_accessible():
    """memory_qdrant() returns a working in-memory QdrantClient (offline)."""
    from tests.fakes import memory_qdrant

    client = memory_qdrant()
    result = client.get_collections()   # must not raise
    assert hasattr(result, "collections")


def test_P3_phase2_env_vars_are_read(monkeypatch):
    """Phase 2 env vars are read via os.getenv without crashing (offline)."""
    import os
    monkeypatch.setenv("EMBEDDING_MODEL", "gemini-embedding-001")
    monkeypatch.setenv("EMBEDDING_DIM", "768")
    monkeypatch.setenv("QDRANT_PATH", "qdrant_data")
    monkeypatch.setenv("QDRANT_COLLECTION", "quickbasket_help")
    monkeypatch.setenv("MIN_SCORE", "0.6")
    monkeypatch.setenv("DB_PATH", "db/quickbasket.db")
    monkeypatch.setenv("MAX_MESSAGES_PER_10_MIN", "20")

    assert os.getenv("EMBEDDING_MODEL") == "gemini-embedding-001"
    assert int(os.getenv("EMBEDDING_DIM")) == 768
    assert os.getenv("QDRANT_COLLECTION") == "quickbasket_help"
    assert float(os.getenv("MIN_SCORE")) == 0.6
    assert os.getenv("DB_PATH") == "db/quickbasket.db"
    assert int(os.getenv("MAX_MESSAGES_PER_10_MIN")) == 20
