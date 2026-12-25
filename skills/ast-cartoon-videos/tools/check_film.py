#!/usr/bin/env python3
"""ast-cartoon-videos · checks before you hand a film over (ffmpeg only).
   python3 tools/check_film.py film.mp4 --frames 2644 --seams 1000
 - frame count and length; - hard cuts (scene change > 0.35) — the one-take rule wants 0;
 - brightness jumps between neighbouring frames (> 18 of 255): a bare cut, a light that switches in one frame, a camera
   inside a character, or a bad seam where two render parts meet; - the seams themselves (--seams: first frame of each part);
 - loudness (aim about -14 LUFS, peak under -1 dBFS)."""
import argparse, re, subprocess
p = argparse.ArgumentParser(); p.add_argument("video"); p.add_argument("--frames", type=int); p.add_argument("--seams", type=int, nargs="*", default=[]); p.add_argument("--jump", type=float, default=18); a = p.parse_args()
run = lambda *c: subprocess.run(list(c), capture_output=True, text=True)
n = int(run("ffprobe", "-v", "error", "-count_frames", "-select_streams", "v", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", a.video).stdout.strip() or 0)
d = float(run("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.video).stdout)
print(f"frames {n}" + (f" (expected {a.frames}) {'OK' if n == a.frames else 'MISMATCH'}" if a.frames else "") + f" · {d:.2f} s")
cuts = re.findall(r"pts_time:([\d.]+)", run("ffmpeg", "-hide_banner", "-i", a.video, "-vf", "scale=270:-1,select='gt(scene,0.35)',showinfo", "-an", "-f", "null", "-").stderr)
print(f"hard cuts: {len(cuts)}" + (" → " + ", ".join(f"{float(c):.2f}s" for c in cuts) if cuts else " (one take)"))
ys = [float(x) for x in re.findall(r"YAVG=([\d.]+)", run("ffmpeg", "-hide_banner", "-i", a.video, "-vf", "scale=54:96,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-", "-an", "-f", "null", "-").stdout)]
j = [(i, ys[i - 1], ys[i]) for i in range(1, len(ys)) if abs(ys[i] - ys[i - 1]) > a.jump]
print(f"brightness jumps > {a.jump:g}: {len(j)}" + "".join(f"\n  frame {i}: {p0:.0f} → {p1:.0f}" for i, p0, p1 in j[:30]))
for s in a.seams:
    if 0 < s < len(ys): print(f"seam at frame {s}: {ys[s-1]:.1f} → {ys[s]:.1f} {'OK' if abs(ys[s]-ys[s-1]) < 3 else 'CHECK'}")
L = run("ffmpeg", "-hide_banner", "-i", a.video, "-af", "ebur128=peak=true", "-f", "null", "-").stderr
m = re.findall(r"I:\s+([-\d.]+) LUFS", L); pk = re.findall(r"Peak:\s+([-\d.]+) dBFS", L)
if m: print(f"loudness {m[-1]} LUFS · peak {pk[-1] if pk else '?'} dBFS")
