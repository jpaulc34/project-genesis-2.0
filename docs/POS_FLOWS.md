# POS process flows: Refund, return item, change item, mechanic discount

## Mechanic discount (customers)

**When:** RJR Autoparts gives a discount to mechanics. Orders can be linked to a **customer**; if the customer type is **mechanic**, a discount is applied to the order.

| Step | Action | Endpoint |
|------|--------|----------|
| 1 | List/create customers (type `mechanic` or `retail`) | `GET /api/customers`, `POST /api/customers` |
| 2 | Create order with mechanic | `POST /api/pos/orders` with `customer_id` in body, or set later via step 3 |
| 3 | Attach or change customer on existing order | `PUT /api/pos/orders/{order_id}/customer` with `{ "customer_id": 1 }` or `{ "customer_id": null }` to clear |
| 4 | Totals: **subtotal** − **discount_amount** = taxable; tax and total recalc automatically |

- **Discount:** Stored in `discount_rules` (default 10% for type `mechanic`). Per-customer override via `customers.discount_percent`.
- **Receipt** (`GET /api/pos/orders/{order_id}/receipt`) includes `discount_percent` and `discount_amount` when applicable.

---

## 1. Refund (full order)

**When:** Customer wants full money back after a completed sale.

**Rule:** Only **COMPLETED** orders can be refunded.

| Step | Action | Endpoint |
|------|--------|----------|
| 1 | Order must be paid (status `COMPLETED`) | — |
| 2 | Call full refund | `POST /api/pos/orders/{order_id}/refund` |
| 3 | Order status → `REFUNDED`, `refunded_at` set | Response: `OrderOut` |

- **400** if order is not COMPLETED (e.g. ACTIVE, CANCELLED, already REFUNDED).

---

## 2. Return item (partial or full line)

**When:** Customer returns one or more units of a line item on a completed order.

**Rule:** Only **COMPLETED** orders; return quantity cannot exceed `(quantity - quantity_returned)` for that line.

| Step | Action | Endpoint |
|------|--------|----------|
| 1 | Order must be COMPLETED | — |
| 2 | Post return for a line | `POST /api/pos/orders/{order_id}/items/{item_id}/return` |
| 3 | Body | `{ "quantity": 2 }` (default 1) |
| 4 | Server increases `quantity_returned` for that line, recalculates order subtotal/tax/total | Response: `OrderOut` |

- **400** if order not COMPLETED, or quantity &lt; 1 or &gt; remaining (quantity - quantity_returned).
- Receipt and order totals use **net** amounts: `(quantity - quantity_returned) * unit_price` per line. Any mechanic discount is applied after subtotal (see Mechanic discount above).

**Optional follow-up:** After returns, you can call **Refund** to mark the whole order as REFUNDED (e.g. when everything is returned).

---

## 3. Change item (quantity or price)

**When:** Adjust quantity or unit price of a line (before or after payment).

| Step | Action | Endpoint |
|------|--------|----------|
| 1 | Update quantity and/or unit price for a line | `PUT /api/pos/orders/{order_id}/items/{item_id}?quantity=3&unit_price=19.99` |
| 2 | Server recalculates line total and order subtotal/tax/total | Response: `OrderOut` |

- Works for **ACTIVE** (before payment) and **COMPLETED** (post-sale adjustment).
- **404** if order or item not found.

**Exchange (return one product, add another):**  
Return the original line (return item flow), then add a new line with the replacement product (`POST /api/pos/orders/{order_id}/items`).

---

## Order status summary

Statuses are stored in the **`order_statuses`** reference table. List them via **`GET /api/order-statuses`** (returns `id`, `code`, `label`, `sort_order`).

| Code      | Meaning                          | Allowed actions (POS) |
|-----------|----------------------------------|------------------------|
| ACTIVE    | In progress, not paid            | Add/update/delete items, checkout, payment, void |
| COMPLETED | Paid                             | Return item, refund, change item (quantity/price) |
| CANCELLED | Voided before payment            | — |
| REFUNDED  | Full refund applied              | — |
