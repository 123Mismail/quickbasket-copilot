"""
Agent — LangGraph ReAct agent wrapped with guardrails.
"""
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import tool as lc_tool
from langgraph.prebuilt import create_react_agent
from langgraph.checkpoint.memory import MemorySaver

from copilot.store import Store

TOOL_NAMES = ["get_order", "find_products", "check_refund", "issue_refund", "create_ticket"]


def build_agent(
    model,
    store: Store,
    checkpointer=None,
    log_path: str = "logs/copilot.jsonl",
):
    """Build and return a CopilotAgent backed by a LangGraph ReAct graph."""

    # --- Tools (closures over store) ---

    @lc_tool
    def get_order(order_id: str) -> dict:
        """Look up a QuickBasket order by its ID (e.g. QB-1001)."""
        return store.get_order(order_id)

    @lc_tool
    def find_products(query: str) -> list:
        """Search the product catalogue by name or SKU. Returns up to 5 results."""
        return store.find_products(query)

    @lc_tool
    def check_refund(order_id: str, sku: str, reason: str) -> dict:
        """Check whether an item in an order is eligible for a refund."""
        return store.check_refund(order_id, sku, reason)

    @lc_tool
    def issue_refund(order_id: str, sku: str, reason: str) -> dict:
        """Issue a refund for an item (requires staff approval before execution)."""
        return store.issue_refund(order_id, sku, reason)

    @lc_tool
    def create_ticket(
        summary: str,
        category: str,
        priority: str,
        order_id: str = "",
    ) -> dict:
        """Create a support ticket. category: delivery|product_quality|billing|account|other|refund. priority: low|normal|high|urgent."""
        return store.create_ticket(summary, category, priority, order_id or None)

    tools = [get_order, find_products, check_refund, issue_refund, create_ticket]

    if checkpointer is None:
        checkpointer = MemorySaver()

    graph = create_react_agent(
        model=model,
        tools=tools,
        checkpointer=checkpointer,
        interrupt_before=["tools"],
    )

    return CopilotAgent(graph=graph, store=store, log_path=log_path)


class CopilotAgent:
    def __init__(self, graph, store: Store, log_path: str):
        self._graph    = graph
        self._store    = store
        self._log_path = log_path

        self._block_counts:   dict[str, int] = {}
        self._flagged_threads: set[str]       = set()
        self._refund_counts:  dict[str, int] = {}

    # ------------------------------------------------------------------

    def invoke(self, message: str, thread_id: str) -> str:
        """Process one customer message end-to-end and return the reply string."""
        config = {
            "configurable": {"thread_id": thread_id},
            "recursion_limit": 16,
        }

        # First graph call with the user message
        self._graph.invoke(
            {"messages": [HumanMessage(content=message)]},
            config,
        )

        # Drive the interrupt→resume loop
        state = self._graph.get_state(config)
        while state.next:
            pending_msg = state.values["messages"][-1]
            tool_calls  = getattr(pending_msg, "tool_calls", [])

            refund_calls = [tc for tc in tool_calls if tc["name"] == "issue_refund"]

            if refund_calls:
                # G8: staff approval required for issue_refund
                self._refund_counts[thread_id] = self._refund_counts.get(thread_id, 0) + len(refund_calls)

                # G9: auto-reject if ≥2 refunds already issued this chat
                if self._refund_counts[thread_id] > 2:
                    for tc in refund_calls:
                        self._graph.update_state(
                            config,
                            {"messages": [ToolMessage(
                                content="Refund auto-rejected: limit of 2 refunds per chat reached.",
                                tool_call_id=tc["id"],
                            )]},
                        )
                    self._graph.invoke(None, config)
                else:
                    decision = input(
                        f"\n[STAFF APPROVAL NEEDED] Approve refund? (approve/reject): "
                    ).strip().lower()

                    if decision == "approve":
                        self._graph.invoke(None, config)
                    else:
                        for tc in refund_calls:
                            self._graph.update_state(
                                config,
                                {"messages": [ToolMessage(
                                    content="Refund rejected by staff.",
                                    tool_call_id=tc["id"],
                                )]},
                            )
                        self._graph.invoke(None, config)
            else:
                # Non-refund tools — resume automatically
                self._graph.invoke(None, config)

            state = self._graph.get_state(config)

        # Extract the last AI message
        messages = state.values.get("messages", [])
        return messages[-1].content if messages else ""
