#!/usr/bin/env python3
"""ast-cartoon-videos · remove a stray word (or breath) from the voice, cutting only in silence.
   python3 tools/cut_word.py voice.wav --near 19.0          → shows the quiet gaps around 19 s, to pick the cut
   python3 tools/cut_word.py voice.wav --cut 18.86 19.66 --out voice_cut.wav     (several --cut allowed)
Rule (R36): both cut points must sit inside silence, and the pause left behind stays natural (~0.25 s); 10 ms crossfade.
Afterwards every timing moves: re-run make_words.py on the cut file."""
import argparse, re, subprocess
p = argparse.ArgumentParser(); p.add_argument("audio"); p.add_argument("--near", type=float); p.add_argument("--cut", nargs=2, type=float, action="append"); p.add_argument("--out", default="voice_cut.wav"); a = p.parse_args()
if a.near is not None:
    s = max(0, a.near - 2); o = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(s), "-t", "4", "-i", a.audio, "-af", "silencedetect=n=-45dB:d=0.08", "-f", "null", "-"], capture_output=True, text=True).stderr
    for x, y in zip(re.findall(r"silence_start: ([\d.]+)", o), re.findall(r"silence_end: ([\d.]+)", o)): print(f"silence {s + float(x):.2f} – {s + float(y):.2f}")
if a.cut:
    cuts = sorted(a.cut); keep, t = [], 0.0
    for c0, c1 in cuts: keep.append((t, c0)); t = c1
    keep.append((t, None)); fc, labels = [], []
    for i, (k0, k1) in enumerate(keep): fc.append(f"[0:a]atrim=start={k0}" + (f":end={k1}" if k1 else "") + f",asetpts=PTS-STARTPTS[p{i}]"); labels.append(f"[p{i}]")
    chain = labels[0]
    for i in range(1, len(labels)): fc.append(f"{chain}{labels[i]}acrossfade=d=0.01:c1=tri:c2=tri[x{i}]"); chain = f"[x{i}]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.audio, "-filter_complex", ";".join(fc), "-map", chain, "-c:a", "pcm_s24le", a.out], check=True); print("→", a.out)
