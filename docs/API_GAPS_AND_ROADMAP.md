# API Gaps & Roadmap — Autoparts Store

This document listed gaps and suggested a roadmap. **Implemented (as of latest):**

- **Order ↔ Inventory linkage:** Stock deduction on order completion, restoration on return/refund, stock check at add-item and at payment, inventory movement history (model + `GET /api/v1/inventory/movements`).
- **Reports:** Custom `start_date` / `end_date`, customers report (`GET /reports/customers`), analytics (`GET /reports/analytics`), CSV export (`?format=csv`), report caching (invalidated with dashboard).
- **Categories:** Catalog categories (`/api/v1/categories` CRUD), products have `category_id` and list filter `?category_id=`.
- **Advanced search:** `GET /api/v1/products` supports `q` (search in name, sku, product_code, category, description), `min_price`, `max_price`, `in_stock`, plus existing `status` and `category_id`.

---

*Original gap list below.*

---

## 1. Inventory process

| Gap | Description |
|-----|-------------|
| **No suppliers** | No supplier entity; cost is stored on product/variant but there’s no “who we buy from” or preferred supplier. |
| **No purchase orders (PO)** | No way to model “we ordered 50 units from supplier X” or track expected stock. |
| **No receiving** | Stock is only increased via manual `POST/PUT .../inventory/adjust`. No “receive against PO” or “receive and add to inventory” with a reason. |
| **No inventory movement history** | Adjustments change `stocks` but there’s no log of who changed what, when, and why (e.g. “received”, “sold”, “adjustment”, “return”). |
| **No stock transfers** | If you later add multiple locations (e.g. warehouse vs store), you’ll need transfer-in/transfer-out; not present today. |

Suggested order: (1) **Inventory movement log** (table + API) for every change (sale, return, adjust, receive). (2) **Suppliers** (CRUD). (3) **Purchase orders** (create, list, status). (4) **Receiving** (receive against PO or “blind receive”) that creates movement records and updates stock.

---

## 2. Products & catalog

*Categories and catalog are in place; reorder point/quantity remain optional for later.*

| Gap | Original issue | Status |
|-----|----------------|--------|
| **Reorder quantity** | No reorder-up-to quantity for PO size. | Optional for later: `reorder_point` and `reorder_quantity` on inventory/variant. |

---

## 3. Process flow summary (current state)

- **Auth, users, roles, permissions, audit** — in place.
- **POS: create order → add/update/remove items → attach customer → checkout → payment → receipt; returns/refunds** — in place. Payment deducts stock; return/refund restores stock. Optional `check_stock` at add-item/create.
- **Orders (back office): list, get, create, update status** — in place. Completing status deducts stock; 409 if insufficient.
- **Products & variants: CRUD, images, stock by variant (adjust/patch), category_id, categories, advanced search** — in place. Categories CRUD at `/api/v1/categories`. Product list supports `q`, `min_price`, `max_price`, `in_stock`, `status`, `category_id`.
- **Inventory: list with filters, low-stock, movement history** — in place. `GET /inventory/movements`; movements recorded for sale, return, refund, adjustment.
- **Dashboard: summary, low-stock** — in place.
- **Reports: sales, orders, products, inventory, customers, analytics** — in place. Custom `start_date`/`end_date`, CSV export (`?format=csv`), report caching.
- **Customers (for POS/mechanic discount)** — in place.

**Still missing (see §2 and §6):**

- **Inventory “in” flow:** suppliers, purchase orders, receiving (and optionally stock transfers for multiple locations).

---

## 4. Service layer coverage

All domains now use a service layer. Routes call services; services use CRUD (and cache/audit where needed).

| Domain     | Service             |
|------------|---------------------|
| Auth       | AuthService         |
| Orders     | OrderService        |
| Products   | ProductService      |
| Users      | UserService         |
| Dashboard  | DashboardService    |
| Reports    | ReportService       |
| Inventory  | InventoryService    |
| Categories | CategoryService     |
| Customers  | CustomerService     |
| Roles      | RoleService         |
| Employees  | EmployeeService     |
| Audit      | AuditService        |

---

## 5. Roadmap (future)

Planned or candidate features to add next.

### Data import / bulk

| Item | Description |
|------|--------------|
| **CSV upload for products** | `POST /api/v1/products/import` (or `/bulk`) accepting a CSV file: map columns to product_code, sku, name, category/category_id, price, cost, optional variant columns. Create or update by product_code/sku; support dry-run and error report (e.g. which rows failed). Optionally provide a template CSV for download. |
| **Bulk product update** | PATCH or dedicated endpoint to update price, cost, category_id, or status for many products at once (e.g. by category_id or list of IDs). |
| **CSV upload for inventory** | Bulk set or adjust stock by variant_id or product_code/sku. |

### Inventory & purchasing (from §2)

- **Suppliers** (CRUD), **purchase orders**, **receiving** (with movement type `receive`), then **stock transfers** if you add multiple locations.

### Catalog & discovery

| Item | Description |
|------|--------------|
| **Reorder point / reorder quantity** | Fields on inventory or variant to drive “reorder suggested” reports or future PO automation. |
| **Part compatibility (vehicle fitment)** | Optional model: vehicle make, model, year (or year range). Link products/variants to compatible vehicles for “does this fit my car?” and filtered search. |
| **Barcode / scan** | Store barcode on variant (or product); `GET /products?barcode=` or lookup by barcode for POS scan. |

### Operations & UX

| Item | Description |
|------|--------------|
| **Low-stock notifications** | Configurable alerts (email or in-app) when stock falls below threshold; optional daily digest. |
| **Customer statements / credit** | If you extend to credit customers: statement period, balance, payment history. |
| **Order status notifications** | Notify customer (e.g. email) when order is completed or shipped. |
| **Image upload** | Accept multipart image upload for product/variant images instead of URL-only. |

### Integrations & platform

| Item | Description |
|------|--------------|
| **Webhooks** | Notify external systems on order completed, low stock, or product changes (with retries and signing). |
| **API versioning** | Explicit `/api/v2` when you need breaking changes; deprecation headers for old versions. |
| **Audit export** | Export audit log as CSV or for retention/backup. |

Suggested **next steps**: (1) **CSV upload for products** for easier catalog setup and updates. (2) **Suppliers + PO + receiving** to close the “stock in” side. (3) **Reorder point + reorder quantity** and a “suggested reorder” report.
