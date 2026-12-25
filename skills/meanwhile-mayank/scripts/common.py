"""Shared helpers for the hinglish-explainer-video engine."""
import os, re, json, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(os.path.dirname(HERE), "assets", "fonts")

FONTS = {
    "anton": "Anton-Regular.ttf",
    "bebas": "BebasNeue-Regular.ttf",
    "oswald": "Oswald-VF.ttf",
    "inter": "Inter.ttf",
}

RATIOS = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
}


def font_path(name):
    name = (name or "anton").lower()
    f = FONTS.get(name, name)
    p = f if os.path.isabs(f) else os.path.join(FONT_DIR, f)
    if not os.path.exists(p):
        p = os.path.join(FONT_DIR, FONTS["anton"])
    return p


def hex2rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def ease_in_out(t):
    t = clamp(t)
    return 0.5 - 0.5 * math.cos(math.pi * t)


def ease_out(t, p=3):
    t = clamp(t)
    return 1 - (1 - t) ** p


def ease_in(t, p=3):
    t = clamp(t)
    return t ** p


def ease_out_back(t, s=1.6):
    t = clamp(t)
    t -= 1
    return t * t * ((s + 1) * t + s) + 1


def norm_word(w):
    w = w.lower()
    w = re.sub(r"[^a-z0-9%°]+", "", w)
    return w


def words_of(text):
    return [w for w in re.split(r"\s+", text.strip()) if norm_word(w)]


def load_json(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(p, d):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)


def audio_duration(path):
    import subprocess
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", path], capture_output=True, text=True).stdout
    return float(out.strip())


def read_audio(path, sr=48000, mono=False):
    """Decode any audio/video file to float32 numpy (n, ch) via ffmpeg."""
    import subprocess
    ch = 1 if mono else 2
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", str(ch),
                          "-ar", str(sr), "-"], capture_output=True).stdout
    a = np.frombuffer(raw, dtype=np.float32).copy()
    return a.reshape(-1, ch)


def write_wav(path, a, sr=48000):
    import wave
    a = np.asarray(a, dtype=np.float32)
    if a.ndim == 1:
        a = a[:, None]
    pcm = (np.clip(a, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(a.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
