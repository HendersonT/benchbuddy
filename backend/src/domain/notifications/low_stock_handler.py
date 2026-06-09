from __future__ import annotations

from src.domain.inventory.services import LowStockAlert
from src.domain.notifications.services import NotificationService


class LowStockNotificationHandler:
    """Bridges ``LowStockAlert`` domain events → in-app notifications for admins.

    An instance is registered as a subscriber on the shared ``InMemoryEventBus``
    at application startup so that inventory deductions that cross the reorder
    threshold automatically notify every admin user without the inventory
    service knowing about the notifications domain.
    """

    def __init__(self, notifications: NotificationService) -> None:
        self._n = notifications

    async def on_low_stock(self, event: LowStockAlert) -> None:
        """Notify all admin users when a part crosses its reorder threshold."""
        await self._n.notify_admins(
            type="low_stock",
            title=f"Low stock: {event.part_name}",
            message=(
                f"{event.part_name} is below the reorder threshold "
                f"({event.current_stock:.4g} remaining, threshold {event.threshold:.4g})."
            ),
            related_entity_type="part",
            related_entity_id=event.part_id,
        )
