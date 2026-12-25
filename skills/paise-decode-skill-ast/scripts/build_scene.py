#!/usr/bin/env python3
"""plan.json -> comp/scene.json (absolute times, camera keys, SFX cue list, storyboard times).

  build_scene.py PLAN.json --out SCENE.json [--words work/words.tsv]
Plan times are RELATIVE to each scene start ("at"), or tied to the voice with "atw": word index
(0-based into words.tsv). A scene lasts "dur" seconds, or runs until the word "tow" / the next scene.
Every SFX cue is derived from the same numbers the engine animates, so sound and picture stay in sync
by construction (see references/scene_planning.md "SFX map").
"""
import argparse, json, math
from pathlib import Path

W916, W169 = (1080, 1920), (1920, 1080)

# item type -> (sfx on entrance, gain dB)  [D] levels tuned by ear against the reference mix (bible §7)
ENTER_SFX = {
    'card': ('pop', -10), 'pill': ('pop_hi', -12), 'phone': ('swoosh', -12), 'compare': ('swoosh', -11),
    'note': ('paper', -10), 'image': ('pop', -10), 'quote': ('paper', -12), 'math': ('swoosh', -12),
    'progress': ('swoosh', -14), 'cup': ('pop', -11), 'statuspill': ('pop_hi', -12), 'notebook': ('paper', -8), 'glb3d': ('pop', -10), 'arrow': ('swish', -13), 'block': ('thud', -12), 'text': ('pop_hi', -14),
}
SETTLE = {'statuspill': 0.5, 'notebook': 1.0, 'character3d': 0.9, 'mascot3d': 0.9, 'glb3d': 0.9, 'card': 0.6, 'pill': 0.6, 'mascot': 1.0, 'person': 0.9, 'coins': 1.4, 'number': 0.9, 'stamp': 0.4,
          'statement': 0.6, 'headline': 0.5, 'math': 0.8, 'compare': 1.2, 'bars': 1.2, 'quote': 0.8, 'phone': 0.5,
          'barrier': 0.6, 'arrow': 0.7, 'kicker': 0.8, 'image': 0.9, 'progress': 0.6, 'note': 0.6, 'block': 0.4, 'text': 0.4}


def read_words(p):
    out = []
    if p and Path(p).exists():
        for ln in Path(p).read_text(encoding='utf-8').splitlines():
            a = ln.split('\t')
            if len(a) >= 3:
                out.append((float(a[0]), float(a[1]), a[2]))
    return out


# [M camera_moves.py, refs at 60 fps] canvas look: a whip every ~1.2 s hold, 0.45 s long, ~half a frame or more
MOVE_DUR, MIN_JUMP = 0.45, 250


def autocam(sc, s0, e0, words, wide):
    """Camera keys that whip to each new group of world items as it lands (hold -> 0.45 s whip -> hold)."""
    pts = []
    for it in sc.get('items', []):
        if it.get('space') == 'screen' or it.get('cam') is False:
            continue
        at = (words[it['atw']][0] if ('atw' in it and words) else s0 + it.get('at', 0))
        pts.append((at, it.get('x16', it.get('x', 540)) if wide else it.get('x', 540), it.get('y16', it.get('y', 960)) if wide else it.get('y', 960), it.get('camGroup')))
    pts.sort(key=lambda p: p[0])
    groups, last_at, last_tag = [], -9, None
    for at, x, y, tag in pts:   # same "camGroup", or landing within 0.9 s of the previous one and near it = one stop
        if groups and ((tag and tag == last_tag) or (at - last_at < 0.9 and abs(x - groups[-1][1]) < 700 and abs(y - groups[-1][2]) < 900)):
            g = groups[-1]; n = g[3] + 1; groups[-1] = (g[0], (g[1] * g[3] + x) / n, (g[2] * g[3] + y) / n, n)
        else:
            groups.append((at, x, y, 1))
        last_at, last_tag = at, tag
    if not groups:
        return []
    z0 = sc.get('autoZoom', 1.0)
    keys = [dict(t=s0, x=groups[0][1], y=groups[0][2], z=z0)]
    for at, x, y, _ in groups[1:]:
        last = keys[-1]
        if abs(x - last['x']) + abs(y - last['y']) < MIN_JUMP:
            continue
        t1 = max(last['t'] + 0.3, min(at + 0.05, e0 - 0.1)); t0 = max(last['t'], t1 - MOVE_DUR)
        keys.append(dict(t=round(t0, 3), x=last['x'], y=last['y'], z=z0 * 1.03))   # small push during the hold
        keys.append(dict(t=round(t1, 3), x=x, y=y, z=z0))
    keys.append(dict(t=e0, x=keys[-1]['x'], y=keys[-1]['y'], z=z0 * 1.04))
    return keys


PUNCH_TYPES = ('statuspill', 'number', 'statement', 'stamp', 'character3d', 'mascot3d', 'glb3d', 'mascot', 'person', 'card', 'math', 'compare', 'phone', 'image', 'cup')


def punchcam(sc, items, s0, e0):
    """[M v3, 1.1M reference: 21-44 camera moves/min, holds ~0.6-1.2 s] automatic camera for boards and
    non-canvas scenes: a 0.3 s punch on every landing (number done counting, statement word, stamp, character),
    VS boards whip to the half that is speaking then pull back, notebooks glide to the line being written.
    Zoom stays <= 1.36 on text so nothing leaves the frame."""
    surf = sc.get('surface', 'canvas'); lands = []
    for it in items:
        ty, at = it['type'], it['at']
        if ty in PUNCH_TYPES and (it.get('space') != 'screen' or ty == 'statuspill'):
            t = at + ((it.get('wordTimes') or [0])[0]) + (it.get('count', 0.7) if ty == 'number' else 0.0)
            lands.append((t, it, None))
        if ty == 'notebook':
            for j, ln in enumerate(it.get('lines', [])):
                if j:
                    lands.append((at + ln.get('at', j * 0.9), it, j))
    lands.sort(key=lambda x: x[0]); kept = []
    for l in lands:
        if s0 + 0.3 < l[0] < e0 - 0.4 and (not kept or l[0] - kept[-1][0] >= 0.9):
            kept.append(l)
    keys = [dict(t=s0, x=540, y=960, z=1.0)]
    for i, (t, it, line) in enumerate(kept):
        last = keys[-1]
        if line is not None:   # notebook: centre the written block, deeper on the last line
            h = it.get('h', 1300); top = it.get('y', 960) - h / 2; row = line + 0.6
            tx, ty, tz = it.get('x', 540), top + 96 + row * 90 - 60, min(1.36, 1.24 + 0.06 * line)
        elif surf == 'split_vs':   # whip to the half whose content lands
            tx, ty, tz = 540, it.get('y', 960) - 40, 1.30 if abs(it.get('y', 960) - last['y']) > 200 else min(1.42, last['z'] + 0.1)
        else:                      # punch in / settle back, alternating
            tx, ty, tz = 540, 960 - (20 if i % 2 == 0 else 0), (1.13 if i % 2 == 0 else 1.04)
        keys.append(dict(t=round(max(last['t'], t - 0.06), 3), x=last['x'], y=last['y'], z=last['z']))
        keys.append(dict(t=round(t + 0.3, 3), x=tx, y=ty, z=tz))
    if surf == 'split_vs' and e0 - 1.2 > keys[-1]['t']:   # end on both halves + the badge
        keys.append(dict(t=round(e0 - 1.2, 3), x=keys[-1]['x'], y=keys[-1]['y'], z=keys[-1]['z']))
        keys.append(dict(t=round(e0 - 0.8, 3), x=540, y=960, z=1.0))
    keys.append(dict(t=e0, x=keys[-1]['x'], y=keys[-1]['y'], z=keys[-1]['z'] * 1.02))
    return keys


def tokens(text):
    import re
    out = []
    for m in re.finditer(r'(\*[^*]+\*|\[[^\]]+\]|~[^~]+~|\S+)', text or ''):
        s = m.group(0)
        if s[0] == '*':
            out += [(w, 'acc') for w in s[1:-1].split()]
        elif s[0] in '[~':
            out.append((s[1:-1], 'pill' if s[0] == '[' else 'strike'))
        else:
            out.append((s, ''))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('plan'); ap.add_argument('--out', required=True); ap.add_argument('--words')
    a = ap.parse_args()
    P = json.loads(Path(a.plan).read_text(encoding='utf-8'))
    words = read_words(a.words or P.get('words_tsv'))
    aspect = P.get('aspect', '9:16'); wide = aspect == '16:9'
    Wd, Hd = W169 if wide else W916
    scenes, events, subs = [], [], []

    def ev(t, name, gain=-12):
        events.append(dict(t=round(t, 3), sfx=name, gain_db=gain))

    t = 0.0
    raw = P['scenes']
    for i, sc in enumerate(raw):
        s0 = words[sc['fromw']][0] if ('fromw' in sc and words) else sc.get('from', t)
        if 'dur' in sc:
            e0 = s0 + sc['dur']
        elif 'tow' in sc and words:
            e0 = words[sc['tow']][1]
        elif i + 1 < len(raw) and 'from' in raw[i + 1]:
            e0 = raw[i + 1]['from']
        elif i + 1 < len(raw) and 'fromw' in raw[i + 1] and words:
            e0 = words[raw[i + 1]['fromw']][0]          # run until the next scene starts (no gaps)
        elif i + 1 == len(raw) and words:
            e0 = words[-1][1] + 0.8                     # last scene: until the voice ends + a short tail
        else:
            e0 = s0 + 3.0
        S = {k: v for k, v in sc.items() if k not in ('items', 'cam', 'subs', 'sfx', 'dur', 'from', 'fromw', 'tow')}
        S.update(s=round(s0, 3), e=round(e0, 3))

        def absT(obj, key='at', wkey='atw', default=0.0):
            if wkey in obj and words:
                return words[obj[wkey]][0]
            return s0 + obj.get(key, default)
        # camera keys: [[t_rel, x, y, z, ease?], ...] or dicts
        cam = []
        for k in sc.get('cam', []):
            if isinstance(k, dict):
                kk = dict(k); kk['t'] = s0 + k.get('t', 0)
            else:
                kk = dict(t=s0 + k[0], x=k[1], y=k[2], z=k[3] if len(k) > 3 else 1)
                if len(k) > 4:
                    kk['ease'] = k[4]
            if wide:
                kk['x'] = kk.get('x16', kk['x']); kk['y'] = kk.get('y16', kk['y'])
            cam.append(kk)
        if not cam and sc.get('autocam') and sc.get('surface', 'canvas') in ('canvas', 'pastel', 'mist', 'peach'):
            cam = autocam(sc, s0, e0, words, wide)
        if not cam:
            cam = [dict(t=s0, x=540, y=960, z=1)]
        S['cam'] = cam
        # fast camera moves inside a scene = whip pans -> whoosh
        for p, q in zip(cam, cam[1:]):
            dist = math.hypot(q['x'] - p['x'], q['y'] - p['y']); dt = max(1e-3, q['t'] - p['t'])
            if dist / dt > 1400:
                ev(p['t'], 'whoosh', -9)
            elif dist > 250 or abs(q.get('z', 1) - p.get('z', 1)) > 0.25:
                ev(p['t'], 'glide', -17)
        items, settle = [], s0 + 0.6
        for it in sc.get('items', []):
            I = dict(it)
            I['at'] = round(absT(it), 3)
            if 'out' in it:
                I['out'] = round(s0 + it['out'], 3)
            if 'outw' in it and words:
                I['out'] = words[it['outw']][1]
            if wide:
                I['x'] = it.get('x16', it.get('x', 0)); I['y'] = it.get('y16', it.get('y', 0))
            # per-word times tied to the voice: "wordsw": [i0, i1)
            if 'wordsw' in it and words:
                i0, i1 = it['wordsw']; I['wordTimes'] = [round(words[j][0] - I['at'], 3) for j in range(i0, i1)]
            if 'atws' in it and words:   # one word index per on-screen token (any order, may skip words)
                I['wordTimes'] = [round(words[j][0] - I['at'], 3) for j in it['atws']]
            if I.get('tag') and 'atw' in I['tag'] and words:
                I['tag'] = dict(I['tag'], at=round(words[I['tag']['atw']][0] - s0, 3))
            for kk in ('angle', 'keys'):
                if kk in it:
                    I[kk] = [dict(x, t=round(s0 + x['t'], 3)) for x in it[kk]]
            # board-aware colour defaults: never yellow-on-yellow or red-on-red [D]
            surf, bcol = sc.get('surface', 'canvas'), sc.get('color')
            if surf == 'board' and bcol in ('yellow', 'orange'):
                if I['type'] == 'statement':
                    I.setdefault('color', '#1E1B33'); I.setdefault('accent', 'red' if bcol == 'yellow' else '#FFFFFF')
                if I['type'] in ('number',):
                    I.setdefault('color', '#1E1B33')
                if I['type'] == 'kicker':
                    I.setdefault('color', 'rgba(30,27,51,0.75)')
            if I['type'] == 'stamp' and surf in ('board', 'indigo', 'slate'):
                if bcol in ('red', 'maroon'):
                    I.setdefault('color', 'yellow'); I.setdefault('fill', True)
                elif bcol in ('yellow', 'orange'):
                    I.setdefault('color', 'navy'); I.setdefault('fill', True)
            items.append(I)
            ty, at = I['type'], I['at']
            nw = len(tokens(I.get('text', ''))) + len(tokens(I.get('line2', '')))
            per = I.get('per', 0.16 if ty == 'statement' else 0.09)
            st_t = at + SETTLE.get(ty, 0.6) + (nw * per if ty in ('statement', 'headline') else 0)
            if I.get('wordTimes') and ty in ('statement', 'headline'):
                st_t = at + max(I['wordTimes']) + 0.5 + max(0, nw - len(I['wordTimes'])) * per
            if ty == 'math':
                st_t = at + len(I.get('rows', [])) * I.get('stagger', 0.55) + 1.0
            if ty == 'coins':
                st_t = at + I.get('n', 6) * I.get('gap', 0.12) + 0.8
            I['_settle'] = round(st_t, 3)
            settle = max(settle, st_t)
            # ---- SFX derived from the animation ----
            if ty in ENTER_SFX and I.get('sfx', True) and I.get('enter') != 'drop':
                ev(at, *ENTER_SFX[ty])
            if ty == 'notebook':
                for j, ln in enumerate(I.get('lines', [])):
                    lt = at + ln.get('at', j * 0.9); rd = max(0.35, len(ln.get('text', '')) * 0.035)
                    ev(lt, 'scribble', -12)
                    if ln.get('check'):
                        ev(lt + rd, 'check', -13)
                    if ln.get('circle'):
                        ev(lt + rd + ln.get('circleDelay', 0.3), 'marker', -9)
                    if ln.get('strike'):
                        ev(lt + rd + 0.2, 'marker', -12)
                    st_t = max(st_t, lt + rd + 1.0)
                settle = max(settle, st_t); I['_settle'] = round(st_t, 3)
            if ty in ('mascot', 'person', 'character3d', 'mascot3d') or (ty in ('cup', 'image') and I.get('enter') == 'drop'):
                en = I.get('enter', 'pop')
                if en == 'drop':
                    d = I.get('dur', 0.5); ev(at, 'fall', -16); ev(at + d * 0.55, 'thud', -9); ev(at + d * 0.55, 'boing', -13)
                elif en == 'rise':
                    ev(at, 'boing', -12)
                else:
                    ev(at, 'pop', -10)
            if ty == 'coins':
                for j in range(I.get('n', 6)):
                    ev(at + j * I.get('gap', 0.12) + 0.275, 'coin', -13)
            if ty == 'stamp':
                ev(at + 0.12, 'stamp', -7)
            if ty == 'number':
                cnt = I.get('count', 0.7); n = max(3, int(cnt / 0.06))
                for j in range(n):
                    ev(at + j * cnt / n, 'tick', -20)
                ev(at + cnt, 'ding', -11)
            if ty == 'statement':
                toks = tokens(I.get('text', '')) + tokens(I.get('line2', ''))
                for j, (w, k) in enumerate(toks):
                    wl = I.get('wordTimes') or []
                    wt = at + (wl[j] if j < len(wl) else (wl[-1] + (j - len(wl) + 1) * I.get('per', 0.16) if wl else j * I.get('per', 0.16)))
                    ev(wt, 'word_hi' if k == 'acc' else 'word', -14 if k == 'acc' else -19)
            if ty == 'headline':
                toks = tokens(I.get('text', ''))
                for j, (w, k) in enumerate(toks):
                    wl = I.get('wordTimes') or []
                    wt = at + (wl[j] if j < len(wl) else (wl[-1] + (j - len(wl) + 1) * I.get('per', 0.09) if wl else j * I.get('per', 0.09)))
                    ev(wt, 'pop_hi' if k == 'pill' else 'key', -13 if k == 'pill' else -22)
            if ty == 'kicker':
                ev(at, 'type', -20)
            if ty == 'barrier':
                for k in I.get('angle', [])[1:]:
                    ev(k['t'], 'clack', -9)
            if ty == 'bars':
                for j in range(len(I.get('values', []))):
                    ev(at + j * I.get('stagger', 0.18), 'pop', -12)
            if ty == 'math':
                rows = I.get('rows', []); sg = I.get('stagger', 0.55)
                for j, r in enumerate(rows):
                    ev(at + r.get('at', j * sg), 'tick_row', -13)
                if I.get('result', True) is not False:
                    ev(at + len(rows) * sg + 0.35, 'cash', -9)
            if ty == 'compare':
                for j, side in enumerate(('left', 'right')):
                    for r in range(len(I.get(side, {}).get('rows', []))):
                        ev(at + j * I.get('stagger', 0.35) + 0.25 + r * 0.22, 'check' if j else 'cross', -14)
            if ty == 'card' and I.get('tag'):
                ev(I['tag'].get('at', at - s0 + 0.5) + s0 if 'at' in I['tag'] else at + 0.5, 'stamp', -12)
            if 'tag' in I and isinstance(I['tag'], dict) and 'at' in I['tag']:
                I['tag'] = dict(I['tag'], at=round(s0 + I['tag']['at'], 3))
        if sc.get('surface') == 'diorama3d':
            w = sc.get('world', {})
            for p in w.get('plots', []):
                if p.get('at') is not None:
                    ev(s0 + p['at'], 'swell', -16); settle = max(settle, s0 + p['at'] + 0.6)
            for b in w.get('buildings', []):
                if b.get('at') is not None:
                    ev(s0 + b['at'], 'whoosh_up', -12); ev(s0 + b['at'] + b.get('dur', 1.2), 'thud', -9); settle = max(settle, s0 + b['at'] + b.get('dur', 1.2) + 0.4)
            for g in w.get('signs', []):
                if g.get('at') is not None:
                    ev(s0 + g['at'], 'clack', -10)
            k = sc.get('cam3d', [])
            for p, q in zip(k, k[1:]):
                if abs(q[1] - p[1]) + abs(q[2] - p[2]) > 6:
                    ev(s0 + p[0], 'glide', -15)
        if sc.get('surface') == 'split_vs' and sc.get('badge', True) is not False:
            vt = sc.get('vsAt', 0.25); S['vsAt'] = round(s0 + vt, 3); ev(s0 + vt, 'stamp', -8)
        # automatic camera for every non-canvas 2D scene without hand-written keys (v3 default; "autocam": false to keep it still)
        if not sc.get('cam') and sc.get('autocam', True) is not False and sc.get('surface', 'canvas') not in ('canvas', 'cream_smooth', 'diorama3d'):
            S['cam'] = cam = punchcam(sc, items, s0, e0)
            for p, q in zip(cam, cam[1:]):
                if math.hypot(q['x'] - p['x'], q['y'] - p['y']) > 250:
                    ev(p['t'], 'whoosh', -12)
                elif abs(q['z'] - p['z']) > 0.05:
                    ev(p['t'], 'swish', -20)
        S['items'] = items
        S['sb'] = round(min(e0 - 0.08, max(s0 + 0.5, settle)), 3)    # storyboard frame: after the last entrance settles
        # one storyboard panel per camera stop: split the scene where the camera travels (glide / whip)
        cuts = [(p['t'], q['t']) for p, q in zip(cam, cam[1:]) if math.hypot(q['x'] - p['x'], q['y'] - p['y']) > 250]
        if sc.get('surface') == 'diorama3d':   # 3D camera moves split the diorama into panels too
            k3 = sc.get('cam3d', [])
            cuts = [(s0 + p[0], s0 + q[0]) for p, q in zip(k3, k3[1:]) if abs(q[1] - p[1]) + abs(q[2] - p[2]) > 4 or abs(q[3] - p[3]) > 6]
            for b in sc.get('world', {}).get('buildings', []):   # a building growing gets its own panel
                if b.get('at') is not None:
                    cuts.append((s0 + b['at'] - 0.05, s0 + b['at'])); 
            cuts.sort()
        wins, w0 = [], s0
        for m0, m1 in cuts:
            wins.append((w0, m0)); w0 = m1
        wins.append((w0, e0))
        wins = [w for w in wins if w[1] - w[0] >= 0.3] or [(s0, e0)]
        sbs = []
        for a0, a1 in wins:
            inwin = [it['_settle'] for it in items if a0 - 0.05 <= it['at'] < a1 and it.get('space') != 'screen'] + \
                    [it['_settle'] for it in items if a0 - 0.05 <= it['at'] < a1 and it.get('space') == 'screen']
            sbs.append(round(max(s0 + 0.05, min(a1 - 0.08, max(a0 + 0.4, max(inwin) if inwin else a0 + 0.6))), 3))
        sbs = sorted({x for x in sbs})
        S['sbs'] = sbs
        for sb in sc.get('subs', []):
            subs.append(dict(s=round(absT(sb), 3), e=round(s0 + sb['to'] if 'to' in sb else e0 - 0.1, 3), text=sb['text'],
                             dark=sc.get('surface', 'canvas') in ('canvas', 'pastel', 'peach', 'mist') or sc.get('color') in ('yellow', 'orange')))
        for x in sc.get('sfx', []):
            ev(absT(x), x['name'], x.get('gain_db', -12))
        # transition into this scene
        if i > 0:
            tr = S.get('in', 'cut')
            ev(s0 - (0.12 if tr == 'whip' else 0), {'cut': 'cut', 'whip': 'whoosh', 'zoom': 'whoosh_up', 'dissolve': 'swell', 'wipe': 'whoosh'}.get(tr, 'cut'), -9 if tr != 'cut' else -15)
        if S.get('impact'):
            ev(s0, 'impact', -6)
        scenes.append(S); t = e0
    dur = round(scenes[-1]['e'], 3)
    hud = P.get('hud')
    if hud:
        H = dict(hud); H['keys'] = [dict(t=round(k[0], 3), v=k[1]) for k in hud.get('keys', [])]
        prev = None
        for k in H['keys']:
            if prev is not None and k['v'] != prev:
                ev(k['t'], 'hud_down' if k['v'] < prev else 'hud_up', -10)
                for j in range(6):
                    ev(k['t'] + j * 0.08, 'tick', -21)
            prev = k['v']
        hud = H
    # thin the cue list: same sound closer than 70 ms is dropped
    events.sort(key=lambda e: e['t']); thin, last = [], {}
    for e in events:
        if e['t'] - last.get(e['sfx'], -9) >= 0.07 and 0 <= e['t'] < dur:
            thin.append(e); last[e['sfx']] = e['t']
    out = dict(aspect=aspect, width=Wd, height=Hd, fps=P.get('fps', 30), duration=dur, title=P.get('title', ''),
               scenes=scenes, subs=subs, hud=hud, events=thin, style=P.get('style', {}),
               voice=P.get('voice'), mix=P.get('mix'), motionBlur=P.get('motionBlur', True))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    gaps = [b['s'] - a_['s'] for a_, b in zip(scenes, scenes[1:])]
    beats = sorted({round(e['t'], 1) for e in thin if e['sfx'] not in ('tick', 'key', 'word', 'type')})
    bg = [b - a_ for a_, b in zip(beats, beats[1:])]
    print(f"scene -> {a.out}: {Wd}x{Hd}, {dur} s, {len(scenes)} scenes, {len(thin)} sfx cues, "
          f"longest scene {max([s['e'] - s['s'] for s in scenes]):.1f} s, longest gap between beats {max(bg) if bg else 0:.1f} s")


if __name__ == '__main__':
    main()
