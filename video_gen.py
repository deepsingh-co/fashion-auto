"""Gemini Omni Flash video generation (text/image -> video) via REST."""
import base64
import io
import json
import os
import time
from pathlib import Path

import requests

API_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


def build_prompt(outfit, gender, scene_no=1, total_scenes=1):
    """Fashion reel prompt banao - outfit description + vibe + cinematic details."""
    who = "young Indian female fashion model" if gender == "girls" else "young Indian male fashion model"
    desc = outfit["description"]
    vibe = outfit.get("vibe", "stylish modern aesthetic")
    scenes = [
        "full body shot, model walks slowly towards camera revealing the outfit, confident stride",
        "medium close-up shot, model poses shifting weight on one hip, hand gently adjusting the collar, outfit details highlighted by soft light",
        "slow motion spin, model turns gracefully showing the outfit from all angles, hair and fabric flowing",
        "close-up pan across fabric texture and accessories, then tilt up to model's stylish face",
    ]
    shot = scenes[(scene_no - 1) % len(scenes)]

    return (
        f"Cinematic vertical fashion reel, {who} wearing {desc}. "
        f"Shot {scene_no} of {total_scenes}: {shot}. "
        f"Setting and mood: {vibe}. "
        "Professional fashion cinematography, shallow depth of field, crisp details, "
        "soft flattering key light, flattering color grade, smooth stabilized camera movement, "
        "no visible text or logos in frame, upbeat modern energy, photorealistic, 4K looks."
    )


def generate_video(outfit, gender, api_key, model, out_path, resolution="720p",
                   aspect_ratio="9:16", image_path=None, max_wait=900):
    """Ek video clip generate karo. image_path do to apne kapdo ki photo reference banegi."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    prompt = build_prompt(outfit, gender)
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    input_items = []
    if image_path:
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        mime = "image/png" if str(image_path).lower().endswith(".png") else "image/jpeg"
        input_items.append({"type": "image", "data": b64, "mime_type": mime})
        prompt += " Use the attached image as the clothing reference: the model must wear this exact outfit."
    input_items.append({"type": "text", "text": prompt})

    body = {
        "model": model,
        "input": input_items,
        "response_format": {
            "type": "video",
            "aspect_ratio": aspect_ratio,
            "resolution": resolution,
        },
        "generation_config": {"video_config": {"task": "reference_to_video" if image_path else "text_to_video"}},
    }

    print(f"  [video] Generating -> {out_path.name} ...")
    r = requests.post(API_URL, headers=headers, json=body, timeout=120)
    if r.status_code != 200:
        raise RuntimeError(f"API error {r.status_code}: {r.text[:1000]}")

    data = r.json()
    if data.get("status") == "pending":
        # lambi generation - poll karte raho
        iid = data["id"]
        poll_url = f"{API_URL}/{iid}"
        deadline = time.time() + max_wait
        while time.time() < deadline:
            time.sleep(10)
            pr = requests.get(poll_url, headers=headers, timeout=60)
            if pr.status_code != 200:
                continue
            data = pr.json()
            if data.get("status") in ("completed", "failed", "cancelled"):
                break
        if data.get("status") != "completed":
            raise RuntimeError(f"Video generation {data.get('status')}: {json.dumps(data)[:800]}")

    # REST me video base64 steps -> model_output me milta hai
    video_b64 = extract_video_b64(data)
    if not video_b64:
        raise RuntimeError(f"Video data nahi mila. Response: {json.dumps(data)[:1200]}")

    out_path.write_bytes(base64.b64decode(video_b64))
    print(f"  [video] Saved: {out_path} ({out_path.stat().st_size / 1e6:.1f} MB)")
    return out_path


def extract_video_b64(interaction):
    """Interaction response se base64 video data nikalo."""
    for step in interaction.get("steps", []):
        if step.get("type") == "model_output":
            for content in step.get("content", []):
                if content.get("type") == "video" and content.get("data"):
                    return content["data"]
    return None


def stitch_clips(clip_paths, out_path, ffmpeg="ffmpeg"):
    """Multiple clips ko concatenate karo (ffmpeg available ho to)."""
    import shutil
    if shutil.which(ffmpeg) is None:
        print("  [stitch] ffmpeg nahi mila - sirf pehla clip use hoga")
        return clip_paths[0]
    lst = out_path.with_suffix(".txt")
    with open(lst, "w", encoding="utf-8") as f:
        for p in clip_paths:
            f.write(f"file '{Path(p).resolve()}'\n")
    cmd = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out_path)]
    import subprocess
    proc = subprocess.run(cmd, capture_output=True, text=True)
    lst.unlink(missing_ok=True)
    if proc.returncode != 0:
        print(f"  [stitch] ffmpeg failed: {proc.stderr[-300:]} - pehla clip use hoga")
        return clip_paths[0]
    return out_path
