"""Loads and merges local skills/ folders with RePlace's curated 16-skill showcase blueprints."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from apps.api.config import SKILLS_DIR, get_github_repo_url, sanitize_slug

# Curated showcase metadata for all 16 core RePlace skills (8 preserved local + 8 blueprint slots)
# Strict Editorial Cream & Crimson palette — zero purple or neon gradients.
CURATED_SKILLS: List[Dict[str, Any]] = [
    # ── 8 Preserved Local Skills ──────────────────────────────────────────
    {
        "id": "ast-ai-documentary",
        "title": "AST AI Documentary",
        "subtitle": "3–20 Min Faceless History & Mystery Doc",
        "category": "Documentary",
        "tags": ["Documentary", "Faceless"],
        "format": "16:9",
        "duration": "3–20 min",
        "accent": "#DC2626",
        "surface": "#1F2937",
        "code": "01",
        "description": "High-retention faceless YouTube documentaries with exact-moment cold opens, flipped questions, counter backbones, maps, cards, and synced narration.",
        "reference_media": ["SKILL.md", "reference.md", "make_cards.py", "assemble.py", "chernobyl_demo.md"],
        "sample_topic": "Why the 1986 Chernobyl Control Room Went Silent",
        "workflow": [
            {"stage": "Topic Input", "detail": "Cold-open angle & verified fact check"},
            {"stage": "Reference Scenes", "detail": "AI clip prompts + map & number cards"},
            {"stage": "Voiceover & SFX", "detail": "Narration track + ambient tension bed"},
            {"stage": "1080p Render", "detail": "Assembled documentary via FFmpeg"},
        ],
    },
    {
        "id": "ast-cartoon-videos",
        "title": "AST Cartoon Videos",
        "subtitle": "One-Take 2D Cards in a 3D Painted Room",
        "category": "2D Animation",
        "tags": ["2D Animation", "3D & Voxel", "Shorts"],
        "format": "9:16",
        "duration": "30–90 sec",
        "accent": "#D97706",
        "surface": "#9A3412",
        "code": "02",
        "description": "Flat 2D card characters acting inside a painted 3D room with continuous one-take camera moves, word-timed captions, and crisp SFX cues.",
        "reference_media": ["SKILL.md", "LESSONS.md", "R36_v10_frames.jpg", "storyboard_example.jpg", "R36_v10_preview.mp4"],
        "sample_topic": "How a Tiny Idea Turned Into a Viral App Overnight",
        "workflow": [
            {"stage": "Topic Input", "detail": "One-take story hook + payoff object"},
            {"stage": "Reference Scenes", "detail": "3D room layout + character pose sheet"},
            {"stage": "Voiceover & SFX", "detail": "Word-level timestamps + action foley"},
            {"stage": "1080p Render", "detail": "Continuous 30fps vertical Short"},
        ],
    },
    {
        "id": "crime-doc-dossier-editor",
        "title": "Crime Doc Dossier",
        "subtitle": "Vintage Case-File True Mystery Edit",
        "category": "Documentary",
        "tags": ["Documentary", "Faceless", "Shorts"],
        "format": "9:16",
        "duration": "22–36 sec",
        "accent": "#991B1B",
        "surface": "#2A2118",
        "code": "03",
        "description": "Aged paper case-file edits with rotated red rubber stamps, typewriter evidence notes, taped clipping cards, and film-strip progress bars.",
        "reference_media": ["SKILL.md", "config.json", "preview.png"],
        "sample_topic": "The Vanished Flight Ledger of 1974",
        "workflow": [
            {"stage": "Topic Input", "detail": "Mystery premise & documented clues"},
            {"stage": "Reference Scenes", "detail": "Folder tab + stamped evidence pages"},
            {"stage": "Voiceover & SFX", "detail": "Typewriter clacks + tense underscore"},
            {"stage": "1080p Render", "detail": "1080×1920 archive dossier MP4"},
        ],
    },
    {
        "id": "crimson-editorial-reel",
        "title": "Crimson Editorial Reel",
        "subtitle": "RePlace Signature Cream & Red Explainer",
        "category": "Shorts",
        "tags": ["Shorts", "Faceless"],
        "format": "9:16",
        "duration": "18–30 sec",
        "accent": "#DC2626",
        "surface": "#18181B",
        "code": "04",
        "description": "Magazine-cover vertical motion cards in Editorial Cream, Charcoal Ink, Crimson, and Amber with alternating slow zoom and crisp shareable captions.",
        "reference_media": ["SKILL.md", "config.json", "preview.png"],
        "sample_topic": "Why Your Best Ideas Arrive in the Shower",
        "workflow": [
            {"stage": "Topic Input", "detail": "Curiosity-gap headline & 3 key points"},
            {"stage": "Reference Scenes", "detail": "Editorial Cream motion-card stack"},
            {"stage": "Voiceover & SFX", "detail": "Crisp narration + subtle page ticks"},
            {"stage": "1080p Render", "detail": "9:16 screenshot-worthy reel"},
        ],
    },
    {
        "id": "meanwhile-mayank",
        "title": "Meanwhile Mayank",
        "subtitle": "Hinglish Health & Science Myth-Buster",
        "category": "2D Animation",
        "tags": ["2D Animation", "Shorts", "Faceless"],
        "format": "9:16",
        "duration": "45–90 sec",
        "accent": "#0F766E",
        "surface": "#134E4A",
        "code": "05",
        "description": "Fast Hinglish science myth-busters featuring key-phrase captions, golden explainer boards, rigged character poses, flip counters, and fresh SFX.",
        "reference_media": ["SKILL.md", "image-prompts.md", "motion.md", "plan-format.md", "preview.png"],
        "sample_topic": "Khana Khaane Ke Baad Nahana Khatarnak Hai?",
        "workflow": [
            {"stage": "Topic Input", "detail": "Myth-buster angle & fact verification"},
            {"stage": "Reference Scenes", "detail": "Empty plates + pose B character art"},
            {"stage": "Voiceover & SFX", "detail": "Word-synced captions + whip foley"},
            {"stage": "1080p Render", "detail": "Full rigged MP4 with fresh BGM"},
        ],
    },
    {
        "id": "overthinking-whatif-reel",
        "title": "Overthinking What-If",
        "subtitle": "Cozy Lamp-Lit Thought-Bubble Story",
        "category": "2D Animation",
        "tags": ["2D Animation", "Shorts"],
        "format": "9:16",
        "duration": "20–32 sec",
        "accent": "#EA580C",
        "surface": "#22303F",
        "code": "06",
        "description": "Relatable 'Day X of Overthinking' Shorts inside a warm lamp-lit room with animated hoodie character reactions and a comforting grounding reframe.",
        "reference_media": ["SKILL.md", "config.json", "preview.png"],
        "sample_topic": "What If I Reply Too Fast to That Message?",
        "workflow": [
            {"stage": "Topic Input", "detail": "Day X relatable spiral + kind reframe"},
            {"stage": "Reference Scenes", "detail": "Lamp-lit room + expression swaps"},
            {"stage": "Voiceover & SFX", "detail": "Warm voice + soft night ambiance"},
            {"stage": "1080p Render", "detail": "Cozy 9:16 vertical Short"},
        ],
    },
    {
        "id": "paise-decode-skill-ast",
        "title": "Paisa Decode Reels",
        "subtitle": "3D Isometric Business & Money Breakdown",
        "category": "3D & Voxel",
        "tags": ["3D & Voxel", "Faceless", "Shorts"],
        "format": "9:16",
        "duration": "30–60 sec",
        "accent": "#D97706",
        "surface": "#1E293B",
        "code": "07",
        "description": "Decode-the-business money explainers with 3D isometric dioramas, ticking rupee HUD counters, green-vs-red VS boards, and ruled notebook cards.",
        "reference_media": ["SKILL.md", "STYLE_BIBLE.md", "storyboard_v3.jpg", "preview_v3.gif", "demo_30s_no_voice.mp4"],
        "sample_topic": "How Much Does a Highway Petrol Pump Really Earn?",
        "workflow": [
            {"stage": "Topic Input", "detail": "Paradox number hook + rupee math"},
            {"stage": "Reference Scenes", "detail": "Three.js iso diorama + VS boards"},
            {"stage": "Voiceover & SFX", "detail": "Coin ticks + 110bpm groove bed"},
            {"stage": "1080p Render", "detail": "Scored storyboard → final MP4"},
        ],
    },
    {
        "id": "unable-tech-dev-reel",
        "title": "Unable Tech Dev Reel",
        "subtitle": "9-Scene Neo-Brutalist Dev Tool Explainer",
        "category": "Dev Reels",
        "tags": ["Dev Reels", "Shorts", "Faceless"],
        "format": "9:16",
        "duration": "24–36 sec",
        "accent": "#2563EB",
        "surface": "#111113",
        "code": "08",
        "description": "Loud editorial dev-tool reels with thick ink outlines, hard offset shadows, terminal chrome, dot-grid canvas, and a strict 9-scene beat structure.",
        "reference_media": ["SKILL.md", "config.json", "preview.png"],
        "sample_topic": "Why Local-First AI Tools Beat Cloud Dashboards",
        "workflow": [
            {"stage": "Topic Input", "detail": "Pain hook + honest reality check"},
            {"stage": "Reference Scenes", "detail": "Terminal windows + yellow stickers"},
            {"stage": "Voiceover & SFX", "detail": "Punchy narration + UI click cues"},
            {"stage": "1080p Render", "detail": "9-scene neo-brutalist MP4"},
        ],
    },
    # ── 8 Additional Showcase Blueprint Slots (16-Skill Hub) ──────────────
    {
        "id": "water-2d-animation",
        "title": "Water 2D Animation",
        "subtitle": "Deep-Sea 2D Atmospheric Documentary",
        "category": "2D Animation",
        "tags": ["2D Animation", "Documentary", "Faceless"],
        "format": "16:9",
        "duration": "60–180 sec",
        "accent": "#0284C7",
        "surface": "#0C4A6E",
        "code": "09",
        "description": "Layered underwater 2D parallax documentary style with volumetric god rays, caustic ripples, drifting silt particles, and depth-meter overlays.",
        "reference_media": ["style-guide.md", "depth-layers.png", "caustic-shader.txt"],
        "sample_topic": "What Actually Happens 11,000 Meters Under the Ocean",
        "workflow": [
            {"stage": "Topic Input", "detail": "Depth progression & scientific facts"},
            {"stage": "Reference Scenes", "detail": "Foreground silhouette + sea floor"},
            {"stage": "Voiceover & SFX", "detail": "Submarine sonar + deep hydrophone"},
            {"stage": "1080p Render", "detail": "Layered 2D parallax MP4"},
        ],
    },
    {
        "id": "minecraft-voxel-lyric",
        "title": "Minecraft Voxel Lyric",
        "subtitle": "3D Voxel Mohalla Music & Lyric Reel",
        "category": "3D & Voxel",
        "tags": ["3D & Voxel", "Shorts"],
        "format": "9:16",
        "duration": "20–45 sec",
        "accent": "#16A34A",
        "surface": "#14532D",
        "code": "10",
        "description": "Blocky voxel neighborhood scenes bathed in golden-hour lanterns with beat-synced camera glides and bold lyric typography anchored in 3D space.",
        "reference_media": ["voxel-palette.json", "camera-path.md", "lyric-layout.png"],
        "sample_topic": "Late Evening Rain Over a Lantern-Lit Voxel Street",
        "workflow": [
            {"stage": "Topic Input", "detail": "Mood lyrics + beat-per-minute cue"},
            {"stage": "Reference Scenes", "detail": "Blocky mohalla props + warm sky"},
            {"stage": "Voiceover & SFX", "detail": "Beat-synced lyric pop + rain audio"},
            {"stage": "1080p Render", "detail": "60fps voxel music Short"},
        ],
    },
    {
        "id": "stitched-felt-story",
        "title": "Stitched Felt Story",
        "subtitle": "3D Crafted Felt Puppet Short Film",
        "category": "3D & Voxel",
        "tags": ["3D & Voxel", "2D Animation", "Shorts"],
        "format": "9:16",
        "duration": "30–60 sec",
        "accent": "#B45309",
        "surface": "#451A03",
        "code": "11",
        "description": "Tactile wool-felt miniature worlds with visible blanket stitching, soft macro depth of field, warm tabletop lighting, and gentle stop-motion cadence.",
        "reference_media": ["fabric-textures.md", "puppet-turnaround.png", "stopmo-timing.json"],
        "sample_topic": "The Little Felt Baker Who Forgot How to Measure",
        "workflow": [
            {"stage": "Topic Input", "detail": "Warm fable + handcrafted ending"},
            {"stage": "Reference Scenes", "detail": "Felt puppet rig + miniature table"},
            {"stage": "Voiceover & SFX", "detail": "Gentle storyteller + fabric foley"},
            {"stage": "1080p Render", "detail": "12fps stop-motion look at 30fps"},
        ],
    },
    {
        "id": "kaagaz-safety-thriller",
        "title": "Kaagaz Safety Thriller",
        "subtitle": "Real-Life Indian Safety Dilemma Reel",
        "category": "Documentary",
        "tags": ["Documentary", "Shorts", "Faceless"],
        "format": "9:16",
        "duration": "30–50 sec",
        "accent": "#DC2626",
        "surface": "#1C1917",
        "code": "12",
        "description": "High-stakes torn-paper thriller explainers for everyday cyber, scam, and road-safety dilemmas featuring bold red stamps and step-by-step survival moves.",
        "reference_media": ["paper-grain.png", "dilemma-script.md", "warning-stamps.json"],
        "sample_topic": "When a Fake Delivery OTP Call Asks for 4 Digits",
        "workflow": [
            {"stage": "Topic Input", "detail": "Real-life dilemma + safe action step"},
            {"stage": "Reference Scenes", "detail": "Torn paper cards + red alert tags"},
            {"stage": "Voiceover & SFX", "detail": "Crisp urgency + phone ring cues"},
            {"stage": "1080p Render", "detail": "High-retention awareness Short"},
        ],
    },
    {
        "id": "kinetic-paper-office",
        "title": "Kinetic Paper Office",
        "subtitle": "2.5D Office Character-Desk Diorama",
        "category": "2D Animation",
        "tags": ["2D Animation", "Dev Reels", "Shorts"],
        "format": "9:16",
        "duration": "25–45 sec",
        "accent": "#D97706",
        "surface": "#27272A",
        "code": "13",
        "description": "Cut-paper 2.5D office desk dioramas with popping sticky notes, sliding Slack cards, rotating swivel chairs, and snappy productivity storytelling.",
        "reference_media": ["desk-layers.json", "sticky-note-kit.png", "paper-motion.md"],
        "sample_topic": "Why One 30-Minute Meeting Destroys 3 Hours of Focus",
        "workflow": [
            {"stage": "Topic Input", "detail": "Relatable work pain + clean fix"},
            {"stage": "Reference Scenes", "detail": "Cut-paper desk + layered monitors"},
            {"stage": "Voiceover & SFX", "detail": "Paper slide + keyboard click SFX"},
            {"stage": "1080p Render", "detail": "Snappy 2.5D vertical explainer"},
        ],
    },
    {
        "id": "yt-unlocked-hybrid",
        "title": "YT Unlocked Hybrid",
        "subtitle": "Hybrid 2D Character + Live UI Explainer",
        "category": "Dev Reels",
        "tags": ["Dev Reels", "2D Animation", "Shorts"],
        "format": "9:16",
        "duration": "30–60 sec",
        "accent": "#DC2626",
        "surface": "#18181B",
        "code": "14",
        "description": "Pairs an expressive 2D corner presenter with animated browser screenshots, highlighted metrics, red arrow callouts, and rapid retention zooms.",
        "reference_media": ["host-poses.png", "ui-callout-kit.md", "retention-beats.json"],
        "sample_topic": "3 Thumbnail Mistakes Killing Your Click-Through Rate",
        "workflow": [
            {"stage": "Topic Input", "detail": "Creator metric problem + teardown"},
            {"stage": "Reference Scenes", "detail": "2D host cutout + UI highlight zoom"},
            {"stage": "Voiceover & SFX", "detail": "Fast commentary + pop/whoosh SFX"},
            {"stage": "1080p Render", "detail": "Hybrid creator-growth Short"},
        ],
    },
    {
        "id": "interactive-whiteboard",
        "title": "Interactive Whiteboard",
        "subtitle": "60s FigJam & Sketch AI Tutorial",
        "category": "Dev Reels",
        "tags": ["Dev Reels", "Faceless", "Shorts"],
        "format": "16:9",
        "duration": "45–90 sec",
        "accent": "#0F766E",
        "surface": "#1E293B",
        "code": "15",
        "description": "Crisp dot-grid whiteboard tutorials where hand-drawn boxes, connector arrows, and sticky cards appear live as each concept is explained.",
        "reference_media": ["whiteboard-grid.png", "diagram-rules.md", "stroke-timing.json"],
        "sample_topic": "How RAG Actually Connects Your PDFs to an LLM",
        "workflow": [
            {"stage": "Topic Input", "detail": "Concept breakdown in 4 nodes"},
            {"stage": "Reference Scenes", "detail": "Dot-grid canvas + live connectors"},
            {"stage": "Voiceover & SFX", "detail": "Marker draw ticks + calm voice"},
            {"stage": "1080p Render", "detail": "Clean 1080p tutorial export"},
        ],
    },
    {
        "id": "cream-gold-explainer",
        "title": "Cream & Gold Explainer",
        "subtitle": "16:9 Premium YouTube Course Visuals",
        "category": "Documentary",
        "tags": ["Documentary", "Faceless"],
        "format": "16:9",
        "duration": "5–15 min",
        "accent": "#B45309",
        "surface": "#18181B",
        "code": "16",
        "description": "Calm editorial 16:9 course explainer slides with warm cream parchment, antique gold dividers, bold serif chapter titles, and smooth chart reveals.",
        "reference_media": ["course-grid.md", "gold-tokens.json", "chapter-card.png"],
        "sample_topic": "Compounding Explained Visually in 5 Minutes",
        "workflow": [
            {"stage": "Topic Input", "detail": "Chapter outline & visual metaphors"},
            {"stage": "Reference Scenes", "detail": "Cream & gold slide deck + charts"},
            {"stage": "Voiceover & SFX", "detail": "Measured narration + soft chimes"},
            {"stage": "1080p Render", "detail": "Crisp 16:9 YouTube course MP4"},
        ],
    },
]

_CURATED_MAP: Dict[str, Dict[str, Any]] = {s["id"]: s for s in CURATED_SKILLS}


def _parse_frontmatter(md_text: str) -> Dict[str, str]:
    """Extract simple YAML frontmatter key/values from a SKILL.md string."""
    if not md_text.startswith("---"):
        return {}
    parts = md_text.split("---", 2)
    if len(parts) < 3:
        return {}
    meta: Dict[str, str] = {}
    current_key = ""
    for line in parts[1].splitlines():
        if re.match(r"^[a-zA-Z0-9_-]+:\s*", line):
            k, v = line.split(":", 1)
            current_key = k.strip()
            val = v.strip().strip('"').strip("'")
            if val in (">-", ">", "|", "|-"):
                meta[current_key] = ""
            else:
                meta[current_key] = val
        elif current_key and line.startswith((" ", "\t")):
            meta[current_key] = (meta[current_key] + " " + line.strip()).strip()
    return meta


def _find_preview_image(skill_dir: Path) -> Optional[str]:
    """Locate preview.png|jpg|jpeg|webp in a skill directory."""
    if not skill_dir.exists():
        return None
    for ext in ("png", "jpg", "jpeg", "webp"):
        candidate = skill_dir / f"preview.{ext}"
        if candidate.is_file():
            return f"/media/skills/{skill_dir.name}/{candidate.name}"
    docs_dir = skill_dir / "docs"
    if docs_dir.is_dir():
        for name in ("storyboard_v3.jpg", "storyboard_example.jpg", "R36_v10_poster.jpg", "R36_v10_frames.jpg"):
            candidate = docs_dir / name
            if candidate.is_file():
                return f"/media/skills/{skill_dir.name}/docs/{candidate.name}"
    return None


def _collect_reference_media(skill_dir: Path, fallback: List[str]) -> List[str]:
    """Collect a short curated list of reference files inside a local skill folder."""
    if not skill_dir.exists():
        return fallback
    interesting_exts = {".md", ".png", ".jpg", ".jpeg", ".gif", ".mp4", ".json", ".py"}
    found: List[str] = []
    # Prefer top-level files first
    for p in sorted(skill_dir.iterdir()):
        if p.is_file() and p.suffix.lower() in interesting_exts:
            found.append(p.name)
        if len(found) >= 6:
            return found
    for sub in ("docs", "references", "examples"):
        subdir = skill_dir / sub
        if subdir.is_dir():
            for p in sorted(subdir.rglob("*")):
                if p.is_file() and p.suffix.lower() in interesting_exts:
                    found.append(f"{sub}/{p.name}")
                if len(found) >= 8:
                    return found
    return found or fallback


def _build_prompts(skill: Dict[str, Any], repo_url: str) -> Dict[str, str]:
    skill_id = skill["id"]
    title = skill["title"]
    skill_url = f"{repo_url}/tree/main/skills/{skill_id}"
    refs = ", ".join(skill.get("reference_media", [])[:6])
    fmt = skill.get("format", "9:16")
    dur = skill.get("duration", "30–60 sec")
    excerpt = (skill.get("markdown_excerpt") or skill.get("description") or "").strip()
    if len(excerpt) > 1400:
        excerpt = excerpt[:1400].rsplit(" ", 1)[0] + "..."

    prompt_1 = (
        f"Load the RePlace creator video skill: **{title}** (`{skill_id}`).\n"
        f"Source Skill Folder: {skill_url}\n"
        f"Format: {fmt} | Target Duration: {dur}\n"
        f"Brand Tagline (include subtly on end card): \"Everything can be replaced, but not RePlace.\"\n\n"
        f"### Master Skill Rules\n"
        f"{excerpt}\n\n"
        f"### Instructions\n"
        f"Confirm you have loaded all visual grammar, pacing, caption, and audio rules above. "
        f"Reply with: \"RePlace skill '{title}' loaded — send your video topic (Prompt 2).\""
    )

    sample = skill.get("sample_topic") or "Your topic here"
    prompt_2_template = (
        f"Using the loaded **{title}** (`{skill_id}`) RePlace skill, create a complete production pack for:\n\n"
        f"**VIDEO TOPIC:** {{{{TOPIC}}}}\n"
        f"**FORMAT:** {fmt} | **DURATION:** {dur}\n"
        f"**REFERENCE MEDIA PACK:** {refs or 'SKILL.md'}\n"
        f"**SKILL LINK:** {skill_url}\n\n"
        f"Deliver in order:\n"
        f"1. High-retention opening hook (first 3 seconds) + full speakable voiceover script.\n"
        f"2. Scene-by-scene storyboard table (Shot #, Timing, On-Screen Visual, Camera Move, SFX Cue).\n"
        f"3. Exact image/video generation prompts for every visual plate and reference layer.\n"
        f"4. Caption & subtitle lines (safe-margin friendly, zero emojis, zero invented stats).\n"
        f"5. Final render checklist ending with: \"Everything can be replaced, but not RePlace.\""
    )

    return {
        "prompt_1": prompt_1,
        "prompt_2_template": prompt_2_template,
        "sample_topic": sample,
    }


def list_all_skills() -> List[Dict[str, Any]]:
    """Return the 16 curated skills merged with every folder discovered in local skills/."""
    repo_url = get_github_repo_url()
    results: List[Dict[str, Any]] = []
    seen_ids = set()

    # 1. Start with the 16 curated showcase skills in guaranteed order
    for base in CURATED_SKILLS:
        skill_id = base["id"]
        seen_ids.add(skill_id)
        skill_dir = SKILLS_DIR / skill_id
        is_local = skill_dir.is_dir()
        skill_md_path = skill_dir / "SKILL.md"
        md_text = ""
        frontmatter: Dict[str, str] = {}
        if skill_md_path.is_file():
            try:
                md_text = skill_md_path.read_text(encoding="utf-8", errors="replace")
                frontmatter = _parse_frontmatter(md_text)
            except Exception:
                md_text = ""

        # Extract concise body excerpt after frontmatter
        body = md_text
        if md_text.startswith("---"):
            parts = md_text.split("---", 2)
            if len(parts) >= 3:
                body = parts[2].strip()

        item: Dict[str, Any] = {
            **base,
            "installed_locally": is_local,
            "has_skill_md": skill_md_path.is_file(),
            "source": "local" if is_local else "blueprint",
            "preview_url": _find_preview_image(skill_dir),
            "reference_media": _collect_reference_media(skill_dir, base.get("reference_media", [])),
            "github_url": f"{repo_url}/tree/main/skills/{skill_id}",
            "markdown_excerpt": body[:1600] if body else base["description"],
            "description": base["description"] or frontmatter.get("description", ""),
        }
        item.update(_build_prompts(item, repo_url))
        results.append(item)

    # 2. Append any extra community skills imported into local skills/
    if SKILLS_DIR.is_dir():
        idx = len(results) + 1
        for entry in sorted(SKILLS_DIR.iterdir()):
            if not entry.is_dir():
                continue
            raw_name = entry.name
            if raw_name in seen_ids or raw_name.startswith("."):
                continue
            try:
                safe_id = sanitize_slug(raw_name)
            except Exception:
                continue
            seen_ids.add(safe_id)
            skill_md_path = entry / "SKILL.md"
            md_text = ""
            frontmatter = {}
            if skill_md_path.is_file():
                try:
                    md_text = skill_md_path.read_text(encoding="utf-8", errors="replace")
                    frontmatter = _parse_frontmatter(md_text)
                except Exception:
                    md_text = ""
            body = md_text.split("---", 2)[2].strip() if md_text.startswith("---") and len(md_text.split("---", 2)) >= 3 else md_text
            title = frontmatter.get("name") or safe_id.replace("-", " ").replace("_", " ").title()
            desc = frontmatter.get("description") or (body.splitlines()[0][:180] if body else "Imported community skill saved in your local RePlace skills/ folder.")
            item = {
                "id": safe_id,
                "title": title,
                "subtitle": "Imported Community Skill",
                "category": "Imported",
                "tags": ["Imported"],
                "format": "9:16",
                "duration": "Custom",
                "accent": "#DC2626",
                "surface": "#18181B",
                "code": f"{idx:02d}",
                "description": desc,
                "reference_media": _collect_reference_media(entry, ["SKILL.md"]),
                "sample_topic": f"Create a guide using {title}",
                "workflow": [
                    {"stage": "Topic Input", "detail": "Enter your target topic or brief"},
                    {"stage": "Reference Scenes", "detail": "Applies imported SKILL.md rules"},
                    {"stage": "Voiceover & SFX", "detail": "Optional narration & pacing cues"},
                    {"stage": "1080p Render", "detail": "Prompt pack or Studio export"},
                ],
                "installed_locally": True,
                "has_skill_md": skill_md_path.is_file(),
                "source": "imported",
                "preview_url": _find_preview_image(entry),
                "github_url": f"{repo_url}/tree/main/skills/{safe_id}",
                "markdown_excerpt": body[:1600] if body else desc,
            }
            item.update(_build_prompts(item, repo_url))
            results.append(item)
            idx += 1

    return results


def count_local_skill_folders() -> int:
    """Count real directories inside local skills/."""
    if not SKILLS_DIR.is_dir():
        return 0
    return sum(1 for p in SKILLS_DIR.iterdir() if p.is_dir() and not p.name.startswith("."))


def import_community_skill(slug: str, name: str, markdown: str, repo: str = "") -> Dict[str, Any]:
    """Safely write an imported SKILL.md into skills/<safe-slug>/SKILL.md."""
    safe_slug = sanitize_slug(re.sub(r"[^a-zA-Z0-9._-]+", "-", (slug or "").strip()).strip("-"))
    if len(safe_slug) > 80:
        safe_slug = safe_slug[:80].strip("-")
    target_dir = (SKILLS_DIR / safe_slug).resolve()
    try:
        target_dir.relative_to(SKILLS_DIR.resolve())
    except ValueError as exc:
        raise ValueError("Invalid skill target directory.") from exc

    target_dir.mkdir(parents=True, exist_ok=True)
    clean_md = (markdown or "").strip()
    if not clean_md:
        clean_name = (name or safe_slug).strip()
        source_note = f"\nSource: {repo.strip()}\n" if repo and repo.strip().startswith("https://") else "\n"
        clean_md = (
            f"---\nname: {safe_slug}\ndescription: Imported skill {clean_name}\n---\n\n"
            f"# {clean_name}\n{source_note}\nImported from RePlace Explore 42K+ Skills.\n"
        )
    elif repo and repo.strip().startswith("https://") and "source:" not in clean_md.lower():
        clean_md = f"{clean_md}\n\n---\nImported via RePlace from: {repo.strip()}\n"

    skill_file = target_dir / "SKILL.md"
    skill_file.write_text(clean_md, encoding="utf-8")

    meta_file = target_dir / "replace_meta.json"
    meta_file.write_text(
        json.dumps(
            {
                "slug": safe_slug,
                "name": (name or safe_slug).strip(),
                "source_repo": repo.strip() if repo and repo.strip().startswith("https://") else "",
                "imported_via": "replace-explore",
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    return {
        "ok": True,
        "slug": safe_slug,
        "path": f"skills/{safe_slug}/SKILL.md",
        "message": f"Saved '{name or safe_slug}' to skills/{safe_slug}/SKILL.md",
    }
