# BenchBuddy

BenchBuddy is a laboratory management platform that unifies inventory,
purchasing, experiments, protocols, plasmids, lab operations, projects, and
task tracking behind one API — designed so both people **and** AI agents can
drive it.

It is built on a **hexagonal (ports & adapters) architecture**: the domain core
is pure Python with no framework or database imports, infrastructure lives in
adapters, and a thin FastAPI layer translates HTTP to domain calls. That makes
the business logic easy to test in isolation and the infrastructure easy to
swap.

> This is a sanitized, self-contained release. It ships with **no users and no
> data** — you bootstrap an admin on first run and load your own (or the
> optional synthetic demo dataset).

## Features

- **Inventory** — parts, stock items, an append-only stock-transaction ledger,
  locations/freezer maps, categories, low-stock & expiry alerts.
- **Purchasing** — suppliers, purchase orders, CSV import, price history,
  spending dashboards, budgets/funding sources, burn-rate & reorder suggestions.
- **Experiments & Protocols** — experiment logging with material deduction from
  inventory, immutable protocol versioning.
- **Plasmids & Primers** — registry with GenBank upload and interactive maps.
- **Operations** — equipment registry, maintenance logs, certification alerts.
- **Projects** — milestones with dependencies and Gantt charts.
- **Tasks** — kanban boards, sub-tasks, recurrence/rotation, notifications.
- **Cross-cutting** — `[[wiki-links]]` across entities, in-app + Telegram
  notifications, QR/barcode generation & scanning, JWT (httpOnly cookie) auth
  for humans and API keys for agents.

## Tech stack

| Layer | Technology |
|-------|-----------|
| Backend | FastAPI (Python 3.12), SQLAlchemy 2.0 Core, Alembic |
| Database | PostgreSQL 16 |
| Frontend | React 18 + TypeScript, Vite, Tailwind CSS |
| Auth | JWT (bcrypt) for humans, API keys for agents |
| Packaging | Docker Compose |

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the design rationale and domain
model.

## Quickstart (development)

```bash
# 1. Configure environment
cp .env.example .env
# edit .env: set a strong SECRET_KEY and your BOOTSTRAP_ADMIN_* values

# 2. Start PostgreSQL
docker compose -f docker-compose.dev.yml up -d

# 3. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head          # create the schema
uvicorn src.main:app --reload # http://localhost:8000  (docs at /docs)

# 4. Frontend (in another terminal)
cd frontend
npm install
npm run dev                   # http://localhost:5173
```

## First-run setup

The database starts empty. On startup, if the user table is empty **and** the
three `BOOTSTRAP_ADMIN_*` variables are set, BenchBuddy creates a single admin
account:

```
BOOTSTRAP_ADMIN_EMAIL=admin@example.com
BOOTSTRAP_ADMIN_NAME=Lab Admin
BOOTSTRAP_ADMIN_PASSWORD=change-me
```

Log in with those credentials, change the password, then create additional
users from the admin area. The bootstrap is idempotent — once any user exists it
does nothing, so you can leave the variables set or clear them.

## Optional: load synthetic demo data

To explore a populated instance, load the bundled **synthetic** "Demo Lab"
dataset (no real data — generated users, plasmids, inventory, tasks, etc.):

```bash
cd backend
python scripts/seed_demo_data.py
```

This creates demo logins such as `admin@demo.lab` / `demo`. Use it only on a
throwaway/dev database.

## Tests

```bash
cd backend
pytest tests/unit -q          # fast, no infrastructure required
pytest tests/integration -q   # needs PostgreSQL
pytest tests/e2e -q           # needs the full stack
```

## Security

No production secrets are committed — everything sensitive is supplied via
environment variables (`.env`, gitignored). See [`SECURITY.md`](SECURITY.md)
for reporting and hardening notes.

## License

[MIT](LICENSE) © 2026 BenchBuddy contributors.
