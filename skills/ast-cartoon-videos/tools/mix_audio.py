#!/usr/bin/env python3
"""ast-cartoon-videos · the film's sound from a cue sheet: voice + a sound effect on the frame of each action + a music bed
that ducks under the voice and drops out on the story beats, faded at the end, levelled to -14 LUFS.
   python3 tools/mix_audio.py examples/r36/cues.json --sfx <your SFX folder> --music <your music folder> --out mix.wav
Cue sheet (JSON):
  {"fps": 30, "frames": 2644, "voice": "engine/public/r36/voice.mp3",
   "bed": {"file": "lofi_bed.mp3", "gain_db": -17, "duck": 0.5, "segments": [[f0, f1, gain], …]},
   "cues": [{"f": 146, "file": "alarm_clock_ring.mp3", "gain_db": 4, "max_s": 1.95, "search": "old alarm clock ring"}, …],
   "fade_out_s": 1.2}
Files are looked up under --sfx / --music (subfolders searched by name). A missing file is skipped and listed with its
"search" words — fetch it from your own library (Epidemic Sound first), then run again. Needs numpy + ffmpeg."""
import argparse, json, os, subprocess, sys
try: import numpy as np
except ImportError: sys.exit("pip install numpy")
SR = 48000
def find(name, roots):
    if not name: return None
    if os.path.isabs(name) and os.path.exists(name): return name
    for r in roots:
        if not r: continue
        p = os.path.join(r, name)
        if os.path.exists(p): return p
        for d, ds, fs in os.walk(r):
            if os.path.basename(name) in fs or os.path.basename(name) in ds: return os.path.join(d, os.path.basename(name))   # some library entries are folders
    return None
def load(p, maxs=None):
    if os.path.isdir(p): p = sorted(os.path.join(p, q) for q in os.listdir(p) if q.lower().endswith((".wav", ".mp3", ".aif", ".aiff", ".m4a")))[0]   # some library entries are folders
    cmd = ["ffmpeg", "-v", "error", "-i", p] + (["-t", str(maxs)] if maxs else []) + ["-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).copy()
db = lambda g: 10 ** (g / 20)
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("cues"); ap.add_argument("--sfx"); ap.add_argument("--music"); ap.add_argument("--out", default="mix.wav"); ap.add_argument("--lufs", type=float, default=-14)
a = ap.parse_args(); C = json.load(open(a.cues)); base = os.path.dirname(os.path.abspath(a.cues)); roots = [a.sfx, a.music, base, os.getcwd()]
FPS, FR = C.get("fps", 30), C["frames"]; N = int(FR / FPS * SR) + SR
voice = load(find(C["voice"], roots) or sys.exit(f"voice not found: {C['voice']}")); mix = np.zeros((N, 2), np.float32); mix[: len(voice)] += voice[:N]
missing, cache = [], {}
for c in C.get("cues", []):
    p = find(c["file"], roots)
    if not p: missing.append(f'f{c["f"]}: {c["file"]}  (search: {c.get("search", "-")})'); continue
    k = (p, c.get("max_s")); cache.setdefault(k, load(p, c.get("max_s"))); s = cache[k] * db(c.get("gain_db", -12)); i = int(c["f"] / FPS * SR); s = s[: max(0, N - i)]
    if len(s): fl = min(len(s), int(0.03 * SR)); s[-fl:] *= np.linspace(1, 0, fl)[:, None]; mix[i: i + len(s)] += s
B = C.get("bed")
if B:
    p = find(B["file"], roots)
    if not p: missing.append(f'bed: {B["file"]}  (search: {B.get("search", "-")})')
    else:
        bed = load(p); bed = np.tile(bed, (int(np.ceil(N / len(bed))), 1))[:N]
        bed *= (np.sqrt(np.mean(voice ** 2)) + 1e-9) / (np.sqrt(np.mean(bed ** 2)) + 1e-9) * db(B.get("gain_db", -17))
        env = np.abs(voice[:, 0]); hop = SR // 50; e = np.array([env[i: i + hop].max() for i in range(0, len(env), hop)]); talk = np.convolve((e > 0.02).astype(float), np.ones(15) / 15, "same")
        duck = np.interp(np.arange(N), np.arange(len(talk)) * hop, 1 - B.get("duck", 0.5) * np.clip(talk, 0, 1), right=1); g = np.ones(N, np.float32)
        f = np.arange(N) / SR * FPS
        for f0, f1, gg in B.get("segments", []): g = np.where((f >= f0) & (f < f1), g * gg, g)
        mix += bed * (duck * g)[:, None]
mix = mix[: int(FR / FPS * SR)]
fo = int(C.get("fade_out_s", 0) * SR)
if fo: mix[-fo:] *= np.linspace(1, 0, fo)[:, None]
mix /= max(1.0, np.abs(mix).max() / 0.95); raw = a.out + ".raw.wav"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", raw], input=mix.astype(np.float32).tobytes(), check=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af", f"loudnorm=I={a.lufs}:TP=-1.5:LRA=11", "-ar", str(SR), a.out], check=True); os.remove(raw)
print("→", a.out); print("missing (skipped):\n  " + "\n  ".join(missing) if missing else "all sounds found")
