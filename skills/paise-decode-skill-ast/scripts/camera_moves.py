#!/usr/bin/env python3
"""Measure camera MOVES (pans, glides, whips, push-ins) at full frame rate. Study tool for references.

  camera_moves.py PROXY_60FPS.mp4 NAME OUT_DIR [--step 1]
Why a separate tool: at 10 fps a 900 px/s pan moves one dot-grid pitch per frame, so the periodic grid
aliases it to ~0. Here every frame is tracked (60 fps proxy, 960 wide), and each frame's optical flow is
seeded with the previous frame's motion, so fast glides and whips are followed instead of aliased.
Per frame: similarity transform (RANSAC) of the dominant layer -> camera dx, dy (px/s at 1920 wide), zoom %/s.
Moves = runs where pan speed > 80 px/s or |zoom| > 2.5 %/s (smoothed over 5 frames, gaps < 4 frames merged).
Writes NAME_cam_frames.csv, NAME_moves.csv, NAME_cam_summary.json (moves/min, share of time moving, hold
lengths, duration / distance / peak speed percentiles, average normalised speed profile = the easing).
"""
import argparse, csv, json
from pathlib import Path
import numpy as np
import cv2


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('proxy'); ap.add_argument('name'); ap.add_argument('out'); ap.add_argument('--step', type=int, default=1)
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(a.proxy); fps = (cap.get(cv2.CAP_PROP_FPS) or 60) / a.step
    prev, prev_h, rows, guess, fi = None, None, [], np.zeros(2, np.float32), 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        if fi % a.step:
            fi += 1; continue
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY); GH, GW = g.shape
        hsv = cv2.cvtColor(cv2.resize(f, (160, 90)), cv2.COLOR_BGR2HSV)
        h = cv2.calcHist([hsv], [0, 1], None, [30, 16], [0, 180, 0, 256]); cv2.normalize(h, h)
        r = dict(t=round(fi / (fps * a.step), 4), dx=0.0, dy=0.0, zoom=0.0, inl=0, cut=0)
        if prev is not None:
            if cv2.compareHist(prev_h, h, cv2.HISTCMP_CORREL) < 0.55:
                r['cut'] = 1; guess[:] = 0
            else:
                p0 = cv2.goodFeaturesToTrack(prev, 500, 0.01, 7)
                if p0 is not None and len(p0) >= 12:
                    init = (p0 + guess.reshape(1, 1, 2)).astype(np.float32)
                    p1, st, _ = cv2.calcOpticalFlowPyrLK(prev, g, p0, init, winSize=(25, 25), maxLevel=3,
                                                         flags=cv2.OPTFLOW_USE_INITIAL_FLOW,
                                                         criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
                    good = st.ravel() == 1
                    if good.sum() >= 12:
                        M, inl = cv2.estimateAffinePartial2D(p0[good], p1[good], method=cv2.RANSAC, ransacReprojThreshold=1.5)
                        if M is not None and inl.sum() >= 10:
                            s = float(np.hypot(M[0, 0], M[1, 0])); cx, cy = GW / 2, GH / 2
                            mx = M[0, 0] * cx + M[0, 1] * cy + M[0, 2] - cx; my = M[1, 0] * cx + M[1, 1] * cy + M[1, 2] - cy
                            k = 1920 / GW * fps
                            r.update(dx=round(float(-mx * k), 1), dy=round(float(-my * k), 1), zoom=round(float((s - 1) * 100 * fps), 2), inl=int(inl.sum()))
                            guess[:] = (mx, my)
                        else:
                            guess *= 0.5
        rows.append(r); prev, prev_h = g, h; fi += 1
    dur = rows[-1]['t'] if rows else 0
    with open(out / f'{a.name}_cam_frames.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    sp = np.array([np.hypot(r['dx'], r['dy']) for r in rows]); zm = np.array([r['zoom'] for r in rows])
    ker = np.ones(5) / 5; sps = np.convolve(sp, ker, 'same'); zms = np.convolve(zm, ker, 'same')
    cuts = np.array([r['cut'] for r in rows])
    moving = ((sps > 80) | (np.abs(zms) > 2.5)) & (cuts == 0)
    # fill gaps < 4 frames
    m = moving.copy()
    i = 0
    while i < len(m):
        if not m[i]:
            j = i
            while j < len(m) and not m[j]:
                j += 1
            if 0 < i and j < len(m) and j - i < 4:
                m[i:j] = True
            i = j
        else:
            i += 1
    moves, i = [], 0
    while i < len(m):
        if m[i]:
            j = i
            while j < len(m) and m[j]:
                j += 1
            if j - i >= 4:
                seg = slice(i, j); spd = sps[seg]
                dxs = np.array([rows[k]['dx'] for k in range(i, j)]); dys = np.array([rows[k]['dy'] for k in range(i, j)])
                dist = float(np.hypot(dxs.sum(), dys.sum()) / fps)
                zsum = float(zms[seg].sum() / fps)
                kind = 'whip' if spd.max() > 1500 else ('pan' if dist > 60 else 'zoom')
                moves.append(dict(t=rows[i]['t'], dur=round((j - i) / fps, 3), dist_px=round(dist, 1), peak_px_s=round(float(spd.max()), 1),
                                  mean_px_s=round(float(spd.mean()), 1), zoom_pct=round(zsum, 2), dir=('v' if abs(dys.sum()) > abs(dxs.sum()) else 'h'),
                                  t_peak_frac=round(float(np.argmax(spd)) / max(1, j - i - 1), 3), kind=kind,
                                  profile=list(np.interp(np.linspace(0, 1, 21), np.linspace(0, 1, j - i), spd / max(1e-6, spd.max())).round(3))))
            i = j
        else:
            i += 1
    with open(out / f'{a.name}_moves.csv', 'w', newline='') as fh:
        keys = [k for k in moves[0].keys() if k != 'profile'] if moves else ['t']
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); [w.writerow({k: mv[k] for k in keys}) for mv in moves]
    holds = np.diff([mv['t'] for mv in moves]) - np.array([mv['dur'] for mv in moves[:-1]]) if len(moves) > 1 else np.array([dur])
    pans = [mv for mv in moves if mv['kind'] in ('pan', 'whip')]

    def pct(v, q):
        return round(float(np.percentile(v, q)), 2) if len(v) else None
    S = dict(name=a.name, duration=round(dur, 1), fps=fps, coverage=round(float(np.mean([r['inl'] >= 10 or r['cut'] for r in rows])), 3),
             moving_share=round(float(m.mean()), 3), moves=len(moves), moves_per_min=round(len(moves) / dur * 60, 1),
             pans_per_min=round(len(pans) / dur * 60, 1), whips_per_min=round(sum(mv['kind'] == 'whip' for mv in moves) / dur * 60, 1),
             kinds={k: sum(mv['kind'] == k for mv in moves) for k in ('pan', 'whip', 'zoom')},
             pan_dur_s=dict(p25=pct([x['dur'] for x in pans], 25), p50=pct([x['dur'] for x in pans], 50), p75=pct([x['dur'] for x in pans], 75)),
             pan_dist_px=dict(p25=pct([x['dist_px'] for x in pans], 25), p50=pct([x['dist_px'] for x in pans], 50), p75=pct([x['dist_px'] for x in pans], 75), p90=pct([x['dist_px'] for x in pans], 90)),
             pan_peak_px_s=dict(p25=pct([x['peak_px_s'] for x in pans], 25), p50=pct([x['peak_px_s'] for x in pans], 50), p75=pct([x['peak_px_s'] for x in pans], 75), p90=pct([x['peak_px_s'] for x in pans], 90)),
             pan_vertical_share=round(sum(x['dir'] == 'v' for x in pans) / max(1, len(pans)), 3),
             pan_t_peak_frac_p50=pct([x['t_peak_frac'] for x in pans], 50),
             zoom_moves_pct=dict(p50=pct([abs(x['zoom_pct']) for x in moves if x['kind'] == 'zoom'], 50), p90=pct([abs(x['zoom_pct']) for x in moves if x['kind'] == 'zoom'], 90)),
             hold_s=dict(p25=pct(holds, 25), p50=pct(holds, 50), p75=pct(holds, 75), p90=pct(holds, 90)),
             speed_px_s_all_frames=dict(p50=pct(sps[cuts == 0], 50), p75=pct(sps[cuts == 0], 75), p90=pct(sps[cuts == 0], 90), p99=pct(sps[cuts == 0], 99)),
             pan_profile_mean=list(np.mean([x['profile'] for x in pans], 0).round(3)) if pans else [],
             units='px at 1920x1080; speeds px/s; zoom %')
    (out / f'{a.name}_cam_summary.json').write_text(json.dumps(S, indent=1))
    print(json.dumps({k: v for k, v in S.items() if k != 'pan_profile_mean'}, indent=1)); print('profile', S['pan_profile_mean'])


if __name__ == '__main__':
    main()
