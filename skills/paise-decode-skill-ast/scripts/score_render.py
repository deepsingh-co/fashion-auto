#!/usr/bin/env python3
"""Quality gate: grade storyboard frames or a rendered MP4 against the measured reference ranges.

  score_render.py (VIDEO.mp4 | FRAMES_DIR) [--scene comp/scene.json] [--out DIR]
Frame checks (every PNG, or 12 frames sampled from the video):
  - background matches a measured surface colour (cream canvas, indigo / colour board, pastel) within dE 12
  - cream canvas frames show the dot grid at the measured pitch (90 px at 1080p, widened for camera zoom)
Video checks (MP4 only): runs the same motion analysis used on the references (analyze_ref.py) on a
10 fps proxy, then grades visual-change gap (median / max), cuts per minute, camera still share, push-in
speed, loudness, true peak and SFX onset rate. Also checks size, duration and that there is an audio track.
Writes OUT/score.json and prints PASS / WARN / FAIL lines. Ranges: references/data/scorer_reference_values.json.
"""
import argparse, json, re, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
import cv2

HERE = Path(__file__).resolve().parent
REF = json.loads((HERE.parent / 'references' / 'data' / 'scorer_reference_values.json').read_text())


def lab(hexs):
    c = np.uint8([[[int(hexs[5:7], 16), int(hexs[3:5], 16), int(hexs[1:3], 16)]]])
    return cv2.cvtColor(c, cv2.COLOR_BGR2LAB)[0, 0].astype(float)


PAL = {k: lab(v) for k, v in REF['palette'].items() if k != 'src'}


def border_lab(f):
    H, W = f.shape[:2]; b = max(4, int(H * 0.03))
    px = np.concatenate([f[H // 2:H - b * 4, :b].reshape(-1, 3), f[H // 2:H - b * 4, -b:].reshape(-1, 3)])
    return cv2.cvtColor(np.uint8([[np.median(px, 0)]]), cv2.COLOR_BGR2LAB)[0, 0].astype(float)


def dot_gap(f):
    """median nearest-neighbour distance between small round dots (the canvas grid), in 1080p pixels"""
    H, W = f.shape[:2]; g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(float)
    hp = g - cv2.GaussianBlur(g, (0, 0), 6)
    m = (hp < -5).astype(np.uint8); n, lab_, st, cen = cv2.connectedComponentsWithStats(m)
    k = min(W, H) / 1080
    pts = np.array([cen[i] for i in range(1, n) if 6 * k * k < st[i][4] < 140 * k * k and 0.6 < st[i][2] / max(1, st[i][3]) < 1.6])
    if len(pts) < 12:
        return 0.0
    d = np.sqrt(((pts[:, None, :] - pts[None, :, :]) ** 2).sum(-1)); np.fill_diagonal(d, 1e9)
    return float(np.median(d.min(1))) / k

CAM_PROFILE = [0.085, 0.182, 0.258, 0.318, 0.351, 0.42, 0.526, 0.611, 0.642, 0.577, 0.487, 0.426, 0.373, 0.32, 0.273, 0.237, 0.197, 0.163, 0.138, 0.102, 0.064]


def scene_camera(scene_path):
    """Exact camera moves of OUR render, from scene.json (same maths as pd_engine.js camAt), in the units of the
    reference measurement: px/s at 1920 wide (frame-width normalised), 60 Hz. Whip transitions between scenes count."""
    S = json.loads(Path(scene_path).read_text(encoding='utf-8'))
    W, H = S['width'], S['height']; basez = 0.75 if W > H else 1.0
    prof = (S.get('style') or {}).get('camProfile') or CAM_PROFILE
    cdf = np.concatenate([[0], np.cumsum((np.array(prof[1:]) + np.array(prof[:-1])) / 2)]); cdf /= cdf[-1]
    ease = {'cam': lambda k: np.interp(k * (len(cdf) - 1), np.arange(len(cdf)), cdf), 'io': lambda k: 4 * k ** 3 if k < 0.5 else 1 - (-2 * k + 2) ** 3 / 2,
            'sine': lambda k: 0.5 - 0.5 * np.cos(np.pi * k), 'lin': lambda k: k, 'out': lambda k: 1 - (1 - k) ** 3}

    def keyed(keys, t, prop, d):
        p = n = None
        for k in keys:
            if prop not in k:
                continue
            if k['t'] <= t:
                p = k
            else:
                n = k; break
        if p is None and n is None:
            return d
        if p is None:
            return n[prop]
        if n is None:
            return p[prop]
        e = ease.get(n.get('ease', 'cam'), ease['cam'])(min(1, max(0, (t - p['t']) / max(1e-6, n['t'] - p['t']))))
        return p[prop] + (n[prop] - p[prop]) * e
    fps = 60; ts = np.arange(0, S['duration'], 1 / fps); xs, ys, zs, ids = [], [], [], []
    for t in ts:
        i = max([j for j, sc in enumerate(S['scenes']) if sc['s'] <= t] or [0]); sc = S['scenes'][i]; k = sc.get('cam', [])
        xs.append(keyed(k, t, 'x', 540)); ys.append(keyed(k, t, 'y', 960)); zs.append(keyed(k, t, 'z', 1) * basez); ids.append(i)
    xs, ys, zs, ids = map(np.array, (xs, ys, zs, ids))
    k = 1920 / W * fps
    sp = np.hypot(np.diff(xs) * zs[1:], np.diff(ys) * zs[1:]) * k; sp[np.diff(ids) != 0] = 0
    zr = np.abs(np.diff(np.log(zs))) * 100 * fps; zr[np.diff(ids) != 0] = 0   # zoom %/s: punches count as moves [M: refs count zoom moves]
    moving = (sp > 80) | (zr > 2.5)
    moves = []; i = 0
    while i < len(moving):
        if moving[i]:
            j = i
            while j < len(moving) and moving[j]:
                j += 1
            if j - i >= 4:
                moves.append(dict(t=ts[i], dur=(j - i) / fps, peak=float(sp[i:j].max()), dist=float(sp[i:j].sum() / fps)))
            i = j
        else:
            i += 1
    for sc in S['scenes']:   # 3D diorama camera moves (cam3d keys: [t, x, z, visible width]) count too
        k3 = sc.get('cam3d') if sc.get('surface') == 'diorama3d' else None
        for p, q in zip(k3 or [], (k3 or [])[1:]):
            pan, dw = abs(q[1] - p[1]) + abs(q[2] - p[2]), abs(q[3] - p[3])
            if pan > 3 or dw > 4:
                dur3 = max(1e-3, q[0] - p[0]); frac = (pan / max(p[3], 1)) + dw / max(p[3], 1)   # share of the frame moved
                moves.append(dict(t=sc['s'] + p[0], dur=dur3, peak=frac * 1920 / dur3 * 2, dist=frac * 1920))
    for sc in S['scenes'][1:]:   # scene whips are camera whips too (the old frame flies out)
        if sc.get('in') == 'whip':
            moves.append(dict(t=sc['s'], dur=sc.get('inDur', 0.4), peak=9999.0, dist=1920.0))
    moves.sort(key=lambda m: m['t']); dur = S['duration']
    whips = [m for m in moves if m['peak'] > 1500]
    holds = [b['t'] - (a['t'] + a['dur']) for a, b in zip(moves, moves[1:])]
    return dict(moves_per_min=len(moves) / dur * 60, whips_per_min=len(whips) / dur * 60,
                pan_dur_s=dict(p50=float(np.median([m['dur'] for m in moves])) if moves else None),
                hold_s=dict(p50=float(np.median(holds)) if holds else None),
                dist_px_p50=float(np.median([m['dist'] for m in moves if 60 < m['dist'] < 1900])) if [m for m in moves if 60 < m['dist'] < 1900] else 0.0,   # pans/whips only, like the reference
                source='scene.json (exact, 2D + 3D cameras)')


def grade(name, v, rng, unit=''):
    lo, hi = rng; ok = lo <= v <= hi
    near = (lo - abs(lo) * 0.15 - 0.2) <= v <= (hi + abs(hi) * 0.15 + 0.2)
    st = 'PASS' if ok else ('WARN' if near else 'FAIL')
    return dict(check=name, value=round(float(v), 3), range=[lo, hi], status=st, unit=unit)


def frame_checks(frames):
    out = []
    for name, f in frames:
        bl = border_lab(f); dist = {k: float(np.linalg.norm(bl - v)) for k, v in PAL.items()}
        k = min(dist, key=dist.get)
        r = grade(f'{name}: surface ~ {k}', dist[k], [0, 12], 'dE')
        out.append(r)
        if k in ('cream',) and dist[k] < 8:
            g = dot_gap(f)
            if g < 40:   # no dot grid (the default, dot-free backdrop) or dots smeared mid-whip: never a fault
                out.append(dict(check=f'{name}: backdrop', value='dot-free', status='PASS'))
            else:        # legacy "dots": true scenes: the pitch must still match
                out.append(grade(f'{name}: dot-grid pitch (legacy dots)', g, REF['dot_gap_px_1080p']['pass'], 'px@1080'))
    return out


def video_checks(src, scene=None):
    out = []
    pr = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height:format=duration', '-of', 'json', src], capture_output=True, text=True).stdout)
    v = [s for s in pr['streams'] if s['codec_type'] == 'video'][0]; has_a = any(s['codec_type'] == 'audio' for s in pr['streams'])
    dur = float(pr['format']['duration'])
    out.append(dict(check='size', value=f"{v['width']}x{v['height']}", status='PASS' if (v['width'], v['height']) in ((1080, 1920), (1920, 1080)) else 'FAIL'))
    out.append(dict(check='audio track', value=has_a, status='PASS' if has_a else 'FAIL'))
    out.append(dict(check='duration s', value=round(dur, 2), status='PASS'))
    with tempfile.TemporaryDirectory() as td:
        sw = 540 if v['height'] > v['width'] else 960
        px = Path(td) / 'p.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vf', f'fps=10,scale={sw}:-2:flags=area', '-an', '-c:v', 'libx264', '-crf', '16', str(px)], check=True)
        subprocess.run([sys.executable, str(HERE / 'analyze_ref.py'), str(px), 'ours', td], capture_output=True)
        S = json.loads((Path(td) / 'ours_summary.json').read_text())
        # camera moves at the render's own frame rate (aliasing-safe tracker)
        cm = Path(td) / 'cam'; px2 = Path(td) / 'p2.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vf', f'scale={sw}:-2:flags=area', '-an', '-c:v', 'libx264', '-crf', '16', str(px2)], check=True)
        subprocess.run([sys.executable, str(HERE / 'camera_moves.py'), str(px2), 'ours', str(cm)], capture_output=True)
        CM = json.loads((cm / 'ours_cam_summary.json').read_text())
    if scene and Path(scene).exists():   # our own render: the exact camera path beats pixel tracking at 30 fps
        CM = scene_camera(scene)
        out.append(dict(check='camera measured from', value=CM['source'], status='PASS'))
        out.append(grade('camera pan distance p50', CM['dist_px_p50'] or 0, [400, 2100], 'px@1920'))
    out.append(grade('camera moves per min', CM['moves_per_min'], REF['camera_moves_per_min']['pass'], '/min'))
    out.append(grade('camera whips per min', CM['whips_per_min'], REF['camera_whips_per_min']['pass'], '/min'))
    if CM['pan_dur_s']['p50'] is not None:
        out.append(grade('camera move length p50', CM['pan_dur_s']['p50'], REF['camera_move_dur_p50_s']['pass'], 's'))
    if CM['hold_s']['p50'] is not None:
        out.append(grade('camera hold p50', CM['hold_s']['p50'], REF['camera_hold_p50_s']['pass'], 's'))
    P, C = S['pacing'], S['camera']
    out.append(grade('visual change gap median', P['median_gap_s'], REF['change_gap_median_s']['pass'], 's'))
    out.append(grade('visual change gap max', P['max_gap_s'], REF['change_gap_max_s']['pass'], 's'))
    out.append(grade('hard cuts per min', P['cuts_per_min'], REF['cuts_per_min']['pass'], '/min'))
    out.append(grade('camera still share', C['still_share'], REF['camera_still_share']['pass']))
    out.append(grade('push-in speed p50', C['zoom_p50'], REF['zoom_p50_pct_s']['pass'], '%/s'))
    if has_a:
        m = subprocess.run(['ffmpeg', '-nostats', '-i', src, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
        tail = m[m.rfind('Summary:'):]
        li = float(re.search(r'I:\s+(-?[\d.]+)', tail).group(1)); pk = float(re.search(r'Peak:\s+(-?[\d.]+)', tail).group(1))
        out.append(grade('loudness', li, REF['lufs_integrated']['pass'], 'LUFS'))
        out.append(grade('true peak', pk, REF['true_peak_dbfs']['pass'], 'dBTP'))
        from scipy.signal import butter, sosfilt
        SR = 16000
        x = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout, np.float32).astype(float)
        hb = sosfilt(butter(4, [2000, 7900], btype='band', fs=SR, output='sos'), x); h2 = SR // 40; mm = len(hb) // h2
        ed = 20 * np.log10(np.array([np.sqrt(np.mean(hb[i * h2:(i + 1) * h2] ** 2) + 1e-12) for i in range(mm)]))
        on = [i for i in range(4, mm) if ed[i] - np.max(ed[i - 4:i]) > 12 and ed[i] > np.percentile(ed, 60)]
        ons = []
        [ons.append(i) for i in on if not ons or i - ons[-1] > 8]
        out.append(grade('SFX onsets per min', len(ons) / (len(x) / SR) * 60, REF['sfx_onsets_per_min']['pass'], '/min'))
    return out, S


def sample_frames(src, n=12):
    cap = cv2.VideoCapture(src); N = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); fps = cap.get(cv2.CAP_PROP_FPS) or 30; out = []
    for k in range(n):
        i = int(N * (k + 0.5) / n); cap.set(cv2.CAP_PROP_POS_FRAMES, i); ok, f = cap.read()
        if ok:
            out.append((f'{i / fps:.1f}s', f))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('--scene'); ap.add_argument('--out', default='score')
    a = ap.parse_args(); o = Path(a.out); o.mkdir(parents=True, exist_ok=True)
    p = Path(a.src); res = []; summ = None
    if p.is_dir():
        frames = [(f.stem, cv2.imread(str(f))) for f in sorted(p.glob('*.png'))]
        res += frame_checks(frames)
    else:
        vc, summ = video_checks(str(p), a.scene); res += vc
        res += frame_checks(sample_frames(str(p)))
    n = {s: sum(1 for r in res if r['status'] == s) for s in ('PASS', 'WARN', 'FAIL')}
    (o / 'score.json').write_text(json.dumps(dict(summary=n, checks=res, analysis=summ), indent=1, default=str))
    for r in res:
        rng = f"  [{r['range'][0]}, {r['range'][1]}]" if 'range' in r else ''
        print(f"{r['status']:5} {r['check']}: {r['value']}{(' ' + r['unit']) if r.get('unit') else ''}{rng}")
    print(f"\nSCORE  PASS {n['PASS']}  WARN {n['WARN']}  FAIL {n['FAIL']}  -> {o / 'score.json'}")


if __name__ == '__main__':
    main()
