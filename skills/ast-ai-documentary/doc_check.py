#!/usr/bin/env python3
"""doc_check.py - checks a documentary.md made with the ast-ai-documentary skill.

Plain Python 3, nothing to install. Usage:  python doc_check.py documentary.md [--wpm 150]
Exit code 0 = PASS, 1 = FAIL.
"""
import re
import sys

STYLE_KEYS = ["documentary still", "documentary photograph", "natural history documentary"]
ASK_TARGETS = [("[COMMENT ASK]", 0.20, 0.40), ("[LIKE ASK]", 0.35, 0.60),
               ("[SHARE ASK]", 0.70, 0.97), ("[SUBSCRIBE]", 0.90, 1.01)]
DIGITS = re.compile(r"[0-9\u0966-\u096F]")
URL = re.compile(r"https?://\S+|www\.\S+")


def sections(text):
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+([A-Z ]+?)\s*$", line)
        if m:
            cur = m.group(1).strip()
            out[cur] = []
        elif cur:
            out[cur].append(line)
    return out


def header_num(text, key, default):
    m = re.search(r"^%s:\s*([0-9.]+)" % key, text, re.M)
    return float(m.group(1)) if m else default


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    path = argv[1]
    wpm = 150.0
    if "--wpm" in argv:
        wpm = float(argv[argv.index("--wpm") + 1])
    text = open(path, encoding="utf-8").read()
    sec = sections(text)
    fails, warns, oks = [], [], []
    minutes = header_num(text, "LENGTH", 0)
    clip = header_num(text, "CLIP", 8)
    english = bool(re.search(r"^LANGUAGE:\s*English", text, re.M | re.I))
    if english and "--wpm" not in argv:
        wpm = 140.0

    for name in ("RESEARCH", "SCRIPT", "SHOTS", "PROMPTS"):
        if name not in sec:
            fails.append("Missing section '## %s'." % name)
    if not minutes:
        fails.append("Missing 'LENGTH: <minutes>' line at the top.")

    # ---------- research ----------
    facts = [l for l in sec.get("RESEARCH", []) if re.match(r"^\s*\d+[.)]\s", l)]
    if len(facts) < 10:
        fails.append("RESEARCH has %d numbered facts; need 15-25 (at least 10)." % len(facts))
    no_src = [f for f in facts if "source" not in f.lower()]
    if no_src:
        fails.append("%d facts have no 'Source:' (first: %s)" % (len(no_src), no_src[0].strip()[:70]))
    unopened = [f for f in facts if URL.search(f) and "(opened)" not in f]
    if unopened:
        fails.append("%d facts give a link that is not marked '(opened)'. Never write a link you did not open."
                     % len(unopened))
    not_web = [f for f in facts if "(opened)" not in f]
    if facts and not_web:
        warns.append("%d of %d facts were not checked on the web ('(opened)'). Turn on web search and research them."
                     % (len(not_web), len(facts)))
    for key in ("CENTRAL QUESTION", "MYTH VS TRUTH", "CALLBACK", "COMPARISONS"):
        if not re.search(r"^%s:" % key, "\n".join(sec.get("RESEARCH", [])), re.M):
            warns.append("RESEARCH has no '%s:' line." % key)
    if facts and not no_src:
        oks.append("RESEARCH: %d facts, all with a source." % len(facts))

    # ---------- script ----------
    script_lines = [l for l in sec.get("SCRIPT", []) if l.strip() and not l.startswith("#")]
    words, tag_pos = [], {}
    for l in script_lines:
        for tag, _, _ in ASK_TARGETS:
            if tag in l and tag not in tag_pos:
                tag_pos[tag] = len(words)
        clean = re.sub(r"\[[A-Z ]+\]", " ", l)
        words += clean.split()
    n = len(words)
    if minutes:
        want = wpm * minutes
        lo, hi = want * 0.85, want * 1.15
        spoken = n / wpm
        msg = "SCRIPT: %d words = about %.1f min at %d words/min (target %.0f min, %d-%d words)." % (
            n, spoken, wpm, minutes, lo, hi)
        (oks if lo <= n <= hi else fails).append(msg)
    first50 = " ".join(words[:50])
    if DIGITS.search(first50):
        oks.append("Cold open: a date / time / number in the first 50 words.")
    else:
        fails.append("Cold open: no date, time or number in the first 50 words. Start on an exact moment.")
    if not re.search(r"asli sawaal|असली सवाल|real question", " ".join(words[:250]), re.I):
        warns.append("No flipped question ('Asli sawaal ye nahi ki ... asli sawaal ye hai ki ...') near the start.")
    for tag, a, b in ASK_TARGETS:
        if tag not in tag_pos:
            fails.append("SCRIPT has no %s line." % tag)
            continue
        share = tag_pos[tag] / max(n, 1)
        msg = "%s at %d%% of the script (aim %d-%d%%)." % (tag, share * 100, a * 100, min(b, 1) * 100)
        (oks if a <= share <= b else warns).append(msg)
    if not any(l.startswith("### Chapter") for l in sec.get("SCRIPT", [])):
        warns.append("No '### Chapter N: <name>' headings in SCRIPT (they split the story into parts).")

    # ---------- shots ----------
    rows = []
    for l in sec.get("SHOTS", []):
        cells = [c.strip() for c in l.strip().strip("|").split("|")]
        if len(cells) >= 5 and re.match(r"^\d+$", cells[0]):
            rows.append(cells)
    ai_ids = [r[0] for r in rows if r[3].lower().startswith("ai clip")]
    if minutes and rows:
        secs = n / wpm * 60 if n else minutes * 60   # the narration's real length decides the shot count
        want_rows = secs / clip
        msg = "SHOTS: %d rows for %d s of narration with %g s clips (about %d expected)." % (
            len(rows), secs, clip, want_rows)
        (oks if 0.75 * want_rows <= len(rows) <= 1.5 * want_rows else fails).append(msg)
        share = len(ai_ids) / len(rows)
        msg = "SHOTS: %d%% AI clips (aim 75-85%%)." % (share * 100)
        (oks if 0.65 <= share <= 0.9 else warns).append(msg)
    elif "SHOTS" in sec:
        fails.append("SHOTS: no table rows found ('| 1 | 0:00 | ... |').")
    texty = [r[0] for r in rows if len(r) > 5 and len(r[5].split()) > 4]
    if texty:
        warns.append("On-screen text longer than 4 words in shots %s." % ", ".join(texty[:8]))

    # ---------- cards ----------
    card_ids = set(re.findall(r"^\s*(\d+)\s*:\s*[a-z]+", "\n".join(sec.get("CARDS", [])), re.M))
    other = [r[0] for r in rows if not r[3].lower().startswith("ai clip")]
    no_card = [i for i in other if i not in card_ids]
    if other and no_card:
        warns.append("CARDS: no '## CARDS' line for non-AI shots %s (make_cards.py renders them)."
                     % ", ".join(no_card[:12]))
    elif other:
        oks.append("CARDS: all %d non-AI shots have a card line." % len(other))

    # ---------- prompts ----------
    blocks = {}
    cur = None
    for l in sec.get("PROMPTS", []):
        m = re.match(r"^###\s*Clip\s+(\d+)", l, re.I)
        if m:
            cur = m.group(1)
            blocks[cur] = {"START": "", "MOTION": ""}
        elif cur:
            m = re.match(r"^\s*(START|MOTION):\s*(.*)", l)
            if m:
                blocks[cur][m.group(1)] = m.group(2)
    missing = [i for i in ai_ids if i not in blocks or not blocks[i]["START"] or not blocks[i]["MOTION"]]
    if missing:
        fails.append("PROMPTS: AI clips without START + MOTION: %s" % ", ".join(missing[:12]))
    nostyle = [i for i, b in blocks.items() if b["START"] and not any(k in b["START"].lower() for k in STYLE_KEYS)]
    if nostyle:
        fails.append("PROMPTS: START without the style line in clips %s." % ", ".join(nostyle[:12]))
    texted = [i for i, b in blocks.items() if b["MOTION"] and "no text" not in b["MOTION"].lower()
              and not b["MOTION"].lower().startswith("editor")]
    if texted:
        warns.append("MOTION without 'no text' in clips %s." % ", ".join(texted[:12]))
    if ai_ids and not missing and not nostyle:
        oks.append("PROMPTS: all %d AI clips have START (with style line) + MOTION." % len(ai_ids))

    # ---------- start card ----------
    if re.search(r"^START CARD:\s*\S", text, re.M):
        oks.append("START CARD: AI-made scenes are disclosed.")
    else:
        fails.append("No 'START CARD:' line at the top (AI-made scenes must be disclosed in the first 2 s).")

    for o in oks:
        print("OK    " + o)
    for w in warns:
        print("WARN  " + w)
    for f in fails:
        print("FAIL  " + f)
    print("\nRESULT: %s (%d ok, %d warnings, %d fails)" % ("PASS" if not fails else "FAIL",
                                                            len(oks), len(warns), len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
