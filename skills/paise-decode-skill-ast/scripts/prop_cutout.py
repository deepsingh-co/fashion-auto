#!/usr/bin/env python3
"""External props: ready-to-copy ChatGPT / Gemini image prompts, and clean cut-outs of the images.

  prop_cutout.py prompts PLAN.json OUT.md        list every "image" item that has no file yet (or "prompt" set)
                                                   and write one copy-paste prompt per prop
  prop_cutout.py cutout IN_IMAGE OUT.png [--rembg-python PATH] [--size 1200]
                                                   remove the background (rembg, local), trim, pad, max side --size
What stays in code: cards, boards, charts, counters, badges, pills, barriers, coins, notes, blob mascots,
simple people and isometric blocks. What gets a prompt: anything with real detail (a petrol pump, a
coaching building, a car, a shop front, a phone in a hand, a specific character, food, a machine).
"""
import argparse, json, os, subprocess, sys
from pathlib import Path

STYLE = ("Style: clean 2.5D vector illustration, soft gradient shading (light from the top-left), rounded friendly "
         "shapes, no outlines or very thin dark outlines, matte finish, gentle ambient occlusion, colours: warm cream "
         "#F1EBE6, orange #F26B21, pink-red #E8265E, sunflower #FDC83F, mint green #2FB36A, indigo #3A2B72. "
         "Like a premium Indian finance-explainer infographic prop. ")
BG = ("Background: perfectly plain pure white (#FFFFFF), no floor, no cast shadow, no text, no watermark, no border, "
      "the whole object fully inside the frame with 10% empty margin on every side, so it can be cut out cleanly.")
ANGLE = {'front': 'Camera: straight front view, eye level.', 'iso': 'Camera: isometric 3/4 view from above (30 degrees), like a game asset.',
         'side': 'Camera: clean side profile.', 'top': 'Camera: top-down view.'}


def prompt_for(it):
    what = it.get('prompt') or it.get('label') or it.get('name') or 'prop'
    ang = ANGLE.get(it.get('angle', 'iso' if it.get('kind') in ('building', 'vehicle', 'place') else 'front'), ANGLE['front'])
    return (f"Create one single isolated prop: {what}. " + STYLE + ang + ' ' + BG +
            " Square image, 2048x2048.")


def cmd_prompts(plan, out):
    P = json.loads(Path(plan).read_text(encoding='utf-8')); base = Path(plan).parent
    rows = []
    for si, sc in enumerate(P.get('scenes', [])):
        for it in sc.get('items', []):
            if it.get('type') != 'image':
                continue
            src = it.get('src', '')
            have = src and ((base / 'comp' / src).exists() or (base / src).exists())
            if have and not it.get('prompt'):
                continue
            rows.append((si + 1, it, src, have))
    lines = ['# Prop images to generate (ChatGPT or Gemini, free tier is fine)', '',
             'Copy one prompt into ChatGPT (image) or Gemini, download the PNG, save it with the file name shown,',
             'then run:  `python scripts/preel.py cutout PROJECT IMAGE_PATH NAME`  (cuts the background out and puts it in comp/assets/img/).', '']
    if not rows:
        lines.append('_No external props needed: everything in this plan is drawn in code._')
    for n, (si, it, src, have) in enumerate(rows, 1):
        name = Path(src).stem if src else (it.get('name') or f'prop{n}')
        lines += [f'## {n}. {name}  (shot {si}){"  — file already there, prompt kept for a re-make" if have else ""}', '',
                  f'Save as: `{name}.png`', '', '```text', prompt_for(it), '```', '']
    Path(out).write_text('\n'.join(lines), encoding='utf-8')
    print(f'{len(rows)} prop prompt(s) -> {out}')


def rembg_python(arg):
    cands = [arg, os.environ.get('PAISA_REMBG_PY')]
    envf = Path.home() / '.paisa-reels' / 'env.json'
    if envf.exists():
        cands.append(json.loads(envf.read_text()).get('rembg_python'))
    for c in cands:
        if c and Path(c).exists():
            return c
    sys.exit('rembg not found: run  python scripts/setup.py --install --rembg  (or set PAISA_REMBG_PY)')


CUT = r'''
import sys
from rembg import remove
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGBA")
out = remove(im)
a = out.split()[-1].point(lambda v: 0 if v < 12 else v)
out.putalpha(a)
bb = out.getbbox()
out = out.crop(bb)
s = int(sys.argv[3]); w, h = out.size; k = min(1.0, s / max(w, h))
out = out.resize((max(1, int(w * k)), max(1, int(h * k))), Image.LANCZOS)
pad = int(max(out.size) * 0.04)
canvas = Image.new("RGBA", (out.size[0] + 2 * pad, out.size[1] + 2 * pad), (0, 0, 0, 0)); canvas.paste(out, (pad, pad), out)
canvas.save(sys.argv[2]); print("cut-out ->", sys.argv[2], canvas.size)
'''


def cmd_cutout(src, dst, rp, size):
    py = rembg_python(rp); Path(dst).parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([py, '-I', '-c', CUT, str(Path(src).resolve()), str(Path(dst).resolve()), str(size)])
    sys.exit(r.returncode)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('cmd', choices=['prompts', 'cutout']); ap.add_argument('a'); ap.add_argument('b')
    ap.add_argument('--rembg-python'); ap.add_argument('--size', type=int, default=1200)
    a = ap.parse_args()
    cmd_prompts(a.a, a.b) if a.cmd == 'prompts' else cmd_cutout(a.a, a.b, a.rembg_python, a.size)


if __name__ == '__main__':
    main()
