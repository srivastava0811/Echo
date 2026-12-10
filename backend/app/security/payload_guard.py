"""Pure ASGI middleware enforcing maximum request body size without consuming streams."""

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.exceptions import build_error_payload


class _PayloadTooLargeError(Exception):
    """Internal signal raised when streamed request bytes exceed max_bytes."""


class PayloadSizeLimitMiddleware:
    """Rejects oversized payloads with HTTP 413 before JSON parsing."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method") not in ("POST", "PUT", "PATCH"):
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        raw_content_length = headers.get(b"content-length")
        if raw_content_length is not None:
            try:
                if int(raw_content_length.decode("latin-1")) > self.max_bytes:
                    response = JSONResponse(
                        status_code=413,
                        content=build_error_payload(
                            "PAYLOAD_TOO_LARGE",
                            f"Request body exceeds maximum allowed size of {self.max_bytes} bytes.",
                        ),
                    )
                    await response(scope, receive, send)
                    return
            except ValueError:
                response = JSONResponse(
                    status_code=400,
                    content=build_error_payload(
                        "INVALID_CONTENT_LENGTH",
                        "Invalid Content-Length header.",
                    ),
                )
                await response(scope, receive, send)
                return

        bytes_received = 0
        response_started = False

        async def guarded_receive() -> Message:
            nonlocal bytes_received
            message = await receive()
            if message["type"] == "http.request":
                chunk = message.get("body", b"")
                bytes_received += len(chunk)
                if bytes_received > self.max_bytes:
                    raise _PayloadTooLargeError()
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, guarded_receive, tracked_send)
        except _PayloadTooLargeError:
            if not response_started:
                response = JSONResponse(
                    status_code=413,
                    content=build_error_payload(
                        "PAYLOAD_TOO_LARGE",
                        f"Request body exceeds maximum allowed size of {self.max_bytes} bytes.",
                    ),
                )
                await response(scope, receive, send)
