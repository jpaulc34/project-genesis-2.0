# POS – Frontend integration guide

This document describes how a frontend (web or mobile) should use the RJR Autoparts API to implement the Point of Sale (POS): create orders, add/update/remove items, apply mechanic discounts, checkout, payment, refunds, and returns.

**Base URL:** All endpoints below are relative to your API origin, e.g. `https://your-api.com/api/v1`.

---

## 1. Authentication

POS endpoints require a valid JWT. Send it in the `Authorization` header:

```http
Authorization: Bearer <access_token>
```

**Login (no auth):**

- **POST** `/api/v1/auth/login`  
  Body: `{ "email": "user@example.com", "password": "your-password" }`  
  Response: `{ "access_token": "...", "refresh_token": "...", "token_type": "bearer", "expires_in": 3600 }`

**Refresh token:**

- **POST** `/api/v1/auth/refresh`  
  Body: `{ "refresh_token": "<refresh_token>" }`  
  Response: same shape as login; use the new `access_token` for subsequent requests.

Use the same `Content-Type: application/json` for request bodies. All POS and customer endpoints require the **`pos`** permission (read for listing customers/orders, write for creating/updating).

---

## 2. Order lifecycle (typical flow)

| Step | What to do | Endpoint |
|------|------------|----------|
| 1 | Create a new order (you provide a unique `order_no`) | `POST /api/v1/pos/orders` |
| 2 | Add line items (products/variants) | `POST /api/v1/pos/orders/{order_id}/items` |
| 3 | Optional: attach a customer (e.g. mechanic for discount) | `PUT /api/v1/pos/orders/{order_id}/customer` |
| 4 | Optional: change quantity or unit price of a line | `PUT /api/v1/pos/orders/{order_id}/items/{item_id}?quantity=&unit_price=` |
| 5 | Optional: remove a line | `DELETE /api/v1/pos/orders/{order_id}/items/{item_id}` |
| 6 | Checkout (no body; validates order) | `POST /api/v1/pos/orders/{order_id}/checkout` |
| 7 | Record payment (marks order COMPLETED) | `POST /api/v1/pos/orders/{order_id}/payment` |
| 8 | Show receipt | `GET /api/v1/pos/orders/{order_id}/receipt` |

After payment, you can still **return items** or **refund** the full order (see below).

---

## 3. Request / response shapes

### 3.1 Create order

**POST** `/api/v1/pos/orders`

**Request body:**

```json
{
  "order_no": "ORD-20250301-001",
  "customer_id": null,
  "items": []
}
```

- `order_no` (string, required): Unique identifier for the order. **The frontend must generate this** (e.g. date + sequence, or UUID).
- `customer_id` (number or null): Optional. Set to a customer id (e.g. mechanic) to apply discount at creation, or attach later via `PUT .../customer`.
- `items` (array): Optional. You can add items in this payload or in a follow-up `POST .../items` call.

**Response:** Full order object (see **Order object** below). Status will be `ACTIVE`.

---

### 3.2 Add item to order

**POST** `/api/v1/pos/orders/{order_id}/items`

**Request body (per line):**

```json
{
  "product_id": 1,
  "variant_id": 2,
  "name": "Brake Pad Set",
  "variant_label": "Standard",
  "quantity": 2,
  "unit_price": 49.99
}
```

- `product_id` (number, required)  
- `variant_id` (number or null): Use when the product has variants; otherwise null.  
- `name` (string): Display name for the line (e.g. from product catalog).  
- `variant_label` (string or null): e.g. `"Standard"`, `"Large"`.  
- `quantity` (number, default 1)  
- `unit_price` (number, default 0)

**Response:** Full order object with updated `items` and recalculated `subtotal`, `tax_amount`, `total`. If a mechanic customer is attached, `discount_amount` and `discount_percent` are applied.

---

### 3.3 Update line (quantity or unit price)

**PUT** `/api/v1/pos/orders/{order_id}/items/{item_id}`

**Query parameters:**

- `quantity` (optional): New quantity.  
- `unit_price` (optional): New unit price.

Example: `PUT /api/v1/pos/orders/5/items/12?quantity=3&unit_price=19.99`

**Response:** Full order object with recalculated totals.

---

### 3.4 Remove line

**DELETE** `/api/v1/pos/orders/{order_id}/items/{item_id}`

**Response:** Full order object without that line.

---

### 3.5 Set or clear customer (mechanic discount)

**PUT** `/api/v1/pos/orders/{order_id}/customer`

**Request body:**

```json
{ "customer_id": 1 }
```

To clear customer: `{ "customer_id": null }`.

**Response:** Full order object. Totals are recalculated; if the customer is type `mechanic`, `discount_percent` and `discount_amount` will be set (from discount rules or per-customer override).

---

### 3.6 Checkout

**POST** `/api/v1/pos/orders/{order_id}/checkout`

No body. Use before payment to validate the order.

**Response:** Full order object (same as get order).

---

### 3.7 Payment (complete order)

**POST** `/api/v1/pos/orders/{order_id}/payment`

No body. Marks the order as **COMPLETED**.

**Optional header (recommended for payment):**  
`Idempotency-Key: <unique-string>`  
Duplicate requests with the same key within 24h return the same response without double-completing the order.

**Response:** `{ "ok": true, "order_id": 123 }`

---

### 3.8 Receipt

**GET** `/api/v1/pos/orders/{order_id}/receipt`

**Response:**

```json
{
  "order_no": "ORD-20250301-001",
  "items": [
    { "name": "Brake Pad Set", "variant": "Standard", "qty": 2, "amount": 99.98 }
  ],
  "subtotal": 99.98,
  "tax": 8.00,
  "total": 107.98
}
```

If a discount was applied:

```json
{
  "order_no": "...",
  "items": [...],
  "subtotal": 99.98,
  "discount_percent": 10,
  "discount_amount": 9.998,
  "tax": 8.00,
  "total": 97.98
}
```

---

## 4. Order object (from create / add item / update / get order)

Use this shape for UI state and for parsing responses from create order, add/update/delete item, set customer, and checkout. You can also **GET** a single order via **GET** `/api/v1/orders/{order_id}` (requires `order` read permission).

```ts
// TypeScript-friendly shape
interface OrderItem {
  id: number;
  product_id: number;
  variant_id: number | null;
  name: string;
  variant_label: string | null;
  quantity: number;
  quantity_returned: number;  // for returns (see below)
  unit_price: number;
  unit_cost: number;
  line_total: number;
}

interface Order {
  id: number;
  order_no: string;
  status: "ACTIVE" | "COMPLETED" | "CANCELLED" | "REFUNDED";
  customer_id: number | null;
  subtotal: number;
  discount_percent: number | null;
  discount_amount: number;
  tax_rate: number;
  tax_amount: number;
  total: number;
  items: OrderItem[];
  created_at: string;   // ISO datetime
  completed_at: string | null;
  refunded_at: string | null;
}
```

---

## 5. Customers (for mechanic discount)

List and create customers so you can attach them to orders.

- **GET** `/api/v1/customers` → list of customers.  
- **GET** `/api/v1/customers/{customer_id}` → one customer.  
- **POST** `/api/v1/customers` → create (body: `name`, `customer_type`: `"retail"` or `"mechanic"`, optional `discount_percent`).  
- **PUT** `/api/v1/customers/{customer_id}` → update (same fields optional).

**Customer object:** `{ id, name, customer_type, discount_percent? }`.  
If `customer_type === "mechanic"`, attaching the customer to an order applies the discount (default or per-customer `discount_percent`). Receipt and order totals include `discount_amount` and `discount_percent` when applicable.

---

## 6. After payment: returns and refunds

Only **COMPLETED** orders can be returned or refunded.

### 6.1 Return item (partial or full line)

**POST** `/api/v1/pos/orders/{order_id}/items/{item_id}/return`

**Request body:**

```json
{ "quantity": 2 }
```

- `quantity` (default 1): Number of units to return. Must be between 1 and `(item.quantity - item.quantity_returned)`.

**Response:** Full order object. The line’s `quantity_returned` increases; subtotal/tax/total are recalculated. Receipt only shows net quantities (`qty - quantity_returned`).

**Errors:** 400 if order is not COMPLETED, or quantity is invalid.

### 6.2 Full refund

**POST** `/api/v1/pos/orders/{order_id}/refund`

No body. Sets order status to **REFUNDED** and `refunded_at`.

**Response:** Full order object with `status: "REFUNDED"`.

**Errors:** 400 if order is not COMPLETED (e.g. ACTIVE, CANCELLED, or already REFUNDED).

### 6.3 Change item after sale

You can still **PUT** `/api/v1/pos/orders/{order_id}/items/{item_id}?quantity=&unit_price=` for COMPLETED orders to adjust quantity or unit price (e.g. post-sale correction).

**Exchange (return one product, add another):**  
Call return for the original line, then **POST** `/api/v1/pos/orders/{order_id}/items` to add a new line for the replacement product.

---

## 7. Order statuses reference

For labels and allowed actions in the UI, you can fetch statuses:

- **GET** `/api/v1/order-statuses` → `[{ id, code, label, sort_order }, ...]`

| Code      | Meaning             | Typical POS actions |
|-----------|---------------------|----------------------|
| ACTIVE    | In progress, not paid | Add/update/delete items, set customer, checkout, payment, void |
| COMPLETED | Paid                | Return item, full refund, change item (qty/price) |
| CANCELLED | Voided before payment | — |
| REFUNDED  | Full refund applied | — |

---

## 8. Error handling

- **401** Unauthorized: Missing or invalid token → redirect to login or refresh token.  
- **403** Forbidden: User lacks `pos` permission.  
- **404** Not found: Invalid `order_id` or `item_id`.  
- **400** Bad request: Business rule (e.g. refund on non-COMPLETED order, return quantity exceeds remaining).  
- **422** Validation error: Invalid body or query (e.g. missing required fields).

Responses use a common shape, e.g.:

```json
{
  "detail": "Human-readable message",
  "code": "NOT_FOUND",
  "request_id": "optional-uuid"
}
```

Use `detail` for user-facing messages and `request_id` for support/debugging.

---

## 9. Idempotency (payment)

To avoid double-charges on retries (e.g. network or user double-click), send a unique **Idempotency-Key** header on payment:

```http
POST /api/v1/pos/orders/123/payment
Idempotency-Key: pay-550e8400-e29b-41d4-a716-446655440000
```

The server caches the response for duplicate keys (e.g. 24h) and returns the same result without applying payment again. Generate the key per “payment attempt” (e.g. UUID or `orderId + timestamp`).

---

## 10. Quick reference – POS endpoints

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/v1/pos/orders` | Create order |
| POST | `/api/v1/pos/orders/{id}/items` | Add line item |
| PUT | `/api/v1/pos/orders/{id}/items/{item_id}` | Update quantity/unit_price |
| DELETE | `/api/v1/pos/orders/{id}/items/{item_id}` | Remove line |
| PUT | `/api/v1/pos/orders/{id}/customer` | Set/clear customer (mechanic discount) |
| POST | `/api/v1/pos/orders/{id}/checkout` | Checkout |
| POST | `/api/v1/pos/orders/{id}/payment` | Complete payment |
| GET | `/api/v1/pos/orders/{id}/receipt` | Get receipt |
| POST | `/api/v1/pos/orders/{id}/items/{item_id}/return` | Return units of a line |
| POST | `/api/v1/pos/orders/{id}/refund` | Full refund |

**Supporting:**

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/v1/orders/{order_id}` | Get single order (optional; for reloading state) |
| GET | `/api/v1/orders` | List orders |
| GET | `/api/v1/customers` | List customers |
| POST | `/api/v1/customers` | Create customer |
| GET | `/api/v1/order-statuses` | List order status codes/labels |
| GET | `/api/v1/products` | List products (for search/add-to-cart) |

For backend flow details (refund/return rules, mechanic discount), see [POS_FLOWS.md](./POS_FLOWS.md).
