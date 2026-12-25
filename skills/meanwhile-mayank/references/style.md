# The fixed editing style (keep this the same every time)

Measured from three reference Shorts, frame by frame (details: reference-analysis.md).

**Fixed (always):**
- A shot every ~2.5–4 s; the camera always moves inside a shot (push-in 1.00→1.06–1.10, or a slow pull-out,
  or a drift with pan 0.01–0.03). No frame is ever fully still.
- Three visual families, cut between them: (1) real-life scene BGs with characters seen from behind or only
  their hands, (2) 3D medical renders, (3) explainer boards (gradient wall + photoreal EL props + code widgets).
  Change family at least every 2–3 shots.
- Captions are key phrases, never full subtitles: top-left, ALL CAPS, tall condensed font. Line 1 is the plain
  text colour (setup); line 2 is about 1.5× bigger in an accent gradient with glow (the punch). Words appear
  one by one, on the spoken word (`cue`). There is a new caption block for every sentence or idea, and one or
  two blocks per shot. Use 2–5 words per line, in Hinglish, with symbols like + → ~ % °C.
- Numbers are shown, not just said: counter (years, ages), bignum (percentages), gauge (pressure), clock
  (minutes), bars (comparisons).
- Proof moments use a doc card + highlight sweep + counter.
- "Kya karein" moments use the character performing each step and/or steps checklist.
- Myth moments use a tick that turns into a falling arrow (`draw shape: tick_fail`) or a stamp.
- The hook has 2–3 quick shots in the first 6 s; the opening scene comes back at the end (CTA) as a callback.
- Accent meaning: one accent for "good / normal", one for "danger / wrong", one for "cold / science"
  (the colours themselves change every video).

**Fresh (change every video):**
- Board colours and texture (lines / grid / paper / dots / none) and the light position
- All accent and text colours, glow colour, grade (warmth, tint, contrast, saturation, vignette, bloom)
- Font: anton, bebas or oswald
- Mix and order of transitions:
  - whip_left / whip_right / whip_up / whip_down: fast topic change
  - zoom_blur: going "into" something (body, detail)
  - zoom_out: pulling back
  - defocus: going from the outside world into a 3D render
  - flash: shock / reveal
  - slide_push: list or next step
  - fade: rarely, only for calm moments
  - cut: on the beat
  Use hard cuts for about 40% of changes. Never use the same transition 3 times in a row.
- Layer entrances: drop (props landing on a board), slide_*, toss, pop, grow, fade, with float/move/scale_to.
- Particles: dust (warm rooms), sparkle (reveals), bokeh (soft scenes), snow (cold), bubbles (cells, water),
  embers (heat).
- Music mood: curious, tense, warm, mysterious, upbeat, hopeful or dark, chosen by topic, possibly with a
  second mood for long videos. Music and SFX are synthesised new every render, and the SFX are triggered
  automatically by transitions, entrances and widgets.
- Sound is professional documentary style: no cartoon boings, no comedy pops.
