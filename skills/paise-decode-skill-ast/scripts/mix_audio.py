#!/usr/bin/env python3
"""Mix SFX cues + music bed (+ the user's voice when it exists) and master it. Runs on EVERY build.

  mix_audio.py SCENE.json SFX_DIR OUT.wav [--voice VOICE.wav] [--lufs auto] [--events extra.json]
Levels are absolute (dBFS before mastering), so the mix works with no voice at all:
  - bed (SFX_DIR/bed.wav, looped): with a voice it sits 22 dB under the voice speech RMS [M: refs 21-26 dB]
    and ducks 3 dB more while the voice talks; without a voice it plays at -24 dBFS RMS.
  - "dark statement switch": in scenes with "impact": true (dark / colour boards) the bed is low-passed
    to 700 Hz and dropped 5 dB for the scene, then opens up again on the next scene.
  - SFX: every cue in scene.json "events" at its gain_db relative to a -6 dBFS hit (+ --events extras).
Master: one linear gain to the target loudness (-14 LUFS with a voice [D, platform]; -16 LUFS without,
so a sparse SFX track is not pumped up [D]) then a soft limiter at -1 dBTP. Prints I / peak and the
cue onsets so they can be checked against the scene times.
"""
import argparse, json, re, subprocess, tempfile
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

SR = 48000


def read(p):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(p), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def db2(x):
    return 10 ** (x / 20)


def rms(x):
    return float(np.sqrt(np.mean(x ** 2) + 1e-12))


def loudness(path):
    m = subprocess.run(['ffmpeg', '-nostats', '-i', str(path), '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    tail = m[m.rfind('Summary:'):]
    return float(re.search(r'I:\s+(-?[\d.]+)', tail).group(1)), float(re.search(r'Peak:\s+(-?[\d.inf]+)', tail).group(1))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('scene'); ap.add_argument('sfx'); ap.add_argument('out')
    ap.add_argument('--voice'); ap.add_argument('--lufs', default='auto'); ap.add_argument('--events')
    ap.add_argument('--bed-db', type=float, default=-22.0)
    a = ap.parse_args()
    S = json.loads(Path(a.scene).read_text(encoding='utf-8')); dur = float(S['duration']); n = int(dur * SR)
    sfx = {p.stem: read(p) for p in Path(a.sfx).glob('*.wav')}
    v = None
    if a.voice and Path(a.voice).exists():
        v = read(a.voice)[:n]; v = np.pad(v, (0, n - len(v)))
    bed = sfx['bed']; bed = np.tile(bed, int(np.ceil(n / len(bed))))[:n]
    t = np.arange(n) / SR
    if v is not None:
        hop = SR // 20; fr = n // hop
        vdb = 20 * np.log10(np.array([rms(v[i * hop:(i + 1) * hop]) for i in range(fr)]) + 1e-9)
        vmed = np.median(vdb[vdb > np.percentile(vdb, 40)]); v_rms = 10 ** (vmed / 20)
        talk = np.repeat((vdb > vmed - 12).astype(float), hop); talk = np.pad(talk, (0, n - len(talk)))[:n]
        talk = np.convolve(talk, np.ones(SR // 5) / (SR // 5), mode='same')
        bed = bed * (v_rms * db2(a.bed_db) / rms(bed)) * db2(-3 * talk)
        hit_ref = v_rms * db2(4)             # SFX hits sit around the voice level at gain 0
    else:
        bed = bed * (db2(-24) / rms(bed))
        hit_ref = db2(-6)
    # dark statement switch: low-pass + duck the bed inside impact scenes
    lpf = sosfilt(butter(2, 700, btype='low', fs=SR, output='sos'), bed)
    mask = np.zeros(n)
    for sc in S.get('scenes', []):
        if sc.get('impact'):
            i0, i1 = int(sc['s'] * SR), int(sc['e'] * SR); mask[i0:i1] = 1
    mask = np.convolve(mask, np.ones(SR // 10) / (SR // 10), mode='same')
    bed = bed * (1 - mask) + lpf * db2(-5) * mask
    bed *= np.clip((dur - t) / 1.2, 0, 1) * np.clip(t / 0.4, 0, 1)
    mix = bed.copy() + (v if v is not None else 0)
    ev = list(S.get('events', []))
    if a.events:
        ev += json.loads(Path(a.events).read_text())
    used = 0
    for e in ev:
        x = sfx.get(e['sfx'])
        if x is None:
            continue
        i = int(e['t'] * SR)
        if i >= n or i < 0:
            continue
        seg = x[:n - i] / (np.max(np.abs(x)) + 1e-9) * hit_ref * db2(e.get('gain_db', -12))
        mix[i:i + len(seg)] += seg; used += 1
    target = (-14.0 if v is not None else -16.0) if a.lufs == 'auto' else float(a.lufs)
    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / 'raw.wav'
        m0 = (mix / max(1.0, np.max(np.abs(mix)) / 0.99)).astype(np.float32)
        wavfile.write(raw, SR, np.stack([m0, m0], 1))          # measure as stereo, like the output
        li, _ = loudness(raw)
        g = db2(target - li); y = mix / max(1.0, np.max(np.abs(mix)) / 0.99) * g
        # soft limiter (tanh knee above -3 dBFS, ceiling -1 dBTP)
        ceil = db2(-1.0); knee = db2(-3.0)
        ab = np.abs(y); over = ab > knee
        y[over] = np.sign(y[over]) * (knee + (ceil - knee) * np.tanh((ab[over] - knee) / (ceil - knee)))
        lim_share = float(np.mean(over)) * 100
        st = np.stack([y, y], 1).astype(np.float32)
        wavfile.write(a.out, SR, st)
    li, pk = loudness(a.out)
    print(f"mix -> {a.out}  {'voice + ' if v is not None else 'NO VOICE: '}bed + {used} sfx cues  I {li:.1f} LUFS  peak {pk:.1f} dBFS  (gain {20 * np.log10(g):+.1f} dB, limiter touched {lim_share:.2f} % of samples)")


if __name__ == '__main__':
    main()
