"""BenchBuddy API client for AI agent integration.

Usage::

    from src.agent_skill import BenchBuddyClient

    client = BenchBuddyClient(
        base_url="http://localhost:8000",
        api_key="your-api-key",
    )

    # Search for a part
    parts = client.find_part("PEI")

    # Check low stock
    low = client.check_low_stock()

    # Log an experiment
    exp = client.log_experiment(
        title="PEI Transfection",
        experimenter="grace",
        materials=[{"part_name": "PEI", "quantity": 18, "unit": "uL"}],
    )
"""

from __future__ import annotations

from typing import Any

import httpx


class BenchBuddyClient:
    """Synchronous HTTP client wrapping the BenchBuddy REST API.

    Authenticates via ``X-API-Key`` header.  All methods return parsed JSON
    (the ``data`` field from the API response envelope) and raise
    ``httpx.HTTPStatusError`` on non-2xx responses.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        api_key: str = "",
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.Client(
            base_url=f"{self._base_url}/api/v1",
            headers={"X-API-Key": api_key},
            timeout=30.0,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "BenchBuddyClient":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Generic escape hatch
    # ------------------------------------------------------------------

    def request(
        self,
        method: str,
        path: str,
        **kwargs: Any,
    ) -> Any:
        """Send an arbitrary request and return the parsed JSON body."""
        resp = self._client.request(method, path, **kwargs)
        resp.raise_for_status()
        return resp.json()

    # ------------------------------------------------------------------
    # Inventory
    # ------------------------------------------------------------------

    def find_part(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        """Search parts by name, IPN, or description."""
        return self.request("GET", "/parts", params={"search": query, "limit": limit})["data"]

    def get_part(self, part_id: str) -> dict[str, Any]:
        """Get full part detail including stock and supplier info."""
        return self.request("GET", f"/parts/{part_id}")["data"]

    def check_low_stock(self) -> list[dict[str, Any]]:
        """Return parts currently below their reorder threshold."""
        return self.request("GET", "/reorder-suggestions")["data"]

    def get_reorder_suggestions(self) -> list[dict[str, Any]]:
        """Return parts with burn rate data and projected stockout dates."""
        return self.request("GET", "/reorder-suggestions")["data"]

    # ------------------------------------------------------------------
    # Experiments
    # ------------------------------------------------------------------

    def log_experiment(
        self,
        title: str,
        experimenter: str = "",
        protocol_name: str | None = None,
        project_name: str | None = None,
        materials: list[dict[str, Any]] | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        """Log an experiment via the agent intake endpoint."""
        body: dict[str, Any] = {"title": title, "notes": notes}
        if experimenter:
            body["experimenter"] = experimenter
        if protocol_name:
            body["protocol_name"] = protocol_name
        if project_name:
            body["project_name"] = project_name
        if materials:
            body["materials"] = materials
        return self.request("POST", "/agent/log-experiment", json=body)["data"]

    # ------------------------------------------------------------------
    # Ordering
    # ------------------------------------------------------------------

    def create_order_request(
        self,
        description: str,
        quantity: int,
        justification: str = "",
        urgency: str = "routine",
        part_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a new order request."""
        body: dict[str, Any] = {
            "description": description,
            "quantity": quantity,
            "urgency": urgency,
        }
        if justification:
            body["justification"] = justification
        if part_id:
            body["part_id"] = part_id
        return self.request("POST", "/ordering/requests", json=body)["data"]

    def get_pending_orders(self) -> list[dict[str, Any]]:
        """Return order requests that are submitted and awaiting approval."""
        return self.request("GET", "/ordering/requests", params={"status": "submitted"})["data"]

    # ------------------------------------------------------------------
    # Onboarding
    # ------------------------------------------------------------------

    def get_overdue_assignments(self) -> list[dict[str, Any]]:
        """Return overdue onboarding assignments."""
        return self.request("GET", "/onboarding/assignments", params={"status": "overdue"})["data"]

    # ------------------------------------------------------------------
    # Spending
    # ------------------------------------------------------------------

    def get_spending_summary(
        self,
        group_by: str = "category",
        period_start: str | None = None,
        period_end: str | None = None,
    ) -> list[dict[str, Any]]:
        """Get aggregated spending data."""
        params: dict[str, str] = {"group_by": group_by}
        if period_start:
            params["period_start"] = period_start
        if period_end:
            params["period_end"] = period_end
        return self.request("GET", "/spending/summary", params=params)["data"]

    # ------------------------------------------------------------------
    # Agent alerts
    # ------------------------------------------------------------------

    def get_alerts(self) -> dict[str, Any]:
        """Get all current alerts: low stock, expiring items, overdue chores."""
        return self.request("GET", "/agent/alerts")["data"]

    def get_daily_summary(self) -> dict[str, Any]:
        """Get today's activity summary."""
        return self.request("GET", "/agent/daily-summary")["data"]
