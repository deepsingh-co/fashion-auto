"""Time every word of the approved script against the user's voice-over.

    python3 align.py voiceover.(mp3|wav|m4a) script.txt words.json [--model small]

Output words.json = {"duration": sec, "method": "...", "words": [{"w": "Kya", "s": 0.12, "e": 0.40}, ...]}
The words are the SCRIPT's words (Roman Hinglish), so captions and cues always match the script.

Method 1: faster-whisper word timestamps, then a banded fuzzy alignment to the script.
Method 2 (fallback, no whisper/no model download): voice-activity detection + spreading the
script words over the speech time by length, snapping sentence ends to real pauses.
"""
import sys, os, re, difflib, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_audio, save_json, words_of, norm_word


def phon(w):
    w = norm_word(w)
    for a, b in (("ph", "f"), ("kh", "k"), ("gh", "g"), ("sh", "s"), ("ch", "c"), ("th", "t"), ("dh", "d"),
                 ("bh", "b"), ("w", "v"), ("z", "j"), ("q", "k"), ("ee", "i"), ("oo", "u"), ("aa", "a"),
                 ("y", "i"), ("e", "i"), ("o", "u")):
        w = w.replace(a, b)
    w = re.sub(r"(.)\1+", r"\1", w)
    return w


def sim(a, b):
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    if a[:3] == b[:3] and min(len(a), len(b)) >= 3:
        return 0.75
    return difflib.SequenceMatcher(None, a, b).ratio()


def banded_align(sw, tw, band=80):
    """DP alignment of script words sw to transcript words tw. Returns {script_idx: transcript_idx}."""
    n, m = len(sw), len(tw)
    sp = [phon(w) for w in sw]
    tp = [phon(w) for w in tw]
    NEG = -1e9
    score = {}
    back = {}
    gap = -0.4
    score[(0, 0)] = 0.0
    for i in range(0, n + 1):
        c = int(i * m / max(n, 1))
        for j in range(max(0, c - band), min(m, c + band) + 1):
            if i == 0 and j == 0:
                continue
            best, arg = NEG, None
            if i > 0 and j > 0 and (i - 1, j - 1) in score:
                s = sim(sp[i - 1], tp[j - 1])
                v = score[(i - 1, j - 1)] + (s * 2 - 0.8)
                if v > best:
                    best, arg = v, (i - 1, j - 1, s)
            if i > 0 and (i - 1, j) in score:
                v = score[(i - 1, j)] + gap
                if v > best:
                    best, arg = v, (i - 1, j, None)
            if j > 0 and (i, j - 1) in score:
                v = score[(i, j - 1)] + gap
                if v > best:
                    best, arg = v, (i, j - 1, None)
            if arg is not None:
                score[(i, j)] = best
                back[(i, j)] = arg
    # end cell
    end = (n, m) if (n, m) in score else max(((k, v) for k, v in score.items() if k[0] == n), key=lambda kv: kv[1])[0]
    match = {}
    cur = end
    while cur in back:
        pi, pj, s = back[cur]
        if s is not None and s >= 0.55:
            match[pi] = pj
        cur = (pi, pj)
    return match


def vad(a, sr):
    hop = int(sr * 0.01)
    fr = a[: len(a) // hop * hop].reshape(-1, hop)
    db = 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-9)
    floor = np.percentile(db, 10)
    peak = np.percentile(db, 95)
    thr = floor + 0.35 * (peak - floor)
    on = db > thr
    # close tiny gaps (<120 ms) and drop blips (<60 ms)
    k = 12
    on2 = on.copy()
    i = 0
    while i < len(on2):
        if not on2[i]:
            j = i
            while j < len(on2) and not on2[j]:
                j += 1
            if 0 < i and j < len(on2) and j - i < k:
                on2[i:j] = True
            i = j
        else:
            i += 1
    segs = []
    i = 0
    while i < len(on2):
        if on2[i]:
            j = i
            while j < len(on2) and on2[j]:
                j += 1
            if j - i >= 6:
                segs.append([i * 0.01, j * 0.01])
            i = j
        else:
            i += 1
    return segs


def spread(script_words, segs):
    """Fallback: distribute words across speech segments by character weight, sentence-aware."""
    w = np.array([max(2, len(norm_word(x))) + 1.5 for x in script_words], dtype=float)
    ends = [i for i, x in enumerate(script_words) if re.search(r"[.?!]$", x)]
    total_speech = sum(e - s for s, e in segs)
    # map cumulative weight -> speech time
    cum = np.concatenate([[0], np.cumsum(w)]) / w.sum() * total_speech
    seg_cum = np.concatenate([[0], np.cumsum([e - s for s, e in segs])])

    def to_time(x):
        k = int(np.searchsorted(seg_cum, x, side="right") - 1)
        k = min(max(k, 0), len(segs) - 1)
        return segs[k][0] + (x - seg_cum[k])

    out = []
    for i, x in enumerate(script_words):
        s, e = to_time(cum[i] + 1e-6), to_time(cum[i + 1] - 1e-6)
        out.append({"w": x, "s": round(s, 3), "e": round(max(e, s + 0.05), 3)})
    return out


def interpolate(script_words, anchors, dur):
    """anchors: {idx: (s, e)}; fill missing words linearly between anchors."""
    n = len(script_words)
    out = [None] * n
    keys = sorted(anchors)
    if not keys:
        return None
    for k in keys:
        out[k] = list(anchors[k])
    # leading / trailing
    first, last = keys[0], keys[-1]
    for i in range(first - 1, -1, -1):
        out[i] = [max(0, out[i + 1][0] - 0.28), out[i + 1][0]]
    for i in range(last + 1, n):
        out[i] = [out[i - 1][1], min(dur, out[i - 1][1] + 0.28)]
    # gaps
    for a, b in zip(keys, keys[1:]):
        if b - a > 1:
            t0, t1 = out[a][1], out[b][0]
            lens = np.array([max(2, len(norm_word(script_words[i]))) for i in range(a + 1, b)], float)
            c = np.concatenate([[0], np.cumsum(lens)]) / lens.sum() * max(t1 - t0, 0.05 * len(lens))
            for k, i in enumerate(range(a + 1, b)):
                out[i] = [t0 + c[k], t0 + c[k + 1]]
    # monotonic clean-up
    res = []
    prev = 0.0
    for i, (s, e) in enumerate(out):
        s = max(s, prev)
        e = max(e, s + 0.04)
        res.append({"w": script_words[i], "s": round(s, 3), "e": round(e, 3)})
        prev = s
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("voice")
    ap.add_argument("script")
    ap.add_argument("out")
    ap.add_argument("--model", default="small")
    ap.add_argument("--no-whisper", action="store_true")
    a = ap.parse_args()

    text = open(a.script, encoding="utf-8").read()
    sw = words_of(text)
    sr = 16000
    audio = read_audio(a.voice, sr=sr, mono=True)[:, 0]
    dur = len(audio) / sr
    result = None
    method = "vad-spread"
    if not a.no_whisper:
        try:
            from faster_whisper import WhisperModel
            model = WhisperModel(a.model, device="cpu", compute_type="int8")
            prompt = " ".join(sw[:60])
            segs, info = model.transcribe(audio, language="en", word_timestamps=True,
                                          initial_prompt=prompt, vad_filter=False, beam_size=5)
            tw = []
            for s in segs:
                for w in (s.words or []):
                    if norm_word(w.word):
                        tw.append((w.word.strip(), w.start, w.end))
            if len(tw) >= max(5, 0.3 * len(sw)):
                match = banded_align(sw, [t[0] for t in tw], band=max(60, abs(len(sw) - len(tw)) + 40))
                cover = len(match) / max(1, len(sw))
                if cover >= 0.35:
                    anchors = {i: (tw[j][1], tw[j][2]) for i, j in match.items()}
                    result = interpolate(sw, anchors, dur)
                    method = f"whisper-align ({cover:.0%} words matched)"
        except Exception as e:  # model missing / no network
            print("whisper unavailable, using fallback:", e)
    if result is None:
        segs = vad(audio, sr)
        if not segs:
            segs = [[0.0, dur]]
        result = spread(sw, segs)
    save_json(a.out, {"duration": round(dur, 3), "method": method, "words": result})
    print(f"{len(result)} words, {dur:.1f}s, method: {method} -> {a.out}")


if __name__ == "__main__":
    main()
