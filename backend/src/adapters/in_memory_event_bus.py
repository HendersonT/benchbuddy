from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any, Callable, Coroutine, Type

from src.domain.common.events import DomainEvent, EventBus

logger = logging.getLogger(__name__)

Handler = Callable[[Any], Coroutine[Any, Any, None]]


class InMemoryEventBus(EventBus):
    """Synchronous in-process event bus with typed subscriptions.

    Handlers are awaited in registration order immediately inside ``publish``.
    This keeps the semantics simple: by the time ``await bus.publish(event)``
    returns, all handlers have run (or raised).  Tests can therefore assert on
    side-effects (e.g. notifications written to DB) right after the HTTP call
    that triggers the event.

    Handler exceptions are caught and logged so that a misbehaving handler
    never breaks the primary operation that published the event.
    """

    def __init__(self) -> None:
        self._handlers: dict[type, list[Handler]] = defaultdict(list)

    def subscribe(self, event_type: Type[DomainEvent], handler: Handler) -> None:
        """Register *handler* to be called whenever *event_type* is published.

        The same handler may be registered multiple times (though that would
        be unusual); it will be called once per registration.
        """
        self._handlers[event_type].append(handler)

    async def publish(self, event: DomainEvent) -> None:
        handlers = self._handlers.get(type(event), [])
        for handler in handlers:
            try:
                await handler(event)
            except Exception:
                logger.exception(
                    "Event handler %r raised for event %r",
                    handler,
                    event,
                )
