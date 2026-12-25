#!/usr/bin/env python3
"""Word-level transcript of the user's voice-over -> words.tsv + lines.txt (macOS / Windows / Linux).

  transcribe.py VOICE.(wav|mp3|m4a|mp4) OUT_DIR [--lang hi|en|auto]
Uses whisper.cpp (`whisper-cli` + ggml model, 60 s chunks) when ~/.paisa-reels/env.json has it,
else faster-whisper (CPU, int8). Writes:
  words.tsv  start<TAB>end<TAB>word        (plan.json "w" ranges index into this, 0-based)
  lines.txt  "MM:SS.s  text" per line      (read this, not the JSON)
  words_index.txt  "i: word (start-end)"   (handy when writing card ranges)
"""
import argparse, json, shutil, subprocess, sys, tempfile
from pathlib import Path

ENV = json.loads((Path.home() / '.paisa-reels' / 'env.json').read_text()) if (Path.home() / '.paisa-reels' / 'env.json').exists() else {}


def to_wav(src, dst):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le', str(dst)], check=True)


def whisper_cpp(wav, lang, td):
    cli, model = ENV.get('whisper_cli') or shutil.which('whisper-cli'), ENV.get('whisper_model')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(wav), '-f', 'segment', '-segment_time', '60', '-c', 'copy', str(Path(td) / 'c%03d.wav')], check=True)
    words = []
    for k, c in enumerate(sorted(Path(td).glob('c*.wav'))):
        subprocess.run([cli, '-m', model, '-f', str(c), '-l', lang, '-ml', '1', '-sow', '-oj', '-of', str(c.with_suffix(''))], capture_output=True)
        js = json.loads(c.with_suffix('.json').read_text(encoding='utf-8', errors='replace'))
        for seg in js.get('transcription', []):
            t = seg.get('text', '').strip()
            if not t or t.startswith('['):
                continue
            words.append((seg['offsets']['from'] / 1000 + 60 * k, seg['offsets']['to'] / 1000 + 60 * k, t))
    return words


def faster(wav, lang):
    from faster_whisper import WhisperModel
    m = WhisperModel('large-v3-turbo', device='cpu', compute_type='int8')
    segs, _ = m.transcribe(str(wav), language=None if lang == 'auto' else lang, word_timestamps=True, vad_filter=True)
    return [(w.start, w.end, w.word.strip()) for s in segs for w in (s.words or []) if w.word.strip()]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('voice'); ap.add_argument('out'); ap.add_argument('--lang', default='hi')
    a = ap.parse_args(); o = Path(a.out); o.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / 'v.wav'; to_wav(a.voice, wav)
        use_cpp = (ENV.get('whisper') == 'whisper.cpp') or (not ENV and shutil.which('whisper-cli'))
        words = whisper_cpp(wav, 'auto' if a.lang == 'auto' else a.lang, td) if use_cpp else faster(wav, a.lang)
    # whisper's last word in a window can stretch to the 30 s window end: clamp to the audio length / 1.2 s
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(a.voice)],
                               capture_output=True, text=True).stdout.strip() or 0)
    words = [(s, min(e, dur) if dur else e, w) for s, e, w in words]
    words = [(s, (s + 1.2 if e - s > 3 else e), w) for s, e, w in words]
    with open(o / 'words.tsv', 'w', encoding='utf-8') as f:
        for s, e, w in words:
            f.write(f'{s:.2f}\t{e:.2f}\t{w}\n')
    lines, cur = [], []
    for i, (s, e, w) in enumerate(words):
        if cur and (s - cur[-1][1] > 0.35 or len(cur) >= 12):
            lines.append(cur); cur = []
        cur.append((s, e, w))
    if cur:
        lines.append(cur)
    with open(o / 'lines.txt', 'w', encoding='utf-8') as f:
        for L in lines:
            f.write(f'{int(L[0][0] // 60):02d}:{L[0][0] % 60:04.1f}  ' + ' '.join(w for _, _, w in L) + '\n')
    with open(o / 'words_index.txt', 'w', encoding='utf-8') as f:
        for i, (s, e, w) in enumerate(words):
            f.write(f'{i}: {w} ({s:.2f}-{e:.2f})\n')
    long = [(i, w) for i, w in enumerate(words) if w[1] - w[0] > 3]
    print(f'{len(words)} words, {len(lines)} lines -> {o}' + (f'  WARNING: {len(long)} word(s) > 3 s (bad tail?), check words_index.txt' if long else ''))


if __name__ == '__main__':
    main()
