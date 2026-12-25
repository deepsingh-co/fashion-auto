#!/usr/bin/env python3
"""ast-cartoon-videos · word timings for captions, lip-sync and every beat.

1) transcribe  — word start/end times from the voice (faster-whisper if installed, else whisper.cpp `whisper-cli`
                 with WHISPER_MODEL=<ggml model>, in pieces of at most ~17 s split at pauses: long pieces make whisper skip
                 or bunch words). Re-run a stretch whose words all share one time (`--from/--to`).
   python3 tools/make_words.py transcribe voice.wav --lang hi --out words_raw.json
2) build       — your caption spelling (Roman Hinglish, one spoken line per text line, same words in the same order)
                 laid onto those times → words.json (frames) and the engine's words.ts.
   python3 tools/make_words.py build words_raw.json --lines lines_roman.txt --fps 30 --out words.json --ts engine/shorts/<film>/words.ts
No whisper at all? Write words_raw.json by hand: [{"w": "Agar", "start": 0.07}, …] (end is optional).
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile

def silences(audio, start=0.0, dur=None):
    cmd = ["ffmpeg", "-hide_banner", "-i", audio, "-af", "silencedetect=n=-45dB:d=0.25", "-f", "null", "-"]
    if dur: cmd[2:2] = ["-ss", str(start), "-t", str(dur)]
    out = subprocess.run(cmd, capture_output=True, text=True).stderr
    s = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", out)]; e = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
    return [start + (a + b) / 2 for a, b in zip(s, e)]

def duration(audio):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", audio], capture_output=True, text=True).stdout)

def pieces(audio, t0, t1, maxlen=17.0):
    mids = [m for m in silences(audio, t0, t1 - t0) if t0 < m < t1]; cuts = [t0]
    while t1 - cuts[-1] > maxlen:
        c = [m for m in mids if cuts[-1] + 6 < m < cuts[-1] + maxlen]
        cuts.append(c[-1] if c else cuts[-1] + maxlen)
    return list(zip(cuts, cuts[1:] + [t1]))

def transcribe(a):
    audio, lang = a.audio, a.lang; t0 = a.__dict__.get("from") or 0.0; t1 = a.to or duration(audio); words = []
    try:
        from faster_whisper import WhisperModel
        m = WhisperModel(os.environ.get("FW_MODEL", "large-v3"), compute_type="int8")
        for s, e in pieces(audio, t0, t1):
            with tempfile.NamedTemporaryFile(suffix=".wav") as f:
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(s), "-t", str(e - s), "-i", audio, "-ac", "1", "-ar", "16000", f.name], check=True)
                segs, _ = m.transcribe(f.name, language=lang, word_timestamps=True)
                words += [{"w": w.word.strip(), "start": round(s + w.start, 2), "end": round(s + w.end, 2)} for sg in segs for w in sg.words if w.word.strip()]
    except ImportError:
        cli, model = shutil.which("whisper-cli"), os.environ.get("WHISPER_MODEL")
        if not cli or not model: sys.exit("No faster-whisper (pip install faster-whisper) and no whisper-cli + WHISPER_MODEL. Write words_raw.json by hand (see the docstring).")
        for s, e in pieces(audio, t0, t1):
            d = tempfile.mkdtemp(); wav = os.path.join(d, "p.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(s), "-t", str(e - s), "-i", audio, "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav], check=True)
            subprocess.run([cli, "-m", model, "-f", wav, "-l", lang, "-ml", "1", "-sow", "-oj", "-of", os.path.join(d, "p")], capture_output=True)
            j = json.loads(open(os.path.join(d, "p.json"), encoding="utf-8", errors="replace").read())
            words += [{"w": x["text"].strip(), "start": round(s + x["offsets"]["from"] / 1000, 2), "end": round(s + x["offsets"]["to"] / 1000, 2)} for x in j["transcription"] if x["text"].strip()]
    json.dump(words, open(a.out, "w"), ensure_ascii=False, indent=0); print(f"{len(words)} words → {a.out}")
    bunched = [w["start"] for i, w in enumerate(words[1:]) if w["start"] == words[i]["start"]]
    if bunched: print("words sharing one start time (re-run that stretch with --from/--to):", sorted(set(bunched)))

def build(a):
    raw = json.load(open(a.raw)); lines = [l.split() for l in open(a.lines, encoding="utf-8").read().splitlines() if l.strip()]
    n = sum(len(l) for l in lines)
    if n != len(raw): sys.exit(f"{n} words in {a.lines} but {len(raw)} timed words — make them match (one entry per spoken word).")
    out, k = [], 0
    for li, l in enumerate(lines, 1):
        for w in l: out.append({"t": w, "start": raw[k]["start"], "line": li}); k += 1
    end = a.end or (raw[-1].get("end") or raw[-1]["start"] + 0.5)
    words = []
    for i, w in enumerate(out):
        nxt = out[i + 1]["start"] if i + 1 < len(out) else end; f0 = round(w["start"] * a.fps)
        words.append({"t": w["t"], "f0": f0, "f1": max(f0 + 3, round(min(nxt, w["start"] + 0.6) * a.fps)), "line": w["line"]})
    json.dump(words, open(a.out, "w"), ensure_ascii=False)
    if a.ts:
        open(a.ts, "w", encoding="utf-8").write("// words with frames at %d fps (tools/make_words.py)\nexport type W = { t: string; f0: number; f1: number; line: number };\nexport const WORDS: W[] = %s;\n" % (a.fps, json.dumps(words, ensure_ascii=False)))
    print(f"{len(words)} words, {len(lines)} lines → {a.out}" + (f" + {a.ts}" if a.ts else ""))
    for li in range(1, len(lines) + 1): print(f"  line {li:02d} starts f{next(w['f0'] for w in words if w['line'] == li)}")

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sp = p.add_subparsers(dest="cmd", required=True)
t = sp.add_parser("transcribe"); t.add_argument("audio"); t.add_argument("--lang", default="hi"); t.add_argument("--out", default="words_raw.json"); t.add_argument("--from", type=float); t.add_argument("--to", type=float)
b = sp.add_parser("build"); b.add_argument("raw"); b.add_argument("--lines", required=True); b.add_argument("--fps", type=int, default=30); b.add_argument("--out", default="words.json"); b.add_argument("--ts"); b.add_argument("--end", type=float)
a = p.parse_args(); (transcribe if a.cmd == "transcribe" else build)(a)
