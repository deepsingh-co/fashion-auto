"""Local video renderer — Pillow frames (1080×1920) + FFmpeg H.264 encoding.

Four visual grammars live here, one per bundled skill:
  • crimson-editorial-reel     — cream editorial magazine cards
  • crime-doc-dossier-editor   — sepia typewriter dossier file
  • unable-tech-dev-reel       — neo-brutalist developer tool poster
  • overthinking-whatif-reel   — "Day X of Overthinking" room scene

All text is measured with pixel widths and auto-fitted inside fixed text
boxes so headlines, badges and captions never clip.
"""
from __future__ import annotations

import math
import random
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import config
from .security import ValidationError, safe_resolve_under

W, H = 1080, 1920
THUMB_W, THUMB_H = 1080, 1350
RENDER_SCALE = 1.25  # supersampled stills so the zoompan motion stays crisp
SAFE_ZONE = (100, 235, 980, 1115)  # 4:5 thumbnail central-square safe area


class RenderError(Exception):
    """FFmpeg / rendering failure."""


# ── Fonts & colours ─────────────────────────────────────────────────────────

@lru_cache(maxsize=512)
def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    path = config.fonts_dir() / name
    if not path.is_file():
        raise RenderError(f"Missing bundled font: {name}")
    return ImageFont.truetype(str(path), int(size))


@lru_cache(maxsize=256)
def _rgb(hex_color: str) -> tuple[int, int, int]:
    value = hex_color.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def _rgba(hex_color: str, alpha: int) -> tuple[int, int, int, int]:
    r, g, b = _rgb(hex_color)
    return (r, g, b, max(0, min(255, int(alpha))))


# ── Text measurement & wrapping ─────────────────────────────────────────────

def _break_long_word(draw: ImageDraw.ImageDraw, word: str, font, max_width: float) -> list[str]:
    if draw.textlength(word, font=font) <= max_width:
        return [word]
    pieces: list[str] = []
    current = ""
    for ch in word:
        trial = current + ch
        if current and draw.textlength(trial, font=font) > max_width:
            pieces.append(current)
            current = ch
        else:
            current = trial
    if current:
        pieces.append(current)
    return pieces or [word]


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: float) -> list[str]:
    """Word-wrap text so every line fits max_width (breaking overlong words)."""
    lines: list[str] = []
    for paragraph in str(text).split("\n"):
        words = paragraph.split()
        if not words:
            continue
        current = ""
        for word in words:
            for piece in _break_long_word(draw, word, font, max_width):
                if not current:
                    current = piece
                else:
                    trial = current + " " + piece
                    if draw.textlength(trial, font=font) <= max_width:
                        current = trial
                    else:
                        lines.append(current)
                        current = piece
        if current:
            lines.append(current)
    return lines or [""]


def fit_text_block(
    draw: ImageDraw.ImageDraw,
    text: str,
    font_name: str,
    max_width: int,
    max_height: int,
    max_size: int,
    min_size: int,
    max_lines: int,
    line_ratio: float = 1.12,
    step: int = 2,
):
    """Shrink font until wrapped text fits the pixel box. Never overflows.

    Returns (font, lines, line_height, size, block_height).
    """
    text = str(text or "").strip()
    size = max_size
    while size >= min_size:
        font = _font(font_name, size)
        lines = wrap_text(draw, text, font, max_width)
        line_h = max(1, int(round(size * line_ratio)))
        block_h = line_h * (len(lines) - 1) + int(size * 1.28)
        widest = max((draw.textlength(line, font=font) for line in lines), default=0)
        if len(lines) <= max_lines and block_h <= max_height and widest <= max_width:
            return font, lines, line_h, size, block_h
        size -= step

    # Smallest size still overflowed — clamp lines and ellipsize last line.
    font = _font(font_name, min_size)
    line_h = max(1, int(round(min_size * line_ratio)))
    all_lines = wrap_text(draw, text, font, max_width)
    max_by_height = max(1, (max_height - int(min_size * 1.28)) // line_h + 1) if max_height >= line_h else 1
    allowed = max(1, min(max_lines, max_by_height))
    lines = all_lines[:allowed]
    if len(all_lines) > allowed:
        last = lines[-1]
        while len(last) > 1 and draw.textlength(last + "…", font=font) > max_width:
            last = last[:-1]
        lines[-1] = last.rstrip() + "…"
    block_h = line_h * (len(lines) - 1) + int(min_size * 1.28)
    return font, lines, line_h, min_size, block_h


def fit_single_line(
    draw: ImageDraw.ImageDraw,
    text: str,
    font_name: str,
    max_width: int,
    max_size: int,
    min_size: int,
    step: int = 2,
):
    """Fit text on one line, shrinking and then ellipsizing. Returns (font, text, size)."""
    text = str(text or "").strip()
    size = max_size
    while size > min_size:
        font = _font(font_name, size)
        if draw.textlength(text, font=font) <= max_width:
            return font, text, size
        size -= step
    font = _font(font_name, min_size)
    if draw.textlength(text, font=font) > max_width:
        while len(text) > 1 and draw.textlength(text + "…", font=font) > max_width:
            text = text[:-1]
        text = text.rstrip() + "…"
    return font, text, min_size


def draw_lines(
    draw: ImageDraw.ImageDraw,
    lines: list[str],
    font,
    x: int,
    y: int,
    line_h: int,
    fill,
    align: str = "left",
    box_width: int = 0,
):
    """Draw pre-fitted lines. align: left | center | right (relative to box_width)."""
    for i, line in enumerate(lines):
        ly = y + i * line_h
        if align == "center":
            draw.text((x + box_width / 2, ly), line, font=font, fill=fill, anchor="ma")
        elif align == "right":
            draw.text((x + box_width, ly), line, font=font, fill=fill, anchor="ra")
        else:
            draw.text((x, ly), line, font=font, fill=fill, anchor="la")


def draw_text_block(
    draw: ImageDraw.ImageDraw,
    text: str,
    font_name: str,
    box: tuple[int, int, int, int],
    max_size: int,
    min_size: int,
    max_lines: int,
    fill,
    line_ratio: float = 1.12,
    align: str = "left",
    uppercase: bool = False,
    step: int = 2,
):
    """Fit + draw text inside box=(x, y, width, height). Returns (lines, size, block_height)."""
    x, y, width, height = box
    content = str(text or "").strip()
    if uppercase:
        content = content.upper()
    font, lines, line_h, size, block_h = fit_text_block(
        draw, content, font_name, width, height, max_size, min_size, max_lines, line_ratio, step
    )
    draw_lines(draw, lines, font, x, y, line_h, fill, align=align, box_width=width)
    return lines, size, block_h


def draw_badge(
    draw: ImageDraw.ImageDraw,
    text: str,
    x: int,
    y: int,
    font_name: str,
    max_size: int,
    fill,
    text_fill,
    pad_x: int = 24,
    pad_y: int = 13,
    radius: int = 0,
    outline=None,
    outline_width: int = 0,
    max_width: int = 860,
    uppercase: bool = True,
    letter_upper: bool = False,
):
    """Auto-sizing badge — shrinks font so the label always fits max_width.

    Returns (x0, y0, x1, y1, text_width, font_size).
    """
    label = str(text or "").strip()
    if uppercase:
        label = label.upper()
    size = max_size
    while size > 12:
        font = _font(font_name, size)
        if draw.textlength(label, font=font) + pad_x * 2 <= max_width:
            break
        size -= 1
    font = _font(font_name, size)
    text_w = draw.textlength(label, font=font)
    glyph_h = font.getbbox("Ag")
    text_h = glyph_h[3] - glyph_h[1]
    box_w = int(math.ceil(text_w + pad_x * 2))
    box_h = int(text_h + pad_y * 2)
    rect = (x, y, x + box_w, y + box_h)
    if radius:
        draw.rounded_rectangle(rect, radius=radius, fill=fill, outline=outline, width=outline_width)
    else:
        draw.rectangle(rect, fill=fill, outline=outline, width=outline_width)
    draw.text((x + box_w / 2, y + box_h / 2), label, font=font, fill=text_fill, anchor="mm")
    return x, y, x + box_w, y + box_h, text_w, size


def _star_points(cx: float, cy: float, r: float, inner: float = 0.3) -> list[tuple[float, float]]:
    pts = []
    for i in range(8):
        angle = -math.pi / 2 + i * math.pi / 4
        radius = r if i % 2 == 0 else r * inner
        pts.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return pts


def _paste_rotated(base: Image.Image, layer: Image.Image, center: tuple[int, int], angle: float) -> None:
    rotated = layer.rotate(angle, resample=Image.BICUBIC, expand=True)
    base.paste(rotated, (int(center[0] - rotated.width / 2), int(center[1] - rotated.height / 2)), rotated)


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _scene_ctx(project: dict, script: dict, scene: dict, idx: int, total: int) -> dict:
    scenes = script.get("scenes") or []
    if not scenes and scene:
        scenes = [scene]
    total_d = float(script.get("total_duration") or sum(float(s.get("duration_seconds") or 3) for s in scenes) or 1)
    elapsed = 0.0
    for s in scenes[:idx]:
        elapsed += float(s.get("duration_seconds") or 0)
    current = float((scenes[idx] if idx < len(scenes) else scene).get("duration_seconds") or 3)
    progress = _clamp01((elapsed + current * 0.5) / total_d) if total_d else 0.0
    time_label = _fmt_time(float(scene.get("start") or 0)) + " – " + _fmt_time(float(scene.get("end") or current))
    return {
        "idx": idx,
        "num": idx + 1,
        "total": max(1, total),
        "progress": progress,
        "time_label": time_label,
        "language": str(project.get("language") or "English"),
        "project_title": str(project.get("title") or ""),
    }


def _fmt_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    m = int(seconds // 60)
    s = int(round(seconds % 60))
    if s == 60:
        m += 1
        s = 0
    return f"{m}:{s:02d}"


# ════════════════════════════════════════════════════════════════════════════
# 1. CRIMSON EDITORIAL REEL
# ════════════════════════════════════════════════════════════════════════════

CREAM = "#FAF7F2"
WHITE = "#FFFFFF"
BORDER = "#E4DED3"
CRIMSON = "#DC2626"
GOLD = "#D97706"
INK = "#18181B"
MUTED = "#6B6459"
CRIMSON_SOFT = "#FBEAE8"


def _render_crimson_scene(project: dict, script: dict, scene: dict, idx: int, total: int) -> Image.Image:
    ctx = _scene_ctx(project, script, scene, idx, total)
    img = Image.new("RGB", (W, H), _rgb(CREAM))
    d = ImageDraw.Draw(img)

    # Editorial margin guides
    d.line((48, 0, 48, H), fill=_rgb(BORDER), width=2)
    d.line((W - 48, 0, W - 48, H), fill=_rgb(BORDER), width=2)

    # Top masthead
    d.rectangle((84, 86, 102, 104), fill=_rgb(CRIMSON))
    d.text((118, 82), "REPLACE / EDITORIAL", font=_font("IBMPlexMono-SemiBold.ttf", 24), fill=_rgb(INK), anchor="la")
    d.text((996, 82), f"SCENE {ctx['num']:02d} — {ctx['total']:02d}", font=_font("IBMPlexMono-Regular.ttf", 24),
           fill=_rgb(MUTED), anchor="ra")
    d.line((84, 134, 996, 134), fill=_rgb(BORDER), width=2)

    # Oversized ghost numeral + gold orbit
    d.text((996, 150), f"{ctx['num']:02d}", font=_font("DMSerifDisplay-Regular.ttf", 300),
           fill=_rgb("#EDE6DA"), anchor="ra")
    d.ellipse((828, 176, 1008, 356), outline=_rgb(GOLD), width=3)
    d.ellipse((938, 148, 964, 174), fill=_rgb(GOLD))

    # Badge
    draw_badge(d, scene.get("badge") or f"Scene {ctx['num']:02d}", 84, 214, "IBMPlexMono-SemiBold.ttf", 24,
               _rgb(CRIMSON), _rgb(WHITE), pad_x=22, pad_y=13, radius=2, max_width=640)

    # Headline
    d.rectangle((84, 312, 160, 319), fill=_rgb(CRIMSON))
    d.polygon(_star_points(990, 316, 16), fill=_rgb(GOLD))
    draw_text_block(d, scene.get("headline") or "", "DMSerifDisplay-Regular.ttf", (84, 348, 912, 640), 128, 60, 5,
                    _rgb(INK), line_ratio=1.0)

    # Narration with vertical crimson rule
    _, _, narr_h = draw_text_block(d, scene.get("narration") or "", "Barlow-Regular.ttf", (124, 1064, 872, 290),
                                   44, 28, 5, _rgb("#27272A"), line_ratio=1.34)
    d.rectangle((84, 1072, 92, 1072 + max(60, narr_h - 8)), fill=_rgb(CRIMSON))
    d.rectangle((84, 1072, 92, 1078), fill=_rgb(GOLD))

    # Caption card
    card = (84, 1420, 996, 1596)
    d.rounded_rectangle(card, radius=18, fill=_rgb(WHITE), outline=_rgb(BORDER), width=2)
    d.rounded_rectangle((116, 1448, 252, 1484), radius=6, fill=_rgb(CRIMSON_SOFT))
    d.text((184, 1466), "CAPTION", font=_font("IBMPlexMono-SemiBold.ttf", 20), fill=_rgb(CRIMSON), anchor="mm")
    d.text((968, 1446), f"“", font=_font("DMSerifDisplay-Regular.ttf", 84), fill=_rgb(GOLD), anchor="ra")
    draw_text_block(d, scene.get("caption") or "", "Barlow-SemiBold.ttf", (116, 1502, 848, 78), 35, 22, 2,
                    _rgb(INK), line_ratio=1.2)

    # Progress
    d.text((84, 1688), "PROGRESS", font=_font("IBMPlexMono-Regular.ttf", 20), fill=_rgb(MUTED), anchor="la")
    d.text((996, 1688), f"{int(round(ctx['progress'] * 100)):d}%", font=_font("IBMPlexMono-Regular.ttf", 20),
           fill=_rgb(MUTED), anchor="ra")
    segs = max(4, ctx["total"])
    gap = 10
    seg_w = (912 - gap * (segs - 1)) / segs
    for i in range(segs):
        sx0 = 84 + i * (seg_w + gap)
        rect = (sx0, 1726, sx0 + seg_w, 1738)
        if i == ctx["idx"]:
            d.rounded_rectangle(rect, radius=6, fill=_rgb(CRIMSON))
        elif i < ctx["idx"]:
            d.rounded_rectangle(rect, radius=6, fill=_rgb(GOLD))
        else:
            d.rounded_rectangle(rect, radius=6, fill=_rgb(BORDER))

    # Footer
    d.line((84, 1792, 996, 1792), fill=_rgb(BORDER), width=2)
    d.text((84, 1812), "REPLACE STUDIO", font=_font("IBMPlexMono-SemiBold.ttf", 22), fill=_rgb(INK), anchor="la")
    d.text((996, 1812), f"9:16  •  {ctx['language'].upper()}", font=_font("IBMPlexMono-Regular.ttf", 22),
           fill=_rgb(MUTED), anchor="ra")
    return img


def _render_crimson_thumb(project: dict, seo: dict) -> Image.Image:
    img = Image.new("RGB", (THUMB_W, THUMB_H), _rgb(CREAM))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, THUMB_W, 28), fill=_rgb(CRIMSON))
    d.rectangle((0, 28, THUMB_W, 34), fill=_rgb(GOLD))
    d.line((48, 0, 48, THUMB_H), fill=_rgb(BORDER), width=2)
    d.line((THUMB_W - 48, 0, THUMB_W - 48, THUMB_H), fill=_rgb(BORDER), width=2)
    # Gold orbit + ghost numeral inside the outer area
    d.ellipse((800, 90, 1010, 300), outline=_rgb(GOLD), width=4)
    d.text((1020, 300), "01", font=_font("DMSerifDisplay-Regular.ttf", 230), fill=_rgb("#EFE8DC"), anchor="ra")

    # Corner brackets around the grid-safe square
    x0, y0, x1, y1 = SAFE_ZONE
    for (cx, cy, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        d.line((cx, cy, cx + 44 * dx, cy), fill=_rgb(GOLD), width=4)
        d.line((cx, cy, cx, cy + 44 * dy), fill=_rgb(GOLD), width=4)

    draw_badge(d, "THE CRIMSON EDITORIAL", 140, 280, "IBMPlexMono-SemiBold.ttf", 25, _rgb(CRIMSON), _rgb(WHITE),
               pad_x=24, pad_y=13, radius=2, max_width=700)
    draw_text_block(d, seo.get("thumbnail_headline") or project.get("title") or "", "DMSerifDisplay-Regular.ttf",
                    (140, 380, 800, 520), 148, 64, 5, _rgb(INK), line_ratio=1.0, align="center")
    d.rectangle((480, 930, 600, 938), fill=_rgb(CRIMSON))
    font, title, _ = fit_single_line(d, project.get("title") or "Editorial reel", "Barlow-SemiBold.ttf", 760, 36, 24)
    d.text((540, 964), title, font=font, fill=_rgb(MUTED), anchor="ma")
    d.text((540, 1042), "REPLACE STUDIO  •  DAILY EDIT", font=_font("IBMPlexMono-SemiBold.ttf", 24),
           fill=_rgb(CRIMSON), anchor="ma")
    return img


# ════════════════════════════════════════════════════════════════════════════
# 2. CRIME DOC DOSSIER EDITOR
# ════════════════════════════════════════════════════════════════════════════

PAPER = "#EDE2C8"
PAPER_DARK = "#DCCCA8"
CARD_PAPER = "#F7EEDB"
DOSSIER_INK = "#2A2118"
BROWN = "#5B4A36"
STAMP_RED = "#9B1C1C"
PENCIL_BLUE = "#3B5162"
RULE = "#C9B996"


def _paper_texture(img: Image.Image, seed: int = 11) -> None:
    d = ImageDraw.Draw(img)
    rng = random.Random(seed)
    for _ in range(240):
        x = rng.randint(20, W - 140)
        y = rng.randint(20, H - 20)
        length = rng.randint(18, 90)
        shade = rng.choice((RULE, PAPER_DARK, "#E0D2B2"))
        d.line((x, y, x + length, y + rng.choice((-1, 0, 1))), fill=_rgb(shade), width=1)


def _render_dossier_scene(project: dict, script: dict, scene: dict, idx: int, total: int) -> Image.Image:
    ctx = _scene_ctx(project, script, scene, idx, total)
    img = Image.new("RGB", (W, H), _rgb(PAPER))
    _paper_texture(img)
    d = ImageDraw.Draw(img)

    # Ruled notepad lines + red margin
    for y in range(210, 1720, 64):
        d.line((70, y, 1012, y), fill=_rgb("#E1D4B6"), width=2)
    d.line((112, 150, 112, 1700), fill=_rgba(STAMP_RED, 110)[:3], width=3)

    # Folder tab
    d.polygon([(70, 64), (452, 64), (486, 110), (70, 110)], fill=_rgb(PAPER_DARK))
    d.line([(70, 64), (452, 64), (486, 110), (70, 110), (70, 64)], fill=_rgb(BROWN), width=3)
    d.text((98, 73), "CASE FILE  •  REPLACE ARCHIVE", font=_font("SpecialElite-Regular.ttf", 27), fill=_rgb(DOSSIER_INK),
           anchor="la")
    d.text((1004, 74), f"PAGE {ctx['num']:02d} / {ctx['total']:02d}", font=_font("SpecialElite-Regular.ttf", 28),
           fill=_rgb(BROWN), anchor="ra")

    # Rotated rubber stamp with the scene badge
    stamp = Image.new("RGBA", (460, 170), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stamp)
    sd.rounded_rectangle((14, 14, 446, 156), radius=10, outline=_rgba(STAMP_RED, 220), width=7)
    sd.rounded_rectangle((26, 26, 434, 144), radius=6, outline=_rgba(STAMP_RED, 180), width=2)
    label = (scene.get("badge") or f"Exhibit {ctx['num']:02d}").upper()
    size = 40
    while size > 18:
        f = _font("SpecialElite-Regular.ttf", size)
        if sd.textlength(label, font=f) <= 360:
            break
        size -= 1
    f = _font("SpecialElite-Regular.ttf", size)
    sd.text((230, 85), label, font=f, fill=_rgba(STAMP_RED, 230), anchor="mm")
    _paste_rotated(img, stamp, (760, 244), -5)
    d = ImageDraw.Draw(img)

    # Headline typed on the ruled lines
    lines, _, head_h = draw_text_block(d, scene.get("headline") or "", "SpecialElite-Regular.ttf",
                                       (156, 420, 828, 520), 92, 50, 5, _rgb(DOSSIER_INK), line_ratio=1.2)
    rule_y = 420 + head_h + 16
    d.line((156, rule_y, 984, rule_y), fill=_rgb(STAMP_RED), width=5)
    d.line((156, rule_y + 10, 984, rule_y + 10), fill=_rgb(DOSSIER_INK), width=2)

    # Notes / narration
    d.text((156, 1052), "NOTES /", font=_font("SpecialElite-Regular.ttf", 27), fill=_rgb(STAMP_RED), anchor="la")
    draw_text_block(d, scene.get("narration") or "", "SpecialElite-Regular.ttf", (156, 1094, 828, 290), 40, 28, 6,
                    _rgb(DOSSIER_INK), line_ratio=1.38)

    # Clipping card with caption
    clip = Image.new("RGBA", (880, 200), (0, 0, 0, 0))
    cd = ImageDraw.Draw(clip)
    cd.rectangle((8, 12, 872, 188), fill=_rgba("#3A2E22", 60))
    cd.rectangle((4, 4, 868, 180), fill=_rgba(CARD_PAPER, 255), outline=_rgba(BROWN, 255), width=3)
    cd.rectangle((372, 4, 500, 34), fill=_rgba("#C7A469", 190))
    cd.text((28, 22), "CLIPPING", font=_font("SpecialElite-Regular.ttf", 24), fill=_rgba(STAMP_RED, 255), anchor="la")
    cf, clines, clh, _, _ = fit_text_block(cd, scene.get("caption") or "", "SpecialElite-Regular.ttf", 760, 100,
                                           33, 22, 2, 1.3)
    for i, line in enumerate(clines):
        cd.text((436, 76 + i * clh), line, font=cf, fill=_rgba(DOSSIER_INK, 255), anchor="ma")
    _paste_rotated(img, clip, (540, 1546), 1.6)
    d = ImageDraw.Draw(img)

    # Dossier film-strip progress
    segs = max(4, ctx["total"])
    gap = 10
    seg_w = (900 - gap * (segs - 1)) / segs
    for i in range(segs):
        sx0 = 90 + i * (seg_w + gap)
        rect = (sx0, 1722, sx0 + seg_w, 1738)
        if i == ctx["idx"]:
            d.rectangle(rect, fill=_rgb(STAMP_RED))
        elif i < ctx["idx"]:
            d.rectangle(rect, fill=_rgb(BROWN))
        else:
            d.rectangle(rect, outline=_rgb(RULE), width=2)
    d.line((90, 1704, 990, 1704), fill=_rgb(RULE), width=2)
    d.line((90, 1754, 990, 1754), fill=_rgb(RULE), width=2)

    d.text((90, 1806), "CONFIDENTIAL — FOR REEL USE ONLY", font=_font("SpecialElite-Regular.ttf", 24),
           fill=_rgb(BROWN), anchor="la")
    d.text((990, 1806), f"{ctx['language'].upper()}  /  DOSSIER", font=_font("SpecialElite-Regular.ttf", 24),
           fill=_rgb(BROWN), anchor="ra")
    return img


def _render_dossier_thumb(project: dict, seo: dict) -> Image.Image:
    img = Image.new("RGB", (THUMB_W, THUMB_H), _rgb(PAPER))
    _paper_texture(img, seed=23)
    d = ImageDraw.Draw(img)
    for y in range(120, THUMB_H - 40, 64):
        d.line((40, y, THUMB_W - 40, y), fill=_rgb("#E1D4B6"), width=2)
    d.line((86, 60, 86, THUMB_H - 50), fill=_rgb("#D8C6A3"), width=3)
    x0, y0, x1, y1 = SAFE_ZONE

    # Photo-corner mounts around the safe square
    for (cx, cy, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        d.polygon([(cx, cy), (cx + 64 * dx, cy), (cx, cy + 64 * dy)], fill=_rgb("#B9A47C"))

    # Folder tab
    d.polygon([(x0 + 12, y0 + 16), (x0 + 520, y0 + 16), (x0 + 556, y0 + 64), (x0 + 12, y0 + 64)], fill=_rgb(PAPER_DARK))
    d.line([(x0 + 12, y0 + 16), (x0 + 520, y0 + 16), (x0 + 556, y0 + 64), (x0 + 12, y0 + 64), (x0 + 12, y0 + 16)],
           fill=_rgb(BROWN), width=3)
    d.text((x0 + 36, y0 + 26), "CASE FILE  •  REPLACE ARCHIVE", font=_font("SpecialElite-Regular.ttf", 27),
           fill=_rgb(DOSSIER_INK), anchor="la")

    # Stamp
    stamp = Image.new("RGBA", (300, 110), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stamp)
    sd.rounded_rectangle((8, 8, 292, 102), radius=8, outline=_rgba(STAMP_RED, 225), width=6)
    sd.rounded_rectangle((18, 18, 282, 92), radius=4, outline=_rgba(STAMP_RED, 170), width=2)
    sd.text((150, 56), "EVIDENCE", font=_font("SpecialElite-Regular.ttf", 44), fill=_rgba(STAMP_RED, 235), anchor="mm")
    _paste_rotated(img, stamp, (x1 - 150, y0 + 150), -8)
    d = ImageDraw.Draw(img)

    draw_text_block(d, seo.get("thumbnail_headline") or project.get("title") or "", "SpecialElite-Regular.ttf",
                    (140, 420, 800, 430), 112, 52, 4, _rgb(DOSSIER_INK), line_ratio=1.14, align="center",
                    uppercase=True)
    d.line((240, 880, 840, 880), fill=_rgb(STAMP_RED), width=6)
    d.line((240, 892, 840, 892), fill=_rgb(DOSSIER_INK), width=2)
    font, title, _ = fit_single_line(d, project.get("title") or "Dossier story", "SpecialElite-Regular.ttf", 760, 34, 22)
    d.text((540, 920), title, font=font, fill=_rgb(BROWN), anchor="ma")
    d.text((540, 1044), "REPLACE ARCHIVE  •  DOSSIER", font=_font("SpecialElite-Regular.ttf", 25),
           fill=_rgb(STAMP_RED), anchor="ma")
    return img


# ════════════════════════════════════════════════════════════════════════════
# 3. UNABLE TECH DEV REEL (neo-brutalist)
# ════════════════════════════════════════════════════════════════════════════

BRUTAL_BG = "#F5F5F0"
BRUTAL_INK = "#111113"
YELLOW = "#FACC15"
BLUE = "#2563EB"
RED = "#DC2626"
GREEN = "#16A34A"
GREY = "#D4D4D8"


def _brutal_dots(d: ImageDraw.ImageDraw, width: int = W, height: int = H) -> None:
    for y in range(24, height, 48):
        for x in range(24, width, 48):
            d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=_rgb(GREY))


def _render_unable_scene(project: dict, script: dict, scene: dict, idx: int, total: int) -> Image.Image:
    ctx = _scene_ctx(project, script, scene, idx, total)
    img = Image.new("RGB", (W, H), _rgb(BRUTAL_BG))
    d = ImageDraw.Draw(img)
    _brutal_dots(d)

    # Top black slab + sticker
    d.rectangle((0, 0, 590, 152), fill=_rgb(BRUTAL_INK))
    d.text((40, 22), f"SCENE {ctx['num']:02d}/{ctx['total']:02d}", font=_font("Anton-Regular.ttf", 82),
           fill=_rgb(WHITE), anchor="la")
    d.rectangle((684, 56, 1020, 138), fill=_rgb(BRUTAL_INK))
    d.rectangle((670, 42, 1006, 124), fill=_rgb(YELLOW), outline=_rgb(BRUTAL_INK), width=6)
    d.text((838, 81), "DEV TOOL", font=_font("Anton-Regular.ttf", 56), fill=_rgb(BRUTAL_INK), anchor="mm")

    # Main card with hard shadow
    d.rectangle((98, 252, 1004, 1560), fill=_rgb(BRUTAL_INK))
    d.rectangle((84, 238, 990, 1546), fill=_rgb(WHITE), outline=_rgb(BRUTAL_INK), width=7)
    d.rectangle((84, 238, 990, 336), fill=_rgb(BRUTAL_INK))
    d.ellipse((118, 268, 148, 298), fill=_rgb(RED), outline=_rgb(BRUTAL_INK), width=3)
    d.ellipse((160, 268, 190, 298), fill=_rgb(YELLOW), outline=_rgb(BRUTAL_INK), width=3)
    d.ellipse((202, 268, 232, 298), fill=_rgb(GREEN), outline=_rgb(BRUTAL_INK), width=3)
    d.text((256, 269), "$ unable run --explain", font=_font("IBMPlexMono-SemiBold.ttf", 32), fill=_rgb(WHITE),
           anchor="la")

    # Badge block with hard shadow (font auto-shrinks to fit max_width)
    badge_text = (scene.get("badge") or f"Step {ctx['num']:02d}").upper()
    bx, by, bx1, by1, _, badge_size = draw_badge(d, badge_text, 124, 384,
                                                 "Barlow-Black.ttf", 34, _rgb(YELLOW), _rgb(BRUTAL_INK), pad_x=22,
                                                 pad_y=12, radius=0, max_width=700, outline=_rgb(BRUTAL_INK),
                                                 outline_width=5)
    d.rectangle((bx + 9, by + 9, bx1 + 9, by1 + 9), fill=_rgb(BRUTAL_INK))
    d.rectangle((bx, by, bx1, by1), fill=_rgb(YELLOW), outline=_rgb(BRUTAL_INK), width=5)
    d.text(((bx + bx1) / 2, (by + by1) / 2), badge_text, font=_font("Barlow-Black.ttf", badge_size),
           fill=_rgb(BRUTAL_INK), anchor="mm")

    # Headline
    draw_text_block(d, scene.get("headline") or "", "Anton-Regular.ttf", (124, 492, 822, 452), 124, 54, 4,
                    _rgb(BRUTAL_INK), line_ratio=1.0, uppercase=True)

    # Blue label + narration with side bar
    d.rectangle((124, 972, 238, 988), fill=_rgb(BLUE))
    d.text((256, 964), "// THE POINT", font=_font("IBMPlexMono-SemiBold.ttf", 26), fill=_rgb(BRUTAL_INK), anchor="la")
    _, _, narr_h = draw_text_block(d, scene.get("narration") or "", "Barlow-SemiBold.ttf", (158, 1030, 790, 280),
                                   38, 25, 5, _rgb(BRUTAL_INK), line_ratio=1.3)
    d.rectangle((124, 1034, 140, 1034 + max(60, narr_h - 8)), fill=_rgb(BLUE))

    # Output / caption strip
    d.rectangle((124, 1360, 950, 1496), fill=_rgb(BRUTAL_INK))
    d.text((150, 1378), "OUTPUT //", font=_font("IBMPlexMono-SemiBold.ttf", 22), fill=_rgb(YELLOW), anchor="la")
    draw_text_block(d, scene.get("caption") or "", "IBMPlexMono-SemiBold.ttf", (150, 1416, 776, 62), 29, 18, 2,
                    _rgb(WHITE), line_ratio=1.18)

    # Colour chips + strap
    for i, colour in enumerate((YELLOW, BLUE, RED, BRUTAL_INK)):
        d.rectangle((84 + i * 56, 1586, 128 + i * 56, 1630), fill=_rgb(colour), outline=_rgb(BRUTAL_INK), width=4)
    d.text((996, 1590), "BUILT LOCAL  •  SHIPPED FAST", font=_font("Barlow-Bold.ttf", 30), fill=_rgb(BRUTAL_INK),
           anchor="ra")

    # Segmented scene progress blocks
    segs = max(4, ctx["total"])
    gap = 8
    seg_w = (912 - gap * (segs - 1)) / segs
    for i in range(segs):
        sx0 = 84 + i * (seg_w + gap)
        rect = (sx0, 1690, sx0 + seg_w, 1726)
        if i == ctx["idx"]:
            d.rectangle(rect, fill=_rgb(BLUE), outline=_rgb(BRUTAL_INK), width=4)
        elif i < ctx["idx"]:
            d.rectangle(rect, fill=_rgb(YELLOW), outline=_rgb(BRUTAL_INK), width=4)
        else:
            d.rectangle(rect, fill=_rgb(WHITE), outline=_rgb(BRUTAL_INK), width=4)

    d.text((84, 1794), "UNABLE // TECH DEV REEL", font=_font("IBMPlexMono-SemiBold.ttf", 24), fill=_rgb(BRUTAL_INK),
           anchor="la")
    d.text((996, 1794), f"{ctx['language'].upper()}  •  1080×1920", font=_font("IBMPlexMono-Regular.ttf", 24),
           fill=_rgb(BRUTAL_INK), anchor="ra")
    return img


def _render_unable_thumb(project: dict, seo: dict) -> Image.Image:
    img = Image.new("RGB", (THUMB_W, THUMB_H), _rgb(BRUTAL_BG))
    d = ImageDraw.Draw(img)
    _brutal_dots(d, THUMB_W, THUMB_H)

    # Hard-shadow frame
    d.rectangle((60, 68, THUMB_W - 40, THUMB_H - 44), fill=_rgb(BRUTAL_INK))
    d.rectangle((44, 52, THUMB_W - 56, THUMB_H - 60), fill=_rgb(WHITE), outline=_rgb(BRUTAL_INK), width=8)

    x0, y0, x1, y1 = SAFE_ZONE
    # Black header bar
    d.rectangle((x0, y0, x1, y0 + 84), fill=_rgb(BRUTAL_INK))
    d.ellipse((x0 + 26, y0 + 30, x0 + 52, y0 + 56), fill=_rgb(RED))
    d.ellipse((x0 + 64, y0 + 30, x0 + 90, y0 + 56), fill=_rgb(YELLOW))
    d.ellipse((x0 + 102, y0 + 30, x0 + 128, y0 + 56), fill=_rgb(GREEN))
    d.text((x0 + 160, y0 + 42), "UNABLE // TECH DEV REEL", font=_font("IBMPlexMono-SemiBold.ttf", 28),
           fill=_rgb(YELLOW), anchor="lm")

    # Headline
    draw_text_block(d, seo.get("thumbnail_headline") or project.get("title") or "", "Anton-Regular.ttf",
                    (140, 348, 800, 400), 152, 62, 4, _rgb(BRUTAL_INK), line_ratio=1.0, align="center",
                    uppercase=True)

    # Terminal chip with hard shadow
    chip_text = "unable --explain"
    cf = _font("IBMPlexMono-SemiBold.ttf", 30)
    chip_w, chip_h = int(d.textlength(chip_text, font=cf) + 86), 72
    cx0 = int(540 - chip_w / 2)
    cy0 = 636
    d.rectangle((cx0 + 8, cy0 + 8, cx0 + chip_w + 8, cy0 + chip_h + 8), fill=_rgb(BRUTAL_INK))
    d.rectangle((cx0, cy0, cx0 + chip_w, cy0 + chip_h), fill=_rgb(BRUTAL_INK))
    d.ellipse((cx0 + 22, cy0 + 25, cx0 + 44, cy0 + 47), fill=_rgb(GREEN))
    d.ellipse((cx0 + 52, cy0 + 25, cx0 + 74, cy0 + 47), fill=_rgb(YELLOW))
    d.text((cx0 + 88, cy0 + chip_h / 2), chip_text, font=cf, fill=_rgb(WHITE), anchor="lm")

    # Blue label with hard shadow
    label = "UNABLE // TECH DEV"
    f = _font("Barlow-Black.ttf", 32)
    tw = d.textlength(label, font=f)
    bw, bh = int(tw + 56), 68
    bx = int(540 - bw / 2)
    by = 782
    d.rectangle((bx + 8, by + 8, bx + bw + 8, by + bh + 8), fill=_rgb(BRUTAL_INK))
    d.rectangle((bx, by, bx + bw, by + bh), fill=_rgb(BLUE), outline=_rgb(BRUTAL_INK), width=6)
    d.text((540, by + bh / 2), label, font=f, fill=_rgb(WHITE), anchor="mm")

    font, title, _ = fit_single_line(d, project.get("title") or "Developer tool explained", "Barlow-Bold.ttf", 760, 34, 22)
    d.text((540, 916), title, font=font, fill=_rgb(BRUTAL_INK), anchor="ma")
    d.text((540, 1010), "REPLACE STUDIO  •  DEV SERIES", font=_font("IBMPlexMono-SemiBold.ttf", 24),
           fill=_rgb(BRUTAL_INK), anchor="ma")
    return img


# ════════════════════════════════════════════════════════════════════════════
# 4. OVERTHINKING WHATIF REEL
# ════════════════════════════════════════════════════════════════════════════

ROOM_WALL = "#22303F"
ROOM_WALL_DARK = "#18232F"
ROOM_FLOOR = "#3E2E24"
ROOM_FLOOR_LINE = "#523C2E"
ROOM_CREAM = "#FFF7E8"
ROOM_INK = "#231C18"
ROOM_ORANGE = "#F97316"
ROOM_GOLD = "#FBBF24"
ROOM_SKY = "#7DD3FC"
ROOM_CORAL = "#F87171"
ROOM_TEAL = "#2DD4BF"
ROOM_HAIR = "#2E2118"
ROOM_SKIN = "#F7C9A3"
ROOM_JEANS = "#1E3A5F"
ROOM_PINK = "#FB7185"


def _draw_room(img: Image.Image) -> ImageDraw.ImageDraw:
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 1440), fill=_rgb(ROOM_WALL))
    for x in range(0, W, 90):
        d.line((x, 0, x, 1440), fill=_rgb("#263646"), width=3)

    # Window (left)
    d.rounded_rectangle((64, 250, 340, 632), radius=14, fill=_rgb(ROOM_CREAM), outline=_rgb(ROOM_INK), width=7)
    d.rectangle((88, 274, 316, 608), fill=_rgb("#0F1B2D"))
    d.ellipse((118, 302, 180, 364), fill=_rgb(ROOM_GOLD))
    for (sx, sy, sr) in ((240, 330, 5), (270, 390, 4), (140, 420, 4), (220, 470, 3), (270, 520, 4), (120, 540, 3)):
        d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=_rgb(ROOM_CREAM))
    d.rectangle((194, 274, 208, 608), fill=_rgb(ROOM_CREAM))
    d.rectangle((88, 434, 316, 448), fill=_rgb(ROOM_CREAM))

    # Wall poster
    d.rectangle((772, 548, 952, 758), fill=_rgb("#2F4256"), outline=_rgb(ROOM_CREAM), width=7)
    d.polygon([(796, 730), (856, 636), (892, 690), (922, 652), (932, 730)], fill=_rgb("#42586E"))
    d.ellipse((878, 590, 918, 630), fill=_rgb(ROOM_GOLD))

    # Hanging lamp (right)
    d.line((962, 0, 962, 232), fill=_rgb(ROOM_INK), width=7)
    d.polygon([(880, 232), (1044, 232), (1086, 352), (838, 352)], fill=_rgb(ROOM_GOLD), outline=_rgb(ROOM_INK))
    d.line([(880, 232), (1044, 232), (1086, 352), (838, 352), (880, 232)], fill=_rgb(ROOM_INK), width=7)
    d.ellipse((936, 346, 988, 398), fill=_rgb("#FDE68A"), outline=_rgb(ROOM_INK), width=5)

    # Floor
    d.rectangle((0, 1440, W, H), fill=_rgb(ROOM_FLOOR))
    for fy in (1520, 1620, 1740, 1870):
        d.line((0, fy, W, fy), fill=_rgb(ROOM_FLOOR_LINE), width=4)
    for (fx, fy) in ((180, 1520), (520, 1520), (860, 1520), (320, 1620), (720, 1620), (960, 1620), (140, 1740), (640, 1740)):
        d.line((fx, fy, fx - 18, fy + 100), fill=_rgb(ROOM_FLOOR_LINE), width=4)

    # Warm lamp light overlay + rug
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.polygon([(838, 352), (1086, 352), (1190, 980), (720, 980)], fill=_rgba(ROOM_GOLD, 30))
    gd.ellipse((700, 1640, 1040, 1760), fill=_rgba(ROOM_GOLD, 26))
    composited = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
    img.paste(composited)
    d = ImageDraw.Draw(img)

    # Rug
    d.ellipse((150, 1648, 620, 1760), fill=_rgb("#6B4A35"), outline=_rgb(ROOM_FLOOR_LINE), width=6)
    d.ellipse((220, 1672, 550, 1738), outline=_rgb(ROOM_GOLD), width=4)
    return d


def _draw_character(img: Image.Image, idx: int, cx: int, base_y: int, scale: float = 1.0) -> None:
    d = ImageDraw.Draw(img)
    def S(v: float) -> int:
        return int(round(v * scale))

    # Shadow
    d.ellipse((cx - S(130), base_y - S(6), cx + S(130), base_y + S(30)), fill=_rgb("#2B2019"))
    # Legs + shoes
    d.rounded_rectangle((cx - S(44), base_y - S(170), cx - S(6), base_y - S(10)), radius=S(14), fill=_rgb(ROOM_JEANS),
                        outline=_rgb(ROOM_INK), width=S(6))
    d.rounded_rectangle((cx + S(6), base_y - S(170), cx + S(44), base_y - S(10)), radius=S(14), fill=_rgb(ROOM_JEANS),
                        outline=_rgb(ROOM_INK), width=S(6))
    d.rounded_rectangle((cx - S(64), base_y - S(26), cx - S(4), base_y), radius=S(12), fill=_rgb(ROOM_CREAM),
                        outline=_rgb(ROOM_INK), width=S(6))
    d.rounded_rectangle((cx + S(4), base_y - S(26), cx + S(64), base_y), radius=S(12), fill=_rgb(ROOM_CREAM),
                        outline=_rgb(ROOM_INK), width=S(6))
    # Body
    d.rounded_rectangle((cx - S(72), base_y - S(380), cx + S(72), base_y - S(150)), radius=S(48),
                        fill=_rgb(ROOM_ORANGE), outline=_rgb(ROOM_INK), width=S(7))
    d.rounded_rectangle((cx - S(30), base_y - S(300), cx + S(30), base_y - S(228)), radius=S(16), fill=_rgb(ROOM_CREAM))
    # Left arm (relaxed)
    d.rounded_rectangle((cx - S(104), base_y - S(366), cx - S(68), base_y - S(230)), radius=S(18), fill=_rgb(ROOM_ORANGE),
                        outline=_rgb(ROOM_INK), width=S(6))
    d.ellipse((cx - S(108), base_y - S(240), cx - S(64), base_y - S(196)), fill=_rgb(ROOM_SKIN), outline=_rgb(ROOM_INK), width=S(5))
    # Right arm raised to chin (thinking pose)
    d.line((cx + S(66), base_y - S(330), cx + S(78), base_y - S(432)), fill=_rgb(ROOM_INK), width=S(30))
    d.line((cx + S(66), base_y - S(332), cx + S(78), base_y - S(430)), fill=_rgb(ROOM_ORANGE), width=S(19))
    d.ellipse((cx + S(56), base_y - S(462), cx + S(100), base_y - S(418)), fill=_rgb(ROOM_SKIN), outline=_rgb(ROOM_INK), width=S(5))
    # Neck
    d.rectangle((cx - S(18), base_y - S(410), cx + S(18), base_y - S(372)), fill=_rgb(ROOM_SKIN))
    # Head
    d.ellipse((cx - S(78), base_y - S(542), cx + S(78), base_y - S(386)), fill=_rgb(ROOM_SKIN), outline=_rgb(ROOM_INK),
              width=S(7))
    # Hair
    d.pieslice((cx - S(82), base_y - S(556), cx + S(82), base_y - S(392)), 180, 360, fill=_rgb(ROOM_HAIR),
               outline=_rgb(ROOM_INK), width=S(7))
    d.ellipse((cx - S(58), base_y - S(536), cx + S(8), base_y - S(486)), fill=_rgb(ROOM_HAIR))
    # Cheeks
    d.ellipse((cx - S(60), base_y - S(466), cx - S(36), base_y - S(446)), fill=_rgb(ROOM_PINK))
    d.ellipse((cx + S(36), base_y - S(466), cx + S(60), base_y - S(446)), fill=_rgb(ROOM_PINK))
    # Eyes (vary by scene index)
    look_x = ((idx % 3) - 1) * S(5)
    look_y = -S(5) if idx % 2 == 0 else S(1)
    eye_r = S(17) if idx % 4 == 1 else S(14)
    for ex in (cx - S(28), cx + S(28)):
        ey = base_y - S(474)
        d.ellipse((ex - eye_r, ey - eye_r, ex + eye_r, ey + eye_r), fill=_rgb(WHITE), outline=_rgb(ROOM_INK), width=S(5))
        pr = S(6) if idx % 4 != 1 else S(7)
        px, py = ex + look_x, ey + look_y
        d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=_rgb(ROOM_INK))
    # Worried eyebrows
    d.line((cx - S(50), base_y - S(506), cx - S(16), base_y - S(498)), fill=_rgb(ROOM_INK), width=S(6))
    d.line((cx + S(16), base_y - S(498), cx + S(50), base_y - S(506)), fill=_rgb(ROOM_INK), width=S(6))
    # Mouth
    if idx % 2 == 0:
        d.ellipse((cx - S(9), base_y - S(448), cx + S(9), base_y - S(430)), outline=_rgb(ROOM_INK), width=S(5))
    else:
        d.arc((cx - S(20), base_y - S(462), cx + S(20), base_y - S(430)), 20, 160, fill=_rgb(ROOM_INK), width=S(5))
    # Sweat drop on tense scenes
    if idx % 3 == 2:
        sx, sy = cx + S(88), base_y - S(534)
        d.polygon([(sx, sy - S(16)), (sx + S(11), sy + S(6)), (sx - S(11), sy + S(6))], fill=_rgb(ROOM_SKY))
        d.ellipse((sx - S(11), sy - S(4), sx + S(11), sy + S(18)), fill=_rgb(ROOM_SKY))
    # Scarf
    d.rounded_rectangle((cx - S(48), base_y - S(408), cx + S(48), base_y - S(374)), radius=S(12), fill=_rgb(ROOM_TEAL),
                        outline=_rgb(ROOM_INK), width=S(5))


def _render_overthinking_scene(project: dict, script: dict, scene: dict, idx: int, total: int) -> Image.Image:
    ctx = _scene_ctx(project, script, scene, idx, total)
    img = Image.new("RGB", (W, H), _rgb(ROOM_WALL))
    d = _draw_room(img)

    # Top mini masthead + progress dots
    d.text((84, 70), "REPLACE // WHAT IF", font=_font("Poppins-SemiBold.ttf", 22), fill=_rgb(ROOM_CREAM), anchor="la")
    segs = max(4, ctx["total"])
    dots_w = (segs - 1) * 26
    for i in range(segs):
        dx = 996 - dots_w + i * 26
        r = 9 if i == ctx["idx"] else 6
        colour = ROOM_GOLD if i == ctx["idx"] else (ROOM_CREAM if i < ctx["idx"] else "#516579")
        d.ellipse((dx - r, 82 - r, dx + r, 82 + r), fill=_rgb(colour))

    # Character (behind the thought bubble trail)
    _draw_character(img, idx, 330, 1690, 1.0)
    d = ImageDraw.Draw(img)

    # Thought trail
    for (bx, by, br) in ((420, 1132, 16), (452, 1104, 24), (486, 1086, 32)):
        d.ellipse((bx - br, by - br, bx + br, by + br), fill=_rgb(ROOM_CREAM), outline=_rgb(ROOM_INK), width=6)

    # Thought bubble with soft shadow
    bx0, by0, bx1, by1 = 400, 146, 1024, 1122
    d.rounded_rectangle((bx0 + 12, by0 + 14, bx1 + 12, by1 + 14), radius=78, fill=_rgb("#101820"))
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=78, fill=_rgb(ROOM_CREAM), outline=_rgb(ROOM_INK), width=8)

    cx0, cw = 448, 528
    day_label = f"DAY {ctx['num']:02d} OF OVERTHINKING"
    draw_badge(d, day_label, cx0, 200, "Poppins-ExtraBold.ttf", 25, _rgb(ROOM_ORANGE), _rgb(WHITE), pad_x=22, pad_y=12,
               radius=24, max_width=480)
    d.polygon(_star_points(950, 232, 18), fill=_rgb(ROOM_GOLD))

    draw_text_block(d, scene.get("headline") or "", "Poppins-Bold.ttf", (cx0, 312, cw, 430), 64, 40, 5, _rgb(ROOM_INK),
                    line_ratio=1.16)

    for i, dx in enumerate((0, 22, 44)):
        d.ellipse((cx0 + 6 + dx, 778, cx0 + 18 + dx, 790), fill=_rgb(ROOM_GOLD))
    d.line((cx0 + 76, 784, cx0 + cw - 10, 784), fill=_rgb("#E7DCC6"), width=3)

    _, _, narr_h = draw_text_block(d, scene.get("narration") or "", "Poppins-Regular.ttf", (cx0 + 22, 818, cw - 22, 264),
                                    28, 19, 6, _rgb("#3F3833"), line_ratio=1.38)
    d.rounded_rectangle((cx0, 818, cx0 + 8, 818 + max(48, narr_h - 12)), radius=4, fill=_rgb(ROOM_TEAL))

    # Caption pill on the floor
    pill = (84, 1750, 996, 1862)
    d.rounded_rectangle((pill[0] + 8, pill[1] + 10, pill[2] + 8, pill[3] + 10), radius=56, fill=_rgb("#2B2019"))
    d.rounded_rectangle(pill, radius=56, fill=_rgb(ROOM_CREAM), outline=_rgb(ROOM_INK), width=7)
    draw_text_block(d, scene.get("caption") or "", "Poppins-SemiBold.ttf", (132, 1776, 816, 60), 29, 19, 2,
                    _rgb(ROOM_INK), line_ratio=1.22, align="center")
    return img


def _render_overthinking_thumb(project: dict, seo: dict) -> Image.Image:
    img = Image.new("RGB", (THUMB_W, THUMB_H), _rgb(ROOM_WALL))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, THUMB_W, 900), fill=_rgb(ROOM_WALL))
    for x in range(0, THUMB_W, 90):
        d.line((x, 0, x, 900), fill=_rgb("#263646"), width=3)
    d.rectangle((0, 900, THUMB_W, THUMB_H), fill=_rgb(ROOM_FLOOR))
    for fy in (980, 1090, 1220):
        d.line((0, fy, THUMB_W, fy), fill=_rgb(ROOM_FLOOR_LINE), width=4)
    d.ellipse((80, 1070, 520, 1190), fill=_rgb("#6B4A35"), outline=_rgb(ROOM_FLOOR_LINE), width=6)

    # Hanging lamp
    d.line((960, 0, 960, 210), fill=_rgb(ROOM_INK), width=7)
    d.polygon([(890, 210), (1030, 210), (1064, 310), (856, 310)], fill=_rgb(ROOM_GOLD), outline=_rgb(ROOM_INK))
    d.line([(890, 210), (1030, 210), (1064, 310), (856, 310), (890, 210)], fill=_rgb(ROOM_INK), width=7)
    d.ellipse((932, 304, 976, 348), fill=_rgb("#FDE68A"), outline=_rgb(ROOM_INK), width=5)

    # Character peeking bottom-left, kept inside the safe square
    _draw_character(img, 1, 215, 1110, 0.78)
    d = ImageDraw.Draw(img)

    # Thought bubble inside the safe square
    x0, y0, x1, y1 = SAFE_ZONE
    for (bx, by, br) in ((292, 742, 11), (306, 716, 15)):
        d.ellipse((bx - br, by - br, bx + br, by + br), fill=_rgb(ROOM_CREAM), outline=_rgb(ROOM_INK), width=5)
    d.rounded_rectangle((300, y0 + 20, 960, 900), radius=70, fill=_rgb(ROOM_CREAM), outline=_rgb(ROOM_INK), width=8)
    draw_badge(d, "DAY 01 OF OVERTHINKING", 344, 274, "Poppins-ExtraBold.ttf", 23, _rgb(ROOM_ORANGE), _rgb(WHITE),
               pad_x=20, pad_y=11, radius=22, max_width=420)
    draw_text_block(d, seo.get("thumbnail_headline") or project.get("title") or "", "Poppins-Bold.ttf",
                    (344, 366, 572, 360), 78, 44, 5, _rgb(ROOM_INK), line_ratio=1.14, align="center")
    sub_font, sub_text, _ = fit_single_line(d, project.get("title") or "", "Poppins-SemiBold.ttf", 500, 27, 18)
    d.text((630, 772), sub_text, font=sub_font, fill=_rgb("#6B5E54"), anchor="ma")
    d.line((470, 824, 610, 824), fill=_rgb(ROOM_GOLD), width=6)
    d.text((540, 940), "REPLACE STUDIO  •  OVERTHINKING", font=_font("Poppins-SemiBold.ttf", 24),
           fill=_rgb(ROOM_CREAM), anchor="ma")
    return img


# ── Skill 5: ast-cartoon-videos (warm painted room + card character) ────────

def _render_ast_cartoon_scene(project: dict, script: dict, scene: dict, idx: int, total: int) -> Image.Image:
    img = Image.new("RGB", (W, H), _rgb("#E7D8C3"))
    d = ImageDraw.Draw(img)
    # Painted wall + warm window glow + floor
    d.rectangle((0, 0, W, 1260), fill=_rgb("#F2E4CE"))
    for x in range(0, W, 135):
        d.line((x, 0, x, 1260), fill=_rgb("#E6D5BA"), width=3)
    d.rectangle((0, 1260, W, H), fill=_rgb("#6B4A35"))
    d.line((0, 1260, W, 1260), fill=_rgb("#3B281E"), width=8)
    # Sunlit window
    d.rounded_rectangle((680, 160, 990, 560), radius=18, fill=_rgb("#FEF3C7"), outline=_rgb("#3B281E"), width=10)
    d.line((835, 160, 835, 560), fill=_rgb("#3B281E"), width=8)
    d.line((680, 360, 990, 360), fill=_rgb("#3B281E"), width=8)
    # Grounded desk + warm lamp
    d.rectangle((60, 1180, 500, 1268), fill=_rgb("#9A6B46"), outline=_rgb("#3B281E"), width=7)
    d.ellipse((120, 1100, 210, 1182), fill=_rgb("#F59E0B"), outline=_rgb("#3B281E"), width=6)
    # 2D card character standing on right
    _draw_character(img, idx, 770, 1245, 0.92)
    d = ImageDraw.Draw(img)
    # Top progress & copy name
    copy_name = str(project.get("copy_name") or script.get("copy_name") or "AST CARTOON").strip().upper()[:28]
    draw_badge(d, str(scene.get("badge") or f"SHOT {idx + 1:02d}").upper(), 72, 108, "Poppins-ExtraBold.ttf", 26,
               _rgb("#D97706"), _rgb("#FFFFFF"), pad_x=22, pad_y=12, radius=18, max_width=520)
    d.text((72, 184), f"{copy_name}  •  {idx + 1}/{total}", font=_font("IBMPlexMono-SemiBold.ttf", 24), fill=_rgb("#57534E"))
    # Storyboard card overlay
    d.rounded_rectangle((66, 260, 650, 860), radius=34, fill=_rgb("#FFFFFF"), outline=_rgb("#18181B"), width=8)
    draw_text_block(d, scene.get("headline") or project.get("title") or "", "Poppins-ExtraBold.ttf",
                    (104, 308, 508, 250), 66, 36, 4, _rgb("#18181B"), line_ratio=1.14)
    d.line((104, 578, 260, 578), fill=_rgb("#D97706"), width=7)
    draw_text_block(d, scene.get("narration") or "", "Barlow-SemiBold.ttf",
                    (104, 608, 508, 210), 34, 24, 5, _rgb("#44403C"), line_ratio=1.32)
    # Bold bottom caption pill
    d.rounded_rectangle((66, 1510, W - 66, 1730), radius=30, fill=_rgb("#18181B"), outline=_rgb("#F59E0B"), width=6)
    draw_text_block(d, scene.get("caption") or scene.get("headline") or "", "Poppins-Bold.ttf",
                    (104, 1544, W - 208, 152), 42, 26, 3, _rgb("#FEF3C7"), line_ratio=1.22, align="center")
    # Progress bar
    bar_w = int((W - 132) * ((idx + 1) / max(1, total)))
    d.rounded_rectangle((66, 1790, W - 66, 1812), radius=10, fill=_rgb("#3B281E"))
    d.rounded_rectangle((66, 1790, 66 + max(24, bar_w), 1812), radius=10, fill=_rgb("#F59E0B"))
    return img


def _render_ast_cartoon_thumb(project: dict, seo: dict) -> Image.Image:
    img = Image.new("RGB", (THUMB_W, THUMB_H), _rgb("#F2E4CE"))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 920, THUMB_W, THUMB_H), fill=_rgb("#6B4A35"))
    d.line((0, 920, THUMB_W, 920), fill=_rgb("#3B281E"), width=8)
    d.rounded_rectangle((700, 140, 990, 480), radius=18, fill=_rgb("#FEF3C7"), outline=_rgb("#3B281E"), width=8)
    _draw_character(img, 0, 240, 1080, 0.80)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((330, 240, 980, 860), radius=40, fill=_rgb("#FFFFFF"), outline=_rgb("#18181B"), width=9)
    draw_badge(d, "AST CARTOON", 374, 286, "Poppins-ExtraBold.ttf", 24, _rgb("#D97706"), _rgb("#FFFFFF"),
               pad_x=20, pad_y=11, radius=16, max_width=400)
    draw_text_block(d, seo.get("thumbnail_headline") or project.get("title") or "", "Poppins-ExtraBold.ttf",
                    (374, 376, 560, 380), 80, 42, 5, _rgb("#18181B"), line_ratio=1.12)
    return img


# ── Skill 6: paise-decode-skill-ast (money HUD + ruled notebook + VS board) ──

def _render_paise_decode_scene(project: dict, script: dict, scene: dict, idx: int, total: int) -> Image.Image:
    dark = (idx % 3 == 1)
    bg = "#0F172A" if dark else "#FAF7F2"
    fg = "#FFFFFF" if dark else "#18181B"
    sub = "#E2E8F0" if dark else "#44403C"
    accent = "#F59E0B" if dark else "#15803D"
    img = Image.new("RGB", (W, H), _rgb(bg))
    d = ImageDraw.Draw(img)
    # Subtle ruled notebook lines on light boards
    if not dark:
        for y in range(280, 1520, 64):
            d.line((68, y, W - 68, y), fill=_rgb("#E9E2D4"), width=2)
    # Top-right money HUD chip (Paise Decode signature)
    copy_name = str(project.get("copy_name") or script.get("copy_name") or "PAISE DECODE").strip().upper()[:24]
    draw_badge(d, copy_name, 70, 96, "IBMPlexMono-Bold.ttf", 24, _rgb("#18181B"), _rgb("#FFFFFF"),
               pad_x=20, pad_y=11, radius=12, max_width=460)
    d.rounded_rectangle((W - 360, 86, W - 70, 166), radius=18, fill=_rgb("#15803D"), outline=_rgb("#18181B"), width=5)
    d.text((W - 215, 126), f"STEP {idx + 1:02d}/{total:02d}", font=_font("IBMPlexMono-Bold.ttf", 26),
           fill=_rgb("#FFFFFF"), anchor="mm")
    # Giant scene badge
    draw_badge(d, str(scene.get("badge") or "MATH").upper(), 70, 224, "Poppins-ExtraBold.ttf", 26,
               _rgb("#F59E0B") if dark else _rgb("#DC2626"), _rgb("#18181B") if dark else _rgb("#FFFFFF"),
               pad_x=22, pad_y=12, radius=14, max_width=520)
    # Floating UI card
    card_bg = "#1E293B" if dark else "#FFFFFF"
    d.rounded_rectangle((70, 326, W - 70, 1240), radius=34, fill=_rgb(card_bg), outline=_rgb("#18181B"), width=7)
    d.rectangle((106, 376, 122, 540), fill=_rgb(accent))
    draw_text_block(d, scene.get("headline") or project.get("title") or "", "Anton-Regular.ttf",
                    (150, 368, W - 260, 340), 96, 48, 4, _rgb(fg), line_ratio=1.08)
    d.line((106, 742, W - 106, 742), fill=_rgb(accent), width=5)
    draw_text_block(d, scene.get("narration") or "", "Barlow-SemiBold.ttf",
                    (106, 790, W - 212, 340), 42, 28, 6, _rgb(sub), line_ratio=1.34)
    # Bottom rupee-style takeaway bar
    d.rounded_rectangle((70, 1340, W - 70, 1660), radius=28, fill=_rgb("#15803D") if not dark else _rgb("#F59E0B"),
                        outline=_rgb("#18181B"), width=6)
    draw_text_block(d, scene.get("caption") or scene.get("headline") or "", "Poppins-Bold.ttf",
                    (116, 1384, W - 232, 232), 48, 28, 4, _rgb("#FFFFFF") if not dark else _rgb("#18181B"),
                    line_ratio=1.22, align="center")
    # Progress dots
    dot_x = 70
    for i in range(total):
        fill_c = accent if i <= idx else "#CBD5E1"
        d.rounded_rectangle((dot_x, 1768, dot_x + 48, 1786), radius=9, fill=_rgb(fill_c))
        dot_x += 62
    return img


def _render_paise_decode_thumb(project: dict, seo: dict) -> Image.Image:
    img = Image.new("RGB", (THUMB_W, THUMB_H), _rgb("#FAF7F2"))
    d = ImageDraw.Draw(img)
    for y in range(200, 1180, 64):
        d.line((80, y, THUMB_W - 80, y), fill=_rgb("#E9E2D4"), width=2)
    d.rounded_rectangle((88, 220, THUMB_W - 88, 1080), radius=38, fill=_rgb("#FFFFFF"), outline=_rgb("#18181B"), width=9)
    draw_badge(d, "PAISE DECODE", 136, 276, "IBMPlexMono-Bold.ttf", 26, _rgb("#15803D"), _rgb("#FFFFFF"),
               pad_x=22, pad_y=12, radius=14, max_width=400)
    d.rounded_rectangle((THUMB_W - 290, 272, THUMB_W - 136, 336), radius=14, fill=_rgb("#F59E0B"), outline=_rgb("#18181B"), width=4)
    d.text((THUMB_W - 213, 304), "₹ MATH", font=_font("Poppins-ExtraBold.ttf", 24), fill=_rgb("#18181B"), anchor="mm")
    draw_text_block(d, seo.get("thumbnail_headline") or project.get("title") or "", "Anton-Regular.ttf",
                    (136, 400, THUMB_W - 272, 520), 110, 56, 4, _rgb("#18181B"), line_ratio=1.08)
    d.rectangle((136, 956, THUMB_W - 136, 972), fill=_rgb("#15803D"))
    return img


# ── Skill 7: ast-ai-documentary (dark cinematic blue + warm gold) ───────────

def _render_ai_doc_scene(project: dict, script: dict, scene: dict, idx: int, total: int) -> Image.Image:
    img = Image.new("RGB", (W, H), _rgb("#0B1220"))
    d = ImageDraw.Draw(img)
    # Atmospheric horizontal horizon lines & warm vignette frame
    for y in range(0, H, 12):
        shade = 11 + int(10 * (1.0 - abs(y / H - 0.45)))
        d.line((0, y, W, y), fill=(shade, shade + 7, shade + 22), width=12)
    d.rectangle((48, 48, W - 48, H - 48), outline=_rgb("#1E293B"), width=3)
    # Subtle AI disclosure badge top-left (per SKILL.md rule)
    copy_name = str(project.get("copy_name") or script.get("copy_name") or "DOCUMENTARY").strip().upper()[:24]
    draw_badge(d, "AI-GENERATED SCENES", 80, 96, "IBMPlexMono-SemiBold.ttf", 20, _rgb("#1E293B"), _rgb("#F59E0B"),
               pad_x=18, pad_y=9, radius=8, max_width=400)
    d.text((W - 80, 114), f"{copy_name}  •  CH {idx + 1:02d}/{total:02d}", font=_font("IBMPlexMono-Regular.ttf", 22),
           fill=_rgb("#94A3B8"), anchor="ra")
    # Center cinematic gold rule & headline
    d.line((80, 560, 220, 560), fill=_rgb("#D97706"), width=6)
    draw_badge(d, str(scene.get("badge") or f"CHAPTER {idx + 1:02d}").upper(), 80, 476, "IBMPlexMono-Bold.ttf", 24,
               _rgb("#D97706"), _rgb("#0B1220"), pad_x=20, pad_y=10, radius=6, max_width=520)
    draw_text_block(d, scene.get("headline") or project.get("title") or "", "DMSerifDisplay-Regular.ttf",
                    (80, 610, W - 160, 400), 94, 48, 4, _rgb("#FAF7F2"), line_ratio=1.12)
    # Documentary voiceover narration block
    d.rectangle((80, 1080, 90, 1340), fill=_rgb("#D97706"))
    draw_text_block(d, scene.get("narration") or "", "Barlow-Medium.ttf",
                    (118, 1084, W - 200, 280), 40, 26, 6, _rgb("#E2E8F0"), line_ratio=1.38)
    # Lower-third archive caption bar
    d.rounded_rectangle((80, 1490, W - 80, 1690), radius=10, fill=_rgb("#111C30"), outline=_rgb("#D97706"), width=3)
    draw_text_block(d, scene.get("caption") or scene.get("headline") or "", "DMSerifDisplay-Italic.ttf",
                    (118, 1522, W - 236, 136), 44, 26, 3, _rgb("#FEF3C7"), line_ratio=1.22, align="center")
    # Thin golden timeline progress
    bar_w = int((W - 160) * ((idx + 1) / max(1, total)))
    d.rectangle((80, 1796, W - 80, 1806), fill=_rgb("#1E293B"))
    d.rectangle((80, 1796, 80 + max(16, bar_w), 1806), fill=_rgb("#D97706"))
    return img


def _render_ai_doc_thumb(project: dict, seo: dict) -> Image.Image:
    img = Image.new("RGB", (THUMB_W, THUMB_H), _rgb("#0B1220"))
    d = ImageDraw.Draw(img)
    d.rectangle((56, 56, THUMB_W - 56, THUMB_H - 56), outline=_rgb("#D97706"), width=4)
    draw_badge(d, "AI DOCUMENTARY", 120, 260, "IBMPlexMono-Bold.ttf", 26, _rgb("#D97706"), _rgb("#0B1220"),
               pad_x=22, pad_y=12, radius=6, max_width=460)
    draw_text_block(d, seo.get("thumbnail_headline") or project.get("title") or "", "DMSerifDisplay-Regular.ttf",
                    (120, 380, THUMB_W - 240, 560), 108, 52, 4, _rgb("#FAF7F2"), line_ratio=1.10)
    d.line((120, 990, 360, 990), fill=_rgb("#D97706"), width=8)
    return img


# ── Skill 8: meanwhile-mayank (Hinglish myth-buster golden explainer board) ──

def _render_mayank_scene(project: dict, script: dict, scene: dict, idx: int, total: int) -> Image.Image:
    img = Image.new("RGB", (W, H), _rgb("#FEF3C7"))
    d = ImageDraw.Draw(img)
    # Bold top-left key-phrase banner (Meanwhile Mayank signature)
    d.rectangle((0, 0, W, 380), fill=_rgb("#18181B"))
    d.rectangle((0, 368, W, 382), fill=_rgb("#B45309"))
    copy_name = str(project.get("copy_name") or script.get("copy_name") or "MEANWHILE MAYANK").strip().upper()[:26]
    draw_badge(d, str(scene.get("badge") or "MYTH CHECK").upper(), 72, 68, "Anton-Regular.ttf", 30,
               _rgb("#DC2626") if idx == 0 else _rgb("#D97706"), _rgb("#FFFFFF"), pad_x=22, pad_y=10, radius=10, max_width=460)
    d.text((W - 72, 86), copy_name, font=_font("IBMPlexMono-SemiBold.ttf", 22), fill=_rgb("#FEF3C7"), anchor="ra")
    draw_text_block(d, scene.get("headline") or project.get("title") or "", "Anton-Regular.ttf",
                    (72, 162, W - 144, 186), 84, 44, 3, _rgb("#FEF3C7"), line_ratio=1.08)
    # Golden explainer card
    d.rounded_rectangle((68, 456, W - 68, 1340), radius=34, fill=_rgb("#FFFFFF"), outline=_rgb("#B45309"), width=8)
    d.text((112, 498), f"SCENE {idx + 1:02d} / {total:02d}", font=_font("IBMPlexMono-Bold.ttf", 24), fill=_rgb("#B45309"))
    draw_text_block(d, scene.get("narration") or "", "Poppins-Bold.ttf",
                    (112, 566, W - 224, 520), 50, 30, 6, _rgb("#18181B"), line_ratio=1.28)
    d.line((112, 1126, W - 112, 1126), fill=_rgb("#F59E0B"), width=6)
    draw_text_block(d, scene.get("visual_cue") or "Animated visual board + synced SFX", "IBMPlexMono-Regular.ttf",
                    (112, 1158, W - 224, 130), 26, 18, 3, _rgb("#78716C"), line_ratio=1.35)
    # Bottom punchline highlight strip
    d.rounded_rectangle((68, 1430, W - 68, 1690), radius=24, fill=_rgb("#B45309"), outline=_rgb("#18181B"), width=6)
    draw_text_block(d, scene.get("caption") or scene.get("headline") or "", "Poppins-ExtraBold.ttf",
                    (112, 1474, W - 224, 174), 48, 28, 3, _rgb("#FFFFFF"), line_ratio=1.2, align="center")
    bar_w = int((W - 136) * ((idx + 1) / max(1, total)))
    d.rounded_rectangle((68, 1780, W - 68, 1802), radius=10, fill=_rgb("#FDE68A"))
    d.rounded_rectangle((68, 1780, 68 + max(24, bar_w), 1802), radius=10, fill=_rgb("#B45309"))
    return img


def _render_mayank_thumb(project: dict, seo: dict) -> Image.Image:
    img = Image.new("RGB", (THUMB_W, THUMB_H), _rgb("#FEF3C7"))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, THUMB_W, 300), fill=_rgb("#18181B"))
    d.rectangle((0, 290, THUMB_W, 306), fill=_rgb("#B45309"))
    draw_badge(d, "MYTH BUSTER", 110, 120, "Anton-Regular.ttf", 34, _rgb("#DC2626"), _rgb("#FFFFFF"),
               pad_x=24, pad_y=12, radius=10, max_width=420)
    d.rounded_rectangle((96, 360, THUMB_W - 96, 1080), radius=36, fill=_rgb("#FFFFFF"), outline=_rgb("#B45309"), width=10)
    draw_text_block(d, seo.get("thumbnail_headline") or project.get("title") or "", "Anton-Regular.ttf",
                    (144, 430, THUMB_W - 288, 520), 110, 56, 4, _rgb("#18181B"), line_ratio=1.08)
    d.rectangle((144, 980, THUMB_W - 144, 1000), fill=_rgb("#B45309"))
    return img


# ── Public rendering API ────────────────────────────────────────────────────

_SCENE_RENDERERS = {
    "crimson-editorial-reel": _render_crimson_scene,
    "crime-doc-dossier-editor": _render_dossier_scene,
    "unable-tech-dev-reel": _render_unable_scene,
    "overthinking-whatif-reel": _render_overthinking_scene,
    "ast-cartoon-videos": _render_ast_cartoon_scene,
    "paise-decode-skill-ast": _render_paise_decode_scene,
    "ast-ai-documentary": _render_ai_doc_scene,
    "meanwhile-mayank": _render_mayank_scene,
}

_THUMB_RENDERERS = {
    "crimson-editorial-reel": _render_crimson_thumb,
    "crime-doc-dossier-editor": _render_dossier_thumb,
    "unable-tech-dev-reel": _render_unable_thumb,
    "overthinking-whatif-reel": _render_overthinking_thumb,
    "ast-cartoon-videos": _render_ast_cartoon_thumb,
    "paise-decode-skill-ast": _render_paise_decode_thumb,
    "ast-ai-documentary": _render_ai_doc_thumb,
    "meanwhile-mayank": _render_mayank_thumb,
}


def render_scene_frame(skill_id: str, project: dict, script: dict, idx: int) -> Image.Image:
    scenes = script.get("scenes") or []
    if not scenes:
        raise RenderError("Storyboard has no scenes to render.")
    idx = max(0, min(idx, len(scenes) - 1))
    renderer = _SCENE_RENDERERS.get(skill_id, _render_crimson_scene)
    return renderer(project, script, scenes[idx], idx, len(scenes))


def render_thumbnail(skill_id: str, project: dict, seo: dict) -> Image.Image:
    renderer = _THUMB_RENDERERS.get(skill_id, _render_crimson_thumb)
    return renderer(project, seo or {})


def render_skill_preview(skill: dict) -> Image.Image:
    """Cover art for the Choose Video Type grid (4:5, no user data)."""
    project = {"title": skill.get("name") or "", "language": "English"}
    seo = {"thumbnail_headline": skill.get("config", {}).get("preview_headline") or skill.get("name")}
    return render_thumbnail(skill["id"], project, seo)


def find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise RenderError("FFmpeg is not available. Install ffmpeg or reinstall requirements.") from exc


def _run_ffmpeg(args: list[str], cwd: Path) -> None:
    try:
        proc = subprocess.run(
            args,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=300,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RenderError("FFmpeg timed out while rendering.") from exc
    except OSError as exc:
        raise RenderError("FFmpeg could not be started.") from exc
    if proc.returncode != 0:
        tail = (proc.stderr or b"").decode("utf-8", errors="replace").strip().splitlines()[-3:]
        raise RenderError("FFmpeg failed: " + " | ".join(tail)[:400])


def probe_has_audio(video_path: Path) -> bool:
    """Return True when ``video_path`` contains at least one audio stream."""
    path = Path(video_path)
    if not path.is_file() or path.stat().st_size < 512:
        return False
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        try:
            proc = subprocess.run(
                [
                    ffprobe, "-v", "error", "-select_streams", "a:0",
                    "-show_entries", "stream=codec_type",
                    "-of", "csv=p=0", str(path.resolve()),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=20,
                check=False,
            )
            if proc.returncode == 0:
                return b"audio" in (proc.stdout or b"").lower()
        except (OSError, subprocess.TimeoutExpired):
            pass
    # Fallback: parse `ffmpeg -i` stderr stream list.
    try:
        ffmpeg = find_ffmpeg()
        proc = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", str(path.resolve())],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=20,
            check=False,
        )
        info = (proc.stderr or b"").decode("utf-8", errors="replace")
        return "Audio:" in info
    except (RenderError, OSError, subprocess.TimeoutExpired):
        return False


def probe_duration(media_path: Path) -> float:
    """Return duration in seconds (0.0 when unavailable)."""
    path = Path(media_path)
    if not path.is_file():
        return 0.0
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        try:
            proc = subprocess.run(
                [
                    ffprobe, "-v", "error",
                    "-show_entries", "format=duration",
                    "-of", "csv=p=0", str(path.resolve()),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=20,
                check=False,
            )
            if proc.returncode == 0:
                text = (proc.stdout or b"").decode("utf-8", errors="replace").strip()
                return max(0.0, float(text)) if text else 0.0
        except (OSError, subprocess.TimeoutExpired, ValueError):
            pass
    return 0.0


def mux_audio(video_path: Path, audio_path: Path, out_path: Path, *, pad_short_audio: bool = False) -> None:
    """Attach an audio track to a rendered MP4 (video stream copied, audio AAC).

    H.264 video is stream-copied so nothing is re-encoded; audio becomes
    48 kHz stereo AAC and the container gets the faststart index for web/social
    playback. When ``pad_short_audio`` is True (used when merging voiceover onto
    an imported video), shorter audio is padded with silence so the full video
    stays intact. Raises RenderError when either input is missing or FFmpeg fails.
    """
    video_path = Path(video_path)
    audio_path = Path(audio_path)
    out_path = Path(out_path)
    if not video_path.is_file() or video_path.stat().st_size < 1024:
        raise RenderError("The silent video track is missing.")
    if not audio_path.is_file() or audio_path.stat().st_size < 512:
        raise RenderError("The audio track is missing.")
    ffmpeg = find_ffmpeg()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video_path.resolve()),
        "-i", str(audio_path.resolve()),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy",
    ]
    if pad_short_audio:
        cmd += ["-af", "apad"]
    cmd += [
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
        "-shortest", "-movflags", "+faststart",
        str(out_path.resolve()),
    ]
    _run_ffmpeg(cmd, out_path.parent)
    if not out_path.is_file() or out_path.stat().st_size < 1024:
        raise RenderError("Audio mux finished but the video file is missing.")
    if not probe_has_audio(out_path):
        raise RenderError("Audio mux finished, but the resulting MP4 has no audio stream.")


def render_video(
    skill_id: str,
    project: dict,
    script: dict,
    out_path: Path,
    audio_path: Path | None = None,
) -> bool:
    """Render all scenes with Pillow and encode a real H.264 1080×1920 MP4.

    When ``audio_path`` is given (a mixed voice-over + music WAV), it is muxed
    into the same MP4 as AAC so one click yields a finished video with sound.
    Returns True when an audio track was attached. If audio muxing fails the
    silent cut is still saved and False is returned, so a draft never fails
    only because of audio.
    """
    out_path = safe_resolve_under(config.videos_dir(), out_path)
    scenes = script.get("scenes") or []
    if not scenes:
        raise RenderError("Storyboard has no scenes to render.")
    ffmpeg = find_ffmpeg()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    audio_attached = False

    with tempfile.TemporaryDirectory(prefix="replace_render_") as tmp:
        work = Path(tmp)
        clips: list[str] = []
        for i, _scene in enumerate(scenes):
            dur = float(script["scenes"][i].get("duration_seconds") or 3.0)
            dur = max(1.2, min(dur, 30.0))
            frame = render_scene_frame(skill_id, project, script, i)
            hi = frame.resize((int(W * RENDER_SCALE), int(H * RENDER_SCALE)), Image.LANCZOS)
            still = work / f"still_{i:02d}.png"
            hi.save(still, "PNG")

            frames = max(24, int(round(dur * 30)))
            zoom_step = 0.08 / frames
            if i % 2 == 0:
                zexpr = f"if(eq(on,1),1.0,min(zoom+{zoom_step:.6f},1.08))"
            else:
                zexpr = f"if(eq(on,1),1.08,max(zoom-{zoom_step:.6f},1.0))"
            fade = 0.14
            vf = (
                f"zoompan=z='{zexpr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={frames}:s={W}x{H}:fps=30,format=yuv420p,"
                f"fade=t=in:st=0:d={fade},fade=t=out:st={max(0.0, dur - fade):.3f}:d={fade}"
            )
            clip = work / f"clip_{i:02d}.mp4"
            _run_ffmpeg(
                [
                    ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(still),
                    "-vf", vf,
                    "-frames:v", str(frames),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                    "-pix_fmt", "yuv420p", "-an",
                    str(clip),
                ],
                work,
            )
            clips.append(clip.name)

        concat_file = work / "concat.txt"
        concat_file.write_text("\n".join(f"file '{name}'" for name in clips), encoding="utf-8")
        silent = work / "silent.mp4"
        _run_ffmpeg(
            [
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", concat_file.name,
                "-c", "copy", "-movflags", "+faststart",
                str(silent),
            ],
            work,
        )

        if audio_path is not None and Path(audio_path).is_file():
            try:
                mux_audio(silent, Path(audio_path), out_path, pad_short_audio=True)
                audio_attached = probe_has_audio(out_path)
            except RenderError:
                audio_attached = False
        if not audio_attached:
            shutil.copyfile(silent, out_path)

    if not out_path.is_file() or out_path.stat().st_size < 1024:
        raise RenderError("Render finished but the video file is missing.")
    return audio_attached
