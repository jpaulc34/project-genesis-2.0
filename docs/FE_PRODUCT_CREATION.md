# Frontend: Product Creation (API-First)

Instructions for designing and implementing the **product creation** flow. Use the API contract as the source of truth; align UI and client code to it.

---

## 1. Contract and auth

- **OpenAPI spec:** `docs/openapi.json` (or `/openapi.json` when the API is running). Use it for:
  - Exact request/response schemas
  - Required vs optional fields
  - Status codes and error shapes
- **Base URL:** `/api/v1`
- **Auth:** Every request must send `Authorization: Bearer <access_token>`.
- **Permission:** Product create/update requires the **products** (write) permission. User must be logged in; 401/403 if not.

---

## 2. Product creation endpoint

**`POST /api/v1/products`**

**Request body:** `ProductCreate` (JSON).

| Field | Type | Required | Notes |
|-------|------|----------|--------|
| `product_code` | string | **Yes** | Unique product code (e.g. `BRK-001`) |
| `sku` | string | **Yes** | Product SKU |
| `name` | string | **Yes** | Display name |
| `description` | string | No | |
| `image` | string | No | URL |
| `price` | number | No | Default `0` |
| `cost` | number | No | Default `0` |
| `is_active` | boolean | No | Default `true` |
| `category_ids` | number[] | No | Category IDs (many-to-many). Default `[]`. |
| `variants` | VariantCreate[] | No | Variants to create with the product. Default `[]`. |
| `images` | { url, sort_order }[] | No | Product images. Default `[]`. |
| `initial_stocks` | number | No | Used only when **no** variants are sent (for auto-created default variant). |
| `low_stock_threshold` | number | No | Same as above; default variant only. Default `5` if omitted. |

**Response:** `200` with full **ProductOut** (includes `id`, `variants` with nested `inventory`, `categories`, `total_stocks`, `images`, `created_at`, etc.).

**Errors:**  
- `422` – Validation (e.g. missing required field, wrong type). Body has `detail` (and often `code`, `request_id`).  
- `400` – Business rule (e.g. duplicate `product_code`/`sku`).  
- `401` – Not authenticated.  
- `403` – No permission.

---

## 3. Variant shape (inside `variants[]`)

Each element of `variants` is **VariantCreate**:

| Field | Type | Required | Notes |
|-------|------|----------|--------|
| `variant_code` | string | **Yes** | |
| `sku` | string | **Yes** | |
| `name` | string | **Yes** | |
| `size` | string | No | |
| `color` | string | No | |
| `image` | string | No | |
| `price` | number | No | Default `0` |
| `cost` | number | No | |
| `stocks` | number | No | Initial stock for this variant. If omitted, inventory is created with `0`. |
| `low_stock_threshold` | number | No | |
| `description` | string | No | Inventory description |

---

## 4. Design and development flow (API-first)

### 4.1 Design

1. **Define the screen:** “Create product” form (and optionally “Create product with variants”).
2. **Map fields to the API:** Use the tables above or `docs/openapi.json` → `ProductCreate` / `VariantCreate`. Required fields must be collected; optional fields as needed for your UX.
3. **Categories:** To show a category selector, call **`GET /api/v1/categories`** (paginated). Use returned `id` values in `category_ids`.
4. **Decide creation mode:**
   - **Option A – Product only:** Submit with `variants: []`. Backend creates one default variant; use `initial_stocks` and `low_stock_threshold` if you want initial stock for that default variant.
   - **Option B – Product + variants:** Submit with `variants: [ {...}, {...} ]`. Each variant can include `stocks` and `low_stock_threshold` so inventory is set without extra calls.

### 4.2 Implementation

1. **Types/validation:** Generate or hand-write types from `ProductCreate` / `VariantCreate` (from OpenAPI or the tables above). Validate on the client (e.g. required `product_code`, `sku`, `name`) and mirror API validation rules so users get immediate feedback.
2. **Single create request:**  
   `POST /api/v1/products` with a body that matches `ProductCreate`.  
   - For “product only”: send product fields + `category_ids` + `variants: []`, and optionally `initial_stocks` / `low_stock_threshold`.  
   - For “product + variants”: send product fields + `category_ids` + `variants: [ { variant_code, sku, name, ... }, ... ]`, optionally with `stocks` / `low_stock_threshold` per variant.
3. **Response handling:** On `200`, use the returned **ProductOut** (e.g. redirect to product detail using `id`, or show success and the new product data). Do not assume extra round-trips are needed for the created product; the response is the source of truth.
4. **Images (optional):** If you did not send `images` in the create payload, you can add them after creation with **`POST /api/v1/products/{product_id}/images`** with body `{ "url": "...", "sort_order": 0 }`.
5. **Errors:**  
   - **422:** Show validation errors from `detail` (field-level if present).  
   - **400:** Show business message from `detail`.  
   - **401/403:** Redirect to login or show “no permission”.  
   Include `request_id` in logs/support if the API returns it.

---

## 5. Minimal request examples

**Product only (default variant created by backend):**

```json
{
  "product_code": "BRK-001",
  "sku": "BRK-001",
  "name": "Brake Pad Set",
  "description": "Heavy duty brake pads",
  "price": 99.99,
  "cost": 50,
  "category_ids": [1, 2],
  "initial_stocks": 10,
  "low_stock_threshold": 5
}
```

**Product with two variants and initial stock:**

```json
{
  "product_code": "BRK-001",
  "sku": "BRK-001",
  "name": "Brake Pad Set",
  "price": 99.99,
  "category_ids": [1],
  "variants": [
    {
      "variant_code": "BRK-001-RED",
      "sku": "BRK-001-RED",
      "name": "Brake Pad Set - Red",
      "color": "Red",
      "price": 99.99,
      "stocks": 20,
      "low_stock_threshold": 5
    },
    {
      "variant_code": "BRK-001-BLK",
      "sku": "BRK-001-BLK",
      "name": "Brake Pad Set - Black",
      "color": "Black",
      "price": 99.99,
      "stocks": 15,
      "low_stock_threshold": 5
    }
  ]
}
```

---

## 6. After creation

- **Detail/edit:** Use **`GET /api/v1/products/{product_id}`** to load the full product (variants + inventory). Edit product with **`PUT /api/v1/products/{product_id}`**; add more variants with **`POST /api/v1/products/{product_id}/variants`**.
- **Full flows:** Product list, variant CRUD, inventory adjust/patch, and permissions are described in **`docs/FE_PRODUCT_VARIANT_INVENTORY.md`**.

---

## 7. Checklist for FE

- [ ] Use `docs/openapi.json` (or live `/openapi.json`) as the contract for `ProductCreate` and `VariantCreate`.
- [ ] Ensure all requests send `Authorization: Bearer <access_token>` and handle 401/403.
- [ ] Implement **`POST /api/v1/products`** with a body that matches the schema (required: `product_code`, `sku`, `name`).
- [ ] Support at least one of: (A) product only with optional `initial_stocks`/`low_stock_threshold`, or (B) product + `variants[]` with optional `stocks`/`low_stock_threshold` per variant.
- [ ] Use the **ProductOut** response as the single source of truth after create; no extra GET required for basic flow.
- [ ] Handle 422 (validation) and 400 (business rules) and surface `detail` (and `request_id` where useful).
- [ ] Optional: **`GET /api/v1/categories`** for category dropdown; **`POST /api/v1/products/{id}/images`** to add images after create.
