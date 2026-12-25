# AI Documentary — reference

## 1. The script formula

1. **Cold open with an exact moment + a countdown or shocking number** (first 20 s, first 50 words):
   "26 April 1986, raat ke 1 baj kar 23 minute. Reactor number 4 ke paas ab sirf 40 second bache hain."
2. **Flip the question:** "Asli sawaal ye nahi ki ... Asli sawaal ye hai ki ...?" The whole video answers this one
   question ("Asli sawaal ye nahi ki reactor phata kaise. Asli sawaal ye hai ki shahar ko 36 ghante tak bataya kyun
   nahi gaya?").
3. **Promise:** the answer is hidden inside the story ("jawab un 36 ghanton ki ek-ek ghadi mein hai").
4. **A counter or clock as the backbone:** warning 1 ... 6, depth 1 km ... 11 km, year by year. It tells viewers how
   far they are and keeps them watching.
5. **Plant a callback early:** "ye naam yaad rakhiyega ..." and pay it off later.
6. **Talk to the viewer:** "aap sochenge ... ji nahi", "aap khud sochiye ...".
7. **Everyday comparisons for big numbers:** "ek cricket stadium jitna", "Delhi se Agra jitni doori",
   "ek paani ki tanki jitna bhaari".
8. **Myth vs truth:** "barson tak log maante rahe ... lekin jaanch mein sach kuch aur nikla."
9. **Asks inside the story, never at the start:** `[COMMENT ASK]` with 3 choices at ~30 % ("aapke hisaab se
   zimmedar kaun: operator, design ya system?"), `[LIKE ASK]` tied to a surprise at ~45 % ("ye baat nayi lagi ho to
   like daba dijiye"), `[SHARE ASK]` near the end (send it to one friend who loves true stories), `[SUBSCRIBE]` last
   (the next story is on the screen now).
10. **Close the loop:** go back to the first question, answer it, end on one short quotable line.

Every 60-90 seconds there is something new: a reveal, a question to the viewer, or a myth-vs-truth turn.

## 2. The file format (`documentary.md`, read by `doc_check.py`)

```
# <Title of the project>
LENGTH: 8          (minutes, from question 2)
CLIP: 8            (seconds, from question 6)
LOOK: dark cinematic
LANGUAGE: Hindi       (English = 140 words/min in the checker, others 150)
START CARD: Is video ke drishya AI se bane hain. Ghatnayein sachchi hain, drishya kalpanik.

## RESEARCH
1. <fact with exact number/date>. Source: <site — page title> (opened) <link>   <- from memory only: "— check karein"
2. ...
CENTRAL QUESTION: ...
MYTH VS TRUTH: ...
CALLBACK: ...
COMPARISONS: ...

## SCRIPT
### Chapter 1: <name>
<narration lines>
[COMMENT ASK] <the ask line>
...
[SUBSCRIBE] <last line>

## SHOTS
| # | time | narration | type | what moves | on-screen text | sound | music |
|---|---|---|---|---|---|---|---|
| 1 | 0:00 | first words of the line ... | AI clip | slow push in, sub lights sweep | 1912 | sonar ping | low suspense |
| 2 | 0:08 | ... | map | zoom to North Atlantic | | wind | |

## CARDS
4: map | places=<name>:<lat>,<lon>*;<name>:<lat>,<lon>! | zoom=out | caption=<max 4 words>
8: boxes | n=5 | title=<max 4 words>

## PROMPTS
### Clip 1
START: <scene>, <style line of the look>
MOTION: <one camera move> + <one thing that moves>, <clip length> seconds, ...

```

- `type` is one of: `AI clip`, `map`, `globe`, `diagram`, `number card`, `text card`, `archive` (a real
  public-domain photo or document; note its credit).
- Clip numbers in PROMPTS match the `#` of the AI clip rows. CARDS numbers match the `#` of every other row
  (map, globe, diagram, number card, text card): one line each, rendered by `make_cards.py` (section 6). With "pictures only" (question 5 = 5) write
  `MOTION: editor: slow push in` (the move the user makes in the editor) instead of a video prompt.

## 3. Clip prompts

**START (image prompt):** who / what, where, the moment, the light; then the style line of the look:
- dark cinematic: `cinematic documentary still, photorealistic, dramatic chiaroscuro lighting, teal and orange grade, deep blues and warm gold, heavy vignette, volumetric light, 16:9, no text, no logos, no real person's face`
- old archive: `archival documentary photograph, photorealistic, sepia and faded colours, film grain, soft natural light, slight vignette, 16:9, no text, no logos, no real person's face`
- bright natural: `natural history documentary still, photorealistic, soft daylight, rich true colours, shallow depth of field, 16:9, no text, no logos, no real person's face`

**MOTION (video prompt):** exactly **one slow camera move** + **one thing that moves**, calm and realistic, the
clip length in seconds, and `no text, no talking, no morphing`.
- Camera moves: slow push in, slow pull back, glide forward, orbit left / right, rise up, descend, pan left / right,
  tilt up, handheld drift.
- Things that move: searchlight sweeps, silt / dust drifts, waves roll, smoke rises, fire flickers, fish swim past,
  bubbles rise, snow falls, clouds race, lightning flashes, water drips, flags flap, a door creaks open.
- Bad: two camera moves at once, people talking, close faces of real people, text or numbers inside the clip
  (AI tools misspell them: add numbers in the editor).

## 4. Start card

The first 2 s of the video, one line: AI-made scenes, true events (the `START CARD:` line at the top of the file).

## 5. Topic rules

A famous name + one question. Good kinds: sea and ocean mysteries, disasters (ships, planes, mines), lost cities,
space firsts, great engineering (dams, bridges, canals), wars told minute by minute, strange "why is it still
there?" places. Check that the facts exist in reliable sources before writing.

## 6. Cards (`## CARDS`, rendered by `make_cards.py`)

One line per non-AI shot: `<shot #>: <kind> | key=value | key=value`. Every card is 1280x720, 30 fps, dark blue
(#0B1626) with vignette and grain, white / gold (#E8B04B) / red (#D7263D) text, and lasts exactly as long as its
slot in the shot list (`dur=<s>` overrides; the last shot defaults to 4 s). On-screen words stay short (max 4).
Any kind takes `caption=` (gold words top-left).

| kind | what it shows | keys |
|---|---|---|
| `words` | 1-5 short lines appearing one by one | `items=a;b;c`, `hot=3` (gold line numbers), `size=` |
| `type` | a quote typed letter by letter | `text="..."`, `sub=` (grey line under it) |
| `boxes` | a row of boxes = a counter (the 5 safeguards, 7 warnings ...) | `n=5`, `title=`, `mark=none` (boxes pop in) / `x` (red X on each) / `tick`, `labels=1;2;3` |
| `count` | a number counting up, then a second number | `a=3,787`, `from=0` (start value; `from=40` with `a=0 sec` counts down), `a_label=`, `b=25,000 तक`, `b_label=` (b is optional) |
| `shrink` | a big number shrinks away, a small one takes its place | `a=$470 मिलियन`, `b=$550`, `b_sub=` |
| `fill` | a truck outline filling with grey gas (how big is X tonnes) | `label=` |
| `layers` | air on top, a heavy gas / water band sinking to the ground | `top=हवा`, `bottom=गैस`, `label=2x भारी` |
| `map` | schematic map: city lights, red hazard dot, rail line, spreading plume | `places=Name:lat,lon*` (`*` city lights, `!` red hazard, `.` dot; a name starting with `_` hides its label), `zoom=in/out/none`, `line=A,B,C`, `stop=A,C` (turn red one by one), `plume=SE` (N, NE ... NW), `span=` (degrees shown), `city_r=`, `lights=`, `note=off` |
| `end` | end screen over the last clip, blurred, with an empty slot for YouTube's end-screen video | `text=`, `sub=`, `bg=clips/shot_48.mp4`, `slots=off`, `dur=6` |

Maps are schematic (no map tiles, so no licence problem) and carry a small "नक्शा सांकेतिक". Use coordinates you
are sure of or looked up. Example (Bhopal, `examples` folder style):
```
4: map | places=भोपाल:23.260,77.413*;फ़ैक्ट्री:23.279,77.410! | zoom=out | caption=5 लाख+
25: map | places=भोपाल:23.260,77.413*;फ़ैक्ट्री:23.279,77.410! | plume=SE
33: map | places=इटारसी:22.614,77.762*;भोपाल:23.260,77.413*;विदिशा:23.525,77.808* | line=इटारसी,भोपाल,विदिशा | stop=इटारसी,विदिशा | city_r=0.035 | lights=350
40: boxes | n=5 | mark=x | title=5 में से 0
41: count | a=3,787 | a_label=सरकारी आँकड़ा | b=25,000 तक | b_label=अनुमान
```

## 7. Music plan (`## MUSIC`, used by `assemble.py`)

One line per change: `<time> = <file> | from=<s into the track> | gain=<dB>`, or `<time> = -` for silence until the
next line. Paths are relative to `documentary.md`. Each bed is levelled to the same loudness (`--music-db`, default
-27), cross-faded over 1 s into the next, ducked under the voice and faded out over the last 3 s.
```
## MUSIC
0:00 = music/dark_build.mp3
1:26 = music/low_drone.wav | gain=2
2:02 = -
2:04 = music/hero_theme.mp3 | from=12
3:08 = music/sad_end.mp3
```
Pick from the shot list's music column: dark build for the cold open and the counter, a drone under the hard
facts, a warm theme for the hero / callback, a short silence before the line that should hit, a soft end theme.
Only music the user may use on YouTube.
