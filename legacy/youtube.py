"""YouTube Shorts uploading via YouTube Data API v3 (OAuth refresh token)."""
import time
from pathlib import Path

import requests

OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
YT_UPLOAD_INIT = "https://www.googleapis.com/upload/youtube/v3/videos"


def get_access_token(client_id, client_secret, refresh_token):
    r = requests.post(OAUTH_TOKEN_URL, data={
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }, timeout=60)
    j = r.json()
    if "access_token" not in j:
        raise RuntimeError(f"Token refresh failed: {j}")
    return j["access_token"]


def init_upload(access_token, title, description, tags):
    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": "26",  # Howto & Style
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }
    r = requests.post(
        YT_UPLOAD_INIT,
        params={"uploadType": "resumable", "part": "snippet,status"},
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
        },
        json=body,
        timeout=60,
    )
    if r.status_code not in (200, 201):
        raise RuntimeError(f"YouTube init failed: {r.status_code} {r.text[:500]}")
    return r.headers["Location"]


def upload_bytes(upload_url, video_path, access_token, chunk_mb=8):
    video_path = Path(video_path)
    total = video_path.stat().st_size
    pos = 0
    chunk = chunk_mb * 1024 * 1024
    with open(video_path, "rb") as f:
        while pos < total:
            f.seek(pos)
            data = f.read(min(chunk, total - pos))
            last = (pos + len(data)) >= total
            r = requests.put(
                upload_url,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Length": str(len(data)),
                    "Content-Range": f"bytes {pos}-{pos + len(data) - 1}/{total}",
                },
                data=data,
                timeout=600 if last else 120,
            )
            if r.status_code in (200, 201):
                return r.json()
            if r.status_code in (308, 429):
                rng = r.headers.get("Range")
                pos = int(rng.split("-")[1]) + 1 if rng else pos
                time.sleep(2)
                continue
            if r.status_code >= 500:
                time.sleep(5)
                continue
            raise RuntimeError(f"YouTube upload failed: {r.status_code} {r.text[:500]}")
    raise RuntimeError("Upload loop abnormally ended")


def upload_short(video_path, title, description, cfg, tags=None):
    print(f"  [yt] YouTube pe Shorts upload ho rahi hai: {Path(video_path).name}")
    token = get_access_token(cfg["youtube_client_id"], cfg["youtube_client_secret"], cfg["yt_refresh_token"])
    url = init_upload(token, title[:95], description, tags or ["shorts", "fashion", "outfit"])
    j = upload_bytes(url, video_path, token)
    print(f"  [yt] PUBLISHED! video id: {j.get('id')}")
    return j.get("id")
