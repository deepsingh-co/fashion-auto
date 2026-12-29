"""Procedural WAV SFX generator — creates crisp studio-grade transition & Foley cues offline."""

from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path
from typing import Dict

SFX_DIR = Path(__file__).resolve().parent / "sfx"
SAMPLE_RATE = 44100


def _write_wav(path: Path, samples: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = max((abs(s) for s in samples), default=1.0) or 1.0
    scale = min(1.0, 0.88 / peak)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for s in samples:
            v = max(-1.0, min(1.0, s * scale))
            frames += struct.pack("<h", int(v * 32767))
        wf.writeframes(bytes(frames))


def _gen_whoosh(dur: float = 0.42) -> list[float]:
    rng = random.Random(42)
    n = int(SAMPLE_RATE * dur)
    out = []
    lp = 0.0
    lp2 = 0.0
    for i in range(n):
        t = i / n
        env = math.sin(math.pi * t) ** 1.6
        cutoff = 0.02 + 0.34 * (math.sin(math.pi * (t ** 0.75)) ** 1.4)
        noise = rng.uniform(-1.0, 1.0)
        lp += cutoff * (noise - lp)
        lp2 += (cutoff * 0.7) * (lp - lp2)
        swoosh_tone = math.sin(2.0 * math.pi * (120 + 280 * t * (1 - t)) * (i / SAMPLE_RATE)) * 0.14
        out.append((lp2 * 1.4 + swoosh_tone) * env)
    return out


def _gen_pop(dur: float = 0.16) -> list[float]:
    n = int(SAMPLE_RATE * dur)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 560.0 * math.exp(-t * 24.0) + 190.0
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = math.exp(-t * 28.0) * min(1.0, i / 120.0)
        out.append((math.sin(phase) + 0.25 * math.sin(phase * 2.0)) * env)
    return out


def _gen_stamp_slam(dur: float = 0.34) -> list[float]:
    rng = random.Random(7)
    n = int(SAMPLE_RATE * dur)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 155.0 * math.exp(-t * 18.0) + 46.0
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        body = math.sin(phase) * math.exp(-t * 12.0)
        crack = rng.uniform(-1.0, 1.0) * math.exp(-t * 68.0) * 0.9
        thud = math.sin(2.0 * math.pi * 65.0 * t) * math.exp(-t * 8.5) * 0.55
        out.append((body + crack + thud) * min(1.0, i / 50.0))
    return out


def _gen_split_flap(dur: float = 0.52) -> list[float]:
    rng = random.Random(101)
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    clicks = [0.0, 0.07, 0.135, 0.195, 0.255, 0.315, 0.39]
    for ci, start_s in enumerate(clicks):
        s_idx = int(start_s * SAMPLE_RATE)
        amp = 0.55 + 0.06 * ci
        click_len = int(0.036 * SAMPLE_RATE)
        for j in range(click_len):
            pos = s_idx + j
            if pos >= n:
                break
            t = j / SAMPLE_RATE
            tone = math.sin(2.0 * math.pi * (980 + ci * 90) * t) * math.exp(-t * 140.0)
            snap = rng.uniform(-1.0, 1.0) * math.exp(-t * 190.0) * 0.85
            out[pos] += (tone * 0.6 + snap) * amp
    return out


def _gen_typewriter(dur: float = 0.62) -> list[float]:
    rng = random.Random(202)
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    hits = [0.0, 0.09, 0.17, 0.28, 0.36, 0.44, 0.53]
    for hi, start_s in enumerate(hits):
        s_idx = int(start_s * SAMPLE_RATE)
        hit_len = int(0.042 * SAMPLE_RATE)
        pitch = 1650 + (hi % 3) * 260
        for j in range(hit_len):
            pos = s_idx + j
            if pos >= n:
                break
            t = j / SAMPLE_RATE
            metal = math.sin(2.0 * math.pi * pitch * t) * math.exp(-t * 170.0) * 0.55
            clack = rng.uniform(-1.0, 1.0) * math.exp(-t * 210.0) * 0.9
            out[pos] += (metal + clack) * (0.7 + 0.2 * (hi % 2))
    return out


def _gen_suspense_hit(dur: float = 0.95) -> list[float]:
    rng = random.Random(99)
    n = int(SAMPLE_RATE * dur)
    out = []
    p1 = 0.0
    p2 = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        f1 = 110.0 * math.exp(-t * 2.2) + 42.0
        f2 = 165.0 * math.exp(-t * 2.4) + 63.0
        p1 += 2.0 * math.pi * f1 / SAMPLE_RATE
        p2 += 2.0 * math.pi * f2 / SAMPLE_RATE
        sub = (math.sin(p1) * 0.72 + math.sin(p2) * 0.38) * math.exp(-t * 2.9)
        impact = rng.uniform(-1.0, 1.0) * math.exp(-t * 24.0) * 0.55
        boom = math.sin(2.0 * math.pi * 55.0 * t) * math.exp(-t * 3.8) * 0.45
        out.append((sub + impact + boom) * min(1.0, i / 90.0))
    return out


_GENERATORS = {
    "whoosh": _gen_whoosh,
    "pop": _gen_pop,
    "stamp_slam": _gen_stamp_slam,
    "split_flap": _gen_split_flap,
    "typewriter": _gen_typewriter,
    "suspense_hit": _gen_suspense_hit,
}


def ensure_sfx_assets(sfx_dir: Path | None = None) -> Dict[str, Path]:
    """Generate any missing procedural SFX WAV files and return their paths."""
    target = sfx_dir or SFX_DIR
    target.mkdir(parents=True, exist_ok=True)
    paths: Dict[str, Path] = {}
    for name, fn in _GENERATORS.items():
        wav = target / f"{name}.wav"
        if not wav.is_file() or wav.stat().st_size < 1000:
            _write_wav(wav, fn())
        paths[name] = wav
    return paths


if __name__ == "__main__":
    generated = ensure_sfx_assets()
    for k, p in generated.items():
        print(f"[SFX] {k}: {p} ({p.stat().st_size:,} bytes)")
