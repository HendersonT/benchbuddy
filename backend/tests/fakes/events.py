from __future__ import annotations

from src.domain.common.events import DomainEvent, EventBus


class InMemoryEventBus(EventBus):
    def __init__(self):
        self.published: list[DomainEvent] = []

    async def publish(self, event: DomainEvent) -> None:
        self.published.append(event)
