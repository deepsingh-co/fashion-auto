"""In-app notifications + optional Email (SMTP) and Telegram Bot alerts.

All credentials are stored AES-256-GCM encrypted through store.py and are
never returned to the browser.
"""
from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage

import httpx

from . import config, store
from .db import db, utcnow_iso

log = logging.getLogger("replace.alerts")


class AlertError(Exception):
    """User-readable alert delivery error."""


def add_notification(user_id: int, message: str, kind: str = "info", project_id: int | None = None) -> None:
    with db() as conn:
        conn.execute(
            "INSERT INTO notifications (user_id, project_id, kind, message, read, created_at) VALUES (?,?,?,?,0,?)",
            (user_id, project_id, kind, str(message)[:500], utcnow_iso()),
        )


def list_notifications(user_id: int, limit: int = 30) -> list[dict]:
    with db() as conn:
        rows = conn.execute(
            "SELECT id, project_id, kind, message, read, created_at FROM notifications "
            "WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (user_id, int(limit)),
        ).fetchall()
    return [dict(r) for r in rows]


def mark_all_read(user_id: int) -> int:
    with db() as conn:
        cur = conn.execute("UPDATE notifications SET read=1 WHERE user_id=? AND read=0", (user_id,))
        return cur.rowcount


# ── Email (SMTP) ────────────────────────────────────────────────────────────

def smtp_configured(user_id: int) -> bool:
    meta = store.get_meta(user_id, "smtp")
    payload = store.get_payload(user_id, "smtp")
    return bool(meta and payload and meta.get("host") and meta.get("to_addr"))


def send_email(user_id: int, subject: str, body: str) -> None:
    meta = store.get_meta(user_id, "smtp")
    payload = store.get_payload(user_id, "smtp") or {}
    password = str(payload.get("password") or "")
    host = str(meta.get("host") or "")
    port = int(meta.get("port") or 465)
    username = str(meta.get("username") or "")
    from_addr = str(meta.get("from_addr") or username)
    to_addr = str(meta.get("to_addr") or "")
    mode = str(meta.get("security") or "ssl")
    if not host or not to_addr:
        raise AlertError("Email alerts are not configured yet.")
    msg = EmailMessage()
    msg["Subject"] = subject[:180]
    msg["From"] = from_addr
    msg["To"] = to_addr
    msg.set_content(body[:10000])
    try:
        if mode == "ssl":
            server = smtplib.SMTP_SSL(host, port, timeout=20, context=ssl.create_default_context())
        else:
            server = smtplib.SMTP(host, port, timeout=20)
            if mode == "starttls":
                server.starttls(context=ssl.create_default_context())
        try:
            if username and password:
                server.login(username, password)
            server.send_message(msg)
        finally:
            try:
                server.quit()
            except Exception:
                pass
    except smtplib.SMTPAuthenticationError as exc:
        raise AlertError("SMTP login failed — check the username and app password.") from exc
    except (smtplib.SMTPException, OSError, TimeoutError) as exc:
        raise AlertError("Could not send the email through SMTP — check host, port and TLS mode.") from exc


# ── Telegram Bot ────────────────────────────────────────────────────────────

def telegram_configured(user_id: int) -> bool:
    meta = store.get_meta(user_id, "telegram")
    payload = store.get_payload(user_id, "telegram")
    return bool(meta and payload and payload.get("bot_token") and meta.get("chat_id"))


def send_telegram(user_id: int, title: str, body: str) -> None:
    meta = store.get_meta(user_id, "telegram")
    payload = store.get_payload(user_id, "telegram") or {}
    token = str(payload.get("bot_token") or "")
    chat_id = str(meta.get("chat_id") or "")
    if not token or not chat_id:
        raise AlertError("Telegram alerts are not configured yet.")
    text = f"{title}\n\n{body}"[:3900]
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
            )
    except httpx.HTTPError as exc:
        raise AlertError("Could not reach the Telegram API.") from exc
    if resp.status_code != 200:
        try:
            description = (resp.json().get("description") or "").strip()
        except ValueError:
            description = ""
        raise AlertError(
            "Telegram rejected the alert" + (f": {description[:140]}" if description else " — check the bot token and chat ID.")
        )


# ── Dispatch ────────────────────────────────────────────────────────────────

def dispatch_alert(user_id: int, project: dict | None, subject: str, message: str) -> None:
    """Always records an in-app notification; optionally also emails / telegrams."""
    project_id = project.get("id") if project else None
    method = (project or {}).get("alert_method") or "in_app"
    add_notification(user_id, subject, "info", project_id)
    try:
        if method == "email":
            send_email(user_id, subject, message)
        elif method == "telegram":
            send_telegram(user_id, subject, message)
    except AlertError as exc:
        add_notification(user_id, f"Alert not delivered: {exc}", "warning", project_id)
    except Exception:
        log.exception("Alert delivery crashed")
        add_notification(user_id, "Alert not delivered — check your alert settings.", "warning", project_id)
