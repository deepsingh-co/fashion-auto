#!/usr/bin/env python3
"""Storyboard of REAL frames: one still per shot, taken after the shot's last entrance has settled.

  storyboard.py COMP_DIR OUT_DIR [--npx PATH]
Uses `npx hyperframes snapshot` (no render). Writes
  OUT_DIR/storyboard.png   contact sheet: shot no., time range, scene type, camera move, on-screen text
  OUT_DIR/storyboard.md    the same as a table: shot | time | scene type | camera move | props | on-screen text
  OUT_DIR/frames/          the raw stills (the scorer can grade them)
The user must OK this before any render (preel.py render checks the approval hash).
"""
import argparse, json, math, os, re, shutil, subprocess, sys, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FONTS = Path(__file__).resolve().parent.parent / 'fonts'


def font(sz, bold=True):
    try:
        return ImageFont.truetype(str(FONTS / ('Poppins-700.ttf' if bold else 'Poppins-500.ttf')), sz)
    except Exception:
        return ImageFont.load_default()


def strip(s):
    return re.sub(r'[*\[\]~]', '', s or '')


def cam_move(sc):
    if sc.get('surface') == 'diorama3d':
        k = sc.get('cam3d', [])
        if len(k) < 2:
            return '3D iso camera, slow creep-in'
        mv = []
        for p, q in zip(k, k[1:]):
            if abs(q[1] - p[1]) + abs(q[2] - p[2]) > 3:
                mv.append('3D pan')
            if abs(q[3] - p[3]) > 2:
                mv.append('3D zoom ' + ('in' if q[3] < p[3] else 'out'))
        return '3D iso: ' + (', '.join(mv) or 'creep-in') + ', tilt-shift'
    k = sc.get('cam', [])
    if len(k) < 2:
        return 'slow push-in + float'
    parts = []
    for p, q in zip(k, k[1:]):
        dx, dy, dz = q['x'] - p['x'], q['y'] - p['y'], q.get('z', 1) - p.get('z', 1)
        dt = max(1e-3, q['t'] - p['t']); sp = math.hypot(dx, dy) / dt
        if sp > 1400:
            parts.append('WHIP ' + ('down' if abs(dy) > abs(dx) and dy > 0 else 'up' if abs(dy) > abs(dx) else 'right' if dx > 0 else 'left'))
        elif math.hypot(dx, dy) > 150:
            parts.append('glide ' + ('down' if abs(dy) > abs(dx) and dy > 0 else 'up' if abs(dy) > abs(dx) else 'right' if dx > 0 else 'left'))
        if abs(dz) > 0.08:
            parts.append(('push-in' if dz > 0 else 'pull-out') + f' {p.get("z", 1):.2f}->{q.get("z", 1):.2f}')
    return ', '.join(parts) or 'slow push-in + float'


def on_screen(sc, S, tt=None):
    out = []
    for it in sc.get('items', []):
        if tt is not None and (it.get('at', 0) > tt + 0.01 or (it.get('out') is not None and it['out'] < tt)):
            continue
        for k in ('text', 'line2', 'title', 'sub', 'label'):
            if it.get(k):
                out.append(strip(str(it[k])))
        if it['type'] == 'number':
            out.append(f"{it.get('prefix', '₹')}{it['value']:,}{(' ' + it['unit']) if it.get('unit') else ''}")
        if it['type'] == 'math':
            out += [f"{r['k']} {r['v']:,}" for r in it.get('rows', [])]
    for sb in S.get('subs', []):
        if sc['s'] <= sb['s'] < sc['e'] and (tt is None or sb['s'] <= tt):
            out.append('sub: ' + sb['text'])
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('comp'); ap.add_argument('out'); ap.add_argument('--npx')
    a = ap.parse_args()
    comp, out = Path(a.comp).resolve(), Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    S = json.loads((comp / 'scene.json').read_text(encoding='utf-8'))
    panels = []   # (label, scene, time): one per camera stop of each scene
    for i, sc in enumerate(S['scenes']):
        ts = sc.get('sbs') or [sc.get('sb', (sc['s'] + sc['e']) / 2)]
        for j, t in enumerate(ts):
            panels.append((f"{i + 1}{'abcdefgh'[j] if len(ts) > 1 else ''}", sc, t))
    times = [p[2] for p in panels]
    npx = a.npx or shutil.which('npx.cmd' if os.name == 'nt' else 'npx')
    fr = out / 'frames'
    if fr.exists():
        shutil.rmtree(fr)
    r = subprocess.run([npx, 'hyperframes', 'snapshot', str(comp), '--at', ','.join(f'{t:.3f}' for t in times), '--no-end', '-o', str(fr)], capture_output=True, text=True)
    pngs = sorted(fr.glob('*.png'))
    if len(pngs) < len(times):
        print(r.stdout[-3000:], r.stderr[-3000:]); sys.exit('snapshot failed')
    wide = S['width'] > S['height']
    pw = 600 if wide else 300; ph = int(pw * S['height'] / S['width']); cols = 3 if wide else 5; lab_h = 210
    rows = (len(panels) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * (pw + 18) + 18, 96 + rows * (ph + lab_h + 18)), (247, 243, 238))
    d = ImageDraw.Draw(sheet)
    d.text((18, 18), f"STORYBOARD  ·  {S['aspect']}  ·  {S['duration']:.1f} s  ·  {len(S['scenes'])} shots / {len(panels)} panels  ·  {len(S.get('events', []))} sound cues", fill=(20, 20, 20), font=font(30))
    d.text((18, 58), 'Real frames from the composition (no render). Reply OK to render, or name the shot / prop / text to change.', fill=(110, 102, 99), font=font(18, False))
    md = ['| # | time | scene type | camera move | props | on-screen text |', '|---|---|---|---|---|---|']
    for k, ((lab, sc, tt), p) in enumerate(zip(panels, pngs)):
        x = 18 + (k % cols) * (pw + 18); y = 96 + (k // cols) * (ph + lab_h + 18)
        im = Image.open(p).convert('RGB').resize((pw, ph), Image.LANCZOS); sheet.paste(im, (x, y))
        d.rectangle([x - 1, y - 1, x + pw, y + ph], outline=(210, 200, 190))
        kind = sc.get('surface', 'canvas') + (f" {sc['color']}" if sc.get('color') else '')
        props = ', '.join(sorted({it['type'] for it in sc.get('items', [])}))
        txt = on_screen(sc, S, tt); cm = cam_move(sc)
        d.text((x, y + ph + 8), f"#{lab}  {sc['s']:.1f}–{sc['e']:.1f} s  @{tt:.1f}s  in: {sc.get('in', 'cut')}", fill=(226, 88, 15), font=font(17))
        cl = textwrap.wrap(f"{kind} · cam: {cm}", 40 if not wide else 70)
        for j, ln in enumerate(cl[:2]):
            d.text((x, y + ph + 32 + j * 19), ln, fill=(20, 20, 20), font=font(14))
        d.text((x, y + ph + 72), f"props: {props}", fill=(90, 84, 80), font=font(14, False))
        for j, ln in enumerate(textwrap.wrap(' / '.join(txt), 46 if not wide else 80)[:5]):
            d.text((x, y + ph + 96 + j * 19), ln, fill=(40, 40, 40), font=font(14, False))
        md.append(f"| {lab} @{tt:.1f}s | {sc['s']:.1f}–{sc['e']:.1f} s (in: {sc.get('in', 'cut')}) | {kind} | {cm} | {props} | {' / '.join(txt)} |")
    sheet.save(out / 'storyboard.png')
    (out / 'storyboard.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    print(f'storyboard -> {out / "storyboard.png"} + storyboard.md ({len(S["scenes"])} shots, {len(panels)} panels)')


if __name__ == '__main__':
    main()
