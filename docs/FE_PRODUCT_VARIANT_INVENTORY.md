# Frontend Guide: Product, Variant & Inventory Flow

This document describes how to implement the **product**, **variant**, and **inventory** flows in the frontend against the RJR Autoparts API.

**Base URL:** All endpoints below are relative to `/api/v1`.  
**Auth:** Send `Authorization: Bearer <access_token>` on every request (except health).  
**Permissions:** Products/variants require **"products"** (read/write). Inventory list and stock changes require **"inventory"** (read for list, write for adjust/patch).

---

## 1. Data model overview

- **Product** – Top-level item (e.g. "Brake Pad Set"). Has one or more **variants**.
- **Variant** – A specific option of a product (e.g. size/color, SKU). Each variant has its own **inventory** (stocks, low-stock threshold).
- **Inventory** – Stock level and settings per variant. Can be listed globally or via product → variant.

```
Product (id, name, sku, ...)
  └── Variant[] (id, name, sku, price, ...)
        └── Inventory (stocks, low_stock_threshold, description)
```

---

## 2. Products

### 2.1 List products

**`GET /api/v1/products`**

| Query param   | Type   | Description |
|---------------|--------|-------------|
| `q`           | string | Search by name, sku, code, description, category (optional) |
| `status`      | string | Filter by status (optional) |
| `category_id` | int    | Filter by category ID (optional) |
| `min_price`   | float  | Minimum price (optional) |
| `max_price`   | float  | Maximum price (optional) |
| `in_stock`    | bool   | `true` = only products with stock (optional) |
| `page`        | int    | Page number, 1-based (default: 1) |
| `page_size`   | int    | Items per page, max 100 (default: 20) |

**Response:** Paginated list of products (each includes `variants` and `total_stocks`).

```json
{
  "results": [
    {
      "id": 1,
      "product_code": "BRK-001",
      "sku": "BRK-001",
      "name": "Brake Pad Set",
      "description": "...",
      "image": null,
      "price": 99.99,
      "cost": 50.0,
      "is_active": true,
      "category_ids": [1, 2],
      "categories": [{ "id": 1, "name": "Brakes", ... }],
      "total_stocks": 45,
      "variants": [...],
      "images": [],
      "created_at": "2025-01-15T10:00:00"
    }
  ],
  "total": 100,
  "page": 1,
  "page_size": 20,
  "total_pages": 5
}
```

**FE flow:** Use for product list/catalog. Support search (`q`), filters, and pagination. Response is cached on the backend; new/updated products may take a short time to appear.

---

### 2.2 Get single product

**`GET /api/v1/products/{product_id}`**

Returns one product with full `variants` (each variant includes nested `inventory`: `stocks`, `low_stock_threshold`, `inventory_description`).

**FE flow:** Use for product detail page or edit form. Each variant in the response already has current stock info.

---

### 2.3 Create product

**`POST /api/v1/products`**

**Body (ProductCreate):**

| Field           | Type   | Required | Description |
|-----------------|--------|----------|-------------|
| `product_code`  | string | yes      | Unique product code |
| `sku`           | string | yes      | Product SKU |
| `name`          | string | yes      | Display name |
| `description`   | string | no       | |
| `image`         | string | no       | URL |
| `price`         | float  | no       | Default 0 |
| `cost`          | float  | no       | Default 0 |
| `is_active`     | bool   | no       | Default true |
| `category_ids`  | int[]  | no       | List of category IDs (many-to-many) |
| `variants`      | array  | no       | Variants to create with the product (see VariantCreate below) |
| `images`        | array  | no       | `[{ "url": "...", "sort_order": 0 }]` |
| `initial_stocks`| int    | no       | For auto-created default variant when `variants` is empty |
| `low_stock_threshold` | int | no  | For that default variant |

**FE flow:**  
- **Option A:** Create product without variants, then add variants one by one (see §3).  
- **Option B:** Create product with `variants` array; each variant can include optional `stocks` and `low_stock_threshold`. If a variant omits these, inventory is created with `stocks: 0`.

---

### 2.4 Update product

**`PUT /api/v1/products/{product_id}`**

**Body (ProductUpdate):** All fields optional (partial update).

| Field         | Type   | Description |
|---------------|--------|-------------|
| `sku`         | string | |
| `name`        | string | |
| `category_ids`| int[]  | Replace product’s categories |
| `description` | string | |
| `image`       | string | |
| `price`       | float  | |
| `cost`        | float  | |
| `is_active`   | bool   | |

**FE flow:** Send only changed fields. After success, product list/detail caches are invalidated.

---

### 2.5 Product images

- **Add image:** `POST /api/v1/products/{product_id}/images`  
  Body: `{ "url": "https://...", "sort_order": 0 }`  
  Returns: `ProductImageOut` (id, product_id, url, sort_order, created_at).

- **Remove image:** `DELETE /api/v1/products/{product_id}/images/{image_id}`  
  Returns: `{ "ok": true }`.

---

### 2.6 Delete product

**`DELETE /api/v1/products/{product_id}`**

Returns `{ "ok": true }`. Use when the product should be removed entirely.

---

## 3. Variants

Variants belong to a product. Each variant has its own SKU, price, and inventory.

### 3.1 List variants

**`GET /api/v1/products/{product_id}/variants`**

Returns a **list** (not paginated) of variants. Each item includes nested `inventory`:

```json
[
  {
    "id": 1,
    "variant_code": "BRK-001-RED",
    "sku": "BRK-001-RED",
    "name": "Brake Pad Set - Red",
    "size": null,
    "color": "Red",
    "image": null,
    "price": 99.99,
    "cost": 50.0,
    "inventory": {
      "stocks": 10,
      "low_stock_threshold": 5,
      "inventory_description": "Main warehouse"
    }
  }
]
```

**FE flow:** Use when building the variant table on the product detail/edit page. If the backend has no inventory row yet, `inventory` is still present with defaults (`stocks: 0`, `low_stock_threshold: 5`).

---

### 3.2 Add variant

**`POST /api/v1/products/{product_id}/variants`**

**Body (VariantCreate):**

| Field                | Type   | Required | Description |
|----------------------|--------|----------|-------------|
| `variant_code`       | string | yes      | |
| `sku`                | string | yes      | |
| `name`               | string | yes      | |
| `size`               | string | no       | |
| `color`             | string | no       | |
| `image`              | string | no       | |
| `price`              | float  | no       | Default 0 |
| `cost`               | float  | no       | |
| `stocks`             | int    | no       | Initial stock; if omitted, inventory created with 0 |
| `low_stock_threshold`| int    | no       | |
| `description`        | string | no       | Variant description |

**FE flow:** After creating a product, call this to add variants. Optionally set `stocks` and `low_stock_threshold` so inventory is ready without a separate adjust call.

---

### 3.3 Update variant

**`PUT /api/v1/products/{product_id}/variants/{variant_id}`**

**Body:** Same shape as **VariantCreate** (full replacement of variant fields). Does not change inventory stocks; use inventory endpoints for that.

**FE flow:** Use for editing variant name, SKU, price, etc. On 400, the response body may explain the error (e.g. duplicate SKU).

---

### 3.4 Delete variant

**`DELETE /api/v1/products/{product_id}/variants/{variant_id}`**

Returns `{ "ok": true }`. May return 400 if the variant cannot be deleted (e.g. in use).

---

## 4. Inventory

Inventory is **per variant**. You can:

- **List** all inventory (with variant + product info) via `/api/v1/inventory`.
- **Adjust** stock by delta or **patch** settings (low_stock_threshold, description) via product/variant URLs.

### 4.1 List inventory (global)

**`GET /api/v1/inventory`**

Use this for an “Inventory” or “Stock” screen that shows all variants and their stock levels.

| Query param   | Type | Description |
|---------------|------|-------------|
| `low_stock`   | bool | `true` = only rows where `stocks < low_stock_threshold` |
| `product_id`  | int  | Filter by product |
| `variant_id`  | int  | Filter by variant |
| `q`           | string | Search by product name/sku, variant name/sku |
| `page`        | int  | 1-based (default: 1) |
| `page_size`   | int  | Max 100 (default: 20) |

**Response:** Paginated list of inventory rows with nested `variant` and `product`:

```json
{
  "results": [
    {
      "id": 1,
      "variant_id": 1,
      "stocks": 10,
      "low_stock_threshold": 5,
      "description": "Main warehouse",
      "variant": {
        "id": 1,
        "name": "Brake Pad Set - Red",
        "size": null,
        "variant_code": "BRK-001-RED",
        "product_id": 1,
        "image": null
      },
      "product": {
        "id": 1,
        "name": "Brake Pad Set",
        "product_code": "BRK-001",
        "image": null
      }
    }
  ],
  "total": 50,
  "page": 1,
  "page_size": 20,
  "total_pages": 3
}
```

**FE flow:**  
- Inventory list page: use filters and pagination; highlight rows where `stocks < low_stock_threshold` (or use `low_stock=true`).  
- Linking: use `variant_id` and `product_id` to navigate to product/variant detail or to call adjust/patch.

---

### 4.2 List inventory movements (history)

**`GET /api/v1/inventory/movements`**

| Query param      | Type | Description |
|------------------|------|-------------|
| `variant_id`     | int  | Filter by variant |
| `movement_type`  | string | e.g. adjustment, sale, return |
| `reference_type` | string | Optional |
| `reference_id`   | int  | Optional |
| `page`           | int  | 1-based |
| `page_size`      | int  | Max 100 |

**Response:** Paginated list of movements (id, variant_id, quantity_delta, movement_type, reference_type, reference_id, notes, created_by_id, created_at).

**FE flow:** Use for “Stock history” or “Movement log” per variant or globally.

---

### 4.3 Adjust variant stock (delta)

**`POST /api/v1/products/{product_id}/variants/{variant_id}/inventory/adjust`**

Use for “add/remove X units” (restock, correction, etc.).

**Body (InventoryAdjust):**

| Field         | Type   | Required | Description |
|---------------|--------|----------|-------------|
| `stocks_delta`| int    | no       | Change in stock (positive or negative). Default 0. |
| `reason`      | string | no       | Optional note (e.g. "Restock") |

**Response:** Updated inventory object (`InventoryOut`): `id`, `variant_id`, `stocks`, `low_stock_threshold`, `description`.

**FE flow:**  
- “Restock” form: user enters delta (e.g. +20); send `{ "stocks_delta": 20, "reason": "Restock" }`.  
- “Remove stock”: e.g. `{ "stocks_delta": -5, "reason": "Damaged" }`.  
- After success, refresh product detail or inventory list so UI shows new `stocks`. Backend invalidates product and dashboard caches.

---

### 4.4 Patch variant inventory (settings only)

**`PATCH /api/v1/products/{product_id}/variants/{variant_id}/inventory`**

Use to update only inventory **settings** (not stock level).

**Body (InventoryPatch):** All fields optional.

| Field                | Type   | Description |
|----------------------|--------|-------------|
| `low_stock_threshold`| int    | Alert when stock below this |
| `description`        | string | e.g. location or notes |

**Response:** Updated inventory object (same as adjust).

**FE flow:** “Edit inventory settings” for a variant: change threshold or description without touching stock.

---

## 5. Recommended frontend flows

### 5.1 Product catalog (read-only)

1. `GET /api/v1/products?page=1&page_size=20` (optional: `q`, `category_id`, `in_stock`).
2. For each product, `results[].variants` and `results[].total_stocks` are already present; no extra call needed for basic listing.
3. For detail: `GET /api/v1/products/{id}` to get full variants and nested inventory.

### 5.2 Create product with variants and initial stock

1. `POST /api/v1/products` with:
   - Product fields (product_code, sku, name, ...).
   - `variants`: array of `{ variant_code, sku, name, price, stocks?, low_stock_threshold?, ... }`.
2. If you create a product with no variants and the backend auto-creates a default variant, follow up with `POST .../variants` and optionally adjust inventory.
3. Optionally add images: `POST /api/v1/products/{product_id}/images`.

### 5.3 Edit product and variants

1. `GET /api/v1/products/{product_id}` to load product and variants (with inventory).
2. Update product: `PUT /api/v1/products/{product_id}` with changed fields.
3. Update variant: `PUT /api/v1/products/{product_id}/variants/{variant_id}` with full variant payload (no stock change here).
4. Add new variant: `POST /api/v1/products/{product_id}/variants` with optional `stocks` and `low_stock_threshold`.
5. Delete variant: `DELETE /api/v1/products/{product_id}/variants/{variant_id}`.

### 5.4 Inventory / stock management

1. **List all stock:** `GET /api/v1/inventory?page=1&page_size=20` (optional: `low_stock=true`, `product_id`, `q`).
2. **Restock or adjust:** `POST /api/v1/products/{product_id}/variants/{variant_id}/inventory/adjust` with `{ "stocks_delta": 20, "reason": "Restock" }`.
3. **Change threshold/description:** `PATCH /api/v1/products/{product_id}/variants/{variant_id}/inventory` with `{ "low_stock_threshold": 10 }` and/or `"description"`.
4. **History:** `GET /api/v1/inventory/movements?variant_id=...` for movement log.

### 5.5 Low-stock dashboard

1. `GET /api/v1/inventory?low_stock=true` to get only variants below their threshold.
2. Or use `GET /api/v1/dashboard/low-stock` if available (dashboard permission); see main API docs.

---

## 6. Permissions summary

| Action | Permission |
|--------|------------|
| List/get products, list/get variants | `products` read |
| Create/update/delete products, variants, images | `products` write |
| List inventory, list movements | `inventory` read |
| Adjust stock, patch inventory | `inventory` write |

All requests require a valid **Bearer token**. 403 if the user lacks the required permission.

---

## 7. Error handling

- **400** – Validation or business rule (e.g. duplicate SKU, variant in use). Response body has `detail` (string or list of field errors) and `code`.
- **404** – Product, variant, or inventory not found. Use `detail` for message.
- **422** – Request body validation failed (e.g. missing required field). Response includes validation details.

Use the `request_id` in error responses for support/tracing when needed.

---

## 8. Pagination (all list endpoints)

Standard shape:

```ts
interface PaginatedResponse<T> {
  results: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}
```

- `page` is 1-based.
- `page_size` is capped (e.g. 100) by the API. Build your list UI and “Load more” or page controls from these fields.

This should be enough to implement the product, variant, and inventory flows on the frontend. For auth, POS, and orders, see **API_PROCESS_FLOW.md**.
