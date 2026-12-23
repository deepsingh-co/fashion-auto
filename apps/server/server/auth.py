"""Authentication & session security.

- Google OAuth 2.0 Authorization Code + PKCE (S256)
- Single-use SHA-256-hashed OAuth state with a 10-minute TTL
- HttpOnly SameSite=Lax server-side sessions
- Per-session CSRF token + Origin check on every mutating request
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException, Request, Response

from . import config, crypto, db, security

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
LOGIN_SCOPES = ["openid", "email", "profile"]


class OAuthStateError(Exception):
    """Invalid, expired or replayed OAuth state."""


class GoogleAuthError(Exception):
    """Google OAuth failure (friendly message, never contains secrets)."""


@dataclass
class AuthContext:
    user: dict
    session_token_hash: str
    csrf_token: str


# ── OAuth state (single-use, hashed at rest, 10 min TTL) ────────────────────

def create_oauth_state(user_id: int | None, provider: str, code_verifier: str, redirect_uri: str) -> str:
    state = secrets.token_urlsafe(32)
    now = db.utcnow()
    expires = now + timedelta(minutes=config.OAUTH_STATE_TTL_MINUTES)
    with db.db() as conn:
        conn.execute(
            "DELETE FROM oauth_states WHERE expires_at < ?",
            (now.isoformat(timespec="seconds"),),
        )
        conn.execute(
            "INSERT INTO oauth_states (state_hash, user_id, provider, code_verifier_enc, redirect_uri, created_at, expires_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (
                security.sha256_hex(state),
                user_id,
                provider,
                crypto.encrypt_text(code_verifier),
                redirect_uri,
                now.isoformat(timespec="seconds"),
                expires.isoformat(timespec="seconds"),
            ),
        )
    return state


def consume_oauth_state(state: str, provider: str) -> dict:
    """Validate and burn a state token. Any replay or expiry raises."""
    if not state or not isinstance(state, str) or len(state) > 200:
        raise OAuthStateError("OAuth state is missing or invalid.")
    state_hash = security.sha256_hex(state)
    with db.db() as conn:
        row = conn.execute("SELECT * FROM oauth_states WHERE state_hash=?", (state_hash,)).fetchone()
    if not row:
        raise OAuthStateError("OAuth state is unknown, expired or already used.")
    if not security.constant_time_equals(row["state_hash"], state_hash):
        raise OAuthStateError("OAuth state verification failed.")

    # Burn the state immediately — single use, even if later checks fail.
    with db.db() as conn:
        cur = conn.execute("DELETE FROM oauth_states WHERE state_hash=?", (state_hash,))
    if cur.rowcount != 1:
        raise OAuthStateError("OAuth state was already used.")

    if row["provider"] != provider:
        raise OAuthStateError("OAuth state does not belong to this provider.")
    try:
        expires_at = datetime.fromisoformat(row["expires_at"])
    except ValueError as exc:
        raise OAuthStateError("OAuth state is corrupted.") from exc
    if expires_at <= db.utcnow():
        raise OAuthStateError("OAuth state expired. Please try again.")
    try:
        verifier = crypto.decrypt_text(row["code_verifier_enc"])
    except crypto.CryptoError as exc:
        raise OAuthStateError("OAuth state could not be decrypted.") from exc
    return {
        "user_id": row["user_id"],
        "provider": row["provider"],
        "code_verifier": verifier,
        "redirect_uri": row["redirect_uri"],
    }


# ── Sessions ────────────────────────────────────────────────────────────────

def create_session(conn, user_id: int) -> tuple[str, str]:
    """Insert a server-side session. Returns (raw_cookie_token, csrf_token)."""
    token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(24)
    now = db.utcnow()
    expires = now + timedelta(hours=config.SESSION_TTL_HOURS)
    conn.execute("DELETE FROM sessions WHERE expires_at < ?", (now.isoformat(timespec="seconds"),))
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, csrf_token, created_at, expires_at) VALUES (?,?,?,?,?)",
        (
            security.sha256_hex(token),
            user_id,
            csrf_token,
            now.isoformat(timespec="seconds"),
            expires.isoformat(timespec="seconds"),
        ),
    )
    return token, csrf_token


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=config.SESSION_COOKIE,
        value=token,
        max_age=config.SESSION_TTL_HOURS * 3600,
        httponly=True,
        samesite="lax",
        secure=config.cookie_secure(),
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=config.SESSION_COOKIE, path="/", httponly=True, samesite="lax")


def resolve_session(request: Request) -> AuthContext | None:
    token = request.cookies.get(config.SESSION_COOKIE)
    if not token or len(token) > 200:
        return None
    token_hash = security.sha256_hex(token)
    with db.db() as conn:
        row = conn.execute(
            "SELECT s.token_hash, s.csrf_token, s.expires_at, u.id AS user_id, u.email, u.name, u.picture "
            "FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash=?",
            (token_hash,),
        ).fetchone()
        if not row:
            return None
        try:
            expired = datetime.fromisoformat(row["expires_at"]) <= db.utcnow()
        except ValueError:
            expired = True
        if expired:
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash,))
            return None
    user = {
        "id": row["user_id"],
        "email": row["email"],
        "name": row["name"] or "",
        "picture": row["picture"] or "",
    }
    return AuthContext(user=user, session_token_hash=row["token_hash"], csrf_token=row["csrf_token"])


def require_user(request: Request) -> AuthContext:
    ctx = resolve_session(request)
    if not ctx:
        raise HTTPException(status_code=401, detail="Sign in with Google to continue.")
    return ctx


def require_writer(request: Request, ctx: AuthContext) -> AuthContext:
    """Origin check + per-session X-CSRF-Token requirement for mutations."""
    origin = request.headers.get("origin")
    if not security.origin_is_allowed(origin):
        raise HTTPException(status_code=403, detail="Origin check failed for this request.")
    fetch_site = (request.headers.get("sec-fetch-site") or "").lower()
    if fetch_site and fetch_site not in {"same-origin", "none"}:
        raise HTTPException(status_code=403, detail="Cross-site request blocked.")
    csrf = request.headers.get("x-csrf-token") or ""
    if not csrf or not security.constant_time_equals(csrf, ctx.csrf_token):
        raise HTTPException(status_code=403, detail="Invalid or missing CSRF token.")
    return ctx


# ── Google OAuth helpers ────────────────────────────────────────────────────

def build_google_auth_url(
    *,
    redirect_uri: str,
    state: str,
    code_challenge: str,
    scopes: list[str],
    extra: dict | None = None,
    prompt: str | None = None,
) -> str:
    params = {
        "client_id": config.google_client_id(),
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(scopes),
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "include_granted_scopes": "true",
    }
    if prompt:
        params["prompt"] = prompt
    if extra:
        params.update(extra)
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def google_exchange_code(code: str, code_verifier: str, redirect_uri: str) -> dict:
    data = {
        "code": code,
        "client_id": config.google_client_id(),
        "client_secret": config.google_client_secret(),
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
        "code_verifier": code_verifier,
    }
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(GOOGLE_TOKEN_URL, data=data)
    except httpx.HTTPError as exc:
        raise GoogleAuthError("Could not reach Google to finish sign-in.") from exc
    if resp.status_code != 200:
        raise GoogleAuthError("Google rejected the sign-in. Please try again.")
    payload = resp.json()
    if not payload.get("access_token"):
        raise GoogleAuthError("Google did not return an access token.")
    return payload


def google_userinfo(access_token: str) -> dict:
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.get(GOOGLE_USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"})
    except httpx.HTTPError as exc:
        raise GoogleAuthError("Could not reach Google to read your profile.") from exc
    if resp.status_code != 200:
        raise GoogleAuthError("Google profile could not be read. Please try again.")
    info = resp.json()
    if not info.get("sub") or not info.get("email"):
        raise GoogleAuthError("Google did not return an email address.")
    return info


def upsert_google_user(conn, info: dict) -> int:
    sub = str(info.get("sub") or "")[:255]
    email = str(info.get("email") or "").strip()[:320]
    if not sub or not email:
        raise GoogleAuthError("Google did not return an email address.")
    name = str(info.get("name") or email.split("@")[0])[:120]
    picture = str(info.get("picture") or "")[:500]
    row = conn.execute("SELECT id FROM users WHERE google_sub=?", (sub,)).fetchone()
    if row:
        conn.execute("UPDATE users SET email=?, name=?, picture=? WHERE id=?", (email, name, picture, row["id"]))
        return int(row["id"])
    cur = conn.execute(
        "INSERT INTO users (google_sub, email, name, picture, created_at) VALUES (?,?,?,?,?)",
        (sub, email, name, picture, db.utcnow_iso()),
    )
    return int(cur.lastrowid)


def delete_session(token_hash: str) -> None:
    with db.db() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash,))


# Hide the unused import warning for Response typing users.
__all__ = [
    "AuthContext",
    "GoogleAuthError",
    "OAuthStateError",
    "build_google_auth_url",
    "clear_session_cookie",
    "consume_oauth_state",
    "create_oauth_state",
    "create_session",
    "delete_session",
    "google_exchange_code",
    "google_userinfo",
    "require_user",
    "require_writer",
    "resolve_session",
    "set_session_cookie",
    "upsert_google_user",
]
