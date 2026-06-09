from __future__ import annotations

import logging
from typing import Any

import httpx

from src.domain.telegram.ports import TelegramTransport

logger = logging.getLogger(__name__)


class HttpTelegramTransport(TelegramTransport):
    """Sends messages via the Telegram Bot HTTP API."""

    BASE_URL = "https://api.telegram.org"

    def __init__(self, bot_token: str) -> None:
        self._bot_token = bot_token

    @property
    def is_configured(self) -> bool:
        return bool(self._bot_token)

    async def send(self, chat_id: str, text: str) -> bool:
        if not self.is_configured:
            logger.debug("Telegram bot token not set; skipping send to %s", chat_id)
            return False
        url = f"{self.BASE_URL}/bot{self._bot_token}/sendMessage"
        payload = {"chat_id": chat_id, "text": text}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(url, json=payload)
            if resp.status_code != 200:
                logger.warning(
                    "Telegram send failed (%d) for chat %s: %s",
                    resp.status_code, chat_id, resp.text[:200],
                )
                return False
            return bool(resp.json().get("ok"))
        except httpx.HTTPError as exc:
            # Don't logger.exception — the traceback embeds the request URL,
            # which contains the bot token.
            logger.warning(
                "Telegram send HTTP error for chat %s: %s",
                chat_id, type(exc).__name__,
            )
            return False

    async def get_updates(
        self, offset: int | None = None, timeout: int = 25,
    ) -> list[dict[str, Any]]:
        """Long-poll for incoming Telegram updates.

        Returns a list of update dicts. Caller is responsible for tracking
        the next offset (highest update_id + 1) to avoid replaying messages.
        """
        if not self.is_configured:
            return []
        url = f"{self.BASE_URL}/bot{self._bot_token}/getUpdates"
        params: dict[str, Any] = {"timeout": timeout}
        if offset is not None:
            params["offset"] = offset
        try:
            # Allow a bit more than the long-poll timeout for HTTP overhead.
            async with httpx.AsyncClient(timeout=timeout + 10) as client:
                resp = await client.get(url, params=params)
            if resp.status_code != 200:
                logger.warning(
                    "Telegram getUpdates failed (%d): %s",
                    resp.status_code, resp.text[:200],
                )
                return []
            data = resp.json()
            if not data.get("ok"):
                return []
            return data.get("result", []) or []
        except httpx.HTTPError as exc:
            # Don't logger.exception — the traceback embeds the request URL,
            # which contains the bot token.
            logger.warning("Telegram getUpdates HTTP error: %s", type(exc).__name__)
            return []
