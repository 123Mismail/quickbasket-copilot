"""
CLI entry point for QuickBasket Copilot.

Subcommands:
  chat            Start an interactive support chat session.
  logs            Print a summary of the log file.
  logs --last N   Print the last N log lines in readable form.
  rebuild-index   Rebuild the Qdrant help center index.

Usage:
  uv run python -m copilot.cli chat
  uv run python -m copilot.cli logs
  uv run python -m copilot.cli logs --last 20
  uv run python -m copilot.cli rebuild-index
"""
import json
import sys
from pathlib import Path
from uuid import uuid4

LOG_PATH = "logs/copilot.jsonl"


def _cmd_chat():
    from copilot.config import get_model, store_today
    from copilot.store import Store
    from copilot.agent import build_agent

    model     = get_model()
    store     = Store("data", today=store_today())
    agent     = build_agent(model, store, log_path=LOG_PATH)
    thread_id = uuid4().hex

    print("QuickBasket Copilot — type 'exit' to quit, 'new' to start a fresh chat.\n")

    while True:
        try:
            line = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if not line:
            continue

        if line.lower() == "exit":
            print("Goodbye.")
            break

        if line.lower() == "new":
            confirm = input("Start a new chat? (yes/no): ").strip().lower()
            if confirm == "yes":
                thread_id = uuid4().hex
                print("[New chat started]\n")
            continue

        reply = agent.invoke(line, thread_id=thread_id)
        print(f"Copilot: {reply}\n")


def _cmd_logs(args):
    from copilot.logs import summarize_logs

    if "--last" in args:
        try:
            idx = args.index("--last")
            n   = int(args[idx + 1])
        except (IndexError, ValueError):
            print("Usage: logs --last N", file=sys.stderr)
            sys.exit(1)

        path = Path(LOG_PATH)
        if not path.exists():
            print(f"No log file found at {LOG_PATH}")
            return

        lines = path.read_text(encoding="utf-8").strip().splitlines()
        last_lines = lines[-n:] if len(lines) >= n else lines

        for raw in last_lines:
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                print(raw)
                continue

            time_str  = obj.get("time",  "")
            level     = obj.get("level", "INFO")
            event     = obj.get("event", "")
            extras    = {k: v for k, v in obj.items()
                         if k not in ("time", "level", "event")}
            extra_str = "  ".join(f"{k}={v}" for k, v in extras.items())
            print(f"{time_str}  [{level}]  {event}  {extra_str}")
    else:
        summary = summarize_logs(LOG_PATH)
        print("Log summary:")
        for key, value in summary.items():
            print(f"  {key:<22} {value}")


def _cmd_rebuild_index():
    import os
    from copilot.config import get_embeddings, get_vector_client
    from copilot.knowledge import build_index

    print("Loading embeddings and Qdrant client...")
    embeddings = get_embeddings()
    client     = get_vector_client()
    collection = os.getenv("QDRANT_COLLECTION", "quickbasket_help")

    print("Building index...")
    result = build_index(client, embeddings, collection)
    print(f"Done. Indexed {result['pages']} pages, {result['chunks']} chunks.")


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)

    cmd = args[0]
    if cmd == "chat":
        _cmd_chat()
    elif cmd == "logs":
        _cmd_logs(args[1:])
    elif cmd == "rebuild-index":
        _cmd_rebuild_index()
    else:
        print(f"Unknown subcommand: {cmd!r}. Use 'chat', 'logs', or 'rebuild-index'.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
