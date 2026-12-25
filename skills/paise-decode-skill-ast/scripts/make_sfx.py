#!/usr/bin/env python3
"""Synthesise the money-explainer sound kit (free, local, numpy + scipy, deterministic, 48 kHz).

  make_sfx.py OUT_DIR [--bed-seconds 60] [--bpm 108] [--seed 3]
UI sounds: pop, pop_hi, key, type, word, word_hi, tick, tick_row, check, cross, cut
Motion:    swoosh, swish, whoosh, whoosh_up, glide, fall, paper, swell
Physics:   thud, boing, coin, stamp, clack · Paper: scribble (pen), marker (hand-drawn ring)
Money:     ding, cash, hud_down, hud_up, impact (deep bass hit for dark statement boards)
Bed:       bed.wav, a light high-pace groove (soft kick, shaker 8ths, plucked I-V-vi-IV chords, sub)
           made to sit 20-25 dB under a voice or alone at a low level [M bible §7].
All sounds are original synthesis (no samples), so they are free to publish.
"""
import argparse
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

SR = 48000


def bp(x, lo, hi, o=2):
    return sosfilt(butter(o, [lo, min(hi, SR / 2 - 200)], btype='band', fs=SR, output='sos'), x)


def lp(x, f, o=2):
    return sosfilt(butter(o, f, btype='low', fs=SR, output='sos'), x)


def hp(x, f, o=2):
    return sosfilt(butter(o, f, btype='high', fs=SR, output='sos'), x)


def T(d):
    return np.arange(int(SR * d)) / SR


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / max(d, 1e-4))


def norm(x, peak=0.9):
    return (x / (np.max(np.abs(x)) + 1e-9) * peak).astype(np.float32)


def sweep(f0, f1, d, curve=3.0):
    t = T(d); f = f1 + (f0 - f1) * np.exp(-t * curve / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def noise(rng, d):
    return rng.normal(0, 1, int(SR * d))


def whooshy(rng, d, lo, hi, rise=0.5):
    n = int(SR * d); x = noise(rng, d); k = np.linspace(0, 1, n); out = np.zeros(n); blk = 512
    for i in range(0, n, blk):
        f = lo + (hi - lo) * (np.sin(np.pi * min(1, k[i] / max(rise, 1e-3) * 0.5)) ** 2 if k[i] < rise else 1 - (k[i] - rise) / (1 - rise) * 0.6)
        out[i:i + blk] = bp(x[i:i + blk], max(80, f * 0.5), f * 1.5)
    shape = np.where(k < rise, (k / rise) ** 2, np.exp(-(k - rise) / (1 - rise) * 4))
    return out * shape


def kit(rng):
    K = {}
    t = T(0.12); K['pop'] = norm(np.sin(2 * np.pi * (320 + 900 * np.exp(-t * 60)) * t) * env(len(t), 0.001, 0.035), 0.8)
    t = T(0.10); K['pop_hi'] = norm(np.sin(2 * np.pi * (700 + 1500 * np.exp(-t * 70)) * t) * env(len(t), 0.0008, 0.025), 0.7)
    n = int(SR * 0.04); K['key'] = norm(bp(rng.normal(0, 1, n), 2500, 7000) * env(n, 0.0003, 0.006), 0.5)
    n = int(SR * 0.05); K['type'] = norm(bp(rng.normal(0, 1, n), 1800, 6000) * env(n, 0.0003, 0.01) + 0.3 * np.sin(2 * np.pi * 1800 * T(0.05)) * env(n, 0.0003, 0.008), 0.5)
    t = T(0.09); K['word'] = norm(np.sin(2 * np.pi * (180 + 260 * np.exp(-t * 50)) * t) * env(len(t), 0.001, 0.03) + 0.2 * bp(rng.normal(0, 1, len(t)), 2000, 6000) * env(len(t), 0.0003, 0.006), 0.7)
    t = T(0.5); K['word_hi'] = norm(np.sin(2 * np.pi * 1318 * t) * env(len(t), 0.001, 0.16) + 0.5 * np.sin(2 * np.pi * 1976 * t) * env(len(t), 0.001, 0.1), 0.6)
    n = int(SR * 0.03); K['tick'] = norm(np.sin(2 * np.pi * 2600 * T(0.03)) * env(n, 0.0002, 0.004) + 0.3 * bp(rng.normal(0, 1, n), 4000, 9000) * env(n, 0.0002, 0.003), 0.5)
    t = T(0.12); K['tick_row'] = norm(np.sin(2 * np.pi * 1100 * t) * env(len(t), 0.0005, 0.03) + 0.4 * np.sin(2 * np.pi * 2200 * t) * env(len(t), 0.0005, 0.015), 0.6)
    t = T(0.35); K['check'] = norm(np.sin(2 * np.pi * 880 * t) * env(len(t), 0.001, 0.08) * (t < 0.09) + np.sin(2 * np.pi * 1320 * t) * env(len(t), 0.001, 0.12) * (t >= 0.07), 0.6)
    t = T(0.3); K['cross'] = norm(np.sign(np.sin(2 * np.pi * 180 * t)) * 0.4 * env(len(t), 0.002, 0.07) + np.sin(2 * np.pi * 140 * t) * env(len(t), 0.002, 0.1), 0.5)
    n = int(SR * 0.08); K['cut'] = norm(lp(rng.normal(0, 1, n), 2500) * env(n, 0.0005, 0.012) + np.sin(2 * np.pi * 90 * T(0.08)) * env(n, 0.001, 0.03), 0.6)
    K['swoosh'] = norm(whooshy(rng, 0.35, 600, 5000, 0.4), 0.6)
    K['swish'] = norm(whooshy(rng, 0.25, 1500, 7000, 0.5), 0.5)
    w = whooshy(rng, 0.55, 300, 4500, 0.45); K['whoosh'] = norm(w + 0.4 * lp(noise(rng, 0.55), 200) * np.hanning(len(w)), 0.8)
    w = whooshy(rng, 0.6, 200, 6000, 0.85); K['whoosh_up'] = norm(w + 0.3 * sweep(120, 600, 0.6, -1) * np.linspace(0, 1, len(w)) ** 2, 0.7)
    K['glide'] = norm(whooshy(rng, 0.8, 250, 1800, 0.5), 0.4)
    t = T(0.45); K['fall'] = norm(np.sin(2 * np.pi * np.cumsum(1400 - 900 * t / 0.45) / SR) * np.linspace(0.2, 1, len(t)) * 0.4, 0.4)
    n = int(SR * 0.3); K['paper'] = norm(bp(rng.normal(0, 1, n), 1500, 6000) * (np.abs(np.sin(np.linspace(0, 9, n))) ** 3) * env(n, 0.01, 0.12), 0.5)
    t = T(1.4); K['swell'] = norm(lp(noise(rng, 1.4), 1200) * (t / 1.4) ** 2 * (t < 1.2) + 0.3 * np.sin(2 * np.pi * 220 * t) * (t / 1.4) ** 3, 0.5)
    n = int(SR * 0.7); sc = bp(rng.normal(0, 1, n), 2500, 7000) * (0.5 + 0.5 * np.abs(np.sin(np.linspace(0, 40, n)))) ** 2
    K['scribble'] = norm(sc * env(n, 0.01, 0.5) * np.clip(np.linspace(1.2, 0, n), 0, 1), 0.4)          # pen on paper
    n = int(SR * 0.55); K['marker'] = norm(bp(rng.normal(0, 1, n), 1200, 5000) * np.sin(np.linspace(0, np.pi, n)) ** 1.5, 0.45)   # marker ring
    t = T(0.35); K['thud'] = norm(np.sin(2 * np.pi * (55 + 90 * np.exp(-t * 30)) * t) * env(len(t), 0.001, 0.09) + 0.3 * lp(rng.normal(0, 1, len(t)), 800) * env(len(t), 0.0005, 0.02), 0.9)
    t = T(0.45); f = 170 + 150 * np.sin(2 * np.pi * 11 * t) * np.exp(-t * 6); K['boing'] = norm(np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.002, 0.16), 0.6)
    t = T(0.6); K['coin'] = norm(sum(a * np.sin(2 * np.pi * f * t) * env(len(t), 0.0005, d) for f, a, d in ((2093, 1, 0.12), (3136, 0.7, 0.09), (4186, 0.4, 0.06), (5274, 0.25, 0.05))), 0.55)
    t = T(0.4); K['stamp'] = norm(np.sin(2 * np.pi * (70 + 120 * np.exp(-t * 40)) * t) * env(len(t), 0.0005, 0.08) + 0.6 * lp(rng.normal(0, 1, len(t)), 3000) * env(len(t), 0.0005, 0.018), 0.95)
    n = int(SR * 0.15); K['clack'] = norm(bp(rng.normal(0, 1, n), 900, 3500) * env(n, 0.0005, 0.012) + 0.7 * np.sin(2 * np.pi * 620 * T(0.15)) * env(n, 0.0005, 0.03), 0.8)
    t = T(1.2); K['ding'] = norm(sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / d) for f, a, d in ((1568, 1, 0.5), (3136, 0.35, 0.25), (2349, 0.25, 0.35))) * env(len(t), 0.001, 5), 0.55)
    t = T(0.9); bell = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / d) for f, a, d in ((2637, 1, 0.3), (3951, 0.5, 0.2)))
    drawer = np.zeros(len(t)); m = int(SR * 0.12); drawer[int(SR * 0.08):int(SR * 0.08) + m] = bp(rng.normal(0, 1, m), 300, 2500) * env(m, 0.001, 0.04)
    K['cash'] = norm(bell * env(len(t), 0.001, 5) + 0.6 * drawer, 0.6)
    t = T(0.4); K['hud_down'] = norm(np.sin(2 * np.pi * np.cumsum(660 - 300 * t / 0.4) / SR) * env(len(t), 0.002, 0.15), 0.5)
    t = T(0.35); K['hud_up'] = norm(np.sin(2 * np.pi * 988 * t) * env(len(t), 0.001, 0.08) * (t < 0.08) + np.sin(2 * np.pi * 1318 * t) * env(len(t), 0.001, 0.14) * (t >= 0.07), 0.5)
    t = T(2.0); K['impact'] = norm(np.sin(2 * np.pi * (38 + 70 * np.exp(-t * 12)) * t) * np.exp(-t / 0.7) + 0.35 * lp(rng.normal(0, 1, len(t)), 500) * np.exp(-t / 0.12)
                                  + 0.15 * hp(rng.normal(0, 1, len(t)), 3000) * np.exp(-t / 0.4), 0.95)
    return K


def pluck(f, d, bright=0.6):
    t = T(d); x = sum((bright ** k) * np.sin(2 * np.pi * f * (k + 1) * t) * np.exp(-t * (3 + k * 2.5)) for k in range(5))
    return x * env(len(t), 0.004, 0.6)


def bed(seconds, bpm, rng):
    n = int(SR * seconds); out = np.zeros(n + SR * 2); beat = 60 / bpm
    A = 220.0; prog = [[0, 4, 7], [7, 11, 14], [9, 12, 16], [5, 9, 12]]   # I V vi IV in A major-ish
    roots = [0, 7, 9, 5]
    t = 0.0; b = 0
    kick = np.sin(2 * np.pi * (48 + 80 * np.exp(-T(0.3) * 28)) * T(0.3)) * env(int(SR * 0.3), 0.001, 0.11)
    sh_n = int(SR * 0.06)
    while t < seconds:
        i = int(t * SR); bar = int(b // 4) % 4
        if b % 2 == 0:
            out[i:i + len(kick)] += kick * 0.9
        for h in range(2):   # shaker 8ths, accent off-beat
            j = int((t + h * beat / 2) * SR); sh = hp(rng.normal(0, 1, sh_n), 6000) * env(sh_n, 0.002, 0.02)
            out[j:j + sh_n] += sh * (0.16 if h else 0.09)
        if b % 4 in (1, 3):   # soft clap
            cn = int(SR * 0.12); out[i:i + cn] += bp(rng.normal(0, 1, cn), 900, 4000) * env(cn, 0.002, 0.03) * 0.25
        # plucked chord on 1 and the "and" of 2, arpeggio note on every beat
        chord = prog[bar]
        if b % 4 in (0,) or (b % 4 == 1):
            off = 0 if b % 4 == 0 else beat / 2
            for k, st in enumerate(chord):
                p = pluck(A * 2 ** (st / 12), 0.9, 0.5) * 0.22; j = int((t + off + k * 0.012) * SR); out[j:j + len(p)] += p
        ar = chord[b % 3] + 12; p = pluck(A * 2 ** (ar / 12), 0.5, 0.35) * 0.1; out[i:i + len(p)] += p
        # sub bass on each beat
        sb = np.sin(2 * np.pi * (A / 4) * 2 ** (roots[bar] / 12) * T(beat * 0.9)) * env(int(SR * beat * 0.9), 0.01, beat * 0.5)
        out[i:i + len(sb)] += sb * 0.35
        t += beat; b += 1
    out = out[:n]
    tt = np.arange(n) / SR; fade = np.minimum(1, np.minimum(tt / 1.0, (seconds - tt) / 1.5))
    return norm(lp(out, 9000) * fade, 0.8)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--bed-seconds', type=float, default=60)
    ap.add_argument('--bpm', type=float, default=108); ap.add_argument('--seed', type=int, default=3)
    a = ap.parse_args(); o = Path(a.out); o.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(a.seed)
    K = kit(rng); K['bed'] = bed(a.bed_seconds, a.bpm, rng)
    for k, v in K.items():
        wavfile.write(o / f'{k}.wav', SR, np.asarray(v, np.float32))
    print(f'sfx kit -> {o}  ({len(K)} sounds, bed {a.bed_seconds:.0f} s at {a.bpm:.0f} bpm)')


if __name__ == '__main__':
    main()
