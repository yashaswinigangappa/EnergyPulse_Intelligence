"""Authentication, RBAC authorization decorators, and consistent JSON error handling."""
from __future__ import annotations

from functools import wraps
from typing import Any, Callable

from flask import Flask, current_app, g, jsonify, request
from werkzeug.exceptions import HTTPException

from backend.services.token_service import TokenError


def error_response(status_code: int, code: str, message: str, details: Any = None):
    """Build a uniform JSON error payload across all endpoints."""
    payload: dict[str, Any] = {
        "error": {
            "code": code,
            "message": message,
        }
    }
    if details is not None:
        payload["error"]["details"] = details
    return jsonify(payload), status_code


def extract_bearer_token() -> str | None:
    auth_header = request.headers.get("Authorization", "").strip()
    if not auth_header:
        return None
    parts = auth_header.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip()


def require_auth(fn: Callable):
    """Require a valid, non-expired, non-revoked bearer token."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = extract_bearer_token()
        if not token:
            return error_response(401, "UNAUTHORIZED", "Missing or invalid Authorization Bearer token.")
        token_service = current_app.extensions["token_service"]
        try:
            claims = token_service.verify_token(token)
        except TokenError as exc:
            return error_response(401, "INVALID_TOKEN", str(exc))
        g.current_user = claims
        g.current_token = token
        return fn(*args, **kwargs)

    return wrapper


def require_roles(*allowed_roles: str):
    """Enforce role-based access control after verifying authentication."""
    allowed = frozenset(allowed_roles)

    def decorator(fn: Callable):
        @wraps(fn)
        @require_auth
        def wrapper(*args, **kwargs):
            role = str(g.current_user.get("role", ""))
            if role not in allowed:
                return error_response(
                    403,
                    "FORBIDDEN",
                    f"Access denied. Required role: {', '.join(sorted(allowed))}.",
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def register_error_handlers(app: Flask) -> None:
    """Register global JSON error handlers for HTTP and unexpected exceptions."""
    @app.errorhandler(HTTPException)
    def handle_http_error(exc: HTTPException):
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            413: "PAYLOAD_TOO_LARGE",
            415: "UNSUPPORTED_MEDIA_TYPE",
            422: "VALIDATION_ERROR",
        }
        status = exc.code or 500
        return error_response(status, code_map.get(status, "HTTP_ERROR"), exc.description or "Request error.")

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc: Exception):
        app.logger.exception("Unhandled server exception: %s", exc)
        return error_response(500, "INTERNAL_SERVER_ERROR", "An unexpected internal error occurred.")
