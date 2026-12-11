"""Origin allowlist enforcement for authorized demonstration websites."""

from app.core.exceptions import AppError
from app.schemas.recording import RecordingCreateRequest
from app.utils.urls import normalize_origin


def validate_authorized_recording_origins(
    payload: RecordingCreateRequest,
    allowed_origins: list[str],
) -> None:
    """Ensure recording origin, start_url, and every event URL belong to allowed demo origins."""
    normalized_allowed = {normalize_origin(origin) for origin in allowed_origins}

    try:
        rec_origin = normalize_origin(payload.authorized_origin)
        start_origin = normalize_origin(payload.start_url)
    except ValueError as exc:
        raise AppError(
            code="INVALID_ORIGIN",
            message=str(exc),
            status_code=422,
        ) from exc

    if rec_origin not in normalized_allowed or start_origin not in normalized_allowed:
        raise AppError(
            code="UNAUTHORIZED_ORIGIN",
            message="Recording origin is not in the authorized demonstration website allowlist.",
            status_code=403,
            details={"authorized_origin": rec_origin, "start_origin": start_origin},
        )

    for event in payload.events:
        try:
            event_origin = normalize_origin(event.page_url)
        except ValueError as exc:
            raise AppError(
                code="INVALID_EVENT_URL",
                message=f"Event '{event.id}' has an invalid page_url.",
                status_code=422,
            ) from exc
        if event_origin not in normalized_allowed:
            raise AppError(
                code="UNAUTHORIZED_ORIGIN",
                message=f"Event '{event.id}' references an unauthorized origin.",
                status_code=403,
                details={"event_id": event.id, "event_origin": event_origin},
            )


class RequestOriginMiddleware:
    """ASGI middleware rejecting browser state-changing requests from untrusted origins."""

    def __init__(
        self,
        app,  # type: ignore[no-untyped-def]
        *,
        allowed_origins: list[str],
        allow_origin_regex: str | None = None,
    ) -> None:
        import re

        self.app = app
        self.allowed_origins: set[str] = set()
        for origin in allowed_origins:
            try:
                self.allowed_origins.add(normalize_origin(origin))
            except Exception:
                self.allowed_origins.add(origin.rstrip("/"))
        self.origin_regex = re.compile(allow_origin_regex) if allow_origin_regex else None

    def _is_allowed(self, raw: str) -> bool:
        cleaned = raw.strip().rstrip("/")
        if cleaned in self.allowed_origins:
            return True
        if self.origin_regex is not None and self.origin_regex.match(cleaned):
            return True
        try:
            if normalize_origin(cleaned) in self.allowed_origins:
                return True
        except Exception:
            pass
        return False

    async def __call__(self, scope, receive, send) -> None:  # type: ignore[no-untyped-def]
        if scope["type"] == "http" and scope.get("method") in {"POST", "PUT", "PATCH", "DELETE"}:
            headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
            candidate = headers.get("origin") or headers.get("referer")
            if candidate and not self._is_allowed(candidate):
                from starlette.responses import JSONResponse

                resp = JSONResponse(
                    status_code=403,
                    content={
                        "error": {
                            "code": "UNAUTHORIZED_REQUEST_ORIGIN",
                            "message": f"State-changing request from origin '{candidate}' is rejected.",
                        }
                    },
                )
                await resp(scope, receive, send)
                return
        await self.app(scope, receive, send)
