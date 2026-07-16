"""
Elseware Prompt Studio - Security Middleware
Rate limiting, security headers, request ID, and logging.
"""

import logging
import uuid

from fastapi import FastAPI, Request, Response
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from starlette.middleware.base import BaseHTTPMiddleware

from .config import settings

logger = logging.getLogger(__name__)

# Rate limiter instance (uses client IP as key)
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[settings.RATE_LIMIT_DEFAULT],
    storage_uri=settings.REDIS_URL,
)


def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> Response:
    """Custom handler for rate limit exceeded errors."""
    return Response(
        content='{"detail":"Rate limit exceeded. Please try again later."}',
        status_code=429,
        media_type="application/json",
        headers={"Retry-After": str(exc.detail)},
    )


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Add security headers to all responses.
    Defense-in-depth against XSS, clickjacking, MIME sniffing.
    """

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        # Prevent MIME type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"

        # Prevent clickjacking
        response.headers["X-Frame-Options"] = "DENY"

        # XSS protection (legacy browsers)
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # HSTS - enforce HTTPS (only when SSL is enabled)
        if settings.SSL_ENABLED:
            response.headers["Strict-Transport-Security"] = (
                f"max-age={settings.HSTS_MAX_AGE}; includeSubDomains"
            )

        # Content Security Policy
        response.headers["Content-Security-Policy"] = settings.CSP_POLICY

        # Referrer policy
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # Permissions policy - disable unnecessary browser features
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), payment=()"
        )

        return response


class RequestIDMiddleware(BaseHTTPMiddleware):
    """
    Add unique request ID to each request for tracing.
    Uses incoming X-Request-ID if present, generates new one otherwise.
    """

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.state.request_id = request_id

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id

        return response


class HTTPSRedirectMiddleware(BaseHTTPMiddleware):
    """Redirect HTTP requests to HTTPS when SSL is enabled."""

    async def dispatch(self, request: Request, call_next):
        if (
            settings.SSL_ENABLED
            and request.headers.get("X-Forwarded-Proto", "http") == "http"
        ):
            url = request.url.replace(scheme="https")
            return Response(
                status_code=301,
                headers={"Location": str(url)},
            )
        return await call_next(request)


def setup_middleware(app: FastAPI) -> None:
    """Configure all middleware in the correct order."""

    # 1. Request ID (outermost - tracks everything)
    app.add_middleware(RequestIDMiddleware)

    # 2. HTTPS redirect (before other processing)
    app.add_middleware(HTTPSRedirectMiddleware)

    # 3. Security headers (innermost before response)
    app.add_middleware(SecurityHeadersMiddleware)

    # 4. Rate limiting (via slowapi)
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

    logger.info("Security middleware configured")
