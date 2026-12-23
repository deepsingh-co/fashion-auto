"""Encrypted-at-rest secret store (AES-256-GCM values in SQLite)."""
from __future__ import annotations

import json

from . import crypto
from .db import db, utcnow_iso


def save_secret(user_id: int, kind: str, payload: dict, meta: dict | None = None) -> None:
    encrypted = crypto.encrypt_json(payload)
    meta_json = json.dumps(meta or {}, ensure_ascii=False)
    now = utcnow_iso()
    with db() as conn:
        row = conn.execute("SELECT id FROM secrets WHERE user_id=? AND kind=?", (user_id, kind)).fetchone()
        if row:
            conn.execute(
                "UPDATE secrets SET payload_enc=?, meta_json=?, updated_at=? WHERE id=?",
                (encrypted, meta_json, now, row["id"]),
            )
        else:
            conn.execute(
                "INSERT INTO secrets (user_id, kind, payload_enc, meta_json, updated_at) VALUES (?,?,?,?,?)",
                (user_id, kind, encrypted, meta_json, now),
            )


def get_secret(user_id: int, kind: str) -> dict | None:
    with db() as conn:
        row = conn.execute(
            "SELECT payload_enc, meta_json, updated_at FROM secrets WHERE user_id=? AND kind=?",
            (user_id, kind),
        ).fetchone()
    if not row:
        return None
    payload = crypto.decrypt_json(row["payload_enc"])
    try:
        meta = json.loads(row["meta_json"] or "{}")
    except ValueError:
        meta = {}
    return {"payload": payload if isinstance(payload, dict) else {}, "meta": meta, "updated_at": row["updated_at"]}


def get_payload(user_id: int, kind: str) -> dict | None:
    secret = get_secret(user_id, kind)
    return secret["payload"] if secret else None


def get_meta(user_id: int, kind: str) -> dict:
    secret = get_secret(user_id, kind)
    return secret["meta"] if secret else {}


def delete_secret(user_id: int, kind: str) -> None:
    with db() as conn:
        conn.execute("DELETE FROM secrets WHERE user_id=? AND kind=?", (user_id, kind))
