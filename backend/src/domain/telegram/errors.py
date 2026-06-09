from __future__ import annotations


class TelegramBindingNotFoundError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"Telegram binding not found for code: {code}")


class TelegramBindingExpiredError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"Telegram binding expired: {code}")


class TelegramBindingAlreadyUsedError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"Telegram binding already used: {code}")
