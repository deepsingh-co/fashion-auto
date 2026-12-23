"""Security helpers: SSRF filtering, path traversal guards, Excel
formula-injection neutralisation, rate limiting and OAuth PKCE helpers."""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import re
import secrets
import socket
import threading
import time
from collections import deque
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx

from . import config


class ValidationError(Exception):
    """User-facing input validation failure (HTTP 400)."""


class RateLimitError(Exception):
    """Too many requests (HTTP 429)."""

    def __init__(self, retry_after: int = 60):
        super().__init__("Too many requests. Please slow down and try again shortly.")
        self.retry_after = retry_after


# ── Tokens / hashing ────────────────────────────────────────────────────────

def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(str(a).encode("utf-8"), str(b).encode("utf-8"))


def create_pkce_pair() -> tuple[str, str]:
    """Return (code_verifier, code_challenge) using S256."""
    verifier = secrets.token_urlsafe(64)  # 86 chars, within RFC 7636's 43–128
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = _b64url_nopad(digest)
    return verifier, challenge


def _b64url_nopad(data: bytes) -> str:
    import base64

    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


# ── SSRF protection ─────────────────────────────────────────────────────────

def _ip_is_public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return bool(
        ip.is_global
        and not ip.is_private
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_multicast
        and not ip.is_reserved
        and not ip.is_unspecified
    )


def _check_ip(ip_str: str) -> None:
    try:
        ip = ipaddress.ip_address(ip_str.split("%")[0])
    except ValueError as exc:
        raise ValidationError("Reference URL host is not a valid address.") from exc
    if not _ip_is_public(ip):
        raise ValidationError("Reference URL must resolve to a public internet address.")


def validate_public_https_url(url: str) -> str:
    """Allow only https:// URLs on default port resolving to public IPs."""
    if not url or not isinstance(url, str):
        raise ValidationError("Reference URL is empty.")
    candidate = url.strip()
    if len(candidate) > 2048:
        raise ValidationError("Reference URL is too long.")
    parsed = urlparse(candidate)
    if parsed.scheme != "https":
        raise ValidationError("Reference URL must start with https://")
    if parsed.username or parsed.password:
        raise ValidationError("Reference URL must not contain credentials.")
    host = (parsed.hostname or "").rstrip(".").lower()
    if not host:
        raise ValidationError("Reference URL must include a hostname.")
    try:
        if parsed.port not in (None, 443):
            raise ValidationError("Reference URL must use the default HTTPS port.")
    except ValueError as exc:
        raise ValidationError("Reference URL has an invalid port.") from exc
    if host == "localhost" or host.endswith(".localhost") or host.endswith(".local") or host.endswith(".internal"):
        raise ValidationError("Reference URL must point to a public website.")

    # Literal IP?
    try:
        literal = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        literal = None
    if literal is not None:
        if not _ip_is_public(literal):
            raise ValidationError("Reference URL must resolve to a public internet address.")
        return candidate

    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValidationError("Reference URL hostname could not be resolved.") from exc
    if not infos:
        raise ValidationError("Reference URL hostname could not be resolved.")
    for info in infos:
        _check_ip(str(info[4][0]))
    return candidate


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip = 0
        self._in_title = False
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in {"script", "style", "noscript", "svg", "template", "iframe"}:
            self._skip += 1
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in {"script", "style", "noscript", "svg", "template", "iframe"}:
            self._skip = max(0, self._skip - 1)
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._skip:
            return
        if self._in_title:
            self.title_parts.append(data)
        else:
            self.text_parts.append(data)


def fetch_reference(url: str, timeout: float = 10.0, max_bytes: int = 350_000, max_redirects: int = 3) -> dict:
    """Fetch a public HTTPS page, re-validating every redirect hop (anti-SSRF)."""
    current = validate_public_https_url(url)
    headers = {"User-Agent": "RePlace/1.0 (local studio reference reader)"}
    try:
        with httpx.Client(timeout=timeout, follow_redirects=False, headers=headers) as client:
            for _ in range(max_redirects + 1):
                with client.stream("GET", current) as resp:
                    if resp.status_code in {301, 302, 303, 307, 308}:
                        location = resp.headers.get("location")
                        if not location:
                            raise ValidationError("Reference URL redirected without a destination.")
                        current = validate_public_https_url(urljoin(current, location))
                        continue
                    if resp.status_code != 200:
                        raise ValidationError(f"Reference page returned HTTP {resp.status_code}.")
                    content_type = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
                    if content_type not in {"text/html", "application/xhtml+xml", "text/plain"}:
                        raise ValidationError("Reference URL must point to an HTML or text page.")
                    chunks: list[bytes] = []
                    total = 0
                    for chunk in resp.iter_bytes():
                        remaining = max_bytes - total
                        if remaining <= 0:
                            break
                        chunks.append(chunk[:remaining])
                        total += min(len(chunk), remaining)
                        if total >= max_bytes:
                            break
                    body = b"".join(chunks).decode("utf-8", errors="replace")
                    break
            else:
                raise ValidationError("Reference URL redirected too many times.")
    except httpx.HTTPError as exc:
        raise ValidationError("Reference URL could not be fetched right now.") from exc

    parsed_final = urlparse(current)
    if content_type == "text/plain":
        title = parsed_final.hostname or "Reference"
        text = re.sub(r"\s+", " ", body).strip()
    else:
        extractor = _TextExtractor()
        try:
            extractor.feed(body)
        except Exception:
            pass
        title = re.sub(r"\s+", " ", " ".join(extractor.title_parts)).strip() or (parsed_final.hostname or "Reference")
        text = re.sub(r"\s+", " ", " ".join(extractor.text_parts)).strip()
    return {"url": current, "title": title[:200], "text": text[:6000]}


# ── Path traversal guard ────────────────────────────────────────────────────

def safe_resolve_under(base: Path, candidate: str | Path) -> Path:
    """Resolve candidate and require it to stay inside base (canonical check)."""
    base_resolved = base.resolve()
    raw = Path(candidate)
    target = (raw if raw.is_absolute() else base_resolved / raw).resolve()
    try:
        is_inside = target.is_relative_to(base_resolved)
    except ValueError:
        is_inside = False
    if not is_inside or target == base_resolved:
        raise ValidationError("Requested file path is outside the allowed media directory.")
    return target


# ── Excel formula-injection neutralisation ──────────────────────────────────

_DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_excel_value(value):
    """Prefix spreadsheet-formula triggers with an apostrophe and strip control chars."""
    if not isinstance(value, str):
        return value
    cleaned = _CONTROL_CHARS.sub("", value)
    if not cleaned:
        return cleaned
    if cleaned[0] in _DANGEROUS_PREFIXES or cleaned.lstrip()[:1] in _DANGEROUS_PREFIXES:
        return "'" + cleaned
    return cleaned


# ── Rate limiting (in-memory, per IP + bucket) ──────────────────────────────

class RateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = {}
        self._last_sweep = time.monotonic()

    def hit(self, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        with self._lock:
            if now - self._last_sweep > 120:
                self._sweep(now)
            bucket = self._hits.setdefault(key, deque())
            cutoff = now - window_seconds
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])))
                raise RateLimitError(retry_after)
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def _sweep(self, now: float) -> None:
        stale = [k for k, bucket in self._hits.items() if not bucket or now - bucket[-1] > 600]
        for k in stale:
            del self._hits[k]
        self._last_sweep = now


limiter = RateLimiter()


def check_rate_limit(client_ip: str, bucket: str, limit: int, window_seconds: int) -> None:
    limiter.hit(f"{bucket}:{client_ip}", limit, window_seconds)


# ── Origin check for CSRF defence ───────────────────────────────────────────

def allowed_origins() -> set[str]:
    base = config.app_origin()
    origins = {base}
    # The app is opened at 127.0.0.1 by the start scripts; also accept the
    # equivalent http://localhost:<port> origin on the same port.
    parsed = urlparse(base)
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    for host in ("127.0.0.1", "localhost"):
        origins.add(f"{parsed.scheme}://{host}:{port}")
    return origins


def origin_is_allowed(origin: str | None) -> bool:
    if not origin:
        return False
    return origin.rstrip("/") in allowed_origins()
