"""Official publishing adapters.

YouTube: Data API v3 resumable upload using the user's OAuth refresh token.
Instagram: Graph API Reels publishing (container → poll → publish) using the
connected Business/Creator account + Page token. Instagram requires a public
video URL, supplied through PUBLIC_MEDIA_BASE_URL; otherwise uploads fail
with clear guidance toward the Copy-Paste & Save flow.
"""
from __future__ import annotations

import time
from pathlib import Path

import httpx

from . import auth, config, connections, security

YOUTUBE_UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"


class PublishError(Exception):
    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


def _graph_error(resp: httpx.Response) -> tuple[str, int]:
    try:
        err = (resp.json() or {}).get("error") or {}
        return str(err.get("message") or "")[:200], int(err.get("code") or resp.status_code)
    except Exception:
        return "", resp.status_code


# ── YouTube ─────────────────────────────────────────────────────────────────

def _youtube_access_token(tokens: dict) -> str:
    refresh = tokens.get("refresh_token")
    if not refresh:
        raise PublishError("YouTube needs to be reconnected in Connections.", retryable=False)
    data = {
        "client_id": config.google_client_id(),
        "client_secret": config.google_client_secret(),
        "refresh_token": refresh,
        "grant_type": "refresh_token",
    }
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(auth.GOOGLE_TOKEN_URL, data=data)
    except httpx.HTTPError as exc:
        raise PublishError("Could not reach Google to refresh the YouTube token.", retryable=True) from exc
    if resp.status_code != 200:
        raise PublishError("YouTube authorization expired — reconnect YouTube in Connections.", retryable=False)
    access = resp.json().get("access_token")
    if not access:
        raise PublishError("YouTube authorization expired — reconnect YouTube in Connections.", retryable=False)
    return str(access)


def _publish_youtube(project: dict, seo: dict, video_path: Path, tokens: dict) -> dict:
    access_token = _youtube_access_token(tokens)
    title = (seo.get("seo_title") or project.get("title") or "RePlace video")[:100]
    tags = [str(t) for t in (seo.get("tags") or [])][:15]
    description = str(seo.get("description") or "").strip()
    hashtags = " ".join("#" + t.lstrip("#") for t in tags[:5])
    if hashtags and hashtags.split()[0] not in description:
        description = (description + "\n\n" + hashtags).strip()
    description = description[:4900]
    size = video_path.stat().st_size
    metadata = {
        "snippet": {"title": title, "description": description, "tags": tags, "categoryId": "22"},
        "status": {"privacyStatus": config.youtube_privacy(), "selfDeclaredMadeForKids": False},
    }
    try:
        with httpx.Client(timeout=60.0) as client:
            init = client.post(
                YOUTUBE_UPLOAD_URL,
                params={"uploadType": "resumable", "part": "snippet,status"},
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json; charset=UTF-8",
                    "X-Upload-Content-Type": "video/mp4",
                    "X-Upload-Content-Length": str(size),
                },
                json=metadata,
            )
            if init.status_code in (401, 403):
                raise PublishError("YouTube refused the upload — reconnect YouTube or check your YouTube API quota.", retryable=False)
            if init.status_code == 429 or init.status_code >= 500:
                raise PublishError("YouTube is rate limiting or unavailable — will retry.", retryable=True)
            if init.status_code not in (200, 201):
                raise PublishError(f"YouTube rejected the upload metadata (HTTP {init.status_code}).", retryable=False)
            upload_url = init.headers.get("location")
            if not upload_url:
                raise PublishError("YouTube did not return an upload session.", retryable=False)

            with video_path.open("rb") as handle:
                put = client.put(
                    upload_url,
                    headers={"Content-Type": "video/mp4", "Content-Length": str(size)},
                    content=handle,
                    timeout=600.0,
                )
    except httpx.HTTPError as exc:
        raise PublishError("Network error while uploading to YouTube — will retry.", retryable=True) from exc

    if put.status_code in (200, 201):
        try:
            video_id = str((put.json() or {}).get("id") or "")
        except ValueError:
            video_id = ""
        if not video_id:
            raise PublishError("YouTube did not return a video id.", retryable=False)
        return {"remote_id": video_id, "url": f"https://youtube.com/shorts/{video_id}"}
    if put.status_code == 429 or put.status_code >= 500:
        raise PublishError("YouTube upload was interrupted — will retry.", retryable=True)
    raise PublishError(f"YouTube rejected the video upload (HTTP {put.status_code}).", retryable=False)


# ── Instagram ───────────────────────────────────────────────────────────────

def _publish_instagram(conn_row: dict, tokens: dict, seo: dict, video_path: Path) -> dict:
    meta = connections.connection_meta(conn_row)
    ig_user_id = str(meta.get("ig_user_id") or "")
    page_token = str(tokens.get("page_token") or "")
    if not ig_user_id or not page_token:
        raise PublishError("Instagram account is not fully connected — reconnect it in Connections.", retryable=False)

    public_base = config.public_media_base_url()
    if not public_base:
        raise PublishError(
            "Instagram automated posting needs a public video URL. Set PUBLIC_MEDIA_BASE_URL in .env "
            "to a public HTTPS base that serves your videos/ folder, or use the Copy-Paste & Save flow.",
            retryable=False,
        )
    try:
        rel = video_path.resolve().relative_to(config.videos_dir()).as_posix()
    except ValueError as exc:
        raise PublishError("Video path is outside the media folder.", retryable=False) from exc
    video_url = f"{public_base}/{rel}"

    caption = str(seo.get("caption") or "").strip()
    tags = [str(t).lstrip("#") for t in (seo.get("tags") or [])][:8]
    hashtag_line = " ".join("#" + t for t in tags)
    if hashtag_line and hashtag_line.split()[0] not in caption:
        caption = (caption + "\n\n" + hashtag_line).strip()
    caption = caption[:2200]

    try:
        with httpx.Client(timeout=60.0) as client:
            created = client.post(
                f"{connections.GRAPH}/{ig_user_id}/media",
                data={
                    "media_type": "REELS",
                    "video_url": video_url,
                    "caption": caption,
                    "share_to_feed": "true",
                    "access_token": page_token,
                },
            )
            if created.status_code != 200:
                message, code = _graph_error(created)
                if code in (190, 102) or created.status_code == 401:
                    raise PublishError("Instagram authorization expired — reconnect Instagram in Connections.", retryable=False)
                if created.status_code == 429 or created.status_code >= 500:
                    raise PublishError("Instagram is rate limiting or unavailable — will retry.", retryable=True)
                raise PublishError("Instagram rejected the reel: " + (message or f"HTTP {created.status_code}"), retryable=False)
            creation_id = str((created.json() or {}).get("id") or "")
            if not creation_id:
                raise PublishError("Instagram did not return a container id.", retryable=False)

            finished = False
            last_status = ""
            for _ in range(45):
                poll = client.get(
                    f"{connections.GRAPH}/{creation_id}",
                    params={"fields": "status_code,status", "access_token": page_token},
                )
                if poll.status_code != 200:
                    message, code = _graph_error(poll)
                    if code in (190, 102):
                        raise PublishError("Instagram authorization expired — reconnect Instagram in Connections.", retryable=False)
                    raise PublishError("Instagram container status could not be read: " + (message or f"HTTP {poll.status_code}"), retryable=False)
                payload = poll.json() or {}
                status_code = str(payload.get("status_code") or "").upper()
                last_status = str(payload.get("status") or "").lower()
                if status_code == "FINISHED":
                    finished = True
                    break
                if status_code in {"ERROR", "EXPIRED"}:
                    raise PublishError("Instagram could not process the video" + (f" ({last_status})" if last_status else "") + ".", retryable=False)
                time.sleep(4)
            if not finished:
                raise PublishError("Instagram is still processing the video. It will be retried shortly.", retryable=True)

            published = client.post(
                f"{connections.GRAPH}/{ig_user_id}/media_publish",
                data={"creation_id": creation_id, "access_token": page_token},
            )
            if published.status_code != 200:
                message, code = _graph_error(published)
                if code in (190, 102):
                    raise PublishError("Instagram authorization expired — reconnect Instagram in Connections.", retryable=False)
                if published.status_code == 429 or published.status_code >= 500:
                    raise PublishError("Instagram is rate limiting or unavailable — will retry.", retryable=True)
                raise PublishError("Instagram could not publish the reel: " + (message or f"HTTP {published.status_code}"), retryable=False)
            media_id = str((published.json() or {}).get("id") or "")
            if not media_id:
                raise PublishError("Instagram did not return a media id.", retryable=False)
            url = "https://www.instagram.com/"
            try:
                link = client.get(
                    f"{connections.GRAPH}/{media_id}",
                    params={"fields": "permalink", "access_token": page_token},
                )
                if link.status_code == 200:
                    url = str((link.json() or {}).get("permalink") or url)
            except httpx.HTTPError:
                pass
            return {"remote_id": media_id, "url": url}
    except httpx.HTTPError as exc:
        raise PublishError("Network error while publishing to Instagram — will retry.", retryable=True) from exc


# ── Entry point ─────────────────────────────────────────────────────────────

def publish_project(platform: str, conn_row: dict | None, project: dict, seo: dict) -> dict:
    if not conn_row:
        raise PublishError("The connected account was removed.", retryable=False)
    if int(conn_row["user_id"]) != int(project["user_id"]):
        raise PublishError("Connection does not belong to this project.", retryable=False)
    if conn_row.get("status") != "connected":
        raise PublishError("The connected account is not eligible for automated publishing.", retryable=False)
    pkg_rel = project.get("package_path")
    version = project.get("version")
    if not pkg_rel:
        raise PublishError("Final package folder is missing.", retryable=False)
    try:
        video_path = security.safe_resolve_under(config.videos_dir(), Path(pkg_rel) / f"draft_v{version}.mp4")
    except security.ValidationError as exc:
        raise PublishError("Video file is outside the media directory.", retryable=False) from exc
    if not video_path.is_file():
        raise PublishError("Approved video file is missing on disk.", retryable=False)

    tokens = connections.connection_tokens(conn_row)
    if platform == "youtube":
        if conn_row.get("provider") != "youtube":
            raise PublishError("This mapping points to a non-YouTube connection.", retryable=False)
        return _publish_youtube(project, seo, video_path, tokens)
    if platform == "instagram":
        if conn_row.get("provider") != "meta":
            raise PublishError("This mapping points to a non-Instagram connection.", retryable=False)
        return _publish_instagram(conn_row, tokens, seo, video_path)
    raise PublishError("Unknown publishing platform.", retryable=False)
