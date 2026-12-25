#!/usr/bin/env python3
"""assemble.py - joins a documentary into one finished MP4: every clips/shot_NN.mp4 on its slot from the shot list,
the voice-over, a music bed that ducks under the voice, the AI start card in the first seconds, fade in and out.
Part of the ast-ai-documentary skill. numpy + Pillow + ffmpeg (or  pip install imageio-ffmpeg ).

  python assemble.py documentary.md --voice audio/voice.mp3 --out final.mp4
  options: --clips clips   --size 1920x1080 (or 1280x720)   --fps 30   --card-sec 3   --music-db -27

The music plan is an optional  ## MUSIC  section in documentary.md, one line per change (time = path):
  0:00 = music/dark_build.mp3 | from=0 | gain=0
  2:02 = -                                   (silence until the next line)
  2:04 = music/hero_theme.mp3 | from=12
Paths are relative to documentary.md. Each bed is levelled, cross-faded into the next and ducked under the voice.
"""
import os
import re
import shutil
import subprocess
import sys

try:
    import numpy as np
    from PIL import Image, ImageDraw
except ImportError:
    sys.exit("Needs numpy and Pillow:  pip install numpy pillow")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_cards as mc  # noqa: E402  (fonts, documentary.md parsing)

SR = 48000


def ffmpeg_bin():
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("assemble.py needs ffmpeg. Colab / Linux: it is there already or  !apt-get -qq install ffmpeg ; "
                 "anywhere else:  pip install imageio-ffmpeg")


FF = ffmpeg_bin()


def probe_dur(path):
    """duration in seconds, read from ffmpeg's own banner (works without ffprobe)"""
    err = subprocess.run([FF, "-hide_banner", "-i", path], capture_output=True, text=True).stderr
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", err)
    if not m:
        sys.exit(f"cannot read {path}")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def decode(path, start=0.0):
    raw = subprocess.run([FF, "-v", "error", "-ss", str(start), "-i", path, "-vn", "-ac", "2", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def header(txt, key):
    m = re.search(r"^%s:\s*(.+)$" % key, txt, re.M)
    return m.group(1).strip() if m else ""


def music_plan(txt, md_dir):
    plan = []
    for line in mc.sections(txt).get("MUSIC", []):
        m = re.match(r"^\s*(\d+:\d\d(?:\.\d+)?)\s*=\s*(.+)$", line)
        if not m:
            continue
        parts = [p.strip() for p in m.group(2).split("|")]
        kv = dict(p.split("=", 1) for p in parts[1:] if "=" in p)
        path = parts[0]
        if path != "-" and not os.path.isabs(path):
            path = os.path.join(md_dir, path)
        if path != "-" and not os.path.exists(path):
            sys.exit(f"MUSIC: file not found: {path}")
        plan.append({"t": mc.to_sec(m.group(1)), "path": path, "from": float(kv.get("from", 0)),
                     "gain": float(kv.get("gain", 0))})
    return sorted(plan, key=lambda p: p["t"])


def build_music(plan, total, out_wav, level_db):
    """lays the beds on one track: levelled to the same loudness, 1 s cross-fades, 3 s fade at the end"""
    mix = np.zeros((int(total * SR) + SR, 2), np.float32)
    xf = 1.0
    for i, seg in enumerate(plan):
        if seg["path"] == "-":
            continue
        t0 = seg["t"]
        t1 = plan[i + 1]["t"] if i + 1 < len(plan) else total
        need = t1 - t0 + xf
        a = decode(seg["path"], seg["from"])
        if len(a) == 0:
            continue
        while len(a) < need * SR:                      # loop a short bed
            a = np.concatenate([a, a])
        a = a[:int(need * SR)]
        rms = np.sqrt(np.mean(a ** 2)) + 1e-9
        a *= 10 ** ((level_db + seg["gain"]) / 20) / rms
        n = len(a)
        env = np.ones(n, np.float32)
        fi = int((1.5 if i == 0 else xf) * SR)
        env[:fi] = np.linspace(0, 1, fi)
        fo = int(xf * SR)
        env[-fo:] *= np.linspace(1, 0, fo)
        a *= env[:, None]
        s = int(t0 * SR)
        mix[s:s + n] += a[:len(mix) - s]
    mix = mix[:int(total * SR)]
    fo = int(3 * SR)
    mix[-fo:] *= np.linspace(1, 0, fo)[:, None]
    subprocess.run([FF, "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", out_wav],
                   input=mix.astype(np.float32).tobytes(), check=True)


def start_card_png(textline, W, H, out_png):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if textline:
        size = int(H * 0.034)
        f = mc.font(size)
        d = ImageDraw.Draw(img)
        x0, y0, x1, y1 = d.textbbox((W / 2, H * 0.9), textline, font=f, anchor="mm")
        pad = size * 0.6
        d.rounded_rectangle([x0 - pad, y0 - pad * 0.7, x1 + pad, y1 + pad * 0.7], radius=size * 0.4,
                            fill=(0, 0, 0, 165))
        d.text((W / 2, H * 0.9), textline, font=f, fill=(240, 236, 228, 255), anchor="mm")
    img.save(out_png)


def main(argv):
    args = argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0

    def opt(name, default=None):
        if name in args:
            i = args.index(name)
            v = args[i + 1]
            del args[i:i + 2]
            return v
        return default

    voice = opt("--voice")
    clips = opt("--clips")
    out = opt("--out", "final.mp4")
    W, H = (int(v) for v in opt("--size", "1920x1080").split("x"))
    fps = int(opt("--fps", "30"))
    card_sec = float(opt("--card-sec", "3"))
    level = float(opt("--music-db", "-27"))
    mc.find_font(opt("--font"))
    md = args[0]
    md_dir = os.path.dirname(os.path.abspath(md))
    txt = open(md, encoding="utf-8").read()
    clips = clips or os.path.join(md_dir, "clips")
    if not voice:
        m = re.search(r"([\w./ -]+\.(?:mp3|wav|m4a|aac))", header(txt, "VOICE"))
        voice = m.group(1).strip() if m else None
    if voice and not os.path.isabs(voice) and not os.path.exists(voice):
        voice = os.path.join(md_dir, voice)
    if not voice or not os.path.exists(voice):
        sys.exit("Voice-over not found: pass --voice path/to/voice.mp3")

    times, order, cards = mc.parse(md)
    if not order:
        sys.exit("No shot rows in ## SHOTS")
    missing = [n for n in order if not os.path.exists(os.path.join(clips, f"shot_{n:02d}.mp4"))]
    if missing:
        sys.exit("Missing clips: " + ", ".join(f"shot_{n:02d}.mp4" for n in missing) +
                 "  (AI clips: your video tool; cards: python make_cards.py documentary.md --out clips)")

    vdur = probe_dur(voice)
    last = order[-1]
    last_len = probe_dur(os.path.join(clips, f"shot_{last:02d}.mp4"))
    total = max(vdur + 1.0, times[last] + last_len)
    bounds = [times[n] for n in order] + [total]
    frames = [round(bounds[i + 1] * fps) - round(bounds[i] * fps) for i in range(len(order))]

    work = os.path.join(md_dir, ".assemble")
    os.makedirs(work, exist_ok=True)
    card_png = os.path.join(work, "start_card.png")
    start_card_png(header(txt, "START CARD"), W, H, card_png)
    plan = music_plan(txt, md_dir)
    music_wav = os.path.join(work, "music.wav")
    if plan:
        build_music(plan, total, music_wav, level)

    inputs, fl = [], []
    report = []
    for i, n in enumerate(order):
        p = os.path.join(clips, f"shot_{n:02d}.mp4")
        inputs += ["-i", p]
        slot = frames[i] / fps
        clen = probe_dur(p)
        chain = f"[{i}:v]"
        filt = []
        if slot > clen + 0.05:
            speed = min(slot / clen, 1.5)                   # slow the clip a little to fill its slot
            filt.append(f"setpts={speed:.4f}*PTS")
            if clen * speed < slot:
                filt.append(f"tpad=stop_mode=clone:stop_duration={slot - clen * speed + 0.1:.2f}")
            report.append(f"shot {n}: {clen:.1f} s clip on a {slot:.1f} s slot, slowed x{speed:.2f}")
        filt += [f"fps={fps}", f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos",
                 f"crop={W}:{H}", "setsar=1", f"trim=end_frame={frames[i]}", "setpts=PTS-STARTPTS", "format=yuv420p"]
        fl.append(chain + ",".join(filt) + f"[v{i}]")
    k = len(order)
    fl.append("".join(f"[v{i}]" for i in range(k)) + f"concat=n={k}:v=1:a=0[vc]")
    inputs += ["-loop", "1", "-t", str(card_sec), "-i", card_png]
    fl.append(f"[{k}:v]format=rgba,fade=t=in:st=0.3:d=0.4:alpha=1,fade=t=out:st={card_sec - 0.5}:d=0.5:alpha=1[sc]")
    fl.append(f"[vc][sc]overlay=0:0:eof_action=pass,fade=t=in:st=0:d=0.6,"
              f"fade=t=out:st={total - 1.2:.2f}:d=1.2[vout]")
    inputs += ["-i", voice]
    vi = k + 1
    fl.append(f"[{vi}:a]aresample={SR},aformat=channel_layouts=stereo,loudnorm=I=-15:TP=-2:LRA=9,"
              f"apad=whole_dur={total:.3f}[voice]")
    if plan:
        inputs += ["-i", music_wav]
        fl.append("[voice]asplit=2[vo][vkey]")
        fl.append(f"[{vi + 1}:a]aformat=channel_layouts=stereo[mus]")
        fl.append("[mus][vkey]sidechaincompress=threshold=0.02:ratio=5:attack=30:release=450:makeup=1[duck]")
        fl.append("[vo][duck]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.89[aout]")
    else:
        fl.append("[voice]alimiter=limit=0.89[aout]")
    graph = ";".join(fl)
    open(os.path.join(work, "filter.txt"), "w", encoding="utf-8").write(graph.replace(";", ";\n"))
    cmd = [FF, "-y", "-v", "error", "-stats"] + inputs + [
        "-filter_complex", graph, "-map", "[vout]", "-map", "[aout]", "-t", f"{total:.3f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(fps),
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out]
    for r in report:
        print("note ", r)
    print(f"joining {k} shots, {total:.1f} s, {W}x{H} {fps} fps, music: {'yes' if plan else 'none'} ...")
    if subprocess.run(cmd).returncode != 0:
        sys.exit("ffmpeg failed (filter graph saved in .assemble/filter.txt)")
    print("OK   ", out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
