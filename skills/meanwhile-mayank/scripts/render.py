"""Render a finished video from plan.json + the user's images + voice-over.

    python3 render.py plan.json out.mp4 [--workers 4] [--preview] [--stills 1.5,8,20] [--from 0 --to 30]

--preview   half resolution, fast encode (for checking)
--stills    only write PNG frames at these times (seconds) next to out.mp4, no video
--from/--to render only that time range (no audio mix), e.g. a 30-second preview

See references/plan-format.md for every field. Flow inside:
 words.json timing -> shot start/end from each shot's "say" text -> per-frame compositing
 (background + camera move, green-screen layers with entrance motion/motion blur, widgets,
 particles, word-by-word captions) -> transitions -> colour grade -> x264
 -> audio: fresh music + fresh SFX at the animation events + voice, ducked and loudness-normalised.
"""
import os, sys, json, math, argparse, subprocess, re, glob, time, shutil, tempfile
from multiprocessing import Pool
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (RATIOS, font_path, hex2rgb, clamp, smooth, ease_in_out, ease_out, ease_in, ease_out_back,
                    norm_word, words_of, load_json, save_json, audio_duration)
from keyer import key_image, load_rgb
import widgets as WG

TRANS_DUR = {"cut": 0.0, "whip_left": 0.32, "whip_right": 0.32, "whip_up": 0.32, "whip_down": 0.32,
             "zoom_blur": 0.4, "zoom_out": 0.4, "defocus": 0.45, "flash": 0.3, "slide_push": 0.45, "fade": 0.5}
TRANS_SFX = {"whip_left": "whoosh", "whip_right": "whoosh", "whip_up": "whoosh", "whip_down": "whoosh",
             "zoom_blur": "zoom", "zoom_out": "whoosh_deep", "defocus": "whoosh", "flash": "impact", "slide_push": "whoosh", "fade": None, "cut": None}

DEFAULT_LOOK = {
    "font": "anton", "text": "#FFF3DC", "glow": "#FFB347",
    "accents": {"a": ["#FFD98A", "#F39A2B"], "b": ["#FF7A93", "#E5284F"], "c": ["#A6EEFF", "#36B5F0"]},
    "grade": {"contrast": 1.06, "saturation": 1.06, "warmth": 0.02, "tint": 0.0, "vignette": 0.32,
              "grain": 0.02, "bloom": 0.1, "shadows": None, "highlights": None},
}


# =============================================================== plan / timing
class Plan:
    def __init__(self, path, preview=False):
        self.path = path
        self.dir = os.path.dirname(os.path.abspath(path))
        p = load_json(path)
        self.p = p
        W, H = RATIOS.get(p.get("ratio", "9:16"), RATIOS["9:16"])
        if p.get("size"):
            W, H = p["size"]
        self.scale = 0.5 if preview else 1.0
        self.W, self.H = int(W * self.scale) // 2 * 2, int(H * self.scale) // 2 * 2
        self.fps = int(p.get("fps", 30))
        self.img_dir = self._abs(p.get("images", "images"))
        self.voice = self._abs(p["voice"]) if p.get("voice") else None
        self.words = load_json(self._abs(p.get("words", "words.json")))["words"] if self.voice else []
        look = json.loads(json.dumps(DEFAULT_LOOK))
        for k, v in (p.get("look") or {}).items():
            if isinstance(v, dict) and isinstance(look.get(k), dict):
                look[k].update(v)
            else:
                look[k] = v
        self.look = look
        self.cut_dir = os.path.join(self.dir, "_cutouts")
        self._timeline()

    def _abs(self, f):
        return f if os.path.isabs(f) else os.path.join(self.dir, f)

    def image(self, ref):
        """'07' / 7 / '07_EL_boy' / 'file.png' -> path"""
        ref = str(ref)
        direct = os.path.join(self.img_dir, ref)
        if os.path.exists(direct):
            return direct
        m = re.match(r"^\s*0*(\d+)", ref)
        files = [f for f in glob.glob(os.path.join(self.img_dir, "**", "*"), recursive=True)
                 if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]
        if m:
            n = int(m.group(1))
            for f in sorted(files):
                mm = re.match(r"^\D*0*(\d+)", os.path.basename(f))
                if mm and int(mm.group(1)) == n:
                    return f
        for f in files:
            if os.path.basename(f).lower().startswith(ref.lower()):
                return f
        raise FileNotFoundError(f"image '{ref}' not found in {self.img_dir}")

    def _timeline(self):
        shots = self.p["shots"]
        if not self.voice:  # no voice-over: every shot gives its own "dur" (seconds)
            t = 0.0
            for sh in shots:
                sh["_w0"] = sh["_w1"] = 0
                sh["_start"] = t
                t += float(sh.get("dur", 3.0))
                sh["_end"] = t
                sh["_dur"] = float(sh.get("dur", 3.0))
            self.duration = t
            self.shots = shots
            self.nframes = int(round(self.duration * self.fps))
            return
        sw = [norm_word(w["w"]) for w in self.words]
        k = 0
        starts = []
        for i, sh in enumerate(shots):
            say = words_of(sh.get("say", ""))
            n = len(say)
            got = sw[k:k + n]
            want = [norm_word(w) for w in say]
            if got != want:
                bad = next((j for j in range(min(len(got), len(want))) if got[j] != want[j]), min(len(got), len(want)))
                ctx = " ".join(sw[k + bad: k + bad + 6])
                raise SystemExit(f"Shot {i + 1}: 'say' does not match the script at word {k + bad + 1}: "
                                 f"plan has '{' '.join(say[bad:bad + 6])}', script has '{ctx}'. "
                                 "Each shot's say must be the next exact words of script.txt.")
            sh["_w0"], sh["_w1"] = k, k + n
            starts.append(self.words[k]["s"] if n else (starts[-1] if starts else 0))
            k += n
        if k != len(sw):
            raise SystemExit(f"The shots cover {k} words but the script has {len(sw)}. Missing from: '{' '.join(sw[k:k + 8])}'")
        vdur = audio_duration(self.voice)
        self.duration = max(vdur + float(self.p.get("tail", 0.7)), self.words[-1]["e"] + 0.5)
        lead = float(self.p.get("cut_lead", 0.06))
        for i, sh in enumerate(shots):
            sh["_start"] = 0.0 if i == 0 else max(0.0, starts[i] - lead)
        for i, sh in enumerate(shots):
            sh["_end"] = shots[i + 1]["_start"] if i + 1 < len(shots) else self.duration
            sh["_dur"] = max(0.2, sh["_end"] - sh["_start"])
        self.shots = shots
        self.nframes = int(round(self.duration * self.fps))

    def cue(self, sh, v, default=0.0):
        """Local seconds inside the shot for a cue: number (seconds) or a word of the shot's say text."""
        if v is None:
            return default
        if isinstance(v, (int, float)):
            return float(v)
        s = str(v)
        occ = 1
        m = re.match(r"^(.*)#(\d+)$", s)
        if m:
            s, occ = m.group(1), int(m.group(2))
        target = [norm_word(x) for x in words_of(s)]
        if not target:
            return default
        n = 0
        for j in range(sh["_w0"], sh["_w1"]):
            if all(j + q < sh["_w1"] and norm_word(self.words[j + q]["w"]).startswith(target[q]) for q in range(len(target))):
                n += 1
                if n == occ:
                    return max(0.0, self.words[j]["s"] - sh["_start"])
        print(f"  warning: cue '{v}' not found in shot text '{sh.get('say', '')[:50]}...'; using {default:.2f}s")
        return default


# =============================================================== backgrounds
def board_bg(W, H, spec, seed=0):
    cols = [np.array(hex2rgb(c), np.float32) for c in spec.get("colors", ["#2a1806", "#c28e1c", "#e0b23e"])]
    y = np.linspace(0, 1, H)[:, None]
    if len(cols) == 1:
        cols = cols * 2
    stops = np.linspace(0, 1, len(cols))
    img = np.zeros((H, W, 3), np.float32)
    for c in range(3):
        img[..., c] = np.interp(y, stops, [cc[c] for cc in cols])
    lx, ly = spec.get("light", [0.5, 0.4])
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx / W - lx) * 1.0) ** 2 + ((yy / H - ly) * (H / W) * 0.6) ** 2)
    img *= (1.0 + spec.get("glow", 0.22) * np.exp(-(d / 0.45) ** 2))[..., None]
    tex = spec.get("texture", "lines")
    rng = np.random.default_rng(seed)
    if tex == "lines":
        step = max(8, int(H * 0.021))
        m = ((yy.astype(int) % step) < max(1, H // 900)).astype(np.float32)
        img *= (1 - 0.06 * m)[..., None]
    elif tex == "grid":
        step = max(8, int(W * 0.05))
        m = (((yy.astype(int) % step) < 2) | ((xx.astype(int) % step) < 2)).astype(np.float32)
        img *= (1 - 0.07 * m)[..., None]
    elif tex == "dots":
        step = max(8, int(W * 0.04))
        m = (((yy.astype(int) % step) < 3) & ((xx.astype(int) % step) < 3)).astype(np.float32)
        img *= (1 - 0.1 * m)[..., None]
    if tex in ("paper", "lines", "grid", "dots"):
        n = cv2.GaussianBlur(rng.standard_normal((H, W)).astype(np.float32), (0, 0), 1.2)
        img *= (1 + 0.025 * n)[..., None]
    return np.clip(img, 0, 255).astype(np.uint8)


def cover(img, W, H, extra=1.0):
    h, w = img.shape[:2]
    s = max(W / w, H / h) * extra
    out = cv2.resize(img, (max(1, int(round(w * s))), max(1, int(round(h * s)))), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    return out


# =============================================================== captions
class CaptionBlock:
    def __init__(self, lines, look, W, H, t_start, t_end):
        self.look = look
        self.W, self.H = W, H
        self.t_start, self.t_end = t_start, t_end
        portrait = H / W >= 1.6
        cap1 = (0.040 if portrait else 0.052) * H * float(look.get("text_scale", 1.0))
        self.left = (0.085 if portrait else 0.055) * W
        self.top = (0.125 if portrait else 0.075) * H
        if look.get("text_pos") == "center":
            self.top = 0.2 * H
        self.items = []  # (word_patch, blurred_patch, x, y, t_word, is_accent)
        y = self.top
        font = look.get("font", "anton")
        for li, ln in enumerate(lines):
            st = ln.get("style", "main" if li == 0 else "a")
            cap = cap1 * (1.0 if st == "main" else 1.5) * float(ln.get("scale", 1.0))
            acc = look["accents"].get(st)
            if acc:
                c1, c2 = hex2rgb(acc[0]), hex2rgb(acc[1])
                glow = hex2rgb(acc[1])
            else:
                tc = hex2rgb(look.get("text", "#FFF3DC"))
                c1 = tuple(min(255, int(v * 1.0 + 10)) for v in tc)
                c2 = tuple(int(v * 0.9) for v in tc)
                glow = hex2rgb(look.get("glow", "#FFB347"))
            words = ln["t"].split()
            f = WG.F(font, 10)
            hcap = f.getbbox("H")[3] - f.getbbox("H")[1]
            px = cap / hcap * 10
            maxw = W - 2 * self.left
            fs = WG.F(font, px)
            while fs.getlength(ln["t"]) > maxw and px > cap / hcap * 10 * 0.72:
                px *= 0.95
                fs = WG.F(font, px)
            # wrap if still too long
            rows, cur = [], []
            for w_ in words:
                if cur and fs.getlength(" ".join(cur + [w_])) > maxw:
                    rows.append(cur)
                    cur = [w_]
                else:
                    cur.append(w_)
            rows.append(cur)
            space = fs.getlength(" ")
            asc = fs.getbbox("H")[1]
            capp = fs.getbbox("H")[3] - asc
            t0 = ln["_t"]
            k = 0
            for row in rows:
                x = self.left
                for w_ in row:
                    patch = WG.render_text_block(w_, font, px, c1, c2, glow, 0.5 if st == "main" else 0.6)
                    pad = int(px * 0.6)
                    bb = fs.getbbox(w_)
                    blurred = cv2.GaussianBlur(patch, (0, 0), max(1.0, px * 0.06))
                    tw = t0 + k * float(look.get("word_stagger", 0.085))
                    self.items.append((patch, blurred, x - pad + bb[0], y - pad - asc + bb[1] - asc * 0 , tw, st != "main", px))
                    x += fs.getlength(w_) + space
                    k += 1
                y += capp * 1.32
            y += capp * 0.08

    def draw(self, frame_f, t):
        if t < self.t_start or t > self.t_end + 0.15:
            return
        out_a = 1.0 if t <= self.t_end else 1 - (t - self.t_end) / 0.15
        for patch, blurred, x, y, tw, acc, px in self.items:
            p = clamp((t - tw) / 0.18)
            if p <= 0:
                continue
            e = ease_out(p, 3)
            dy = (1 - e) * px * 0.25
            a = e * out_a
            if p < 1:
                src = (patch.astype(np.float32) * e + blurred.astype(np.float32) * (1 - e))
            else:
                src = patch.astype(np.float32)
            if acc and p < 1:
                s = 1 + 0.08 * (1 - ease_out_back(p, 2))
                h, w = src.shape[:2]
                src = cv2.resize(src, (int(w * s), int(h * s)))
                x2, y2 = x - (src.shape[1] - w) / 2, y - (src.shape[0] - h) / 2
            else:
                x2, y2 = x, y
            blend(frame_f, src, x2, y2 + dy, a)


# =============================================================== compositing helpers
def blend(dst, src, x, y, alpha=1.0):
    """dst float32 HxWx3; src RGBA (uint8 or float 0..255) placed with top-left at x,y."""
    H, W = dst.shape[:2]
    x, y = int(round(x)), int(round(y))
    h, w = src.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32)
    a = s[..., 3:4] / 255.0 * alpha
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1 - a) + s[..., :3] * a


def warp_rgba(src, M, W, H, motion=None):
    """Affine-warp an RGBA image onto a WxH canvas region; returns (patch_float_premult, x0, y0) or None."""
    h, w = src.shape[:2]
    corners = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], np.float32) @ M.T
    pad = 2
    if motion is not None:
        pad += int(abs(motion[0]) + abs(motion[1])) + 2
    x0 = int(max(0, math.floor(corners[:, 0].min()) - pad))
    y0 = int(max(0, math.floor(corners[:, 1].min()) - pad))
    x1 = int(min(W, math.ceil(corners[:, 0].max()) + pad))
    y1 = int(min(H, math.ceil(corners[:, 1].max()) + pad))
    if x1 <= x0 or y1 <= y0:
        return None
    M2 = M.copy()
    M2[0, 2] -= x0
    M2[1, 2] -= y0
    pm = src.astype(np.float32)
    pm[..., :3] *= pm[..., 3:4] / 255.0
    out = cv2.warpAffine(pm, M2, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    if motion is not None:
        dx, dy = motion
        L = int(math.hypot(dx, dy))
        if L >= 3:
            L = min(L, 160)
            k = np.zeros((2 * L + 1, 2 * L + 1), np.float32)
            cv2.line(k, (L - int(dx * L / max(1, math.hypot(dx, dy)) / 1), L - int(dy * L / max(1, math.hypot(dx, dy)))),
                     (L, L), 1.0, 1)
            k /= k.sum()
            out = cv2.filter2D(out, -1, k)
    return out, x0, y0


def comp_premult(dst, patch, x0, y0, alpha=1.0):
    h, w = patch.shape[:2]
    a = patch[..., 3:4] / 255.0 * alpha
    dst[y0:y0 + h, x0:x0 + w] = dst[y0:y0 + h, x0:x0 + w] * (1 - a) + patch[..., :3] * alpha


def polaroid(rgba, tape=True, seed=0):
    h, w = rgba.shape[:2]
    b = int(w * 0.06)
    out = np.zeros((h + b + int(w * 0.2), w + 2 * b, 4), np.uint8)
    out[..., :3] = (248, 246, 240)
    out[..., 3] = 255
    a = rgba[..., 3:4].astype(np.float32) / 255
    region = out[b:b + h, b:b + w, :3].astype(np.float32)
    out[b:b + h, b:b + w, :3] = (region * (1 - a) + rgba[..., :3] * a).astype(np.uint8)
    if tape:
        rng = np.random.default_rng(seed)
        tw, th = int(w * 0.35), int(w * 0.09)
        tp = np.zeros((th, tw, 4), np.uint8)
        tp[..., :3] = (226, 214, 180)
        tp[..., 3] = 190
        M = cv2.getRotationMatrix2D((tw / 2, th / 2), rng.uniform(-12, 12), 1)
        tp = cv2.warpAffine(tp, M, (tw, th))
        cx = out.shape[1] // 2 - tw // 2
        reg = out[0:th, cx:cx + tw].astype(np.float32)
        aa = tp[..., 3:4] / 255.0
        out[0:th, cx:cx + tw, :3] = (reg[..., :3] * (1 - aa) + tp[..., :3] * aa).astype(np.uint8)
    return out


# =============================================================== rigging / helpers
def autotrim(img, thr=10):
    """Remove flat black (or white) letterbox / pillarbox bars."""
    g = img.mean(2)
    def edge(arr):
        return (arr < thr) | (arr > 255 - thr)
    rows = ~(edge(g.mean(1)) & (g.std(1) < 4))
    cols = ~(edge(g.mean(0)) & (g.std(0) < 4))
    if rows.sum() < 10 or cols.sum() < 10:
        return img
    y0, y1 = np.argmax(rows), len(rows) - np.argmax(rows[::-1])
    x0, x1 = np.argmax(cols), len(cols) - np.argmax(cols[::-1])
    return img[y0:y1, x0:x1]


def color_match(rgba, bg, strength=0.35):
    """Pull a cut-out's colour and brightness toward the background's light (so it sits in the scene)."""
    lab = cv2.cvtColor(rgba[..., :3], cv2.COLOR_RGB2LAB).astype(np.float32)
    blab = cv2.cvtColor(bg, cv2.COLOR_RGB2LAB).astype(np.float32)
    m = rgba[..., 3] > 128
    if m.sum() < 10:
        return rgba
    for c, k in ((0, 0.5), (1, 1.0), (2, 1.0)):
        d = blab[..., c].mean() - lab[..., c][m].mean()
        lab[..., c] += d * strength * k
    out = rgba.copy()
    out[..., :3] = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)
    return out


def keyframe(keys, t, base):
    """keys: [{"t": 0, "x": .., "y": .., "rot": .., "s": .., "a": .., "ease": "inout|out|in|linear"}, ...]"""
    cur = dict(base)
    vals = {}
    for k in ("x", "y", "rot", "s", "a"):
        pts = [(float(kf["t"]), float(kf[k]), kf.get("ease", "inout")) for kf in keys if k in kf]
        if not pts:
            continue
        if t <= pts[0][0]:
            vals[k] = pts[0][1]
            continue
        vals[k] = pts[-1][1]
        for (t0, v0, _), (t1, v1, ez) in zip(pts, pts[1:]):
            if t0 <= t <= t1:
                q = (t - t0) / max(1e-6, t1 - t0)
                q = {"out": ease_out(q, 3), "in": ease_in(q, 2), "linear": q, "back": ease_out_back(q, 1.4)}.get(ez, ease_in_out(q))
                vals[k] = v0 + (v1 - v0) * q
                break
    cur.update(vals)
    return cur


def _bone_angle(b, tl, tg):
    a = 0.0
    if "angle" in b:
        ang = b["angle"]
        if isinstance(ang, (int, float)):
            a = float(ang)
        else:
            a = keyframe([{"t": k[0], "x": k[1], "ease": (k[2] if len(k) > 2 else "inout")} for k in ang], tl, {"x": 0})["x"]
    if b.get("wiggle"):
        amp, freq, t0, t1 = (list(b["wiggle"]) + [0, 99])[:4]
        if t0 <= tl <= t1:
            env = min(1, (tl - t0) / 0.15, (t1 - tl) / 0.15)
            a += amp * math.sin(2 * math.pi * freq * (tl - t0)) * env
    if b.get("sway"):
        amp, freq = (list(b["sway"]) + [0.25])[:2]
        a += amp * math.sin(2 * math.pi * freq * tg + b.get("pivot", [0, 0])[0] * 7)
    return a


def rig_deform(L, tl, t_shot0, src=None):
    """Bend a cut-out with simple bones (inverse-mapped skinning) + breathing. Positive angle = clockwise."""
    src = L["rgba"] if src is None else src
    h, w = src.shape[:2]
    if L.get("_grid") is None or L["_grid"][0].shape != (h, w):
        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
        L["_grid"] = (xs, ys)
    xs, ys = L["_grid"]
    X, Y = xs.copy(), ys.copy()
    sp = L["spec"]
    tg = t_shot0 + tl
    br = sp.get("breathe")
    if br:
        amp = float(br.get("amp", 0.012)) if isinstance(br, dict) else 0.012
        per = float(br.get("period", 3.2)) if isinstance(br, dict) else 3.2
        pv = float(br.get("pivot_v", 0.8)) * h if isinstance(br, dict) else 0.8 * h
        k = 1 + amp * math.sin(2 * math.pi * tg / per)
        wgt = np.clip((pv - Y) / (0.1 * h), 0, 1)
        Y = pv + (Y - pv) / (1 + (k - 1) * wgt)
    for b in sp.get("bones", []):
        ang = _bone_angle(b, tl, tg)
        if abs(ang) < 0.01:
            continue
        px, py = b["pivot"][0] * w, b["pivot"][1] * h
        soft = float(b.get("soft", 0.06)) * h
        reg = b.get("region", "above")
        if reg == "above":
            wgt = np.clip((py + soft - Y) / (2 * soft), 0, 1)
        elif reg == "below":
            wgt = np.clip((Y - py + soft) / (2 * soft), 0, 1)
        elif reg == "left":
            wgt = np.clip((px + soft - X) / (2 * soft), 0, 1)
        elif reg == "right":
            wgt = np.clip((X - px + soft) / (2 * soft), 0, 1)
        else:
            wgt = np.ones_like(X)
        if b.get("box"):
            u0, v0, u1, v1 = b["box"]
            f = soft
            bx = np.clip((X - u0 * w) / f + 0.5, 0, 1) * np.clip((u1 * w - X) / f + 0.5, 0, 1)
            by = np.clip((Y - v0 * h) / f + 0.5, 0, 1) * np.clip((v1 * h - Y) / f + 0.5, 0, 1)
            wgt = wgt * bx * by
        wgt = wgt * wgt * (3 - 2 * wgt)
        th = -math.radians(ang) * wgt  # inverse rotation
        c, s_ = np.cos(th), np.sin(th)
        dx, dy = X - px, Y - py
        X, Y = px + dx * c - dy * s_, py + dx * s_ + dy * c
    return cv2.remap(src, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def draw_contact(frame, x, y, ew, eh, opacity):
    H, W = frame.shape[:2]
    rx, ry = int(ew), int(eh * 3)
    x0, y0, x1, y1 = max(0, int(x - rx)), max(0, int(y - ry)), min(W, int(x + rx)), min(H, int(y + ry))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d = ((xx - x) / (ew / 2)) ** 2 + ((yy - y) / (eh / 2)) ** 2
    a = (np.exp(-d * 1.2) * opacity)[..., None]
    frame[y0:y1, x0:x1] *= (1 - a * 0.85)


# =============================================================== shot renderer
class Shot:
    def __init__(self, plan, idx):
        self.plan = plan
        self.idx = idx
        self.s = plan.shots[idx]
        self.W, self.H = plan.W, plan.H
        self.start, self.end, self.dur = self.s["_start"], self.s["_end"], self.s["_dur"]
        self.events = []
        self.loaded = False

    # ---------------------------------------------------------------- load assets
    def load(self):
        if self.loaded:
            return
        s, W, H, plan = self.s, self.W, self.H, self.plan
        cam = s.get("camera", {})
        z = cam.get("zoom", [1.0, 1.06])
        self.z0, self.z1 = float(z[0]), float(z[1])
        pan = cam.get("pan", [0, 0, 0, 0])
        self.pan = [float(v) for v in (pan + [0, 0, 0, 0])[:4]]
        self.shake = float(cam.get("shake", 0))
        self.cam_ease = cam.get("ease", "inout")
        need = max(self.z0, self.z1, 1.0) * (1 + 2 * max(abs(v) for v in self.pan) + 0.02)
        bg = s.get("bg", {"board": {}})
        if "image" in bg:
            img = load_rgb(plan.image(bg["image"]))[..., :3]
            if bg.get("autotrim", True):
                img = autotrim(img)
            if bg.get("crop"):
                x0, y0, x1, y1 = bg["crop"]
                hh, ww = img.shape[:2]
                img = img[int(y0 * hh):int(y1 * hh), int(x0 * ww):int(x1 * ww)]
            if bg.get("flip"):
                img = img[:, ::-1]
            self.bg = cover(img, W, H, 1.0)
            if max(W / img.shape[1], H / img.shape[0]) > 1.4:
                soft = cv2.GaussianBlur(self.bg, (0, 0), 1.6)
                self.bg = cv2.addWeighted(self.bg, 1.6, soft, -0.6, 0)
        elif "color" in bg:
            c = bg["color"] if isinstance(bg["color"], list) else [bg["color"], bg["color"]]
            self.bg = board_bg(W, H, {"colors": c, "texture": bg.get("texture", "none"), "glow": bg.get("glow", 0.15)}, self.idx)
        else:
            self.bg = board_bg(W, H, bg.get("board", bg), self.idx)
        self.bg_scale0 = 1.0
        blur = float(s.get("bg_blur", 0)) * H
        if blur > 0.5:
            self.bg = cv2.GaussianBlur(self.bg, (0, 0), blur)
        self.focus = s.get("focus", "none")
        if self.focus in ("in", "out"):
            self.bg_soft = cv2.GaussianBlur(self.bg, (0, 0), 0.012 * H)
        # layers
        self.layers = []
        for L in s.get("layers", []):
            if "image" not in L:
                continue
            swap = L.get("swap")
            if swap:
                # pose A -> pose B: keep both on the same canvas so they line up exactly
                ra = key_image(plan.image(L["image"]), None, crop=False)
                rb = key_image(plan.image(swap["image"]), None, crop=False)
                if rb.shape[:2] != ra.shape[:2]:
                    rb = cv2.resize(rb, (ra.shape[1], ra.shape[0]), interpolation=cv2.INTER_AREA)
                al = np.maximum(ra[..., 3], rb[..., 3])
                ys, xs = np.where(al > 20)
                m = int(max(al.shape) * 0.02)
                y0, y1 = max(0, ys.min() - m), min(al.shape[0], ys.max() + m + 1)
                x0, x1 = max(0, xs.min() - m), min(al.shape[1], xs.max() + m + 1)
                imgs = [ra[y0:y1, x0:x1].copy(), rb[y0:y1, x0:x1].copy()]
            else:
                imgs = [key_image(plan.image(L["image"]), plan.cut_dir)]

            def prep(rgba):
                if L.get("flip"):
                    rgba = rgba[:, ::-1].copy()
                if L.get("frame") == "polaroid":
                    rgba = polaroid(rgba, L.get("tape", True), self.idx)
                elif L.get("frame") == "card":
                    rgba = polaroid(rgba, False, self.idx)
                    rgba = rgba[: rgba.shape[0] - int(rgba.shape[1] * 0.14)]
                if L.get("match"):
                    rgba = color_match(rgba, self.bg, float(L["match"]))
                if L.get("blur"):  # depth of field for foreground / background layers
                    rgba = cv2.GaussianBlur(rgba, (0, 0), max(0.5, float(L["blur"]) * rgba.shape[0]))
                if L.get("bones") or L.get("breathe"):
                    ph, pw = int(rgba.shape[0] * 0.12), int(rgba.shape[1] * 0.15)
                    rgba = cv2.copyMakeBorder(rgba, ph, ph, pw, pw, cv2.BORDER_CONSTANT, value=0)
                return rgba
            imgs = [prep(im) for im in imgs]
            rgba = imgs[0]
            if L.get("bones") or L.get("breathe"):  # room to bend into
                ph, pw = int((rgba.shape[0] / 1.24) * 0.12), int((rgba.shape[1] / 1.30) * 0.15)
                L = dict(L)
                L["_pad"] = (pw / rgba.shape[1], ph / rgba.shape[0], (rgba.shape[1] - 2 * pw) / rgba.shape[1], (rgba.shape[0] - 2 * ph) / rgba.shape[0])
                bones = []
                ox, oy, fx, fy = L["_pad"]
                for b in L.get("bones", []):
                    b = dict(b)
                    b["pivot"] = [ox + b["pivot"][0] * fx, oy + b["pivot"][1] * fy]
                    if b.get("box"):
                        u0, v0, u1, v1 = b["box"]
                        b["box"] = [ox + u0 * fx, oy + v0 * fy, ox + u1 * fx, oy + v1 * fy]
                    b["soft"] = float(b.get("soft", 0.06)) * fy
                    bones.append(b)
                L["bones"] = bones
                if isinstance(L.get("breathe"), dict) and "pivot_v" in L["breathe"]:
                    L["breathe"] = dict(L["breathe"], pivot_v=oy + L["breathe"]["pivot_v"] * fy)
                if "h" in L:
                    L["h"] = float(L["h"]) / fy
            h, w = rgba.shape[:2]
            if "h" in L:
                target_h = float(L["h"]) * H
                sc = target_h / h
            elif "w" in L:
                sc = float(L["w"]) * W / w
            else:
                sc = 0.5 * H / h
            pre = sc * max(1.0, max(self.z0, self.z1) * float(L.get("scale_to", 1.0)) * 1.05)
            if pre < 1:
                imgs = [cv2.resize(im, (max(1, int(w * pre)), max(1, int(h * pre))), interpolation=cv2.INTER_AREA) for im in imgs]
                rgba = imgs[0]
                sc = sc / pre
            shadow = None
            if L.get("shadow", False):
                a = rgba[..., 3].astype(np.float32)
                r = max(2, int(0.012 * H / sc))
                pad = r * 3
                sh = np.zeros((a.shape[0] + 2 * pad, a.shape[1] + 2 * pad, 4), np.float32)
                sh[pad:-pad, pad:-pad, 3] = a
                sh[..., 3] = cv2.GaussianBlur(sh[..., 3], (0, 0), r) * float(L.get("shadow_opacity", 0.45))
                shadow = (sh.astype(np.uint8), pad)
            at = plan.cue(s, L.get("at"), 0.0)
            ent = L.get("in", "none" if L.get("keys") else ("fade" if at > 0 else "none"))
            entry_dur = float(L.get("dur", 0.45))
            out_at = plan.cue(s, L["out_at"], None) if "out_at" in L else None
            lay = dict(spec=L, rgba=rgba, sc=sc, shadow=shadow, at=at, ent=ent, edur=entry_dur, out_at=out_at)
            if swap:
                lay["rgba2"] = imgs[1]
                lay["swap_at"] = plan.cue(s, swap.get("at"), self.dur / 2)
                lay["swap_dur"] = float(swap.get("dur", 0.28))
                self.events.append((self.start + lay["swap_at"], swap.get("sfx", "swish"), 0.35))
            self.layers.append(lay)
            snd = {"drop": "impact", "slide_l": "swish", "slide_r": "swish", "slide_up": "swish", "slide_down": "swish",
                   "toss": "swish", "pop": "tap", "fade": None, "none": None, "grow": None}.get(ent)
            if L.get("sfx") is not None:
                snd = L.get("sfx") or None
            if snd:
                when = at + (entry_dur * 0.85 if ent == "drop" else 0.0)
                self.events.append((self.start + when, snd, 0.55 if snd != "impact" else 0.45))
        # widgets
        self.widgets = []
        for spec in s.get("widgets", []):
            spec = dict(spec)
            at = plan.cue(s, spec.get("at"), 0.0)
            if spec.get("type") == "steps" and spec.get("cues"):
                spec["_times"] = [plan.cue(s, c, at) for c in spec["cues"]]
            wdg = WG.make_widget(spec, W, H, plan.look, self.start, at, self.dur)
            for ev in wdg.events:
                self.events.append((self.start + ev[0],) + tuple(ev[1:]))
            self.widgets.append(wdg)
        # particles
        self.particles = None
        pt = s.get("particles")
        if pt and pt.get("kind", "none") != "none":
            self.particles = Particles(pt, W, H, seed=self.idx * 7 + 1)
        # captions
        self.blocks = []
        lines = s.get("text", [])
        blocks, cur = [], []
        for ln in lines:
            if isinstance(ln, str):
                ln = {"t": ln}
            ln = dict(ln)
            ln["_t"] = self.start + plan.cue(s, ln.get("cue"), 0.15 if not cur else 0.6)
            if ln.get("new") and cur:
                blocks.append(cur)
                cur = []
            cur.append(ln)
        if cur:
            blocks.append(cur)
        for bi, b in enumerate(blocks):
            t_s = b[0]["_t"]
            t_e = blocks[bi + 1][0]["_t"] - 0.02 if bi + 1 < len(blocks) else self.end
            self.blocks.append(CaptionBlock(b, plan.look, W, H, t_s, t_e))
        # manual sfx
        for e in s.get("sfx", []):
            self.events.append((self.start + plan.cue(s, e.get("at"), 0.0), e["name"], float(e.get("gain", 0.6))))
        self.loaded = True

    # ---------------------------------------------------------------- camera
    def cam(self, tl):
        p = clamp(tl / self.dur)
        e = ease_in_out(p) if self.cam_ease == "inout" else (ease_out(p, 2) if self.cam_ease == "out" else p)
        z = self.z0 + (self.z1 - self.z0) * e
        px = (self.pan[0] + (self.pan[2] - self.pan[0]) * e) * self.W
        py = (self.pan[1] + (self.pan[3] - self.pan[1]) * e) * self.H
        if self.shake:
            t = self.start + tl
            px += self.shake * self.W * (math.sin(t * 13.1) * 0.6 + math.sin(t * 7.3) * 0.4)
            py += self.shake * self.H * (math.sin(t * 11.7 + 1) * 0.6 + math.sin(t * 5.1) * 0.4)
        return z, px, py

    def cam_point(self, x, y, tl, par=1.0):
        z, px, py = self.cam(tl)
        zz = 1 + (z - 1) * par
        cx, cy = self.W / 2, self.H / 2
        return cx + (x - cx) * zz + px * par, cy + (y - cy) * zz + py * par, zz

    # ---------------------------------------------------------------- layer motion
    def layer_state(self, L, tl):
        sp = L["spec"]
        W, H = self.W, self.H
        x, y = float(sp.get("x", 0.5)) * W, float(sp.get("y", 0.5)) * H
        anchor = sp.get("anchor", "center")
        rot = float(sp.get("rot", 0))
        sc = 1.0
        alpha = 1.0
        if sp.get("keys"):
            kv = keyframe(sp["keys"], tl, {"x": sp.get("x", 0.5), "y": sp.get("y", 0.5), "rot": rot, "s": 1.0, "a": 1.0})
            x, y, rot, sc, alpha = kv["x"] * W, kv["y"] * H, kv["rot"], kv["s"], kv["a"]
        pl = clamp(tl / self.dur)
        mv = sp.get("move")
        if mv:
            e = ease_in_out(pl)
            x += float(mv[0]) * W * e
            y += float(mv[1]) * H * e
        if sp.get("scale_to"):
            sc *= 1 + (float(sp["scale_to"]) - 1) * ease_in_out(pl)
        if sp.get("spin"):
            rot += float(sp["spin"]) * pl
        if sp.get("float"):
            amp = float(sp["float"]) * H
            ph = self.idx * 1.7 + x * 0.01
            y += amp * math.sin((self.start + tl) * 1.6 + ph)
            rot += float(sp["float"]) * 40 * math.sin((self.start + tl) * 1.1 + ph)
        h = L["rgba"].shape[0] * L["sc"]
        w = L["rgba"].shape[1] * L["sc"]
        padf = sp.get("_pad", (0, 0, 1, 1))[1]
        if anchor == "bottom":
            y -= h / 2 - padf * h
        elif anchor == "top":
            y += h / 2 - padf * h
        # entrance
        k, at, d = L["ent"], L["at"], L["edur"]
        if tl < at and k != "none":
            return None
        q = clamp((tl - at) / d) if k != "none" else 1
        if k == "drop":
            e = ease_out_back(q, 1.3)
            y -= (1 - e) * (y + h)
            alpha = min(1, q * 4)
        elif k in ("slide_l", "slide_r"):
            e = ease_out(q, 3)
            off = (x + w / 2 + 10) if k == "slide_l" else (W - x + w / 2 + 10)
            x += (-off if k == "slide_l" else off) * (1 - e)
        elif k in ("slide_up", "slide_down"):
            e = ease_out(q, 3)
            off = (H - y + h / 2 + 10) if k == "slide_up" else (y + h / 2 + 10)
            y += (off if k == "slide_up" else -off) * (1 - e)
        elif k == "toss":
            e = ease_out(q, 3)
            x += (W * 0.6) * (1 - e)
            y += (H * 0.25) * (1 - e)
            rot += 35 * (1 - e)
        elif k == "pop":
            sc *= 0.6 + 0.4 * ease_out_back(q, 2.2)
            alpha = min(1, q * 3)
        elif k == "grow":
            sc *= 0.02 + 0.98 * ease_out(q, 3)
        elif k == "fade":
            alpha = ease_out(q, 2)
            sc *= 1.04 - 0.04 * ease_out(q)
        # exit
        if L["out_at"] is not None and tl >= L["out_at"]:
            ko = sp.get("out", "fade")
            qo = clamp((tl - L["out_at"]) / 0.35)
            e = ease_in(qo, 2)
            if ko == "fade":
                alpha *= 1 - e
            elif ko in ("slide_l", "slide_r"):
                x += (-1 if ko == "slide_l" else 1) * (W * 0.9) * e
            elif ko == "drop":
                y += H * e
            elif ko == "pop":
                sc *= 1 - e
            if qo >= 1:
                return None
        return x, y, sc, rot, alpha

    # ---------------------------------------------------------------- frame
    def frame(self, tl):
        """Return float32 HxWx3 frame for local time tl (can be slightly outside 0..dur)."""
        self.load()
        W, H = self.W, self.H
        z, px, py = self.cam(tl)
        bh, bw = self.bg.shape[:2]
        s = z * max(W / bw, H / bh)
        M = np.array([[s, 0, W / 2 - bw * s / 2 + px], [0, s, H / 2 - bh * s / 2 + py]], np.float32)
        bg = self.bg
        if self.focus in ("in", "out"):
            q = clamp(tl / 0.7)
            q = 1 - ease_out(q) if self.focus == "in" else ease_in(clamp((tl - (self.dur - 0.7)) / 0.7))
            if q > 0.01:
                bg = cv2.addWeighted(self.bg_soft, q, self.bg, 1 - q, 0)
        frame = cv2.warpAffine(bg, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.float32)
        dt = 1.0 / self.plan.fps
        for L in self.layers:
            st = self.layer_state(L, tl)
            if st is None:
                continue
            x, y, sc, rot, alpha = st
            par = float(L["spec"].get("parallax", 1.0))
            cx, cy, zz = self.cam_point(x, y, tl, par)
            prev = self.layer_state(L, tl - dt)
            motion = None
            if prev is not None:
                pcx, pcy, _ = self.cam_point(prev[0], prev[1], tl - dt, par)
                vx, vy = cx - pcx, cy - pcy
                if math.hypot(vx, vy) > 3:
                    motion = (vx * 0.9, vy * 0.9)
            k = L["sc"] * sc * zz
            src = L["rgba"]
            sp = L["spec"]
            if "rgba2" in L:
                f = smooth((tl - L["swap_at"]) / max(1e-3, L["swap_dur"]))
                if f >= 1:
                    src = L["rgba2"]
                elif f > 0:
                    src = cv2.addWeighted(L["rgba"], 1 - f, L["rgba2"], f, 0)
                    a = np.maximum(L["rgba"][..., 3], L["rgba2"][..., 3]).astype(np.float32)
                    src[..., 3] = np.clip(a * (1 - 0.15 * math.sin(math.pi * f)), 0, 255).astype(np.uint8)
                    smear = int(6 * math.sin(math.pi * f)) * 2 + 1
                    if smear > 2:
                        src = cv2.blur(src, (smear, smear // 2 + 1))
            if sp.get("bones") or sp.get("breathe"):
                src = rig_deform(L, tl, self.start, src)
            h, w = src.shape[:2]
            if sp.get("contact") and alpha > 0.02:
                cs = sp["contact"] if isinstance(sp["contact"], dict) else {}
                ew = w * k * float(cs.get("w", 0.8))
                eh = max(4.0, ew * float(cs.get("h", 0.09)))
                by = cy + h * k / 2 - sp.get("_pad", (0, 0, 1, 1))[1] * h * k - eh * float(cs.get("lift", 0.35))
                bx = cx + w * k * float(cs.get("dx", 0.0))
                draw_contact(frame, bx, by, ew, eh, float(cs.get("opacity", 0.5)) * alpha)
            M = cv2.getRotationMatrix2D((w / 2, h / 2), -rot, k)
            M[0, 2] += cx - w / 2
            M[1, 2] += cy - h / 2
            if L["shadow"] is not None and alpha > 0.02:
                sh, pad = L["shadow"]
                Ms = cv2.getRotationMatrix2D((sh.shape[1] / 2, sh.shape[0] / 2), -rot, k)
                Ms[0, 2] += cx - sh.shape[1] / 2 + 0.004 * W
                Ms[1, 2] += cy - sh.shape[0] / 2 + 0.012 * H
                r = warp_rgba(sh, Ms, W, H, motion)
                if r:
                    comp_premult(frame, r[0], r[1], r[2], alpha)
            r = warp_rgba(src, M, W, H, motion)
            if r:
                comp_premult(frame, r[0], r[1], r[2], alpha)
        for wd in self.widgets:
            fr = wd.frame(tl)
            if fr is None:
                continue
            img, x, y, sc, al = fr
            par = float(wd.s.get("parallax", 1.0))
            cx, cy, zz = self.cam_point(x, y, tl, par)
            h, w = img.shape[:2]
            M = cv2.getRotationMatrix2D((w / 2, h / 2), 0, sc * zz)
            M[0, 2] += cx - w / 2
            M[1, 2] += cy - h / 2
            r = warp_rgba(img, M, W, H)
            if r:
                comp_premult(frame, r[0], r[1], r[2], al)
        if self.particles:
            self.particles.draw(frame, self.start + tl)
        for b in self.blocks:
            b.draw(frame, self.start + tl)
        return frame


# =============================================================== particles
class Particles:
    def __init__(self, spec, W, H, seed=0):
        self.kind = spec.get("kind", "dust")
        n = int(spec.get("n", {"dust": 45, "sparkle": 30, "bokeh": 14, "snow": 60, "bubbles": 18, "embers": 30}.get(self.kind, 40)))
        self.col = np.array(hex2rgb(spec.get("color", "#FFF1C9")), np.float32)
        self.op = float(spec.get("opacity", 1.0))
        rng = np.random.default_rng(seed)
        self.W, self.H = W, H
        self.x = rng.uniform(0, W, n)
        self.y = rng.uniform(0, H, n)
        base = {"dust": 0.0025, "sparkle": 0.004, "bokeh": 0.03, "snow": 0.004, "bubbles": 0.012, "embers": 0.003}.get(self.kind, 0.003)
        self.r = rng.uniform(0.5, 1.5, n) * base * H
        sp = {"dust": (-0.004, -0.012), "sparkle": (0, -0.006), "bokeh": (0.002, -0.004), "snow": (0.003, 0.03), "bubbles": (0, -0.05), "embers": (0.004, -0.04)}.get(self.kind, (0, -0.01))
        self.vx = rng.normal(sp[0], 0.004, n) * H
        self.vy = rng.normal(sp[1], 0.004, n) * H
        self.ph = rng.uniform(0, 6.28, n)
        self.a = rng.uniform(0.25, 0.9, n) * (0.35 if self.kind == "bokeh" else 1)
        self.sprites = {}

    def sprite(self, r):
        key = int(r * 2)
        if key not in self.sprites:
            R = max(2, int(r * 3))
            yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
            d = np.sqrt(xx ** 2 + yy ** 2) / max(r, 0.5)
            if self.kind == "bubbles":
                g = np.exp(-((d - 1.0) / 0.12) ** 2) + 0.15 * np.exp(-((d - 0.4) / 0.2) ** 2)
            elif self.kind == "bokeh":
                g = np.clip(1.2 - d, 0, 1) ** 0.6 * (d < 1.05)
            elif self.kind == "sparkle":
                g = np.exp(-d * d * 2) + 0.6 * (np.exp(-(xx / max(r * 2.5, 1)) ** 2 - (yy / 1.2) ** 2) + np.exp(-(yy / max(r * 2.5, 1)) ** 2 - (xx / 1.2) ** 2))
            else:
                g = np.exp(-d * d * 1.5)
            self.sprites[key] = np.clip(g, 0, 1).astype(np.float32)
        return self.sprites[key]

    def draw(self, frame, t):
        W, H = self.W, self.H
        xs = (self.x + self.vx * t + np.sin(t * 0.7 + self.ph) * 0.01 * H) % W
        ys = (self.y + self.vy * t) % H
        tw = 1.0 if self.kind not in ("sparkle", "embers") else (0.5 + 0.5 * np.sin(t * 4 + self.ph * 3))
        for i in range(len(xs)):
            spr = self.sprite(self.r[i])
            R = spr.shape[0] // 2
            x, y = int(xs[i]), int(ys[i])
            x0, y0, x1, y1 = max(0, x - R), max(0, y - R), min(W, x + R + 1), min(H, y + R + 1)
            if x1 <= x0 or y1 <= y0:
                continue
            s = spr[y0 - (y - R):y1 - (y - R), x0 - (x - R):x1 - (x - R)]
            a = (s * self.a[i] * (tw[i] if isinstance(tw, np.ndarray) else tw) * self.op)[..., None]
            frame[y0:y1, x0:x1] = frame[y0:y1, x0:x1] * (1 - a * 0.6) + self.col * a


# =============================================================== grade
class Grade:
    def __init__(self, g, W, H, seed=0):
        self.g = g
        x = np.arange(256, dtype=np.float32) / 255
        c = float(g.get("contrast", 1.0))
        curve = np.clip(0.5 + (x - 0.5) * c, 0, 1)
        curve = curve * 0.7 + 0.3 * (curve * curve * (3 - 2 * curve)) if c > 1 else curve
        gm = float(g.get("gamma", 1.0))
        curve = curve ** (1 / gm)
        warm = float(g.get("warmth", 0))
        tint = float(g.get("tint", 0))
        luts = []
        sh = np.array(hex2rgb(g["shadows"]), np.float32) / 255 if g.get("shadows") else None
        hi = np.array(hex2rgb(g["highlights"]), np.float32) / 255 if g.get("highlights") else None
        for ch in range(3):
            v = curve.copy()
            if ch == 0:
                v = v * (1 + warm)
            if ch == 2:
                v = v * (1 - warm)
            if ch == 1:
                v = v * (1 + tint)
            if sh is not None:
                v = v + (sh[ch] - 0.5) * 0.12 * (1 - x) ** 2
            if hi is not None:
                v = v + (hi[ch] - 0.5) * 0.10 * x ** 2
            luts.append(np.clip(v * 255, 0, 255).astype(np.uint8))
        self.lut = np.stack(luts, 1)[None]  # 1x256x3
        self.sat = float(g.get("saturation", 1.0))
        vig = float(g.get("vignette", 0.3))
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 * 0.8 + ((yy - H / 2) / (H / 2)) ** 2 * 0.8)
        self.vig = (1 - vig * np.clip(d - 0.35, 0, 1) ** 1.6).astype(np.float32)[..., None]
        self.bloom = float(g.get("bloom", 0))
        gr = float(g.get("grain", 0))
        rng = np.random.default_rng(seed)
        self.grain = [(rng.standard_normal((H // 2, W // 2)) * gr * 255).astype(np.float32) for _ in range(6)] if gr > 0 else None

    def apply(self, f, fi):
        f *= self.vig
        if self.bloom > 0:
            H, W = f.shape[:2]
            small = cv2.resize(f, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
            br = np.clip(small - 175, 0, None)
            br = cv2.GaussianBlur(br, (0, 0), 6)
            f += cv2.resize(br, (W, H), interpolation=cv2.INTER_LINEAR) * self.bloom * 1.5
        if self.sat != 1.0:
            gray = (f[..., 0] * 0.299 + f[..., 1] * 0.587 + f[..., 2] * 0.114)[..., None]
            f = gray + (f - gray) * self.sat
        u8 = np.clip(f, 0, 255).astype(np.uint8)
        u8 = cv2.LUT(u8, self.lut)
        if self.grain is not None:
            g = cv2.resize(self.grain[fi % len(self.grain)], (u8.shape[1], u8.shape[0]), interpolation=cv2.INTER_LINEAR)
            u8 = np.clip(u8.astype(np.float32) + g[..., None], 0, 255).astype(np.uint8)
        return u8


# =============================================================== transitions
def motion_blur_dir(img, L, horizontal=True):
    if L < 3:
        return img
    H, W = img.shape[:2]
    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    k = max(3, int(L / 4)) | 1
    small = cv2.blur(small, (k, 1) if horizontal else (1, k))
    return cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)


def radial_blur(img, amount):
    if amount < 0.01:
        return img
    H, W = img.shape[:2]
    small = cv2.resize(img, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    acc = np.zeros_like(small)
    n = 6
    for i in range(n):
        s = 1 + amount * i / (n - 1)
        M = cv2.getRotationMatrix2D((W / 4, H / 4), 0, s)
        acc += cv2.warpAffine(small, M, (W // 2, H // 2), borderMode=cv2.BORDER_REFLECT)
    return cv2.resize(acc / n, (W, H), interpolation=cv2.INTER_LINEAR)


def zoom(img, s):
    H, W = img.shape[:2]
    M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, s)
    return cv2.warpAffine(img, M, (W, H), borderMode=cv2.BORDER_REFLECT)


def transition(kind, A, B, p):
    H, W = A.shape[:2]
    if kind in ("whip_left", "whip_right", "whip_up", "whip_down"):
        e = ease_in_out(p)
        hor = kind in ("whip_left", "whip_right")
        sgn = -1 if kind in ("whip_left", "whip_up") else 1
        size = W if hor else H
        off = int(e * size)
        out = np.empty_like(A)
        if hor:
            if sgn < 0:
                out[:, :W - off] = A[:, off:]
                out[:, W - off:] = B[:, :off]
            else:
                out[:, off:] = A[:, :W - off]
                out[:, :off] = B[:, W - off:]
        else:
            if sgn < 0:
                out[:H - off] = A[off:]
                out[H - off:] = B[:off]
            else:
                out[off:] = A[:H - off]
                out[:off] = B[H - off:]
        return motion_blur_dir(out, math.sin(math.pi * p) * size * 0.35, hor)
    if kind == "zoom_blur":
        if p < 0.5:
            q = p / 0.5
            return radial_blur(zoom(A, 1 + 0.5 * ease_in(q, 2)), 0.25 * q)
        q = (p - 0.5) / 0.5
        return radial_blur(zoom(B, 1.35 - 0.35 * ease_out(q, 2)), 0.25 * (1 - q))
    if kind == "zoom_out":
        if p < 0.5:
            q = p / 0.5
            return radial_blur(zoom(A, 1 - 0.25 * ease_in(q, 2)), 0.12 * q)
        q = (p - 0.5) / 0.5
        return radial_blur(zoom(B, 1.25 - 0.25 * ease_out(q, 2)), 0.12 * (1 - q))
    if kind == "defocus":
        s = math.sin(math.pi * p) * 0.02 * H
        a = smooth(p)
        mix = A * (1 - a) + B * a
        if s > 0.5:
            small = cv2.resize(mix, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
            small = cv2.GaussianBlur(small, (0, 0), s / 4)
            mix = cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)
        return mix
    if kind == "flash":
        a = 1.0 if p >= 0.5 else 0.0
        mix = A * (1 - a) + B * a
        fl = math.exp(-((p - 0.5) / 0.18) ** 2) * 0.85
        return mix * (1 - fl) + 255 * fl
    if kind == "slide_push":
        e = ease_in_out(p)
        off = int(e * H)
        out = np.empty_like(A)
        out[:H - off] = A[off:]
        out[H - off:] = B[:off]
        if 0 < off < H:
            band = slice(max(0, H - off - int(0.02 * H)), H - off)
            out[band] *= 0.75
        return out
    a = smooth(p)
    return A * (1 - a) + B * a


# =============================================================== frame scheduler
def frame_at(plan, shots, t, fi, grade):
    i = 0
    for k, sh in enumerate(plan.shots):
        if sh["_start"] <= t < sh["_end"] or k == len(plan.shots) - 1:
            i = k
            break
    sh = plan.shots[i]
    cur = shots[i]
    tl = t - sh["_start"]
    tr_in = sh.get("transition", "cut") if i > 0 else "cut"
    d_in = TRANS_DUR.get(tr_in, 0.3)
    nxt = plan.shots[i + 1] if i + 1 < len(plan.shots) else None
    tr_out = nxt.get("transition", "cut") if nxt else "cut"
    d_out = TRANS_DUR.get(tr_out, 0.3)
    if d_in > 0 and tl < d_in / 2:
        p = (tl + d_in / 2) / d_in
        A = shots[i - 1].frame(t - plan.shots[i - 1]["_start"])
        B = cur.frame(max(0.0, tl))
        f = transition(tr_in, A, B, p)
    elif nxt and d_out > 0 and (sh["_end"] - t) < d_out / 2:
        p = (t - (sh["_end"] - d_out / 2)) / d_out
        A = cur.frame(tl)
        B = shots[i + 1].frame(0.0)
        f = transition(tr_out, A, B, p)
    else:
        f = cur.frame(tl)
    return grade.apply(f, fi)


def encoder(path, W, H, fps, preview):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast" if preview else "medium",
                             "-crf", "23" if preview else "17", "-pix_fmt", "yuv420p", "-g", str(fps * 2), path],
                            stdin=subprocess.PIPE)


def worker(args):
    plan_path, preview, f0, f1, seg_path = args
    plan = Plan(plan_path, preview)
    shots = [Shot(plan, i) for i in range(len(plan.shots))]
    grade = Grade(plan.look.get("grade", {}), plan.W, plan.H, seed=int(plan.p.get("seed", 0) or 0))
    enc = encoder(seg_path, plan.W, plan.H, plan.fps, preview)
    t_start = time.time()
    for fi in range(f0, f1):
        t = fi / plan.fps
        img = frame_at(plan, shots, t, fi, grade)
        enc.stdin.write(img.tobytes())
        # free shots that are done
        for k, sh in enumerate(plan.shots):
            if sh["_end"] + 1.0 < t and shots[k].loaded:
                shots[k] = Shot(plan, k)
        if f0 == 0 and fi % 150 == 0 and fi:
            el = time.time() - t_start
            print(f"  worker0: {fi}/{f1} frames, {fi / el:.1f} fps", flush=True)
    enc.stdin.close()
    enc.wait()
    return seg_path


def collect_events(plan):
    ev = []
    for i, sh in enumerate(plan.shots):
        s = Shot(plan, i)
        s.load()
        ev += s.events
        if i > 0:
            tr = sh.get("transition", "cut")
            snd = TRANS_SFX.get(tr)
            if snd:
                ev.append((sh["_start"] - TRANS_DUR.get(tr, 0.3) * 0.55, snd, 0.6))
    out = []
    for e in sorted(ev, key=lambda e: e[0]):
        d = {"t": round(max(0.0, e[0]), 3), "name": e[1], "gain": float(e[2]) if len(e) > 2 else 0.6}
        if len(e) > 3:
            d["dur"] = float(e[3])
        out.append(d)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("out")
    ap.add_argument("--workers", type=int, default=max(1, min(6, os.cpu_count() or 2)))
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--stills", default="")
    ap.add_argument("--from", dest="t_from", type=float, default=None)
    ap.add_argument("--to", dest="t_to", type=float, default=None)
    ap.add_argument("--no-audio", action="store_true")
    a = ap.parse_args()
    plan = Plan(a.plan, a.preview)
    print(f"{len(plan.shots)} shots, {plan.duration:.1f}s, {plan.W}x{plan.H}@{plan.fps}")
    if a.stills:
        shots = [Shot(plan, i) for i in range(len(plan.shots))]
        grade = Grade(plan.look.get("grade", {}), plan.W, plan.H)
        base = os.path.splitext(a.out)[0]
        for ts in a.stills.split(","):
            t = float(ts)
            img = frame_at(plan, shots, t, int(t * plan.fps), grade)
            p = f"{base}_still_{t:07.2f}.png"
            cv2.imwrite(p, cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
            print("still", p)
        return
    f_a = int((a.t_from or 0) * plan.fps)
    f_b = int(a.t_to * plan.fps) if a.t_to else plan.nframes
    f_b = min(f_b, plan.nframes)
    tmp = tempfile.mkdtemp(prefix="mm_render_", dir=plan.dir)
    n = max(1, min(a.workers, (f_b - f_a) // 60 or 1))
    edges = np.linspace(f_a, f_b, n + 1).astype(int)
    jobs = [(a.plan, a.preview, int(edges[k]), int(edges[k + 1]), os.path.join(tmp, f"seg{k:02d}.mp4")) for k in range(n)]
    t0 = time.time()
    if n == 1:
        segs = [worker(jobs[0])]
    else:
        with Pool(n) as pool:
            segs = pool.map(worker, jobs)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        for s in segs:
            f.write(f"file '{s}'\n")
    video_only = os.path.join(tmp, "video.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", video_only], check=True)
    print(f"video frames done in {time.time() - t0:.0f}s")
    if a.no_audio:
        shutil.move(video_only, a.out)
    else:
        events = collect_events(plan)
        ev_path = os.path.join(plan.dir, "sfx_events.json")
        save_json(ev_path, events)
        mix_wav = os.path.join(tmp, "mix.wav")
        here = os.path.dirname(os.path.abspath(__file__))
        cmd = [sys.executable, os.path.join(here, "mix.py"), a.plan, mix_wav, "--events", ev_path,
               "--duration", str(plan.duration)]
        if a.t_from is not None or a.t_to is not None:
            cmd += ["--from", str((f_a) / plan.fps), "--to", str(f_b / plan.fps)]
        subprocess.run(cmd, check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video_only, "-i", mix_wav, "-c:v", "copy", "-c:a", "aac",
                        "-b:a", "192k", "-shortest", "-movflags", "+faststart", a.out], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print("done ->", a.out, f"({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
