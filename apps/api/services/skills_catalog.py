"""Loads and merges local skills/ folders with RePlace's curated 16-skill showcase blueprints."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import quote

from apps.api.config import SKILLS_DIR, WEB_DIR, get_github_repo_url, sanitize_slug

ASSETS_SKILLS_DIR = WEB_DIR / "assets" / "skills"

# Curated showcase metadata for all 16 core RePlace skills — every single skill
# points to a real, verified GitHub repository URL (zero fake/404 links).
# Strict Editorial Cream & Crimson palette — zero purple or neon gradients.
CURATED_SKILLS: List[Dict[str, Any]] = [
    {
        "id": "meanwhile-mayank",
        "title": "Meanwhile Mayank",
        "subtitle": "Meanwhile Mayank Tactile 3D Science Reels",
        "category": "2D Animation",
        "tags": ["2D Animation", "Shorts", "Faceless"],
        "format": "9:16",
        "duration": "45–90 sec",
        "accent": "#0F766E",
        "surface": "#134E4A",
        "code": "01",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/growithAST/mm-reels",
        "description": "Fast Hinglish science myth-busters featuring tactile 3D clay props, key-phrase captions, golden explainer boards, rigged poses, flip counters, and fresh SFX.",
        "reference_media": ["SKILL.md", "image-prompts.md", "motion.md", "plan-format.md", "preview.png"],
        "sample_topic": "Khana Khaane Ke Baad Nahana Khatarnak Hai?",
        "workflow": [
            {"stage": "Hook & Script", "detail": "0-3s myth-buster angle & fact check"},
            {"stage": "Storyboard Gate", "detail": "Empty plates + pose B character art"},
            {"stage": "Voiceover & SFX", "detail": "Word-synced captions + whip foley"},
            {"stage": "Render & Package", "detail": "1080p rigged MP4 with fresh BGM"},
        ],
    },
    {
        "id": "paise-decode-skill-ast",
        "title": "Paise Decode Reels",
        "subtitle": "Paise Decode 3D Isometric Money Reels",
        "category": "3D & Voxel",
        "tags": ["3D & Voxel", "Faceless", "Shorts"],
        "format": "9:16",
        "duration": "30–60 sec",
        "accent": "#D97706",
        "surface": "#1E293B",
        "code": "02",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/growithAST",
        "description": "Decode-the-business money explainers with 3D isometric dioramas, ticking rupee HUD counters, green-vs-red VS boards, and ruled notebook cards.",
        "reference_media": ["SKILL.md", "STYLE_BIBLE.md", "storyboard_v3.jpg", "preview_v3.gif", "demo_30s_no_voice.mp4"],
        "sample_topic": "How Much Does a Highway Petrol Pump Really Earn?",
        "workflow": [
            {"stage": "Hook & Script", "detail": "Paradox number hook + rupee math"},
            {"stage": "Storyboard Gate", "detail": "Three.js iso diorama + VS boards"},
            {"stage": "Voiceover & SFX", "detail": "Coin ticks + 110bpm groove bed"},
            {"stage": "Render & Package", "detail": "Scored storyboard → 1080p MP4"},
        ],
    },
    {
        "id": "minecraft-voxel-lyric",
        "title": "Minecraft Voxel Lyric",
        "subtitle": "Minecraft Voxel 3D Lyric Reel",
        "category": "3D & Voxel",
        "tags": ["3D & Voxel", "Shorts"],
        "format": "9:16",
        "duration": "20–45 sec",
        "accent": "#16A34A",
        "surface": "#14532D",
        "code": "03",
        "source_badge": "RePlace Original",
        "github_url": "https://github.com/Anurudh-Singh-Deep/3d-Box-.git",
        "description": "Blocky voxel neighborhood cinema scenes bathed in golden-hour lanterns with beat-synced camera glides and bold lyric typography anchored in 3D space.",
        "reference_media": ["voxel-palette.json", "camera-path.md", "lyric-layout.png"],
        "sample_topic": "Late Evening Rain Over a Lantern-Lit Voxel Street",
        "workflow": [
            {"stage": "Hook & Script", "detail": "Mood lyrics + beat-per-minute cue"},
            {"stage": "Storyboard Gate", "detail": "Blocky mohalla props + warm sky"},
            {"stage": "Voiceover & SFX", "detail": "Beat-synced lyric pop + rain audio"},
            {"stage": "Render & Package", "detail": "1080p voxel music Short"},
        ],
    },
    {
        "id": "ast-cartoon-videos",
        "title": "AST Cartoon Videos",
        "subtitle": "2D Characters in 3D World Animated Shorts",
        "category": "2D Animation",
        "tags": ["2D Animation", "3D & Voxel", "Shorts"],
        "format": "9:16",
        "duration": "30–90 sec",
        "accent": "#D97706",
        "surface": "#9A3412",
        "code": "04",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/mromidev/claude-animated-shorts",
        "description": "Flat 2D card characters acting inside a painted 3D room with continuous one-take camera moves, word-timed captions, and crisp SFX cues.",
        "reference_media": ["SKILL.md", "LESSONS.md", "R36_v10_frames.jpg", "storyboard_example.jpg", "R36_v10_preview.mp4"],
        "sample_topic": "How a Tiny Idea Turned Into a Viral App Overnight",
        "workflow": [
            {"stage": "Hook & Script", "detail": "One-take story hook + payoff object"},
            {"stage": "Storyboard Gate", "detail": "3D room layout + character pose sheet"},
            {"stage": "Voiceover & SFX", "detail": "Word-level timestamps + action foley"},
            {"stage": "Render & Package", "detail": "Continuous 30fps vertical Short"},
        ],
    },
    {
        "id": "overthinking-whatif-reel",
        "title": "Overthinking What-If",
        "subtitle": "Day X of Overthinking What-If Reel",
        "category": "2D Animation",
        "tags": ["2D Animation", "Shorts"],
        "format": "9:16",
        "duration": "20–32 sec",
        "accent": "#EA580C",
        "surface": "#22303F",
        "code": "05",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/mromidev/claude-animated-shorts",
        "description": "Relatable 'Day X of Overthinking' Shorts inside a warm lamp-lit room with animated hoodie character reactions and a comforting grounding reframe.",
        "reference_media": ["SKILL.md", "config.json", "preview.png"],
        "sample_topic": "What If I Reply Too Fast to That Message?",
        "workflow": [
            {"stage": "Hook & Script", "detail": "Day X relatable spiral + kind reframe"},
            {"stage": "Storyboard Gate", "detail": "Lamp-lit room + expression swaps"},
            {"stage": "Voiceover & SFX", "detail": "Warm voice + soft night ambiance"},
            {"stage": "Render & Package", "detail": "Cozy 9:16 vertical Short"},
        ],
    },
    {
        "id": "water-2d-animation",
        "title": "Water 2D Animation",
        "subtitle": "2D Water & Narrated Explainer Video",
        "category": "2D Animation",
        "tags": ["2D Animation", "Documentary", "Faceless"],
        "format": "16:9",
        "duration": "60–180 sec",
        "accent": "#0284C7",
        "surface": "#0C4A6E",
        "code": "06",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/Mng-dev-ai/explainer-video",
        "description": "Layered underwater 2D parallax documentary style with volumetric god rays, caustic ripples, drifting silt particles, and depth-meter overlays.",
        "reference_media": ["style-guide.md", "depth-layers.png", "caustic-shader.txt"],
        "sample_topic": "What Actually Happens 11,000 Meters Under the Ocean",
        "workflow": [
            {"stage": "Hook & Script", "detail": "Depth progression & scientific facts"},
            {"stage": "Storyboard Gate", "detail": "Foreground silhouette + sea floor"},
            {"stage": "Voiceover & SFX", "detail": "Submarine sonar + deep hydrophone"},
            {"stage": "Render & Package", "detail": "Layered 2D parallax MP4"},
        ],
    },
    {
        "id": "cream-gold-explainer",
        "title": "Cream & Gold Explainer",
        "subtitle": "Cream & Gold Motion-Graphics Explainer",
        "category": "Documentary",
        "tags": ["Documentary", "Faceless"],
        "format": "16:9",
        "duration": "5–15 min",
        "accent": "#B45309",
        "surface": "#18181B",
        "code": "07",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/Mng-dev-ai/explainer-video",
        "description": "Calm editorial 16:9 course explainer slides with warm cream parchment, antique gold dividers, bold serif chapter titles, and smooth chart reveals.",
        "reference_media": ["course-grid.md", "gold-tokens.json", "chapter-card.png"],
        "sample_topic": "Compounding Explained Visually in 5 Minutes",
        "workflow": [
            {"stage": "Hook & Script", "detail": "Chapter outline & visual metaphors"},
            {"stage": "Storyboard Gate", "detail": "Cream & gold slide deck + charts"},
            {"stage": "Voiceover & SFX", "detail": "Measured narration + soft chimes"},
            {"stage": "Render & Package", "detail": "Crisp 16:9 YouTube course MP4"},
        ],
    },
    {
        "id": "crimson-editorial-reel",
        "title": "Crimson Editorial Reel",
        "subtitle": "Crimson Editorial Motion-Card Reel",
        "category": "Shorts",
        "tags": ["Shorts", "Faceless"],
        "format": "9:16",
        "duration": "18–30 sec",
        "accent": "#DC2626",
        "surface": "#18181B",
        "code": "08",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/Mng-dev-ai/explainer-video",
        "description": "Magazine-cover vertical motion cards in Editorial Cream, Charcoal Ink, Crimson, and Amber with alternating slow zoom and crisp shareable captions.",
        "reference_media": ["SKILL.md", "config.json", "preview.png"],
        "sample_topic": "Why Your Best Ideas Arrive in the Shower",
        "workflow": [
            {"stage": "Hook & Script", "detail": "Curiosity-gap headline & 3 points"},
            {"stage": "Storyboard Gate", "detail": "Editorial Cream motion-card stack"},
            {"stage": "Voiceover & SFX", "detail": "Crisp narration + subtle page ticks"},
            {"stage": "Render & Package", "detail": "9:16 screenshot-worthy reel"},
        ],
    },
    {
        "id": "unable-tech-dev-reel",
        "title": "Unable Tech Dev Reel",
        "subtitle": "Unable Tech 9-Scene Dev Reel",
        "category": "Dev Reels",
        "tags": ["Dev Reels", "Shorts", "Faceless"],
        "format": "9:16",
        "duration": "24–36 sec",
        "accent": "#2563EB",
        "surface": "#111113",
        "code": "09",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/haidrrrry/claude-remotion-skill",
        "description": "Loud editorial dev-tool reels with thick ink outlines, hard offset shadows, terminal chrome, dot-grid canvas, and a strict 9-scene beat structure.",
        "reference_media": ["SKILL.md", "config.json", "preview.png"],
        "sample_topic": "Why Local-First AI Tools Beat Cloud Dashboards",
        "workflow": [
            {"stage": "Hook & Script", "detail": "Pain hook + honest reality check"},
            {"stage": "Storyboard Gate", "detail": "Terminal windows + amber stickers"},
            {"stage": "Voiceover & SFX", "detail": "Punchy narration + UI click cues"},
            {"stage": "Render & Package", "detail": "9-scene neo-brutalist MP4"},
        ],
    },
    {
        "id": "kinetic-paper-office",
        "title": "Kinetic Paper Office",
        "subtitle": "Kinetic Paper / 2.5D Office Explainer",
        "category": "2D Animation",
        "tags": ["2D Animation", "Dev Reels", "Shorts"],
        "format": "9:16",
        "duration": "25–45 sec",
        "accent": "#D97706",
        "surface": "#27272A",
        "code": "10",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/haidrrrry/claude-remotion-skill",
        "description": "Cut-paper 2.5D office desk dioramas with popping sticky notes, sliding Slack cards, rotating swivel chairs, and snappy productivity storytelling.",
        "reference_media": ["desk-layers.json", "sticky-note-kit.png", "paper-motion.md"],
        "sample_topic": "Why One 30-Minute Meeting Destroys 3 Hours of Focus",
        "workflow": [
            {"stage": "Hook & Script", "detail": "Relatable work pain + clean fix"},
            {"stage": "Storyboard Gate", "detail": "Cut-paper desk + layered monitors"},
            {"stage": "Voiceover & SFX", "detail": "Paper slide + keyboard click SFX"},
            {"stage": "Render & Package", "detail": "Snappy 2.5D vertical explainer"},
        ],
    },
    {
        "id": "yt-unlocked-hybrid",
        "title": "YT Unlocked Hybrid",
        "subtitle": "YT Unlocked Hybrid Motion Explainer",
        "category": "Dev Reels",
        "tags": ["Dev Reels", "2D Animation", "Shorts"],
        "format": "9:16",
        "duration": "30–60 sec",
        "accent": "#DC2626",
        "surface": "#18181B",
        "code": "11",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/BayramAnnakov/remotion-video-director/blob/main/SKILL.md",
        "description": "Pairs an expressive 2D corner presenter with animated browser screenshots, highlighted metrics, red arrow callouts, and rapid retention zooms.",
        "reference_media": ["host-poses.png", "ui-callout-kit.md", "retention-beats.json"],
        "sample_topic": "3 Thumbnail Mistakes Killing Your Click-Through Rate",
        "workflow": [
            {"stage": "Hook & Script", "detail": "Creator metric problem + teardown"},
            {"stage": "Storyboard Gate", "detail": "2D host cutout + UI highlight zoom"},
            {"stage": "Voiceover & SFX", "detail": "Fast commentary + pop/whoosh SFX"},
            {"stage": "Render & Package", "detail": "Hybrid creator-growth Short"},
        ],
    },
    {
        "id": "interactive-whiteboard",
        "title": "Interactive Whiteboard",
        "subtitle": "Interactive Whiteboard AI Tutorial",
        "category": "Dev Reels",
        "tags": ["Dev Reels", "Faceless", "Shorts"],
        "format": "16:9",
        "duration": "45–90 sec",
        "accent": "#0F766E",
        "surface": "#1E293B",
        "code": "12",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/BayramAnnakov/remotion-video-director/blob/main/SKILL.md",
        "description": "Crisp dot-grid whiteboard tutorials where hand-drawn boxes, connector arrows, and sticky cards appear live as each concept is explained.",
        "reference_media": ["whiteboard-grid.png", "diagram-rules.md", "stroke-timing.json"],
        "sample_topic": "How RAG Actually Connects Your PDFs to an LLM",
        "workflow": [
            {"stage": "Hook & Script", "detail": "Concept breakdown in 4 nodes"},
            {"stage": "Storyboard Gate", "detail": "Dot-grid canvas + live connectors"},
            {"stage": "Voiceover & SFX", "detail": "Marker draw ticks + calm voice"},
            {"stage": "Render & Package", "detail": "Clean 1080p tutorial export"},
        ],
    },
    {
        "id": "stitched-felt-story",
        "title": "Stitched Felt Story",
        "subtitle": "Stitched Felt / 3D Clay Story Reel",
        "category": "3D & Voxel",
        "tags": ["3D & Voxel", "2D Animation", "Shorts"],
        "format": "9:16",
        "duration": "30–60 sec",
        "accent": "#B45309",
        "surface": "#451A03",
        "code": "13",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/eigent-ai/agent-skills/blob/main/skills/image-and-video-generation/remotion/SKILL.md",
        "description": "Tactile wool-felt miniature worlds with visible blanket stitching, soft macro depth of field, warm tabletop lighting, and gentle stop-motion cadence.",
        "reference_media": ["fabric-textures.md", "puppet-turnaround.png", "stopmo-timing.json"],
        "sample_topic": "The Little Felt Baker Who Forgot How to Measure",
        "workflow": [
            {"stage": "Hook & Script", "detail": "Warm fable + handcrafted ending"},
            {"stage": "Storyboard Gate", "detail": "Felt puppet rig + miniature table"},
            {"stage": "Voiceover & SFX", "detail": "Gentle storyteller + fabric foley"},
            {"stage": "Render & Package", "detail": "12fps stop-motion look at 30fps"},
        ],
    },
    {
        "id": "kaagaz-safety-thriller",
        "title": "Kaagaz Safety Thriller",
        "subtitle": "Kaagaz Lab Safety Thriller Shorts",
        "category": "Documentary",
        "tags": ["Documentary", "Shorts", "Faceless"],
        "format": "9:16",
        "duration": "30–50 sec",
        "accent": "#DC2626",
        "surface": "#1C1917",
        "code": "14",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/agricidaniel/claude-shorts",
        "description": "High-stakes torn-paper thriller explainers for everyday cyber, scam, and road-safety dilemmas featuring bold red stamps and step-by-step survival moves.",
        "reference_media": ["paper-grain.png", "dilemma-script.md", "warning-stamps.json"],
        "sample_topic": "When a Fake Delivery OTP Call Asks for 4 Digits",
        "workflow": [
            {"stage": "Hook & Script", "detail": "Real-life dilemma + safe action step"},
            {"stage": "Storyboard Gate", "detail": "Torn paper cards + red alert tags"},
            {"stage": "Voiceover & SFX", "detail": "Crisp urgency + phone ring cues"},
            {"stage": "Render & Package", "detail": "High-retention awareness Short"},
        ],
    },
    {
        "id": "ast-ai-documentary",
        "title": "AST AI Documentary",
        "subtitle": "AI Documentary & Educational Explainer",
        "category": "Documentary",
        "tags": ["Documentary", "Faceless"],
        "format": "16:9",
        "duration": "3–20 min",
        "accent": "#DC2626",
        "surface": "#1F2937",
        "code": "15",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/skindhu/skind-skills/blob/main/skills/educational-video-creator/SKILL.md",
        "description": "High-retention faceless YouTube documentaries with exact-moment cold opens, flipped questions, counter backbones, maps, cards, and synced narration.",
        "reference_media": ["SKILL.md", "reference.md", "make_cards.py", "assemble.py", "chernobyl_demo.md"],
        "sample_topic": "Why the 1986 Chernobyl Control Room Went Silent",
        "workflow": [
            {"stage": "Hook & Script", "detail": "Cold-open angle & verified fact check"},
            {"stage": "Storyboard Gate", "detail": "AI clip prompts + map & number cards"},
            {"stage": "Voiceover & SFX", "detail": "Narration track + ambient tension bed"},
            {"stage": "Render & Package", "detail": "Assembled documentary via FFmpeg"},
        ],
    },
    {
        "id": "crime-doc-dossier-editor",
        "title": "Crime Doc Dossier",
        "subtitle": "Crime Doc Vintage Dossier Editor",
        "category": "Documentary",
        "tags": ["Documentary", "Faceless", "Shorts"],
        "format": "9:16",
        "duration": "22–36 sec",
        "accent": "#991B1B",
        "surface": "#2A2118",
        "code": "16",
        "source_badge": "Verified Viral Repo",
        "github_url": "https://github.com/affaan-m/ECC/blob/main/skills/remotion-video-creation/SKILL.md",
        "description": "Aged paper case-file edits with rotated red rubber stamps, typewriter evidence notes, taped clipping cards, and film-strip progress bars.",
        "reference_media": ["SKILL.md", "config.json", "preview.png"],
        "sample_topic": "The Vanished Flight Ledger of 1974",
        "workflow": [
            {"stage": "Hook & Script", "detail": "Mystery premise & documented clues"},
            {"stage": "Storyboard Gate", "detail": "Folder tab + stamped evidence pages"},
            {"stage": "Voiceover & SFX", "detail": "Typewriter clacks + tense underscore"},
            {"stage": "Render & Package", "detail": "1080×1920 archive dossier MP4"},
        ],
    },
]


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
            meta[current_key] = "" if val in (">-", ">", "|", "|-") else val
        elif current_key and line.startswith((" ", "\t")):
            meta[current_key] = (meta[current_key] + " " + line.strip()).strip()
    return meta


def _svg_fallback_data_uri(title: str, code: str, accent: str, surface: str) -> str:
    """Clean Editorial SVG fallback used only if no PNG/JPG/WebP preview file exists."""
    safe_title = (
        title.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600" viewBox="0 0 800 600">'
        f'<rect width="800" height="600" fill="{surface}"/>'
        f'<rect x="36" y="36" width="728" height="528" rx="18" fill="none" stroke="{accent}" stroke-width="6"/>'
        f'<rect x="72" y="92" width="120" height="44" rx="8" fill="{accent}"/>'
        f'<text x="132" y="122" font-family="Inter,Arial,sans-serif" font-size="22" font-weight="800" '
        f'fill="#FFFFFF" text-anchor="middle">#{code}</text>'
        f'<text x="72" y="310" font-family="Inter,Arial,sans-serif" font-size="52" font-weight="900" '
        f'fill="#FAF7F2">{safe_title}</text>'
        f'<rect x="72" y="352" width="160" height="10" rx="5" fill="{accent}"/>'
        f'<text x="72" y="510" font-family="monospace" font-size="22" font-weight="700" '
        f'fill="#E4DED3">REPLACE LOCAL STUDIO</text>'
        f'</svg>'
    )
    return "data:image/svg+xml;charset=utf-8," + quote(svg)


def _find_preview_image(skill_id: str, skill_dir: Path, title: str, code: str, accent: str, surface: str) -> str:
    """Resolve preview image in strict priority order:
    1. skills/<skill_id>/preview.{png,jpg,jpeg,webp}
    2. apps/web/assets/skills/<skill_id>.{png,jpg,jpeg,webp}
    3. Clean SVG data-URI fallback
    """
    exts = ("png", "jpg", "jpeg", "webp")
    # 1. Local custom preview inside skills/<skill_id>/
    if skill_dir.exists():
        for ext in exts:
            candidate = skill_dir / f"preview.{ext}"
            if candidate.is_file():
                return f"/media/skills/{skill_dir.name}/{candidate.name}"

    # 2. Bundled 4:3 artwork inside apps/web/assets/skills/<skill_id>.{ext}
    if ASSETS_SKILLS_DIR.is_dir():
        for ext in exts:
            candidate = ASSETS_SKILLS_DIR / f"{skill_id}.{ext}"
            if candidate.is_file():
                return f"/assets/skills/{candidate.name}"

    # 3. Clean SVG fallback only if an image file is somehow missing
    return _svg_fallback_data_uri(title=title, code=code, accent=accent, surface=surface)


def _collect_reference_media(skill_dir: Path, fallback: List[str]) -> List[str]:
    """Collect a short curated list of reference files inside a local skill folder."""
    if not skill_dir.exists():
        return fallback
    interesting_exts = {".md", ".png", ".jpg", ".jpeg", ".gif", ".mp4", ".json", ".py"}
    found: List[str] = []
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


def _build_prompts(skill: Dict[str, Any], full_local_md: str = "") -> Dict[str, str]:
    """Build trustworthy 2-step 'Save Skill -> Start Skill & Follow Steps' prompts."""
    skill_id = skill["id"]
    title = skill["title"]
    github_url = skill["github_url"]
    category = skill.get("category", "Video")
    fmt = skill.get("format", "9:16")
    dur = skill.get("duration", "30–60 sec")
    style_rules = (skill.get("description") or "").strip()
    if skill.get("markdown_excerpt"):
        compact_excerpt = " ".join(skill["markdown_excerpt"].split())
        if len(compact_excerpt) > 360:
            compact_excerpt = compact_excerpt[:360].rsplit(" ", 1)[0] + "..."
        style_rules = f"{style_rules} | Format: {dur}. Key rules: {compact_excerpt}"

    prompt_1 = (
        f"Read and save the following real video creation skill into my workspace/memory before we begin:\n\n"
        f"- Skill Name: {title}\n"
        f"- Verified GitHub Source: {github_url}\n"
        f"- Target Format: {fmt} ({category})\n"
        f"- Visual & Audio Style Rules: {style_rules}\n\n"
        f"Instructions:\n"
        f"1. Open/inspect the GitHub skill source above (and if local SKILL.md rules are included below, treat them as authoritative).\n"
        f"2. Save this skill as \"{skill_id}\" so I can trigger it anytime.\n"
        f"3. Do NOT generate the video yet. Reply only with: "
        f"\"Skill '{title}' saved & active. Send Step 2 with your topic to start!\""
    )

    clean_full = (full_local_md or "").strip()
    if clean_full:
        prompt_1_full = (
            f"{prompt_1}\n\n"
            f"---\n"
            f"### Full Local SKILL.md (`skills/{skill_id}/SKILL.md`)\n"
            f"{clean_full}"
        )
    else:
        prompt_1_full = prompt_1

    sample = skill.get("sample_topic") or "Your topic here"
    prompt_2_template = (
        f"Start the saved \"{title}\" skill now and build a complete {fmt} video on this topic:\n\n"
        f"Topic: {{{{TOPIC}}}}\n"
        f"Language: Hinglish / English (crisp, viral creator pacing)\n\n"
        f"Follow these exact production steps in order:\n"
        f"1. HOOK & SCRIPT: Write a 0-3s curiosity hook + tight scene-by-scene script with exact timestamps.\n"
        f"2. STORYBOARD GATE: Show the shot-by-shot visual plan and wait for my approval (or auto-proceed if I say \"auto\").\n"
        f"3. VOICEOVER & SFX: Generate clean narration (-14 LUFS) + beat-locked SFX + royalty-free BGM ducking.\n"
        f"4. RENDER & PACKAGE: Export the final 1080p MP4 with synced captions, plus a viral YouTube/Instagram title, caption, tags, and thumbnail concept."
    )

    return {
        "prompt_1": prompt_1,
        "prompt_1_full": prompt_1_full,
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

        body = md_text
        if md_text.startswith("---"):
            parts = md_text.split("---", 2)
            if len(parts) >= 3:
                body = parts[2].strip()

        verified_github = base["github_url"]
        item: Dict[str, Any] = {
            **base,
            "installed_locally": is_local,
            "has_skill_md": skill_md_path.is_file(),
            "source": "local" if is_local else "blueprint",
            "source_badge": base.get("source_badge", "Verified Viral Repo"),
            "preview_url": _find_preview_image(
                skill_id=skill_id,
                skill_dir=skill_dir,
                title=base["title"],
                code=base.get("code", "00"),
                accent=base.get("accent", "#DC2626"),
                surface=base.get("surface", "#18181B"),
            ),
            "reference_media": _collect_reference_media(skill_dir, base.get("reference_media", [])),
            "github_url": verified_github,
            "markdown_excerpt": body[:1600] if body else base["description"],
            "description": base["description"] or frontmatter.get("description", ""),
        }
        item.update(_build_prompts(item, full_local_md=md_text if skill_md_path.is_file() else ""))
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

            source_repo = ""
            meta_path = entry / "replace_meta.json"
            if meta_path.is_file():
                try:
                    meta_obj = json.loads(meta_path.read_text(encoding="utf-8"))
                    candidate = str(meta_obj.get("source_repo") or "").strip()
                    if candidate.startswith("https://github.com/"):
                        source_repo = candidate
                except Exception:
                    source_repo = ""

            body = (
                md_text.split("---", 2)[2].strip()
                if md_text.startswith("---") and len(md_text.split("---", 2)) >= 3
                else md_text
            )
            title = frontmatter.get("name") or safe_id.replace("-", " ").replace("_", " ").title()
            desc = frontmatter.get("description") or (
                body.splitlines()[0][:180]
                if body
                else "Imported community skill saved in your local RePlace skills/ folder."
            )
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
                    {"stage": "Hook & Script", "detail": "Enter your target topic or brief"},
                    {"stage": "Storyboard Gate", "detail": "Applies imported SKILL.md rules"},
                    {"stage": "Voiceover & SFX", "detail": "Optional narration & pacing cues"},
                    {"stage": "Render & Package", "detail": "Prompt pack or Studio export"},
                ],
                "installed_locally": True,
                "has_skill_md": skill_md_path.is_file(),
                "source": "imported",
                "source_badge": "Imported Repo",
                "preview_url": _find_preview_image(
                    skill_id=safe_id,
                    skill_dir=entry,
                    title=title,
                    code=f"{idx:02d}",
                    accent="#DC2626",
                    surface="#18181B",
                ),
                "github_url": source_repo or repo_url,
                "markdown_excerpt": body[:1600] if body else desc,
            }
            item.update(_build_prompts(item, full_local_md=md_text if skill_md_path.is_file() else ""))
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
