# RJR Autoparts API — Process Flow

This document describes how requests flow through the API and how the main autoparts-store workflows are implemented.

---

## 1. Request lifecycle (every request)

```
Client
  → CORS (if cross-origin)
  → RequestIdMiddleware     (set/generate X-Request-ID)
  → ApiRateLimitMiddleware  (global /api/v1 rate limit by IP)
  → BodySizeLimitMiddleware (reject body > MAX_BODY_SIZE_BYTES)
  → SecurityHeadersMiddleware (add security headers to response)
  → SlowAPIMiddleware       (per-route rate limits, e.g. login)
  → Route matching
  → Dependencies (get_db, get_current_user, require_permission, etc.)
  → Route handler
  → Exception handlers (if error)
  → Log request (method, path, status, duration, request_id)
  → Response
```

- **Public:** `GET /health/live`, `GET /health/ready`, `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout` (no Bearer required).
- **Protected:** All other `/api/v1/*` routes require `Authorization: Bearer <access_token>` and pass through `get_current_user` (JWT validation, revocation check, load user + role + permissions). Then scope-based `require_permission(scope, write=True|False)` or `require_role("Admin")` is applied per route.

---

## 2. Authentication flow

```
┌─────────────┐     POST /api/v1/auth/login      ┌─────────────┐
│   Client    │  (email, password)                │     API     │
└──────┬──────┘                                   └──────┬──────┘
       │                                                 │
       │  ← rate limit (e.g. 5/min)                      │
       │  ← get_db, validate body                       │
       │  → get_by_email(db), verify_password           │
       │  → check user.is_active                        │
       │  → update last_logged_in_at, commit             │
       │  → record_audit("login", "auth")                │
       │  → create_access_token(sub), create_refresh_token(sub)
       │  → store refresh token in Redis (jti, sub, TTL) │
       │  ← 200 { access_token, refresh_token }          │
       │                                                 │
       │  Subsequent API calls:                           │
       │  → Authorization: Bearer <access_token>        │
       │  → get_current_user: decode JWT, check revoke,  │
       │     load User + Role + Permissions              │
       │  → require_permission(scope, write) or require_role
       │  → route handler                                │
       │                                                 │
       │  When access_token expires:                     │
       │  POST /api/v1/auth/refresh { refresh_token }    │
       │  → validate refresh token, consume once in Redis │
       │  → issue new access_token + new refresh_token   │
       │  ← 200 { access_token, refresh_token }          │
       │                                                 │
       │  Logout:                                        │
       │  POST /api/v1/auth/logout + Bearer <token>      │
       │  → revoke token (jti) in Redis                  │
       │  ← 200 { ok: true }                             │
```

---

## 3. Core business flows

### 3.1 POS (point of sale)

All POS routes live under `/api/v1/pos` and require **permission "pos" (write)**. Typical flow:

1. **Create order**  
   `POST /api/v1/pos/orders`  
   Body: `OrderCreate` (e.g. `order_no`, `items[]` with product_id, variant_id, name, quantity, unit_price).  
   → CRUD creates order with status ACTIVE, order lines, computes subtotal/tax/total (and mechanic discount if customer attached).  
   → Dashboard cache invalidated.

2. **Add/update/remove items**  
   - `POST /api/v1/pos/orders/{order_id}/items` — add line.  
   - `PUT /api/v1/pos/orders/{order_id}/items/{item_id}` — update quantity or unit_price.  
   - `DELETE /api/v1/pos/orders/{order_id}/items/{item_id}` — remove line.  
   Each mutating call recalculates order totals and invalidates dashboard cache.

3. **Attach customer (e.g. mechanic for discount)**  
   `PUT /api/v1/pos/orders/{order_id}/customer`  
   Body: `{ "customer_id": id | null }`.  
   → Resolves customer; if mechanic, applies discount rule and recalculates discount/tax/total.

4. **Checkout (logical step)**  
   `POST /api/v1/pos/orders/{order_id}/checkout`  
   Currently returns the order as-is (no state change). Used by frontend before payment.

5. **Payment (complete order)**  
   `POST /api/v1/pos/orders/{order_id}/payment`  
   Optional `Idempotency-Key` header to avoid duplicate charges.  
   → Sets order status to COMPLETED, sets completed_at.  
   → Dashboard cache invalidated.  
   → Returns e.g. `{ "ok": true, "order_id": id }`.

6. **Receipt**  
   `GET /api/v1/pos/orders/{order_id}/receipt`  
   Returns receipt payload: order_no, items (net qty/amount after returns), subtotal, discount, tax, total.

7. **Returns and refunds**  
   - `POST /api/v1/pos/orders/{order_id}/items/{item_id}/return`  
     Body: `{ "quantity": n }`. Only for COMPLETED orders; records quantity_returned and recalculates totals.  
   - `POST /api/v1/pos/orders/{order_id}/refund`  
     Full refund: sets status to REFUNDED, sets refunded_at. Only for COMPLETED orders.

**Customers (used by POS):**  
- `GET /api/v1/customers` — list (requires pos read).  
- `GET/POST/PUT /api/v1/customers[/{id}]` — get/create/update (create/update require pos write).

---

### 3.2 Orders (back office)

Under `/api/v1/orders`. **Read** = permission "order" read; **create/update status** = "order" write.

- **List:** `GET /api/v1/orders` — all orders (newest first) with items, status, customer.  
- **Get:** `GET /api/v1/orders/{order_id}`.  
- **Create:** `POST /api/v1/orders`  
  Body: `OrderCreate` (same shape as POS). Supports `Idempotency-Key` header.  
  → Creates order (ACTIVE), audit log, invalidates dashboard.  
- **Update status:** `PUT /api/v1/orders/{order_id}/status`  
  Body: `{ "status": "COMPLETED" | "CANCELLED" | ... }`.  
  → CRUD sets status (and completed_at when COMPLETED); audit + dashboard invalidation.

**Order statuses:**  
`GET /api/v1/order-statuses` — list statuses (e.g. ACTIVE, COMPLETED, REFUNDED). Requires "order" read.

---

### 3.3 Products and inventory

**Products** (`/api/v1/products`) — permission "products" (read/write) and for stock endpoints "inventory" write.

- List: `GET /api/v1/products?q=&status=&page=&page_size=` — paginated, optional search/status; **cached** (Redis).  
- Get: `GET /api/v1/products/{id}` — **cached** (except in test).  
- Create/Update/Delete: invalidate product list and product detail caches.  
- Variants: `GET /api/v1/products/{id}/variants`, create/update/delete variants.  
- Stock by variant: `POST/PUT /api/v1/products/{id}/variants/{variant_id}/inventory` — adjust or set quantity; invalidates product cache and dashboard.

**Inventory** (`/api/v1/inventory`) — permission "inventory" read.

- List: `GET /api/v1/inventory?low_stock=&product_id=&variant_id=&q=&page=&page_size=` — paginated inventory with variant/product info.

---

### 3.4 Dashboard

`/api/v1/dashboard` — permission "dashboard" read.

- `GET /api/v1/dashboard/summary` — summary metrics; **cached** (invalidated on order/inventory mutations).  
- `GET /api/v1/dashboard/low-stock` — low-stock items; **cached** (same invalidation).

---

### 3.5 Reports

`/api/v1/reports` — permission "reports" read.

- `GET /api/v1/reports/sales?range=monthly` — sales report.  
- `GET /api/v1/reports/orders?range=&status=` — orders report.  
- `GET /api/v1/reports/products?range=monthly` — products report.  
- `GET /api/v1/reports/inventory` — inventory report.

All read-only; no cache layer in the current implementation.

---

### 3.6 Users, roles, and audit

- **Users** (`/api/v1/users`) — permission "users" (read/write). List, get, create, update users.  
- **Roles** (`/api/v1/roles`) — permission "users". List permissions, list roles, get role, create/update/delete role.  
- **Employees** (`/api/v1/employees`) — permission "employees". List/create/update/delete employees (store employees linked to users).  
- **Audit** (`/api/v1/audit`) — **Admin only** (`require_role("Admin")`). List audit log entries.

---

## 4. Data flow summary

| Area        | Read path                    | Write path (typical)                          | Cache / invalidation                    |
|------------|------------------------------|-----------------------------------------------|-----------------------------------------|
| Auth       | —                            | login → tokens; refresh → new tokens; logout → revoke | Redis: refresh tokens, revocation       |
| Orders     | orders CRUD → DB             | CRUD create/update status/items → DB         | Dashboard invalidated on create/status  |
| POS        | same orders CRUD             | same + payment/return/refund/customer        | Same                                    |
| Products   | CRUD → DB or Redis cache     | CRUD create/update/delete → DB               | product:* invalidated on mutation       |
| Inventory  | inventory CRUD → DB          | product variant inventory endpoints → DB     | Product + dashboard invalidated         |
| Dashboard  | dashboard CRUD → DB or Redis | —                                            | dashboard:* invalidated on order/inv     |
| Reports    | report CRUD → DB             | —                                            | —                                       |
| Customers  | customer CRUD → DB           | customer CRUD → DB                            | —                                       |

---

## 5. Permission scopes (used in process flow)

| Scope       | Typical use                          |
|------------|--------------------------------------|
| `order`    | Orders and order-statuses            |
| `pos`      | POS endpoints and customers          |
| `products` | Products and variants                |
| `inventory`| Inventory list and stock adjustments |
| `dashboard`| Dashboard summary and low-stock      |
| `reports`  | All report endpoints                 |
| `users`    | Users, roles, permissions            |
| `employees`| Employees                            |
| Admin role | Audit log                            |

---

## 6. Flow diagram (high level)

```
                    ┌──────────────────────────────────────────────────────────┐
                    │                     Client (e.g. POS UI)                   │
                    └────────────────────────────┬─────────────────────────────┘
                                                 │
                         ┌───────────────────────┼───────────────────────┐
                         │                       │                       │
                    POST /auth/login       Bearer token            POST /auth/refresh
                         │                  on all /api/v1/*            │
                         ▼                       │                       ▼
                    ┌─────────┐                   │                 (new tokens)
                    │  Auth   │─────────────────┼─────────────────────────────┐
                    └─────────┘                   │                             │
                         │                        ▼                             │
                         │                 ┌─────────────┐                       │
                         │                 │ get_current │                       │
                         │                 │ _user +     │                       │
                         │                 │ require_   │                       │
                         │                 │ permission │                       │
                         │                 └──────┬──────┘                       │
                         │                        │                             │
         ┌───────────────┼────────────────────────┼─────────────────────────────┤
         │               │                        │                             │
         ▼               ▼                        ▼                             ▼
    ┌─────────┐    ┌──────────┐            ┌─────────────┐                 (client
    │ Health  │    │   POS    │            │  Orders    │                  stores
    │ /health │    │ /pos/*   │            │ /orders/*  │                  tokens)
    └─────────┘    └────┬─────┘            └──────┬─────┘
                        │                         │
                        │    ┌────────────────────┼────────────────────┐
                        │    │                    │                    │
                        ▼    ▼                    ▼                    ▼
                    ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐
                    │ Products │  │Inventory │  │Dashboard  │  │ Reports  │
                    │/products │  │/inventory│  │/dashboard │  │/reports  │
                    └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘
                         │            │              │              │
                         └────────────┴──────────────┴──────────────┘
                                              │
                                              ▼
                                    ┌──────────────────┐
                                    │  CRUD + DB       │
                                    │  (Redis cache    │
                                    │   where used)    │
                                    └──────────────────┘
```

This document reflects the implementation as of the codebase state in the repo (routes under `/api/v1`, auth, permissions, POS, orders, products, inventory, dashboard, reports, users, roles, employees, customers, audit).

---

## 7. Gaps and roadmap

For missing pieces in the autoparts flow (order↔inventory linkage, inventory process, reports, etc.), see **[API_GAPS_AND_ROADMAP.md](./API_GAPS_AND_ROADMAP.md)**.
