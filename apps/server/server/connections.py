"""Official social connectors: YouTube (Google OAuth) and Instagram/Facebook
(Meta Graph API OAuth). Tokens are AES-256-GCM encrypted before storage and
never exposed through the API."""
from __future__ import annotations

import json
from datetime import timedelta
from urllib.parse import urlencode, quote

import httpx

from . import auth, config, crypto, db, security

YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
META_SCOPES = [
    "instagram_basic",
    "instagram_content_publish",
    "pages_show_list",
]
GRAPH = f"https://graph.facebook.com/{config.META_GRAPH_VERSION}"


class ConnectorError(Exception):
    """Friendly connector failure message (never includes tokens)."""


# ── Storage helpers ──────────────────────────────────────────────────────────

def upsert_connection(
    user_id: int,
    provider: str,
    *,
    external_id: str = "",
    display_name: str = "",
    account_type: str = "",
    status: str = "connected",
    tokens: dict | None = None,
    meta: dict | None = None,
) -> int:
    now = db.utcnow_iso()
    token_enc = crypto.encrypt_json(tokens) if tokens is not None else None
    meta_json = json.dumps(meta or {}, ensure_ascii=False)
    with db.db() as conn:
        row = conn.execute("SELECT id FROM connections WHERE user_id=? AND provider=?", (user_id, provider)).fetchone()
        if row:
            if token_enc is None:
                conn.execute(
                    "UPDATE connections SET external_id=?, display_name=?, account_type=?, status=?, meta_json=?, updated_at=? WHERE id=?",
                    (external_id, display_name, account_type, status, meta_json, now, row["id"]),
                )
            else:
                conn.execute(
                    "UPDATE connections SET external_id=?, display_name=?, account_type=?, status=?, token_enc=?, meta_json=?, updated_at=? WHERE id=?",
                    (external_id, display_name, account_type, status, token_enc, meta_json, now, row["id"]),
                )
            return int(row["id"])
        cur = conn.execute(
            "INSERT INTO connections (user_id, provider, external_id, display_name, account_type, status, token_enc, meta_json, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (user_id, provider, external_id, display_name, account_type, status, token_enc, meta_json, now, now),
        )
        return int(cur.lastrowid)


def list_connections(user_id: int) -> list[dict]:
    with db.db() as conn:
        rows = conn.execute(
            "SELECT id, provider, external_id, display_name, account_type, status, meta_json, created_at, updated_at "
            "FROM connections WHERE user_id=? ORDER BY id",
            (user_id,),
        ).fetchall()
    output = []
    for row in rows:
        try:
            meta = json.loads(row["meta_json"] or "{}")
        except ValueError:
            meta = {}
        safe_meta = {
            k: meta.get(k)
            for k in ("channel_url", "username", "ig_user_id", "page_name", "page_id", "token_expires_at", "reason")
            if k in meta
        }
        output.append(
            {
                "id": row["id"],
                "provider": row["provider"],
                "external_id": row["external_id"] or "",
                "display_name": row["display_name"] or "",
                "account_type": row["account_type"] or "",
                "status": row["status"],
                "meta": safe_meta,
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
        )
    return output


def get_connection_row(user_id: int, connection_id: int) -> dict | None:
    with db.db() as conn:
        row = conn.execute(
            "SELECT * FROM connections WHERE id=? AND user_id=?",
            (connection_id, user_id),
        ).fetchone()
    return dict(row) if row else None


def get_connection_row_by_provider(user_id: int, provider: str) -> dict | None:
    with db.db() as conn:
        row = conn.execute(
            "SELECT * FROM connections WHERE user_id=? AND provider=?",
            (user_id, provider),
        ).fetchone()
    return dict(row) if row else None


def connection_tokens(row: dict) -> dict:
    if not row.get("token_enc"):
        return {}
    try:
        tokens = crypto.decrypt_json(row["token_enc"])
    except crypto.CryptoError as exc:
        raise ConnectorError("Stored connection token could not be decrypted. Reconnect the account.") from exc
    return tokens if isinstance(tokens, dict) else {}


def connection_meta(row: dict) -> dict:
    try:
        return json.loads(row.get("meta_json") or "{}")
    except ValueError:
        return {}


def delete_connection(user_id: int, connection_id: int) -> bool:
    with db.db() as conn:
        cur = conn.execute("DELETE FROM connections WHERE id=? AND user_id=?", (connection_id, user_id))
        return cur.rowcount == 1


# ── Authorise URLs (PKCE S256 + hashed single-use state) ────────────────────

def start_youtube_connect(user_id: int) -> str:
    verifier, challenge = security.create_pkce_pair()
    redirect_uri = config.redirect_uri("youtube")
    state = auth.create_oauth_state(user_id, "youtube", verifier, redirect_uri)
    return auth.build_google_auth_url(
        redirect_uri=redirect_uri,
        state=state,
        code_challenge=challenge,
        scopes=YOUTUBE_SCOPES,
        extra={"access_type": "offline", "prompt": "consent"},
    )


def start_google_login() -> str:
    verifier, challenge = security.create_pkce_pair()
    redirect_uri = config.redirect_uri("google_login")
    state = auth.create_oauth_state(None, "google_login", verifier, redirect_uri)
    return auth.build_google_auth_url(
        redirect_uri=redirect_uri,
        state=state,
        code_challenge=challenge,
        scopes=auth.LOGIN_SCOPES,
        prompt="select_account",
    )


def start_meta_connect(user_id: int) -> str:
    verifier, challenge = security.create_pkce_pair()
    redirect_uri = config.redirect_uri("meta")
    state = auth.create_oauth_state(user_id, "meta", verifier, redirect_uri)
    params = {
        "client_id": config.meta_app_id(),
        "redirect_uri": redirect_uri,
        "state": state,
        "response_type": "code",
        "scope": ",".join(META_SCOPES),
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    return f"https://www.facebook.com/{config.META_GRAPH_VERSION}/dialog/oauth?{urlencode(params)}"


# ── Meta Graph API helpers ────────────────────────────────────────────────────

def _meta_get(path: str, params: dict) -> dict:
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.get(f"{GRAPH}{path}", params=params)
    except httpx.HTTPError as exc:
        raise ConnectorError("Could not reach the Meta Graph API.") from exc
    try:
        payload = resp.json()
    except ValueError as exc:
        raise ConnectorError("Meta returned an unreadable response.") from exc
    if resp.status_code != 200 or "error" in payload:
        err = payload.get("error") if isinstance(payload.get("error"), dict) else {}
        message = str(err.get("message") or "")[:160]
        raise ConnectorError("Meta rejected the request" + (f": {message}" if message else "."))
    return payload


def complete_meta_connect(user_id: int, code: str, code_verifier: str, redirect_uri: str) -> dict:
    """Exchange the code, verify a professional IG account linked to a Page."""
    token_payload = _meta_get(
        "/oauth/access_token",
        {
            "client_id": config.meta_app_id(),
            "redirect_uri": redirect_uri,
            "client_secret": config.meta_app_secret(),
            "code": code,
            "code_verifier": code_verifier,
        },
    )
    short_token = str(token_payload.get("access_token") or "")
    if not short_token:
        raise ConnectorError("Meta did not return an access token.")
    try:
        long_payload = _meta_get(
            "/oauth/access_token",
            {
                "grant_type": "fb_exchange_token",
                "client_id": config.meta_app_id(),
                "client_secret": config.meta_app_secret(),
                "fb_exchange_token": short_token,
            },
        )
        long_token = str(long_payload.get("access_token") or short_token)
    except ConnectorError:
        long_token = short_token

    accounts = _meta_get(
        "/me/accounts",
        {
            "fields": "id,name,access_token,instagram_business_account{id,username}",
            "access_token": long_token,
        },
    )
    pages = accounts.get("data") if isinstance(accounts.get("data"), list) else []
    page = next((p for p in pages if isinstance(p, dict) and p.get("instagram_business_account")), None)
    if not page:
        upsert_connection(
            user_id,
            "meta",
            external_id="",
            display_name="No linked Instagram account",
            account_type="NONE",
            status="needs_business",
            tokens=None,
            meta={"reason": "no_instagram_business_account"},
        )
        return {"status": "needs_business"}

    ig = page.get("instagram_business_account") or {}
    ig_id = str(ig.get("id") or "")
    page_token = str(page.get("access_token") or "")
    username = str(ig.get("username") or "")
    account_type = "UNKNOWN"
    if ig_id and page_token:
        try:
            ig_info = _meta_get(f"/{ig_id}", {"fields": "username,account_type,media_count", "access_token": page_token})
            username = str(ig_info.get("username") or username)
            account_type = str(ig_info.get("account_type") or "UNKNOWN").upper()
        except ConnectorError:
            account_type = "UNKNOWN"

    if account_type not in {"BUSINESS", "CREATOR", "MEDIA_CREATOR"}:
        # Personal / unknown account type → graceful copy-paste guidance.
        upsert_connection(
            user_id,
            "meta",
            external_id=ig_id,
            display_name=f"@{username}" if username else "Instagram account not eligible",
            account_type=account_type,
            status="needs_business",
            tokens=None,
            meta={"reason": "not_professional", "username": username},
        )
        return {"status": "needs_business"}

    expires_at = (db.utcnow() + timedelta(days=55)).isoformat(timespec="seconds")
    upsert_connection(
        user_id,
        "meta",
        external_id=ig_id,
        display_name=f"@{username}" if username else "Instagram business account",
        account_type=account_type,
        status="connected",
        tokens={"page_token": page_token, "user_token": long_token},
        meta={
            "ig_user_id": ig_id,
            "username": username,
            "page_id": str(page.get("id") or ""),
            "page_name": str(page.get("name") or ""),
            "token_expires_at": expires_at,
        },
    )
    return {"status": "connected"}


# ── YouTube channel lookup (used during connect callback) ─────────────────────

def complete_youtube_connect(user_id: int, code: str, code_verifier: str, redirect_uri: str) -> None:
    tokens = auth.google_exchange_code(code, code_verifier, redirect_uri)
    access_token = str(tokens.get("access_token") or "")
    refresh_token = str(tokens.get("refresh_token") or "")
    if not refresh_token:
        existing = get_connection_row_by_provider(user_id, "youtube")
        if existing:
            try:
                refresh_token = str(connection_tokens(existing).get("refresh_token") or "")
            except ConnectorError:
                refresh_token = ""
    if not refresh_token:
        raise ConnectorError("Google did not return a refresh token. Remove RePlace access from your Google account and reconnect.")

    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.get(
                "https://www.googleapis.com/youtube/v3/channels",
                params={"part": "snippet", "mine": "true"},
                headers={"Authorization": f"Bearer {access_token}"},
            )
    except httpx.HTTPError as exc:
        raise ConnectorError("Could not reach the YouTube Data API.") from exc
    if resp.status_code != 200:
        raise ConnectorError("YouTube channel could not be read. Enable YouTube Data API v3 and try again.")
    try:
        items = resp.json().get("items") or []
    except ValueError as exc:
        raise ConnectorError("YouTube returned an unreadable response.") from exc
    if not items:
        raise ConnectorError("No YouTube channel was found for this Google account.")

    channel = items[0]
    channel_id = str(channel.get("id") or "")
    snippet = channel.get("snippet") or {}
    title = str(snippet.get("title") or "YouTube channel")
    upsert_connection(
        user_id,
        "youtube",
        external_id=channel_id,
        display_name=title,
        account_type="channel",
        status="connected",
        tokens={"refresh_token": refresh_token},
        meta={"channel_url": f"https://www.youtube.com/channel/{channel_id}", "page_id": channel_id},
    )


def quote_error(message: str) -> str:
    return quote(message[:180], safe="")
