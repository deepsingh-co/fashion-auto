#!/usr/bin/env python3
"""Measure a reference explainer video (study only: frames never leave the analysis folder).

  analyze_ref.py PROXY.mp4 NAME OUT_DIR [--key 431] [--fps 10] [--src-w 3840]
PROXY = a small copy of the reference (e.g. 960x540 at 10 fps, made with ffmpeg) so the whole video
can be measured quickly. Writes into OUT_DIR:
  NAME_frames.csv     per frame: t, diff, cut, cam_dx, cam_dy (px/s at 1920x1080), zoom (%/s), inliers,
                      background class, mean L*, saturation, border colour
  NAME_seconds.csv    per second: camera speed, zoom, still flag, background class
  NAME_summary.json   pacing (visual changes, cuts, gaps), camera (pan/zoom percentiles, still share),
                      background share + palettes per class
  NAME_grid_10s.jpg   contact sheet of the whole video, one frame per 10 s
  NAME_key_1fps.jpg / NAME_key_5fps.jpg  strips around --key seconds
Camera motion = similarity transform (translation + scale) fitted with RANSAC to sparse optical-flow
features. On a dot-grid canvas the dots are ideal features, so pans and push-ins measure well; on flat
backgrounds with no texture the frame is marked "unreliable" (inliers < 12) and left out.
"""
import argparse, csv, json
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw


def bg_class(lab_border):
    L, a, b = lab_border
    if L < 30:
        return 'dark_indigo' if b < -8 else 'dark_slate'
    if L > 84 and b >= 3 and a < 12:
        return 'cream'
    if L > 80 and (b < 3 or a >= 6):
        return 'pastel'
    return 'scene'          # illustrated / isometric / photo-like set


def hexc(rgb):
    return '#%02X%02X%02X' % tuple(int(v) for v in rgb)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('proxy'); ap.add_argument('name'); ap.add_argument('out')
    ap.add_argument('--key', type=float, default=None); ap.add_argument('--fps', type=float, default=10)
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(a.proxy); fps = cap.get(cv2.CAP_PROP_FPS) or a.fps
    rows, prev_g, prev_hist, thumbs = [], None, None, {}
    fi = 0
    border_by_class = {}
    while True:
        ok, f = cap.read()
        if not ok:
            break
        t = fi / fps; Hh, Ww = f.shape[:2]
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)            # track on the full 960 proxy (dots stay > 2 px)
        GW, GH = g.shape[1], g.shape[0]
        hsv = cv2.cvtColor(cv2.resize(f, (240, 135)), cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [30, 16], [0, 180, 0, 256]); cv2.normalize(hist, hist)
        lab = cv2.cvtColor(f, cv2.COLOR_BGR2LAB).astype(float)
        bw = int(Hh * 0.06)
        border = np.concatenate([lab[:bw].reshape(-1, 3), lab[:, :int(Ww * 0.04)].reshape(-1, 3), lab[:, -int(Ww * 0.04):].reshape(-1, 3)])
        bl = np.median(border, 0); Lb, ab, bb = bl[0] * 100 / 255, bl[1] - 128, bl[2] - 128
        cls = bg_class((Lb, ab, bb))
        brgb = np.median(np.concatenate([f[:bw].reshape(-1, 3), f[:, :int(Ww * 0.04)].reshape(-1, 3)]), 0)[::-1]
        border_by_class.setdefault(cls, []).append(brgb)
        r = dict(t=round(t, 2), diff=0.0, resid=0.0, hist=1.0, cam_dx=0.0, cam_dy=0.0, zoom=0.0, inliers=0, bg=cls,
                 L=round(float(lab[..., 0].mean() * 100 / 255), 1), sat=round(float(cv2.cvtColor(f, cv2.COLOR_BGR2HSV)[..., 1].mean() / 255), 3),
                 border=hexc(brgb))
        if prev_g is not None:
            r['diff'] = round(float(np.mean(cv2.absdiff(g, prev_g))), 2)
            r['resid'] = r['diff']
            r['hist'] = round(float(cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CORREL)), 3)
            p0 = cv2.goodFeaturesToTrack(prev_g, 700, 0.01, 8)
            if p0 is not None and len(p0) >= 12:
                p1, st, _ = cv2.calcOpticalFlowPyrLK(prev_g, g, p0, None, winSize=(21, 21), maxLevel=3)
                good = st.ravel() == 1
                if good.sum() >= 12:
                    M, inl = cv2.estimateAffinePartial2D(p0[good], p1[good], method=cv2.RANSAC, ransacReprojThreshold=1.5)
                    if M is not None:
                        n_in = int(inl.sum()); s = float(np.hypot(M[0, 0], M[1, 0]))
                        r['inliers'] = n_in
                        # translation of the image centre (so a pure zoom about the centre reads 0 pan)
                        cx, cy = GW / 2, GH / 2
                        if n_in >= 12:   # motion-compensated residual: what changed beyond the camera move
                            wp = cv2.warpAffine(prev_g, M, (GW, GH), flags=cv2.INTER_LINEAR, borderValue=-1)
                            valid = cv2.warpAffine(np.ones_like(prev_g), M, (GW, GH)) > 0
                            r['resid'] = round(float(np.mean(cv2.absdiff(g, wp)[valid])), 2)
                        dx = M[0, 0] * cx + M[0, 1] * cy + M[0, 2] - cx; dy = M[1, 0] * cx + M[1, 1] * cy + M[1, 2] - cy
                        k = 1920 / GW * fps           # px per frame at 480 wide -> px/s at 1920 wide
                        # camera moves opposite to content
                        r['cam_dx'] = round(float(-dx * k), 1); r['cam_dy'] = round(float(-dy * k), 1)
                        r['zoom'] = round(float((s - 1) * 100 * fps), 2)
        if fi % int(fps * 10) == 0:
            thumbs[int(t)] = cv2.resize(f, (320, 180))
        if a.key is not None and abs(t - a.key) <= 15:
            thumbs[('k', round(t, 1))] = cv2.resize(f, (320, 180))
        rows.append(r); prev_g, prev_hist = g, hist; fi += 1
    dur = fi / fps
    with open(out / f'{a.name}_frames.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[-1].keys())); w.writeheader(); w.writerows(rows)

    z = np.array([r['zoom'] for r in rows]); kz = max(1, int(fps / 2))
    zs = np.convolve(z, np.ones(kz) / kz, mode='same')
    for r, v in zip(rows, zs):
        r['zoom_s'] = round(float(v), 2)
    D = np.array([r['diff'] for r in rows]); Hc = np.array([r['hist'] for r in rows])
    # hard cut = colour histogram break or very large frame difference in one step
    cut = (Hc < 0.55) | (D > 28)
    # visual change event = anything new appearing / moving beyond the camera drift (merge within 0.5 s)
    R = np.array([r['resid'] for r in rows])
    ev_mask = R > 2.0
    events, last = [], -9
    for i, m in enumerate(ev_mask):
        if m and rows[i]['t'] - last > 0.5:
            events.append(rows[i]['t'])
        if m:
            last = rows[i]['t']
    cuts, lastc = [], -9
    for i, m in enumerate(cut):
        if m and rows[i]['t'] - lastc > 0.4:
            cuts.append(rows[i]['t']); lastc = rows[i]['t']
    gaps = np.diff([0] + events + [dur]) if events else np.array([dur])
    # per second camera table (reliable frames only)
    secs = []
    for s in range(int(dur)):
        rr = [r for r in rows if s <= r['t'] < s + 1 and r['inliers'] >= 12 and r['hist'] > 0.55]
        if len(rr) < 4:
            secs.append(dict(s=s, reliable=0)); continue
        dx = np.median([r['cam_dx'] for r in rr]); dy = np.median([r['cam_dy'] for r in rr]); z = np.median([r['zoom_s'] for r in rr])
        sp = float(np.hypot(dx, dy))
        bgs = [r['bg'] for r in rows if s <= r['t'] < s + 1]
        secs.append(dict(s=s, reliable=1, pan=round(sp, 1), dx=round(float(dx), 1), dy=round(float(dy), 1), zoom=round(float(z), 2),
                         still=int(sp < 4 and abs(z) < 0.3), bg=max(set(bgs), key=bgs.count)))
    with open(out / f'{a.name}_seconds.csv', 'w', newline='') as fh:
        keys = ['s', 'reliable', 'pan', 'dx', 'dy', 'zoom', 'still', 'bg']
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); [w.writerow({k: x.get(k, '') for k in keys}) for x in secs]
    rel = [x for x in secs if x['reliable']]
    moving = [x for x in rel if not x['still']]
    pans = np.array([x['pan'] for x in moving]) if moving else np.zeros(1)
    zooms = np.array([abs(x['zoom']) for x in moving if abs(x['zoom']) >= 0.3]) if moving else np.zeros(1)
    vert = [x for x in moving if abs(x['dy']) > abs(x['dx'])]
    bg_share = {}
    for r in rows:
        bg_share[r['bg']] = bg_share.get(r['bg'], 0) + 1
    pal = {}
    for k, v in border_by_class.items():
        v = np.array(v, np.float32)
        if len(v) >= 3:
            crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5)
            kk = min(4, len(v))
            _, lab_, cen = cv2.kmeans(v, kk, None, crit, 3, cv2.KMEANS_PP_CENTERS)
            cnt = np.bincount(lab_.ravel(), minlength=kk)
            pal[k] = [dict(hex=hexc(cen[i]), share=round(float(cnt[i] / cnt.sum()), 3)) for i in np.argsort(-cnt)]
    summ = dict(
        name=a.name, duration=round(dur, 2), fps_analysed=fps,
        camera_coverage=round(len([x for x in secs if x['reliable']]) / max(1, len(secs)), 3),
        pacing=dict(visual_changes=len(events), changes_per_min=round(len(events) / dur * 60, 1),
                    median_gap_s=round(float(np.median(gaps)), 2), p90_gap_s=round(float(np.percentile(gaps, 90)), 2),
                    max_gap_s=round(float(gaps.max()), 2), hard_cuts=len(cuts), cuts_per_min=round(len(cuts) / dur * 60, 1),
                    median_shot_s=round(float(np.median(np.diff([0] + cuts + [dur]))), 2)),
        camera=dict(reliable_seconds=len(rel), still_share=round(1 - len(moving) / max(1, len(rel)), 3),
                    pan_p50=round(float(np.median(pans)), 1), pan_p90=round(float(np.percentile(pans, 90)), 1),
                    zoom_p50=round(float(np.median(zooms)) if len(zooms) else 0, 2),
                    zoom_p90=round(float(np.percentile(zooms, 90)) if len(zooms) else 0, 2),
                    zoom_seconds_share=round(len(zooms) / max(1, len(moving)), 3),
                    vertical_share=round(len(vert) / max(1, len(moving)), 3),
                    note='px/s measured at 1920x1080; zoom %/s; seconds with <4 px/s pan and <0.3 %/s zoom count as still'),
        backgrounds={k: round(v / len(rows), 3) for k, v in sorted(bg_share.items(), key=lambda x: -x[1])},
        palettes=pal, cuts=cuts, events=events)
    (out / f'{a.name}_summary.json').write_text(json.dumps(summ, indent=1))

    # contact sheets
    def sheet(items, cols, path, label):
        if not items:
            return
        tw, th = 320, 180; rows_n = (len(items) + cols - 1) // cols
        im = Image.new('RGB', (cols * tw, rows_n * (th + 18)), (20, 20, 20)); d = ImageDraw.Draw(im)
        for i, (lab_, fr) in enumerate(items):
            x, y = (i % cols) * tw, (i // cols) * (th + 18)
            im.paste(Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)), (x, y + 18)); d.text((x + 4, y + 3), label(lab_), fill=(240, 220, 120))
        im.save(path, quality=85)
    grid = [(k, v) for k, v in thumbs.items() if isinstance(k, int)]
    sheet(sorted(grid), 8, out / f'{a.name}_grid_10s.jpg', lambda k: f'{k // 60}:{k % 60:02d}')
    if a.key is not None:
        ks = sorted((k[1], v) for k, v in thumbs.items() if isinstance(k, tuple))
        sheet([(t, v) for t, v in ks if abs(t - round(t)) < 0.05], 8, out / f'{a.name}_key_1fps.jpg', lambda t: f'{t:.1f}s')
        sheet([(t, v) for t, v in ks if abs(t - a.key) <= 4 and int(round(t * 10)) % 2 == 0], 8, out / f'{a.name}_key_5fps.jpg', lambda t: f'{t:.1f}s')
    print(json.dumps({k: summ[k] for k in ('pacing', 'camera', 'backgrounds')}, indent=1))


if __name__ == '__main__':
    main()
