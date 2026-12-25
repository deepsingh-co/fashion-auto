# Image prompts → ONE copy-paste prompt for the Google Flow agent

After the script is approved, plan the shots and their **actions** first (`motion.md`). The actions decide
which images are needed: empty room plates, characters (with the furniture they sit on), pose A/B pairs,
hands that enter from the frame edge, foreground pieces, props.

Then give the user **ONE prompt in a single code block in chat** (not a file). They copy it and paste it into
the Google Flow agent, which makes all the images. Everything the agent needs must be inside that one block.

## What the code draws (never prompt for these)
Gradient explainer boards, textures, captions, flip counters, big numbers, clocks, gauges, bars, research-paper
cards, labels and pointer lines, ticks, arrows, question marks, crosses, highlighter sweeps, stamps,
checklists, focus rings, drips, particles (dust, bubbles, sparkle, snow, embers), light rays, glow, fog.

## Image types
- **BG plate**: a full scene in the video's ratio. Where a character acts, make the room **empty**: no person,
  and **without the chair, stool, bed edge or sofa the character will sit on** (that furniture is part of the
  character image). 3D medical renders, landscapes and close-ups with no acting are complete BGs.
  Keep the top ~25% calmer (captions go there). Give every plate real depth: a sharp middle, a softer far
  background (window, shelves, street) and one clear light source.
- **CHAR (green)**: the character on pure green #00FF00 (blue #0000FF if the subject is green).
  **Seated, lying or leaning = the furniture is inside the same image**: "boy sitting on a wooden chair, the
  whole chair, legs and feet visible, hips on the seat". Full body, nothing cut by the image border.
- **POSE B**: the same character in a second pose (pinching nose, covering mouth…), same camera, framing, size,
  same chair. Made as a NEW image with pose A as the reference image.
- **HAND (green)**: a hand that comes INTO the shot (someone else's hand pointing, giving, wagging). The arm
  must run **out of one edge of the image** (e.g. "forearm continues out of the right edge of the image").
  That cut side is placed outside the video frame, so the cut never shows. The character's OWN hands are never
  separate images: their hand moves are pose A → pose B.
- **FG (green)**: things in front of the character (front edge of a table, bed edge, a plant, a door frame).
  They sit above the character layer, so the character looks truly behind or at the table.
- **PROP (green)**: objects, organs, cells, viruses, phones, glasses, food.

## Indian look (always)
All places and people look **Indian**: Indian homes (green/yellow/cream painted walls, wooden doors and
windows with iron grills or jaali, ceiling fan, tube light, steel utensils and glasses, block-print bedsheets,
plastic chairs, gas stove), Indian streets (auto-rickshaw, small shops, gali), Indian schools, clinics and
hospitals, Indian faces, skin tones and clothes (T-shirt, shirt, kurta, salwar kameez, bangles, school uniform).
Never western houses, fireplaces, carpeted suburban rooms, western streets, or non-Indian faces.
No religious symbols, flags, political or brand items, and no visible writing anywhere (code adds all text).

## The prompt (fill this in and give it as ONE code block)

```
You are making all images for one video in Google Flow. Make EVERY image listed below: <N> images in total.

HOW TO WORK
1. PHASE 1: make all images marked "NO REF" first, together in one go.
2. PHASE 2: make the images marked "REF: <number>". For each one, start a NEW image generation and add
   the named earlier image(s) as reference / ingredient. NEVER use "Edit" on an existing image: an edit is
   stacked under the old image and gets lost. Every image must be its own separate new card in the grid.
3. Make them in number order. Each image is ONE separate image (no collages, no grids, no variations sheet).
4. When finished, count the cards: there must be exactly <N> separate images. If any is missing, make it.
   Then reply with the list "number - short description - done" for all <N>.

RULES FOR EVERY IMAGE
- Photorealistic, cinematic, high detail, natural skin, real materials. Shot like a high-end documentary.
- Sizes: BG images <9:16> vertical, highest resolution available, no black bars or borders.
  Green-screen images vertical or square, highest resolution available.
- Indian setting and Indian people only (Indian home, street, school, clinic; Indian faces and clothes).
  No western houses or streets. No religious symbols, flags, brands, and NO text, letters or numbers anywhere.
- Lighting: every image has ONE clear light direction, written in its line. Characters, hands and props
  are lit from that same direction as the background they go into, with soft realistic shadows on them.
- Green screen images: subject on a perfectly flat pure green #00FF00 background (blue #0000FF where written),
  even green, no shadow on the green, no floor, no green light on the subject, sharp clean edges.
  The subject is complete inside the image unless the line says an arm goes out of an image edge.
- Seated / lying characters: the chair, stool, bed or sofa is in the SAME image, fully visible, with the
  character's hips on the seat and feet on the ground line.
- Characters: use the character description exactly, same face, hair, clothes and body size in every image.
  Pose B images use the pose A image as reference: same camera angle, crop, size and position, only the pose changes.

CHARACTERS
CHAR_A: <age, build, hair, clothes with colours, Indian>
...

IMAGES
01 | BG | NO REF | light from <left window> | <prompt>
02 | CHAR_A green | NO REF | light from <left> | <prompt, seated on X which is in the image>
03 | CHAR_A pose B green | REF: 02 | light from <left> | <only the pose change>
04 | HAND green | NO REF | light from <left> | <hand + forearm; forearm continues out of the RIGHT edge>
05 | FG green | NO REF | light from <left> | <front edge of the wooden table, seen from the same camera height>
...
```

## Prompt writing
- Template per line: `[subject + exact pose/action], [setting or green rule], [camera: close-up / medium /
  over-the-shoulder / top-down / macro, camera height], [light source + direction + colour], [depth: sharp
  subject, softly blurred background], [palette words for THIS video], photorealistic, ultra-detailed, no text`
- Characters mostly from behind or 3/4 back, or only hands, unless the action needs the face.
- Same camera height and light direction for the plate and everything placed into it (write it in both lines).
- New palette and lighting per video, matched to the topic (cold = steel blue, food = warm amber,
  hospital = clean teal/white, body = deep reds). Don't reuse rooms or props from older videos.
- Count: short (1 min) ≈ 18–30 images; long (8 min) ≈ 90–150 (reuse plates with new crops and camera moves).

## Delivering
Give the code block in chat, then 2–3 lines: how many images, which are NO REF / REF, and say:
**"Ye poora prompt copy karke Google Flow agent ko de dein. Wo pehle bina reference wali images ek saath banayega, phir baaki reference laga kar nayi images (edit nahi). Saari images download karke voice-over ke saath yahan bhej dein, naam ki fikar mat karein, main khud pehchan lunga."**
