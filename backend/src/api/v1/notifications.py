from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.auth import AuthUser, get_current_user, require_role, require_writer
from src.api.schemas import (
    ApiResponse,
    Meta,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    NotificationResponse,
    NotificationTestCreate,
)
from src.dependencies import get_notification_service
from src.domain.notifications.errors import NotificationNotFoundError
from src.domain.notifications.services import NotificationService

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])


def _serialize(notification) -> NotificationResponse:
    return NotificationResponse(
        id=notification.id,
        user_id=notification.user_id,
        type=notification.type,
        title=notification.title,
        message=notification.message,
        channel=notification.channel,
        related_entity_type=notification.related_entity_type,
        related_entity_id=notification.related_entity_id,
        sent_at=notification.sent_at,
        read_at=notification.read_at,
        is_read=notification.is_read,
        created_at=notification.created_at,
    )


def _serialize_prefs(prefs) -> NotificationPreferenceResponse:
    def _fmt_time(t):
        return t.strftime("%H:%M") if t else None

    return NotificationPreferenceResponse(
        user_id=prefs.user_id,
        preferences=prefs.preferences,
        quiet_hours_start=_fmt_time(prefs.quiet_hours_start),
        quiet_hours_end=_fmt_time(prefs.quiet_hours_end),
    )


# GET /api/v1/notifications
@router.get("", response_model=ApiResponse[list[NotificationResponse]])
async def list_notifications(
    unread_only: bool = Query(False),
    type: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    cursor: str | None = Query(None),
    current_user: AuthUser = Depends(get_current_user),
    service: NotificationService = Depends(get_notification_service),
):
    items, next_cursor = await service.list_notifications(
        user_id=current_user.id,
        unread_only=unread_only,
        notification_type=type,
        limit=limit,
        cursor=cursor,
    )
    return ApiResponse(
        data=[_serialize(n) for n in items],
        meta=Meta(has_more=next_cursor is not None, cursor=next_cursor),
    )


# GET /api/v1/notifications/unread-count
@router.get("/unread-count", response_model=ApiResponse[dict])
async def get_unread_count(
    current_user: AuthUser = Depends(get_current_user),
    service: NotificationService = Depends(get_notification_service),
):
    count = await service.get_unread_count(current_user.id)
    return ApiResponse(data={"count": count})


# GET /api/v1/notifications/preferences
@router.get("/preferences", response_model=ApiResponse[NotificationPreferenceResponse])
async def get_preferences(
    current_user: AuthUser = Depends(get_current_user),
    service: NotificationService = Depends(get_notification_service),
):
    prefs = await service.get_preferences(current_user.id)
    return ApiResponse(data=_serialize_prefs(prefs))


# PATCH /api/v1/notifications/preferences
@router.patch("/preferences", response_model=ApiResponse[NotificationPreferenceResponse])
async def update_preferences(
    body: NotificationPreferenceUpdate,
    current_user: AuthUser = Depends(require_writer),
    service: NotificationService = Depends(get_notification_service),
):
    prefs = await service.update_preferences(
        user_id=current_user.id,
        preferences=body.preferences,
        quiet_hours_start=body.quiet_hours_start,
        quiet_hours_end=body.quiet_hours_end,
    )
    return ApiResponse(data=_serialize_prefs(prefs))


# PATCH /api/v1/notifications/{notification_id}/read
@router.patch("/{notification_id}/read", response_model=ApiResponse[NotificationResponse])
async def mark_notification_read(
    notification_id: UUID,
    current_user: AuthUser = Depends(require_writer),
    service: NotificationService = Depends(get_notification_service),
):
    try:
        updated = await service.mark_read(notification_id, user_id=current_user.id)
    except NotificationNotFoundError:
        raise HTTPException(status_code=404, detail="Notification not found")
    return ApiResponse(data=_serialize(updated))


# POST /api/v1/notifications/mark-all-read
@router.post("/mark-all-read", response_model=ApiResponse[dict])
async def mark_all_read(
    current_user: AuthUser = Depends(require_writer),
    service: NotificationService = Depends(get_notification_service),
):
    count = await service.mark_all_read(current_user.id)
    return ApiResponse(data={"marked_read": count})


# POST /api/v1/notifications/test  (admin only)
@router.post("/test", response_model=ApiResponse[NotificationResponse])
async def create_test_notification(
    body: NotificationTestCreate,
    current_user: AuthUser = Depends(require_role("admin")),
    service: NotificationService = Depends(get_notification_service),
):
    """Admin-only endpoint to create a test notification for the current user.
    Used for frontend development/smoke testing."""
    notification = await service.create_notification(
        user_id=current_user.id,
        type=body.type,
        title=body.title,
        message=body.message,
        related_entity_type=body.related_entity_type,
        related_entity_id=body.related_entity_id,
    )
    if notification is None:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Notification suppressed: your in_app preference for "
                f"type={body.type!r} is disabled. Enable it in the prefs page first."
            ),
        )
    return ApiResponse(data=_serialize(notification))
