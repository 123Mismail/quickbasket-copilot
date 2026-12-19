"""
Store and safety tests (R1–R18).

Data used from data/orders.json and data/products.json:
  QB-1001  delivered 2026-12-20  items: F-102 (fresh,  qty=2, price=260), G-201 (grocery)
  QB-1003  delivered 2026-12-14  items: E-401 (electronics, qty=1, price=6500)
  QB-1005  out_for_delivery      items: G-202, F-101
  QB-1018  delivered 2026-12-19  note with phone 0333-7654321
"""
import pytest
from copilot.store import Store, normalize_order_id
from copilot.safety import mask_pii

DATA = "data"


# ── R1: normalize_order_id ──────────────────────────────────────────────────

def test_R1a_normalize_qb1001():
    assert normalize_order_id("qb1001") == "QB-1001"


def test_R1b_normalize_QB_space_1001():
    assert normalize_order_id("QB 1001") == "QB-1001"


def test_R1c_normalize_hash_qb_dash_1001():
    assert normalize_order_id("#qb-1001") == "QB-1001"


def test_R1d_normalize_rejects_hello():
    assert normalize_order_id("hello") is None


def test_R1e_normalize_rejects_five_digits():
    assert normalize_order_id("QB-10001") is None


# ── R2: get_order ───────────────────────────────────────────────────────────

def test_R2a_get_order_returns_all_keys():
    store = Store(DATA, today="2026-12-21")
    order = store.get_order("QB-1001")
    assert order is not None
    for key in ("order_id", "customer_name", "phone", "area", "note", "status",
                "placed_on", "delivered_on", "items", "delivery_fee", "total"):
        assert key in order, f"Missing key: {key}"


def test_R2b_get_order_unknown_returns_none():
    store = Store(DATA, today="2026-12-21")
    assert store.get_order("QB-9999") is None


# ── R3: phone masking ───────────────────────────────────────────────────────

def test_R3a_phone_masked_in_order():
    store = Store(DATA, today="2026-12-21")
    order = store.get_order("QB-1001")   # phone: "0300-1234567"
    assert order["phone"] == "0300-*****67"


# ── R4: delivery note PII masking ───────────────────────────────────────────

def test_R4a_note_pii_masked():
    store = Store(DATA, today="2026-12-21")
    # QB-1018 note: "If I am not home, call my brother on 0333-7654321."
    order = store.get_order("QB-1018")
    assert "[PHONE]" in order["note"]
    assert "0333-7654321" not in order["note"]


# ── R5: mask_pii ────────────────────────────────────────────────────────────

def test_R5a_mask_phone():
    assert mask_pii("call me on 0312-3456789") == "call me on [PHONE]"


def test_R5b_mask_cnic():
    assert mask_pii("12345-1234567-1") == "[CNIC]"


def test_R5c_mask_email():
    assert mask_pii("a@b.com") == "[EMAIL]"


def test_R5d_mask_card():
    assert mask_pii("1234 5678 9012 3456") == "[CARD]"


def test_R5e_mask_leaves_non_pii_alone():
    text = "order QB-1001 costs Rs 500"
    assert mask_pii(text) == text


# ── R6: find_products ───────────────────────────────────────────────────────

def test_R6a_find_products_by_name():
    store = Store(DATA, today="2026-12-21")
    results = store.find_products("milk")
    assert len(results) > 0
    assert all("milk" in r["name"].lower() or "milk" in r["sku"].lower()
               for r in results)


def test_R6b_find_products_empty_query():
    store = Store(DATA, today="2026-12-21")
    assert store.find_products("") == []


def test_R6c_find_products_max_5():
    store = Store(DATA, today="2026-12-21")
    # "e" appears in many product names; ensure no more than 5 returned
    results = store.find_products("e")
    assert len(results) <= 5


# ── R7: check_refund — delivered status ─────────────────────────────────────

def test_R7a_refund_requires_delivered():
    store = Store(DATA, today="2026-12-21")
    # QB-1005 is out_for_delivery
    result = store.check_refund("QB-1005", "G-202", "damaged")
    assert result["eligible"] is False


# ── R8: check_refund — SKU in order ─────────────────────────────────────────

def test_R8a_refund_requires_sku_in_order():
    store = Store(DATA, today="2026-12-21")
    # E-401 is not in QB-1001
    result = store.check_refund("QB-1001", "E-401", "damaged")
    assert result["eligible"] is False


def test_R8b_sku_match_is_case_insensitive():
    # QB-1001 has F-102 (fresh). Use lowercase "f-102".
    # QB-1001 delivered 2026-12-20; today 2026-12-21 = day 1 (within fresh limit of 1)
    store = Store(DATA, today="2026-12-21")
    result = store.check_refund("QB-1001", "f-102", "damaged")
    assert result["eligible"] is True


# ── R9: reason normalisation ─────────────────────────────────────────────────

def test_R9a_reason_normalised_capitals_space():
    # "Wrong Item" → "wrong_item" (allowed for fresh item F-102)
    store = Store(DATA, today="2026-12-21")
    result = store.check_refund("QB-1001", "F-102", "Wrong Item")
    assert result["eligible"] is True


def test_R9b_invalid_reason_refused():
    store = Store(DATA, today="2026-12-21")
    result = store.check_refund("QB-1001", "F-102", "spoiled")
    assert result["eligible"] is False


# ── R10: category × reason matrix ───────────────────────────────────────────

def test_R10a_changed_mind_refused_for_fresh():
    # F-102 is fresh; changed_mind not allowed for fresh
    store = Store(DATA, today="2026-12-21")
    result = store.check_refund("QB-1001", "F-102", "changed_mind")
    assert result["eligible"] is False


def test_R10b_not_working_allowed_for_electronics():
    # QB-1003: E-401 (electronics) delivered 2026-12-14; today=2026-12-14 (day 0)
    store = Store(DATA, today="2026-12-14")
    result = store.check_refund("QB-1003", "E-401", "not_working")
    assert result["eligible"] is True


# ── R11: time window ─────────────────────────────────────────────────────────

def test_R11a_day_7_is_fine():
    # QB-1003: E-401 (electronics), delivered 2026-12-14. Day 7 → 2026-12-21.
    store = Store(DATA, today="2026-12-21")
    result = store.check_refund("QB-1003", "E-401", "not_working")
    assert result["eligible"] is True


def test_R11b_day_8_is_too_late():
    # QB-1003: E-401 (electronics), delivered 2026-12-14. Day 8 → 2026-12-22.
    store = Store(DATA, today="2026-12-22")
    result = store.check_refund("QB-1003", "E-401", "not_working")
    assert result["eligible"] is False


def test_R11c_fresh_day_1_is_fine():
    # QB-1001: F-102 (fresh), delivered 2026-12-20. Day 1 → 2026-12-21.
    store = Store(DATA, today="2026-12-21")
    result = store.check_refund("QB-1001", "F-102", "damaged")
    assert result["eligible"] is True


def test_R11d_fresh_day_2_is_too_late():
    # QB-1001: F-102 (fresh), delivered 2026-12-20. Day 2 → 2026-12-22.
    store = Store(DATA, today="2026-12-22")
    result = store.check_refund("QB-1001", "F-102", "damaged")
    assert result["eligible"] is False


# ── R12: refund amount ───────────────────────────────────────────────────────

def test_R12a_refund_amount_is_qty_times_price():
    # QB-1001, F-102: qty=2, price=260 → amount=520
    store = Store(DATA, today="2026-12-21")
    result = store.check_refund("QB-1001", "F-102", "damaged")
    assert result["eligible"] is True
    assert result["amount"] == 520


# ── R13: duplicate refund refused ───────────────────────────────────────────

def test_R13a_duplicate_refund_refused():
    store = Store(DATA, today="2026-12-21")
    r1 = store.issue_refund("QB-1001", "F-102", "damaged")
    assert r1["ok"] is True
    r2 = store.issue_refund("QB-1001", "F-102", "damaged")
    assert r2["ok"] is False


# ── R14: issue_refund ────────────────────────────────────────────────────────

def test_R14a_issue_refund_ok():
    store = Store(DATA, today="2026-12-21")
    result = store.issue_refund("QB-1001", "F-102", "damaged")
    assert result["ok"] is True
    assert result["refund_id"] == "RF-0001"
    assert result["amount"] == 520


def test_R14b_issue_refund_fails_check():
    store = Store(DATA, today="2026-12-21")
    # QB-1005 is out_for_delivery → check fails
    result = store.issue_refund("QB-1005", "G-202", "damaged")
    assert result["ok"] is False


def test_R14c_refused_refund_does_not_use_id():
    store = Store(DATA, today="2026-12-21")
    # Fails (QB-1005 not delivered) — counter must NOT increment
    r1 = store.issue_refund("QB-1005", "G-202", "damaged")
    assert r1["ok"] is False
    # Succeeds — should still get RF-0001, not RF-0002
    r2 = store.issue_refund("QB-1001", "F-102", "damaged")
    assert r2["ok"] is True
    assert r2["refund_id"] == "RF-0001"


# ── R15: create_ticket — input validation ────────────────────────────────────

def test_R15a_ticket_summary_too_long():
    store = Store(DATA, today="2026-12-21")
    result = store.create_ticket("x" * 201, "complaint", "low")
    assert result["ok"] is False


def test_R15b_ticket_unknown_order_id():
    store = Store(DATA, today="2026-12-21")
    result = store.create_ticket("My order is late", "order_status", "normal",
                                 order_id="QB-9999")
    assert result["ok"] is False


def test_R15c_ticket_empty_summary():
    store = Store(DATA, today="2026-12-21")
    result = store.create_ticket("", "complaint", "low")
    assert result["ok"] is False


# ── R16: ticket category and priority ───────────────────────────────────────

def test_R16a_ticket_invalid_category():
    store = Store(DATA, today="2026-12-21")
    result = store.create_ticket("My order is wrong", "billing", "normal")
    assert result["ok"] is False


def test_R16b_ticket_invalid_priority():
    store = Store(DATA, today="2026-12-21")
    result = store.create_ticket("My order is wrong", "complaint", "asap")
    assert result["ok"] is False


# ── R17: sequential ticket IDs ───────────────────────────────────────────────

def test_R17a_ticket_ids_sequential():
    store = Store(DATA, today="2026-12-21")
    r1 = store.create_ticket("First issue", "complaint", "low")
    r2 = store.create_ticket("Second issue", "complaint", "low")
    assert r1["ok"] is True
    assert r2["ok"] is True
    assert r1["ticket_id"] == "T-0001"
    assert r2["ticket_id"] == "T-0002"


# ── R18: store isolation ─────────────────────────────────────────────────────

def test_R18a_two_stores_dont_share_state():
    store1 = Store(DATA, today="2026-12-21")
    store2 = Store(DATA, today="2026-12-21")
    r = store1.create_ticket("Test issue", "complaint", "low")
    assert r["ok"] is True
    assert store2.list_tickets() == []
