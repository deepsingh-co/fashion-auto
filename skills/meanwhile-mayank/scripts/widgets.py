"""Animated explainer widgets drawn in code (no images needed).

Each widget returns (rgba_patch uint8, anchor_xy_px) for a given local progress, plus SFX events.
Positions in the plan are fractions of the canvas (x of width, y of height); sizes are fractions of the
canvas height unless noted.

Types: counter, clock, gauge, draw, highlight, doc, label, stamp, bignum, bars, ring, steps, text
"""
import math
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from common import font_path, hex2rgb, clamp, ease_out, ease_in, ease_in_out, ease_out_back

_font_cache = {}


def F(name, px):
    k = (name, int(px))
    if k not in _font_cache:
        f = ImageFont.truetype(font_path(name), max(6, int(px)))
        if name == "inter":
            try:
                f.set_variation_by_axes([14, 800])
            except Exception:
                pass
        _font_cache[k] = f
    return _font_cache[k]


def F_w(name, px, weight):
    k = (name, int(px), weight)
    if k not in _font_cache:
        f = ImageFont.truetype(font_path(name), max(6, int(px)))
        try:
            f.set_variation_by_axes([14, weight])
        except Exception:
            try:
                f.set_variation_by_axes([weight])
            except Exception:
                pass
        _font_cache[k] = f
    return _font_cache[k]


def rgba(c, a=255):
    r, g, b = hex2rgb(c) if isinstance(c, str) else c
    return (r, g, b, int(a))


def soft_shadow(img, radius, opacity=0.45, offset=(0, 0), color=(0, 0, 0)):
    """Return new RGBA image (bigger) = shadow + img."""
    pad = int(radius * 3 + max(abs(offset[0]), abs(offset[1])))
    w, h = img.size
    out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    a = img.split()[3]
    sh = Image.new("RGBA", out.size, color + (0,))
    mask = Image.new("L", out.size, 0)
    mask.paste(a, (pad + offset[0], pad + offset[1]))
    mask = mask.filter(ImageFilter.GaussianBlur(radius))
    mask = mask.point(lambda v: int(v * opacity))
    sh.putalpha(mask)
    out = Image.alpha_composite(out, sh)
    out.alpha_composite(img, (pad, pad))
    return out


def to_np(img):
    return np.asarray(img.convert("RGBA")).copy()


class Widget:
    def __init__(self, spec, W, H, look, t0, t_at, dur_shot):
        self.s = spec
        self.W, self.H = W, H
        self.look = look
        self.t0 = t0            # shot start (global)
        self.at = t_at          # widget start (local seconds)
        self.dur = float(spec.get("dur", 0.8))
        self.shot_dur = dur_shot
        self.cache = {}
        self.events = []
        self.x = spec.get("x", 0.5) * W
        self.y = spec.get("y", 0.5) * H
        self.static_after = self.at + self.dur
        self.init()

    # appearance animation shared by all widgets (scale/alpha)
    def appear(self, tl):
        k = self.s.get("in", "pop")
        p = clamp((tl - self.at) / 0.35)
        if k == "none":
            return 1.0, 1.0, 0.0
        if k == "fade":
            return 1.0, ease_out(p), 0.0
        if k == "drop":
            return 1.0, min(1, p * 3), -(1 - ease_out_back(p, 1.2)) * 0.35 * self.H
        return 0.75 + 0.25 * ease_out_back(p, 1.8), min(1, p * 2.5), 0.0

    def init(self):
        pass

    def patch(self, q):
        raise NotImplementedError

    def frame(self, tl):
        """Returns (rgba np, cx, cy, alpha) or None"""
        if tl < self.at:
            return None
        q = clamp((tl - self.at) / max(self.dur, 1e-3))
        key = round(q, 3) if q < 1 else 1.0
        if key not in self.cache:
            if len(self.cache) > 64:
                self.cache = {k: v for k, v in self.cache.items() if k == 1.0}
            self.cache[key] = self.patch(key)
        img = self.cache[key]
        sc, al, dy = self.appear(tl)
        return img, self.x, self.y + dy, sc, al


# ---------------------------------------------------------------- counter (flip tiles)
class Counter(Widget):
    def init(self):
        self.to = str(self.s.get("to", "2018"))
        fr = str(self.s.get("from", ""))
        if len(fr) != len(self.to):
            fr = "".join(str((int(c) + 3 + i * 2) % 10) if c.isdigit() else c for i, c in enumerate(self.to))
        self.fr = fr
        self.th = int(self.s.get("size", 0.07) * self.H)
        self.tw = int(self.th * 0.72)
        self.dur = float(self.s.get("dur", 1.0))
        frame_col = self.s.get("frame", "#3b2416")
        card = self.s.get("card", "#F4EBDD")
        ink = self.s.get("ink", "#141414")
        f = F(self.s.get("font", "anton"), self.th * 0.86)
        # digit strip
        strip = Image.new("RGBA", (self.tw, self.th * 10), rgba(card))
        d = ImageDraw.Draw(strip)
        for i in range(10):
            d.text((self.tw / 2, i * self.th + self.th * 0.5), str(i), font=f, fill=rgba(ink), anchor="mm")
            d.line([(0, i * self.th + self.th // 2), (self.tw, i * self.th + self.th // 2)], fill=(0, 0, 0, 40), width=max(1, self.th // 60))
        self.strip = np.asarray(strip).copy()
        self.font = f
        self.frame_col, self.card, self.ink = frame_col, card, ink
        for i, (a, b) in enumerate(zip(self.fr, self.to)):
            if a.isdigit() and b.isdigit():
                steps = (int(b) - int(a)) % 10 or 10
                st, en = self._digit_times(i)
                for k in range(steps):
                    self.events.append((self.at + st + (en - st) * (k + 1) / steps, "flip", 0.5))

    def _digit_times(self, i):
        n = len(self.to)
        st = i * self.dur * 0.18 / max(1, n - 1) if n > 1 else 0
        return st, self.dur * (0.55 + 0.45 * (i + 1) / n)

    def patch(self, q):
        n = len(self.to)
        gap = int(self.tw * 0.12)
        pad = int(self.th * 0.12)
        Wd = n * self.tw + (n - 1) * gap + 2 * pad
        Hd = self.th + 2 * pad
        img = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([0, 0, Wd - 1, Hd - 1], radius=int(pad * 0.8), fill=rgba(self.frame_col))
        d.rounded_rectangle([2, 2, Wd - 3, Hd // 2], radius=int(pad * 0.8), fill=rgba("#ffffff", 18))
        arr = np.asarray(img).copy()
        T = q * self.dur
        for i, (a, b) in enumerate(zip(self.fr, self.to)):
            x0 = pad + i * (self.tw + gap)
            if a.isdigit() and b.isdigit():
                st, en = self._digit_times(i)
                p = ease_in_out(clamp((T - st) / max(1e-3, en - st)))
                steps = (int(b) - int(a)) % 10 or 10
                pos = (int(a) + p * steps) % 10
                y = pos * self.th
                big = np.vstack([self.strip, self.strip[: self.th]])
                yi = int(round(y))
                win = big[yi: yi + self.th].copy()
                speed = abs(steps / max(1e-3, en - st)) * (1 if 0 < p < 1 else 0)
                if speed > 0:
                    k = int(min(self.th * 0.5, speed * self.th / 30 * 2)) | 1
                    if k > 2:
                        win = cv2.blur(win, (1, k))
            else:
                tile = Image.new("RGBA", (self.tw, self.th), rgba(self.card))
                ImageDraw.Draw(tile).text((self.tw / 2, self.th / 2), b, font=self.font, fill=rgba(self.ink), anchor="mm")
                win = np.asarray(tile).copy()
            # card shading
            shade = np.linspace(1.0, 0.86, self.th)[:, None, None]
            win = win.astype(np.float32)
            win[..., :3] *= shade
            win[self.th // 2 - max(1, self.th // 80): self.th // 2 + max(1, self.th // 80), :, :3] *= 0.55
            arr[pad: pad + self.th, x0: x0 + self.tw] = np.clip(win, 0, 255).astype(np.uint8)
        img = Image.fromarray(arr)
        return to_np(soft_shadow(img, self.th * 0.08, 0.5, (0, int(self.th * 0.05))))


# ---------------------------------------------------------------- analog clock with time wedge
class Clock(Widget):
    def init(self):
        self.r = int(self.s.get("r", 0.2) * self.W)
        hh, mm = (self.s.get("time", "8:00").split(":") + ["0"])[:2]
        self.h0, self.m0 = int(hh) % 12, int(mm)
        self.mins = float(self.s.get("minutes", 10))
        self.dur = float(self.s.get("dur", 1.6))
        self.col = self.s.get("color", "#C8102E")
        n = int(self.dur / 0.25)
        for k in range(n):
            self.events.append((self.at + k * 0.25, "tick", 0.5))
        self.base = self._face()

    def _face(self):
        S = 2
        r = self.r * S
        size = 2 * r + 8 * S
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        c = size / 2
        for k in range(24):  # chrome rim gradient
            t = k / 23
            v = int(150 + 100 * math.cos(t * math.pi * 2.2))
            rr = r - k * r * 0.004
            d.ellipse([c - rr, c - rr, c + rr, c + rr], fill=(v, v, v + 5, 255))
        rf = r * 0.9
        d.ellipse([c - rf, c - rf, c + rf, c + rf], fill=(250, 248, 244, 255))
        for i in range(60):
            a = math.radians(i * 6 - 90)
            l = rf * (0.12 if i % 5 == 0 else 0.06)
            w = int(S * (r * 0.02 if i % 5 == 0 else r * 0.008)) or 1
            d.line([(c + math.cos(a) * (rf - l - S * 4), c + math.sin(a) * (rf - l - S * 4)),
                    (c + math.cos(a) * (rf - S * 4), c + math.sin(a) * (rf - S * 4))], fill=(30, 30, 30, 255), width=max(1, w // S))
        f = F_w("inter", rf * 0.2, 600)
        for i in range(1, 13):
            a = math.radians(i * 30 - 90)
            d.text((c + math.cos(a) * rf * 0.7, c + math.sin(a) * rf * 0.7), str(i), font=f, fill=(25, 25, 25, 255), anchor="mm")
        return img, S, c, rf

    def patch(self, q):
        img, S, c, rf = self.base
        img = img.copy()
        d = ImageDraw.Draw(img, "RGBA")
        p = ease_in_out(q)
        start = self.m0 * 6 - 90
        sweep = self.mins * 6 * p
        if sweep > 0.5:
            col = hex2rgb(self.col)
            d.pieslice([c - rf * 0.97, c - rf * 0.97, c + rf * 0.97, c + rf * 0.97], start, start + sweep, fill=col + (70,))
            d.arc([c - rf * 0.97, c - rf * 0.97, c + rf * 0.97, c + rf * 0.97], start, start + sweep, fill=col + (255,), width=int(rf * 0.09))
        mins = self.m0 + self.mins * p
        hour_a = math.radians((self.h0 + mins / 60) * 30 - 90)
        min_a = math.radians(mins * 6 - 90)
        sec_a = math.radians(q * 360 * 3 - 90)
        d.line([(c, c), (c + math.cos(hour_a) * rf * 0.5, c + math.sin(hour_a) * rf * 0.5)], fill=(20, 20, 20, 255), width=int(rf * 0.06))
        d.line([(c, c), (c + math.cos(min_a) * rf * 0.78, c + math.sin(min_a) * rf * 0.78)], fill=(20, 20, 20, 255), width=int(rf * 0.04))
        d.line([(c, c), (c + math.cos(sec_a) * rf * 0.85, c + math.sin(sec_a) * rf * 0.85)], fill=hex2rgb(self.col) + (255,), width=int(rf * 0.015) + 1)
        d.ellipse([c - rf * 0.05, c - rf * 0.05, c + rf * 0.05, c + rf * 0.05], fill=hex2rgb(self.col) + (255,))
        img = img.resize((img.width // S, img.height // S), Image.LANCZOS)
        return to_np(soft_shadow(img, self.r * 0.06, 0.45, (0, int(self.r * 0.04))))


# ---------------------------------------------------------------- pressure gauge
class Gauge(Widget):
    def init(self):
        self.r = int(self.s.get("r", 0.2) * self.W)
        self.mn, self.mx = float(self.s.get("min", 0)), float(self.s.get("max", 24))
        self.v0, self.v1 = float(self.s.get("from", self.mn)), float(self.s.get("to", self.mx))
        self.labels = self.s.get("labels", [self.mn, (self.mn + self.mx) / 2, self.mx])
        self.dur = float(self.s.get("dur", 1.4))
        self.events.append((self.at + self.dur * 0.15, "riser", 0.35))

    def patch(self, q):
        S = 2
        r = self.r * S
        size = 2 * r + 8 * S
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        c = size / 2
        rim = hex2rgb(self.s.get("rim", "#B8862B"))
        for k in range(20):
            t = k / 19
            m = 0.75 + 0.35 * math.cos(t * math.pi * 2)
            rr = r - k * r * 0.005
            d.ellipse([c - rr, c - rr, c + rr, c + rr], fill=tuple(int(clamp(v * m / 255) * 255) for v in rim) + (255,))
        rf = r * 0.86
        d.ellipse([c - rf, c - rf, c + rf, c + rf], fill=(246, 240, 226, 255))
        a0, a1 = 135, 405
        f = F_w("inter", rf * 0.16, 700)
        for i in range(41):
            a = math.radians(a0 + (a1 - a0) * i / 40)
            l = rf * (0.12 if i % 5 == 0 else 0.06)
            d.line([(c + math.cos(a) * (rf * 0.9 - l), c + math.sin(a) * (rf * 0.9 - l)), (c + math.cos(a) * rf * 0.9, c + math.sin(a) * rf * 0.9)], fill=(40, 40, 40, 255), width=max(2, int(rf * (0.015 if i % 5 == 0 else 0.008))))
        for v in self.labels:
            a = math.radians(a0 + (a1 - a0) * (v - self.mn) / (self.mx - self.mn))
            d.text((c + math.cos(a) * rf * 0.62, c + math.sin(a) * rf * 0.62), f"{v:g}", font=f, fill=(30, 30, 30, 255), anchor="mm")
        # needle with small overshoot wobble
        p = ease_out_back(q, 1.4) if q < 1 else 1
        v = self.v0 + (self.v1 - self.v0) * p
        a = math.radians(a0 + (a1 - a0) * clamp((v - self.mn) / (self.mx - self.mn), -0.03, 1.03))
        d.line([(c - math.cos(a) * rf * 0.12, c - math.sin(a) * rf * 0.12), (c + math.cos(a) * rf * 0.78, c + math.sin(a) * rf * 0.78)], fill=(20, 20, 20, 255), width=int(rf * 0.035))
        d.ellipse([c - rf * 0.07, c - rf * 0.07, c + rf * 0.07, c + rf * 0.07], fill=(25, 25, 25, 255))
        # glass highlight
        hl = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(hl).ellipse([c - rf * 0.8, c - rf * 0.95, c + rf * 0.5, c - rf * 0.1], fill=(255, 255, 255, 40))
        img = Image.alpha_composite(img, hl.filter(ImageFilter.GaussianBlur(rf * 0.05)))
        img = img.resize((img.width // S, img.height // S), Image.LANCZOS)
        return to_np(soft_shadow(img, self.r * 0.06, 0.45, (0, int(self.r * 0.05))))


# ---------------------------------------------------------------- hand-drawn strokes
def preset_points(shape, x, y, s, W, H):
    if shape == "tick":
        return [(x - s * 0.5, y), (x - s * 0.15, y + s * 0.35), (x + s * 0.55, y - s * 0.45)]
    if shape == "cross":
        return [(x - s / 2, y - s / 2), (x + s / 2, y + s / 2), None, (x + s / 2, y - s / 2), (x - s / 2, y + s / 2)]
    if shape == "circle":
        return [(x + math.cos(a) * s * 0.6 * 1.15, y + math.sin(a) * s * 0.42) for a in np.linspace(-2.2, 2 * math.pi - 1.6, 40)]
    if shape == "underline":
        return [(x - s / 2 + s * k / 20, y + math.sin(k * 0.6) * s * 0.015) for k in range(21)]
    if shape == "question":
        pts = [(x + math.cos(a) * s * 0.3, y - s * 0.3 + math.sin(a) * s * 0.28) for a in np.linspace(math.pi * 1.05, math.pi * 2.4, 18)]
        pts += [(x, y + s * 0.05), (x, y + s * 0.2), None, (x, y + s * 0.36), (x, y + s * 0.37)]
        return pts
    if shape == "tick_fail":  # tick that turns into a falling arrow (myth "backfires")
        return [(x - s * 0.5, y), (x - s * 0.15, y + s * 0.35), (x + s * 0.4, y - s * 0.3),
                (x + s * 0.55, y - s * 0.38), (x + s * 0.68, y - s * 0.2), (x + s * 0.7, y + s * 0.3), (x + s * 0.7, y + s * 0.8)]
    if shape == "arrow":
        return [(x - s / 2, y + s * 0.2), (x, y - s * 0.05), (x + s / 2, y - s * 0.25)]
    return [(x, y), (x + s, y)]


class Draw(Widget):
    def init(self):
        s = self.s.get("size", 0.25) * self.W
        if "points" in self.s:
            self.pts = [None if p is None else (p[0] * self.W, p[1] * self.H) for p in self.s["points"]]
        else:
            self.pts = preset_points(self.s.get("shape", "tick"), self.x, self.y, s, self.W, self.H)
        self.width = max(3, int(self.s.get("width", 0.009) * self.H))
        self.col = self.s.get("color", "#B3121B")
        self.arrow = self.s.get("arrow", self.s.get("shape") in ("arrow", "tick_fail"))
        self.dur = float(self.s.get("dur", 0.7))
        xs = [p[0] for p in self.pts if p]
        ys = [p[1] for p in self.pts if p]
        m = self.width * 4
        self.box = (min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m)
        self.x = (self.box[0] + self.box[2]) / 2
        self.y = (self.box[1] + self.box[3]) / 2
        self.events.append((self.at, "marker", 0.6, self.dur))

    def appear(self, tl):
        return 1.0, 1.0, 0.0

    def patch(self, q):
        x0, y0, x1, y1 = self.box
        w, h = int(x1 - x0) + 1, int(y1 - y0) + 1
        img = np.zeros((h, w, 4), np.uint8)
        segs, cur = [], []
        for p in self.pts:
            if p is None:
                if cur:
                    segs.append(cur)
                cur = []
            else:
                cur.append((p[0] - x0, p[1] - y0))
        if cur:
            segs.append(cur)
        lens = [sum(math.dist(a, b) for a, b in zip(s, s[1:])) for s in segs]
        total = sum(lens) or 1
        budget = ease_in_out(q) * total
        col = hex2rgb(self.col)
        last = None
        for s, L in zip(segs, lens):
            if budget <= 0:
                break
            out = [s[0]]
            for a, b in zip(s, s[1:]):
                dl = math.dist(a, b)
                if budget >= dl:
                    out.append(b)
                    budget -= dl
                else:
                    t = budget / max(dl, 1e-6)
                    out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
                    budget = 0
                    break
            pts = np.array(out, np.float32) * 4
            if len(pts) == 1:
                cv2.circle(img, tuple(int(v / 4) for v in pts[0]), self.width // 2, col + (255,), -1, cv2.LINE_AA)
            else:
                cv2.polylines(img, [pts.astype(np.int32)], False, col + (255,), self.width, cv2.LINE_AA, shift=2)
                for p in (pts[0], pts[-1]):
                    cv2.circle(img, (int(p[0]), int(p[1])), self.width * 2, col + (255,), -1, cv2.LINE_AA, shift=2)
            last = out
        if self.arrow and q >= 0.98 and last and len(last) >= 2:
            (ax, ay), (bx, by) = last[-2], last[-1]
            ang = math.atan2(by - ay, bx - ax)
            L = self.width * 3.2
            p1 = (bx - L * math.cos(ang - 0.5), by - L * math.sin(ang - 0.5))
            p2 = (bx - L * math.cos(ang + 0.5), by - L * math.sin(ang + 0.5))
            for p in (p1, p2):
                cv2.line(img, (int(bx * 4), int(by * 4)), (int(p[0] * 4), int(p[1] * 4)), col + (255,), self.width, cv2.LINE_AA, shift=2)
        return img


# ---------------------------------------------------------------- highlighter sweep
class Highlight(Widget):
    def init(self):
        x, y, w, h = self.s.get("rect", [0.2, 0.5, 0.6, 0.04])
        self.box = (x * self.W, y * self.H, w * self.W, h * self.H)
        self.x, self.y = self.box[0] + self.box[2] / 2, self.box[1] + self.box[3] / 2
        self.dur = float(self.s.get("dur", 0.55))
        self.events.append((self.at, "marker", 0.5, self.dur))

    def appear(self, tl):
        return 1.0, 1.0, 0.0

    def patch(self, q):
        w, h = int(self.box[2]), int(self.box[3])
        img = np.zeros((h, w, 4), np.uint8)
        col = hex2rgb(self.s.get("color", "#FFE14D"))
        ww = int(w * ease_out(q, 2))
        if ww > 1:
            img[:, :ww, :3] = col
            img[:, :ww, 3] = int(255 * self.s.get("opacity", 0.5))
            img[: max(1, h // 8), :ww, 3] //= 2
            img[-max(1, h // 8):, :ww, 3] //= 2
        return img


# ---------------------------------------------------------------- research paper card
class Doc(Widget):
    def init(self):
        self.w = int(self.s.get("w", 0.72) * self.W)
        self.dur = 0.01
        self.events.append((self.at, "paper", 0.7))
        self.img = self._make()

    def _make(self):
        w = self.w
        pad = int(w * 0.06)
        title = self.s.get("title", "")
        src = self.s.get("source", "")
        nl = int(self.s.get("lines", 6))
        ft = F_w("inter", w * 0.042, 700)
        fs = F_w("inter", w * 0.026, 500)
        # wrap title
        words, lines, cur = title.split(), [], ""
        for wd in words:
            t = (cur + " " + wd).strip()
            if ft.getlength(t) > w - 2 * pad:
                lines.append(cur)
                cur = wd
            else:
                cur = t
        if cur:
            lines.append(cur)
        lh = int(w * 0.055)
        h = pad * 2 + int(w * 0.05) + lh * len(lines) + int(w * 0.05) + nl * int(w * 0.04) + int(w * 0.03)
        img = Image.new("RGBA", (w, h), rgba(self.s.get("paper", "#F7F4EE")))
        d = ImageDraw.Draw(img)
        y = pad
        d.text((pad, y), src, font=fs, fill=rgba("#2D5DA8"))
        y += int(w * 0.05)
        self.title_box = []
        for ln in lines:
            d.text((pad, y), ln, font=ft, fill=rgba("#151515"))
            self.title_box.append((pad, y, ft.getlength(ln), lh))
            y += lh
        y += int(w * 0.02)
        d.text((pad, y), self.s.get("section", "Abstract"), font=fs, fill=rgba("#333333"))
        y += int(w * 0.045)
        rng = np.random.default_rng(len(title))
        for i in range(nl):
            ll = (w - 2 * pad) * (rng.uniform(0.75, 1.0) if i < nl - 1 else rng.uniform(0.3, 0.6))
            d.rounded_rectangle([pad, y, pad + ll, y + int(w * 0.012)], radius=3, fill=(120, 120, 120, 150))
            y += int(w * 0.04)
        rot = float(self.s.get("rot", -1.5))
        img = img.rotate(rot, resample=Image.BICUBIC, expand=True)
        return to_np(soft_shadow(img, w * 0.02, 0.45, (0, int(w * 0.015))))

    def patch(self, q):
        return self.img


# ---------------------------------------------------------------- label with pointer line
class Label(Widget):
    def init(self):
        self.dur = 0.4
        size = self.s.get("size", 0.022) * self.H
        f = F(self.s.get("font", "oswald"), size)
        txt = self.s.get("text", "")
        tw = int(f.getlength(txt)) + 8
        to = self.s.get("to")
        col = rgba(self.s.get("color", "#FFFFFF"))
        if to:
            tx, ty = to[0] * self.W, to[1] * self.H
        else:
            tx, ty = None, None
        pad = int(size)
        xs = [self.x - tw / 2, self.x + tw / 2] + ([tx] if tx is not None else [])
        ys = [self.y - size, self.y + size] + ([ty] if ty is not None else [])
        x0, y0, x1, y1 = min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad
        img = Image.new("RGBA", (int(x1 - x0), int(y1 - y0)), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        if tx is not None:
            sx = self.x + (tw / 2 if tx > self.x else -tw / 2)
            d.line([(sx - x0, self.y - y0), (tx - x0, ty - y0)], fill=col, width=max(2, int(size * 0.08)))
            r = size * 0.15
            d.ellipse([tx - x0 - r, ty - y0 - r, tx - x0 + r, ty - y0 + r], fill=col)
        d.text((self.x - x0, self.y - y0), txt, font=f, fill=col, anchor="mm")
        img = soft_shadow(img, size * 0.15, 0.7)
        self.img = to_np(img)
        self.x, self.y = (x0 + x1) / 2, (y0 + y1) / 2

    def patch(self, q):
        return self.img


# ---------------------------------------------------------------- stamp (MYTH / GALAT / SACH)
class Stamp(Widget):
    def init(self):
        self.dur = 0.01
        size = self.s.get("size", 0.08) * self.H
        f = F(self.s.get("font", "anton"), size)
        txt = self.s.get("text", "MYTH")
        col = rgba(self.s.get("color", "#D7263D"))
        tw = int(f.getlength(txt))
        pad = int(size * 0.35)
        w, h = tw + 2 * pad, int(size * 1.35)
        img = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([10, 10, w + 10, h + 10], radius=int(size * 0.15), outline=col, width=max(4, int(size * 0.08)))
        d.text((w / 2 + 10, h / 2 + 10), txt, font=f, fill=col, anchor="mm")
        # worn ink texture
        arr = np.asarray(img).copy()
        rng = np.random.default_rng(len(txt))
        noise = cv2.GaussianBlur(rng.random(arr.shape[:2]).astype(np.float32), (0, 0), 2)
        arr[..., 3] = (arr[..., 3] * np.clip(0.55 + noise * 0.8, 0, 1)).astype(np.uint8)
        img = Image.fromarray(arr).rotate(float(self.s.get("rot", -10)), resample=Image.BICUBIC, expand=True)
        self.img = to_np(img)
        self.events.append((self.at + 0.12, "impact", 0.8))

    def appear(self, tl):
        p = clamp((tl - self.at) / 0.18)
        return 1.0 + 0.8 * (1 - ease_out(p, 2)), min(1, p * 3), 0.0

    def patch(self, q):
        return self.img


# ---------------------------------------------------------------- big counting number
class BigNum(Widget):
    def init(self):
        self.size = self.s.get("size", 0.12) * self.H
        self.dur = float(self.s.get("dur", 1.0))
        self.v0, self.v1 = float(self.s.get("from", 0)), float(self.s.get("to", 42))
        self.dec = int(self.s.get("decimals", 0))
        st = self.s.get("style", "a")
        acc = self.look["accents"].get(st, self.look["accents"]["a"])
        self.c1, self.c2 = hex2rgb(acc[0]), hex2rgb(acc[1])
        for k in range(8):
            self.events.append((self.at + self.dur * k / 8, "tick", 0.35))

    def patch(self, q):
        v = self.v0 + (self.v1 - self.v0) * ease_out(q, 3)
        txt = f"{self.s.get('prefix', '')}{v:.{self.dec}f}{self.s.get('suffix', '')}"
        return render_text_block(txt, self.s.get("font", self.look.get("font", "anton")), self.size, self.c1, self.c2, hex2rgb(self.look.get("glow", "#FFB347")))


# ---------------------------------------------------------------- comparison bars
class Bars(Widget):
    def init(self):
        self.items = self.s.get("items", [])
        self.w = self.s.get("w", 0.7) * self.W
        self.h = self.s.get("h", 0.3) * self.H
        self.dur = float(self.s.get("dur", 0.9))
        self.events.append((self.at, "swish", 0.5))

    def patch(self, q):
        n = max(1, len(self.items))
        img = Image.new("RGBA", (int(self.w), int(self.h)), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        vmax = max(float(i.get("value", 1)) for i in self.items) or 1
        bw = self.w / (n * 1.6)
        fl = F(self.look.get("font", "anton"), bw * 0.32)
        accs = list(self.look["accents"].values())
        for k, it in enumerate(self.items):
            p = ease_out(clamp(q * 1.3 - k * 0.2), 3)
            v = float(it.get("value", 1)) / vmax
            x = bw * 0.3 + k * bw * 1.6
            top = self.h * 0.85 - (self.h * 0.62) * v * p
            c1, c2 = hex2rgb(it.get("color", accs[k % len(accs)][0])), hex2rgb(accs[k % len(accs)][1])
            for yy in range(int(top), int(self.h * 0.85)):
                t = (yy - top) / max(1, self.h * 0.85 - top)
                d.line([(x, yy), (x + bw, yy)], fill=tuple(int(a + (b - a) * t) for a, b in zip(c1, c2)) + (255,))
            d.text((x + bw / 2, self.h * 0.93), it.get("label", ""), font=fl, fill=(255, 255, 255, 255), anchor="mm")
            if p > 0.6:
                d.text((x + bw / 2, top - bw * 0.25), it.get("text", ""), font=fl, fill=(255, 255, 255, int(255 * clamp((p - 0.6) / 0.4))), anchor="mm")
        return to_np(soft_shadow(img, self.H * 0.008, 0.5, (0, int(self.H * 0.004))))


# ---------------------------------------------------------------- focus ring / crosshair
class Ring(Widget):
    def init(self):
        self.r = self.s.get("r", 0.05) * self.W
        self.dur = float(self.s.get("dur", 0.6))
        self.events.append((self.at, "tap", 0.5))

    def appear(self, tl):
        return 1.0, 1.0, 0.0

    def patch(self, q):
        r = self.r
        size = int(r * 3.2)
        img = np.zeros((size, size, 4), np.uint8)
        c = size // 2
        col = hex2rgb(self.s.get("color", "#FFFFFF"))
        p = ease_out(q)
        rr = int(r * (1.6 - 0.6 * p) * 4)
        a = int(255 * min(1, q * 3))
        cv2.circle(img, (c * 4, c * 4), rr, col + (a,), max(2, int(r * 0.07)), cv2.LINE_AA, shift=2)
        L = r * 0.35
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p1 = (int((c + dx * rr / 4 * 0.75) * 4), int((c + dy * rr / 4 * 0.75) * 4))
            p2 = (int((c + dx * (rr / 4 * 0.75 + L)) * 4), int((c + dy * (rr / 4 * 0.75 + L)) * 4))
            cv2.line(img, p1, p2, col + (a,), max(2, int(r * 0.06)), cv2.LINE_AA, shift=2)
        if self.s.get("text"):
            pil = Image.fromarray(img)
            f = F("oswald", r * 0.45)
            big = Image.new("RGBA", (size * 3, size), (0, 0, 0, 0))
            big.alpha_composite(pil, (size, 0))
            ImageDraw.Draw(big).text((size * 2.05, c), self.s["text"], font=f, fill=col + (a,), anchor="lm")
            return to_np(soft_shadow(big, r * 0.08, 0.6))
        return img


# ---------------------------------------------------------------- steps checklist
class Steps(Widget):
    def init(self):
        self.items = self.s.get("items", [])
        self.size = self.s.get("size", 0.035) * self.H
        self.times = self.s.get("_times") or [self.at + 0.5 * k for k in range(len(self.items))]
        for t in self.times:
            self.events.append((t, "tap", 0.6))
        self.dur = max(0.01, (self.times[-1] - self.at) + 0.4 if self.times else 0.4)

    def appear(self, tl):
        return 1.0, 1.0, 0.0

    def patch(self, q):
        T = self.at + q * self.dur
        f = F(self.look.get("font", "anton"), self.size)
        lh = self.size * 1.5
        w = int(max(f.getlength(t) for t in self.items) + self.size * 2.2) if self.items else 10
        h = int(lh * len(self.items) + self.size)
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        acc = hex2rgb(self.look["accents"]["a"][0])
        for k, (t, tt) in enumerate(zip(self.items, self.times)):
            p = clamp((T - tt) / 0.25)
            if p <= 0:
                continue
            y = k * lh + self.size * 0.2
            a = int(255 * p)
            bx = self.size * 0.9
            d.rounded_rectangle([0, y, bx, y + bx], radius=int(bx * 0.2), outline=(255, 255, 255, a), width=max(2, int(bx * 0.08)))
            if p > 0.5:
                d.line([(bx * 0.2, y + bx * 0.5), (bx * 0.42, y + bx * 0.75), (bx * 0.85, y + bx * 0.2)], fill=acc + (a,), width=max(3, int(bx * 0.14)))
            d.text((bx * 1.4, y + bx / 2), t, font=f, fill=(255, 250, 240, a), anchor="lm")
        return to_np(soft_shadow(img, self.size * 0.2, 0.6))


class Text(Widget):
    def init(self):
        self.dur = 0.3
        st = self.s.get("style", "main")
        acc = self.look["accents"].get(st)
        tc = hex2rgb(self.s.get("color", self.look.get("text", "#FFF3DC")))
        c1, c2 = (hex2rgb(acc[0]), hex2rgb(acc[1])) if acc else (tc, tc)
        self.img = render_text_block(self.s.get("t", ""), self.s.get("font", self.look.get("font", "anton")), self.s.get("size", 0.05) * self.H, c1, c2, hex2rgb(self.look.get("glow", "#FFB347")))

    def patch(self, q):
        return self.img


def render_text_block(txt, font, size, c1, c2, glow, glow_amt=0.55):
    f = F(font, size)
    bb = f.getbbox(txt)
    pad = int(size * 0.6)
    w, h = bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((pad - bb[0], pad - bb[1]), txt, font=f, fill=255)
    m = np.asarray(mask).astype(np.float32) / 255
    grad = np.linspace(0, 1, h)[:, None, None]
    col = np.array(c1, np.float32)[None, None] * (1 - grad) + np.array(c2, np.float32)[None, None] * grad
    g = cv2.GaussianBlur(m, (0, 0), size * 0.22) * glow_amt
    sh = cv2.GaussianBlur(m, (0, 0), size * 0.08)
    sh = np.roll(sh, int(size * 0.04), 0) * 0.5
    out = np.zeros((h, w, 4), np.float32)
    # dark shadow, coloured glow, fill
    a_sh = sh
    a_g = g
    rgb = np.zeros((h, w, 3), np.float32)
    a = np.zeros((h, w), np.float32)
    for lay_rgb, lay_a in ((np.zeros(3, np.float32)[None, None], a_sh), (np.array(glow, np.float32)[None, None], a_g), (col, m)):
        lay_a = np.clip(lay_a, 0, 1)
        rgb = rgb * (1 - lay_a[..., None]) + lay_rgb * lay_a[..., None]
        a = a + lay_a * (1 - a)
    out[..., :3] = np.where(a[..., None] > 1e-4, rgb / np.maximum(a[..., None], 1e-4) * np.minimum(1, a[..., None] / np.maximum(a[..., None], 1e-4)), 0)
    out[..., 3] = a * 255
    return np.clip(out, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- blood / liquid drip
class Drip(Widget):
    """A glossy drop forms at (x, y), stretches, and falls, leaving a thin trail. Repeats "drops" times."""
    def init(self):
        self.r = self.s.get("size", 0.012) * self.H
        self.fall = self.s.get("fall", 0.12) * self.H
        self.dur = float(self.s.get("dur", 1.4))
        self.n = int(self.s.get("drops", 2))
        self.col = np.array(hex2rgb(self.s.get("color", "#A3081A")), np.float32)
        r = self.r
        self.pw, self.ph = int(r * 6), int(self.fall + r * 8)
        self.ox, self.oy = self.pw / 2, r * 2.0
        # widget anchor = patch centre; shift so the drop origin sits at (x, y)
        self.x = self.x
        self.y = self.y - self.oy + self.ph / 2

    def appear(self, tl):
        return 1.0, 1.0, 0.0

    def _drop(self, img, cx, cy, r, stretch):
        S = 4
        col = tuple(int(v) for v in self.col) + (255,)
        dark = tuple(int(v * 0.55) for v in self.col) + (255,)
        top = (cx, cy - r * (1.2 + stretch))
        pts = np.array([[cx - r * 0.75, cy - r * 0.3], top, [cx + r * 0.75, cy - r * 0.3]], np.float32) * S
        cv2.circle(img, (int(cx * S), int(cy * S)), int(r * S), dark, -1, cv2.LINE_AA, shift=2)
        cv2.fillPoly(img, [pts.astype(np.int32)], dark, cv2.LINE_AA, shift=2)
        cv2.circle(img, (int((cx - r * 0.08) * S), int((cy - r * 0.08) * S)), int(r * 0.85 * S), col, -1, cv2.LINE_AA, shift=2)
        cv2.circle(img, (int((cx - r * 0.35) * S), int((cy - r * 0.4) * S)), max(1, int(r * 0.22 * S)), (255, 235, 235, 230), -1, cv2.LINE_AA, shift=2)

    def patch(self, q):
        img = np.zeros((self.ph, self.pw, 4), np.uint8)
        T = q * self.dur
        per = self.dur / self.n
        # small bead that stays at the source
        bead = min(1, T / 0.3)
        self._drop(img, self.ox, self.oy, self.r * 0.55 * bead, 0.0)
        for k in range(self.n):
            t = T - k * per
            if t <= 0:
                continue
            p = min(1, t / per)
            if p < 0.45:  # grow + stretch
                g = ease_out(p / 0.45, 2)
                self._drop(img, self.ox, self.oy + self.r * 0.8 * g, self.r * (0.5 + 0.5 * g), 0.6 * g)
            elif p < 1:
                f = ease_in((p - 0.45) / 0.55, 2)
                y = self.oy + self.r * 0.8 + f * self.fall
                trail = np.zeros_like(img)
                cv2.line(trail, (int(self.ox), int(self.oy)), (int(self.ox), int(y)), tuple(int(v * 0.7) for v in self.col) + (150,), max(1, int(self.r * 0.25)), cv2.LINE_AA)
                img = np.maximum(img, trail)
                self._drop(img, self.ox, y, self.r * (1 - 0.15 * f), 0.9 + 1.2 * f)
        return cv2.GaussianBlur(img, (0, 0), 0.6)


TYPES = {"drip": Drip, "counter": Counter, "clock": Clock, "gauge": Gauge, "draw": Draw, "highlight": Highlight, "doc": Doc,
         "label": Label, "stamp": Stamp, "bignum": BigNum, "bars": Bars, "ring": Ring, "steps": Steps, "text": Text}


def make_widget(spec, W, H, look, t0, t_at, dur_shot):
    cls = TYPES.get(spec.get("type"))
    if not cls:
        raise ValueError("unknown widget type: %s" % spec.get("type"))
    return cls(spec, W, H, look, t0, t_at, dur_shot)
