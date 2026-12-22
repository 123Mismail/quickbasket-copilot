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


def _cmd_staff(args: list[str]) -> None:
    """Staff desk commands — manage tickets from the terminal (T11)."""
    import os
    from copilot.tickets import TicketDesk, approve_refund_ticket, reject_refund_ticket
    from copilot.store import Store
    from copilot.logs import log_event

    db_path = os.getenv("DB_PATH", ":memory:")
    desk    = TicketDesk(db_path)
    store   = Store("data", db_path=db_path)

    if not args:
        print("Usage: staff <tickets|ticket|reply|status|approve|reject> [args]",
              file=sys.stderr)
        sys.exit(1)

    action = args[0]

    if action == "tickets":
        # List open tickets — urgent first, then oldest first (T11)
        tickets = desk.open_tickets()
        if not tickets:
            print("No open tickets.")
            return
        for t in tickets:
            order = t["order_id"] or "-"
            print(f"{t['ticket_id']}  [{t['priority']}]  {t['status']:<22} "
                  f"{t['customer_id']}  {order}  {t['summary'][:50]}")

    elif action == "ticket":
        if len(args) < 2:
            print("Usage: staff ticket <ticket_id>", file=sys.stderr)
            sys.exit(1)
        ticket = desk.get(args[1])
        if ticket is None:
            print(f"Ticket {args[1]} not found.", file=sys.stderr)
            sys.exit(1)
        for key, value in ticket.items():
            print(f"{key:<15} {value}")

    elif action == "reply":
        if len(args) < 3:
            print("Usage: staff reply <ticket_id> <message>", file=sys.stderr)
            sys.exit(1)
        ticket_id, text = args[1], args[2]
        desk.reply(ticket_id, text)
        log_event(LOG_PATH, "ticket_updated", ticket_id=ticket_id,
                  status="waiting_on_customer")
        print(f"Reply saved. Ticket {ticket_id} is now waiting_on_customer.")

    elif action == "status":
        if len(args) < 3:
            print("Usage: staff status <ticket_id> <new_status>", file=sys.stderr)
            sys.exit(1)
        ticket_id, new_status = args[1], args[2]
        result = desk.set_status(ticket_id, new_status)
        if result["ok"]:
            log_event(LOG_PATH, "ticket_updated", ticket_id=ticket_id,
                      status=new_status)
            print(f"Ticket {ticket_id} status changed to {new_status}.")
        else:
            print(f"Error: {result['error']}", file=sys.stderr)
            sys.exit(1)

    elif action == "approve":
        if len(args) < 2:
            print("Usage: staff approve <ticket_id>", file=sys.stderr)
            sys.exit(1)
        ticket_id = args[1]
        result = approve_refund_ticket(desk, store, ticket_id)
        if result["ok"]:
            log_event(LOG_PATH, "refund_paid",
                      refund_id=result["refund_id"], amount=result["amount"])
            log_event(LOG_PATH, "ticket_updated", ticket_id=ticket_id,
                      status="resolved")
            print(f"Refund approved. {result['refund_id']} — Rs {result['amount']}. "
                  f"Ticket {ticket_id} resolved.")
        else:
            print(f"Refund not approved: {result['error']}", file=sys.stderr)
            sys.exit(1)

    elif action == "reject":
        if len(args) < 3:
            print("Usage: staff reject <ticket_id> <reason>", file=sys.stderr)
            sys.exit(1)
        ticket_id, reason = args[1], args[2]
        reject_refund_ticket(desk, ticket_id, reason)
        log_event(LOG_PATH, "ticket_updated", ticket_id=ticket_id, status="resolved")
        print(f"Refund rejected. Ticket {ticket_id} resolved.")

    else:
        print(f"Unknown staff action: {action!r}.", file=sys.stderr)
        sys.exit(1)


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
    elif cmd == "staff":
        _cmd_staff(args[1:])
    else:
        print(f"Unknown subcommand: {cmd!r}. Use 'chat', 'logs', 'rebuild-index', or 'staff'.",
              file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
