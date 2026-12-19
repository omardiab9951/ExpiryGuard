"""Stateless HMAC-signed session cookie auth for the single admin account."""
import base64
import hashlib
import hmac
import json
import os
import time

from fastapi import HTTPException, Request, Response

COOKIE_NAME = "expiryguard_session"
SESSION_TTL_SECONDS = 12 * 3600


def get_admin_username() -> str:
    return os.getenv("ADMIN_USERNAME", "admin").strip() or "admin"


def get_admin_password() -> str:
    return os.getenv("ADMIN_PASSWORD", "admin123")


def _get_secret_key() -> bytes:
    seed = f"expiryguard-session:{get_admin_username()}:{get_admin_password()}".encode("utf-8")
    return hashlib.sha256(seed).digest()


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode((text + padding).encode("ascii"))


def verify_admin_credentials(username: str, password: str) -> bool:
    expected_user = get_admin_username()
    expected_pass = get_admin_password()
    user_ok = hmac.compare_digest(username.strip().encode("utf-8"), expected_user.encode("utf-8"))
    pass_ok = hmac.compare_digest(password.encode("utf-8"), expected_pass.encode("utf-8"))
    return user_ok and pass_ok


def create_session_token(username: str) -> str:
    payload = {
        "sub": username,
        "role": "admin",
        "exp": int(time.time()) + SESSION_TTL_SECONDS,
    }
    payload_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    payload_b64 = _b64encode(payload_bytes)
    sig = hmac.new(_get_secret_key(), payload_b64.encode("ascii"), hashlib.sha256).digest()
    return f"{payload_b64}.{_b64encode(sig)}"


def verify_session_token(token: str | None) -> str | None:
    if not token or token.count(".") != 1:
        return None
    payload_b64, sig_b64 = token.split(".", 1)
    if not payload_b64 or not sig_b64:
        return None
    try:
        provided_sig = _b64decode(sig_b64)
        expected_sig = hmac.new(_get_secret_key(), payload_b64.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(provided_sig, expected_sig):
            return None
        payload = json.loads(_b64decode(payload_b64).decode("utf-8"))
    except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError):
        return None

    sub = payload.get("sub")
    role = payload.get("role")
    exp = payload.get("exp")
    if not isinstance(sub, str) or role != "admin" or not isinstance(exp, (int, float)):
        return None
    if exp <= time.time():
        return None
    if not hmac.compare_digest(sub.encode("utf-8"), get_admin_username().encode("utf-8")):
        return None
    return sub


def get_current_admin(request: Request) -> str | None:
    return verify_session_token(request.cookies.get(COOKIE_NAME))


def require_admin(request: Request) -> str:
    admin = get_current_admin(request)
    if not admin:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    return admin


def set_session_cookie(response: Response, username: str) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=create_session_token(username),
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=COOKIE_NAME,
        httponly=True,
        samesite="lax",
        path="/",
    )
