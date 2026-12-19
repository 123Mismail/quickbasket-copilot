"""
Logging — one JSON line per event, PII-free.
"""
import json
from datetime import datetime
from pathlib import Path

from copilot.safety import mask_pii

_TEXT_MAX = 500


def _mask_value(value):
    """Recursively mask PII in strings, dicts, and lists."""
    if isinstance(value, str):
        return mask_pii(value)
    if isinstance(value, dict):
        return {k: _mask_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_mask_value(item) for item in value]
    return value


def log_event(path: str, event: str, level: str = "INFO", **fields) -> dict:
    """Write one JSON line to the log file and return it as a dict.

    Args:
        path:    path to the .jsonl log file (folder is created if missing)
        event:   event name e.g. "message_in", "tool_call"
        level:   "INFO", "WARNING", or "ERROR"
        **fields: any extra keys — all PII-masked recursively
    """
    line: dict = {
        "time":  datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "level": level,
        "event": event,
    }

    for key, value in fields.items():
        line[key] = _mask_value(value)

    # Truncate text field after masking
    if "text" in line and isinstance(line["text"], str):
        line["text"] = line["text"][:_TEXT_MAX]

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")

    return line


def summarize_logs(path: str) -> dict:
    """Return an 8-key summary of counts from the log file.

    Returns all zeros if the file does not exist.
    """
    keys = ("messages_in", "messages_out", "tool_calls", "tool_errors",
            "blocked", "refunds_approved", "refunds_rejected", "errors")
    counts = {k: 0 for k in keys}

    if not Path(path).exists():
        return counts

    with open(path, encoding="utf-8") as f:
        for raw in f:
            raw = raw.strip()
            if not raw:
                continue
            try:
                line = json.loads(raw)
            except json.JSONDecodeError:
                continue

            event    = line.get("event", "")
            level_v  = line.get("level", "")

            if event == "message_in":
                counts["messages_in"] += 1
            elif event == "message_out":
                counts["messages_out"] += 1
            elif event == "tool_call":
                counts["tool_calls"] += 1
                if line.get("ok") is False:
                    counts["tool_errors"] += 1
            elif event in ("guardrail_blocked", "prompt_leak_blocked"):
                counts["blocked"] += 1
            elif event == "approval" and line.get("tool") == "issue_refund":
                decision = line.get("decision", "")
                if decision in ("approve", "auto"):
                    counts["refunds_approved"] += 1
                elif decision == "reject":
                    counts["refunds_rejected"] += 1

            if level_v == "ERROR":
                counts["errors"] += 1

    return counts
