#!/usr/bin/env python3
"""Create or refresh the HyperFrames composition from scene.json.

  new_comp.py COMP_DIR [--scene COMP_DIR/scene.json]
- First run: copies templates/starter (gsap, folders) into COMP_DIR.
- Every run: copies the fonts and the current engine, writes assets/scene.js, sets size, duration and the
  <audio> tag (assets/audio/mix.wav: SFX + bed, plus the voice when there is one).
- Never leaves a render.js / *.mjs (review tools that render with plain `hyperframes render` need the plain path).
- .hyperframes/credit-limit.json is always {"credits": 0}: no cloud spend.
"""
import argparse, json, shutil
from pathlib import Path

SK = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('comp'); ap.add_argument('--scene')
    a = ap.parse_args()
    comp = Path(a.comp); comp.mkdir(parents=True, exist_ok=True)
    if not (comp / 'hyperframes.json').exists():
        shutil.copytree(SK / 'templates' / 'starter', comp, dirs_exist_ok=True)
    (comp / 'assets' / 'fonts').mkdir(parents=True, exist_ok=True)
    for f in (SK / 'fonts').glob('*.ttf'):
        dst = comp / 'assets' / 'fonts' / f.name
        if not dst.exists() or dst.stat().st_size != f.stat().st_size:
            shutil.copy(f, dst)
    hf = comp / '.hyperframes'; hf.mkdir(exist_ok=True)
    (hf / 'credit-limit.json').write_text('{"credits": 0}\n')
    shutil.copy(SK / 'scripts' / 'pd_engine.js', comp / 'assets' / 'pd_engine.js')
    # true 3D layer: three.js (MIT, bundled) + our diorama/character module, served as plain .js for any server
    shutil.copytree(SK / 'templates' / 'starter' / 'assets' / 'three', comp / 'assets' / 'three', dirs_exist_ok=True)
    shutil.copy(SK / 'scripts' / 'three_diorama.mjs', comp / 'assets' / 'pd3d.js')
    S = json.loads((Path(a.scene) if a.scene else comp / 'scene.json').read_text(encoding='utf-8'))
    dur = round(float(S['duration']), 3); W, H = int(S['width']), int(S['height'])
    (comp / 'assets' / 'scene.js').write_text('window.SCENE = ' + json.dumps(S, ensure_ascii=False) + ';\n', encoding='utf-8')
    html = (SK / 'templates' / 'starter' / 'index.html').read_text(encoding='utf-8')
    html = html.replace('__DUR__', str(dur)).replace('__W__', str(W)).replace('__H__', str(H))
    tag = ''
    if (comp / 'assets' / 'audio' / 'mix.wav').exists():
        tag = f'<audio id="mix" class="clip" src="assets/audio/mix.wav" data-start="0" data-duration="{dur}" data-track-index="2"></audio>'
    html = html.replace('<!--AUDIO-->', tag)
    uses3d = any(sc.get('surface') == 'diorama3d' or any(it.get('type') in ('character3d', 'mascot3d', 'glb3d') for it in sc.get('items', [])) for sc in S.get('scenes', []))
    if not uses3d:   # no 3D in this video: leave the WebGL module out (faster renders)
        import re
        html = re.sub(r'<!--3D-->.*?<!--/3D-->', '', html, flags=re.S)
    (comp / 'index.html').write_text(html, encoding='utf-8')
    for bad in list(comp.glob('render.js')) + list(comp.glob('*.mjs')):
        bad.unlink()
    print(f'composition ready: {comp}  ({W}x{H}, {dur} s, {len(S.get("scenes", []))} scenes, audio: {"mix.wav" if tag else "none"})')


if __name__ == '__main__':
    main()
