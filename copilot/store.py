"""
Store — data access layer. No AI, no network.
"""
import json
import re
import sqlite3
from pathlib import Path
from datetime import date

from copilot.safety import mask_pii

VALID_REASONS = {"damaged", "wrong_item", "missing", "expired", "changed_mind", "not_working"}

# R10: reason → allowed product categories
REFUND_ALLOWED: dict[str, set] = {
    "damaged":      {"fresh", "grocery", "household", "electronics"},
    "wrong_item":   {"fresh", "grocery", "household", "electronics"},
    "missing":      {"fresh", "grocery", "household", "electronics"},
    "expired":      {"fresh", "grocery"},
    "not_working":  {"electronics"},
    "changed_mind": {"grocery", "household"},
}

VALID_TICKET_CATEGORIES = {
    "order_status", "refund", "delivery_problem",
    "product_question", "complaint", "other",
}
VALID_TICKET_PRIORITIES = {"low", "normal", "high", "urgent"}


def normalize_order_id(text: str) -> str | None:
    """Normalise a QB order ID from text. Returns 'QB-XXXX' or None.

    Steps: strip whitespace and #, uppercase, remove spaces/dashes,
    match exactly QB + 4 digits, reformat as QB-XXXX.
    """
    s = text.strip().strip("#").strip()
    s = s.upper()
    s = re.sub(r"[\s\-]", "", s)
    m = re.fullmatch(r"QB(\d{4})", s)
    if m:
        return f"QB-{m.group(1)}"
    return None


class Store:
    def __init__(
        self,
        data_dir: str = "data",
        today: str | None = None,
        db_path: str | None = None,
    ):
        data_path = Path(data_dir)

        with open(data_path / "orders.json", encoding="utf-8") as f:
            orders_list = json.load(f)
        with open(data_path / "products.json", encoding="utf-8") as f:
            self._products: list = json.load(f)

        self._orders: dict = {o["order_id"]: o for o in orders_list}
        self._products_by_sku: dict = {p["sku"]: p for p in self._products}

        if today is None:
            from copilot.config import store_today
            today = store_today()
        self._today: str = today

        # Per-instance state — starts empty (R18)
        self._tickets: list = []
        self._refunds: dict = {}          # key: "QB-XXXX:SKU"
        self._ticket_counter: int = 0
        self._refund_counter: int = 0

        # X3: when db_path is provided, persist refunds in SQLite
        self._db_path = db_path
        self._db_conn: sqlite3.Connection | None = None
        if db_path:
            self._init_refunds_db()

    # ── SQLite persistence (X3) ──────────────────────────────────────────────

    def _init_refunds_db(self) -> None:
        """Connect to SQLite, create refunds table, load existing refunds into dict."""
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db_conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._db_conn.execute("""
            CREATE TABLE IF NOT EXISTS refunds (
                key       TEXT PRIMARY KEY,
                refund_id TEXT NOT NULL,
                order_id  TEXT NOT NULL,
                sku       TEXT NOT NULL,
                reason    TEXT NOT NULL,
                amount    INTEGER NOT NULL
            )
        """)
        self._db_conn.commit()
        # Restore in-memory dict from SQLite (R13 check uses the dict)
        rows = self._db_conn.execute("SELECT * FROM refunds").fetchall()
        for row in rows:
            key, refund_id, order_id, sku, reason, amount = row
            self._refunds[key] = {
                "refund_id": refund_id,
                "order_id":  order_id,
                "sku":       sku,
                "reason":    reason,
                "amount":    amount,
            }
        # Restore counter from existing records
        if self._refunds:
            nums = [
                int(r["refund_id"].split("-")[1])
                for r in self._refunds.values()
                if r["refund_id"].startswith("RF-")
            ]
            self._refund_counter = max(nums) if nums else 0

    # ── Public tools ────────────────────────────────────────────────────────

    def get_order(self, order_id: str) -> dict | None:
        """Return order details with PII masked, or None if not found."""
        oid = normalize_order_id(order_id) or order_id
        order = self._orders.get(oid)
        if order is None:
            return None

        result = dict(order)

        # R3: mask phone as 0300-*****67 (strip non-digits first)
        phone = result.get("phone") or ""
        if phone:
            digits = re.sub(r"\D", "", phone)
            result["phone"] = digits[:4] + "-*****" + digits[-2:]

        # R4/R5: mask PII in delivery note
        note = result.get("note") or ""
        result["note"] = mask_pii(note)

        # Enrich items with name, category, line_total from products
        enriched = []
        for item in result.get("items", []):
            product = self._products_by_sku.get(item["sku"], {})
            enriched.append({
                **item,
                "name":       product.get("name", "Unknown"),
                "category":   product.get("category", "unknown"),
                "line_total": item["qty"] * item["price"],
            })
        result["items"] = enriched
        return result

    def find_products(self, query: str) -> list:
        """Case-insensitive substring match on name or SKU. Max 5 results."""
        if not query:
            return []
        q = query.lower()
        results = []
        for product in self._products:
            if q in product["name"].lower() or q in product["sku"].lower():
                results.append(product)
            if len(results) >= 5:
                break
        return results

    def check_refund(self, order_id: str, sku: str, reason: str) -> dict:
        """Check refund eligibility without issuing anything.

        Returns {"eligible": bool, "amount": int, "message": str}.
        Checks run in order: order found → R7 → R8 → R9 → R10 → R11 → R13.
        """
        oid = normalize_order_id(order_id) or order_id
        order = self._orders.get(oid)
        if order is None:
            return {"eligible": False, "amount": 0, "message": f"Order {oid} not found"}

        # R7: must be delivered
        if order["status"] != "delivered":
            return {"eligible": False, "amount": 0,
                    "message": "Order has not been delivered yet"}

        # R8: SKU must be in order (case-insensitive)
        sku_upper = sku.upper()
        item = next((i for i in order["items"] if i["sku"].upper() == sku_upper), None)
        if item is None:
            return {"eligible": False, "amount": 0,
                    "message": f"SKU {sku} not found in order {oid}"}

        # R9: normalise and validate reason
        norm_reason = reason.lower().replace(" ", "_").replace("-", "_")
        if norm_reason not in VALID_REASONS:
            return {"eligible": False, "amount": 0,
                    "message": f"Invalid reason '{reason}'. Valid: {', '.join(sorted(VALID_REASONS))}"}

        # R10: category × reason matrix
        product = self._products_by_sku.get(item["sku"], {})
        category = product.get("category", "unknown")
        if category not in REFUND_ALLOWED.get(norm_reason, set()):
            return {"eligible": False, "amount": 0,
                    "message": f"Reason '{norm_reason}' is not allowed for {category} items"}

        # R11: time window
        delivered_date = date.fromisoformat(order["delivered_on"])
        today_date = date.fromisoformat(self._today)
        delta = (today_date - delivered_date).days
        limit = 1 if category == "fresh" else 7
        if delta > limit:
            return {"eligible": False, "amount": 0,
                    "message": f"Refund window expired ({delta} days since delivery; limit is {limit})"}

        # R13: not already refunded
        key = f"{oid}:{sku_upper}"
        if key in self._refunds:
            return {"eligible": False, "amount": 0,
                    "message": "A refund has already been issued for this item"}

        # R12: amount = qty × price
        amount = item["qty"] * item["price"]
        return {"eligible": True, "amount": amount,
                "message": f"Eligible for refund of Rs. {amount}"}

    def issue_refund(self, order_id: str, sku: str, reason: str) -> dict:
        """Issue a refund (re-runs all checks — R14).

        Returns {"ok": True, "refund_id": "RF-XXXX", "amount": int}
             or {"ok": False, "error": str}.
        Counter only increments on success.
        """
        result = self.check_refund(order_id, sku, reason)
        if not result["eligible"]:
            return {"ok": False, "error": result["message"]}

        oid = normalize_order_id(order_id) or order_id
        sku_upper = sku.upper()
        norm_reason = reason.lower().replace(" ", "_").replace("-", "_")

        self._refund_counter += 1
        ref_id = f"RF-{self._refund_counter:04d}"
        key    = f"{oid}:{sku_upper}"
        record = {
            "refund_id": ref_id,
            "order_id":  oid,
            "sku":       sku_upper,
            "reason":    norm_reason,
            "amount":    result["amount"],
        }
        self._refunds[key] = record

        # X3: persist to SQLite when db_path is set
        if self._db_conn is not None:
            self._db_conn.execute(
                "INSERT OR REPLACE INTO refunds "
                "(key, refund_id, order_id, sku, reason, amount) VALUES (?,?,?,?,?,?)",
                (key, ref_id, oid, sku_upper, norm_reason, result["amount"]),
            )
            self._db_conn.commit()

        return {"ok": True, "refund_id": ref_id, "amount": result["amount"]}

    def create_ticket(self, summary: str, category: str, priority: str,
                      order_id: str | None = None) -> dict:
        """Create a support ticket.

        Returns {"ok": True, "ticket_id": "T-XXXX"}
             or {"ok": False, "error": str}.
        Counter only increments on success.
        """
        if not summary or len(summary) > 200:
            return {"ok": False, "error": "Summary must be 1–200 characters"}
        if category not in VALID_TICKET_CATEGORIES:
            return {"ok": False,
                    "error": f"Invalid category '{category}'. Valid: {', '.join(sorted(VALID_TICKET_CATEGORIES))}"}
        if priority not in VALID_TICKET_PRIORITIES:
            return {"ok": False,
                    "error": f"Invalid priority '{priority}'. Valid: {', '.join(sorted(VALID_TICKET_PRIORITIES))}"}
        if order_id is not None:
            oid = normalize_order_id(order_id) or order_id
            if oid not in self._orders:
                return {"ok": False, "error": f"Order {oid} not found"}

        self._ticket_counter += 1
        ticket_id = f"T-{self._ticket_counter:04d}"
        ticket: dict = {
            "ticket_id": ticket_id,
            "summary":   summary,
            "category":  category,
            "priority":  priority,
        }
        if order_id is not None:
            ticket["order_id"] = normalize_order_id(order_id) or order_id
        self._tickets.append(ticket)
        return {"ok": True, "ticket_id": ticket_id}

    def list_tickets(self) -> list:
        """Return a copy of all tickets for this store instance."""
        return list(self._tickets)

    def list_refunds(self) -> list:
        """Return a copy of all refund records for this store instance."""
        return list(self._refunds.values())
