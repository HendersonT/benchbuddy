---
name: benchbuddy
description: Lab management platform API for the Example Lab. Inventory, ordering, experiments, protocols, onboarding.
---

# BenchBuddy Skill

BenchBuddy is the lab management platform for the Example Lab. It manages inventory, purchasing, experiments, protocols, equipment, projects, and onboarding.

## Configuration

Set these environment variables:

- `BENCHBUDDY_URL` — API base URL (e.g., `http://localhost:8000`)
- `BENCHBUDDY_API_KEY` — Agent API key for authentication

## Quick Start

```python
from src.agent_skill import BenchBuddyClient

client = BenchBuddyClient(
    base_url=os.environ["BENCHBUDDY_URL"],
    api_key=os.environ["BENCHBUDDY_API_KEY"],
)
```

## Capabilities

### Inventory

- **`find_part(query)`** — Search parts by name, IPN, or description. Returns list of matching parts.
- **`get_part(part_id)`** — Get full part detail with stock levels and supplier info.
- **`check_low_stock()`** — List parts below their reorder threshold.
- **`get_reorder_suggestions()`** — Parts with burn rate analysis and projected stockout dates.

### Experiments

- **`log_experiment(title, experimenter, protocol_name, materials, notes)`** — Log an experiment. Resolves part names to IDs, deducts inventory. Materials format: `[{"part_name": "PEI", "quantity": 18, "unit": "uL"}]`.

### Ordering

- **`create_order_request(description, quantity, justification, urgency, part_id)`** — Submit a new order request. Urgency: `routine`, `urgent`, `critical`.
- **`get_pending_orders()`** — List order requests awaiting approval (status: `submitted`).

### Onboarding

- **`get_overdue_assignments()`** — List overdue onboarding assignments for dashboard alerts.

### Spending

- **`get_spending_summary(group_by, period_start, period_end)`** — Aggregated spending. Group by: `category`, `supplier`, `month`, `funding_source`.

### Alerts & Summary

- **`get_alerts()`** — All current alerts: low stock, expiring items, overdue chores, expiring certifications.
- **`get_daily_summary()`** — Today's activity: experiments logged, stock changes, chores completed.

### Generic Access

- **`request(method, path, **kwargs)`** — Send any request to the API. Use for endpoints not covered by convenience methods.

## API Endpoint Reference

All endpoints are under `/api/v1/`. Authentication via `X-API-Key` header.

| Method | Path | Description |
|--------|------|-------------|
| GET | `/parts` | List/search parts |
| GET | `/parts/{id}` | Part detail |
| POST | `/parts/{id}/stock/receive` | Receive stock |
| POST | `/parts/{id}/stock/deduct` | Deduct stock |
| GET | `/suppliers` | List suppliers |
| GET | `/purchase-orders` | List purchase orders |
| GET | `/experiments` | List experiments |
| POST | `/experiments` | Create experiment |
| GET | `/protocols` | List protocols |
| GET | `/chores/dashboard` | Due/overdue chores |
| POST | `/chores/{id}/complete` | Complete a chore |
| GET | `/equipment` | List equipment |
| GET | `/equipment/alerts` | Equipment alerts |
| GET | `/projects` | List projects |
| GET | `/onboarding/assignments` | List onboarding assignments |
| GET | `/ordering/requests` | List order requests |
| POST | `/ordering/requests` | Create order request |
| POST | `/agent/log-experiment` | Agent experiment intake |
| GET | `/agent/alerts` | All alerts |
| GET | `/agent/daily-summary` | Daily summary |
| GET | `/reorder-suggestions` | Reorder suggestions |
| GET | `/spending/summary` | Spending summary |

## Response Format

All endpoints return a standard envelope:

```json
{
  "data": { ... },
  "meta": { "total": 42, "cursor": "...", "has_more": true },
  "errors": []
}
```

The `BenchBuddyClient` methods return only the `data` field. Errors raise `httpx.HTTPStatusError`.
