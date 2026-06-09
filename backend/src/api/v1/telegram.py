from __future__ import annotations

from fastapi import APIRouter, Depends

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    TelegramBindCodeResponse,
    TelegramStatusResponse,
)
from src.config import settings
from src.dependencies import get_telegram_service
from src.domain.telegram.service import TelegramService

router = APIRouter(prefix="/api/v1/notifications/telegram", tags=["telegram"])


def _bot_link() -> str | None:
    if not settings.telegram_bot_username:
        return None
    return f"https://t.me/{settings.telegram_bot_username}"


def _deeplink_for(code: str) -> str | None:
    if not settings.telegram_bot_username:
        return None
    return f"https://t.me/{settings.telegram_bot_username}?start={code}"


@router.get("/status", response_model=ApiResponse[TelegramStatusResponse])
async def status(
    current_user: AuthUser = Depends(get_current_user),
    service: TelegramService = Depends(get_telegram_service),
) -> ApiResponse[TelegramStatusResponse]:
    bound = await service.is_bound(current_user.id)
    return ApiResponse(
        data=TelegramStatusResponse(
            bound=bound,
            bot_username=settings.telegram_bot_username or None,
            bot_link=_bot_link(),
        )
    )


@router.post("/bind-code", response_model=ApiResponse[TelegramBindCodeResponse])
async def create_bind_code(
    current_user: AuthUser = Depends(require_writer),
    service: TelegramService = Depends(get_telegram_service),
) -> ApiResponse[TelegramBindCodeResponse]:
    binding = await service.create_bind_code(current_user.id)
    return ApiResponse(
        data=TelegramBindCodeResponse(
            code=binding.code,
            expires_at=binding.expires_at,
            deeplink=_deeplink_for(binding.code),
        )
    )


@router.post("/unbind", status_code=204)
async def unbind(
    current_user: AuthUser = Depends(require_writer),
    service: TelegramService = Depends(get_telegram_service),
) -> None:
    await service.unbind(current_user.id)
