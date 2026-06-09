# BenchBuddy API Reference

The full OpenAPI spec is available at `/docs` when the server is running. All endpoints return the standard envelope `{"data": ..., "meta": {...}, "errors": []}`. Authentication is via httpOnly cookies (humans) or `X-API-Key` header (agents).

---

## Auth

### CSRF Protection

After F-02-06, browser-session authentication uses cookies instead of `Authorization: Bearer` headers. The three cookies set by `/auth/login` are:

| Cookie | TTL | HttpOnly | Secure | SameSite | Path |
|---|---|---|---|---|---|
| `bb_access` | 60 min (configurable) | yes | yes (prod) | Strict | `/` |
| `bb_refresh` | 7 days | yes | yes (prod) | Strict | `/api/v1/auth` |
| `bb_csrf` | 7 days | **no** (JS reads it) | yes (prod) | Strict | `/` |

All mutating endpoints (POST, PUT, PATCH, DELETE) require an `X-CSRF-Token` header whose value matches the `bb_csrf` cookie. Frontend clients should read `bb_csrf` from `document.cookie` and echo it.

**Exempt from CSRF:** safe methods (GET/HEAD/OPTIONS), `X-API-Key` agent requests, WebSocket upgrades, `/auth/login`, `/auth/logout`.

**Hard cutover note:** `Authorization: Bearer` headers no longer authenticate human users. Agents continue to use `X-API-Key` unchanged.

### `POST /api/v1/auth/login`

Authenticate with email and password. Returns user info and establishes httpOnly cookies.

**Request:**
```json
{ "email": "ada@example.com", "password": "secret" }
```

**Response:**
```json
{ "data": { "user": { "id": "b1c2d3e4-...", "email": "ada@example.com", "name": "Ada Lovelace", "role": "admin" }, "expires_in": 3600 }, "meta": {}, "errors": [] }
```

Server sets three cookies via `Set-Cookie`: `bb_access`, `bb_refresh`, `bb_csrf`. All subsequent requests carry these cookies automatically.

### `POST /api/v1/auth/refresh`

Refresh the access token. No request body. Browser carries the `bb_refresh` cookie automatically.

**Rotation semantics (F-02-06b):** The endpoint issues a **new** `bb_refresh` cookie on every successful call — the old token is immediately invalidated. This means:

- Replaying a previously-used `bb_refresh` token returns **401** and revokes every still-live token in that token family (detection of potential theft).
- This is the *only* way to obtain a new access cookie after the 60-minute `bb_access` TTL expires.

**Response:**
```json
{ "data": { "expires_in": 3600 }, "meta": {}, "errors": [] }
```

Server rotates all three cookies via `Set-Cookie` (`bb_access`, `bb_refresh`, `bb_csrf`).

### `POST /api/v1/auth/logout`

Clear all authentication cookies for the current session.

**Response (204):** No content.

Server clears all three cookies via `Set-Cookie` with `Max-Age=0`.

### `POST /api/v1/auth/logout-all`

Revoke every live refresh token for the calling user across all
sessions / devices / families. Useful when a user suspects an account
compromise.

- **Auth:** cookie session (`bb_access`)
- **CSRF:** required (`X-CSRF-Token` header must match `bb_csrf` cookie)
- **Body:** empty
- **Response:** `204 No Content`, with `Set-Cookie` headers clearing the
  calling browser's `bb_access`, `bb_refresh`, and `bb_csrf` cookies.
- **Effect:** every other browser / device the user is signed in on
  will be forced to re-log-in on its next `/auth/refresh` call (≤ 60 min).

### `GET /api/v1/auth/me`

Return the current authenticated user's profile.

**Response:**
```json
{ "data": { "id": "b1c2d3e4-...", "email": "ada@example.com", "name": "Ada Lovelace", "role": "admin" }, "meta": {}, "errors": [] }
```

---

## Agent API Keys (F-02-03)

Per-agent credentials replace the single shared `X-API-Key`. Each key maps to a
named agent identity (e.g. "Claude Code prod", "n8n workflow"). Present the full
key in the `X-API-Key` header; it resolves to a credential-specific `AuthUser`
(`role: "agent"`, `id` = the credential id, `name` = the credential name).

The legacy shared key still authenticates while `AGENT_SHARED_KEY_ENABLED=true`
(its identity remains the all-zeros UUID / `agent@example.com`). Operators
disable the flag after cutover — see the admin guide.

All three management routes require an authenticated **admin** (cookie session).

### `GET /api/v1/agent-keys`

List all agent credentials, newest first, including revoked ones. The plaintext
key is **never** returned here — only the lookup `prefix`.

**Response:**
```json
{
  "data": [
    {
      "id": "9f1b...",
      "name": "Claude Code prod",
      "prefix": "Kp3xQ9aZ",
      "created_by": "b1c2d3e4-...",
      "created_at": "2026-05-29T12:00:00Z",
      "last_used_at": "2026-05-29T14:31:00Z",
      "revoked_at": null,
      "revoked_by": null,
      "is_active": true
    }
  ],
  "meta": {}, "errors": []
}
```

### `POST /api/v1/agent-keys`

Mint a new key. The full plaintext key is returned **once** in `data.key` and is
never retrievable again — store it immediately.

**Request:**
```json
{ "name": "Claude Code prod" }
```

**Response (`201`):**
```json
{ "data": { "id": "9f1b...", "name": "Claude Code prod", "prefix": "Kp3xQ9aZ", "is_active": true, "key": "bb_agent_Kp3xQ9aZ_v1Q2...", "created_at": "...", "last_used_at": null, "revoked_at": null, "revoked_by": null, "created_by": "b1c2d3e4-..." }, "meta": {}, "errors": [] }
```

### `POST /api/v1/agent-keys/{id}/revoke`

Soft-revoke a key (sets `revoked_at`/`revoked_by`). Revoked keys fail auth
immediately. Idempotent — revoking an already-revoked key returns the existing
record. Returns `200` with the updated record (not `204`, so the UI can reflect
the new status without a refetch). Unknown ids return `404`.

**Response (`200`):**
```json
{ "data": { "id": "9f1b...", "is_active": false, "revoked_at": "2026-05-29T15:00:00Z", "revoked_by": "b1c2d3e4-...", "...": "..." }, "meta": {}, "errors": [] }
```

---

## Inventory

### `GET /api/v1/parts`

List parts with optional filters. Supports cursor-based pagination.

**Query params:** `category_id`, `search`, `include_archived` (bool), `cursor`, `limit` (max 200).

**Response:**
```json
{ "data": [{ "id": "...", "ipn": "REA-0042", "name": "FBS", "description": "Fetal Bovine Serum", "category_id": "...", "units": "mL", "cas_number": null, "reorder_threshold": 100, "notes": "", "is_archived": false, "created_at": "2026-01-15T...", "updated_at": "2026-01-15T..." }], "meta": { "cursor": "eyJ...", "has_more": true }, "errors": [] }
```

### `GET /api/v1/parts/{id}`

Get a single part by ID.

**Response:**
```json
{ "data": { "id": "a1b2c3d4-...", "ipn": "REA-0042", "name": "FBS", "description": "Fetal Bovine Serum", "category_id": "...", "units": "mL", "cas_number": null, "reorder_threshold": 100, "notes": "", "is_archived": false, "created_at": "2026-01-15T...", "updated_at": "2026-01-15T..." }, "meta": {}, "errors": [] }
```

### `POST /api/v1/parts/{id}/stock/receive`

Receive new stock for a part. Creates a stock item and a ledger transaction.

**Request:**
```json
{ "quantity": 500, "lot_number": "LOT-2436789", "location_id": "d4e5f6a7-..." }
```

**Response (201):**
```json
{ "data": { "id": "...", "part_id": "a1b2c3d4-...", "quantity": 500, "lot_number": "LOT-2436789", "expiry_date": null, "location_id": "d4e5f6a7-...", "status": "in_stock", "notes": "", "created_at": "2026-03-10T..." }, "meta": {}, "errors": [] }
```

### `POST /api/v1/parts/{id}/stock/deduct`

Deduct stock from a part. Automatically selects a stock item with sufficient quantity.

**Request:**
```json
{ "quantity": 50, "reason": "Cell culture media prep", "experiment_id": null }
```

**Response:**
```json
{ "data": { "id": "...", "stock_item_id": "...", "transaction_type": "consumed", "quantity": -50, "reason": "Cell culture media prep", "experiment_id": null, "performed_by": "b1c2d3e4-...", "created_at": "2026-03-10T..." }, "meta": {}, "errors": [] }
```

---

## Ordering

### `POST /api/v1/ordering/requests`

Submit an order request. The requester is set from the authenticated user.

**Request:**
```json
{ "description": "PEI MAX 40K, 1 mg", "quantity": 1, "justification": "Running low for transfections", "urgency": "routine", "part_id": "a1b2c3d4-...", "funding_source_id": "f1a2b3c4-..." }
```

**Response (201):**
```json
{ "data": { "id": "...", "requester_id": "b1c2d3e4-...", "part_id": "a1b2c3d4-...", "supplier_part_id": null, "description": "PEI MAX 40K, 1 mg", "quantity": 1, "justification": "Running low for transfections", "urgency": "routine", "funding_source_id": "f1a2b3c4-...", "status": "submitted", "purchase_order_id": null, "created_at": "2026-03-10T...", "updated_at": "2026-03-10T..." }, "meta": {}, "errors": [] }
```

New requests default to `status: "submitted"`. Submitting fires an in-app notification (and Telegram DM if configured) to all admins.

### `GET /api/v1/ordering/requests`

List order requests with optional filters.

**Query params:** `status`, `requester_id`, `limit` (max 200).

**Response:**
```json
{ "data": [{ "id": "...", "requester_id": "...", "description": "PEI MAX 40K, 1 mg", "quantity": 1, "status": "submitted", "urgency": "routine", "purchase_order_id": null, "created_at": "2026-03-10T...", "updated_at": "2026-03-10T..." }], "meta": {}, "errors": [] }
```

### `PATCH /api/v1/ordering/requests/{id}`

Transition an order request to a new status. Valid transitions:

| From | To |
|------|----|
| `submitted` | `ordered`, `cancelled`, `deferred` |
| `ordered` | `received` |
| `deferred` | `submitted`, `ordered`, `cancelled` |
| `received`, `cancelled` | (terminal) |

Invalid transitions return `409` with code `INVALID_ORDER_STATUS_TRANSITION`.

**Request:**
```json
{ "status": "ordered" }
```

**Response:**
```json
{ "data": { "id": "...", "status": "ordered", "requester_id": "...", "description": "PEI MAX 40K, 1 mg", "quantity": 1, "created_at": "2026-03-10T...", "updated_at": "2026-03-10T..." }, "meta": {}, "errors": [] }
```

### `POST /api/v1/ordering/requests/{id}/convert-to-po`

Convert an order request (in `submitted` or `deferred` state) into a purchase order. Auto-generates a `BB-PO-YYYY-NNNN` reference and transitions the request to `ordered`.

**Request:**
```json
{ "supplier_id": "c3d4e5f6-...", "part_id": "a1b2c3d4-..." }
```

**Response (201):**
```json
{ "data": { "id": "...", "supplier_id": "c3d4e5f6-...", "reference": "BB-PO-2026-0001", "order_date": "2026-05-04T...", "status": "pending", "notes": "", "created_at": "2026-05-04T..." }, "meta": {}, "errors": [] }
```

## Telegram

The Telegram bot delivers DMs to users who have opted into the `telegram` channel for a notification type. Endpoints below manage the per-user binding. The actual message delivery is automatic when a notification is created.

### `GET /api/v1/notifications/telegram/status`

Returns whether the current user is bound, plus the bot's public username (if the server is configured).

**Response:**
```json
{ "data": { "bound": false, "bot_username": "benchbuddy_bot", "bot_link": "https://t.me/benchbuddy_bot" }, "meta": {}, "errors": [] }
```

When `TELEGRAM_BOT_TOKEN` is unset on the server, `bot_username` and `bot_link` are `null`.

### `POST /api/v1/notifications/telegram/bind-code`

Generate a one-time code (15-minute TTL) the user pastes to the bot to bind their chat ID.

**Response:**
```json
{ "data": { "code": "AbCd1234...", "expires_at": "2026-05-04T22:15:00Z", "deeplink": "https://t.me/benchbuddy_bot?start=AbCd1234..." }, "meta": {}, "errors": [] }
```

The user can either click the deeplink or DM the bot manually with `/start <code>`. On success the bot replies and the user's `users.telegram_chat_id` is set.

### `POST /api/v1/notifications/telegram/unbind`

Clear the current user's bound chat ID. Returns `204`.

---

## Experiments

### `POST /api/v1/experiments`

Log a new experiment.

**Request:**
```json
{ "title": "PEI transfection p109", "experimenter": "grace", "protocol_version_id": "e5f6a7b8-...", "project_id": "d4e5f6a7-...", "notes": "6-well plates, 3:1 PEI ratio", "tags": ["transfection", "CD22"] }
```

**Response (201):**
```json
{ "data": { "id": "...", "title": "PEI transfection p109", "date": "2026-03-10T...", "experimenter": "grace", "protocol_version_id": "e5f6a7b8-...", "project_id": "d4e5f6a7-...", "status": "in_progress", "notes": "6-well plates, 3:1 PEI ratio", "tags": ["transfection", "CD22"], "created_at": "2026-03-10T...", "updated_at": "2026-03-10T..." }, "meta": {}, "errors": [] }
```

### `GET /api/v1/experiments/{id}`

Get experiment details by ID.

**Response:**
```json
{ "data": { "id": "...", "title": "PEI transfection p109", "date": "2026-03-10T...", "experimenter": "grace", "protocol_version_id": "e5f6a7b8-...", "project_id": "d4e5f6a7-...", "status": "completed", "notes": "6-well plates, 3:1 PEI ratio", "tags": ["transfection", "CD22"], "created_at": "2026-03-10T...", "updated_at": "2026-03-10T..." }, "meta": {}, "errors": [] }
```

---

## Onboarding

### `POST /api/v1/onboarding/checklists`

Create an onboarding checklist template with items.

**Request:**
```json
{ "name": "New Lab Member Onboarding", "role": "lab_member", "description": "Standard onboarding for new researchers", "items": [{ "title": "Lab safety training", "description": "Complete HCI lab safety course", "category": "safety", "order_index": 0, "estimated_minutes": 60, "required": true }, { "title": "Key card access", "description": "Request building key card from admin", "category": "admin", "order_index": 1, "estimated_minutes": 15, "required": true }] }
```

**Response (201):**
```json
{ "data": { "id": "...", "name": "New Lab Member Onboarding", "role": "lab_member", "description": "Standard onboarding for new researchers", "created_at": "2026-03-10T...", "updated_at": "2026-03-10T..." }, "meta": {}, "errors": [] }
```

### `POST /api/v1/onboarding/assignments`

Assign a checklist to a user.

**Request:**
```json
{ "checklist_id": "a1b2c3d4-...", "user_id": "b1c2d3e4-...", "assigned_by": "admin-uuid", "due_date": "2026-04-01T00:00:00Z" }
```

**Response (201):**
```json
{ "data": { "id": "...", "checklist_id": "a1b2c3d4-...", "user_id": "b1c2d3e4-...", "assigned_by": "admin-uuid", "assigned_at": "2026-03-10T...", "due_date": "2026-04-01T00:00:00Z", "completed_at": null, "status": "in_progress", "created_at": "2026-03-10T...", "updated_at": "2026-03-10T..." }, "meta": {}, "errors": [] }
```

### `POST /api/v1/onboarding/assignments/{id}/items/{item_id}/complete`

Mark a single checklist item as completed for an assignment.

**Request:**
```json
{ "notes": "Completed online module and passed quiz" }
```

**Response (201):**
```json
{ "data": { "id": "...", "assignment_id": "...", "item_id": "...", "completed_at": "2026-03-10T...", "completed_by": "b1c2d3e4-...", "notes": "Completed online module and passed quiz", "verified_by": null, "created_at": "2026-03-10T..." }, "meta": {}, "errors": [] }
```

---

## Agent

### `POST /api/v1/agent/log-experiment`

AI agent compound endpoint. Resolves part/protocol names to IDs, creates an experiment, records materials, and deducts inventory in one call.

Part names are resolved via fuzzy search. If any submitted part name cannot be resolved, the request is rejected with **422** and a boolean flag — the submitted names are never echoed back in the response.

**Request:**
```json
{ "title": "PEI transfection p109 + p154", "date": "2026-03-10", "experimenter": "grace", "protocol_name": "PEI Transfection", "project_name": "CD22 Constructs", "materials": [{ "part_name": "PEI", "quantity": 18, "unit": "uL" }, { "part_name": "OptiMEM", "quantity": 600, "unit": "uL" }], "notes": "6-well plates, 3:1 PEI ratio" }
```

**Response (201):** Experiment created, all part names resolved.
```json
{ "data": { "experiment": { "id": "...", "title": "PEI transfection p109 + p154", "status": "in_progress", "experimenter": "grace", "date": "2026-03-10T..." }, "materials": [{ "part_name": "PEI", "part_id": "...", "quantity": 18, "unit": "uL" }, { "part_name": "OptiMEM", "part_id": "...", "quantity": 600, "unit": "uL" }] }, "meta": {}, "errors": [] }
```

**Response (422):** One or more part names could not be matched to inventory.
```json
{ "detail": { "message": "One or more materials could not be resolved", "unresolved_materials": true } }
```

### `POST /api/v1/agent/log-task`

AI agent compound endpoint. Resolves assignee names to user IDs, creates a task, and wires up attachments in one call.

Assignees are matched by full name or first name (case-insensitive). If any submitted assignee name cannot be resolved, the request is rejected with **422** and a boolean flag — the submitted names are never echoed back in the response.

**Request:**
```json
{ "title": "Order more FBS", "description": "", "priority": 3, "due_date": null, "assignees": ["ada"], "attachments": [{"type": "project", "name": "CD22 Constructs"}], "tags": [] }
```

**Response (201):** Task created, all assignees resolved.
```json
{ "data": { "task": { "id": "...", "title": "Order more FBS", "status": "todo", "priority": 3 }, "unresolved": { "attachments": [] } }, "meta": {}, "errors": [] }
```

**Response (422):** One or more assignee names could not be matched to a lab user.
```json
{ "detail": { "message": "One or more assignees could not be resolved", "unresolved_assignees": true } }
```

### `GET /api/v1/agent/alerts`

Return all current alerts across the system: low stock items with burn rate, items expiring within 30 days, overdue chores, and equipment certification alerts.

**Response:**
```json
{ "data": { "low_stock": [{ "part_id": "...", "ipn": "REA-0042", "name": "FBS", "units": "mL", "reorder_threshold": 100, "current_stock": 45, "burn_rate_per_day": 2.5, "projected_stockout_date": "2026-03-28" }], "expiring_items": [{ "id": "...", "part_id": "...", "quantity": 200, "lot_number": "LOT-99", "expiry_date": "2026-04-01T...", "status": "in_stock" }], "overdue_chores": [{ "id": "...", "name": "Clean biosafety cabinet", "category": "cleaning", "frequency": "weekly" }], "equipment_alerts": [{ "id": "...", "name": "BD FACSAria III", "status": "needs_maintenance", "certification_expiry": "2026-03-15T..." }] }, "meta": {}, "errors": [] }
```

---

## Spending

### `GET /api/v1/spending/summary`

Aggregated spending data for dashboards. Group by category, supplier, month, or funding source.

**Query params:** `period_start`, `period_end`, `group_by` (one of: `category`, `supplier`, `month`, `funding_source`).

**Response:**
```json
{ "data": [{ "group": "reagents", "total": 12450.00 }, { "group": "consumables", "total": 3200.00 }, { "group": "equipment", "total": 8900.00 }], "meta": { "total": 3 }, "errors": [] }
```

### `GET /api/v1/reorder-suggestions`

Parts below their reorder threshold with burn rate analysis and projected stockout dates.

**Response:**
```json
{ "data": [{ "part_id": "...", "ipn": "REA-0042", "name": "FBS", "units": "mL", "reorder_threshold": 100, "current_stock": 45, "burn_rate_per_day": 2.5, "projected_stockout_date": "2026-03-28" }], "meta": { "total": 1 }, "errors": [] }
```
