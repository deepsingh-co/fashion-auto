#!/usr/bin/env python3
"""make_cards.py - renders the non-AI shots of a documentary.md (maps, diagrams, number cards, text cards)
as ready video files, in the same dark look as the AI clips. Part of the ast-ai-documentary skill.

Pure Python: numpy + Pillow. Writes MP4 with ffmpeg when it is there (else OpenCV, else PNG frames).

  python make_cards.py documentary.md --out clips            # every shot listed in ## CARDS
  python make_cards.py documentary.md --out clips --only 4,8 # just these shots
  python make_cards.py --sheet clips                         # contact sheet of all shot_*.mp4 in a folder

## CARDS lines in documentary.md (one per non-AI shot; keys are separated by " | "):
  4: map | places=भोपाल:23.259,77.413*;फ़ैक्ट्री:23.280,77.410! | zoom=out | caption=5 लाख+
  8: boxes | n=5 | title=5 बचाव
  16: words | items=कर्मचारी?;मशीनें?;कंपनी? | hot=3
  30: type | text="Everything is OK" | sub=फ़ैक्ट्री का जवाब
See reference.md section 6 for every kind and key.
"""
import glob
import math
import os
import re
import shutil
import subprocess
import sys

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, features
except ImportError:
    sys.exit("Needs numpy and Pillow:  pip install numpy pillow")

W, H, FPS = 1280, 720, 30
BG = (11, 22, 38)
WHITE = (240, 236, 228)
GOLD = (232, 176, 75)
RED = (215, 38, 61)
GREY = (150, 160, 175)
SKY = (120, 160, 205)
HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- fonts
FONT_CANDIDATES = [
    (os.path.join(HERE, "fonts", "NotoSansDevanagari-Bold.ttf"), 0),
    ("/System/Library/Fonts/Kohinoor.ttc", 3),                       # macOS: Kohinoor Devanagari Bold
    ("/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc", 1),
    ("C:/Windows/Fonts/NirmalaB.ttf", 0), ("C:/Windows/Fonts/Nirmala.ttf", 0),
]
FONT_GLOBS = ["/usr/share/fonts/**/NotoSansDevanagari*Bold*.*", "/usr/share/fonts/**/NotoSansDevanagari*.*",
              "/usr/share/fonts/**/Lohit-Devanagari*.ttf", "/usr/share/fonts/**/*Devanagari*.tt*",
              os.path.expanduser("~/Library/Fonts/*Devanagari*.tt*"), os.path.expanduser("~/.fonts/**/*Devanagari*.tt*")]
_font_path = None
_cache = {}
LAYOUT = ImageFont.Layout.RAQM if features.check("raqm") else ImageFont.Layout.BASIC


def find_font(user=None):
    global _font_path
    cands = []
    if user:
        cands.append((user, 0))
    if os.environ.get("DOC_FONT"):
        cands.append((os.environ["DOC_FONT"], 0))
    cands += FONT_CANDIDATES
    for g in FONT_GLOBS:
        cands += [(p, 0) for p in sorted(glob.glob(g, recursive=True))]
    for path, idx in cands:
        if os.path.exists(path):
            try:
                ImageFont.truetype(path, 20, index=idx)
                _font_path = (path, idx)
                return _font_path
            except OSError:
                continue
    sys.exit("No Hindi (Devanagari) font found. Colab / Linux:  !apt-get -qq install fonts-noto-core   "
             "or pass --font /path/to/NotoSansDevanagari-Bold.ttf")


def font(size):
    if size not in _cache:
        _cache[size] = ImageFont.truetype(_font_path[0], size, index=_font_path[1], layout_engine=LAYOUT)
    return _cache[size]


# ---------------------------------------------------------------- helpers
def ease(t0, t1, t):
    if t <= t0:
        return 0.0
    if t >= t1:
        return 1.0
    x = (t - t0) / (t1 - t0)
    return x * x * (3 - 2 * x)


def rgba(c, a):
    return (c[0], c[1], c[2], int(max(0, min(1, a)) * 255))


def make_bg():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2)
    vig = np.clip(1.15 - 0.55 * d ** 1.6, 0.25, 1.15)
    base = np.array(BG, np.float32)[None, None, :] * vig[..., None]
    glow = np.exp(-(((x - W * 0.5) / (W * 0.45)) ** 2 + ((y - H * 0.42) / (H * 0.5)) ** 2))[..., None]
    base += glow * np.array([14, 18, 26], np.float32)
    return base, vig


BASE, VIG = make_bg()
RNG = np.random.default_rng(7)


def new_frame():
    return Image.fromarray(np.clip(BASE, 0, 255).astype(np.uint8)).convert("RGBA")


def finish(img):
    a = np.asarray(img.convert("RGB"), np.float32)
    a = a * VIG[..., None] ** 0.35 + RNG.normal(0, 3.2, (H, W, 1))
    return np.clip(a, 0, 255).astype(np.uint8)


def text(img, s, size, xy, color=WHITE, alpha=1.0, anchor="mm", dy=0.0, scale=1.0):
    if alpha <= 0.01 or not s:
        return
    f = font(max(8, int(size * scale)))
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = xy[0], xy[1] + dy
    d.text((x + 3, y + 4), s, font=f, fill=(0, 0, 0, int(150 * alpha)), anchor=anchor)
    d.text((x, y), s, font=f, fill=rgba(color, alpha), anchor=anchor)
    img.alpha_composite(layer)


def pop(t, t0, dur=0.45):
    """alpha, y-offset, scale for an element appearing at t0"""
    a = ease(t0, t0 + dur, t)
    return a, (1 - a) * 24, 0.92 + 0.08 * a


def caption(img, kv, t):
    if kv.get("caption"):
        a, dy, _ = pop(t, 0.35)
        text(img, kv["caption"], 64, (80, 70), GOLD, a, anchor="la", dy=dy)


# ---------------------------------------------------------------- card kinds
def k_words(img, kv, t, D):
    items = [s.strip() for s in kv.get("items", "").split(";") if s.strip()]
    hot = {int(x) for x in kv.get("hot", "").split(",") if x.strip().isdigit()}
    n = max(1, len(items))
    step = min(0.9, D * 0.6 / n)
    size = int(kv.get("size", 84 if n <= 3 else 64))
    gap = size * 1.35
    y0 = H / 2 - gap * (n - 1) / 2
    for i, s in enumerate(items):
        a, dy, sc = pop(t, 0.2 + i * step)
        text(img, s, size, (W / 2, y0 + i * gap), GOLD if (i + 1) in hot else WHITE, a, dy=dy, scale=sc)


def k_type(img, kv, t, D):
    s = kv.get("text", "")
    n = len(s)
    k = int(n * ease(0.2, min(1.8, D * 0.6), t) + 0.5) if n else 0
    shown = s[:k]
    cursor = "|" if (int(t * 2.5) % 2 == 0 and k < n + 1) else ""
    text(img, shown + cursor, int(kv.get("size", 72)), (W / 2, H / 2 - 20), WHITE, 1.0)
    if kv.get("sub"):
        a, dy, _ = pop(t, min(2.0, D * 0.65))
        text(img, kv["sub"], 36, (W / 2, H / 2 + 70), GREY, a, dy=dy)


def k_boxes(img, kv, t, D):
    n = int(kv.get("n", 5))
    mark = kv.get("mark", "none")
    labels = kv.get("labels", ";".join(str(i + 1) for i in range(n))).split(";")
    bs, gap = 118, 34
    x0 = W / 2 - (n * bs + (n - 1) * gap) / 2
    y = H / 2 + 50
    d = ImageDraw.Draw(img)
    step = min(0.45, D * 0.55 / n)
    title_t = 0.1 if mark == "none" else 0.25 + n * step
    a, dy, sc = pop(t, title_t)
    text(img, kv.get("title", ""), 92, (W / 2, y - 150), GOLD, a, dy=dy, scale=sc)
    for i in range(n):
        bx = x0 + i * (bs + gap)
        if mark == "none":
            a, dy, sc = pop(t, 0.35 + i * step, 0.35)
        else:
            a, dy, sc = 1.0, 0.0, 1.0
        if a <= 0.01:
            continue
        half = bs * sc / 2
        cx, cy = bx + bs / 2, y + dy
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.rounded_rectangle([cx - half, cy - half, cx + half, cy + half], radius=14,
                             outline=rgba(WHITE, a), width=5, fill=rgba((20, 34, 56), 0.85 * a))
        img.alpha_composite(layer)
        if i < len(labels):
            text(img, labels[i], 40, (cx, cy), GREY, a * 0.8)
        if mark in ("x", "tick"):
            p = ease(0.3 + i * step, 0.3 + i * step + 0.3, t)
            if p > 0:
                col = RED if mark == "x" else (60, 200, 120)
                r = half * 0.72
                if mark == "x":
                    d.line([cx - r, cy - r, cx - r + 2 * r * p, cy - r + 2 * r * p], fill=col, width=12)
                    if p > 0.5:
                        q = (p - 0.5) * 2
                        d.line([cx + r, cy - r, cx + r - 2 * r * q, cy - r + 2 * r * q], fill=col, width=12)
                else:
                    d.line([cx - r, cy, cx - r * 0.3, cy + r * 0.6], fill=col, width=12)
                    d.line([cx - r * 0.3, cy + r * 0.6, cx + r, cy - r * 0.7], fill=col, width=12)


def split_num(s):
    m = re.search(r"[\d][\d,\.]*", s)
    if not m:
        return None
    return s[:m.start()], m.group(0), s[m.end():]


def k_count(img, kv, t, D):
    tb = float(kv.get("b_at", max(1.6, D * 0.45)))
    a, dy, _ = pop(t, 0.1)
    text(img, kv.get("a_label", ""), 38, (W / 2, H / 2 - 150), GREY, a, dy=dy)
    parts = split_num(kv.get("a", ""))
    if parts:
        pre, num, post = parts
        target = float(num.replace(",", ""))
        start = float(kv.get("from", "0").replace(",", ""))
        v = start + (target - start) * ease(0.2, min(1.4, tb - 0.2), t)
        shown = pre + (f"{int(round(v)):,}" if "," in num or v >= 1000 else str(int(round(v)))) + post
    else:
        shown = kv.get("a", "")
    text(img, shown, 120, (W / 2, H / 2 - 60), GOLD, a, dy=dy)
    a2, dy2, sc2 = pop(t, tb)
    text(img, kv.get("b_label", ""), 38, (W / 2, H / 2 + 60), GREY, a2, dy=dy2)
    text(img, kv.get("b", ""), 104, (W / 2, H / 2 + 150), RED, a2, dy=dy2, scale=sc2)


def k_shrink(img, kv, t, D):
    t1 = float(kv.get("at", max(1.2, D * 0.35)))
    a = ease(0.1, 0.5, t) * (1 - ease(t1 + 0.2, t1 + 0.8, t))
    sc = 1 - 0.55 * ease(t1, t1 + 0.8, t)
    text(img, kv.get("a", ""), 128, (W / 2, H / 2 - 40 * (1 - sc)), GOLD, a, scale=sc)
    a2, dy2, sc2 = pop(t, t1 + 0.8)
    text(img, kv.get("b", ""), 100, (W / 2, H / 2), WHITE, a2, dy=dy2, scale=sc2)
    if kv.get("b_sub"):
        text(img, kv["b_sub"], 38, (W / 2, H / 2 + 90), GREY, a2, dy=dy2)


def k_fill(img, kv, t, D):
    """a simple truck outline whose cargo box fills with grey gas"""
    cx, cy = W / 2, H / 2 + 10
    bx0, by0, bx1, by1 = cx - 330, cy - 150, cx + 130, cy + 80      # cargo box
    p = ease(0.3, D * 0.75, t)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    top = by1 - (by1 - by0) * p
    if p > 0:
        arr = np.zeros((H, W), np.uint8)
        yy = np.arange(H)[:, None]
        xx = np.arange(W)[None, :]
        wave = top + 6 * np.sin(xx / 28.0 + t * 3)
        m = (yy >= wave) & (yy <= by1) & (xx >= bx0) & (xx <= bx1)
        arr[m] = 190
        gas = Image.fromarray(arr).filter(ImageFilter.GaussianBlur(6))
        layer.paste(Image.new("RGBA", img.size, (205, 210, 215, 255)), (0, 0), gas)
    ld.rounded_rectangle([bx0, by0, bx1, by1], radius=10, outline=rgba(WHITE, 1), width=6)
    ld.polygon([(bx1 + 10, by1), (bx1 + 10, cy - 70), (bx1 + 120, cy - 70), (bx1 + 175, cy - 5),
                (bx1 + 175, by1)], outline=rgba(WHITE, 1), width=6)
    ld.rectangle([bx1 + 40, cy - 50, bx1 + 115, cy - 5], outline=rgba(WHITE, 1), width=5)
    for wx in (bx0 + 80, bx0 + 230, bx1 + 105):
        ld.ellipse([wx - 38, by1 - 10, wx + 38, by1 + 66], outline=rgba(WHITE, 1), width=6, fill=rgba(BG, 1))
    img.alpha_composite(layer)
    a, dy, sc = pop(t, D * 0.55)
    text(img, kv.get("label", ""), 76, (W / 2, H - 90), GOLD, a, dy=dy, scale=sc)


def k_layers(img, kv, t, D):
    """air on top, a heavy gas band that sinks to the ground"""
    ground = H - 150
    p = ease(0.2, D * 0.7, t)
    band_h = 150
    top = 230 + (ground - band_h - 230) * p
    arr = np.zeros((H, W), np.uint8)
    arr[int(top):int(top + band_h), 60:W - 60] = 200
    gas = Image.fromarray(arr).filter(ImageFilter.GaussianBlur(18))
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    layer.paste(Image.new("RGBA", img.size, (200, 205, 210, 255)), (0, 0), gas)
    img.alpha_composite(layer)
    d = ImageDraw.Draw(img)
    d.line([60, ground, W - 60, ground], fill=GREY, width=4)
    text(img, kv.get("top", ""), 54, (W / 2, 80), SKY, 1.0)
    text(img, kv.get("bottom", ""), 58, (W / 2, top + band_h / 2), (30, 36, 48), 1.0)
    for i in range(3):
        ax = W / 2 - 300 + i * 300
        ay = top - 40 + 14 * math.sin(t * 3 + i)
        d.line([ax, ay - 40, ax, ay], fill=GOLD, width=5)
        d.polygon([(ax - 14, ay - 4), (ax + 14, ay - 4), (ax, ay + 16)], fill=GOLD)
    a, dy, sc = pop(t, D * 0.55)
    text(img, kv.get("label", ""), 70, (W - 80, 80), GOLD, a, anchor="rm", dy=dy, scale=sc)


def parse_places(s):
    out = []
    for item in s.split(";"):
        item = item.strip()
        if not item:
            continue
        mark = "."
        if item[-1] in "*!.":
            mark, item = item[-1], item[:-1]
        name, ll = item.rsplit(":", 1)
        lat, lon = (float(v) for v in ll.split(","))
        out.append({"name": name.strip(), "lat": lat, "lon": lon, "mark": mark})
    return out


class MapCard:
    """schematic dark map: city lights, hazard dot, rail line, plume. Built once, animated per frame."""

    def __init__(self, kv, D):
        self.kv, self.D = kv, D
        self.places = parse_places(kv.get("places", ""))
        lats = [p["lat"] for p in self.places]
        lons = [p["lon"] for p in self.places]
        self.clat, self.clon = (min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2
        k = math.cos(math.radians(self.clat))
        spread = max((max(lats) - min(lats)) * 1.0, (max(lons) - min(lons)) * k * H / W, 0.001)
        span = float(kv.get("span", max(spread * 1.7, 0.16)))           # degrees of latitude shown
        self.ppd = H / span                                                # pixels per degree (latitude)
        self.k = k
        self.S = 2                                                         # supersampled base map
        self.base = self.draw_base()
        haz = [p for p in self.places if p["mark"] == "!"]
        self.focus = self.xy(haz[0]) if haz else (W / 2, H / 2)
        self.plume = self.make_plume() if kv.get("plume") else None

    def xy(self, p):
        return (W / 2 + (p["lon"] - self.clon) * self.k * self.ppd, H / 2 - (p["lat"] - self.clat) * self.ppd)

    def draw_base(self):
        S = self.S
        img = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for gx in range(0, W * S, 80 * S):
            d.line([gx, 0, gx, H * S], fill=(60, 90, 130, 40), width=S)
        for gy in range(0, H * S, 80 * S):
            d.line([0, gy, W * S, gy], fill=(60, 90, 130, 40), width=S)
        rng = np.random.default_rng(3)
        for p in self.places:
            if p["mark"] != "*":
                continue
            x, y = self.xy(p)
            r = float(self.kv.get("city_r", 0.055)) * self.ppd
            for _ in range(int(self.kv.get("lights", 900))):
                dx, dy = rng.normal(0, r * 0.55, 2)
                s = rng.uniform(0.8, 2.2) * S
                col = (255, int(rng.uniform(170, 215)), int(rng.uniform(90, 140)), int(rng.uniform(90, 220)))
                d.ellipse([(x + dx) * S - s, (y + dy) * S - s, (x + dx) * S + s, (y + dy) * S + s], fill=col)
        return img

    def make_plume(self):
        bearing = {"N": 0, "NE": 45, "E": 90, "SE": 135, "S": 180, "SW": 225, "W": 270, "NW": 315}
        ang = math.radians(bearing.get(self.kv["plume"].upper(), 135))
        ux, uy = math.sin(ang), -math.cos(ang)
        fx, fy = self.focus
        L = float(self.kv.get("plume_len", 0.55)) * W
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        along = (xx - fx) * ux + (yy - fy) * uy
        across = -(xx - fx) * uy + (yy - fy) * ux
        width = 40 + 0.55 * np.clip(along, 0, None)
        dens = np.exp(-(across / width) ** 2) * (along > -30) * np.exp(-np.clip(along - L, 0, None) / 60)
        self.along = along
        return np.clip(dens, 0, 1).astype(np.float32)

    def frame(self, t):
        kv, D = self.kv, self.D
        zoom = kv.get("zoom", "none")
        z0, z1 = (2.6, 1.0) if zoom == "out" else (1.0, 2.2) if zoom == "in" else (1.0, 1.0)
        z = z0 + (z1 - z0) * ease(0.0, D * 0.85, t)
        fx, fy = self.focus
        cx = W / 2 + (fx - W / 2) * (1 - 1 / z) if zoom != "none" else W / 2
        cy = H / 2 + (fy - H / 2) * (1 - 1 / z) if zoom != "none" else H / 2

        def tf(x, y):
            return (x - cx) * z + W / 2, (y - cy) * z + H / 2

        S = self.S
        bw, bh = W / z, H / z
        box = (int((cx - bw / 2) * S), int((cy - bh / 2) * S), int((cx + bw / 2) * S), int((cy + bh / 2) * S))
        img = new_frame()
        img.alpha_composite(self.base.crop(box).resize((W, H), Image.LANCZOS))
        if self.plume is not None:
            reach = ease(0.15, D * 0.9, t) * float(kv.get("plume_len", 0.55)) * W * 1.15
            m = self.plume * np.clip((reach - self.along) / 80.0, 0, 1)
            m = Image.fromarray((m * 175).astype(np.uint8)).filter(ImageFilter.GaussianBlur(10))
            if zoom != "none":
                m = m.crop((int(cx - bw / 2), int(cy - bh / 2), int(cx + bw / 2), int(cy + bh / 2))).resize((W, H))
            img.paste(Image.new("RGBA", (W, H), (215, 220, 225, 255)), (0, 0), m)
        d = ImageDraw.Draw(img)
        names = {p["name"]: p for p in self.places}
        line = [s.strip() for s in kv.get("line", "").split(",") if s.strip()]
        if len(line) > 1:
            pts = [tf(*self.xy(names[n])) for n in line if n in names]
            p = ease(0.1, min(1.2, D * 0.4), t) * (len(pts) - 1)
            for i in range(len(pts) - 1):
                f = max(0.0, min(1.0, p - i))
                if f > 0:
                    (x0, y0), (x1, y1) = pts[i], pts[i + 1]
                    d.line([x0, y0, x0 + (x1 - x0) * f, y0 + (y1 - y0) * f], fill=(200, 205, 215), width=6)
        stops = [s.strip() for s in kv.get("stop", "").split(",") if s.strip()]
        for p in self.places:
            x, y = tf(*self.xy(p))
            col, r = (WHITE, 9)
            if p["mark"] == "!":
                col, r = RED, 11 + 4 * (0.5 + 0.5 * math.sin(t * 6))
                d.ellipse([x - r * 2.2, y - r * 2.2, x + r * 2.2, y + r * 2.2], outline=RED, width=3)
            if p["name"] in stops:
                i = stops.index(p["name"])
                ts = min(1.3, D * 0.4) + i * 0.6
                if t >= ts:
                    col, r = RED, 14
                    rr = 14 + 30 * ease(ts, ts + 0.5, t)
                    d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=RED, width=3)
            d.ellipse([x - r, y - r, x + r, y + r], fill=col)
            if not p["name"].startswith("_"):
                text(img, p["name"], 38, (x + 22, y - 4), WHITE, 1.0, anchor="lm")
        caption(img, kv, t)
        if kv.get("note", "") != "off":
            text(img, kv.get("note", "नक्शा सांकेतिक"), 22, (W - 30, H - 26), GREY, 0.7, anchor="rm")
        return img


def k_end(img, kv, t, D, bg=None):
    if bg is not None:
        img.alpha_composite(bg)
    a, dy, sc = pop(t, 0.2)
    text(img, kv.get("text", ""), 80, (90, H / 2 - 30), WHITE, a, anchor="lm", dy=dy, scale=sc)
    if kv.get("sub"):
        text(img, kv["sub"], 36, (92, H / 2 + 50), GREY, a, anchor="lm", dy=dy)
    if kv.get("slots", "on") != "off":
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        a2 = ease(0.5, 1.0, t)
        ld.rounded_rectangle([W - 560, H / 2 - 160, W - 80, H / 2 + 110], radius=16,
                             outline=rgba(WHITE, 0.8 * a2), width=4, fill=rgba((0, 0, 0), 0.35 * a2))
        img.alpha_composite(layer)


def end_bg(path):
    """last frame of a clip, blurred and darkened (needs ffmpeg), else None"""
    ff = shutil.which("ffmpeg")
    if not path or not ff or not os.path.exists(path):
        return None
    out = subprocess.run([ff, "-v", "error", "-sseof", "-0.2", "-i", path, "-frames:v", "1", "-vf",
                          f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    if len(out) < W * H * 3:
        return None
    im = Image.frombytes("RGB", (W, H), out[:W * H * 3]).filter(ImageFilter.GaussianBlur(14))
    im = Image.fromarray((np.asarray(im, np.float32) * 0.45).astype(np.uint8)).convert("RGBA")
    return im


KINDS = {"words": k_words, "type": k_type, "boxes": k_boxes, "count": k_count, "shrink": k_shrink,
         "fill": k_fill, "layers": k_layers}


# ---------------------------------------------------------------- documentary.md parsing
def sections(text_):
    out, cur = {}, None
    for line in text_.splitlines():
        m = re.match(r"^##\s+([A-Z ]+?)\s*$", line)
        if m:
            cur = m.group(1).strip()
            out[cur] = []
        elif cur:
            out[cur].append(line)
    return out


def to_sec(s):
    p = [float(x) for x in s.strip().split(":")]
    return p[0] * 60 + p[1] if len(p) == 2 else p[0]


def parse(path):
    txt = open(path, encoding="utf-8").read()
    sec = sections(txt)
    rows = []
    for l in sec.get("SHOTS", []):
        c = [x.strip() for x in l.strip().strip("|").split("|")]
        if len(c) >= 4 and c[0].isdigit() and re.match(r"^\d+:\d\d", c[1]):
            rows.append((int(c[0]), to_sec(c[1]), c[3]))
    times = {n: t for n, t, _ in rows}
    order = [n for n, _, _ in rows]
    cards = {}
    for l in sec.get("CARDS", []):
        m = re.match(r"^\s*(\d+)\s*:\s*([a-z]+)\s*(.*)$", l)
        if not m:
            continue
        kv = {"kind": m.group(2)}
        for part in m.group(3).split("|"):
            if "=" in part:
                k, v = part.split("=", 1)
                kv[k.strip()] = v.strip()
        cards[int(m.group(1))] = kv
    return times, order, cards


def duration(n, times, order, kv, last):
    if "dur" in kv:
        return float(kv["dur"])
    i = order.index(n) if n in order else -1
    if 0 <= i < len(order) - 1:
        return max(2.0, times[order[i + 1]] - times[n])
    return last


# ---------------------------------------------------------------- video writing
class Writer:
    def __init__(self, path):
        self.path, self.proc, self.cv, self.dir, self.i = path, None, None, None, 0
        ff = shutil.which("ffmpeg")
        if not ff:
            try:
                import imageio_ffmpeg
                ff = imageio_ffmpeg.get_ffmpeg_exe()
            except Exception:
                ff = None
        if ff:
            self.proc = subprocess.Popen([ff, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                                          "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart", path],
                                         stdin=subprocess.PIPE)
            return
        try:
            import cv2
            self.cv = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
            self.cv2 = cv2
            return
        except Exception:
            pass
        self.dir = path[:-4] + "_frames"
        os.makedirs(self.dir, exist_ok=True)

    def add(self, arr):
        if self.proc:
            self.proc.stdin.write(arr.tobytes())
        elif self.cv is not None:
            self.cv.write(self.cv2.cvtColor(arr, self.cv2.COLOR_RGB2BGR))
        else:
            Image.fromarray(arr).save(os.path.join(self.dir, f"{self.i:05d}.png"))
        self.i += 1

    def close(self):
        if self.proc:
            self.proc.stdin.close()
            self.proc.wait()
            return self.path
        if self.cv is not None:
            self.cv.release()
            return self.path
        return self.dir + f"  (PNG frames at {FPS} fps: no ffmpeg / OpenCV here)"


def render(n, kv, D, out_dir, md_dir):
    kind = kv["kind"]
    path = os.path.join(out_dir, f"shot_{n:02d}.mp4")
    w = Writer(path)
    mapc = MapCard(kv, D) if kind == "map" else None
    bg = None
    if kind == "end":
        p = kv.get("bg", "")
        bg = end_bg(p if os.path.isabs(p) else os.path.join(md_dir, p))
    frames = int(round(D * FPS))
    for i in range(frames):
        t = i / FPS
        if mapc:
            img = mapc.frame(t)
        else:
            img = new_frame()
            if kind == "end":
                k_end(img, kv, t, D, bg)
            elif kind in KINDS:
                KINDS[kind](img, kv, t, D)
            else:
                text(img, f"unknown card kind: {kind}", 40, (W / 2, H / 2), RED)
            caption(img, kv, t)
        w.add(finish(img))
    return w.close()


def contact_sheet(folder):
    ff = shutil.which("ffmpeg")
    files = sorted(glob.glob(os.path.join(folder, "shot_*.mp4")))
    if not ff or not files:
        sys.exit("--sheet needs ffmpeg and shot_*.mp4 files")
    tw, th, cols = 320, 180, 7
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 4), rows * (th + 4)), "black")
    for i, f in enumerate(files):
        raw = subprocess.run([ff, "-v", "error", "-ss", "1.8", "-i", f, "-frames:v", "1", "-vf", f"scale={tw}:{th}",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        if len(raw) < tw * th * 3:
            continue
        im = Image.frombytes("RGB", (tw, th), raw[:tw * th * 3])
        d = ImageDraw.Draw(im)
        num = re.search(r"shot_(\d+)", f).group(1)
        d.rectangle([0, 0, 46, 30], fill="black")
        d.text((6, 4), num, fill=GOLD, font=font(22))
        sheet.paste(im, ((i % cols) * (tw + 4), (i // cols) * (th + 4)))
    out = os.path.join(folder, "contact_sheet.jpg")
    sheet.save(out, quality=85)
    print("contact sheet:", out, f"({len(files)} shots)")


def main(argv):
    args = argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0

    def opt(name, default=None):
        if name in args:
            i = args.index(name)
            v = args[i + 1]
            del args[i:i + 2]
            return v
        return default

    find_font(opt("--font"))
    if LAYOUT != ImageFont.Layout.RAQM:
        print("WARN  Pillow has no raqm here: Hindi vowel signs may sit in the wrong place. "
              "Check the frames; on Colab run  !pip install -U pillow  and restart.")
    sheet = opt("--sheet")
    if sheet:
        contact_sheet(sheet)
        return 0
    out_dir = opt("--out", "clips")
    only = opt("--only")
    last = float(opt("--last", "4"))
    md = args[0]
    times, order, cards = parse(md)
    if not cards:
        sys.exit("No '## CARDS' lines in %s (see reference.md section 6)." % md)
    os.makedirs(out_dir, exist_ok=True)
    want = {int(x) for x in only.split(",")} if only else set(cards)
    for n in sorted(want):
        if n not in cards:
            print(f"skip  shot {n}: no CARDS line")
            continue
        D = duration(n, times, order, cards[n], last)
        res = render(n, cards[n], D, out_dir, os.path.dirname(os.path.abspath(md)))
        print(f"OK    shot {n:>2} {cards[n]['kind']:<7} {D:4.1f} s -> {res}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
