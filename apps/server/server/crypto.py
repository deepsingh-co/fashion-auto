"""AES-256-GCM encryption at rest for keys, tokens and passwords.

The 256-bit master key lives at data/.master.key with 0600 permissions and
is git-ignored. Every encrypted value is authenticated: any tampering with
the nonce or ciphertext makes decryption fail loudly with CryptoError.
"""
from __future__ import annotations

import base64
import json
import os
import stat
import threading
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import config

_PREFIX = "v1"
_AAD = b"replace:secret:v1"
_key_lock = threading.Lock()
_cached_key: dict[str, bytes] = {}


class CryptoError(Exception):
    """Raised when ciphertext is malformed, tampered with, or the key is wrong."""


def master_key_path():
    return config.data_dir() / ".master.key"


def _harden_key_permissions(path) -> None:
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def ensure_master_key() -> bytes:
    """Create (0600) or load the local 32-byte master key."""
    path = master_key_path()
    cache_id = str(path)
    if cache_id in _cached_key and path.exists():
        return _cached_key[cache_id]

    with _key_lock:
        if cache_id in _cached_key and path.exists():
            return _cached_key[cache_id]

        if path.exists():
            raw = path.read_bytes().strip()
            try:
                key = base64.urlsafe_b64decode(raw)
            except Exception:
                key = raw
            if len(key) != 32:
                raise CryptoError("Master key file is corrupted (expected 32 bytes).")
            _harden_key_permissions(path)
            _cached_key[cache_id] = key
            return key

        path.parent.mkdir(parents=True, exist_ok=True)
        key = os.urandom(32)
        encoded = base64.urlsafe_b64encode(key)
        try:
            fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            # Another thread/process won the race — read theirs.
            return ensure_master_key()
        with os.fdopen(fd, "wb") as handle:
            handle.write(encoded)
        _harden_key_permissions(path)
        _cached_key[cache_id] = key
        return key


def key_file_permissions_ok() -> bool:
    """Best-effort check that the key file is owner-only (0600)."""
    path = master_key_path()
    if not path.exists():
        return False
    if os.name == "nt":
        # Windows does not expose POSIX group/other bits; the file was created
        # with os.open(..., 0o600) and os.chmod(0o600) above.
        return True
    mode = stat.S_IMODE(os.stat(path).st_mode)
    return mode & 0o077 == 0


def encrypt_text(plaintext: str) -> str:
    key = ensure_master_key()
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), _AAD)
    return f"{_PREFIX}." + base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")


def decrypt_text(token: str) -> str:
    if not isinstance(token, str) or not token.startswith(_PREFIX + "."):
        raise CryptoError("Unsupported ciphertext format.")
    try:
        blob = base64.urlsafe_b64decode(token.split(".", 1)[1].encode("ascii"))
    except Exception as exc:
        raise CryptoError("Malformed ciphertext.") from exc
    if len(blob) < 12 + 16:
        raise CryptoError("Ciphertext is too short.")
    nonce, ciphertext = blob[:12], blob[12:]
    key = ensure_master_key()
    try:
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, _AAD)
    except InvalidTag as exc:
        raise CryptoError("Ciphertext failed authentication (tampered or wrong key).") from exc
    return plaintext.decode("utf-8")


def encrypt_json(obj: Any) -> str:
    return encrypt_text(json.dumps(obj, ensure_ascii=False))


def decrypt_json(token: str) -> Any:
    return json.loads(decrypt_text(token))


def mask_secret(value: str, visible: int = 4) -> str:
    if not value:
        return ""
    if len(value) <= visible:
        return "•" * len(value)
    return "•" * 8 + value[-visible:]
