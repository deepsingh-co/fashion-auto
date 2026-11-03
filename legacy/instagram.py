"""Instagram Reels posting - resumable local upload (no public hosting needed)."""
import os
import time
from pathlib import Path

import requests


def create_container(ig_user_id, token, api_version, caption):
    url = f"https://graph.facebook.com/{api_version}/{ig_user_id}/media"
    r = requests.post(
        url,
        headers={"Authorization": f"Bearer {token}"},
        data={
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": caption,
            "is_ai_generated": "true",  # AI content transparency
        },
        timeout=60,
    )
    j = r.json()
    if "id" not in j:
        raise RuntimeError(f"Container create failed: {r.status_code} {j}")
    return j["id"]


def upload_video_file(container_id, video_path, token, api_version="v23.0"):
    url = f"https://rupload.facebook.com/ig-api-upload/{api_version}/{container_id}"
    with open(video_path, "rb") as f:
        data = f.read()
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
    j = r.json()
    if not j.get("success", False):
        raise RuntimeError(f"Video upload failed: {r.status_code} {j}")
    return j


def wait_until_ready(container_id, token, api_version, max_wait=600):
    url = f"https://graph.facebook.com/{api_version}/{container_id}"
    deadline = time.time() + max_wait
    while time.time() < deadline:
        r = requests.get(url, headers={"Authorization": f"Bearer {token}"},
                         params={"fields": "status_code", "access_token": token}, timeout=60)
        status = r.json().get("status_code")
        print(f"  [ig] container status: {status}")
        if status == "FINISHED":
            return True
        if status in ("EXPIRED", "ERROR"):
            raise RuntimeError(f"Container {status}")
        time.sleep(15)
    raise RuntimeError("Container 10 min me ready nahi hua")


def publish(ig_user_id, container_id, token, api_version):
    url = f"https://graph.facebook.com/{api_version}/{ig_user_id}/media_publish"
    r = requests.post(
        url,
        headers={"Authorization": f"Bearer {token}"},
        data={"creation_id": container_id},
        timeout=60,
    )
    j = r.json()
    if "id" not in j:
        raise RuntimeError(f"Publish failed: {r.status_code} {j}")
    return j["id"]


def post_reel(video_path, caption, cfg):
    """Pura flow: container -> upload -> ready -> publish."""
    video_path = Path(video_path)
    print(f"  [ig] Instagram pe Reel post ho rahi hai: {video_path.name}")
    cid = create_container(cfg["ig_user_id"], cfg["ig_access_token"], cfg["ig_api_version"], caption)
    print(f"  [ig] container id: {cid}")
    upload_video_file(cid, video_path, cfg["ig_access_token"], cfg["ig_api_version"])
    print("  [ig] upload done, processing...")
    wait_until_ready(cid, cfg["ig_access_token"], cfg["ig_api_version"])
    media_id = publish(cfg["ig_user_id"], cid, cfg["ig_access_token"], cfg["ig_api_version"])
    print(f"  [ig] PUBLISHED! media id: {media_id}")
    return media_id
