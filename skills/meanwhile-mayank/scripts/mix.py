"""Final audio: voice-over + fresh music (ducked under the voice) + fresh SFX at animation events.

    python3 mix.py plan.json out.wav --events sfx_events.json --duration 63.2 [--from A --to B]

Reads plan["music"] = {"on": true, "mood": "curious", "seed": null, "level_db": -21}
      plan["sfx"]   = {"on": true, "level_db": -14}
Music and every SFX hit are generated now with a new random seed unless a seed is given.
Output is loudness-normalised to -14 LUFS (YouTube / Shorts standard), true peak -1.5 dB.
"""
import os, sys, argparse, subprocess, random, json
import numpy as np
from scipy.signal import butter, sosfilt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_json, read_audio, write_wav
import music as MU
import sfx as SX

SR = 48000


def db(x):
    return 10 ** (x / 20)


def resample(x, sr_from, sr_to):
    if sr_from == sr_to:
        return x
    n = int(len(x) * sr_to / sr_from)
    idx = np.linspace(0, len(x) - 1, n)
    return np.stack([np.interp(idx, np.arange(len(x)), x[:, c]) for c in range(x.shape[1])], 1).astype(np.float32)


def envelope(v, sr, att=0.02, rel=0.35):
    mono = np.abs(v).mean(1)
    hop = int(sr * 0.01)
    fr = mono[: len(mono) // hop * hop].reshape(-1, hop)
    rms = np.sqrt((fr ** 2).mean(1))
    thr = np.percentile(rms[rms > 0], 30) if (rms > 0).any() else 0
    active = (rms > max(thr * 1.5, 1e-4)).astype(np.float32)
    env = np.zeros_like(active)
    a_att = 1 - np.exp(-0.01 / att)
    a_rel = 1 - np.exp(-0.01 / rel)
    e = 0.0
    for i, x in enumerate(active):
        e += (x - e) * (a_att if x > e else a_rel)
        env[i] = e
    env = np.repeat(env, hop)
    env = np.pad(env, (0, max(0, len(v) - len(env))), mode="edge")[: len(v)]
    return env


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("out")
    ap.add_argument("--events")
    ap.add_argument("--duration", type=float, required=True)
    ap.add_argument("--from", dest="t_from", type=float, default=None)
    ap.add_argument("--to", dest="t_to", type=float, default=None)
    a = ap.parse_args()
    P = load_json(a.plan)
    pdir = os.path.dirname(os.path.abspath(a.plan))
    n = int(a.duration * SR)
    vo = np.zeros((n, 2), np.float32)
    has_voice = bool(P.get("voice"))
    if has_voice:
        vpath = P["voice"] if os.path.isabs(P["voice"]) else os.path.join(pdir, P["voice"])
        voice = read_audio(vpath, SR)[:n]
        vo[: len(voice)] = voice
        # gentle voice clean-up: high-pass 70 Hz, normalise peak
        sos = butter(2, 70 / (SR / 2), "high", output="sos")
        vo = sosfilt(sos, vo, axis=0).astype(np.float32)
        vo /= max(1e-6, np.percentile(np.abs(vo), 99.9)) / 0.7
    out = vo.copy()
    info = {}
    M = P.get("music", {"on": True})
    if M.get("on", True):
        mus, info = MU.make(a.duration, M.get("mood", "curious"), M.get("seed"), M.get("bpm"))
        mus = resample(mus, MU.SR, SR)
        m = np.zeros((n, 2), np.float32)
        m[: min(n, len(mus))] = mus[:n]
        sos = butter(2, 60 / (SR / 2), "high", output="sos")
        m = sosfilt(sos, m, axis=0).astype(np.float32)
        if has_voice:
            env = envelope(vo, SR)
            under = float(M.get("level_db", -21))
            gaps = under + float(M.get("gap_boost_db", 5))
            g = db(gaps) + (db(under) - db(gaps)) * env
            # music sits relative to voice level
            vo_rms = np.sqrt((vo[env > 0.5] ** 2).mean()) if (env > 0.5).any() else 0.1
            m_rms = np.sqrt((m ** 2).mean()) + 1e-9
            out += m * (vo_rms / m_rms) * g[:, None]
        else:
            out += m * db(-8)
        print("music:", info)
    S = P.get("sfx", {"on": True})
    if S.get("on", True) and a.events and os.path.exists(a.events):
        events = load_json(a.events)
        rng = np.random.default_rng(S.get("seed", random.SystemRandom().randrange(1, 10 ** 9)))
        lvl = db(float(S.get("level_db", -14)))
        last = {}
        placed = 0
        for e in events:
            t, name = e["t"], e["name"]
            # don't machine-gun the same sound
            gap = 0.045 if name in ("flip", "tick") else 0.12
            if name in last and t - last[name] < gap:
                continue
            last[name] = t
            try:
                x = SX.make(name, rng, e.get("dur"))
            except ValueError:
                continue
            x = x * e.get("gain", 0.6) * lvl * rng.uniform(0.85, 1.1)
            i = int(t * SR)
            if name in ("whoosh", "whoosh_deep", "zoom"):
                i -= int(len(x) * 0.35)  # peak lands on the cut
            i = max(0, i)
            j = min(n, i + len(x))
            if j > i:
                out[i:j] += x[: j - i]
                placed += 1
        print(f"sfx: {placed} hits")
    if a.t_from is not None or a.t_to is not None:
        i0 = int((a.t_from or 0) * SR)
        i1 = int((a.t_to or a.duration) * SR)
        out = out[i0:i1]
    tmp = a.out + ".raw.wav"
    write_wav(tmp, out / max(1.0, np.abs(out).max()), SR)
    # two-pass loudness normalisation
    target = -14 if has_voice else -16
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", tmp, "-af", f"loudnorm=I={target}:TP=-1.5:LRA=9:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    js = json.loads(r[r.rfind("{"): r.rfind("}") + 1])
    flt = (f"loudnorm=I={target}:TP=-1.5:LRA=9:measured_I={js['input_i']}:measured_TP={js['input_tp']}:"
           f"measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af", flt, "-ar", str(SR), a.out], check=True)
    os.remove(tmp)
    print("mix ->", a.out)


if __name__ == "__main__":
    main()
