"""In-app notification center routes with read/unread state & filtering."""

from fastapi import APIRouter, Query, Request

from app.core.exceptions import AppError
from app.schemas.notification import (
    NotificationListResponse,
    NotificationRecord,
    UnreadCountResponse,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=NotificationListResponse)
def list_notifications(
    request: Request,
    unread_only: bool = Query(default=False),
    notification_type: str | None = Query(default=None),
    monitor_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> NotificationListResponse:
    """List persisted in-app notifications newest-first."""
    repo = request.app.state.notification_repo
    items = repo.list_notifications(
        unread_only=unread_only,
        notification_type=notification_type,
        monitor_id=monitor_id,
        limit=limit,
    )
    unread = repo.unread_count()
    return NotificationListResponse(items=items, total=len(items), unread_count=unread)


@router.get("/unread-count", response_model=UnreadCountResponse)
def get_unread_count(request: Request) -> UnreadCountResponse:
    """Return actual unread notification count."""
    return UnreadCountResponse(unread_count=request.app.state.notification_repo.unread_count())


@router.post("/{notification_id}/read", response_model=NotificationRecord)
def mark_notification_read(notification_id: str, request: Request) -> NotificationRecord:
    """Mark a single notification as read."""
    updated = request.app.state.notification_repo.mark_read(notification_id)
    if updated is None:
        raise AppError(
            code="NOTIFICATION_NOT_FOUND",
            message=f"Notification '{notification_id}' was not found.",
            status_code=404,
        )
    return updated


@router.post("/read-all", response_model=UnreadCountResponse)
def mark_all_notifications_read(request: Request) -> UnreadCountResponse:
    """Mark all unread notifications as read."""
    request.app.state.notification_repo.mark_all_read()
    return UnreadCountResponse(unread_count=0)
