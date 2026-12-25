"""Local audio pipeline — voice-over + music bed mixed into one WAV.

Every draft gets finished audio in the same one-click run:
  1. Narration: Gemini TTS when the user's key can see a TTS model, with a
     local offline voice fallback (Windows SAPI, macOS say, Linux espeak).
  2. Music: a style-matched bed synthesised locally with the Python standard
     library (no downloads, no samples, no extra dependencies).
  3. Mix: each scene's narration is fitted to its scene (gentle tempo fit plus
     optional scene-length extension), laid on the scene timeline and mixed
     over the music with FFmpeg.

Network access only happens inside ``gemini.synthesize_speech``. Every TTS
failure degrades gracefully (local voice, then music-only), so audio can never
stop a draft from rendering.
"""
from __future__ import annotations

import array
import hashlib
import json
import logging
import math
import os
import random
import re
import shutil
import subprocess
import sys
import wave
from functools import lru_cache
from pathlib import Path

from . import config, gemini
from .renderer import find_ffmpeg

log = logging.getLogger("replace.audio")

SR = 48000
LEAD_IN = 0.16
TAIL_OUT = 0.10
MAX_TEMPO = 1.3
MAX_SCENE_EXTENSION = 4.0
MUSIC_PEAK = 0.42

VOICE_PRESETS: tuple[dict, ...] = (
    {"id": "Kore", "label": "Kore — Warm Narrator", "gender": "female", "rate": 0},
    {"id": "Puck", "label": "Puck — Energetic Creator", "gender": "male", "rate": 2},
    {"id": "Charon", "label": "Charon — Deep Documentary", "gender": "male", "rate": -1},
    {"id": "Leda", "label": "Leda — Soft Storyteller", "gender": "female", "rate": -1},
    {"id": "Orus", "label": "Orus — Crisp Explainer", "gender": "male", "rate": 1},
    {"id": "Aoede", "label": "Aoede — Bright Host", "gender": "female", "rate": 1},
)
VOICE_PRESET_MAP = {v["id"]: v for v in VOICE_PRESETS}
ACCENT_OPTIONS: tuple[dict, ...] = (
    {"id": "en-US", "label": "English (US)", "language": "English"},
    {"id": "en-GB", "label": "English (UK)", "language": "English"},
    {"id": "en-IN", "label": "English (India)", "language": "English"},
    {"id": "hinglish", "label": "Hinglish (India)", "language": "Hinglish"},
)
TONE_OPTIONS: tuple[str, ...] = ("Conversational", "Dramatic", "Energetic", "Calm", "Witty")
LENGTH_OPTIONS: tuple[dict, ...] = (
    {"seconds": 30, "label": "30s"},
    {"seconds": 60, "label": "60s"},
    {"seconds": 90, "label": "90s"},
    {"seconds": 180, "label": "3 min"},
)
ENGINE_OPTIONS: tuple[dict, ...] = (
    {"id": "auto", "label": "Auto (Gemini TTS → Local OS Voice)"},
    {"id": "gemini", "label": "Gemini TTS (Free Tier)"},
    {"id": "local", "label": "Offline OS Voice"},
)

SPEED_MIN = 0.75
SPEED_MAX = 1.5


def clamp_speed(value, default: float = 1.0) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if num != num:
        return default
    return round(max(SPEED_MIN, min(SPEED_MAX, num)), 2)


def apply_atempo_bytes(wav_bytes: bytes, speed: float) -> bytes:
    """Apply FFmpeg ``atempo`` speed shift cleanly to WAV bytes."""
    import tempfile

    s = clamp_speed(speed, 1.0)
    if abs(s - 1.0) < 0.02:
        return wav_bytes
    with tempfile.TemporaryDirectory(prefix="replace_atempo_") as tmp:
        src = Path(tmp) / "in.wav"
        dst = Path(tmp) / "out.wav"
        src.write_bytes(wav_bytes)
        proc = subprocess.run(
            [
                find_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(src), "-af", f"atempo={s:.4f}",
                "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(dst),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
            check=False,
        )
        if proc.returncode != 0 or not dst.is_file() or dst.stat().st_size < 256:
            raise AudioError("FFmpeg speed-shift failed.")
        return dst.read_bytes()


def voice_options() -> dict:
    return {
        "voices": list(VOICE_PRESETS),
        "accents": list(ACCENT_OPTIONS),
        "tones": list(TONE_OPTIONS),
        "lengths": list(LENGTH_OPTIONS),
        "engines": list(ENGINE_OPTIONS),
        "speed": {"min": SPEED_MIN, "max": SPEED_MAX, "default": 1.0, "step": 0.05},
    }


def apply_speed_shift_to_file(src_wav: Path, dst_wav: Path, speed: float) -> float:
    """Write a speed-shifted copy of ``src_wav`` to ``dst_wav`` (returns final speed)."""
    target = clamp_speed(speed, 1.0)
    src = Path(src_wav)
    dst = Path(dst_wav)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if abs(target - 1.0) < 0.02:
        shutil.copyfile(src, dst)
        return 1.0
    dst.write_bytes(apply_atempo_bytes(src.read_bytes(), target))
    return target


class AudioError(Exception):
    """Audio synthesis / mixing failure."""


# ── Music bed styles ─────────────────────────────────────────────────────────

MUSIC_STYLES: dict[str, dict] = {
    "crimson-editorial-reel": {
        "id": "editorial-lofi",
        "label": "Editorial lo-fi",
        "bpm": 92,
        "swing": 0.08,
        "seed": 1101,
        "chords": [
            (45, [57, 60, 64, 67]),  # Am7
            (41, [53, 57, 60, 64]),  # Fmaj7
            (48, [55, 59, 60, 64]),  # Cmaj7
            (43, [55, 59, 62, 64]),  # G6
        ],
        "pad": {"amp": 0.050, "attack": 0.35, "release": 0.70, "harmonics": [(1, 1.0), (2, 0.20), (3, 0.06)]},
        "bass": {"amp": 0.17, "steps": "x.....x...x.....", "tau": 0.42},
        "pluck": {"amp": 0.070, "steps": "..x...x...x...x.", "octave": 12, "tau": 0.16, "harmonics": [(1, 1.0), (2, 0.32), (3, 0.10)]},
        "kick": {"amp": 0.20, "steps": "x.......x......."},
        "hat": {"amp": 0.026, "steps": "..x.x.x...x.x.x.", "tau": 0.018},
        "snare": None,
        "tick": None,
    },
    "crime-doc-dossier-editor": {
        "id": "dossier-drone",
        "label": "Dossier drone",
        "bpm": 76,
        "swing": 0.05,
        "seed": 2202,
        "chords": [
            (38, [50, 57, 62, 65]),  # Dm
            (34, [46, 53, 58, 62]),  # Bb
            (43, [50, 55, 58, 62]),  # Gm
            (45, [52, 57, 61, 64]),  # A
        ],
        "pad": {"amp": 0.050, "attack": 0.60, "release": 0.90, "harmonics": [(1, 1.0), (2, 0.28), (3, 0.10)]},
        "bass": {"amp": 0.18, "steps": "x.......x.......", "tau": 0.60},
        "pluck": {"amp": 0.085, "steps": "....x.......x...", "octave": 12, "tau": 0.34, "harmonics": [(1, 1.0), (2, 0.35), (3, 0.12)]},
        "kick": {"amp": 0.14, "steps": "x.......x......."},
        "hat": {"amp": 0.018, "steps": "..............x.", "tau": 0.030},
        "snare": None,
        "tick": {"amp": 0.036, "steps": "..x...x...x...x.", "tau": 0.014},
    },
    "unable-tech-dev-reel": {
        "id": "tech-pulse",
        "label": "Tech pulse",
        "bpm": 112,
        "swing": 0.0,
        "seed": 3303,
        "chords": [
            (40, [52, 59, 64, 67]),  # Em
            (36, [48, 55, 60, 64]),  # C
            (43, [50, 55, 59, 62]),  # G
            (38, [50, 57, 62, 66]),  # D
        ],
        "pad": {"amp": 0.040, "attack": 0.10, "release": 0.25, "harmonics": [(1, 1.0), (2, 0.25), (3, 0.08)]},
        "bass": {"amp": 0.16, "steps": "x.x.x.x.x.x.x.x.", "tau": 0.13},
        "pluck": {"amp": 0.055, "steps": "x.xxx.xxx.xxx.xx", "octave": 12, "tau": 0.085, "harmonics": [(1, 1.0), (2, 0.45), (3, 0.18)]},
        "kick": {"amp": 0.22, "steps": "x...x...x...x..."},
        "hat": {"amp": 0.030, "steps": "x.x.x.x.x.x.x.x.", "tau": 0.016},
        "snare": {"amp": 0.060, "steps": "....x.......x...", "tau": 0.075},
        "tick": None,
    },
    "overthinking-whatif-reel": {
        "id": "cozy-lullaby",
        "label": "Cozy lullaby",
        "bpm": 84,
        "swing": 0.10,
        "seed": 4404,
        "chords": [
            (41, [53, 57, 60, 64]),  # Fmaj7
            (38, [50, 53, 57, 60]),  # Dm7
            (34, [46, 53, 57, 62]),  # Bbmaj7
            (36, [48, 52, 55, 62]),  # Cadd9
        ],
        "pad": {"amp": 0.052, "attack": 0.40, "release": 0.80, "harmonics": [(1, 1.0), (2, 0.15), (3, 0.04)]},
        "bass": {"amp": 0.15, "steps": "x.......x.......", "tau": 0.50},
        "pluck": {"amp": 0.065, "steps": "..x.x.....x.x...", "octave": 24, "tau": 0.24, "harmonics": [(1, 1.0), (2, 0.15), (3, 0.05)]},
        "kick": {"amp": 0.11, "steps": "x..............."},
        "hat": {"amp": 0.020, "steps": "..x...x...x...x.", "tau": 0.022},
        "snare": None,
        "tick": None,
    },
}
DEFAULT_STYLE_KEY = "crimson-editorial-reel"


def style_for_skill(skill_id: str) -> dict:
    return MUSIC_STYLES.get(str(skill_id or ""), MUSIC_STYLES[DEFAULT_STYLE_KEY])


def _midi_hz(note: float) -> float:
    return 440.0 * (2.0 ** ((note - 69.0) / 12.0))


def _hit(pattern: str | None, step_index: int) -> bool:
    return bool(pattern) and pattern[step_index % len(pattern)] in "xX"


def _tone(
    freq: float,
    dur_s: float,
    amp: float,
    harmonics,
    *,
    attack: float,
    tau: float | None = None,
    release: float = 0.0,
    lfo_hz: float = 0.0,
    lfo_depth: float = 0.0,
) -> list[float]:
    """One additive tone with attack / exponential decay / release envelope."""
    n = max(2, int(round(dur_s * SR)))
    atk_n = max(1, min(n, int(round(attack * SR))))
    rel_n = max(0, min(n, int(round(release * SR)))) if release > 0 else 0
    out = [0.0] * n
    hs = [(2.0 * math.pi * freq * h / SR, a) for h, a in harmonics if a]
    tau_samples = tau * SR if tau else None
    lfo_step = 2.0 * math.pi * lfo_hz / SR if (lfo_hz and lfo_depth) else 0.0
    sin = math.sin
    exp = math.exp
    for i in range(n):
        if i < atk_n:
            env = i / atk_n
        elif rel_n and i >= n - rel_n:
            env = (n - 1 - i) / rel_n
        else:
            env = 1.0
        if tau_samples:
            env *= exp(-i / tau_samples)
        if lfo_step:
            env *= 1.0 - lfo_depth + lfo_depth * 0.5 * (1.0 + sin(lfo_step * i))
        if env <= 0.0:
            continue
        s = 0.0
        for w, a in hs:
            s += a * sin(w * i)
        out[i] = s * env * amp
    return out


def _kick(amp: float, dur: float = 0.26) -> list[float]:
    n = max(2, int(round(dur * SR)))
    out = [0.0] * n
    phase = 0.0
    atk = max(1, int(0.004 * SR))
    for i in range(n):
        t = i / SR
        f = 45.0 + 95.0 * math.exp(-t / 0.024)
        phase += 2.0 * math.pi * f / SR
        env = math.exp(-t / 0.075)
        if i < atk:
            env *= i / atk
        out[i] = math.sin(phase) * env * amp
    return out


def _noise_burst(
    amp: float,
    tau: float,
    dur: float,
    seed: int,
    *,
    hp: float = 0.86,
    tone_freq: float = 0.0,
    tone_mix: float = 0.0,
    tone_amp: float = 0.0,
) -> list[float]:
    rng = random.Random(seed)
    n = max(2, int(round(dur * SR)))
    out = [0.0] * n
    prev = 0.0
    atk = max(1, int(0.002 * SR))
    two_pi = 2.0 * math.pi
    sin = math.sin
    for i in range(n):
        t = i / SR
        w = rng.uniform(-1.0, 1.0)
        hpv = w - hp * prev
        prev = w
        s = hpv
        if tone_amp:
            s = s * (1.0 - tone_mix) + tone_amp * sin(two_pi * tone_freq * t)
        env = math.exp(-t / tau)
        if i < atk:
            env *= i / atk
        out[i] = s * env * amp
    return out


def _mix(left: list[float], right: list[float], start: int, samples: list[float], pan: float) -> None:
    total = len(left)
    if start >= total or not samples:
        return
    angle = (pan + 1.0) * math.pi / 4.0
    gl = math.cos(angle)
    gr = math.sin(angle)
    end = min(total, start + len(samples))
    for idx in range(start, end):
        s = samples[idx - start]
        left[idx] += s * gl
        right[idx] += s * gr


def synthesize_music(style: dict, duration: float, out_path: Path) -> Path:
    """Synthesise a deterministic, style-matched stereo music bed (48 kHz WAV)."""
    duration = max(1.2, float(duration))
    out_path = Path(out_path)
    total_n = int(round(duration * SR))
    left = [0.0] * total_n
    right = [0.0] * total_n

    bpm = float(style["bpm"])
    bar_dur = 4.0 * 60.0 / bpm
    step = bar_dur / 16.0
    swing = float(style.get("swing") or 0.0)
    chords = style["chords"]
    seed = int(style.get("seed") or 1)
    cache: dict = {}
    arp_counter = 0
    noise_variant = 0

    def cached(key, builder):
        value = cache.get(key)
        if value is None:
            value = builder()
            cache[key] = value
        return value

    pad = style.get("pad") or {}
    bass = style.get("bass") or {}
    pluck = style.get("pluck") or {}
    kick = style.get("kick") or {}
    hat = style.get("hat") or {}
    snare = style.get("snare") or {}
    tick = style.get("tick") or {}

    n_bars = int(math.ceil(duration / bar_dur)) + 1
    for bar in range(n_bars):
        bar_t = bar * bar_dur
        if bar_t >= duration:
            break
        bass_note, chord = chords[bar % len(chords)]
        start_bar = int(round(bar_t * SR))

        if pad and pad.get("amp"):
            pad_dur = bar_dur * 1.04
            harm = tuple(pad.get("harmonics") or [(1, 1.0)])
            for k, note in enumerate(chord):
                freq = _midi_hz(note)
                amp = float(pad["amp"])
                attack = float(pad.get("attack", 0.3))
                release = float(pad.get("release", 0.6))

                def build_pad(freq=freq, amp=amp, attack=attack, release=release, harm=harm, pad_dur=pad_dur):
                    return _tone(freq, pad_dur, amp, harm, attack=attack, release=release, lfo_hz=0.22, lfo_depth=0.10)

                samples = cached(("pad", round(freq, 2), round(pad_dur, 3), amp, attack, release, harm), build_pad)
                pan = (-0.42, 0.30, -0.22, 0.42)[k % 4]
                _mix(left, right, start_bar, samples, pan)

        for s in range(16):
            t = bar_t + s * step + (swing * step * 0.5 if (s % 2 == 1) else 0.0)
            if t >= duration:
                break
            start = int(round(t * SR))

            if bass and _hit(bass.get("steps"), s):
                freq = _midi_hz(bass_note)
                amp = float(bass.get("amp", 0.15))
                tau = float(bass.get("tau", 0.4))
                bdur = min(1.4, max(0.35, step * 2.4))
                samples = cached(
                    ("bass", bass_note, round(bdur, 3), amp, tau),
                    lambda freq=freq, amp=amp, tau=tau, bdur=bdur: _tone(freq, bdur, amp, [(1, 1.0), (2, 0.22)], attack=0.008, tau=tau, release=0.03),
                )
                _mix(left, right, start, samples, 0.0)

            if pluck and _hit(pluck.get("steps"), s):
                note = chord[arp_counter % len(chord)] + int(pluck.get("octave") or 12)
                arp_counter += 1
                freq = _midi_hz(note)
                amp = float(pluck.get("amp", 0.07))
                tau = float(pluck.get("tau", 0.15))
                harm = tuple(pluck.get("harmonics") or [(1, 1.0), (2, 0.3)])
                samples = cached(
                    ("pluck", round(freq, 2), amp, tau, harm),
                    lambda freq=freq, amp=amp, tau=tau, harm=harm: _tone(freq, 0.75, amp, harm, attack=0.004, tau=tau, release=0.02),
                )
                pan = -0.32 if (arp_counter % 2) else 0.32
                _mix(left, right, start, samples, pan)

            if kick and _hit(kick.get("steps"), s):
                amp = float(kick.get("amp", 0.2))
                samples = cached(("kick", amp), lambda amp=amp: _kick(amp))
                _mix(left, right, start, samples, 0.0)

            if hat and _hit(hat.get("steps"), s):
                amp = float(hat.get("amp", 0.03))
                tau = float(hat.get("tau", 0.02))
                variant = noise_variant % 4
                noise_variant += 1
                hit_seed = seed + variant
                samples = cached(
                    ("hat", amp, tau, variant),
                    lambda amp=amp, tau=tau, hit_seed=hit_seed: _noise_burst(amp, tau, max(0.05, tau * 4.0), hit_seed, hp=0.92),
                )
                _mix(left, right, start, samples, 0.25 if variant % 2 else -0.20)

            if snare and _hit(snare.get("steps"), s):
                amp = float(snare.get("amp", 0.06))
                tau = float(snare.get("tau", 0.075))
                variant = noise_variant % 4
                noise_variant += 1
                hit_seed = seed + 50 + variant
                samples = cached(
                    ("snare", amp, tau, variant),
                    lambda amp=amp, tau=tau, hit_seed=hit_seed: _noise_burst(
                        amp, tau, 0.22, hit_seed, hp=0.55, tone_freq=185.0, tone_mix=0.35, tone_amp=1.4
                    ),
                )
                _mix(left, right, start, samples, -0.08)

            if tick and _hit(tick.get("steps"), s):
                amp = float(tick.get("amp", 0.035))
                tau = float(tick.get("tau", 0.012))
                variant = noise_variant % 4
                noise_variant += 1
                hit_seed = seed + 90 + variant
                samples = cached(
                    ("tick", amp, tau, variant),
                    lambda amp=amp, tau=tau, hit_seed=hit_seed: _noise_burst(amp, tau, 0.05, hit_seed, hp=0.95),
                )
                _mix(left, right, start, samples, 0.18 if variant % 2 else -0.18)

    # Gentle fade-in/out so the bed never clicks at scene or video edges.
    fade_in = min(int(0.35 * SR), total_n // 4)
    for i in range(fade_in):
        g = i / fade_in
        left[i] *= g
        right[i] *= g
    fade_out = min(int(1.1 * SR), total_n // 3)
    for i in range(fade_out):
        g = i / fade_out
        j = total_n - 1 - i
        left[j] *= g
        right[j] *= g

    peak = 0.0
    for v in left:
        av = -v if v < 0 else v
        if av > peak:
            peak = av
    for v in right:
        av = -v if v < 0 else v
        if av > peak:
            peak = av
    scale = (MUSIC_PEAK / peak) if peak > 1e-6 else 0.0

    pcm = array.array("h")
    append = pcm.append
    for i in range(total_n):
        l = int(left[i] * scale * 32767.0)
        r = int(right[i] * scale * 32767.0)
        if l > 32767:
            l = 32767
        elif l < -32768:
            l = -32768
        if r > 32767:
            r = 32767
        elif r < -32768:
            r = -32768
        append(l)
        append(r)
    if sys.byteorder == "big":
        pcm.byteswap()

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as writer:
        writer.setnchannels(2)
        writer.setsampwidth(2)
        writer.setframerate(SR)
        writer.writeframes(pcm.tobytes())
    return out_path


# ── Local offline text-to-speech ─────────────────────────────────────────────

_SAPI_VOICES_PS = (
    "Add-Type -AssemblyName System.Speech; "
    "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
    "$s.GetInstalledVoices() | ForEach-Object { $v = $_.VoiceInfo; "
    "if ($_.Enabled) { Write-Output ($v.Name + '|' + $v.Culture.Name) } }"
)

_SAPI_SCRIPT = """param(
    [Parameter(Mandatory=$true)][string]$TextFile,
    [Parameter(Mandatory=$true)][string]$OutFile,
    [string]$Voice = "",
    [int]$Rate = 0
)
Add-Type -AssemblyName System.Speech
$text = [System.IO.File]::ReadAllText($TextFile, [System.Text.Encoding]::UTF8)
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    if ($Voice) {
        try { $synth.SelectVoice($Voice) } catch { }
    }
    $synth.Rate = [Math]::Max(-10, [Math]::Min(10, $Rate))
    $synth.Volume = 100
    $synth.SetOutputToWaveFile($OutFile)
    $synth.Speak($text)
} finally {
    $synth.Dispose()
}
"""


def _powershell_exe() -> str | None:
    exe = shutil.which("powershell") or shutil.which("pwsh")
    if exe:
        return exe
    if os.name == "nt":
        candidate = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        if candidate.is_file():
            return str(candidate)
    return None


@lru_cache(maxsize=1)
def _windows_sapi_voices() -> tuple[tuple[str, str], ...]:
    exe = _powershell_exe()
    if not exe:
        return ()
    try:
        proc = subprocess.run(
            [exe, "-NoProfile", "-NonInteractive", "-Command", _SAPI_VOICES_PS],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=25,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ()
    if proc.returncode != 0:
        return ()
    voices: list[tuple[str, str]] = []
    for line in (proc.stdout or b"").decode("utf-8", errors="replace").splitlines():
        if "|" not in line:
            continue
        name, culture = line.split("|", 1)
        name, culture = name.strip(), culture.strip()
        if name:
            voices.append((name, culture))
    return tuple(voices)


@lru_cache(maxsize=1)
def _say_voices() -> tuple[tuple[str, str], ...]:
    exe = shutil.which("say")
    if not exe:
        return ()
    try:
        proc = subprocess.run([exe, "-v", "?"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return ()
    voices: list[tuple[str, str]] = []
    for line in (proc.stdout or b"").decode("utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) >= 2 and "_" in parts[1]:
            voices.append((parts[0], parts[1].replace("_", "-")))
    return tuple(voices)


_FEMALE_HINTS = ("zira", "hazel", "heera", "aria", "jenny", "sonia", "susan", "eva", "samantha", "karen", "moira", "tessa", "veena", "lekha")
_MALE_HINTS = ("david", "mark", "ravi", "george", "alex", "daniel", "rishi")


def _pick_local_voice(voices, language: str, voice_name: str = "", voice_accent: str = "") -> str:
    """Pick the best English voice matching requested gender/accent."""
    english = [(name, culture) for name, culture in voices if culture.lower().startswith("en")]
    if not english:
        return ""
    accent_low = (voice_accent or "").lower()
    if language == "Hinglish" or accent_low in {"hinglish", "en-in"}:
        pref = ["en-IN", "en-GB", "en-US"]
    elif accent_low == "en-gb":
        pref = ["en-GB", "en-US", "en-IN"]
    else:
        pref = ["en-US", "en-GB", "en-IN"]
    preset = VOICE_PRESET_MAP.get(voice_name or "", {})
    want_male = preset.get("gender") == "male"

    def score(item: tuple[str, str]) -> int:
        name, culture = item
        low = name.lower()
        total = -25
        for idx, code in enumerate(pref):
            if culture.lower() == code.lower():
                total = 30 - idx * 6
                break
        if want_male:
            if any(hint in low for hint in _MALE_HINTS):
                total += 8
            if any(hint in low for hint in _FEMALE_HINTS):
                total -= 2
        else:
            if any(hint in low for hint in _FEMALE_HINTS):
                total += 6
            if any(hint in low for hint in _MALE_HINTS):
                total -= 2
        return total

    return max(english, key=score)[0]


def _local_rate(voice_name: str = "", voice_tone: str = "") -> int:
    preset = VOICE_PRESET_MAP.get(voice_name or "", {})
    rate = int(preset.get("rate") or 0)
    tone = (voice_tone or "").lower()
    if tone == "energetic":
        rate += 1
    elif tone in {"dramatic", "calm"}:
        rate -= 1
    return max(-4, min(4, rate))


def _choose_local_engine(language: str, voice_name: str = "", voice_accent: str = "", voice_tone: str = "") -> dict | None:
    rate = _local_rate(voice_name, voice_tone)
    if os.name == "nt":
        exe = _powershell_exe()
        voices = _windows_sapi_voices() if exe else ()
        if exe and voices:
            return {"engine": "sapi", "exe": exe, "voice": _pick_local_voice(voices, language, voice_name, voice_accent), "rate": rate}
        return None
    if sys.platform == "darwin":
        exe = shutil.which("say")
        if exe:
            return {"engine": "say", "exe": exe, "voice": _pick_local_voice(_say_voices(), language, voice_name, voice_accent), "rate": rate}
        return None
    for name in ("espeak-ng", "espeak"):
        exe = shutil.which(name)
        if exe:
            return {"engine": "espeak", "exe": exe, "voice": "hi" if language == "Hinglish" else "en-us", "rate": rate}
    return None


def _local_tts(text: str, language: str, stem: Path, work: Path, engine: dict | None = None) -> dict:
    """Speak one clip with the OS speech engine, saved beside ``stem``."""
    engine = engine or _choose_local_engine(language)
    if not engine:
        return {"ok": False, "reason": "No offline speech engine is installed."}
    line = re.sub(r"\s+", " ", str(text or "")).strip()
    if not line:
        return {"ok": False, "reason": "No narration text."}
    stem = Path(stem)
    work = Path(work)
    try:
        if engine["engine"] == "sapi":
            out = stem.with_suffix(".wav")
            script_path = work / "sapi_tts.ps1"
            if not script_path.is_file():
                script_path.write_text(_SAPI_SCRIPT, encoding="ascii")
            text_path = stem.with_suffix(".txt")
            text_path.write_text(line, encoding="utf-8")
            sapi_rate = int(engine.get("rate", 1))
            proc = subprocess.run(
                [
                    engine["exe"], "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                    "-File", str(script_path), "-TextFile", str(text_path), "-OutFile", str(out),
                    "-Voice", str(engine.get("voice") or ""), "-Rate", str(sapi_rate),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=60,
                check=False,
            )
            if proc.returncode != 0 or not out.is_file() or out.stat().st_size < 512:
                return {"ok": False, "reason": "Windows speech synthesis failed.", "fatal": True}
            return {"ok": True, "path": out, "engine": "sapi", "voice": engine.get("voice") or "Windows SAPI"}
        if engine["engine"] == "say":
            out = stem.with_suffix(".aiff")
            text_path = stem.with_suffix(".txt")
            text_path.write_text(line, encoding="utf-8")
            args = [engine["exe"]]
            if engine.get("voice"):
                args += ["-v", engine["voice"]]
            args += ["-o", str(out), "-f", str(text_path)]
            proc = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60, check=False)
            if proc.returncode != 0 or not out.is_file() or out.stat().st_size < 512:
                return {"ok": False, "reason": "macOS speech synthesis failed.", "fatal": True}
            return {"ok": True, "path": out, "engine": "say", "voice": engine.get("voice") or "macOS say"}
        if engine["engine"] == "espeak":
            out = stem.with_suffix(".wav")
            proc = subprocess.run(
                [engine["exe"], "-v", str(engine.get("voice") or "en-us"), "-s", "165", "-w", str(out), "--stdin"],
                input=line.encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=60,
                check=False,
            )
            if proc.returncode != 0 or not out.is_file() or out.stat().st_size < 512:
                return {"ok": False, "reason": "espeak speech synthesis failed.", "fatal": True}
            return {"ok": True, "path": out, "engine": "espeak", "voice": engine.get("voice") or "espeak"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "reason": "Offline speech synthesis timed out.", "fatal": True}
    except OSError:
        return {"ok": False, "reason": "Offline speech synthesis could not be started.", "fatal": True}
    return {"ok": False, "reason": "Unsupported offline speech engine.", "fatal": True}


# ── Narration collection (Gemini TTS first, local voice fallback) ────────────

def _clean_text(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _short_reason(exc: Exception) -> str:
    text = re.sub(r"\s+", " ", str(exc or "")).strip()
    return text[:220] if text else "Audio generation was unavailable."


def _empty_narration_info(count: int) -> dict:
    return {
        "narration": False,
        "narration_source": "none",
        "voice": "",
        "voice_engine": None,
        "scenes_narrated": 0,
        "scenes_total": count,
        "gemini_tts": {"attempted": False, "ok": False, "model": None, "reason": None},
        "local_tts": {"used": False, "engine": None, "voice": None},
    }


def _finalize_narration_info(clips: list[dict | None], info: dict) -> dict:
    result = dict(info)
    result["gemini_tts"] = dict(info.get("gemini_tts") or {})
    result["local_tts"] = dict(info.get("local_tts") or {})
    used = [clip for clip in clips if clip]
    result["scenes_total"] = len(clips)
    result["scenes_narrated"] = len(used)
    result["narration"] = bool(used)
    if not used:
        result["narration_source"] = "none"
        result["voice"] = ""
        result["voice_engine"] = None
        return result
    sources = {clip.get("source") for clip in used}
    has_gemini = "gemini" in sources
    has_local = "local" in sources
    if has_gemini and has_local:
        result["narration_source"] = "mixed"
    elif has_gemini:
        result["narration_source"] = "gemini"
    else:
        result["narration_source"] = "local"
    engines: list[str] = []
    gem_voices: list[str] = []
    local_voices: list[str] = []
    for clip in used:
        engine = clip.get("engine") or clip.get("source") or "voice"
        voice = clip.get("voice") or engine
        if engine not in engines:
            engines.append(engine)
        if clip.get("source") == "gemini":
            if voice not in gem_voices:
                gem_voices.append(voice)
        elif voice not in local_voices:
            local_voices.append(voice)
    result["voice_engine"] = engines[0] if len(engines) == 1 else "mixed"
    parts: list[str] = []
    if gem_voices:
        parts.append(" + ".join(gem_voices) + " · Gemini TTS")
    if local_voices:
        parts.append(" + ".join(local_voices))
    result["voice"] = " + ".join(part for part in parts if part)
    return result


def _gemini_wav_cached(
    api_key: str,
    model: str,
    text: str,
    language: str,
    cache_dir: Path,
    *,
    voice_name: str = "",
    voice_accent: str = "",
    voice_tone: str = "",
) -> bytes:
    voice = (voice_name or "").strip() or config.gemini_tts_voice()
    cache_key = hashlib.sha256(
        f"gemini-tts|v2|{model}|{voice}|{language}|{voice_accent}|{voice_tone}|{text}".encode("utf-8")
    ).hexdigest()
    cache_path = Path(cache_dir) / f"{cache_key}.wav"
    try:
        if cache_path.is_file():
            cached = cache_path.read_bytes()
            if cached[:4] == b"RIFF" and len(cached) > 1024:
                return cached
    except OSError:
        pass
    result = gemini.synthesize_speech(
        api_key,
        text,
        language=language,
        model=model,
        voice_name=voice,
        voice_accent=voice_accent,
        voice_tone=voice_tone,
    )
    data = result["wav"]
    try:
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        tmp = cache_path.with_suffix(".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, cache_path)
    except OSError:
        log.info("Gemini TTS clip could not be cached; continuing without cache.")
    return data


def _collect_narration(
    api_key: str | None,
    scenes: list[dict],
    language: str,
    work: Path,
    cache_dir: Path,
    *,
    voice_name: str = "",
    voice_accent: str = "",
    voice_tone: str = "",
    voice_engine: str = "auto",
    speed_shift: float = 1.0,
) -> tuple[list[dict | None], dict]:
    """Return one raw voice clip per narrated scene plus narration metadata.

    Order of preference: Gemini TTS (free tier) → local OS speech.
    Never raises for provider failures.
    """
    texts = [_clean_text(scene.get("narration")) for scene in scenes]
    clips: list[dict | None] = [None] * len(scenes)
    info = _empty_narration_info(len(scenes))
    if not any(texts):
        return clips, info

    chosen_voice = (voice_name or "").strip() or config.gemini_tts_voice()
    chosen_engine = (voice_engine or "auto").strip().lower()

    # 1. Gemini TTS (unless user explicitly requested offline-only)
    gemini_ready = False
    missing = [i for i, text in enumerate(texts) if text and clips[i] is None]
    try_gemini = bool(missing) and chosen_engine != "local" and api_key and config.gemini_tts_enabled()
    if try_gemini:
        info["gemini_tts"]["attempted"] = True
        try:
            candidates = gemini.tts_model_candidates(api_key, preferred=config.gemini_tts_model())
        except Exception as exc:  # noqa: BLE001 - TTS is optional
            candidates = []
            info["gemini_tts"]["reason"] = _short_reason(exc)
            log.info("Gemini TTS model discovery failed: %s", type(exc).__name__)
        if not candidates:
            if not info["gemini_tts"]["reason"]:
                info["gemini_tts"]["reason"] = "No Gemini TTS model is available for this key."
        else:
            for model in candidates[:3]:
                temp_clips = list(clips)
                first_ok = False
                stop_models = False
                failure = None
                for i in missing:
                    text = texts[i]
                    if not text:
                        continue
                    try:
                        wav_bytes = _gemini_wav_cached(
                            api_key,
                            model,
                            text,
                            language,
                            cache_dir,
                            voice_name=chosen_voice,
                            voice_accent=voice_accent,
                            voice_tone=voice_tone,
                        )
                        raw = work / f"narr_gemini_{i:02d}.wav"
                        raw.write_bytes(wav_bytes)
                        temp_clips[i] = {
                            "raw": raw,
                            "source": "gemini",
                            "engine": "gemini-tts",
                            "voice": chosen_voice,
                            "model": model,
                            "speed_applied": False,
                        }
                        first_ok = True
                    except gemini.GeminiTTSError as exc:
                        failure = _short_reason(exc)
                        if not first_ok and exc.model_miss:
                            stop_models = False
                        else:
                            stop_models = True
                        break
                    except Exception as exc:  # noqa: BLE001
                        failure = "Gemini TTS request failed."
                        stop_models = True
                        log.warning("Gemini TTS failed for scene %s: %s", i + 1, type(exc).__name__)
                        break
                if first_ok:
                    clips = temp_clips
                    info["gemini_tts"]["ok"] = True
                    info["gemini_tts"]["model"] = model
                    info["gemini_tts"]["reason"] = failure
                    gemini_ready = True
                    break
                info["gemini_tts"]["reason"] = failure or info["gemini_tts"]["reason"]
                if stop_models:
                    break

    missing = [i for i, text in enumerate(texts) if text and clips[i] is None]
    if missing:
        engine = _choose_local_engine(language, chosen_voice, voice_accent, voice_tone)
        if engine:
            info["local_tts"]["engine"] = engine["engine"]
            for i in missing:
                result = _local_tts(texts[i], language, work / f"narr_local_{i:02d}", work, engine=engine)
                if result.get("ok"):
                    clips[i] = {
                        "raw": result["path"],
                        "source": "local",
                        "engine": result.get("engine") or engine["engine"],
                        "voice": result.get("voice") or engine.get("voice") or engine["engine"],
                        "model": None,
                    }
                    info["local_tts"]["used"] = True
                    info["local_tts"]["voice"] = result.get("voice") or engine.get("voice")
                elif result.get("fatal"):
                    log.warning("Local TTS failed: %s", result.get("reason"))
                    break
        else:
            log.info("No local speech engine is available; narration scenes will use music only.")

    if not gemini_ready and info["gemini_tts"]["attempted"] and not info["gemini_tts"]["ok"]:
        log.info("Gemini TTS unavailable (%s); narration uses %s.", info["gemini_tts"]["reason"], "local voice" if info["local_tts"]["used"] else "music only")
    return clips, _finalize_narration_info(clips, info)


# ── Scene timing, fitting and mixing ─────────────────────────────────────────

def _retime_script(script: dict, durations: list[float]) -> dict:
    updated = json.loads(json.dumps(script))
    scenes = updated.get("scenes") or []
    cursor = 0.0
    for scene, duration in zip(scenes, durations):
        value = round(float(duration), 2)
        scene["duration_seconds"] = value
        scene["start"] = round(cursor, 2)
        cursor += value
        scene["end"] = round(cursor, 2)
    updated["total_duration"] = round(cursor, 2)
    return updated


def _plan_scene(duration: float, voice_seconds: float, has_voice: bool) -> dict:
    """Decide a scene's final duration, narration tempo and whether to trim it.

    Short narration plays at 1.0x. Slightly long narration speeds up gently
    (up to MAX_TEMPO). Anything longer extends the scene (up to
    MAX_SCENE_EXTENSION) so the voice-over stays intelligible instead of
    becoming a chipmunk rush; only extreme cases fade the last words out.
    """
    d = round(max(1.2, min(float(duration or 4.0), 30.0)), 2)
    if not has_voice or voice_seconds <= 0.05:
        return {"duration": d, "speed": 1.0, "trimmed": False, "slot": max(0.5, d - LEAD_IN - TAIL_OUT)}
    slot = max(0.5, d - LEAD_IN - TAIL_OUT)
    if voice_seconds <= slot:
        return {"duration": d, "speed": 1.0, "trimmed": False, "slot": slot}
    needed_speed = voice_seconds / slot
    if needed_speed <= MAX_TEMPO + 1e-9:
        return {"duration": d, "speed": round(needed_speed, 4), "trimmed": False, "slot": slot}
    ideal = LEAD_IN + voice_seconds / MAX_TEMPO + TAIL_OUT
    new_d = min(d + MAX_SCENE_EXTENSION, max(d, math.ceil(ideal * 10.0) / 10.0))
    new_d = round(new_d, 2)
    new_slot = max(0.5, new_d - LEAD_IN - TAIL_OUT)
    speed_after = voice_seconds / new_slot
    if speed_after <= MAX_TEMPO + 1e-9:
        return {"duration": new_d, "speed": round(max(1.0, speed_after), 4), "trimmed": False, "slot": new_slot}
    return {"duration": new_d, "speed": MAX_TEMPO, "trimmed": True, "slot": new_slot}


def _run_ff(args: list[str], cwd: Path, timeout: int = 180) -> None:
    try:
        proc = subprocess.run(
            args,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise AudioError("Audio processing timed out.") from exc
    except OSError as exc:
        raise AudioError("FFmpeg could not be started for audio.") from exc
    if proc.returncode != 0:
        tail = (proc.stderr or b"").decode("utf-8", errors="replace").strip().splitlines()[-3:]
        raise AudioError("Audio FFmpeg failed: " + " | ".join(tail)[:300])


def _wav_info(path: Path) -> dict:
    with wave.open(str(path), "rb") as reader:
        return {
            "channels": reader.getnchannels(),
            "width": reader.getsampwidth(),
            "rate": reader.getframerate(),
            "frames": reader.getnframes(),
        }


def _write_silence(path: Path, seconds: float) -> None:
    frames = max(1, int(round(seconds * SR)))
    with wave.open(str(path), "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(SR)
        writer.writeframes(b"\x00\x00" * frames)


def _to_clean_wav(raw: Path, clean: Path) -> None:
    _run_ff(
        [
            find_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw), "-vn", "-map_metadata", "-1",
            "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(clean),
        ],
        clean.parent,
    )
    if not clean.is_file() or clean.stat().st_size < 200:
        raise AudioError("A narration clip could not be decoded.")


def _fit_scene_voice(clean: Path, duration: float, speed: float, trimmed: bool, slot: float, out: Path) -> None:
    target_frames = max(1, int(round(duration * SR)))
    filters: list[str] = []
    if speed > 1.005:
        filters.append(f"atempo={min(2.0, max(0.5, speed)):.4f}")
    filters.append(f"aresample={SR}")
    filters.append(f"adelay={int(round(LEAD_IN * 1000))}:all=1")
    if trimmed:
        fade_start = max(0.0, LEAD_IN + slot - 0.12)
        filters.append(f"afade=t=out:st={fade_start:.3f}:d=0.12")
    filters.append("asetpts=N/SR/TB")
    filters.append(f"apad=whole_len={target_frames}")
    filters.append(f"atrim=end_sample={target_frames}")
    filters.append("asetpts=N/SR/TB")
    _run_ff(
        [
            find_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(clean), "-af", ",".join(filters),
            "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(out),
        ],
        out.parent,
    )
    info = _wav_info(out)
    actual = info["frames"] / float(info["rate"])
    if info["rate"] != SR or info["channels"] != 1 or abs(actual - duration) > 0.05:
        raise AudioError(f"A narration clip did not fit its scene timeline ({actual:.3f}s vs {duration:.3f}s).")


def _concat_scene_voices(files: list[Path], out: Path) -> None:
    ffmpeg = find_ffmpeg()
    args = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"]
    for path in files:
        args += ["-i", str(path)]
    if len(files) == 1:
        args += ["-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(out)]
    else:
        graph = "".join(f"[{i}:a]" for i in range(len(files))) + f"concat=n={len(files)}:v=0:a=1[out]"
        args += ["-filter_complex", graph, "-map", "[out]", "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(out)]
    _run_ff(args, out.parent)


def _mix_tracks(narration: Path | None, music: Path | None, total: float, out: Path) -> None:
    ffmpeg = find_ffmpeg()
    target_frames = max(1, int(round(total * SR)))
    fade_start = max(0.0, total - 0.55)
    fade = f"afade=t=out:st={fade_start:.3f}:d=0.55"
    pad_and_trim = f"asetpts=N/SR/TB,apad=whole_len={target_frames},atrim=end_sample={target_frames},asetpts=N/SR/TB"
    args = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"]
    if narration and music:
        graph = (
            f"[0:a]loudnorm=I=-16:TP=-1.5:LRA=11,aresample={SR},{pad_and_trim}[narr];"
            f"[1:a]volume=1.0,aresample={SR},{pad_and_trim}[music];"
            "[narr][music]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,"
            f"alimiter=limit=0.95,{pad_and_trim},{fade}[a]"
        )
        args += ["-i", str(narration), "-i", str(music), "-filter_complex", graph, "-map", "[a]"]
    elif narration:
        graph = f"[0:a]loudnorm=I=-16:TP=-1.5:LRA=11,aresample={SR},alimiter=limit=0.95,{pad_and_trim},{fade}[a]"
        args += ["-i", str(narration), "-filter_complex", graph, "-map", "[a]"]
    elif music:
        graph = f"[0:a]volume=1.15,aresample={SR},{pad_and_trim},{fade},alimiter=limit=0.95[a]"
        args += ["-i", str(music), "-filter_complex", graph, "-map", "[a]"]
    else:
        raise AudioError("No audio tracks are available to mix.")
    args += ["-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out)]
    _run_ff(args, out.parent)
    info = _wav_info(out)
    seconds = info["frames"] / float(info["rate"])
    if info["rate"] != SR or info["channels"] != 2 or abs(seconds - total) > 0.2 or info["frames"] < SR // 2:
        raise AudioError(f"Mixed audio has an unexpected format or length ({seconds:.3f}s vs {total:.3f}s, {info['rate']}Hz, {info['channels']}ch).")


def _no_audio_meta(style: dict, info: dict, reason: str = "") -> dict:
    meta = {
        "has_audio": False,
        "music": False,
        "narration": False,
        "narration_source": "none",
        "voice": "",
        "scenes_narrated": 0,
        "scenes_total": int(info.get("scenes_total") or 0),
        "music_style": style["id"],
        "music_label": style["label"],
        "gemini_tts": info.get("gemini_tts") or {"attempted": False, "ok": False, "model": None, "reason": None},
        "local_tts": info.get("local_tts") or {"used": False, "engine": None, "voice": None},
    }
    if reason:
        meta["reason"] = reason[:220]
    return meta


def build_audio_track(
    skill_id: str,
    project: dict,
    script: dict,
    work_dir: Path,
    api_key: str | None = None,
) -> dict:
    """Build the finished audio WAV for a draft.

    Returns ``{"path": Path | None, "script": dict, "meta": dict}``. The script
    copy may have slightly longer scenes so voice-over never has to rush. The
    returned meta is JSON-safe for the projects/versions tables and the UI.
    Nothing here raises for provider or synthesis failures: a draft always
    renders, with music-only or silent output as the last resort.
    """
    work = Path(work_dir).resolve()
    work.mkdir(parents=True, exist_ok=True)
    style = style_for_skill(skill_id)
    scenes = script.get("scenes") or []
    if not scenes:
        return {"path": None, "script": script, "meta": _no_audio_meta(style, _empty_narration_info(0), "Storyboard has no scenes.")}

    language = str(project.get("language") or "English")
    voice_name = str(project.get("voice_name") or "").strip() or config.gemini_tts_voice()
    voice_accent = str(project.get("voice_accent") or "").strip()
    voice_tone = str(project.get("voice_tone") or "").strip()
    voice_engine = str(project.get("voice_engine") or "auto").strip() or "auto"
    speed_shift = clamp_speed(project.get("speed_shift"), 1.0)
    include_music = project.get("include_music")
    if include_music is None:
        include_music = True
    else:
        include_music = bool(int(include_music)) if isinstance(include_music, (int, str)) and str(include_music).isdigit() else bool(include_music)
    out_wav = work / "audio_track.wav"

    try:
        clips, info = _collect_narration(
            api_key,
            scenes,
            language,
            work,
            config.audio_cache_dir(),
            voice_name=voice_name,
            voice_accent=voice_accent,
            voice_tone=voice_tone,
            voice_engine=voice_engine,
            speed_shift=speed_shift,
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("Narration collection failed")
        clips, info = [None] * len(scenes), _empty_narration_info(len(scenes))
        info["gemini_tts"]["reason"] = _short_reason(exc)

    # Decode each raw voice clip to 48 kHz mono WAV and apply FFmpeg speed shift
    # ONLY if the provider did not already shift speed natively (prevents double-shifting).
    clean_paths: list[Path | None] = [None] * len(scenes)
    voice_seconds = [0.0] * len(scenes)
    for i, clip in enumerate(clips):
        if not clip:
            continue
        try:
            clean = work / f"narr_clean_{i:02d}.wav"
            _to_clean_wav(Path(clip["raw"]), clean)
            if not clip.get("speed_applied") and abs(speed_shift - 1.0) >= 0.02:
                shifted = work / f"narr_speed_{i:02d}.wav"
                apply_speed_shift_to_file(clean, shifted, speed_shift)
                clean = shifted
            wav = _wav_info(clean)
            seconds = wav["frames"] / float(wav["rate"])
            if seconds < 0.05:
                raise AudioError("Voice clip is empty.")
            clean_paths[i] = clean
            voice_seconds[i] = seconds
        except Exception as exc:  # noqa: BLE001
            log.warning("Dropping unusable narration clip for scene %s: %s", i + 1, type(exc).__name__)
            clips[i] = None
            clean_paths[i] = None
            voice_seconds[i] = 0.0
    info = _finalize_narration_info(clips, info)

    base_durations = [float(scene.get("duration_seconds") or 4.0) for scene in scenes]
    plan = [
        _plan_scene(base_durations[i], voice_seconds[i], clean_paths[i] is not None)
        for i in range(len(scenes))
    ]
    durations = [item["duration"] for item in plan]
    total = round(sum(durations), 2)
    retimed_script = _retime_script(script, durations)

    scene_files: list[Path] = []
    for i, provision in enumerate(plan):
        scene_wav = work / f"scene_{i:02d}.wav"
        if clean_paths[i] is not None:
            try:
                _fit_scene_voice(
                    clean_paths[i], provision["duration"], provision["speed"],
                    provision["trimmed"], provision["slot"], scene_wav,
                )
            except Exception as exc:  # noqa: BLE001
                log.warning("Could not fit narration for scene %s: %s", i + 1, exc)
                clips[i] = None
                clean_paths[i] = None
                _write_silence(scene_wav, provision["duration"])
        else:
            _write_silence(scene_wav, provision["duration"])
        scene_files.append(scene_wav)
    info = _finalize_narration_info(clips, info)

    music_wav = work / "music.wav"
    music_ok = False
    if include_music:
        try:
            synthesize_music(style, total + 0.4, music_wav)
            music_ok = True
        except Exception as exc:  # noqa: BLE001
            log.warning("Music bed synthesis failed: %s", type(exc).__name__)

    narration_wav = work / "narration.wav"
    narration_ok = bool(info["narration"])
    if narration_ok:
        try:
            _concat_scene_voices(scene_files, narration_wav)
        except Exception as exc:  # noqa: BLE001
            log.warning("Narration timeline could not be built: %s", type(exc).__name__)
            narration_ok = False

    # Mix with graceful degradation: both → music-only → narration-only.
    attempts: list[tuple[str, Path | None, Path | None]] = []
    if narration_ok and music_ok:
        attempts = [("both", narration_wav, music_wav), ("music", None, music_wav), ("narration", narration_wav, None)]
    elif narration_ok:
        attempts = [("narration", narration_wav, None)]
    elif music_ok:
        attempts = [("music", None, music_wav)]
    mixed_mode = None
    for mode, narration_arg, music_arg in attempts:
        try:
            _mix_tracks(narration_arg, music_arg, total, out_wav)
            mixed_mode = mode
            break
        except Exception as exc:  # noqa: BLE001
            log.warning("Audio mix attempt '%s' failed: %s", mode, exc)

    if not mixed_mode or not out_wav.is_file() or out_wav.stat().st_size < 1024:
        return {"path": None, "script": script, "meta": _no_audio_meta(style, info, "Audio could not be assembled for this draft.")}

    narration_in_mix = mixed_mode in ("both", "narration")
    meta = {
        "has_audio": True,
        "music": mixed_mode in ("both", "music"),
        "narration": narration_in_mix,
        "narration_source": info["narration_source"] if narration_in_mix else "none",
        "voice": info["voice"] if narration_in_mix else "",
        "voice_engine": info["voice_engine"] if narration_in_mix else None,
        "scenes_narrated": info["scenes_narrated"] if narration_in_mix else 0,
        "scenes_total": info["scenes_total"],
        "music_style": style["id"],
        "music_label": style["label"],
        "speed_shift": speed_shift,
        "gemini_tts": info["gemini_tts"],
        "local_tts": info["local_tts"],
        "duration_seconds": total,
        "codec": "aac",
    }
    if mixed_mode != "narration" and info["narration"] and not narration_ok:
        meta["reason"] = "Narration timeline failed; music-only audio was attached."
    final_script = retimed_script if narration_in_mix else script
    return {"path": out_wav, "script": final_script, "meta": meta}
