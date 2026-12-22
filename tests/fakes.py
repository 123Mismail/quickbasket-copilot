"""
Fake chat model for tests.
Never uses the network. Works with LangChain's create_agent (supports bind_tools).
"""
from typing import Any
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatResult, ChatGeneration
from pydantic import PrivateAttr


def tool_call(name: str, args: dict) -> dict:
    """Helper: script a tool-call response for FakeChatModel.

    Usage:
        fake = FakeChatModel(responses=[
            tool_call("get_order", {"order_id": "QB-1001"}),
            "Your order is delivered.",
        ])
    """
    return {"type": "tool_call", "name": name, "args": args}


class FakeChatModel(BaseChatModel):
    """Scripted fake model — never touches the network.

    Accepts a list of responses (plain strings or tool_call dicts).
    Records every message list it receives for assertions.
    Cycles through responses if the agent calls the model more times than scripted.
    """
    responses: list[Any]
    _state: dict = PrivateAttr(default_factory=lambda: {"n": 0, "inputs": []})

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        idx = self._state["n"] % len(self.responses)
        self._state["n"] += 1
        self._state["inputs"].append(list(messages))

        resp = self.responses[idx]
        if isinstance(resp, str):
            msg = AIMessage(content=resp)
        elif isinstance(resp, dict) and resp.get("type") == "tool_call":
            from langchain_core.messages.tool import ToolCall
            msg = AIMessage(
                content="",
                tool_calls=[ToolCall(
                    name=resp["name"],
                    args=resp["args"],
                    id=f"fake_{self._state['n']}",
                )],
            )
        else:
            msg = AIMessage(content=str(resp))

        return ChatResult(generations=[ChatGeneration(message=msg)])

    def bind_tools(self, tools, **kwargs):
        """Required for compatibility with create_agent."""
        return self

    def with_structured_output(self, schema, **kwargs):
        """Required for triage bonus (structured output)."""
        return _StructuredWrapper(self, schema)

    @property
    def _llm_type(self) -> str:
        return "fake-chat-model"

    @property
    def call_count(self) -> int:
        return self._state["n"]

    @property
    def recorded_inputs(self) -> list:
        return self._state["inputs"]


class _StructuredWrapper:
    """Wraps FakeChatModel for with_structured_output calls (triage bonus).

    The FakeChatModel.responses list should contain pre-built Pydantic instances
    at the positions this wrapper will consume.
    """
    def __init__(self, model: FakeChatModel, schema):
        self._model = model
        self._schema = schema

    def invoke(self, text, **kwargs):
        idx = self._model._state["n"] % len(self._model.responses)
        self._model._state["n"] += 1
        return self._model.responses[idx]


# ── Phase 2 fake helpers ──────────────────────────────────────────────────────

def fake_embeddings():
    """Return DeterministicFakeEmbedding(size=64) — offline, same vector for same text (P4a)."""
    from langchain_core.embeddings.fake import DeterministicFakeEmbedding
    return DeterministicFakeEmbedding(size=64)


def memory_qdrant():
    """Return an in-memory QdrantClient — no disk, no network (P4b)."""
    from qdrant_client import QdrantClient
    return QdrantClient(":memory:")


class DeskStub:
    """Minimal desk for Feature 5 tests. Replaced by real TicketDesk in Feature 6."""

    def create(self, customer_id, reason, summary, **kwargs):
        return {"ok": True, "ticket_id": "T-0001", "status": "open", "existing": False}

    def for_customer(self, customer_id):
        return []

    def get(self, ticket_id):
        return None
