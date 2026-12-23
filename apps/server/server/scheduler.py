"""Lightweight local background scheduler.

Runs only while the PC is on. Queued uploads that fell due while the machine
was asleep are picked up automatically on the next tick / startup.
"""
from __future__ import annotations

import json
import logging
import threading
from datetime import datetime, timedelta, timezone

from . import connections, db, notifications, publisher

log = logging.getLogger("replace.scheduler")

RETRY_DELAY_MINUTES = 10
MAX_ATTEMPTS = 3


def parse_times(times: list[str]) -> list[tuple[int, int]]:
    parsed = []
    for value in times or []:
        try:
            hh, mm = str(value).split(":")
            h, m = int(hh), int(mm)
        except (ValueError, AttributeError):
            continue
        if 0 <= h <= 23 and 0 <= m <= 59:
            parsed.append((h, m))
    return parsed


def next_occurrence(times: list[str], now: datetime | None = None) -> str:
    """Next local-time HH:MM occurrence, returned as a UTC ISO timestamp."""
    local_now = (now or db.utcnow()).astimezone()
    pairs = parse_times(times)
    if not pairs:
        pairs = [(9, 0)]
    candidates = []
    for h, m in pairs:
        cand = local_now.replace(hour=h, minute=m, second=0, microsecond=0)
        if cand <= local_now:
            cand = cand + timedelta(days=1)
        candidates.append(cand)
    chosen = min(candidates)
    return chosen.astimezone(timezone.utc).isoformat(timespec="seconds")


def recover_stuck_jobs() -> int:
    """Uploads interrupted by a crash/shutdown go back to the queue."""
    return db.execute(
        "UPDATE publish_queue SET status='queued', updated_at=? WHERE status='uploading'",
        (db.utcnow_iso(),),
    )


def _run_job(job: dict) -> None:
    attempts = int(job.get("attempts") or 0) + 1
    now_dt = db.utcnow()
    now_iso = now_dt.isoformat(timespec="seconds")
    project = db.query_one("SELECT * FROM projects WHERE id=?", (job["project_id"],))
    conn_row = db.query_one("SELECT * FROM connections WHERE id=?", (job["connection_id"],))
    try:
        if not project:
            raise publisher.PublishError("The project for this upload no longer exists.", retryable=False)
        if project.get("status") != "packaged":
            raise publisher.PublishError("Project is no longer packaged.", retryable=False)
        try:
            seo = json.loads(project.get("seo_json") or "{}")
        except ValueError:
            seo = {}
        if not seo:
            raise publisher.PublishError("Final package assets are missing.", retryable=False)
        result = publisher.publish_project(job["platform"], conn_row, project, seo)
        db.execute(
            "UPDATE publish_queue SET status='published', remote_id=?, last_error=NULL, attempts=?, updated_at=? WHERE id=?",
            (str(result.get("remote_id") or ""), attempts, db.utcnow_iso(), job["id"]),
        )
        label = "YouTube" if job["platform"] == "youtube" else "Instagram"
        notifications.add_notification(
            job["user_id"], f"Published to {label}: {project['title']}", "success", project["id"]
        )
    except Exception as exc:  # noqa: BLE001 — every failure is recorded on the job
        if isinstance(exc, publisher.PublishError):
            message = str(exc)
            retryable = exc.retryable
        elif isinstance(exc, connections.ConnectorError):
            message = str(exc)
            retryable = False
        else:
            log.exception("Unexpected publishing failure for job %s", job.get("id"))
            message = "Publishing failed unexpectedly."
            retryable = True
        if retryable and attempts < MAX_ATTEMPTS:
            retry_at = (now_dt + timedelta(minutes=RETRY_DELAY_MINUTES)).isoformat(timespec="seconds")
            db.execute(
                "UPDATE publish_queue SET status='queued', attempts=?, last_error=?, scheduled_at=?, updated_at=? WHERE id=?",
                (attempts, message[:400], retry_at, now_iso, job["id"]),
            )
        else:
            db.execute(
                "UPDATE publish_queue SET status='failed', attempts=?, last_error=?, updated_at=? WHERE id=?",
                (attempts, message[:400], now_iso, job["id"]),
            )
            notifications.add_notification(
                job["user_id"], f"Publishing failed: {message[:160]}", "warning", job.get("project_id")
            )


def process_due_jobs(now: datetime | None = None) -> int:
    """Claim and process all queued jobs whose scheduled time has passed."""
    now = now or db.utcnow()
    rows = db.query_all("SELECT * FROM publish_queue WHERE status='queued' ORDER BY scheduled_at, id")
    processed = 0
    for job in rows:
        try:
            when = datetime.fromisoformat(job["scheduled_at"])
        except (ValueError, TypeError):
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        if when > now:
            continue
        claimed = db.execute(
            "UPDATE publish_queue SET status='uploading', updated_at=? WHERE id=? AND status='queued'",
            (db.utcnow_iso(), job["id"]),
        )
        if claimed != 1:
            continue
        processed += 1
        _run_job(job)
    return processed


class Scheduler:
    def __init__(self, interval: float = 10.0):
        self.interval = interval
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        try:
            recovered = recover_stuck_jobs()
            if recovered:
                log.info("Re-queued %s interrupted upload(s).", recovered)
        except Exception:
            log.exception("Could not recover interrupted jobs")
        self._thread = threading.Thread(target=self._run, name="replace-scheduler", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                process_due_jobs()
            except Exception:
                log.exception("Scheduler tick failed")
            self._stop.wait(self.interval)

    def stop(self) -> None:
        self._stop.set()
