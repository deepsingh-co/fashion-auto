"""Fresh background music, synthesised from scratch for every video. Nothing is stored or reused.

    python3 music.py out.wav --dur 62 --mood curious [--seed 1234] [--bpm 100]

Moods: curious, tense, warm, mysterious, upbeat, hopeful, dark
Every call with a new seed gives a different key, mode, tempo, chord progression, instrument set,
groove and arrangement. Leave --seed out to get a random one (it is printed so a take can be remade).
"""
import argparse, os, sys, math, random
import numpy as np
from scipy.signal import lfilter, butter, sosfilt, fftconvolve
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import write_wav

SR = 44100

MODES = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "harmonic": [0, 2, 3, 5, 7, 8, 11],
}

MOODS = {
    "curious":    dict(modes=["major", "dorian", "mixolydian", "lydian"], bpm=(92, 112), keys=["pluck", "ep", "piano", "bell"], pad=0.6, drums=0.7, swing=(0, .12)),
    "tense":      dict(modes=["minor", "harmonic", "phrygian"], bpm=(84, 100), keys=["pluck", "bell", "pulse"], pad=0.8, drums=0.6, swing=(0, .05)),
    "warm":       dict(modes=["major", "lydian", "mixolydian"], bpm=(78, 94), keys=["ep", "pluck", "piano"], pad=0.9, drums=0.45, swing=(.05, .15)),
    "mysterious": dict(modes=["minor", "dorian", "phrygian"], bpm=(72, 88), keys=["bell", "pluck", "ep"], pad=1.0, drums=0.35, swing=(0, .08)),
    "upbeat":     dict(modes=["major", "mixolydian", "dorian"], bpm=(108, 124), keys=["pluck", "ep", "piano", "pulse"], pad=0.5, drums=1.0, swing=(0, .1)),
    "hopeful":    dict(modes=["major", "lydian"], bpm=(86, 102), keys=["piano", "ep", "bell"], pad=0.9, drums=0.55, swing=(0, .1)),
    "dark":       dict(modes=["minor", "phrygian", "harmonic"], bpm=(70, 86), keys=["pulse", "bell", "piano"], pad=1.0, drums=0.5, swing=(0, .04)),
}

PROGS = {
    "maj": [[0, 4, 5, 3], [5, 3, 0, 4], [0, 5, 3, 4], [0, 3, 5, 4], [3, 4, 0, 5], [0, 2, 3, 4], [0, 4, 3, 3], [5, 4, 3, 4]],
    "min": [[0, 5, 2, 6], [0, 3, 5, 4], [0, 6, 5, 6], [0, 5, 3, 4], [0, 3, 6, 2], [5, 6, 0, 0], [0, 2, 5, 4], [0, 6, 3, 4]],
}


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def env_adsr(n, a, d, s, r, sr=SR):
    a, d, r = int(a * sr), int(d * sr), int(r * sr)
    e = np.full(n, s, np.float32)
    a = min(a, n)
    if a:
        e[:a] = np.linspace(0, 1, a)
    d2 = min(d, max(0, n - a))
    if d2:
        e[a:a + d2] = np.linspace(1, s, d2)
    if r and n > r:
        e[-r:] *= np.linspace(1, 0, r)
    return e


def lp(x, fc, order=2):
    fc = min(fc, SR * 0.45)
    sos = butter(order, fc / (SR / 2), "low", output="sos")
    return sosfilt(sos, x).astype(np.float32)


def hp(x, fc, order=2):
    sos = butter(order, fc / (SR / 2), "high", output="sos")
    return sosfilt(sos, x).astype(np.float32)


def bp(x, f1, f2):
    sos = butter(2, [f1 / (SR / 2), min(f2, SR * 0.45) / (SR / 2)], "band", output="sos")
    return sosfilt(sos, x).astype(np.float32)


class Synth:
    def __init__(self, rng):
        self.rng = rng
        # per-video timbre variations
        self.ep_ratio = rng.choice([1.0, 2.0, 3.0, 0.5])
        self.ep_index = rng.uniform(1.2, 3.2)
        self.pluck_damp = rng.uniform(0.990, 0.997)
        self.pluck_bright = rng.uniform(0.35, 0.8)
        self.bell_ratio = rng.choice([3.5, 2.76, 4.2, 1.41, 5.4])
        self.pad_detune = rng.uniform(0.003, 0.009)
        self.pad_cut = rng.uniform(700, 2200)
        self.pad_type = rng.choice(["saw", "organ", "air", "glass"])

    def ep(self, f, dur, vel):
        n = int((dur + 0.6) * SR)
        t = np.arange(n) / SR
        idx = self.ep_index * np.exp(-t * 3.5)
        mod = np.sin(2 * np.pi * f * self.ep_ratio * t) * idx
        x = np.sin(2 * np.pi * f * t + mod) * np.exp(-t * 2.2)
        x += 0.25 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 4)
        return (x * env_adsr(n, 0.004, 0.2, 0.7, 0.35) * vel).astype(np.float32)

    def piano(self, f, dur, vel):
        n = int((dur + 0.9) * SR)
        t = np.arange(n) / SR
        x = np.zeros(n, np.float32)
        for k, amp in enumerate([1, .45, .25, .14, .08, .05], start=1):
            fk = f * k * (1 + 0.0004 * k * k)
            x += amp * np.sin(2 * np.pi * fk * t) * np.exp(-t * (1.3 + 0.8 * k))
        x = lp(x, 2500 + 3000 * vel)
        return (x * env_adsr(n, 0.003, 0.1, 0.9, 0.4) * vel).astype(np.float32)

    def pluck(self, f, dur, vel):
        n = int((dur + 1.0) * SR)
        N = max(2, int(SR / f))
        burst = self.rng.uniform(-1, 1, N).astype(np.float32)
        burst = lp(burst, 1500 + 6000 * self.pluck_bright * vel, 1)
        x = np.zeros(n, np.float32)
        x[:N] = burst
        a = np.zeros(N + 2)
        a[0] = 1
        a[N] = -self.pluck_damp / 2
        a[N + 1] = -self.pluck_damp / 2
        y = lfilter([1.0], a, x).astype(np.float32)
        y /= (np.abs(y).max() + 1e-6)
        return (y * env_adsr(n, 0.001, 0.05, 1, 0.25) * vel).astype(np.float32)

    def pizz(self, f, dur, vel):
        y = self.pluck(f, min(dur, 0.35), vel)
        n = len(y)
        t = np.arange(n) / SR
        return (y * np.exp(-t * 7)).astype(np.float32)

    def marimba(self, f, dur, vel):
        n = int(0.9 * SR)
        t = np.arange(n) / SR
        x = np.sin(2 * np.pi * f * t) * np.exp(-t * 6) + 0.35 * np.sin(2 * np.pi * f * 3.93 * t) * np.exp(-t * 18)
        x += 0.12 * np.sin(2 * np.pi * f * 9.2 * t) * np.exp(-t * 40)
        return (x * env_adsr(n, 0.002, 0.05, 1, 0.1) * vel).astype(np.float32)

    def bell(self, f, dur, vel):
        n = int((dur + 1.8) * SR)
        t = np.arange(n) / SR
        mod = np.sin(2 * np.pi * f * self.bell_ratio * t) * 2.0 * np.exp(-t * 2.5)
        x = np.sin(2 * np.pi * f * t + mod) * np.exp(-t * 1.6)
        return (x * env_adsr(n, 0.002, 0.1, 1, 0.5) * vel * 0.7).astype(np.float32)

    def pulse(self, f, dur, vel):
        n = int((dur + 0.2) * SR)
        t = np.arange(n) / SR
        x = np.sign(np.sin(2 * np.pi * f * t)) * 0.5 + np.sin(2 * np.pi * f * t) * 0.5
        x = lp(x.astype(np.float32), 900 + 1500 * vel)
        return (x * env_adsr(n, 0.005, 0.12, 0.3, 0.12) * vel * 0.6).astype(np.float32)

    def pad(self, freqs, dur, vel):
        n = int((dur + 1.5) * SR)
        t = np.arange(n) / SR
        x = np.zeros(n, np.float32)
        for f in freqs:
            for d in (-self.pad_detune, 0, self.pad_detune):
                ff = f * (1 + d)
                ph = self.rng.uniform(0, 1)
                if self.pad_type == "saw":
                    x += (2 * ((ff * t + ph) % 1) - 1).astype(np.float32)
                elif self.pad_type == "organ":
                    x += (np.sin(2 * np.pi * ff * t) + 0.4 * np.sin(4 * np.pi * ff * t) + 0.2 * np.sin(6 * np.pi * ff * t)).astype(np.float32)
                elif self.pad_type == "glass":
                    x += (np.sin(2 * np.pi * ff * t) + 0.3 * np.sin(2 * np.pi * ff * 2.01 * t)).astype(np.float32)
                else:
                    x += np.sin(2 * np.pi * ff * t).astype(np.float32)
        if self.pad_type == "air":
            noise = self.rng.standard_normal(n).astype(np.float32)
            for f in freqs[:2]:
                x += 0.6 * bp(noise, f * 1.9, f * 2.1) * 8
        x = lp(x, self.pad_cut)
        lfo = 1 + 0.15 * np.sin(2 * np.pi * 0.2 * t + self.rng.uniform(0, 6))
        x = x * lfo / (len(freqs) * 3)
        return (x * env_adsr(n, min(0.9, dur * 0.4), 0.5, 0.85, 1.2) * vel).astype(np.float32)

    def bass(self, f, dur, vel, kind):
        n = int((dur + 0.15) * SR)
        t = np.arange(n) / SR
        if kind == "sub":
            x = np.sin(2 * np.pi * f * t) + 0.15 * np.sin(4 * np.pi * f * t)
        elif kind == "round":
            x = lp((2 * ((f * t) % 1) - 1).astype(np.float32), 380)
            x = x * 1.2
        else:  # plucky
            x = lp((2 * ((f * t) % 1) - 1).astype(np.float32), 650)
            x = x * np.exp(-t * 3) * 1.8
        return (x * env_adsr(n, 0.006, 0.1, 0.8, 0.08) * vel).astype(np.float32)

    def kick(self, vel):
        n = int(0.45 * SR)
        t = np.arange(n) / SR
        f = 48 + 90 * np.exp(-t * 30)
        ph = 2 * np.pi * np.cumsum(f) / SR
        x = np.sin(ph) * np.exp(-t * 7)
        return (x * vel).astype(np.float32)

    def snare(self, vel, kind):
        n = int(0.3 * SR)
        t = np.arange(n) / SR
        noise = self.rng.standard_normal(n).astype(np.float32)
        if kind == "rim":
            x = bp(noise, 1800, 5000) * np.exp(-t * 60) * 2 + np.sin(2 * np.pi * 820 * t) * np.exp(-t * 50)
        elif kind == "clap":
            e = np.exp(-t * 25)
            for k in (0.0, 0.011, 0.022):
                i = int(k * SR)
                e[i:i + 200] += 0.6
            x = bp(noise, 900, 4000) * e
        else:
            x = bp(noise, 1200, 7000) * np.exp(-t * 22) + 0.4 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30)
        return (x * vel * 0.5).astype(np.float32)

    def hat(self, vel, open_=False):
        n = int((0.25 if open_ else 0.06) * SR)
        t = np.arange(n) / SR
        noise = self.rng.standard_normal(n).astype(np.float32)
        x = hp(noise, 7000) * np.exp(-t * (14 if open_ else 80))
        return (x * vel * 0.25).astype(np.float32)

    def shaker(self, vel):
        n = int(0.09 * SR)
        t = np.arange(n) / SR
        noise = self.rng.standard_normal(n).astype(np.float32)
        e = np.minimum(t / 0.02, 1) * np.exp(-t * 45)
        return (bp(noise, 4000, 11000) * e * vel * 0.3).astype(np.float32)


def reverb_ir(rng, secs, bright):
    n = int(secs * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal((n, 2)).astype(np.float32) * np.exp(-t * 6.9 / secs)[:, None]
    ir[:, 0] = lp(ir[:, 0], bright)
    ir[:, 1] = lp(ir[:, 1], bright)
    ir[: int(0.012 * SR)] *= 0.2
    return ir / np.sqrt((ir ** 2).sum(0))


def make(dur, mood="curious", seed=None, bpm=None):
    if seed is None:
        seed = random.SystemRandom().randrange(1, 10 ** 9)
    rng = np.random.default_rng(seed)
    pr = random.Random(seed)
    M = MOODS.get(mood, MOODS["curious"])
    mode = pr.choice(M["modes"])
    scale = MODES[mode]
    root = pr.randint(43, 54)  # G2..F#3
    bpm = bpm or pr.uniform(*M["bpm"])
    beat = 60.0 / bpm
    bar = beat * 4
    swing = pr.uniform(*M["swing"])
    syn = Synth(rng)
    key_inst = pr.choice(M["keys"])
    alt_inst = pr.choice([k for k in ["pluck", "ep", "bell", "piano"] if k != key_inst])
    bass_kind = pr.choice(["sub", "round", "plucky"])
    snare_kind = pr.choice(["rim", "clap", "soft"])
    prog_pool = PROGS["maj" if scale[2] == 4 else "min"]
    prog_a = pr.choice(prog_pool)
    prog_b = pr.choice(prog_pool)
    chord_bars = pr.choice([1, 1, 2])
    arp_pat = pr.choice([[0, 1, 2, 1], [0, 2, 1, 2], [0, 1, 2, 3], [2, 1, 0, 1], [0, 2, 3, 2], [0, 0, 2, 1]])
    arp_div = pr.choice([2, 2, 4])  # notes per beat
    kick_pat = pr.choice([[0, 2], [0, 2.5], [0, 1.5, 2], [0], [0, 2, 3.5]])
    bass_pat = pr.choice([[(0, 1.5), (2, 1.5)], [(0, 0.75), (1.5, 0.5), (2, 1.5)], [(0, 3.5)], [(0, .5), (.75, .5), (2, .5), (2.75, .5)]])
    n_bars = int(math.ceil((dur + 2) / bar)) + 1
    total = int((n_bars * bar + 3) * SR)
    L = {k: np.zeros(total, np.float32) for k in ["pad", "keys", "alt", "bass", "drums", "perc"]}

    def add(track, start, x):
        i = int(start * SR)
        if i >= total:
            return
        j = min(total, i + len(x))
        L[track][i:j] += x[: j - i]

    def chord_tones(deg, octave=0):
        tones = []
        for k in (0, 2, 4, 6):
            d = deg + k
            tones.append(root + 12 * octave + scale[d % 7] + 12 * (d // 7))
        return tones

    # arrangement: energy per bar 0..3
    intro = pr.choice([1, 2, 2])
    energy = []
    for b in range(n_bars):
        if b < intro:
            e = 0
        elif b >= n_bars - 2:
            e = 0
        else:
            cyc = (b - intro) % 16
            e = 1 if cyc < 4 else (2 if cyc < 12 else (3 if cyc < 14 else 1))
            if pr.random() < 0.06:
                e = max(0, e - 1)
        energy.append(e)

    for b in range(n_bars):
        t0 = b * bar
        prog = prog_a if (b // (4 * chord_bars)) % 3 != 2 else prog_b
        deg = prog[(b // chord_bars) % len(prog)]
        tones = chord_tones(deg)
        e = energy[b]
        # pad
        if b % chord_bars == 0:
            add("pad", t0, syn.pad([mtof(m + 12) for m in tones[:3]], bar * chord_bars, 0.5 * M["pad"]))
        # keys arpeggio / comp
        inst = getattr(syn, key_inst)
        steps = 4 * arp_div
        for s in range(steps):
            if e == 0 and s % arp_div:
                continue
            pos = s / arp_div
            if arp_div == 2 and s % 2 == 1:
                pos += swing * 0.5
            note = tones[arp_pat[s % len(arp_pat)] % len(tones)] + 24
            if pr.random() < 0.12:
                continue
            vel = (0.55 if s % arp_div == 0 else 0.38) * pr.uniform(0.85, 1.1)
            add("keys", t0 + pos * beat, inst(mtof(note), beat / arp_div * 1.2, vel))
        # alt counter-line in high energy
        if e >= 2 and b % 2 == 0:
            alt = getattr(syn, alt_inst)
            motif = pr.choice([[0, 2, 4], [4, 2, 0], [0, 4, 7], [2, 4, 5], [7, 4, 2]])
            for k, iv in enumerate(motif):
                d = deg + iv
                m = root + 36 + scale[d % 7] + 12 * (d // 7)
                add("alt", t0 + (k * pr.choice([1, 0.5, 1.5])) * beat, alt(mtof(m), beat, 0.32))
        # bass
        if e >= 1:
            for pos, ln in bass_pat:
                add("bass", t0 + pos * beat, syn.bass(mtof(tones[0] - 12), ln * beat, 0.55, bass_kind))
        # drums
        if e >= 1 and M["drums"] > 0.3:
            for p in kick_pat:
                add("drums", t0 + p * beat, syn.kick(0.75 * M["drums"]))
            if e >= 2:
                for p in (1, 3):
                    add("drums", t0 + p * beat, syn.snare(0.6 * M["drums"], snare_kind))
        if e >= 1:
            for s in range(8):
                pos = s / 2 + (swing * 0.5 if s % 2 else 0)
                if e >= 2 or s % 2 == 0:
                    add("perc", t0 + pos * beat, syn.shaker(0.6 if s % 2 else 0.9) if e < 3 else syn.hat(0.7 if s % 2 else 1.0))
        if e == 3 and b % 4 == 3:  # little fill
            for k in range(4):
                add("perc", t0 + (3 + k / 4) * beat, syn.snare(0.25 + 0.1 * k, "rim"))

    gains = {"pad": 0.6, "keys": 0.6, "alt": 0.35, "bass": 0.22, "drums": 0.32, "perc": 0.3}
    pans = {"pad": 0.0, "keys": pr.uniform(-0.3, 0.3), "alt": pr.uniform(-0.5, 0.5), "bass": 0, "drums": 0, "perc": pr.uniform(-0.4, 0.4)}
    mix = np.zeros((total, 2), np.float32)
    send = np.zeros((total, 2), np.float32)
    sends = {"pad": 0.5, "keys": 0.35, "alt": 0.45, "bass": 0.02, "drums": 0.08, "perc": 0.15}
    for k, x in L.items():
        p = pans[k]
        st = np.stack([x * math.sqrt(0.5 * (1 - p)), x * math.sqrt(0.5 * (1 + p))], 1) * gains[k]
        mix += st
        send += st * sends[k]
    # stereo delay on keys for width
    d = int(pr.uniform(0.008, 0.02) * SR)
    mix[d:, 1] += 0.12 * L["keys"][:-d] * gains["keys"]
    ir = reverb_ir(rng, pr.uniform(1.6, 3.0), pr.uniform(3000, 7000))
    wet = np.stack([fftconvolve(send[:, 0], ir[:, 0])[:total], fftconvolve(send[:, 1], ir[:, 1])[:total]], 1)
    out = mix + wet * pr.uniform(0.35, 0.55)
    out[:, 0] = hp(out[:, 0], 35)
    out[:, 1] = hp(out[:, 1], 35)
    # voice-friendly EQ: small dip around 1-3 kHz where speech lives
    for c in range(2):
        mid = bp(out[:, c], 1000, 3200)
        out[:, c] -= 0.3 * mid
    out = out[: int(dur * SR)]
    # fades
    fi, fo = int(0.4 * SR), int(min(2.5, dur * 0.1) * SR)
    out[:fi] *= np.linspace(0, 1, fi)[:, None]
    out[-fo:] *= np.linspace(1, 0, fo)[:, None]
    out = np.tanh(out * 1.2) / 1.2
    rms = np.sqrt((out ** 2).mean()) + 1e-9
    out *= 0.12 / rms  # about -18 dBFS RMS
    out = np.clip(out, -0.98, 0.98)
    info = dict(seed=seed, mood=mood, mode=mode, root=root, bpm=round(bpm, 1), keys=key_inst, alt=alt_inst,
                pad=syn.pad_type, bass=bass_kind, snare=snare_kind)
    return out, info


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--dur", type=float, required=True)
    ap.add_argument("--mood", default="curious")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--bpm", type=float)
    a = ap.parse_args()
    x, info = make(a.dur, a.mood, a.seed, a.bpm)
    write_wav(a.out, x, SR)
    print("music:", info, "->", a.out)
