"""Pure-stdlib RFC-7519 HS256 JWT service with server-side token revocation."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from typing import Any


class TokenError(Exception):
    """Raised when a bearer token is missing, malformed, expired, or revoked."""


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


class TokenService:
    """Signs, verifies, and revokes HS256 JWT tokens without native C/Rust dependencies."""

    def __init__(self, secret_key: str, exp_minutes: int = 480) -> None:
        if not secret_key or len(secret_key) < 16:
            raise ValueError("JWT secret key must be at least 16 characters.")
        self._secret = secret_key.encode("utf-8")
        self._exp_seconds = exp_minutes * 60
        self._revoked: dict[str, int] = {}
        self._lock = threading.Lock()

    def issue_token(self, user: dict[str, Any]) -> str:
        now = int(time.time())
        header = {"alg": "HS256", "typ": "JWT"}
        payload = {
            "sub": str(user["user_id"]),
            "email": user["email"],
            "name": user["name"],
            "role": user["role"],
            "jti": secrets.token_hex(16),
            "iat": now,
            "exp": now + self._exp_seconds,
        }
        h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
        p_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        signing_input = f"{h_b64}.{p_b64}".encode("ascii")
        sig = hmac.new(self._secret, signing_input, hashlib.sha256).digest()
        return f"{h_b64}.{p_b64}.{_b64url_encode(sig)}"

    def verify_token(self, token: str) -> dict[str, Any]:
        parts = token.split(".")
        if len(parts) != 3:
            raise TokenError("Malformed JWT structure.")
        h_b64, p_b64, s_b64 = parts

        signing_input = f"{h_b64}.{p_b64}".encode("ascii")
        expected_sig = hmac.new(self._secret, signing_input, hashlib.sha256).digest()
        try:
            actual_sig = _b64url_decode(s_b64)
            header = json.loads(_b64url_decode(h_b64).decode("utf-8"))
            payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
        except Exception as exc:
            raise TokenError("Invalid JWT encoding.") from exc

        if header.get("alg") != "HS256":
            raise TokenError("Unsupported JWT algorithm.")
        if not hmac.compare_digest(expected_sig, actual_sig):
            raise TokenError("Invalid token signature.")

        now = int(time.time())
        if int(payload.get("exp", 0)) <= now:
            raise TokenError("Token has expired.")

        jti = str(payload.get("jti", ""))
        if not jti:
            raise TokenError("Missing token identifier.")
        with self._lock:
            if jti in self._revoked:
                raise TokenError("Token has been revoked.")

        return payload

    def revoke_token(self, token: str) -> None:
        payload = self.verify_token(token)
        now = int(time.time())
        with self._lock:
            # Prune expired revocations before adding
            self._revoked = {k: exp for k, exp in self._revoked.items() if exp > now}
            self._revoked[str(payload["jti"])] = int(payload["exp"])
