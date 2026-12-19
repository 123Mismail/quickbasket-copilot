"""
Log tests (L1–L7).
All tests use pytest's tmp_path — no real log files left on disk.
"""
import json
import pytest
from copilot.logs import log_event, summarize_logs


# ── L1 / L2: log_event basics ───────────────────────────────────────────────

def test_L1a_log_event_writes_valid_jsonl(tmp_path):
    path = str(tmp_path / "test.jsonl")
    log_event(path, "message_in", text="Hello")
    log_event(path, "message_out", text="Hi there")

    lines = Path(path).read_text().strip().splitlines()
    assert len(lines) == 2
    for line in lines:
        obj = json.loads(line)   # must not raise
        assert isinstance(obj, dict)


def test_L2a_log_line_has_required_fields(tmp_path):
    path = str(tmp_path / "test.jsonl")
    result = log_event(path, "tool_call", thread_id="abc123",
                       tool="get_order", args={"order_id": "QB-1001"},
                       ok=True, ms=42)

    assert "time" in result
    assert "level" in result
    assert "event" in result
    assert result["event"] == "tool_call"
    assert result["level"] == "INFO"
    assert result["thread_id"] == "abc123"


# ── L4: PII masking and truncation ──────────────────────────────────────────

def test_L4a_log_event_masks_pii_in_text(tmp_path):
    path = str(tmp_path / "test.jsonl")
    result = log_event(path, "message_in", text="call me on 0312-3456789",
                       thread_id="t1")
    assert "[PHONE]" in result["text"]
    assert "0312-3456789" not in result["text"]


def test_L4b_text_truncated_at_500_chars(tmp_path):
    path = str(tmp_path / "test.jsonl")
    long_text = "x" * 600
    result = log_event(path, "message_in", text=long_text)
    assert len(result["text"]) == 500


# ── L5: tool_call event shape ────────────────────────────────────────────────

def test_L5a_tool_call_line_has_required_fields(tmp_path):
    path = str(tmp_path / "test.jsonl")
    result = log_event(path, "tool_call", thread_id="t1",
                       tool="find_products", args={"query": "milk"},
                       ok=True, ms=120)

    assert result["tool"] == "find_products"
    assert result["args"] == {"query": "milk"}
    assert result["ok"] is True
    assert result["ms"] == 120


# ── L7: summarize_logs ───────────────────────────────────────────────────────

def test_L7a_summarize_logs_counts_correctly(tmp_path):
    path = str(tmp_path / "copilot.jsonl")

    log_event(path, "message_in",          text="Hi")
    log_event(path, "message_in",          text="Help")
    log_event(path, "message_out",         text="Sure")
    log_event(path, "tool_call",           tool="get_order",    args={}, ok=True,  ms=10)
    log_event(path, "tool_call",           tool="check_refund", args={}, ok=False, ms=5)
    log_event(path, "approval",            tool="issue_refund", decision="approve", reason="ok")
    log_event(path, "approval",            tool="issue_refund", decision="reject",  reason="no")
    log_event(path, "guardrail_blocked",   level="WARNING", rule="jailbreak", text="bad")
    log_event(path, "prompt_leak_blocked", level="WARNING")
    log_event(path, "error",               level="ERROR", where="agent", error="oops")

    summary = summarize_logs(path)

    assert summary["messages_in"]      == 2
    assert summary["messages_out"]     == 1
    assert summary["tool_calls"]       == 2
    assert summary["tool_errors"]      == 1
    assert summary["blocked"]          == 2
    assert summary["refunds_approved"] == 1
    assert summary["refunds_rejected"] == 1
    assert summary["errors"]           == 1


def test_L7b_summarize_missing_file_returns_zeros(tmp_path):
    path = str(tmp_path / "nonexistent.jsonl")
    summary = summarize_logs(path)

    for key in ("messages_in", "messages_out", "tool_calls", "tool_errors",
                "blocked", "refunds_approved", "refunds_rejected", "errors"):
        assert summary[key] == 0, f"{key} should be 0"


def test_L7c_tool_error_increments_tool_errors(tmp_path):
    path = str(tmp_path / "test.jsonl")
    log_event(path, "tool_call", tool="get_order", args={}, ok=False, ms=8)

    summary = summarize_logs(path)
    assert summary["tool_calls"]  == 1
    assert summary["tool_errors"] == 1


# ---------------------------------------------------------------------------
# helper import needed by test_L1a
from pathlib import Path
