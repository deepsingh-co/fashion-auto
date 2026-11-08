"""Direct publishers: Instagram Reels + YouTube Shorts."""
import time
import uuid
from pathlib import Path

import requests

from . import config as C

# ---------------------------------------------------------------------------
# Instagram (proven resumable-upload flow)
# ---------------------------------------------------------------------------
def _ig_create_container(ig_user_id, token, api_version, caption):
    url = f"https://graph.facebook.com/{api_version}/{ig_user_id}/media"
    r = requests.post(
        url,
        headers={"Authorization": f"Bearer {token}"},
        data={
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": caption,
            "is_ai_generated": "true",
        },
        timeout=60,
    )
    j = r.json()
    if "id" not in j:
        raise RuntimeError(f"IG container failed: {r.status_code} {j}")
    return j["id"]


def _ig_upload(container_id, video_path, token, api_version="v23.0"):
    url = f"https://rupload.facebook.com/ig-api-upload/{api_version}/{container_id}"
    data = Path(video_path).read_bytes()
    r = requests.post(
        url,
        headers={
            "Authorization": f"OAuth {token}",
            "offset": "0",
            "file_size": str(len(data)),
            "Content-Type": "application/octet-stream",
        },
        data=data,
        timeout=900,
    )
    if not r.json().get("success", False):
        raise RuntimeError(f"IG upload failed: {r.status_code} {r.text}")


def _ig_wait_ready(container_id, token, api_version, max_wait=600):
    url = f"https://graph.facebook.com/{api_version}/{container_id}"
    deadline = time.time() + max_wait
    while time.time() < deadline:
        r = requests.get(url, headers={"Authorization": f"Bearer {token}"},
                         params={"fields": "status_code", "access_token": token}, timeout=60)
        status = r.json().get("status_code")
        if status == "FINISHED":
            return True
        if status in ("EXPIRED", "ERROR"):
            raise RuntimeError(f"IG container {status}")
        time.sleep(15)
    raise RuntimeError("IG container not ready in 10 min")


def _ig_publish(ig_user_id, container_id, token, api_version):
    url = f"https://graph.facebook.com/{api_version}/{ig_user_id}/media_publish"
    r = requests.post(
        url,
        headers={"Authorization": f"Bearer {token}"},
        data={"creation_id": container_id},
        timeout=60,
    )
    j = r.json()
    if "id" not in j:
        raise RuntimeError(f"IG publish failed: {r.status_code} {j}")
    return j["id"]


def post_to_instagram(video_path: str, caption: str, cfg: dict) -> str:
    """Post a local video as IG Reel. Returns media id."""
    cfg_ig = {
        "ig_user_id": cfg["ig_user_id"],
        "ig_access_token": cfg["ig_access_token"],
        "ig_api_version": cfg.get("ig_api_version", "v23.0"),
    }
    cid = _ig_create_container(cfg_ig["ig_user_id"], cfg_ig["ig_access_token"],
                               cfg_ig["ig_api_version"], caption)
    _ig_upload(cid, video_path, cfg_ig["ig_access_token"], cfg_ig["ig_api_version"])
    _ig_wait_ready(cid, cfg_ig["ig_access_token"], cfg_ig["ig_api_version"])
    return _ig_publish(cfg_ig["ig_user_id"], cid, cfg_ig["ig_access_token"], cfg_ig["ig_api_version"])


# ---------------------------------------------------------------------------
# YouTube Shorts (OAuth 2.0, resumable upload)
# ---------------------------------------------------------------------------
def yt_oauth_url(client_id: str, redirect_uri: str = "http://localhost:8765/api/auth/yt/callback") -> str:
    """Build Google OAuth consent URL for YouTube upload scope."""
    import urllib.parse
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "https://www.googleapis.com/auth/youtube.upload",
        "access_type": "offline",
        "prompt": "consent",
    }
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(params)


def yt_exchange_code(client_id: str, client_secret: str, code: str,
                     redirect_uri: str = "http://localhost:8765/api/auth/yt/callback") -> dict:
    """Exchange OAuth code for access + refresh tokens."""
    import urllib.request
    import json as _json
    data = urllib.parse.urlencode({
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    }).encode()
    req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return _json.loads(resp.read().decode())


def yt_refresh_access_token(client_id: str, client_secret: str, refresh_token: str) -> dict:
    import urllib.request
    import json as _json
    data = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return _json.loads(resp.read().decode())


def post_to_youtube(video_path: str, title: str, description: str, cfg: dict, state: dict) -> str:
    """
    Upload to YouTube as Short (vertical <= 60s, #Shorts in title/description).
    Requires valid OAuth tokens in state['youtube'].
    Returns YouTube video id.
    """
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    yt_state = state.get("youtube", {})
    creds = Credentials(
        token=yt_state.get("access_token"),
        refresh_token=yt_state.get("refresh_token"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=cfg.get("youtube_client_id"),
        client_secret=cfg.get("youtube_client_secret"),
    )

    # Auto-refresh if expired
    if creds.expired and creds.refresh_token:
        creds.refresh(requests.Request())
        yt_state["access_token"] = creds.token
        C.save_state(state)

    youtube = build("youtube", "v3", credentials=creds)

    request = youtube.videos().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title": title + " #Shorts",
                "description": description + "\n\n#Shorts #Fashion #Reels",
                "tags": ["shorts", "fashion", "reels", "unboxing"],
            },
            "status": {
                "privacyStatus": "public",
                "madeForKids": False,
                "selfDeclaredMadeForKids": False,
            },
        },
        media_body=MediaFileUpload(video_path, chunksize=-1, resumable=True),
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            C.log(f"[yt] upload {int(status.progress() * 100)}%")

    video_id = response["id"]
    C.log(f"[yt] uploaded: https://youtu.be/{video_id}")
    return video_id


def post_clip(clip_path: str, caption: str, cfg: dict, state: dict,
              post_ig: bool = True, post_yt: bool = False) -> dict:
    """Post one clip to selected platforms. Returns results dict."""
    result = {"clip": clip_path, "ig": None, "yt": None}

    if post_ig:
        try:
            media_id = post_to_instagram(clip_path, caption, cfg)
            result["ig"] = {"ok": True, "media_id": media_id}
            C.log(f"[post] IG published {media_id}")
        except Exception as e:
            result["ig"] = {"ok": False, "error": str(e)}
            C.log(f"[post] IG FAIL: {e}")

    if post_yt:
        try:
            yt_id = post_to_youtube(clip_path, caption[:80], caption, cfg, state)
            result["yt"] = {"ok": True, "video_id": yt_id,
                            "url": f"https://youtu.be/{yt_id}"}
        except Exception as e:
            result["yt"] = {"ok": False, "error": str(e)}
            C.log(f"[post] YT FAIL: {e}")

    return result
