from __future__ import annotations

from src.domain.common.events import DomainEvent, EventBus


class NoOpEventBus(EventBus):
    """Production event bus that silently drops events.

    Will be replaced with a real implementation (e.g., background tasks,
    message queue) in a future phase.
    """

    async def publish(self, event: DomainEvent) -> None:
        pass
