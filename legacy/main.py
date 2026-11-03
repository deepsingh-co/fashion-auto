"""Daily fashion reel automation - video generate -> YouTube Shorts + Instagram Reels post.

Usage:
  python main.py             # normal run (video banao + post karo)
  python main.py --draft     # sirf video banao, post mat karo (testing)
  python main.py --gender girls   # force girls outfit (default: alternate)
  python main.py --image photo.jpg # apne kapde ki photo reference ke saath
"""
import argparse
import json
import random
import sys
import time
from datetime import datetime
from pathlib import Path

# Windows console emoji-safe
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import video_gen
import instagram
import youtube

BASE = Path(__file__).parent
LOGS = BASE / "logs"
VIDEODIR = BASE / "videos"
CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
CATALOG = json.loads((BASE / "catalog.json").read_text(encoding="utf-8"))
POSTED = BASE / "posted.json"

HOOKS = [
    "POV: teri wardrobe mein ye look missing hai 😍",
    "Is outfit pe comments mein 'SOLD' likho 🥵",
    "Stop scrolling! Ye dekho kitna sundar lag raha hai ✨",
    "Diff aaya mujhe? Ya double tap hi kaafi hai? 💫",
    "Velocity check: this outfit is going VIRAL today 🔥",
    "New arrival alert! Drop ho gaya hai 🚨",
    "1st impression is the last impression… kya lagta hai? 👀",
    "Budget-friendly + premium look = full paisa vasool 💯",
]


def load_posted():
    if POSTED.exists():
        return json.loads(POSTED.read_text(encoding="utf-8"))
    return []


def save_posted(entry):
    entries = load_posted()
    entries.append(entry)
    POSTED.write_text(json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf-8")


def pick_gender(newest_first=False):
    """Runs ko alternate karo: pehli baar girls, fir boys, fir girls..."""
    entries = load_posted()
    if not entries:
        return "girls"
    last = entries[-1]["gender"]
    return "boys" if last == "girls" else "girls"


def pick_outfit(gender, used_names):
    items = CATALOG[gender]
    fresh = [o for o in items if o["name"] not in used_names]
    pool = fresh if fresh else items  # sab use ho gaye to reset
    return random.choice(pool)


def build_caption(outfit, hook, gender):
    emoji = "🧿🤎" if gender == "boys" else "🌸✨"
    parts = [
        hook,
        f"",
        f"{outfit['name']} {emoji}",
        f"{CFG['brand_name']} | {CFG['cta_line']}",
        f"",
        CFG["hashtags"],
    ]
    return "\n".join(parts)


def build_title(outfit, gender, hook):
    label = "Boys" if gender == "boys" else "Girls"
    tag = random.choice(["#shorts", "#viralshorts", "#fashionshorts"])
    return f"{outfit['name']} | {CFG['brand_name']} {label} Fashion {tag}"


def run_once(args):
    started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    gender = args.gender or pick_gender()
    used = {e["outfit"] for e in load_posted()}
    outfit = pick_outfit(gender, used)
    hook = random.choice(HOOKS)
    print(f"\n=== [{started}] {gender.upper()} : {outfit['name']} ===")
    print(f"Hook: {hook}")

    # 1) Video generate (1-several clips stitched)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    stems = []
    clips = []
    for i in range(1, max(1, CFG.get("clips_per_video", 1)) + 1):
        clip_path = VIDEODIR / f"{ts}_{gender}_clip{i}.mp4"
        try:
            video_gen.generate_video(
                outfit, gender,
                api_key=CFG["gemini_api_key"],
                model=CFG["gemini_model"],
                out_path=str(clip_path),
                resolution=CFG.get("resolution", "720p"),
                aspect_ratio=CFG.get("aspect_ratio", "9:16"),
                image_path=args.image if i == 1 else None,
            )
            clips.append(clip_path)
        except Exception as e:
            print(f"  [warn] clip {i} failed: {e}")

    if not clips:
        raise RuntimeError("Koi bhi clip generate nahi hui - dekho logs")
    if len(clips) == 1:
        final_video = clips[0]
    else:
        final_video = video_gen.stitch_clips(clips, VIDEODIR / f"{ts}_{gender}_final.mp4")

    # 2) Post
    caption = build_caption(outfit, hook, gender)
    title = build_title(outfit, gender, hook)
    desc = caption + "\n\n#shorts"
    result = {}
    if not args.draft:
        if cfg_ready("/youtube_client_id"):
            try:
                result["youtube_id"] = youtube.upload_short(final_video, title, desc, CFG)
            except Exception as e:
                print(f"  [yt] FAILED: {e}")
        if cfg_ready("/ig_user_id"):
            try:
                result["ig_media_id"] = instagram.post_reel(final_video, caption, CFG)
            except Exception as e:
                print(f"  [ig] FAILED: {e}")

    # 3) Log
    entry = {
        "time": started,
        "gender": gender,
        "outfit": outfit["name"],
        "hook": hook,
        "video": str(final_video),
        "draft": bool(args.draft),
        "youtube_id": result.get("youtube_id"),
        "ig_media_id": result.get("ig_media_id"),
    }
    save_posted(entry)
    print("=== DONE ===\n")
    if args.draft:
        print("--- DRAFT MODE: post nahi hua, sirf video banaya. Quality check karo, fir --draft hatake dubara chalao.")


def cfg_ready(key):
    """config.json me field bhara hua hai kya (YAHAN... placeholder hona nahi chahiye)."""
    val = CFG
    for part in key.strip("/").split("/"):
        val = val.get(part)
    return isinstance(val, str) and val.strip() and not val.startswith("YAHAN")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", action="store_true", help="sirf video banao, post mat karo")
    ap.add_argument("--gender", choices=["boys", "girls"], help="force gender")
    ap.add_argument("--image", help="pehle clip ke liye kapdon ki reference photo")
    args = ap.parse_args()

    LOGS.mkdir(exist_ok=True)
    try:
        run_once(args)
    except Exception as e:
        with open(LOGS / "errors.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now()} | {type(e).__name__}: {e}\n")
        print(f"FATAL: {e}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
