"""Hinglish caption generator - template based (free, no API needed)."""
import random

from . import config as C

HOOKS = [
    "Ye outfit dekhte hi kharid le yrr 🔥",
    "Aapke wardrobe me ye collection hona chahiye 💫",
    "Kanha ki asli look ye hai 😍",
    "Order me aaya naya outfit — live check 📦",
    "Kya aapko ye style pasand aayega? 👀",
    "Naya haul aaya hai ghar — pehle main dhundu 😄",
    "Ye dekho kitna sundar hai yaar ✨",
    "Shopping ka pyaar = ye parcel 💖",
]

CTAS = [
    "Save karo & apne bhai-behen ko share karo 🙌",
    "DM 'SHOP' for details 🛍️",
    "Follow @kanurol for daily fashion ✨",
    "Comment me batao kaunsa style zyada pasand aaya 👇",
]


def generate(item_hint: str = "") -> str:
    cfg = C.load()
    tags = " ".join(cfg.get("hashtags", [])[:8])
    hook = random.choice(HOOKS)
    cta = random.choice(CTAS)
    item = f"{item_hint} " if item_hint else ""
    return f"{hook}\n\n{item}#reels #fashion #style\n\n{cta}\n\n{tags}"


def hints_for_gender(gender: str) -> str:
    return {
        "girls": "Girl's ethnic outfit",
        "boys": "Men's ethnic kurta collection",
    }.get(gender, "New fashion drop")
