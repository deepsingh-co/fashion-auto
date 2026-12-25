"""Professional, non-cartoon sound effects synthesised fresh for every video (no sample library).

In code:  make(name, rng, dur=None) -> stereo float32 array at 48 kHz
CLI demo: python3 sfx.py demo.wav [--seed N]   (writes one of each, spaced out)

Names: whoosh, whoosh_deep, swish, impact, boom, paper, tick, flip, marker, tap, riser, shimmer, heartbeat, zoom
Every call uses random parameters (filter sweeps, lengths, pitches, stereo motion), so no two hits are identical.
"""
import sys, os, argparse
import numpy as np
from scipy.signal import butter, sosfilt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import write_wav

SR = 48000


def _bp(x, f1, f2, o=2):
    f2 = min(f2, SR * 0.45)
    sos = butter(o, [max(20, f1) / (SR / 2), f2 / (SR / 2)], "band", output="sos")
    return sosfilt(sos, x).astype(np.float32)


def _lp(x, fc, o=2):
    sos = butter(o, min(fc, SR * 0.45) / (SR / 2), "low", output="sos")
    return sosfilt(sos, x).astype(np.float32)


def _hp(x, fc, o=2):
    sos = butter(o, fc / (SR / 2), "high", output="sos")
    return sosfilt(sos, x).astype(np.float32)


def _sweep_noise(rng, n, f_start, f_end, q=0.5, blocks=48):
    """Band-passed noise whose centre frequency glides from f_start to f_end (block-wise)."""
    noise = rng.standard_normal(n + 4096).astype(np.float32)
    out = np.zeros(n, np.float32)
    edges = np.linspace(0, n, blocks + 1).astype(int)
    win_len = int(np.diff(edges).max() * 2)
    for k in range(blocks):
        a, b = edges[k], edges[k + 1]
        c = f_start * (f_end / f_start) ** (k / max(1, blocks - 1))
        seg = noise[max(0, a - 2048): b + 2048]
        f = _bp(seg, c * (1 - q * 0.6), c * (1 + q))
        off = a - max(0, a - 2048)
        part = f[off: off + (b - a)]
        out[a:b] = part[: b - a]
    return out


def _pan(x, p_start, p_end):
    n = len(x)
    p = np.linspace(p_start, p_end, n)
    l = np.sqrt(0.5 * (1 - p))
    r = np.sqrt(0.5 * (1 + p))
    return np.stack([x * l, x * r], 1).astype(np.float32)


def _env(n, attack_frac, curve=2.0):
    t = np.linspace(0, 1, n)
    a = max(1e-3, attack_frac)
    e = np.where(t < a, (t / a) ** curve, ((1 - t) / (1 - a)) ** (curve * 0.8))
    return e.astype(np.float32)


def _small_room(rng, x, amt=0.25, secs=0.5):
    n = int(secs * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal(n).astype(np.float32) * np.exp(-t * 7 / secs)
    ir = _lp(ir, 5000)
    ir /= np.sqrt((ir ** 2).sum()) + 1e-9
    from scipy.signal import fftconvolve
    out = np.zeros((len(x) + n - 1, 2), np.float32)
    for c in range(2):
        out[:, c] = fftconvolve(x[:, c], ir)
    dry = np.zeros_like(out)
    dry[: len(x)] = x
    return dry + out * amt


def make(name, rng, dur=None):
    r = rng.uniform
    if name in ("whoosh", "whoosh_deep", "swish", "zoom"):
        d = dur or {"whoosh": r(0.35, 0.6), "whoosh_deep": r(0.5, 0.9), "swish": r(0.18, 0.3), "zoom": r(0.4, 0.7)}[name]
        n = int(d * SR)
        if name == "whoosh_deep":
            f0, f1 = r(150, 300), r(600, 1200)
        elif name == "swish":
            f0, f1 = r(1500, 3000), r(4000, 8000)
        elif name == "zoom":
            f0, f1 = r(300, 600), r(2500, 5000)
        else:
            f0, f1 = r(400, 900), r(1800, 4000)
        if rng.random() < 0.5 and name != "zoom":
            f0, f1 = f1, f0 * 0.8
        x = _sweep_noise(rng, n, f0, f1, q=r(0.4, 0.8))
        x *= _env(n, r(0.45, 0.7), r(1.5, 2.6))
        if name == "whoosh_deep":
            t = np.arange(n) / SR
            x += 0.4 * np.sin(2 * np.pi * np.cumsum(np.linspace(r(60, 80), r(35, 45), n)) / SR) * _env(n, 0.6)
        x /= np.abs(x).max() + 1e-9
        side = rng.choice([-1, 1])
        st = _pan(x, -0.6 * side, 0.6 * side)
        return _small_room(rng, st, 0.15) * 0.8
    if name in ("impact", "boom"):
        big = name == "boom"
        n = int((r(1.2, 2.0) if big else r(0.35, 0.6)) * SR)
        t = np.arange(n) / SR
        f = r(42, 55) if big else r(70, 110)
        body = np.sin(2 * np.pi * np.cumsum(f * (1 + r(0.6, 1.2) * np.exp(-t * 25))) / SR)
        body *= np.exp(-t * (r(2.5, 4) if big else r(9, 14)))
        click = _lp(rng.standard_normal(n).astype(np.float32), r(1500, 3500)) * np.exp(-t * r(60, 120))
        x = body + click * (0.35 if big else 0.5)
        if big:
            x += _lp(rng.standard_normal(n).astype(np.float32), 400) * np.exp(-t * 3) * 0.3
        x /= np.abs(x).max() + 1e-9
        return _small_room(rng, _pan(x, 0, 0), 0.3 if big else 0.12) * (0.9 if big else 0.7)
    if name == "paper":
        n = int((dur or r(0.25, 0.5)) * SR)
        t = np.arange(n) / SR
        noise = rng.standard_normal(n).astype(np.float32)
        crinkle = (rng.random(n) < r(0.002, 0.006)).astype(np.float32)
        crinkle = _lp(crinkle, 3000) * 30
        x = _bp(noise, r(1500, 2500), r(6000, 9000)) * (0.4 + np.abs(crinkle))
        x *= _env(n, r(0.2, 0.4), 1.5)
        x /= np.abs(x).max() + 1e-9
        return _pan(x, r(-.3, .3), r(-.3, .3)) * 0.45
    if name in ("tick", "flip", "tap"):
        n = int((0.08 if name != "flip" else 0.12) * SR)
        t = np.arange(n) / SR
        if name == "tick":
            f = r(2200, 3400)
            x = np.sin(2 * np.pi * f * t) * np.exp(-t * r(250, 400)) + 0.5 * _bp(rng.standard_normal(n).astype(np.float32), 3000, 9000) * np.exp(-t * 300)
        elif name == "flip":
            x = _bp(rng.standard_normal(n).astype(np.float32), r(800, 1500), r(4000, 7000)) * np.exp(-t * r(70, 110))
            x += 0.6 * np.sin(2 * np.pi * r(500, 800) * t) * np.exp(-t * 120)
        else:
            x = np.sin(2 * np.pi * r(900, 1400) * t) * np.exp(-t * r(120, 200)) + 0.3 * _bp(rng.standard_normal(n).astype(np.float32), 2000, 6000) * np.exp(-t * 250)
        x /= np.abs(x).max() + 1e-9
        p = r(-0.2, 0.2)
        return _pan(x, p, p) * (0.35 if name == "tick" else 0.4)
    if name == "marker":
        n = int((dur or r(0.4, 0.8)) * SR)
        t = np.arange(n) / SR
        noise = rng.standard_normal(n).astype(np.float32)
        fr = 1 + 0.6 * np.sin(2 * np.pi * r(6, 14) * t + r(0, 6)) * (0.5 + 0.5 * rng.standard_normal(1))
        x = _bp(noise, r(2000, 3000), r(7000, 10000)) * np.abs(fr)
        x *= np.minimum(1, t / 0.03) * np.minimum(1, (t[-1] - t + 1e-3) / 0.05)
        x /= np.abs(x).max() + 1e-9
        return _pan(x, -0.2, 0.2) * 0.25
    if name == "riser":
        n = int((dur or r(1.0, 1.8)) * SR)
        t = np.linspace(0, 1, n)
        x = _sweep_noise(rng, n, r(300, 500), r(3000, 6000), q=0.5) * (t ** 2)
        f = r(150, 250) * (1 + 2.5 * t ** 2)
        x += 0.25 * np.sin(2 * np.pi * np.cumsum(f) / SR) * t ** 2
        x /= np.abs(x).max() + 1e-9
        return _small_room(rng, _pan(x, -0.3, 0.3), 0.2) * 0.5
    if name == "shimmer":
        n = int((dur or r(0.8, 1.4)) * SR)
        t = np.arange(n) / SR
        x = np.zeros(n, np.float32)
        base = r(1800, 2600)
        for k in range(int(r(5, 9))):
            st = int(r(0, 0.45) * SR)
            f = base * r(1, 2.2)
            seg = np.sin(2 * np.pi * f * t[: n - st]) * np.exp(-t[: n - st] * r(5, 9))
            x[st:] += seg * r(0.3, 0.7)
        x = _hp(x, 1500)
        x /= np.abs(x).max() + 1e-9
        return _small_room(rng, _pan(x, -0.5, 0.5), 0.35) * 0.18
    if name == "heartbeat":
        n = int(1.0 * SR)
        t = np.arange(n) / SR
        x = np.zeros(n, np.float32)
        for st, a in ((0.0, 1.0), (r(0.22, 0.3), 0.7)):
            i = int(st * SR)
            tt = t[: n - i]
            x[i:] += a * np.sin(2 * np.pi * r(45, 60) * tt) * np.exp(-tt * 16)
        x = _lp(x, 200)
        x /= np.abs(x).max() + 1e-9
        return _pan(x, 0, 0) * 0.8
    raise ValueError("unknown sfx " + name)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--seed", type=int)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    names = ["whoosh", "whoosh_deep", "swish", "zoom", "impact", "boom", "paper", "tick", "flip", "tap", "marker", "riser", "shimmer", "heartbeat"]
    out = np.zeros((int(len(names) * 1.6 * SR + 3 * SR), 2), np.float32)
    for k, nm in enumerate(names):
        x = make(nm, rng)
        i = int(k * 1.6 * SR)
        out[i:i + len(x)] += x[: len(out) - i]
    write_wav(a.out, out / max(1.0, np.abs(out).max()), SR)
    print("wrote", a.out, "order:", names)
