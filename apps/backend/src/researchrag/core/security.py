"""Transport limits for small JSON APIs. Files use separate object storage."""

import logging
import time
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .config import Settings

logger = logging.getLogger("researchrag.requests")


class RequestGuard:
    def __init__(self, app: ASGIApp, settings: Settings):
        self.app = app
        self.settings = settings
        self.counts: dict[str, int] = {}
        self.window = 0

    def allowed(self, peer: str) -> bool:
        window = int(time.monotonic()) // 60
        if window != self.window:
            self.window = window
            self.counts.clear()
        if len(self.counts) >= 10000 and peer not in self.counts:
            return False
        self.counts[peer] = self.counts.get(peer, 0) + 1
        return self.counts[peer] <= self.settings.requests_per_minute

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = uuid4().hex

        started = False

        async def secured(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"
                headers["Cache-Control"] = "private, no-store"
                headers["X-Request-ID"] = request_id
                if scope["path"].startswith("/api/"):
                    headers["Content-Security-Policy"] = (
                        "default-src 'none'; frame-ancestors 'none'"
                    )
                    # Log only route templates and generated identifiers.
                    logger.info(
                        "request_id=%s route=%s status=%d",
                        request_id,
                        getattr(scope.get("route"), "path", "unmatched"),
                        message["status"],
                    )
            await send(message)

        async def reject(status: int, detail: str) -> None:
            extra = {"Retry-After": "60"} if status == 429 else {}
            await JSONResponse({"detail": detail}, status_code=status, headers=extra)(
                scope, receive, secured
            )

        peer = (scope.get("client") or ("unknown",))[0]
        if scope["path"] not in {"/health/live", "/health/ready"} and not self.allowed(
            peer
        ):
            await reject(429, "Too many requests")
            return
        headers = Headers(scope=scope)
        size = headers.get("content-length", "0")
        if not size.isdecimal() or len(size) > 18:
            await reject(400, "Invalid request length")
            return
        limit = self.settings.max_request_bytes
        if int(size) > limit:
            await reject(413, "Request too large")
            return
        body = bytearray()
        while True:
            part = await receive()
            if part["type"] == "http.disconnect":
                return
            chunk = part.get("body", b"")
            if len(body) + len(chunk) > limit:
                await reject(413, "Request too large")
                return
            body.extend(chunk)
            if not part.get("more_body", False):
                break
        delivered = False

        async def replay() -> Message:
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body)}

        try:
            await self.app(scope, replay, secured)
        except Exception as exc:  # noqa: BLE001 - sanitize at the ASGI boundary
            logger.error("request_id=%s failure=%s", request_id, type(exc).__name__)
            if started:
                raise RuntimeError("Response interrupted") from None
            await reject(500, "Internal server error")


def install_security(api: FastAPI, settings: Settings) -> None:
    api.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        allow_credentials=False,
    )
    api.add_middleware(RequestGuard, settings=settings)

    @api.exception_handler(RequestValidationError)
    async def invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Validation errors can contain full request values, even on unknown fields.
        return JSONResponse({"detail": "Invalid request"}, status_code=422)
