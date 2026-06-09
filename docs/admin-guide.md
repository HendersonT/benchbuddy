# BenchBuddy Admin Guide

Admin guide for the lab admin (lab manager) covering day-to-day administrative tasks in BenchBuddy at the Example Lab.

## 0. First-run setup

A fresh BenchBuddy database has **no users**. On startup, if the user table is
empty **and** the three `BOOTSTRAP_ADMIN_*` environment variables are set,
BenchBuddy creates a single admin account:

```
BOOTSTRAP_ADMIN_EMAIL=admin@example.com
BOOTSTRAP_ADMIN_NAME=Lab Admin
BOOTSTRAP_ADMIN_PASSWORD=change-me
```

Log in with those credentials, change the password, then create the rest of the
accounts (Section 1). The bootstrap is idempotent — once any user exists it does
nothing.

## 1. User Management

Only users with the **admin** role can create or modify accounts.

**Creating a user** -- Navigate to Settings or use the API directly:

```
POST /api/v1/users
{
  "email": "newperson@example.com",
  "name": "First Last",
  "password": "initial-password",
  "role": "lab_member"
}
```

**Available roles:**

| Role | Access |
|------|--------|
| `admin` | Full access, user management, order approvals |
| `lab_member` | Inventory, experiments, protocols, order requests |
| `read_only` | View-only across all modules |

**Updating a user** (change role, deactivate account):

```
PATCH /api/v1/users/{user_id}
{ "role": "admin" }         -- promote
{ "is_active": false }      -- deactivate (blocks login, preserves history)
```

Deactivated users cannot log in but their experiment and transaction history is preserved.

### Agent API keys (F-02-03)

Programmatic integrations (Claude Code, n8n, scripts) authenticate with the
`X-API-Key` header. Each integration gets its own **named** credential instead
of sharing one secret, so usage is attributable and keys can be revoked
individually.

Manage keys at **Settings → Agent Keys** (admin only):

- **Mint** a key by name. The full key (`bb_agent_<prefix>_<secret>`) is shown
  **once** in a reveal box — copy it immediately, it cannot be retrieved again.
- The table shows each key's name, prefix, created time, last-used time, and
  status (Active / Revoked).
- **Revoke** rejects a key immediately; this is a soft delete (the row stays for
  the audit trail). There is no un-revoke — mint a new key instead.

**Cutover runbook (shared key → per-agent keys):**

1. Deploy the build (the `agent_credentials` migration runs; the legacy shared
   key still works because `AGENT_SHARED_KEY_ENABLED=true`).
2. Mint one key per integration in the UI.
3. Update each integration's stored `X-API-Key` to its new per-agent key.
4. Confirm each integration works — watch `last_used_at` tick in the UI.
5. Set `AGENT_SHARED_KEY_ENABLED=false` in prod `.env`, restart `lab-api`.
6. (Optional) remove `AGENT_API_KEY_HASH` from `.env` once the flag is off.

Until step 5, the legacy shared key keeps its historic identity (all-zeros UUID /
`agent@example.com`); per-agent keys resolve to their own credential id and
name.

## 2. Category Management

Categories organize the parts inventory into a hierarchy (e.g., Reagents > Antibodies > Primary Antibodies).

**To manage categories:** Go to **Settings > Manage Categories** in the sidebar.

From this page you can:

- **Create** a category by filling in a name, choosing an optional parent, and clicking "Add Category."
- **Rename** a category by clicking the "Rename" button (or double-clicking the name) and editing inline.
- **Merge** one category into another by clicking "Merge," selecting the target, and confirming. All parts move to the target category and the source is removed.
- **Delete** an empty category by clicking "Delete" (only shown when part count is zero).
- **Reassign parts** by clicking a category row to expand its parts list, then using the dropdown on each part to move it to a different category.

## 3. Processing Orders

Lab members submit order requests through **Ordering > New Request**. There is no separate approval gate — submitting is the request. You handle each one by placing it externally and then marking the BenchBuddy record accordingly.

**Order request lifecycle:** `submitted` → `ordered` → `received`, with `cancelled` (won't fulfill) and `deferred` (postponed / needs more info) as side paths. Deferred requests can be moved back to submitted (or directly to ordered/cancelled) later.

When a request is submitted, all admin users get an in-app notification (and a Telegram DM if they have it connected — see section 7).

**Working a request:**

1. Click the bell icon to jump to the new submission, or go to **Ordering** and filter by status "submitted."
2. Open the request to see description, quantity, justification, urgency, and any linked funding source.
3. Place the order externally (the institutional purchasing system, etc.) as you normally would.
4. Mark it ordered using the **Mark Ordered** button on the detail page, or via the API:
   ```
   PATCH /api/v1/ordering/requests/{id}
   { "status": "ordered" }
   ```
   If you also want to record the line as a BenchBuddy purchase order in one shot:
   ```
   POST /api/v1/ordering/requests/{id}/convert-to-po
   { "supplier_id": "<uuid>", "part_id": "<uuid>" }
   ```
   This auto-generates a `BB-PO-YYYY-NNNN` reference. Edit the PO afterward if you need to add the institutional purchasing system reference.
5. When the shipment arrives, click **Mark Received** on the order request, then use the inventory receive-stock flow on the part page to add the items to stock.

**If you can't fulfill a request:** add a comment explaining why, then either **Defer** (postpones it; can be picked up later) or **Cancel** (won't be fulfilled — terminal). Either action requires no special approval flow.

## 4. Budget Tracking

**Creating a funding source** (e.g., a grant):

```
POST /api/v1/funding-sources
{
  "name": "R01 CA12345",
  "total_amount": 150000.00,
  "start_date": "2026-01-01T00:00:00Z",
  "end_date": "2027-12-31T00:00:00Z",
  "notes": "NIH R01, direct costs only"
}
```

**Setting budget allocations** (how much of a funding source goes to each spending category):

```
POST /api/v1/funding-sources/{id}/allocations
{
  "category": "reagents",
  "amount": 40000.00,
  "period": "FY2026"
}
```

Categories: `reagents`, `equipment`, `consumables`, `services`.

**Spending dashboard** -- Go to **Spending** in the sidebar to see:

- Spending by category (bar/pie chart)
- Monthly spending trend (line chart)
- Top suppliers by total spend
- Budget vs. actual per funding source
- Burn rate for individual parts (consumption rate + projected stockout)
- Reorder suggestions (parts below threshold with estimated quantities)

Use the date range picker and category/supplier/funding-source filters to drill down.

## 5. Onboarding Templates

Onboarding checklists standardize new-member setup. Navigate to **Operations > Onboarding**.

**Creating a checklist template:**

```
POST /api/v1/onboarding/checklists
{
  "name": "New Lab Member Onboarding",
  "role": "lab_member",
  "description": "Standard onboarding for research staff",
  "items": [
    { "title": "Complete EHS safety training", "category": "safety", "order_index": 1, "estimated_minutes": 120, "required": true },
    { "title": "Biosafety cabinet certification", "category": "equipment", "order_index": 2, "estimated_minutes": 60, "required": true },
    { "title": "Review lab SOPs on BenchBuddy", "category": "protocols", "order_index": 3, "estimated_minutes": 90, "required": true },
    { "title": "Get building keycard access", "category": "access", "order_index": 4, "estimated_minutes": 15, "required": true },
    { "title": "Set up ordering account", "category": "admin", "order_index": 5, "estimated_minutes": 10, "required": false }
  ]
}
```

Item categories: `safety`, `equipment`, `protocols`, `access`, `admin`, `general`.

**Assigning a checklist to a new lab member:**

```
POST /api/v1/onboarding/assignments
{
  "checklist_id": "<checklist-uuid>",
  "user_id": "<new-member-uuid>",
  "due_date": "2026-04-15T00:00:00Z"
}
```

**Tracking progress:** View an assignment to see which items are completed and which are pending. Each item can be marked complete by the assignee and optionally verified by an admin:

```
POST /api/v1/onboarding/assignments/{id}/items/{item_id}/complete
{ "notes": "Completed EHS course #4521" }

POST /api/v1/onboarding/assignments/{id}/items/{item_id}/verify
```

Assignment status automatically changes to "completed" when all required items are done.

## 6. Equipment Management

**Registering equipment:**

Navigate to **Equipment** in the sidebar and click "Register Equipment," or use the API:

```
POST /api/v1/equipment
{
  "name": "Centrifuge 5430R",
  "model": "5430 R",
  "manufacturer": "Eppendorf",
  "serial_number": "ABC123",
  "status": "operational",
  "certification_expiry": "2026-12-01T00:00:00Z"
}
```

Status values: `operational`, `needs_maintenance`, `out_of_service`, `decommissioned`.

**Logging maintenance:**

```
POST /api/v1/equipment/{id}/maintenance
{
  "maintenance_type": "calibration",
  "description": "Annual calibration by vendor",
  "performed_by": "Ada Lovelace",
  "next_due": "2027-03-10T00:00:00Z",
  "cost": 450.00
}
```

Maintenance types: `preventive`, `corrective`, `calibration`, `certification`.

**Monitoring alerts:** The **Equipment > Alerts** view (or `GET /api/v1/equipment/alerts?within_days=30`) shows equipment with certifications expiring in the next 30 days and items flagged as needing maintenance. The dashboard also surfaces these alerts.

## 7. Backup & Maintenance

BenchBuddy runs as three Docker Compose services on the cloud VPS:

| Container | Service |
|-----------|---------|
| `benchbuddy-api` | FastAPI backend (port 8000) |
| `benchbuddy-frontend` | React app via nginx (port 80) |
| `benchbuddy-db` | PostgreSQL 16 (persistent volume `benchbuddy_pgdata`) |

**Database backup** (run from the VPS):

```bash
# Dump the database to a timestamped file
docker exec benchbuddy-db pg_dump -U benchbuddy benchbuddy \
  > ~/backups/benchbuddy_$(date +%Y%m%d_%H%M%S).sql

# Restore from a backup (caution: overwrites current data)
cat ~/backups/benchbuddy_20260310_120000.sql \
  | docker exec -i benchbuddy-db psql -U benchbuddy benchbuddy
```

Set up a cron job for daily backups (e.g., `0 2 * * *`).

**Deploying updates:**

```bash
cd /path/to/benchbuddy
git pull

# Frontend MUST be built outside Docker — the in-container vite minify
# step needs ~3-4 GB and has OOM-crashed the 4 GB host. The Dockerfile
# now expects a pre-built `frontend/dist`.
cd frontend
sudo -n NODE_OPTIONS="--max-old-space-size=4096" npm run build
cd ..

docker compose build lab-api
docker compose build --no-cache lab-frontend   # cache lies on src changes
docker compose up -d lab-api lab-frontend
```

**Running schema migrations** (if a release includes database changes):

```bash
docker exec benchbuddy-api alembic upgrade head
```

Alembic tracks which migrations have been applied. Running `upgrade head` is safe to repeat -- it only applies pending migrations.

**Checking service health:**

```bash
docker compose ps                          # Container status
curl http://localhost:8000/api/v1/health   # API health check
docker compose logs -f lab-api             # Tail API logs
```

## F-02-06 Deploy — Forced Re-login

After this deploy, every active browser session will be forced to re-log-in
once. The old localStorage tokens are no longer accepted; the login flow
now establishes httpOnly cookies. No data loss, no broken state — users
land on the login page on their next API call. Communicate this in advance
on lab Slack / Telegram before deploying.

### Deploy note — F-02-06b (refresh-token rotation)

After this deploy, all active browser sessions will be forced to
re-log-in once. The Telegram bot and any `X-API-Key`-authenticated
callers (the agent path) are unaffected.

Cause: every issued refresh token now requires a corresponding row in
the new `refresh_tokens` table. Pre-deploy sessions hold a valid
refresh JWT but no row, so their next `/auth/refresh` call returns 401
and the frontend redirects to `/login`. Sessions resume normally
after re-login.

Rollback: `alembic downgrade -1` drops the `refresh_tokens` table; the
code revert restores the prior behavior. Sessions issued during the
rollout will be forced to re-login again — acceptable.

### Deploy note — Phase 5 Deploy 2 (chore → task migration)

Chores are migrated into the Task system as recurring tasks on a shared
**Lab Chores** board. After this deploy:

- The frontend `/chores`, `/chores/new`, and `/chores/:id*` routes redirect
  to `/tasks/boards/lab-chores`. The sidebar "Chore Board" link is now
  "Lab Chores" and points at the board. Old bookmarks never 404.
- The legacy Chore API endpoints (`/api/v1/chores*`) still return 200 with
  full data but now carry a `Deprecation` header. They are removed in
  Deploy 3 (~2 weeks later).

**Operator runbook (run in a maintenance window):**

1. Session-start backup: code tarball + DB dump + git baseline.
2. Dry run against the live DB:
   `python scripts/migrate_chores_to_tasks.py --dry-run`
   Review the unresolved-name report (rotation members and `completed_by`
   names that did not resolve to a user).
3. Fix unresolved names by correcting `users` data, or accept the drop —
   unresolved names are preserved verbatim as strings on the history rows.
4. Re-run the dry run; confirm the report is clean.
5. Live run: `python scripts/migrate_chores_to_tasks.py`
6. Index wiki-links in migrated descriptions:
   `python scripts/backfill_entity_links.py`
7. Deploy the frontend bundle with the new redirects (`--no-cache`;
   confirm the new `index-*.js` hash is live).
8. Smoke: `/chores` redirects to the Lab Chores board; the board shows
   every chore; completing a recurring chore-task spawns the next
   occurrence with the rotated assignee.

## 8. File Upload Limit

Uploads (Files page, experiment attachments, etc.) are streamed straight from the browser through nginx into `/data/uploads` without buffering the full file in memory. Two ceilings stack — **the smaller one wins**:

| Limit | Where | Default |
|---|---|---|
| `client_max_body_size` | `frontend/nginx.conf` | **1024 MiB** |
| `MAX_UPLOAD_SIZE` (bytes) | `<install-dir>/.env` | **1073741824** (1 GiB) |

The active limit is exposed at `GET /api/v1/files/config` and the upload UI fetches it dynamically — no need to also update the frontend when changing it.

**To change both** (e.g. raise to 2 GiB):

1. Edit `frontend/nginx.conf` → set `client_max_body_size 2048m;`.
2. Edit `<install-dir>/.env` → set `MAX_UPLOAD_SIZE=2147483648`.
3. Apply:
   ```bash
   cd <install-dir>
   docker compose up --build -d lab-api lab-frontend
   ```

**Practical considerations before going larger than 1 GiB:**

- **Disk fills first.** Uploads share the host's disk. A handful of multi-GB uploads can fill it. Check free space with `df -h` on the install directory before raising the cap.
- **Backups grow.** Everything in `/data/uploads` is part of the backup footprint.
- **No resumable uploads.** If a multi-GB upload fails at 90% (network drop, browser tab close, laptop sleep), the user starts over. Past ~1 GB this is the dominant pain point, not the byte cap.
- **Long-upload timeouts.** The dedicated `/api/v1/files/upload` nginx location uses 1800 s (30 min) `proxy_read_timeout` / `proxy_send_timeout` / `client_body_timeout`. A 2 GiB upload over a 5 Mbps lab uplink takes ~55 minutes — bump those timeouts in `nginx.conf` to match if you raise the cap that high.
- **Memory is no longer a concern.** Streaming uploads buffer one 1 MiB chunk at a time, so a 5 GB upload uses ~1 MiB of API-side RAM regardless of file size.

For files routinely over ~1 GB (sequencing FASTQs, raw microscopy stacks), the right answer isn't a higher cap — it's swapping the local-disk storage adapter for an object-store adapter (S3/MinIO) with multipart resumable uploads. The `FileStoragePort` interface is already designed for that swap.

## 9. Telegram Bot Setup

Admins (and any other lab members who opt in) can receive notifications as Telegram DMs from a BenchBuddy bot. The integration degrades gracefully — if no bot token is set, every notification still posts in-app, and the Telegram UI just says the bot isn't configured.

**One-time setup:**

1. In Telegram, DM `@BotFather` and follow the `/newbot` flow (or `/mybots` to reuse an existing bot). Note the **API token** and the **bot username** (e.g. `benchbuddy_bot` — without the `@`).
2. Edit `<install-dir>/.env`:
   ```
   TELEGRAM_BOT_TOKEN=123456:ABC-the-token-from-botfather
   TELEGRAM_BOT_USERNAME=benchbuddy_bot
   ```
3. `docker compose up -d` to restart the API (no rebuild needed if only the env changed). On startup the API begins long-polling Telegram for `/start` commands.

**Connecting your account:**

1. Sign in to BenchBuddy → **Settings > Notifications**.
2. In the Telegram card, click **Connect Telegram**. A one-time code appears (15 min TTL).
3. Click **Open in Telegram** (or DM the bot manually with `/start <code>`). The bot replies "✓ Connected" and the page flips to **Connected** within a few seconds.
4. Toggle the **Telegram** column for the events you want delivered there (e.g. "Order status"). Save preferences.

**Disconnecting:** click **Disconnect** on the Telegram card. New notifications stop going to that chat ID.

**Operational notes:**

- The listener runs as a background asyncio task in the API container. If `docker compose logs lab-api` shows `Telegram listener starting`, it's polling.
- Pending bind codes are stored in `telegram_pending_bindings` and expire after 15 minutes; expired or used codes are rejected with a friendly message from the bot.
- The bound chat ID lives on `users.telegram_chat_id`. Wiping that column is equivalent to clicking Disconnect.

## System monitoring

The **Admin → System** page (admins only, `/admin/system`) surfaces
host VPS health for the box BenchBuddy is running on.

**What's shown:**
- Current CPU%, RAM used / total, disk used / total, and sampler status.
- CPU over time (1h / 24h / 7d) — total host CPU%.
- Per-container CPU over time — stacked area, one series per container.
- Storage donut (used / free) plus a breakdown of what's eating space
  (Postgres, project files).
- Top 20 DB tables by size.

**How it works:**
- A background asyncio task inside `lab-api` wakes every 60 seconds,
  reads metrics from `psutil` (host CPU/RAM/disk), the Docker socket
  (per-container CPU/RAM), and `du` (storage buckets), and writes a
  row to the `system_samples` and `container_samples` tables.
- Rows older than 7 days are deleted on each tick.
- Per-DB-table sizes are queried live from `pg_total_relation_size`
  on every page load and are not stored historically.
- The Postgres bucket in the storage breakdown is `pg_database_size`
  (cheaper and more portable than du'ing the Docker volume).

**Turning the sampler off** (no code change needed): set
`MONITORING_ENABLED=false` in the `lab-api` environment and restart the
container. The page will still render but the time-series charts will
be flat.

**Required mounts** (wired in `docker-compose.yml`):
- `/proc → /host/proc:ro`
- `/sys → /host/sys:ro`
- `/var/run/docker.sock → /var/run/docker.sock:ro`
- `<install-dir> → /host/benchbuddy:ro` (for filesystem breakdown)

The Docker socket is a sensitive mount: even read-only, access to
`docker.sock` is effectively host-level access. Enable system monitoring
only if you trust the application container, and consider a Docker socket
proxy that exposes just the read-only endpoints if you need stronger
isolation.
