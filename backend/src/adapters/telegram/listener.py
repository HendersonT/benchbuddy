"""Long-poll listener that processes /start commands to bind a chat ID.

Run as a background task started in main.py's lifespan when
TELEGRAM_BOT_TOKEN is configured. Stays alive across the FastAPI app
lifetime and is cancelled at shutdown.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.telegram import PostgresTelegramBindingRepository
from src.adapters.telegram.transport import HttpTelegramTransport
from src.domain.telegram.errors import (
    TelegramBindingAlreadyUsedError,
    TelegramBindingExpiredError,
    TelegramBindingNotFoundError,
)
from src.domain.telegram.service import TelegramService

logger = logging.getLogger(__name__)


class StartRateLimiter:
    """Sliding-window rate limit: *max_attempts* per *window_seconds* per key.

    Designed for per-chat-id limiting of /start attempts. Thread-safe for
    asyncio (single-threaded); no locks needed.
    """

    def __init__(self, max_attempts: int = 5, window_seconds: float = 60.0) -> None:
        self._max = max_attempts
        self._window = window_seconds
        self._attempts: dict[int, list[float]] = {}

    def allow(self, key: int) -> bool:
        """Return True and record the attempt if within limits, False otherwise."""
        now = time.monotonic()
        bucket = self._attempts.setdefault(key, [])
        cutoff = now - self._window
        # Drop timestamps outside the sliding window
        bucket[:] = [t for t in bucket if t > cutoff]
        if len(bucket) >= self._max:
            return False
        bucket.append(now)
        return True


# Module-level singleton: one limiter per process, shared across all updates.
_start_limiter = StartRateLimiter(max_attempts=5, window_seconds=60.0)


def _extract_start_payload(message: dict[str, Any]) -> str | None:
    """Pull the bind code out of a Telegram message text.

    Telegram converts a deeplink like https://t.me/<bot>?start=<code> into
    a message body of `/start <code>`. We accept either that or a bare
    code message for users who paste the code without the slash command.
    """
    text = (message.get("text") or "").strip()
    if not text:
        return None
    if text.startswith("/start"):
        # `/start` or `/start <payload>` or `/start@botname <payload>`
        parts = text.split(maxsplit=1)
        return parts[1].strip() if len(parts) == 2 else None
    # Fallback: a bare code is also acceptable
    if " " not in text and 16 <= len(text) <= 64:
        return text
    return None


async def run_telegram_listener(
    engine: AsyncEngine,
    transport: HttpTelegramTransport,
) -> None:
    if not transport.is_configured:
        logger.info("Telegram listener not started: TELEGRAM_BOT_TOKEN unset")
        return

    repo = PostgresTelegramBindingRepository(engine)
    service = TelegramService(repo, transport)
    offset: int | None = None
    logger.info("Telegram listener starting")

    while True:
        try:
            updates = await transport.get_updates(offset=offset, timeout=25)
        except asyncio.CancelledError:
            logger.info("Telegram listener cancelled")
            raise
        except Exception:
            logger.exception("Telegram listener loop error; retrying in 5s")
            await asyncio.sleep(5)
            continue

        for update in updates:
            offset = max(offset or 0, update["update_id"] + 1)
            message = update.get("message") or update.get("edited_message")
            if not message:
                continue
            chat = message.get("chat") or {}
            chat_id = chat.get("id")
            if chat_id is None:
                continue
            # Bind only against direct messages. A `/start <code>` in a
            # group/supergroup would otherwise route every group member's
            # messages to a single user's notification feed.
            if chat.get("type") != "private":
                continue
            chat_id_str = str(chat_id)

            payload = _extract_start_payload(message)
            if payload is None:
                # Unrelated message; ignore quietly.
                continue

            # Rate-limit /start attempts per chat_id to 5 per 60 s.
            if not _start_limiter.allow(chat_id):
                logger.warning(
                    "Telegram /start rate limit exceeded for chat %s; dropping", chat_id
                )
                await transport.send(
                    chat_id_str,
                    "Too many bind attempts. Please wait a minute and try again.",
                )
                continue

            try:
                user_id = await service.complete_binding(payload, chat_id_str)
                await transport.send(
                    chat_id_str,
                    "✓ Connected to BenchBuddy. You'll receive notifications here.",
                )
                logger.info("Telegram bound chat %s to user %s", chat_id_str, user_id)
            except TelegramBindingNotFoundError:
                await transport.send(
                    chat_id_str,
                    "That bind code isn't recognized. Generate a new one in "
                    "BenchBuddy → Notification Preferences.",
                )
            except TelegramBindingExpiredError:
                await transport.send(
                    chat_id_str,
                    "That bind code has expired. Generate a new one in "
                    "BenchBuddy → Notification Preferences.",
                )
            except TelegramBindingAlreadyUsedError:
                await transport.send(
                    chat_id_str,
                    "That bind code was already used. Generate a new one if "
                    "you need to reconnect.",
                )
            except Exception:
                logger.exception("Telegram bind failed for chat %s", chat_id_str)
                await transport.send(
                    chat_id_str,
                    "Something went wrong binding your account. Please try again.",
                )
