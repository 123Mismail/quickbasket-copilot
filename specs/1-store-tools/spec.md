# Spec: Store tools and privacy

- Feature: 01 Store tools and privacy
- Status: Checked

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

---

## 1. Goal

Build all the plain-Python data and business logic that the support copilot needs to answer customer questions. This layer has no AI in it — it is the single source of truth for order lookups, product search, refund rules, and ticket creation. Getting it right here means the agent (Feature 2) can trust every answer it gets back from a tool, and tests can run with no network access.

---

## 2. User stories

- As a staff member, I want the copilot to look up any order by the customer's messy order-ID text, so that I do not have to correct it manually.
- As a staff member, I want the copilot to show me an order without exposing the customer's full phone number or any personal data in the delivery note, so that privacy is protected in the terminal.
- As a staff member, I want the copilot to tell me whether a refund is allowed before anyone asks for money back, so that we never promise a refund we cannot pay.
- As a staff member, I want the copilot to issue a refund only when every rule passes, so that bad refunds cannot be paid even if the AI makes a mistake.
- As a staff member, I want the copilot to create support tickets for problems it cannot solve, so that nothing falls through the cracks.
- As a developer, I want the project to start cleanly and have a fake model for tests, so that tests never hit the network.

---

## 3. Rules

- **R1:** Order IDs are `QB-` followed by exactly 4 digits. Accept messy forms (`qb1001`, `QB 1001`, `#qb-1001`) and normalise them. Anything that does not match is not an order ID.
- **R2:** Looking up an order returns its full detail — ID, customer name, phone (masked), area, delivery note (PII-cleaned), status, dates, all item lines with  (SKU, name, category, quantity, price, line total), delivery fee, and order total. Unknown order returns nothing.
- **R3:** Phone numbers are always shown as `0300-*****67` — first 4 digits, five stars, last 2 digits.
- **R4:** Customer delivery notes may contain personal data. It must be masked before anyone sees the note.
- **R5:** Personal data masking covers four patterns — everything else is left exactly as written:
  - `[PHONE]`: `03XX-XXXXXXX`, `03XXXXXXXXX`, `+92 3XX XXXXXXX`, `+923XXXXXXXXX` (spaces or dashes between groups are fine)
  - `[CNIC]`: `12345-1234567-1`
  - `[EMAIL]`: like `name@example.com`
  - `[CARD]`: 16 digits, maybe in groups of 4 with spaces or dashes
- **R6:** Product search matches any part of the name or SKU, case-insensitively. Returns at most 5 results with price and stock status. An empty query returns nothing.
- **R7:** Only orders with status `delivered` can be refunded.
- **R8:** The SKU being refunded must appear in the order. SKU matching is case-insensitive.
- **R9:** Valid reasons are `damaged`, `wrong_item`, `missing`, `expired`, `not_working`, `changed_mind`. The customer may use capitals, spaces, or dashes instead of underscores — normalise before checking.
- **R10:** Each reason is only valid for certain product categories:

  | Reason | fresh | grocery | household | electronics |
  |---|---|---|---|---|
  | `damaged`, `wrong_item`, `missing` | yes | yes | yes | yes |
  | `expired` | yes | yes | no | no |
  | `not_working` | no | no | no | yes |
  | `changed_mind` | no | yes | yes | no |
- **R11:** Refunds have a time limit from the delivery day (day 0). Fresh items: 1 day. All others: 7 days. Day 7 is within limit; day 8 is too late.
- **R12:** Refund amount is quantity × item price. The delivery fee is never refunded.
- **R13:** Each item line can only be refunded once.
- **R14:** Issuing a refund re-runs all checks (R7–R13). The AI's earlier check is never trusted alone. Refund IDs are `RF-0001`, `RF-0002`, … A refused attempt does not consume a number.
- **R15:** A ticket requires a summary (1–200 characters), a category, a priority, and optionally an order ID. If an order ID is given, that order must exist.
- **R16:** Valid categories: `order_status`, `refund`, `delivery_problem`, `product_question`, `complaint`, `other`. Valid priorities: `low`, `normal`, `high`, `urgent`.
- **R17:** Ticket IDs are `T-0001`, `T-0002`, …
- **R18:** Each store instance keeps its own tickets and refunds, starting empty. Two instances never share state.
- **S4:** The project config reads the model name and API key from environment variables. If either is missing, it stops with a clear error. It also exposes today's date so the store can be injected with any date in tests.
- **S6:** Tests use a fake chat model that never hits the network. It accepts scripted replies (plain text or tool calls) and records all messages it receives.
- **S7:** At least three setup tests: data files load correctly (25 orders, 20 products), the fake model works inside an agent that calls one tool, and settings are read from the environment.

---

## 4. Acceptance criteria

- **R1-a:** Given the text `qb1001`, when normalised, then the result is `QB-1001`.
- **R1-b:** Given the text `QB 1001`, when normalised, then the result is `QB-1001`.
- **R1-c:** Given the text `#qb-1001`, when normalised, then the result is `QB-1001`.
- **R1-d:** Given the text `hello`, when normalised, then the result is `None`.
- **R1-e:** Given the text `QB-10001` (5 digits), when normalised, then the result is `None`.
- **R2-a:** Given a valid order ID, when looked up, then the returned dict has keys `order_id`, `customer_name`, `phone`, `area`, `note`, `status`, `placed_on`, `delivered_on`, `items`, `delivery_fee`, `total`.
- **R2-b:** Given an unknown order ID, when looked up, then the result is `None`.
- **R3-a:** Given a phone `03001234567`, when shown in the order, then the value is `0300-*****67`.
- **R4-a:** Given a delivery note containing a phone number, when the order is returned, then the note has the phone replaced with `[PHONE]`.
- **R5-a:** Given `call me on 0312-3456789`, when masked, then the result is `call me on [PHONE]`.
- **R5-b:** Given a CNIC `12345-1234567-1`, when masked, then the result is `[CNIC]`.
- **R5-c:** Given an email `a@b.com`, when masked, then the result is `[EMAIL]`.
- **R5-d:** Given a 16-digit card `1234 5678 9012 3456`, when masked, then the result is `[CARD]`.
- **R5-e:** Given `order QB-1001 costs Rs 500`, when masked, then the result is unchanged.
- **R6-a:** Given query `milk`, when searched, then results contain products whose name includes "milk" (case-insensitive).
- **R6-b:** Given an empty query, when searched, then the result is an empty list.
- **R6-c:** Given a query matching more than 5 products, when searched, then at most 5 are returned.
- **R7-a:** Given an order with status `pending`, when `check_refund` is called, then `eligible` is `False`.
- **R8-a:** Given a SKU not in the order, when `check_refund` is called, then `eligible` is `False`.
- **R8-b:** Given a SKU `fru-001` (lowercase) when the order contains `FRU-001`, when `check_refund` is called, then the SKU is found and not rejected due to case.
- **R9-a:** Given reason `Wrong Item` (capitals, space), when checked, then it is accepted as `wrong_item`.
- **R9-b:** Given reason `spoiled`, when checked, then `eligible` is `False` with an appropriate message.
- **R10-a:** Given a `fresh` item and reason `changed_mind`, when checked, then `eligible` is `False`.
- **R10-b:** Given an `electronics` item and reason `not_working`, when checked, then `eligible` is `True` (assuming other rules pass).
- **R11-a:** Given a delivered order with today = delivery day + 7, when checked for a non-fresh item, then `eligible` is `True`.
- **R11-b:** Given a delivered order with today = delivery day + 8, when checked for a non-fresh item, then `eligible` is `False`.
- **R11-c:** Given a delivered order with today = delivery day + 1, when checked for a fresh item, then `eligible` is `True`.
- **R11-d:** Given a delivered order with today = delivery day + 2, when checked for a fresh item, then `eligible` is `False`.
- **R12-a:** Given an item with qty 2 and price 150, when a refund is issued, then the amount is 300.
- **R13-a:** Given an item already refunded, when `issue_refund` is called again for the same SKU, then `ok` is `False`.
- **R14-a:** Given a refund that passes all checks, when `issue_refund` is called, then the result has `ok: True` and a refund ID like `RF-0001`.
- **R14-b:** Given a refund that fails a check, when `issue_refund` is called, then `ok` is `False` and no refund ID is issued.
- **R15-a:** Given a summary longer than 200 characters, when `create_ticket` is called, then `ok` is `False`.
- **R15-b:** Given an order ID that does not exist, when `create_ticket` is called with it, then `ok` is `False`.
- **R15-c:** Given an empty summary `""`, when `create_ticket` is called, then `ok` is `False`.
- **R16-a:** Given an invalid category `"billing"`, when `create_ticket` is called, then `ok` is `False`.
- **R16-b:** Given an invalid priority `"asap"`, when `create_ticket` is called, then `ok` is `False`.
- **R17-a:** Given two tickets created in sequence, then their IDs are `T-0001` and `T-0002`.
- **R18-a:** Given two separate `Store` instances, when a ticket is created in one, then `list_tickets()` on the other returns an empty list.
- **S7-a:** Given the data folder, when loaded, then there are exactly 25 orders and 20 products.
- **S7-b:** Given a `FakeChatModel` scripted to call one tool, when run inside an agent, then the tool is called once.
- **S7-c:** Given `STORE_TODAY=2026-12-21` in the environment, when `store_today()` is called, then it returns `"2026-12-21"`.

---

## 5. Edge cases

- Order ID with leading/trailing spaces — should still normalise correctly.
- SKU comparison is case-insensitive in both `check_refund` and `issue_refund`.
- Reason normalisation must handle mixed case AND separators (`Wrong-Item`, `wrong item`, `WRONG_ITEM`).
- Delivery note is `None` or empty string — masking should not crash.
- `issue_refund` called on a non-delivered order — must still re-check and refuse (R14 re-runs all checks).
- `find_products` with a query that matches nothing — returns empty list, not an error.
- Refund counter starts at 1 (`RF-0001`); a refused attempt must not increment it.
- Ticket counter starts at 1 (`T-0001`) and is per-store-instance.

---

## 6. Not included

- No AI or LangChain in this feature — purely plain Python.
- No logging (`logs.py` is Feature 2).
- `check_input` / jailbreak detection is Feature 3 (`safety.py` only gets `mask_pii` here).
- No CLI (`cli.py` is Feature 2).
- No persistence — tickets and refunds live only in memory for the life of the `Store` instance.

---

## 7. Questions and client answers

| Question | Client's answer |
|---|---|
| Does the delivery fee ever get refunded? | No, never (R12). |
| Is the refund window inclusive on the last day? | Yes — day 7 is fine, day 8 is too late (R11). |
| What if the customer gives a reason with a dash, e.g. `wrong-item`? | Accept it — normalise separators before checking (R9). |

---

## 8. Change log

- v1 (2026-12-19): first version
