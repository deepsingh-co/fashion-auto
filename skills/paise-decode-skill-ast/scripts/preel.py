#!/usr/bin/env python3
"""One command for every step (macOS / Windows / Linux). Run it with any Python 3.9+:

  python scripts/preel.py setup [--install] [--rembg]    check tools (and install the Python part)
  python scripts/preel.py init PROJECT [--aspect 9:16|16:9]
  python scripts/preel.py transcribe PROJECT VOICE_FILE [--lang hi|en|auto]   (only when the user gives a recording)
  python scripts/preel.py prompts PROJECT                ChatGPT/Gemini prompts for props that need an image
  python scripts/preel.py cutout PROJECT IMAGE NAME      cut the prop out (rembg) -> comp/assets/img/NAME.png
  python scripts/preel.py build PROJECT                  plan.json -> scene -> SFX + bed mix -> composition
  python scripts/preel.py storyboard PROJECT             real frames, one per shot -> work/storyboard/storyboard.png + .md
  python scripts/preel.py approve PROJECT                ONLY after the user replied OK to the storyboard
  python scripts/preel.py render PROJECT                 final MP4 (refuses unless the current storyboard is approved)
  python scripts/preel.py score PROJECT [VIDEO]          quality gate vs the measured reference ranges
  python scripts/preel.py preview PROJECT                live preview in the browser (no render)

The gate: `storyboard` records SHA-256(comp/scene.json + plan.json) in work/storyboard/scene_hash.txt;
`approve` copies it to work/approved.json; `render` refuses unless approved.json matches the CURRENT hash.
Any edit to plan.json or a rebuild that changes the scene needs a new storyboard and a new OK.
"""
import hashlib, json, os, shutil, subprocess, sys, time
from pathlib import Path

SK = Path(__file__).resolve().parent.parent
SC = SK / 'scripts'
ENVF = Path.home() / '.paisa-reels' / 'env.json'


def env():
    if not ENVF.exists():
        sys.exit('Run setup first:  python scripts/preel.py setup --install')
    return json.loads(ENVF.read_text())


def py():
    p = env().get('python')
    return p if p and Path(p).exists() else sys.executable


def sub_env():
    e = env(); E = dict(os.environ)
    if e.get('node'):
        E['PATH'] = str(Path(e['node']).parent) + os.pathsep + E.get('PATH', '')
    return E


def run(args, cwd=None):
    print('>', ' '.join(str(x) for x in args))
    r = subprocess.run([str(x) for x in args], cwd=cwd, env=sub_env())
    if r.returncode:
        sys.exit(f'step failed ({r.returncode})')


def npx():
    e = env(); node = e.get('node')
    if node and (Path(node).parent / ('npx.cmd' if os.name == 'nt' else 'npx')).exists():
        return str(Path(node).parent / ('npx.cmd' if os.name == 'nt' else 'npx'))
    return e.get('npx') or shutil.which('npx.cmd' if os.name == 'nt' else 'npx')


def scene_hash(P):
    h = hashlib.sha256()
    h.update((P / 'comp' / 'scene.json').read_bytes()); h.update(b'\0'); h.update((P / 'plan.json').read_bytes())
    return h.hexdigest()


PLAN_SKELETON = {   # original starter copy (genre only: never the reference's lines)
    "aspect": "9:16", "title": "My money reel",
    "hud": {"label": "HAATH MEIN", "prefix": "₹", "from": 0.3, "to": 9.5, "keys": [[0.3, 10], [4.0, 2]]},
    "scenes": [
        {"surface": "canvas", "dur": 5, "cam": [[0, 540, 960, 1.0], [4.5, 540, 1100, 1.12]],
         "items": [{"type": "headline", "space": "screen", "anchor": "tl", "dy": 300, "at": 0.2, "text": "₹10 ki [cutting] chai."},
                   {"type": "card", "x": 540, "y": 1050, "at": 1.2, "title": "Ek glass", "icon": "sparkle", "sub": "₹10 mein bikta hai"}]},
        {"surface": "board", "color": "indigo", "dur": 4, "in": "cut", "impact": True,
         "items": [{"type": "statement", "x": 540, "y": 900, "at": 0.15, "text": "HAATH MEIN SIRF *₹2.*", "line2": "EK GLASS PE."}],
         "subs": [{"at": 1.0, "text": "baaki sab kharcha"}]}
    ]
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'):
        print(__doc__); return
    cmd, rest = sys.argv[1], sys.argv[2:]
    if cmd == 'setup':
        r = subprocess.run([sys.executable, str(SC / 'setup.py'), *rest]); sys.exit(r.returncode)
    if not rest:
        sys.exit('give the PROJECT folder')
    P = Path(rest[0]).resolve()
    if cmd == 'init':
        aspect = rest[rest.index('--aspect') + 1] if '--aspect' in rest else '9:16'
        for d in ('work', 'comp/assets/img', 'comp/assets/audio'):
            (P / d).mkdir(parents=True, exist_ok=True)
        if not (P / 'plan.json').exists():
            (P / 'plan.json').write_text(json.dumps(dict(PLAN_SKELETON, aspect=aspect), ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'project ready: {P}\n  next: write plan.json (references/scene_planning.md), then  preel.py prompts / build')
    elif cmd == 'transcribe':
        voice = Path(rest[1]).resolve(); lang = rest[rest.index('--lang') + 1] if '--lang' in rest else 'hi'
        (P / 'comp' / 'assets' / 'audio').mkdir(parents=True, exist_ok=True)
        run(['ffmpeg', '-v', 'error', '-y', '-i', voice, '-ac', '1', '-ar', '48000', P / 'work' / 'voice.wav'])
        run([py(), SC / 'transcribe.py', voice, P / 'work', '--lang', lang])
        print(f'next: read {P / "work" / "lines.txt"} + words_index.txt, tie scenes/items to words ("fromw", "atw"), then build')
    elif cmd == 'prompts':
        run([py(), SC / 'prop_cutout.py', 'prompts', P / 'plan.json', P / 'work' / 'prop_prompts.md'])
        print(f'SHOW the user {P / "work" / "prop_prompts.md"} (copy-paste prompts) if it lists any props.')
    elif cmd == 'cutout':
        src, name = rest[1], rest[2]
        run([sys.executable, SC / 'prop_cutout.py', 'cutout', src, P / 'comp' / 'assets' / 'img' / f'{name}.png'])
        print(f'use it in plan.json as  {{"type": "image", "src": "assets/img/{name}.png", ...}}')
    elif cmd == 'build':
        plan = json.loads((P / 'plan.json').read_text(encoding='utf-8'))
        voice = P / 'work' / 'voice.wav'; words = P / 'work' / 'words.tsv'
        has_voice = voice.exists() and words.exists()
        tmp = P / 'work' / '_plan_resolved.json'; tmp.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding='utf-8')
        run([py(), SC / 'build_scene.py', tmp, '--out', P / 'comp' / 'scene.json'] + (['--words', words] if has_voice else []), cwd=P)
        S = json.loads((P / 'comp' / 'scene.json').read_text(encoding='utf-8'))
        # SFX + bed are made and mixed on EVERY build, voice or not
        run([py(), SC / 'make_sfx.py', P / 'work' / 'sfx', '--bed-seconds', str(int(S['duration']) + 4), '--bpm', str(plan.get('bpm', 108))])
        (P / 'comp' / 'assets' / 'audio').mkdir(parents=True, exist_ok=True)
        run([py(), SC / 'mix_audio.py', P / 'comp' / 'scene.json', P / 'work' / 'sfx', P / 'comp' / 'assets' / 'audio' / 'mix.wav']
            + (['--voice', voice] if has_voice else []) + (['--events', P / 'work' / 'extra_sfx.json'] if (P / 'work' / 'extra_sfx.json').exists() else []))
        run([py(), SC / 'new_comp.py', P / 'comp'])
        run([npx(), 'hyperframes', 'lint', P / 'comp'])
        print('next: preel.py storyboard  (then SHOW it to the user and WAIT for their OK)' + ('' if has_voice else '   [no voice: SFX + bed only]'))
    elif cmd == 'storyboard':
        run([py(), SC / 'storyboard.py', P / 'comp', P / 'work' / 'storyboard', '--npx', npx()])
        (P / 'work' / 'storyboard' / 'scene_hash.txt').write_text(scene_hash(P))
        print(f'SHOW the user {P / "work" / "storyboard" / "storyboard.png"} + storyboard.md and STOP. Ask:\n'
              '  "Here is the storyboard of real frames. Reply OK to render the video, or tell me which shot/prop/text to change."')
    elif cmd == 'approve':
        sb = P / 'work' / 'storyboard' / 'scene_hash.txt'
        if not sb.exists() or sb.read_text().strip() != scene_hash(P):
            sys.exit('NOT APPROVED: the storyboard is missing or older than the current scene/plan. Run  preel.py storyboard  and show it first.')
        (P / 'work' / 'approved.json').write_text(json.dumps(dict(sha256=scene_hash(P), approved_at=time.strftime('%Y-%m-%d %H:%M:%S')), indent=1))
        print('storyboard approved for the current scene. Now: preel.py render')
    elif cmd == 'preview':
        run([npx(), 'hyperframes', 'preview', P / 'comp'])
    elif cmd == 'render':
        ok = P / 'work' / 'approved.json'
        cur = scene_hash(P)
        if not ok.exists():
            sys.exit('NO RENDER: work/approved.json is missing. Run storyboard, show it, get the user\'s OK, then  preel.py approve.')
        if json.loads(ok.read_text()).get('sha256') != cur:
            sys.exit('NO RENDER: plan.json or scene.json changed after the approval. Run storyboard again, show it, get a new OK, then approve.')
        S = json.loads((P / 'comp' / 'scene.json').read_text(encoding='utf-8'))
        out = P / f"{P.name}_{S.get('aspect', '9:16').replace(':', 'x')}.mp4"
        run([npx(), 'hyperframes', 'render', P / 'comp', '-o', out, '--quality', 'delivery', '--fps', str(S.get('fps', 30))])
        print(f'render -> {out}\nnext: preel.py score "{P}" "{out}"')
    elif cmd == 'score':
        src = rest[1] if len(rest) > 1 else P / 'work' / 'storyboard' / 'frames'
        run([py(), SC / 'score_render.py', src, '--scene', P / 'comp' / 'scene.json', '--out', P / 'work' / 'score'])
    else:
        print(__doc__); sys.exit(f'unknown command {cmd}')


if __name__ == '__main__':
    main()
