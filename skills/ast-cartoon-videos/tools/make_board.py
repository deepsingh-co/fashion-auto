#!/usr/bin/env python3
"""ast-cartoon-videos · storyboard sheet: the frames rendered by `BOARD=1 bash tools/render.sh` (the film's
<Name>Storyboard composition: one real frame per production-sheet row) with row, time and the spoken words under each.
   python3 tools/make_board.py --short r36_never_stop --words examples/r36/words_hi.json --out storyboard.jpg
Needs Pillow."""
import argparse, glob, json, os, re
from PIL import Image, ImageDraw, ImageFont
p = argparse.ArgumentParser(); p.add_argument("--short", default="r36_never_stop"); p.add_argument("--words"); p.add_argument("--out", default="storyboard.jpg"); p.add_argument("--title", default="storyboard"); p.add_argument("--fps", type=int, default=30); a = p.parse_args()
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); eng = os.path.join(root, "engine")
board = re.findall(r'\{ row: "([^"]+)", f: (\d+) \}', open(os.path.join(eng, "shorts", a.short, "layout.ts")).read())
frames = sorted(glob.glob(os.path.join(eng, "out", "board", "*.png")))
words = json.load(open(a.words)) if a.words else []
def said(f):
    if not words: return ""
    ln = max((w["line"] for w in words if w["f0"] <= f + 6), default=1); return " ".join(w["t"] for w in words if w["line"] == ln)
def font(s):
    for f in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        if os.path.exists(f): return ImageFont.truetype(f, s)
    return ImageFont.load_default()
TW, TH, COLS, PAD, CAP = 270, 480, 7, 12, 104; rows = (len(frames) + COLS - 1) // COLS
sheet = Image.new("RGB", (COLS * (TW + PAD) + PAD, rows * (TH + CAP + PAD) + PAD + 60), "#1d1a22"); d = ImageDraw.Draw(sheet); d.text((PAD, 16), a.title, fill="#FFDD00", font=font(28))
for i, (pth, (row, f)) in enumerate(zip(frames, board)):
    f = int(f); x = PAD + (i % COLS) * (TW + PAD); y = 60 + PAD + (i // COLS) * (TH + CAP + PAD)
    sheet.paste(Image.open(pth).convert("RGB").resize((TW, TH)), (x, y)); d.rectangle([x, y + TH, x + TW, y + TH + CAP], fill="#2a2630")
    d.text((x + 8, y + TH + 6), f"#{row}  {f / a.fps:05.2f}s  (f{f})", fill="#FFDD00", font=font(19)); line, out = "", []
    for w in said(f).split():
        if len(line) + len(w) > 30: out.append(line); line = ""
        line += w + " "
    out.append(line)
    for k, l in enumerate(out[:4]): d.text((x + 8, y + TH + 32 + k * 19), l, fill="#ffffff", font=font(16))
sheet.save(a.out, quality=90); print("→", a.out, sheet.size)
