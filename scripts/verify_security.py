#!/usr/bin/env python3
"""RePlace security verification.

Run from anywhere:  python scripts/verify_security.py

Every check uses an isolated temporary data/ and videos/ directory plus a
TestClient, so your real database and API keys are never touched.
Exit code 0 means every check passed.
"""
from __future__ import annotations

import base64
import colorsys
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import traceback
import warnings
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
SERVER_DIR = ROOT / "apps" / "server"

# ── Isolated sandbox: must be configured BEFORE importing the server ────────
_TMP = Path(tempfile.mkdtemp(prefix="replace_verify_"))
os.environ["REPLACE_DATA_DIR"] = str(_TMP / "data")
os.environ["REPLACE_VIDEOS_DIR"] = str(_TMP / "videos")
os.environ["REPLACE_DISABLE_SCHEDULER"] = "1"
os.environ["APP_BASE_URL"] = "http://127.0.0.1:8000"
os.environ["COOKIE_SECURE"] = "0"
os.environ["PUBLIC_MEDIA_BASE_URL"] = ""
os.environ["GOOGLE_CLIENT_ID"] = "verify-client.apps.googleusercontent.com"
os.environ["GOOGLE_CLIENT_SECRET"] = "verify-google-secret"
os.environ["META_APP_ID"] = "100000000000001"
os.environ["META_APP_SECRET"] = "verify-meta-secret"

sys.path.insert(0, str(SERVER_DIR))
warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", message=".*httpx2.*")

from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from openpyxl import load_workbook  # noqa: E402
from starlette.responses import Response  # noqa: E402

from server import (  # noqa: E402
    auth,
    config,
    connections,
    crypto,
    db,
    gemini,
    projects,
    security,
    store,
    tracker,
)
from server.api import create_app  # noqa: E402

ORIGIN = {"Origin": "http://127.0.0.1:8000"}
_results: list[tuple[str, bool, str]] = []


# ── Tiny test harness ────────────────────────────────────────────────────────

def section(title: str) -> None:
    print(f"\n{title}")


def run(name: str, fn) -> None:
    try:
        detail = fn() or ""
        _results.append((name, True, str(detail)))
        print(f"  PASS  {name}" + (f"  [{detail}]" if detail else ""))
    except Exception as exc:  # noqa: BLE001
        _results.append((name, False, f"{type(exc).__name__}: {exc}"))
        print(f"  FAIL  {name}: {type(exc).__name__}: {exc}")
        if os.environ.get("REPLACE_VERIFY_TRACE") == "1":
            traceback.print_exc()


def expect_raises(exc_type, fn, contains: str | None = None) -> str:
    try:
        fn()
    except exc_type as exc:
        if contains and contains.lower() not in str(exc).lower():
            raise AssertionError(f"raised {exc_type.__name__} but message {str(exc)!r} lacks {contains!r}")
        return str(exc)
    raise AssertionError(f"expected {exc_type.__name__} but nothing was raised")


def _make_user(label: str = "verify") -> int:
    with db.db() as conn:
        cur = conn.execute(
            "INSERT INTO users (google_sub, email, name, picture, created_at) VALUES (?,?,?,?,?)",
            (f"{label}-sub-{os.urandom(5).hex()}", f"{label}@example.com", "Verify User", "", db.utcnow_iso()),
        )
        return int(cur.lastrowid)


# ── Static guardrails ────────────────────────────────────────────────────────

BANNED_WORDS = re.compile(r"\b(purple|indigo|violet|magenta|fuchsia|lavender|plum|orchid|amethyst)\b", re.IGNORECASE)
HEX_RE = re.compile(r"#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})(?![0-9a-fA-F])")


def _is_purple_hex(digits: str) -> bool:
    h = digits
    if len(h) in (3, 4):
        h = "".join(ch * 2 for ch in h[:3])
    elif len(h) == 8:
        h = h[:6]
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    hue, sat, val = colorsys.rgb_to_hsv(r, g, b)
    deg = hue * 360.0
    # 232°–326° covers indigo, violet, purple and magenta; neutral inks have low saturation.
    return 232.0 <= deg <= 326.0 and sat >= 0.12 and val >= 0.12


def _scan_files() -> list[Path]:
    files: list[Path] = []
    web = ROOT / "apps" / "web"
    for path in sorted(web.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".html", ".css", ".js", ".svg", ".json", ".txt"}:
            files.append(path)
    files.extend(sorted((ROOT / "skills").glob("*/config.json")))
    files.append(SERVER_DIR / "server" / "renderer.py")
    return files


def test_no_purple_tokens() -> str:
    # Self-test the detector so a broken scanner can never pass silently.
    assert _is_purple_hex("6D28D9") and _is_purple_hex("800080") and _is_purple_hex("7c3aed") and _is_purple_hex("4f46e5") and _is_purple_hex("6366f1")
    assert not _is_purple_hex("DC2626") and not _is_purple_hex("D97706") and not _is_purple_hex("FAF7F2") and not _is_purple_hex("18181B") and not _is_purple_hex("2563EB") and not _is_purple_hex("64748B")
    assert BANNED_WORDS.search("a purple gradient") and not BANNED_WORDS.search("crimson editorial")

    bad: list[str] = []
    files = _scan_files()
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(ROOT).as_posix()
        for lineno, line in enumerate(text.splitlines(), start=1):
            word = BANNED_WORDS.search(line)
            if word:
                bad.append(f"{rel}:{lineno} banned word '{word.group(1)}'")
            for match in HEX_RE.finditer(line):
                if _is_purple_hex(match.group(1)):
                    bad.append(f"{rel}:{lineno} purple-range color {match.group(0)}")
            if re.search(r"\bhsla?\(\s*(2[5-9]\d|3[01]\d|32[0-2])\b", line, re.IGNORECASE):
                bad.append(f"{rel}:{lineno} purple-range hsl()")
    assert not bad, "purple tokens found: " + "; ".join(bad[:12])
    return f"{len(files)} files clean"


def test_no_inline_code_in_markup() -> str:
    html = (ROOT / "apps" / "web" / "index.html").read_text(encoding="utf-8")
    assert "<style" not in html.lower()
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html, re.IGNORECASE), "inline <script> in index.html"
    assert not re.search(r"\son[a-z]+\s*=", html, re.IGNORECASE), "inline event handler in index.html"
    assert not re.search(r"style\s*=", html, re.IGNORECASE), "inline style attribute in index.html"
    assert "javascript:" not in html.lower()
    assert "<iframe" not in html.lower() and "srcdoc" not in html.lower()
    for path in sorted((ROOT / "apps" / "web").rglob("*.js")):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"\sstyle\s*=\s*[\"']", text), f"inline style attribute generated in {path.name}"
        assert not re.search(r"\son(?:click|error|load|submit|change|input|focus|mouseover)\s*=\s*[\"']", text), f"inline handler in {path.name}"
        assert "javascript:" not in text.lower(), f"javascript: URL in {path.name}"
    return "strict CSP compatible: scripts/styles come from files only"


def test_no_demo_routes() -> str:
    app = create_app()
    paths = [getattr(route, "path", "") for route in app.routes]
    bad = [p for p in paths if re.search(r"demo|fake|bypass|mock|seed|impersonat", p, re.IGNORECASE)]
    assert not bad, f"suspicious routes: {bad}"
    for disabled in ("/docs", "/redoc", "/openapi.json"):
        assert disabled not in paths, f"{disabled} should be disabled"
    src = (SERVER_DIR / "server" / "api.py").read_text(encoding="utf-8")
    assert "DEMO" not in src and "fake_login" not in src and "bypass" not in src.lower()
    return f"{len(paths)} routes, no demo/bypass endpoints"


TABLES = [
    "users", "sessions", "oauth_states", "secrets", "projects", "versions",
    "connections", "schedules", "publish_queue", "notifications",
]


def test_zero_demo_data() -> str:
    db.init_db()
    counts = {t: db.query_one(f"SELECT COUNT(*) AS n FROM {t}")["n"] for t in TABLES}
    assert all(v == 0 for v in counts.values()), f"fresh database is not empty: {counts}"
    return "fresh DB: all 10 tables start empty"


# ── Crypto at rest ───────────────────────────────────────────────────────────

def test_aes_gcm() -> str:
    key = crypto.ensure_master_key()
    assert isinstance(key, bytes) and len(key) == 32, "master key must be 256 bits"
    secret = "AIzaSyVERIFY-dummy-gemini-key-000111222"
    token = crypto.encrypt_text(secret)
    assert token.startswith("v1.") and secret not in token
    assert crypto.decrypt_text(token) == secret
    assert crypto.encrypt_text(secret) != token, "nonce must be random per encryption"

    raw = base64.urlsafe_b64decode(token.split(".", 1)[1])

    # Flip a bit in the GCM authentication tag -> must fail
    tag_tampered = bytearray(raw)
    tag_tampered[-1] ^= 0x01
    tampered = "v1." + base64.urlsafe_b64encode(bytes(tag_tampered)).decode("ascii")
    expect_raises(crypto.CryptoError, lambda: crypto.decrypt_text(tampered), "tampered")

    # Flip a bit in the nonce -> must fail
    nonce_tampered = bytearray(raw)
    nonce_tampered[0] ^= 0x80
    expect_raises(crypto.CryptoError, lambda: crypto.decrypt_text("v1." + base64.urlsafe_b64encode(bytes(nonce_tampered)).decode("ascii")))

    # Flip a bit in the ciphertext body -> must fail
    body_tampered = bytearray(raw)
    body_tampered[12] ^= 0x01
    expect_raises(crypto.CryptoError, lambda: crypto.decrypt_text("v1." + base64.urlsafe_b64encode(bytes(body_tampered)).decode("ascii")))

    # Valid ciphertext under a different key -> must fail
    other_key = AESGCM(os.urandom(32))
    foreign_nonce = os.urandom(12)
    foreign_blob = foreign_nonce + other_key.encrypt(foreign_nonce, secret.encode("utf-8"), b"replace:secret:v1")
    expect_raises(crypto.CryptoError, lambda: crypto.decrypt_text("v1." + base64.urlsafe_b64encode(foreign_blob).decode("ascii")))

    # Malformed inputs -> CryptoError, never a crash or plaintext
    expect_raises(crypto.CryptoError, lambda: crypto.decrypt_text("plain-text"))
    expect_raises(crypto.CryptoError, lambda: crypto.decrypt_text("v1.not-base64!!"))
    expect_raises(crypto.CryptoError, lambda: crypto.decrypt_text("v1." + base64.urlsafe_b64encode(b"short").decode("ascii")))
    expect_raises(crypto.CryptoError, lambda: crypto.decrypt_text(None))  # type: ignore[arg-type]
    return "round-trip ok; tag/nonce/ciphertext tamper, wrong key and garbage all rejected"


def test_master_key_hygiene() -> str:
    path = crypto.master_key_path()
    assert path.is_file(), "master key file was not created"
    assert path.resolve().is_relative_to(config.data_dir().resolve()), "key must live inside data/"
    assert crypto.key_file_permissions_ok(), "key permissions are too open"
    if os.name != "nt":
        assert (path.stat().st_mode & 0o077) == 0, "key file is group/world readable"
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for needed in ("data/", "videos/", ".env", ".venv/"):
        assert needed in ignore, f".gitignore missing {needed}"
    paths = [getattr(r, "path", "") for r in create_app().routes]
    assert not any(("master" in p.lower() or ".key" in p.lower()) for p in paths), "master key exposed by a route"
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "APP_BASE_URL" in env_example and "GOOGLE_CLIENT_ID" in env_example
    return f"data/.master.key ({'Windows 0600 creation' if os.name == 'nt' else 'POSIX mode ' + oct(path.stat().st_mode & 0o777)}), git-ignored, no route"


# ── OAuth / PKCE / state ─────────────────────────────────────────────────────

def test_pkce_and_scopes() -> str:
    verifier, challenge = security.create_pkce_pair()
    assert 43 <= len(verifier) <= 128
    expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    assert challenge == expected, "challenge must be BASE64URL(SHA256(verifier))"
    assert "=" not in challenge and "+" not in challenge and "/" not in challenge

    user_id = _make_user("pkce")
    state = auth.create_oauth_state(user_id, "google_login", verifier, config.redirect_uri("google_login"))
    url = auth.build_google_auth_url(
        redirect_uri=config.redirect_uri("google_login"),
        state=state,
        code_challenge=challenge,
        scopes=auth.LOGIN_SCOPES,
    )
    q = parse_qs(urlparse(url).query)
    assert q["code_challenge_method"] == ["S256"]
    assert q["code_challenge"] == [challenge]
    assert q["scope"] == ["openid email profile"]
    assert q["response_type"] == ["code"]
    assert auth.LOGIN_SCOPES == ["openid", "email", "profile"]
    assert set(connections.YOUTUBE_SCOPES) == {
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.readonly",
    }
    assert set(connections.META_SCOPES) == {"instagram_basic", "instagram_content_publish", "pages_show_list"}
    return "S256 challenge = BASE64URL(SHA256(verifier)); login, YouTube and Meta scopes exact"


def test_oauth_state_single_use() -> str:
    user_id = _make_user("state")
    verifier, _ = security.create_pkce_pair()
    redirect = "http://127.0.0.1:8000/api/connect/youtube/callback"
    state = auth.create_oauth_state(user_id, "youtube", verifier, redirect)
    state_hash = security.sha256_hex(state)

    rows = db.query_all("SELECT * FROM oauth_states")
    assert state not in repr(rows), "raw OAuth state must never be stored"
    row = db.query_one("SELECT * FROM oauth_states WHERE state_hash=?", (state_hash,))
    assert row is not None, "state hash row missing"
    assert row["code_verifier_enc"].startswith("v1.") and verifier not in row["code_verifier_enc"], "PKCE verifier must be encrypted at rest"

    info = auth.consume_oauth_state(state, "youtube")
    assert info["code_verifier"] == verifier and info["user_id"] == user_id and info["redirect_uri"] == redirect
    expect_raises(auth.OAuthStateError, lambda: auth.consume_oauth_state(state, "youtube"), "already used")
    assert db.query_one("SELECT 1 AS x FROM oauth_states WHERE state_hash=?", (state_hash,)) is None
    return "state stored as SHA-256 hash only; verifier encrypted; replay rejected"


def test_oauth_state_provider_and_expiry() -> str:
    user_id = _make_user("ttl")
    verifier, _ = security.create_pkce_pair()
    redirect = "http://127.0.0.1:8000/api/connect/meta/callback"

    state = auth.create_oauth_state(user_id, "meta", verifier, redirect)
    expect_raises(auth.OAuthStateError, lambda: auth.consume_oauth_state(state, "youtube"), "provider")
    # Burning happens before the provider check, so a mismatched attempt cannot be retried.
    expect_raises(auth.OAuthStateError, lambda: auth.consume_oauth_state(state, "meta"))

    expired = auth.create_oauth_state(user_id, "meta", verifier, redirect)
    db.execute(
        "UPDATE oauth_states SET expires_at=? WHERE state_hash=?",
        ("2000-01-01T00:00:00+00:00", security.sha256_hex(expired)),
    )
    expect_raises(auth.OAuthStateError, lambda: auth.consume_oauth_state(expired, "meta"), "expired")

    fresh = auth.create_oauth_state(user_id, "meta", verifier, redirect)
    row = db.query_one("SELECT created_at, expires_at FROM oauth_states WHERE state_hash=?", (security.sha256_hex(fresh),))
    ttl = (datetime.fromisoformat(row["expires_at"]) - datetime.fromisoformat(row["created_at"])).total_seconds()
    assert 590 <= ttl <= 610, f"expected a 10-minute TTL, got {ttl}s"

    expect_raises(auth.OAuthStateError, lambda: auth.consume_oauth_state("", "meta"))
    expect_raises(auth.OAuthStateError, lambda: auth.consume_oauth_state("x" * 300, "meta"))
    expect_raises(auth.OAuthStateError, lambda: auth.consume_oauth_state("not-a-real-state", "meta"))
    return "provider mismatch, expiry (10-min TTL), empty/oversized/unknown states rejected"


# ── Input & output guards ────────────────────────────────────────────────────

def test_ssrf_guard() -> str:
    blocked = [
        "http://example.com/",
        "https://localhost/",
        "https://localhost:443/",
        "https://127.0.0.1/",
        "https://10.0.0.5/",
        "https://172.16.0.1/",
        "https://192.168.1.10/",
        "https://169.254.169.254/latest/meta-data/",
        "https://100.64.0.1/",
        "https://0.0.0.0/",
        "https://[::1]/",
        "https://[::ffff:127.0.0.1]/",
        "https://user:pass@1.1.1.1/",
        "https://1.1.1.1:8443/",
        "https://example.local/",
        "https://printer.internal/",
        "ftp://1.1.1.1/",
        "",
    ]
    for url in blocked:
        expect_raises(security.ValidationError, lambda u=url: security.validate_public_https_url(u), None)
    assert security.validate_public_https_url("https://1.1.1.1/") == "https://1.1.1.1/"
    assert security.validate_public_https_url("https://8.8.8.8/page?q=1") == "https://8.8.8.8/page?q=1"
    return f"{len(blocked)} internal / unsafe URLs rejected, public HTTPS accepted"


def test_path_traversal_guard() -> str:
    base = config.videos_dir()
    good = security.safe_resolve_under(base, Path("crimson-editorial-reel/my-video-1/draft_v1.mp4"))
    assert good.is_relative_to(base.resolve())
    bad = [
        "../outside.mp4",
        "crimson/../../outside.mp4",
        "..",
        ".",
        "/etc/passwd",
        str(base.parent / "escape.mp4"),
        "a/b/../../../escape.mp4",
        "crimson-editorial-reel/../../videos-evil/x.mp4",
        "crimson-editorial-reel/..",
    ]
    for candidate in bad:
        expect_raises(security.ValidationError, lambda c=candidate: security.safe_resolve_under(base, c), None)
    return f"{len(bad)} traversal attempts rejected; canonical is_relative_to() containment enforced"


def test_excel_formula_guard() -> str:
    malicious = [
        '=HYPERLINK("http://evil.example","click")',
        "=cmd|' /C calc'!A0",
        "+1+1",
        "-2+3",
        "@SUM(A1:A9)",
        "\t=1+1",
        "\r=1+1",
        "\n=1+1",
        "   =1+1",
    ]
    for value in malicious:
        safe = security.sanitize_excel_value(value)
        assert isinstance(safe, str) and safe.startswith("'"), f"not neutralised: {value!r} -> {safe!r}"
    assert security.sanitize_excel_value("Normal title") == "Normal title"
    assert security.sanitize_excel_value(42) == 42
    assert security.sanitize_excel_value("bad\x00ctrl\x07chars") == "badctrlchars"
    assert security.sanitize_excel_value("") == ""

    # Real workbook round trip through the tracker writer
    skill = {"id": "crimson-editorial-reel", "name": "+Crimson Skill"}
    project = {"title": "=SUM(A1:A2) hijack", "language": "English"}
    seo = {
        "seo_title": "@evil title",
        "caption": "-caption starts with dash",
        "description": '=DDE("cmd";"calc")',
        "tags": ["=tag", "+tag2", "normal"],
        "thumbnail_headline": "+50% shock",
    }
    path = tracker.log_content_row(
        skill=skill,
        project=project,
        seo=seo,
        version=1,
        video_rel="crimson-editorial-reel/x-1/draft_v1.mp4",
        thumb_rel="crimson-editorial-reel/x-1/thumbnail.png",
    )
    wb = load_workbook(path)
    try:
        ws = wb[tracker.SHEET_TITLE]
        assert ws.max_row == 2, f"expected header + 1 row, got {ws.max_row}"
        for row in ws.iter_rows(min_row=2, max_row=2):
            for cell in row:
                assert cell.data_type != "f", f"formula cell written at {cell.coordinate}"
                if isinstance(cell.value, str):
                    assert not cell.value.startswith(("=", "+", "-", "@")), f"unsanitised cell {cell.coordinate}: {cell.value!r}"
        values = [c.value for c in ws[2]]
        assert values[1].startswith("'+Crimson"), values[1]
        assert values[2].startswith("'=SUM"), values[2]
        assert values[3].startswith("'@evil"), values[3]
        assert values[4].startswith("'-caption"), values[4]
        assert "#=tag" in values[6], values[6]
        assert values[7].startswith("'+50%"), values[7]
        assert values[9] == "v1"
    finally:
        wb.close()
    return "unit cases + workbook reload: zero formula cells, every trigger quoted with apostrophe"


def test_rate_limiter() -> str:
    security.limiter.reset()
    ip = "203.0.113.9"
    for _ in range(3):
        security.check_rate_limit(ip, "verify-bucket", 3, 60)
    exc = None
    try:
        security.check_rate_limit(ip, "verify-bucket", 3, 60)
    except security.RateLimitError as err:
        exc = err
    assert exc is not None and exc.retry_after >= 1, "4th hit inside the window must raise RateLimitError"
    # Other IPs / buckets stay unaffected
    security.check_rate_limit("203.0.113.10", "verify-bucket", 3, 60)
    security.check_rate_limit(ip, "another-bucket", 3, 60)
    security.limiter.reset()
    src = (SERVER_DIR / "server" / "api.py").read_text(encoding="utf-8")
    assert 'check_rate_limit(ip, "oauth"' in src and 'check_rate_limit(ip, "api"' in src and 'check_rate_limit(ip, "gemini"' in src
    assert "Retry-After" in src and "429" in src
    return "limit enforced per IP + bucket, Retry-After set, middleware wired for /api/*"


def test_gemini_error_messages() -> str:
    free_tier = {
        "error": {
            "code": 403,
            "message": "The Gemini API free tier is not available for this project. To use the Gemini API, "
                       "please set up billing to upgrade to the paid tier at https://aistudio.google.com/billing.",
            "status": "PERMISSION_DENIED",
        }
    }
    msg = gemini._friendly_http_error(403, json.dumps(free_tier))
    assert "free tier" in msg.lower() and "billing" in msg.lower(), msg
    assert "rejected this api key" not in msg.lower(), "a restricted project must not be blamed on the key"
    unverified = {
        "error": {
            "code": 403,
            "message": "Project 123 must be verified before it can use the Gemini API Free tier. "
                       "Verify the project at https://aistudio.google.com/verify?project=123, or set up billing.",
            "status": "PERMISSION_DENIED",
        }
    }
    assert "verification" in gemini._friendly_http_error(403, json.dumps(unverified)).lower()
    leaked = {"error": {"code": 403, "status": "PERMISSION_DENIED", "message": "Your API key was reported as leaked. Please use another API key."}}
    assert "leaked" in gemini._friendly_http_error(403, json.dumps(leaked)).lower()
    disabled = {"error": {"code": 403, "status": "PERMISSION_DENIED", "message": "Generative Language API has not been used in project 123 before or it is disabled."}}
    assert "disabled" in gemini._friendly_http_error(403, json.dumps(disabled)).lower()
    invalid = {"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": "API key not valid. Please pass a valid API key."}}
    assert "rejected this api key" in gemini._friendly_http_error(400, json.dumps(invalid)).lower()
    quota = {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "You exceeded your current quota. limit: 0"}}
    assert "quota" in gemini._friendly_http_error(429, json.dumps(quota)).lower()
    prepay = {"error": {"code": 402, "status": "FAILED_PRECONDITION", "message": "Prepay credit balance is empty"}}
    assert "credit" in gemini._friendly_http_error(402, json.dumps(prepay)).lower()
    retired = {
        "error": {
            "code": 404,
            "status": "NOT_FOUND",
            "message": "models/gemini-2.5-flash is not found for API version v1beta, or is not supported for generateContent.",
        }
    }
    retired_msg = gemini._friendly_http_error(404, json.dumps(retired), "gemini-2.5-flash")
    assert "gemini-2.5-flash" in retired_msg and "not available" in retired_msg.lower(), retired_msg
    assert "gemini-3.5-flash-lite" in gemini.MODEL_FALLBACKS, "replacement for retired 2.5-flash must be a fallback"
    return "free tier / verification / leaked / disabled API / invalid key / quota / prepay / retired model each get an accurate message"


class _FakeGeminiClient:
    """Scriptable stand-in for httpx.Client (posts by model, models.list GET)."""

    def __init__(self, calls: list[dict], post_routes: dict[str, list[tuple[int, str]]], list_payload: list):
        self.calls = calls
        self.post_routes = post_routes
        self.list_payload = list_payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get(self, url, headers=None, params=None, **kwargs):
        self.calls.append({"method": "GET", "url": url, "params": params or {}})
        return _FakeGeminiResponse(self.list_payload[0], self.list_payload[1])

    def post(self, url, headers=None, **kwargs):
        body = kwargs.get("json") or {}
        self.calls.append({"method": "POST", "url": url, "headers": headers or {}, "json": body})
        model = url.split("/models/", 1)[1].split(":", 1)[0]
        queue = self.post_routes.get(model)
        if queue:
            status, text = queue.pop(0)
        else:
            status, text = 404, json.dumps({"error": {"code": 404, "status": "NOT_FOUND", "message": f"models/{model} is not found"}})
        return _FakeGeminiResponse(status, text)


class _FakeGeminiResponse:
    def __init__(self, status_code: int, text: str):
        self.status_code = status_code
        self.text = text

    def json(self):
        return json.loads(self.text or "{}")


def _fake_gemini_client(calls: list[dict], post_routes: dict[str, list[tuple[int, str]]], list_payload: list):
    return lambda *args, **kwargs: _FakeGeminiClient(calls, post_routes, list_payload)


def test_verify_api_key_probe() -> str:
    calls: list[dict] = []
    post_routes: dict[str, list[tuple[int, str]]] = {}
    list_payload: list = [200, json.dumps({"models": []})]
    real_client = gemini.httpx.Client
    gemini.httpx.Client = _fake_gemini_client(calls, post_routes, list_payload)  # type: ignore[assignment]
    try:
        post_routes[config.gemini_model()] = [
            (
                403,
                json.dumps({
                    "error": {
                        "code": 403,
                        "status": "PERMISSION_DENIED",
                        "message": "The Gemini API free tier is not available for this project. Please set up billing.",
                    }
                }),
            )
        ]
        msg = expect_raises(gemini.GeminiError, lambda: gemini.verify_api_key("AQ." + "x" * 50), contains="free tier")
        assert "billing" in msg.lower(), msg
        assert calls and calls[-1]["method"] == "POST", "verification must probe generateContent, not models.list"
        assert calls[-1]["url"].endswith(f"/models/{config.gemini_model()}:generateContent"), calls[-1]["url"]
        assert calls[-1]["headers"].get("x-goog-api-key") == "AQ." + "x" * 50
        assert calls[-1]["json"].get("contents"), "probe must send a minimal generateContent payload"
        assert [c["method"] for c in calls] == ["POST"], "billing/auth 403 must not trigger model discovery"

        calls.clear()
        post_routes.clear()
        post_routes[config.gemini_model()] = [(200, '{"candidates":[{"content":{"parts":[{"text":"OK"}]}}]}')]
        model = gemini.verify_api_key("AQ." + "x" * 50)
        assert model == config.gemini_model(), model
        assert [c["method"] for c in calls] == ["POST"], "a working preferred model needs one probe, no models.list"
    finally:
        gemini.httpx.Client = real_client  # type: ignore[assignment]
    return "key verification runs a real generateContent probe and maps a restricted project to billing guidance"


def test_gemini_model_resolution() -> str:
    calls: list[dict] = []
    post_routes: dict[str, list[tuple[int, str]]] = {}
    retired_model = "gemini-2.5-flash"
    working_model = "gemini-3.5-flash-lite"
    list_payload: list = [
        200,
        json.dumps({
            "models": [
                {"name": f"models/{retired_model}", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-3.8-flash-tts", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-3.1-flash-image", "supportedGenerationMethods": ["generateContent"]},
                {"name": f"models/{working_model}", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-3.6-flash", "supportedGenerationMethods": ["generateContent"]},
            ]
        }),
    ]
    not_found = json.dumps({
        "error": {
            "code": 404,
            "status": "NOT_FOUND",
            "message": f"models/{retired_model} is not found for API version v1beta, or is not supported for generateContent.",
        }
    })
    real_client = gemini.httpx.Client
    gemini.httpx.Client = _fake_gemini_client(calls, post_routes, list_payload)  # type: ignore[assignment]
    try:
        # Retired preferred model (404) -> models.list -> first working text model.
        post_routes[retired_model] = [(404, not_found)]
        post_routes[working_model] = [(200, '{"candidates":[{"content":{"parts":[{"text":"OK"}]}}]}')]
        model = gemini.resolve_model("AQ." + "x" * 50, preferred=retired_model)
        assert model == working_model, (model, calls)
        assert calls[0]["method"] == "POST" and f"/models/{retired_model}:" in calls[0]["url"]
        assert calls[1]["method"] == "GET" and calls[1]["url"].endswith("/models")
        assert all("tts" not in c["url"] and "image" not in c["url"] for c in calls if c["method"] == "POST"), calls
        assert calls[-1]["method"] == "POST" and calls[-1]["url"].endswith(f"/models/{working_model}:generateContent")

        # Runtime generation: a stored model that 404s is auto-replaced and retried once.
        calls.clear()
        post_routes.clear()
        post_routes[retired_model] = [(404, not_found)]
        answer = json.dumps({"title": "Recovered", "scenes": []})
        post_routes[working_model] = [
            (200, '{"candidates":[{"content":{"parts":[{"text":"OK"}]}}]}'),
            (200, json.dumps({"candidates": [{"content": {"parts": [{"text": answer}]}}]})),
        ]
        parsed = gemini._generate_json(
            "AQ." + "x" * 50,
            "system prompt",
            "user prompt",
            {"type": "OBJECT"},
            temperature=0.2,
            model=retired_model,
        )
        assert parsed["title"] == "Recovered", parsed
        posts = [c for c in calls if c["method"] == "POST"]
        assert any(f"/models/{retired_model}:" in c["url"] for c in posts), posts
        assert f"/models/{working_model}:" in posts[-1]["url"], posts[-1]["url"]
    finally:
        gemini.httpx.Client = real_client  # type: ignore[assignment]
    return "a retired model (404) is replaced via models.list at connect time and auto-retried during generation"


def test_interrupted_runs_recovery() -> str:
    user_id = _make_user("recover")
    now = db.utcnow_iso()

    def add(status: str, title: str) -> int:
        return db.execute(
            "INSERT INTO projects (user_id, skill_id, title, language, alert_method, status, version, feedback_log, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (user_id, "crimson-editorial-reel", title, "English", "in_app", status, 0, "[]", now, now),
        )

    stuck = [add(status, f"Stuck {status}") for status in sorted(projects.ACTIVE_STATUSES)]
    ready = add("draft_ready", "Untouched draft")
    failed = add("failed", "Already failed")
    assert projects.recover_interrupted_runs() == len(stuck), "every active status must be recovered"
    for pid in stuck:
        row = db.query_one("SELECT status, error FROM projects WHERE id=?", (pid,))
        assert row["status"] == "failed" and "stopped before this run finished" in (row["error"] or "").lower(), row
    assert db.query_one("SELECT status FROM projects WHERE id=?", (ready,))["status"] == "draft_ready"
    assert db.query_one("SELECT status FROM projects WHERE id=?", (failed,))["status"] == "failed"
    assert projects.recover_interrupted_runs() == 0, "second startup pass must be a no-op"
    src = (SERVER_DIR / "server" / "api.py").read_text(encoding="utf-8")
    assert "projects.recover_interrupted_runs()" in src, "startup lifespan must call interrupted-run recovery"
    return f"{len(stuck)} active statuses recover to failed so Retry unlocks; draft_ready untouched"


# ── Live HTTP surface (FastAPI TestClient) ───────────────────────────────────

def run_http_checks() -> None:
    app = create_app()
    user_id = _make_user("session")
    with db.db() as conn:
        raw_token, csrf = auth.create_session(conn, user_id)
    session_hash = security.sha256_hex(raw_token)

    with TestClient(app) as client:
        # ── unauthenticated surface ─────────────────────────────────────────
        def t_public_health() -> str:
            r = client.get("/api/health")
            assert r.status_code == 200 and r.json()["status"] == "ok"
            return "health ok"

        def t_index_and_security_headers() -> str:
            r = client.get("/")
            assert r.status_code == 200 and "text/html" in r.headers["content-type"]
            csp = r.headers.get("content-security-policy", "")
            for part in (
                "default-src 'self'", "script-src 'self'", "style-src 'self'", "frame-ancestors 'none'",
                "base-uri 'self'", "form-action 'self'", "object-src 'none'", "connect-src 'self'",
            ):
                assert part in csp, f"CSP missing: {part}"
            assert "unsafe-inline" not in csp and "unsafe-eval" not in csp
            assert r.headers.get("x-content-type-options") == "nosniff"
            assert r.headers.get("x-frame-options") == "DENY"
            assert r.headers.get("referrer-policy") == "no-referrer"
            assert "camera=()" in r.headers.get("permissions-policy", "") and "geolocation=()" in r.headers.get("permissions-policy", "")
            assert r.headers.get("cross-origin-opener-policy") == "same-origin"
            js = client.get("/js/app.js")
            assert js.status_code == 200 and "javascript" in js.headers["content-type"]
            assert js.headers.get("x-content-type-options") == "nosniff"
            css = client.get("/css/theme.css")
            assert css.status_code == 200 and "text/css" in css.headers["content-type"]
            return "CSP + nosniff + X-Frame-Options DENY + no-referrer + Permissions-Policy on every response"

        def t_docs_disabled() -> str:
            for path in ("/docs", "/redoc", "/openapi.json"):
                assert client.get(path).status_code == 404, f"{path} should be disabled"
            return "API docs and schema disabled"

        def t_unauthenticated_401() -> str:
            protected = (
                "/api/me", "/api/projects", "/api/skills", "/api/connections", "/api/notifications",
                "/api/queue", "/api/schedules", "/api/tracker/summary", "/api/tracker.xlsx", "/api/settings/alerts",
            )
            for path in protected:
                r = client.get(path)
                assert r.status_code == 401, f"{path} returned {r.status_code}"
                assert r.headers.get("content-security-policy"), f"{path} 401 is missing security headers"
            assert client.post("/api/auth/logout", headers=ORIGIN).status_code == 401
            assert client.get("/api/projects/1").status_code == 401
            return f"{len(protected) + 2} protected endpoints return 401 (with security headers)"

        def t_public_config_and_assets() -> str:
            r = client.get("/api/config/status")
            assert r.status_code == 200
            data = r.json()
            uris = data["redirect_uris"]
            assert uris["google_login"] == "http://127.0.0.1:8000/api/auth/google/callback"
            assert uris["youtube"] == "http://127.0.0.1:8000/api/connect/youtube/callback"
            assert uris["meta"] == "http://127.0.0.1:8000/api/connect/meta/callback"
            assert "verify-google-secret" not in r.text and "client_secret" not in r.text
            prev = client.get("/api/skill-previews/crimson-editorial-reel.png")
            assert prev.status_code == 200 and prev.headers["content-type"] == "image/png"
            assert client.get("/api/skill-previews/nope.png").status_code == 404
            assert client.get("/api/skill-previews/..%2F..%2F.env.png").status_code == 404
            return "config status leaks no secrets; previews served, traversal-ish filenames 404"

        def t_login_start_pkce_hashed_state() -> str:
            r = client.get("/api/auth/google/start", follow_redirects=False)
            assert r.status_code in (302, 307), r.status_code
            loc = r.headers["location"]
            parsed = urlparse(loc)
            assert parsed.scheme == "https" and parsed.netloc == "accounts.google.com"
            q = parse_qs(parsed.query)
            assert q["code_challenge_method"] == ["S256"]
            assert len(q["code_challenge"][0]) == 43
            assert q["scope"] == ["openid email profile"]
            assert q["redirect_uri"] == ["http://127.0.0.1:8000/api/auth/google/callback"]
            assert q["prompt"] == ["select_account"]
            raw_state = q["state"][0]
            row = db.query_one("SELECT * FROM oauth_states WHERE state_hash=?", (security.sha256_hex(raw_state),))
            assert row is not None and row["provider"] == "google_login" and row["user_id"] is None
            assert raw_state not in repr(db.query_all("SELECT * FROM oauth_states")), "raw state stored"
            assert "set-cookie" not in {k.lower() for k in r.headers.keys()}, "login start must not create a session"
            return "PKCE S256, hashed single-use state, no session before Google confirms"

        # ── authenticated surface ───────────────────────────────────────────
        def t_attach_session() -> str:
            client.cookies.set(config.SESSION_COOKIE, raw_token)
            return "session cookie attached"

        def t_session_storage_and_cookie_flags() -> str:
            assert db.query_one("SELECT 1 AS x FROM sessions WHERE token_hash=?", (raw_token,)) is None, "raw session token stored in DB"
            row = db.query_one("SELECT token_hash, user_id FROM sessions WHERE token_hash=? AND user_id=?", (session_hash, user_id))
            assert row is not None, "session must be stored as SHA-256(token)"
            resp = Response()
            auth.set_session_cookie(resp, "unit-token-value")
            header = resp.headers.get("set-cookie", "").lower()
            assert "httponly" in header and "samesite=lax" in header and "path=/" in header, header
            assert "unit-token-value" not in repr(db.query_all("SELECT token_hash FROM sessions"))
            return "cookie is HttpOnly + SameSite=Lax; DB stores only SHA-256(token)"

        def t_me_with_session() -> str:
            r = client.get("/api/me")
            assert r.status_code == 200
            data = r.json()
            assert data["csrf_token"] == csrf
            assert data["user"]["email"] == "session@example.com"
            assert data["gemini"]["configured"] is False
            assert data["alerts"]["smtp"]["configured"] is False and data["alerts"]["telegram"]["configured"] is False
            assert "verify-google-secret" not in r.text
            assert r.headers.get("cache-control") == "no-store"
            return "session resolves; per-session CSRF token matches; API responses are no-store"

        def t_expired_session_rejected() -> str:
            with db.db() as conn:
                stale_token, _ = auth.create_session(conn, user_id)
            stale_hash = security.sha256_hex(stale_token)
            db.execute("UPDATE sessions SET expires_at=? WHERE token_hash=?", ("2000-01-01T00:00:00+00:00", stale_hash))
            stale_client = TestClient(app)
            stale_client.cookies.set(config.SESSION_COOKIE, stale_token)
            try:
                assert stale_client.get("/api/me").status_code == 401
            finally:
                stale_client.close()
            assert db.query_one("SELECT 1 AS x FROM sessions WHERE token_hash=?", (stale_hash,)) is None, "expired session not purged"
            return "expired session is rejected with 401 and deleted"

        def t_skills_public_and_exact_ids() -> str:
            r = client.get("/api/skills")
            assert r.status_code == 200
            data = r.json()["skills"]
            ids = [s["id"] for s in data]
            expected_bundled = [
                "crimson-editorial-reel",
                "crime-doc-dossier-editor",
                "unable-tech-dev-reel",
                "overthinking-whatif-reel",
            ]
            assert ids[:4] == expected_bundled, ids
            for s in data:
                assert "system_prompt" not in s and "gemini_system_prompt" not in s, "system prompt leaked to the browser"
                assert s["aspect_ratio"] in {"9:16", "16:9", "1:1", "4:5"}
                assert s["preview_url"] == f"/api/skill-previews/{s['id']}.png"
            for b in data[:4]:
                assert b["has_preview"] is True
            return f"{len(data)} skills ({len(expected_bundled)} bundled first); system prompts never leave the server"

        def t_csrf_and_origin_required_on_mutations() -> str:
            payload = {"skill_id": "crimson-editorial-reel", "title": "Verify CSRF"}
            # Missing CSRF header
            r = client.post("/api/projects", json=payload, headers=ORIGIN)
            assert r.status_code == 403 and "csrf" in r.json()["detail"].lower(), (r.status_code, r.text)
            # Wrong CSRF token
            r = client.post("/api/projects", json=payload, headers={**ORIGIN, "X-CSRF-Token": "wrong-token"})
            assert r.status_code == 403
            # Valid CSRF but no Origin header
            r = client.post("/api/projects", json=payload, headers={"X-CSRF-Token": csrf})
            assert r.status_code == 403 and "origin" in r.json()["detail"].lower(), (r.status_code, r.text)
            # Valid CSRF but hostile Origin
            r = client.post("/api/projects", json=payload, headers={"Origin": "https://evil.example", "X-CSRF-Token": csrf})
            assert r.status_code == 403 and "origin" in r.json()["detail"].lower()
            # Cross-site fetch metadata
            r = client.post("/api/projects", json=payload, headers={**ORIGIN, "X-CSRF-Token": csrf, "Sec-Fetch-Site": "cross-site"})
            assert r.status_code == 403
            # DELETE without CSRF also blocked
            assert client.delete("/api/projects/1", headers=ORIGIN).status_code == 403
            # Valid CSRF + Origin reaches the handler, which refuses without a Gemini key
            r = client.post("/api/projects", json=payload, headers={**ORIGIN, "X-CSRF-Token": csrf})
            assert r.status_code == 400 and "gemini api key" in r.json()["detail"].lower(), (r.status_code, r.text)
            assert db.query_one("SELECT COUNT(*) AS n FROM projects WHERE title=?", ("Verify CSRF",))["n"] == 0
            return "CSRF token + Origin + Sec-Fetch-Site enforced on every mutation"

        def t_secrets_encrypted_and_never_echoed() -> str:
            gemini_key = "AIzaSyVERIFYONLY-0123456789-abcdefghijklmnop"
            store.save_secret(user_id, "gemini", {"api_key": gemini_key}, {"verified_at": db.utcnow_iso()})
            row = db.query_one("SELECT payload_enc, meta_json FROM secrets WHERE user_id=? AND kind='gemini'", (user_id,))
            assert row and row["payload_enc"].startswith("v1.")
            assert gemini_key not in row["payload_enc"] and gemini_key not in (row["meta_json"] or "")
            r = client.get("/api/me")
            assert r.json()["gemini"]["configured"] is True
            assert gemini_key not in r.text, "raw Gemini key echoed to the browser"

            smtp_pw = "smtp-app-password-12345"
            telegram_token = "123456789:AAF-verify-telegram-token-xyz"
            r = client.put(
                "/api/settings/alerts/smtp",
                json={"host": "smtp.example.com", "port": 465, "username": "verify@example.com", "password": smtp_pw,
                      "from_addr": "verify@example.com", "to_addr": "alerts@example.com", "security": "ssl"},
                headers={**ORIGIN, "X-CSRF-Token": csrf},
            )
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["smtp"]["configured"] is True and body["smtp"]["has_password"] is True
            assert "password" not in body["smtp"] and smtp_pw not in r.text
            r = client.put(
                "/api/settings/alerts/telegram",
                json={"bot_token": telegram_token, "chat_id": "123456789"},
                headers={**ORIGIN, "X-CSRF-Token": csrf},
            )
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["telegram"]["configured"] is True and body["telegram"]["has_token"] is True
            assert "bot_token" not in body["telegram"] and telegram_token not in r.text
            r = client.get("/api/settings/alerts")
            assert smtp_pw not in r.text and telegram_token not in r.text

            rows = db.query_all("SELECT payload_enc, meta_json FROM secrets WHERE user_id=?", (user_id,))
            dump = repr(rows)
            assert smtp_pw not in dump and telegram_token not in dump and gemini_key not in dump, "plaintext secret found in DB"
            for row in rows:
                assert row["payload_enc"].startswith("v1.") and isinstance(crypto.decrypt_json(row["payload_enc"]), dict)
            assert store.get_payload(user_id, "gemini")["api_key"] == gemini_key
            assert store.get_payload(user_id, "smtp")["password"] == smtp_pw
            assert store.get_payload(user_id, "telegram")["bot_token"] == telegram_token
            return "Gemini key, SMTP password, Telegram token: AES-256-GCM at rest, only configured flags reach the UI"

        def t_connection_tokens_hidden() -> str:
            access = "ya29.VERIFY-SECRET-ACCESS-TOKEN"
            refresh = "1//VERIFY-SECRET-REFRESH-TOKEN"
            conn_id = connections.upsert_connection(
                user_id,
                "youtube",
                external_id="UCverify123",
                display_name="Verify Channel",
                account_type="youtube",
                status="connected",
                tokens={"access_token": access, "refresh_token": refresh, "expires_at": "2099-01-01T00:00:00+00:00"},
                meta={"channel_url": "https://www.youtube.com/channel/UCverify123"},
            )
            row = db.query_one("SELECT token_enc, meta_json FROM connections WHERE id=?", (conn_id,))
            assert row["token_enc"].startswith("v1.") and access not in row["token_enc"] and refresh not in row["token_enc"]
            r = client.get("/api/connections")
            assert r.status_code == 200
            assert access not in r.text and refresh not in r.text, "OAuth token leaked to the browser"
            conns = r.json()["connections"]
            mine = [c for c in conns if c["id"] == conn_id][0]
            assert mine["display_name"] == "Verify Channel" and mine["status"] == "connected"
            assert mine["meta"]["channel_url"] == "https://www.youtube.com/channel/UCverify123"
            assert "token_enc" not in mine and "access_token" not in mine["meta"] and "refresh_token" not in mine["meta"]
            return "refresh/access tokens encrypted at rest, never serialized to the client"

        def t_connect_start_pkce_and_scopes() -> str:
            r = client.get("/api/connect/youtube/start", follow_redirects=False)
            assert r.status_code in (302, 307), (r.status_code, r.text)
            loc = r.headers["location"]
            assert urlparse(loc).netloc == "accounts.google.com"
            q = parse_qs(urlparse(loc).query)
            assert q["code_challenge_method"] == ["S256"] and len(q["code_challenge"][0]) == 43
            scope = q["scope"][0]
            assert "youtube.upload" in scope and "youtube.readonly" in scope and "openid" not in scope
            assert q["access_type"] == ["offline"] and q["prompt"] == ["consent"]
            row = db.query_one("SELECT * FROM oauth_states WHERE state_hash=?", (security.sha256_hex(q["state"][0]),))
            assert row and row["provider"] == "youtube" and row["user_id"] == user_id

            r = client.get("/api/connect/meta/start", follow_redirects=False)
            assert r.status_code in (302, 307), (r.status_code, r.text)
            loc = r.headers["location"]
            parsed = urlparse(loc)
            assert parsed.netloc == "www.facebook.com"
            q = parse_qs(parsed.query)
            assert q["code_challenge_method"] == ["S256"] and len(q["code_challenge"][0]) == 43
            assert set(q["scope"][0].split(",")) == {"instagram_basic", "instagram_content_publish", "pages_show_list"}
            assert q["redirect_uri"] == ["http://127.0.0.1:8000/api/connect/meta/callback"]
            row = db.query_one("SELECT * FROM oauth_states WHERE state_hash=?", (security.sha256_hex(q["state"][0]),))
            assert row and row["provider"] == "meta" and row["user_id"] == user_id
            return "YouTube + Meta connect: PKCE S256, hashed user-bound state, exact scopes"

        def t_cross_user_isolation() -> str:
            owner_id = _make_user("owner")
            other_id = _make_user("other")
            now = db.utcnow_iso()
            pid = db.execute(
                "INSERT INTO projects (user_id, skill_id, title, language, alert_method, status, version, feedback_log, created_at, updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (owner_id, "crimson-editorial-reel", "Owner project", "English", "in_app", "draft_ready", 0, "[]", now, now),
            )
            with db.db() as conn:
                other_token, other_csrf = auth.create_session(conn, other_id)
            other_client = TestClient(app)
            other_client.cookies.set(config.SESSION_COOKIE, other_token)
            try:
                assert other_client.get(f"/api/projects/{pid}").status_code == 404
                assert other_client.post(f"/api/projects/{pid}/revise", json={"feedback": "change it"}, headers={**ORIGIN, "X-CSRF-Token": other_csrf}).status_code == 404
                assert other_client.post(f"/api/projects/{pid}/approve", headers={**ORIGIN, "X-CSRF-Token": other_csrf}).status_code == 404
                assert other_client.delete(f"/api/projects/{pid}", headers={**ORIGIN, "X-CSRF-Token": other_csrf}).status_code == 404
            finally:
                other_client.close()
            assert db.query_one("SELECT 1 AS x FROM projects WHERE id=? AND user_id=?", (pid, owner_id)) is not None
            return "another user's project returns 404 for read, revise, approve and delete"

        def t_logout_enforces_csrf_then_clears_session() -> str:
            r = client.post("/api/auth/logout", headers=ORIGIN)
            assert r.status_code == 403
            r = client.post("/api/auth/logout", headers={**ORIGIN, "X-CSRF-Token": "wrong"})
            assert r.status_code == 403
            r = client.post("/api/auth/logout", headers={**ORIGIN, "X-CSRF-Token": csrf})
            assert r.status_code == 200 and r.json()["ok"] is True
            assert db.query_one("SELECT 1 AS x FROM sessions WHERE token_hash=?", (session_hash,)) is None
            assert client.get("/api/me").status_code == 401
            return "logout needs CSRF + Origin, deletes the server-side session, cookie no longer works"

        run("Health endpoint responds without auth", t_public_health)
        run("Security headers (CSP, nosniff, DENY, no-referrer, Permissions-Policy)", t_index_and_security_headers)
        run("API docs and schema are disabled", t_docs_disabled)
        run("Protected API endpoints return 401 without a session", t_unauthenticated_401)
        run("Public config hides secrets; previews and static assets served", t_public_config_and_assets)
        run("Google login start: PKCE S256 + hashed single-use state, no session yet", t_login_start_pkce_hashed_state)
        run("Attach session cookie for authenticated checks", t_attach_session)
        run("Session cookie flags + hashed session storage", t_session_storage_and_cookie_flags)
        run("/api/me returns only non-secret account state", t_me_with_session)
        run("Expired sessions are rejected and purged", t_expired_session_rejected)
        run("4 bundled skills with exact ids; system prompts stay server-side", t_skills_public_and_exact_ids)
        run("CSRF token + Origin enforced on mutating routes", t_csrf_and_origin_required_on_mutations)
        run("Gemini key / SMTP password / Telegram token encrypted and never echoed", t_secrets_encrypted_and_never_echoed)
        run("OAuth connection tokens encrypted and hidden from the browser", t_connection_tokens_hidden)
        run("YouTube + Meta connect starts use PKCE S256 and exact scopes", t_connect_start_pkce_and_scopes)
        run("Per-user project isolation (404 on other users' projects)", t_cross_user_isolation)
        run("Logout requires CSRF + Origin and destroys the session", t_logout_enforces_csrf_then_clears_session)


# ── Entry point ──────────────────────────────────────────────────────────────

def main() -> int:
    print("RePlace - security verification")
    print(f"Sandbox: {_TMP}")

    section("Static guardrails")
    run("Zero purple/indigo/violet tokens in UI, skills and renderer", test_no_purple_tokens)
    run("No inline scripts, styles or handlers (strict CSP compatible)", test_no_inline_code_in_markup)
    run("No demo, fake or bypass routes", test_no_demo_routes)
    run("Zero demo data in a fresh database", test_zero_demo_data)

    section("Encryption at rest")
    run("AES-256-GCM round-trip + tamper / wrong-key rejection", test_aes_gcm)
    run("Master key hygiene (0600 creation, git-ignored, no route)", test_master_key_hygiene)

    section("OAuth, PKCE and state")
    run("PKCE S256 challenge + exact Google / YouTube / Meta scopes", test_pkce_and_scopes)
    run("OAuth state hashed at rest and single-use (replay rejected)", test_oauth_state_single_use)
    run("OAuth state provider binding, 10-minute TTL, malformed input", test_oauth_state_provider_and_expiry)

    section("Input and output guards")
    run("SSRF guard blocks private / loopback / metadata / non-HTTPS URLs", test_ssrf_guard)
    run("Path traversal guard stays inside videos/", test_path_traversal_guard)
    run("Excel formula-injection neutralisation + workbook reload", test_excel_formula_guard)
    run("Per-IP rate limiter triggers with Retry-After", test_rate_limiter)

    section("Live HTTP surface (FastAPI TestClient)")
    run_http_checks()

    section("Pipeline resilience & Gemini errors")
    run("Gemini HTTP errors map to accurate, actionable messages", test_gemini_error_messages)
    run("Gemini key verification runs a real generateContent probe", test_verify_api_key_probe)
    run("Retired Gemini models are auto-replaced with a working model", test_gemini_model_resolution)
    run("Interrupted pipeline runs are recovered at startup", test_interrupted_runs_recovery)

    failed = [item for item in _results if not item[1]]
    passed = len(_results) - len(failed)
    print()
    if failed:
        print(f"FAILED - {passed}/{len(_results)} checks passed; {len(failed)} failed:")
        for name, _, detail in failed:
            print(f"  - {name}: {detail}")
        return 1
    print(f"PASSED - all {len(_results)} security checks passed.")
    return 0


if __name__ == "__main__":
    exit_code = 1
    try:
        exit_code = main()
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    sys.exit(exit_code)
