"""One-time test: post the generated fashion clip reel to @kanurol via Graph API."""
import sys
import time
from pathlib import Path

sys.path.insert(0, r"C:\fashion-auto")
import instagram  # noqa: E402

from pathlib import Path as _P
import json

cfg = json.loads(_P(r"C:\fashion-auto\config.json").read_text(encoding="utf-8"))

CAPTION = (
    "✨ Naya Style Alert! AI ne banaya ye stunning outfit look 🔥\n"
    "(ye reel AI-generated hai)\n"
    "Sasta, trendy aur bilkul your vibe 💃\n\n"
    "Order karne ke liye DM karo 💬 ya bio link pe click karo!\n"
    + cfg.get("hashtags", "")
)

VIDEO = Path(r"C:\fashion-auto\videos\fashion_clip_girls.mp4")
assert VIDEO.exists(), f"video nahi mila: {VIDEO}"

print("[test] Caption preview:")
print(CAPTION[:200])
print()

media_id = instagram.post_reel(VIDEO, CAPTION, cfg)
print(f"[test] DONE! Reel live hai: https://instagram.com/reel/media_{media_id}")
print(f"[test] Profile: https://instagram.com/{cfg.get('ig_username', 'kanurol')}")
