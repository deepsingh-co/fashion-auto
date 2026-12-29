"""Skill DNA Loader — maps any local SKILL.md or curated skill into structured renderer DNA."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from apps.api.config import SKILLS_DIR, sanitize_slug
from apps.api.services.skills_catalog import CURATED_SKILLS, list_all_skills


@dataclass
class SkillDNA:
    skill_id: str
    title: str
    subtitle: str
    archetype: str  # meanwhile_mayank | paise_decode | crime_dossier | dev_neobrutalist | animated_2d_story | voxel_3d
    style_variant: str
    default_aspect_ratio: str
    category: str
    dna_tags: List[str] = field(default_factory=list)
    palette: Dict[str, str] = field(default_factory=dict)
    fonts: Dict[str, str] = field(default_factory=dict)
    caption_style: Dict[str, Any] = field(default_factory=dict)
    default_sfx: str = "whoosh"
    scene_count: int = 6
    target_duration_sec: int = 30
    supported_scene_types: List[str] = field(default_factory=list)
    raw_skill_markdown: str = ""
    has_local_skill_md: bool = False
    github_url: str = ""
    preview_url: str = ""
    source_badge: str = ""

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        # Keep raw_skill_markdown compact in API payloads
        if len(d.get("raw_skill_markdown", "")) > 8000:
            d["raw_skill_markdown"] = d["raw_skill_markdown"][:8000]
        return d

    def ui_summary(self) -> Dict[str, Any]:
        """Lightweight metadata attached to /api/skills responses for the Skill Picker."""
        return {
            "archetype": self.archetype,
            "style_variant": self.style_variant,
            "dna_tags": self.dna_tags,
            "default_aspect_ratio": self.default_aspect_ratio,
            "scene_count": self.scene_count,
            "palette": self.palette,
            "has_local_skill_md": self.has_local_skill_md,
        }


# Explicit archetype + variant specs for all 16 curated RePlace skills
_CURATED_DNA_MAP: Dict[str, Dict[str, Any]] = {
    "meanwhile-mayank": {
        "archetype": "meanwhile_mayank",
        "style_variant": "tactile_science",
        "dna_tags": ["Tactile 3D", "Anton Titles", "Split-Flap Counters", "Dark-to-Calm Shift"],
        "palette": {
            "bg_dark": "#0F172A",
            "bg_warm": "#1A1410",
            "bg_calm": "#F6EFE2",
            "card": "#FFFFFF",
            "ink": "#18181B",
            "accent": "#F59E0B",
            "accent2": "#0F766E",
            "alert": "#DC2626",
            "gold_board": "#D97706",
        },
        "fonts": {"display": "Anton", "body": "Inter", "mono": "GeistMono"},
        "caption_style": {
            "mode": "top_left_keyphrase",
            "font_name": "Anton",
            "primary_ass": "&H00FFFFFF",
            "highlight_ass": "&H000B9EF5",  # Amber #F59E0B in BGR
            "outline_ass": "&H00121214",
            "back_ass": "&H900F172A",
            "alignment": 2,
            "margin_v": 150,
            "font_size": 58,
        },
        "default_sfx": "split_flap",
        "scene_count": 6,
        "target_duration_sec": 34,
        "supported_scene_types": [
            "two_line_anton_title",
            "split_flap_counter",
            "pinned_source_card",
            "illustrated_stage",
            "stamp_slam",
        ],
    },
    "paise-decode-skill-ast": {
        "archetype": "paise_decode",
        "style_variant": "isometric_rupee",
        "dna_tags": ["Isometric Business", "Rupee HUD", "Rising Bar Charts", "VS Boards"],
        "palette": {
            "bg_dark": "#171C3A",
            "bg_warm": "#F7F1E5",
            "bg_calm": "#FFFFFF",
            "card": "#FFFFFF",
            "ink": "#18181B",
            "accent": "#F59E0B",
            "accent2": "#16A34A",
            "alert": "#DC2626",
            "gold_board": "#B45309",
        },
        "fonts": {"display": "Archivo", "body": "Poppins", "mono": "GeistMono"},
        "caption_style": {
            "mode": "clean_rupee_capsule",
            "font_name": "Poppins",
            "primary_ass": "&H001B1818",
            "highlight_ass": "&H000677D9",
            "outline_ass": "&H00FFFFFF",
            "back_ass": "&HD0E5F1F7",
            "alignment": 2,
            "margin_v": 140,
            "font_size": 46,
        },
        "default_sfx": "pop",
        "scene_count": 6,
        "target_duration_sec": 34,
        "supported_scene_types": [
            "isometric_chart",
            "split_flap_counter",
            "pinned_source_card",
            "stamp_slam",
            "two_line_anton_title",
        ],
    },
    "crime-doc-dossier-editor": {
        "archetype": "crime_dossier",
        "style_variant": "vintage_case_file",
        "dna_tags": ["Aged Parchment", "Red Thread Board", "Rubber Stamps", "Typewriter Notes"],
        "palette": {
            "bg_dark": "#231B14",
            "bg_warm": "#EDE2C8",
            "bg_calm": "#DCCCA8",
            "card": "#F7EEDB",
            "ink": "#2A2118",
            "accent": "#9B1C1C",
            "accent2": "#3B5162",
            "alert": "#9B1C1C",
            "gold_board": "#C9B996",
        },
        "fonts": {"display": "InstrumentSerif", "body": "GeistMono", "mono": "GeistMono"},
        "caption_style": {
            "mode": "dossier_clipping",
            "font_name": "GeistMono",
            "primary_ass": "&H0018212A",
            "highlight_ass": "&H001C1C9B",  # Stamp red #9B1C1C in BGR
            "outline_ass": "&H00DBEED7",
            "back_ass": "&HC0C8E2ED",
            "alignment": 2,
            "margin_v": 135,
            "font_size": 42,
        },
        "default_sfx": "typewriter",
        "scene_count": 6,
        "target_duration_sec": 32,
        "supported_scene_types": [
            "red_thread_dossier",
            "pinned_source_card",
            "stamp_slam",
            "split_flap_counter",
        ],
    },
    "ast-ai-documentary": {
        "archetype": "crime_dossier",
        "style_variant": "dark_archive_doc",
        "dna_tags": ["Cold-Open Archive", "Map & Red Thread", "Counter Backbone", "Highlighter Sweeps"],
        "palette": {
            "bg_dark": "#0D1520",
            "bg_warm": "#1B2430",
            "bg_calm": "#232C38",
            "card": "#F4ECDC",
            "ink": "#18181B",
            "accent": "#D97706",
            "accent2": "#DC2626",
            "alert": "#DC2626",
            "gold_board": "#B45309",
        },
        "fonts": {"display": "InstrumentSerif", "body": "Inter", "mono": "GeistMono"},
        "caption_style": {
            "mode": "doc_subtitle",
            "font_name": "Inter",
            "primary_ass": "&H00F2F7FA",
            "highlight_ass": "&H000677D9",
            "outline_ass": "&H00141414",
            "back_ass": "&HA00D1520",
            "alignment": 2,
            "margin_v": 64,
            "font_size": 42,
        },
        "default_sfx": "suspense_hit",
        "scene_count": 6,
        "target_duration_sec": 38,
        "supported_scene_types": [
            "red_thread_dossier",
            "split_flap_counter",
            "pinned_source_card",
            "two_line_anton_title",
        ],
    },
    "unable-tech-dev-reel": {
        "archetype": "dev_neobrutalist",
        "style_variant": "unable_dev",
        "dna_tags": ["48px Dot Grid", "9-Seg Progress", "Terminal Flip", "Amber Stamp Slams"],
        "palette": {
            "bg_dark": "#111113",
            "bg_warm": "#F5F5F0",
            "bg_calm": "#FFFFFF",
            "card": "#FFFFFF",
            "ink": "#111113",
            "accent": "#FACC15",
            "accent2": "#2563EB",
            "alert": "#DC2626",
            "gold_board": "#16A34A",
        },
        "fonts": {"display": "Anton", "body": "Inter", "mono": "GeistMono"},
        "caption_style": {
            "mode": "terminal_output_strip",
            "font_name": "GeistMono",
            "primary_ass": "&H00FFFFFF",
            "highlight_ass": "&H0015CCFA",  # Signal yellow #FACC15 in BGR
            "outline_ass": "&H00131111",
            "back_ass": "&HE0131111",
            "alignment": 2,
            "margin_v": 135,
            "font_size": 40,
        },
        "default_sfx": "stamp_slam",
        "scene_count": 9,
        "target_duration_sec": 34,
        "supported_scene_types": [
            "terminal_flip",
            "stamp_slam",
            "two_line_anton_title",
            "pinned_source_card",
        ],
    },
    "crimson-editorial-reel": {
        "archetype": "dev_neobrutalist",
        "style_variant": "crimson_editorial",
        "dna_tags": ["Editorial Cream", "Serif Cover Lines", "Crimson Rules", "Gold Chips"],
        "palette": {
            "bg_dark": "#18181B",
            "bg_warm": "#FAF7F2",
            "bg_calm": "#FFFFFF",
            "card": "#FFFFFF",
            "ink": "#18181B",
            "accent": "#DC2626",
            "accent2": "#D97706",
            "alert": "#DC2626",
            "gold_board": "#D97706",
        },
        "fonts": {"display": "InstrumentSerif", "body": "Inter", "mono": "GeistMono"},
        "caption_style": {
            "mode": "editorial_card",
            "font_name": "Inter",
            "primary_ass": "&H001B1818",
            "highlight_ass": "&H002626DC",
            "outline_ass": "&H00FFFFFF",
            "back_ass": "&HE0F2F7FA",
            "alignment": 2,
            "margin_v": 135,
            "font_size": 44,
        },
        "default_sfx": "pop",
        "scene_count": 5,
        "target_duration_sec": 26,
        "supported_scene_types": [
            "two_line_anton_title",
            "pinned_source_card",
            "stamp_slam",
            "terminal_flip",
        ],
    },
    "cream-gold-explainer": {
        "archetype": "dev_neobrutalist",
        "style_variant": "cream_gold",
        "dna_tags": ["Cream Parchment", "Antique Gold", "Chapter Dividers", "Course Charts"],
        "palette": {
            "bg_dark": "#18181B",
            "bg_warm": "#FAF7F2",
            "bg_calm": "#F3ECE0",
            "card": "#FFFFFF",
            "ink": "#18181B",
            "accent": "#B45309",
            "accent2": "#D97706",
            "alert": "#991B1B",
            "gold_board": "#D97706",
        },
        "fonts": {"display": "InstrumentSerif", "body": "Inter", "mono": "GeistMono"},
        "caption_style": {
            "mode": "editorial_card",
            "font_name": "Inter",
            "primary_ass": "&H001B1818",
            "highlight_ass": "&H000953B4",
            "outline_ass": "&H00F2F7FA",
            "back_ass": "&HC0F2F7FA",
            "alignment": 2,
            "margin_v": 58,
            "font_size": 42,
        },
        "default_sfx": "pop",
        "scene_count": 6,
        "target_duration_sec": 34,
        "supported_scene_types": [
            "isometric_chart",
            "two_line_anton_title",
            "pinned_source_card",
            "terminal_flip",
        ],
    },
    "kinetic-paper-office": {
        "archetype": "dev_neobrutalist",
        "style_variant": "kinetic_paper",
        "dna_tags": ["Cut-Paper 2.5D", "Sticky Note Pops", "Slack Cards", "Office Desk Depth"],
        "palette": {
            "bg_dark": "#27272A",
            "bg_warm": "#F6F0E4",
            "bg_calm": "#FFFFFF",
            "card": "#FEF3C7",
            "ink": "#18181B",
            "accent": "#D97706",
            "accent2": "#DC2626",
            "alert": "#DC2626",
            "gold_board": "#F59E0B",
        },
        "fonts": {"display": "BebasNeue", "body": "Poppins", "mono": "GeistMono"},
        "caption_style": {
            "mode": "sticky_caption",
            "font_name": "Poppins",
            "primary_ass": "&H001B1818",
            "highlight_ass": "&H000677D9",
            "outline_ass": "&H00FFFFFF",
            "back_ass": "&HD0C7F3FE",
            "alignment": 2,
            "margin_v": 140,
            "font_size": 44,
        },
        "default_sfx": "whoosh",
        "scene_count": 6,
        "target_duration_sec": 30,
        "supported_scene_types": [
            "pinned_source_card",
            "stamp_slam",
            "two_line_anton_title",
            "terminal_flip",
        ],
    },
    "yt-unlocked-hybrid": {
        "archetype": "dev_neobrutalist",
        "style_variant": "yt_hybrid",
        "dna_tags": ["Creator Callouts", "Red Arrow Zoom", "Metric Cards", "Retention Pacing"],
        "palette": {
            "bg_dark": "#18181B",
            "bg_warm": "#FAF7F2",
            "bg_calm": "#FFFFFF",
            "card": "#FFFFFF",
            "ink": "#18181B",
            "accent": "#DC2626",
            "accent2": "#D97706",
            "alert": "#DC2626",
            "gold_board": "#16A34A",
        },
        "fonts": {"display": "Anton", "body": "Inter", "mono": "GeistMono"},
        "caption_style": {
            "mode": "bold_karaoke",
            "font_name": "Anton",
            "primary_ass": "&H00FFFFFF",
            "highlight_ass": "&H002626DC",
            "outline_ass": "&H0018181B",
            "back_ass": "&HC018181B",
            "alignment": 2,
            "margin_v": 150,
            "font_size": 52,
        },
        "default_sfx": "whoosh",
        "scene_count": 6,
        "target_duration_sec": 30,
        "supported_scene_types": [
            "two_line_anton_title",
            "split_flap_counter",
            "pinned_source_card",
            "stamp_slam",
        ],
    },
    "interactive-whiteboard": {
        "archetype": "dev_neobrutalist",
        "style_variant": "whiteboard",
        "dna_tags": ["Dot-Grid Board", "Hand-Drawn Nodes", "Live Arrows", "Step Diagrams"],
        "palette": {
            "bg_dark": "#1E293B",
            "bg_warm": "#FDFCF8",
            "bg_calm": "#FFFFFF",
            "card": "#FFFFFF",
            "ink": "#18181B",
            "accent": "#0F766E",
            "accent2": "#D97706",
            "alert": "#DC2626",
            "gold_board": "#0F766E",
        },
        "fonts": {"display": "Kalam", "body": "Inter", "mono": "GeistMono"},
        "caption_style": {
            "mode": "clean_capsule",
            "font_name": "Inter",
            "primary_ass": "&H001B1818",
            "highlight_ass": "&H006E760F",
            "outline_ass": "&H00FFFFFF",
            "back_ass": "&HD0F8FCFD",
            "alignment": 2,
            "margin_v": 56,
            "font_size": 42,
        },
        "default_sfx": "pop",
        "scene_count": 6,
        "target_duration_sec": 34,
        "supported_scene_types": [
            "terminal_flip",
            "isometric_chart",
            "pinned_source_card",
            "two_line_anton_title",
        ],
    },
    "water-2d-animation": {
        "archetype": "animated_2d_story",
        "style_variant": "water_deep",
        "dna_tags": ["Underwater Parallax", "God Rays", "Depth Meter", "Floating Silt"],
        "palette": {
            "bg_dark": "#062338",
            "bg_warm": "#0C4A6E",
            "bg_calm": "#075985",
            "card": "#E0F2FE",
            "ink": "#0B1F33",
            "accent": "#38BDF8",
            "accent2": "#FBBF24",
            "alert": "#EF4444",
            "gold_board": "#0284C7",
        },
        "fonts": {"display": "Oswald", "body": "Inter", "mono": "GeistMono"},
        "caption_style": {
            "mode": "ocean_subtitle",
            "font_name": "Inter",
            "primary_ass": "&H00FFFFFF",
            "highlight_ass": "&H00F8BD38",
            "outline_ass": "&H00382306",
            "back_ass": "&HA0382306",
            "alignment": 2,
            "margin_v": 58,
            "font_size": 44,
        },
        "default_sfx": "whoosh",
        "scene_count": 6,
        "target_duration_sec": 34,
        "supported_scene_types": [
            "illustrated_stage",
            "split_flap_counter",
            "pinned_source_card",
            "two_line_anton_title",
        ],
    },
    "ast-cartoon-videos": {
        "archetype": "animated_2d_story",
        "style_variant": "cartoon_stage",
        "dna_tags": ["2D-in-3D Room", "One-Take Glide", "Expressive Cast", "Word-Timed Captions"],
        "palette": {
            "bg_dark": "#2E1C10",
            "bg_warm": "#F3DFC1",
            "bg_calm": "#FFF7E8",
            "card": "#FFFFFF",
            "ink": "#231C18",
            "accent": "#EA580C",
            "accent2": "#0F766E",
            "alert": "#DC2626",
            "gold_board": "#F59E0B",
        },
        "fonts": {"display": "Poppins", "body": "Poppins", "mono": "GeistMono"},
        "caption_style": {
            "mode": "cartoon_pop",
            "font_name": "Poppins",
            "primary_ass": "&H00FFFFFF",
            "highlight_ass": "&H000C58EA",
            "outline_ass": "&H00181C23",
            "back_ass": "&HA0181C23",
            "alignment": 2,
            "margin_v": 150,
            "font_size": 48,
        },
        "default_sfx": "pop",
        "scene_count": 6,
        "target_duration_sec": 32,
        "supported_scene_types": [
            "illustrated_stage",
            "two_line_anton_title",
            "stamp_slam",
            "pinned_source_card",
        ],
    },
    "overthinking-whatif-reel": {
        "archetype": "animated_2d_story",
        "style_variant": "overthinking_lamp",
        "dna_tags": ["Cozy Night Room", "Thought Bubble", "Hoodie Character", "Warm Lamp Reframe"],
        "palette": {
            "bg_dark": "#22303F",
            "bg_warm": "#3E2E24",
            "bg_calm": "#FFF7E8",
            "card": "#FFF7E8",
            "ink": "#231C18",
            "accent": "#F97316",
            "accent2": "#2DD4BF",
            "alert": "#FBBF24",
            "gold_board": "#FBBF24",
        },
        "fonts": {"display": "Poppins", "body": "Poppins", "mono": "GeistMono"},
        "caption_style": {
            "mode": "warm_pill",
            "font_name": "Poppins",
            "primary_ass": "&H00181C23",
            "highlight_ass": "&H001673F9",
            "outline_ass": "&H00E8F7FF",
            "back_ass": "&HD8E8F7FF",
            "alignment": 2,
            "margin_v": 140,
            "font_size": 44,
        },
        "default_sfx": "pop",
        "scene_count": 6,
        "target_duration_sec": 30,
        "supported_scene_types": [
            "illustrated_stage",
            "two_line_anton_title",
            "pinned_source_card",
        ],
    },
    "kaagaz-safety-thriller": {
        "archetype": "animated_2d_story",
        "style_variant": "kaagaz_thriller",
        "dna_tags": ["Torn Paper", "Alert Stamps", "Thriller Grade", "Survival Steps"],
        "palette": {
            "bg_dark": "#1C1917",
            "bg_warm": "#292524",
            "bg_calm": "#F5EFE6",
            "card": "#F5EFE6",
            "ink": "#18181B",
            "accent": "#DC2626",
            "accent2": "#D97706",
            "alert": "#DC2626",
            "gold_board": "#F59E0B",
        },
        "fonts": {"display": "Anton", "body": "Inter", "mono": "GeistMono"},
        "caption_style": {
            "mode": "thriller_alert",
            "font_name": "Anton",
            "primary_ass": "&H00FFFFFF",
            "highlight_ass": "&H002626DC",
            "outline_ass": "&H0017191C",
            "back_ass": "&HD017191C",
            "alignment": 2,
            "margin_v": 148,
            "font_size": 52,
        },
        "default_sfx": "suspense_hit",
        "scene_count": 6,
        "target_duration_sec": 30,
        "supported_scene_types": [
            "illustrated_stage",
            "stamp_slam",
            "pinned_source_card",
            "two_line_anton_title",
        ],
    },
    "stitched-felt-story": {
        "archetype": "animated_2d_story",
        "style_variant": "felt_diorama",
        "dna_tags": ["Wool-Felt Craft", "Blanket Stitch", "Warm Tabletop", "Stop-Motion Feel"],
        "palette": {
            "bg_dark": "#451A03",
            "bg_warm": "#78350F",
            "bg_calm": "#FBF3E4",
            "card": "#FEF6E7",
            "ink": "#2E1508",
            "accent": "#D97706",
            "accent2": "#16A34A",
            "alert": "#DC2626",
            "gold_board": "#B45309",
        },
        "fonts": {"display": "Kalam", "body": "Poppins", "mono": "GeistMono"},
        "caption_style": {
            "mode": "warm_pill",
            "font_name": "Poppins",
            "primary_ass": "&H0008152E",
            "highlight_ass": "&H000677D9",
            "outline_ass": "&H00E7F6FE",
            "back_ass": "&HD8E7F6FE",
            "alignment": 2,
            "margin_v": 140,
            "font_size": 44,
        },
        "default_sfx": "pop",
        "scene_count": 6,
        "target_duration_sec": 32,
        "supported_scene_types": [
            "illustrated_stage",
            "two_line_anton_title",
            "pinned_source_card",
        ],
    },
    "minecraft-voxel-lyric": {
        "archetype": "voxel_3d",
        "style_variant": "voxel_lantern",
        "dna_tags": ["Three.js WebGL Voxel", "Soft Shadows & Fog", "Particle Embers", "Kinetic Lyrics"],
        "palette": {
            "bg_dark": "#0F1D18",
            "bg_warm": "#1C3028",
            "bg_calm": "#233C31",
            "card": "#14532D",
            "ink": "#ECFDF5",
            "accent": "#F59E0B",
            "accent2": "#22C55E",
            "alert": "#DC2626",
            "gold_board": "#FBBF24",
        },
        "fonts": {"display": "Anton", "body": "GeistMono", "mono": "GeistMono"},
        "caption_style": {
            "mode": "voxel_lyric",
            "font_name": "Anton",
            "primary_ass": "&H00FFFFFF",
            "highlight_ass": "&H000B9EF5",
            "outline_ass": "&H00181D0F",
            "back_ass": "&H800F1D18",
            "alignment": 2,
            "margin_v": 160,
            "font_size": 58,
        },
        "default_sfx": "whoosh",
        "scene_count": 6,
        "target_duration_sec": 28,
        "supported_scene_types": [
            "two_line_anton_title",
            "illustrated_stage",
            "split_flap_counter",
            "stamp_slam",
        ],
    },
}


def _infer_archetype_for_custom_skill(skill_id: str, title: str, md_text: str) -> str:
    """Infer the closest visual archetype for imported/custom skills from SKILL.md keywords."""
    blob = f"{skill_id} {title} {md_text[:2500]}".lower()
    if any(k in blob for k in ("voxel", "minecraft", "three.js", "webgl", "3d lyric")):
        return "voxel_3d"
    if any(k in blob for k in ("crime", "dossier", "archive", "mystery", "documentary", "parchment", "red thread", "typewriter")):
        return "crime_dossier"
    if any(k in blob for k in ("paisa", "paise", "rupee", "money", "business decode", "finance", "isometric", "dhandha")):
        return "paise_decode"
    if any(k in blob for k in ("mayank", "myth", "split-flap", "split flap", "science reel", "health fact")):
        return "meanwhile_mayank"
    if any(k in blob for k in ("cartoon", "water", "felt", "overthinking", "thriller", "2d character", "animated short")):
        return "animated_2d_story"
    return "dev_neobrutalist"


def _read_skill_markdown(skill_id: str) -> tuple[str, bool]:
    """Read local skills/<skill_id>/SKILL.md (plus compact references/style.md when available)."""
    try:
        safe_id = sanitize_slug(skill_id)
    except Exception:
        return "", False
    # Check case-exact folder name first
    skill_dir = (SKILLS_DIR / skill_id).resolve()
    try:
        skill_dir.relative_to(SKILLS_DIR.resolve())
    except ValueError:
        return "", False
    if not skill_dir.is_dir():
        skill_dir = (SKILLS_DIR / safe_id).resolve()
        if not skill_dir.is_dir():
            return "", False

    chunks: List[str] = []
    skill_md = skill_dir / "SKILL.md"
    has_md = False
    if skill_md.is_file():
        try:
            chunks.append(skill_md.read_text(encoding="utf-8", errors="replace").strip())
            has_md = True
        except Exception:
            pass

    # Include compact visual style rules if present alongside SKILL.md
    for extra_rel in ("references/style.md", "references/STYLE_BIBLE.md", "config.json"):
        extra = skill_dir / extra_rel
        if extra.is_file():
            try:
                txt = extra.read_text(encoding="utf-8", errors="replace").strip()
                if extra.suffix == ".json":
                    # Pretty compact summary
                    txt = json.dumps(json.loads(txt), ensure_ascii=False)[:1200]
                else:
                    txt = txt[:2200]
                chunks.append(f"### Reference: {extra_rel}\n{txt}")
            except Exception:
                continue

    combined = "\n\n".join(chunks).strip()
    if len(combined) > 9000:
        combined = combined[:9000].rsplit("\n", 1)[0] + "\n...[truncated]"
    return combined, has_md


def _fallback_curated_spec(archetype: str) -> Dict[str, Any]:
    for sid, spec in _CURATED_DNA_MAP.items():
        if spec["archetype"] == archetype:
            return dict(spec)
    return dict(_CURATED_DNA_MAP["crimson-editorial-reel"])


def load_skill_dna(skill_id: str) -> SkillDNA:
    """Resolve any local or curated skill_id into a complete SkillDNA configuration."""
    clean_id = (skill_id or "").strip()
    if not clean_id:
        raise ValueError("skill_id is required.")

    # Search full merged catalog (16 curated + imported local skills)
    catalog = list_all_skills()
    entry: Optional[Dict[str, Any]] = None
    for s in catalog:
        if s["id"].lower() == clean_id.lower():
            entry = s
            clean_id = s["id"]
            break

    # Also allow loading a curated ID directly if somehow not yet matched
    if entry is None:
        for base in CURATED_SKILLS:
            if base["id"].lower() == clean_id.lower():
                entry = base
                clean_id = base["id"]
                break

    raw_md, has_local_md = _read_skill_markdown(clean_id)
    if entry is None and not has_local_md:
        # Reject unknown skill IDs cleanly with informative message
        safe_id = re.sub(r"[^a-zA-Z0-9._-]+", "-", clean_id).strip("-")
        if not safe_id:
            raise ValueError(f"Unknown skill_id: '{skill_id}'")
        title = safe_id.replace("-", " ").title()
        subtitle = "Custom Video Skill"
        category = "Custom"
        default_ar = "9:16"
        github_url = ""
        preview_url = ""
        source_badge = "Custom"
        desc = title
    else:
        title = (entry or {}).get("title") or clean_id.replace("-", " ").title()
        subtitle = (entry or {}).get("subtitle") or title
        category = (entry or {}).get("category") or "Video"
        default_ar = (entry or {}).get("format") or "9:16"
        github_url = (entry or {}).get("github_url") or ""
        preview_url = (entry or {}).get("preview_url") or ""
        source_badge = (entry or {}).get("source_badge") or ("Local Skill" if has_local_md else "Blueprint")
        desc = (entry or {}).get("description") or subtitle

    if clean_id in _CURATED_DNA_MAP:
        spec = _CURATED_DNA_MAP[clean_id]
        archetype = spec["archetype"]
        style_variant = spec["style_variant"]
    else:
        archetype = _infer_archetype_for_custom_skill(clean_id, title, raw_md)
        spec = _fallback_curated_spec(archetype)
        style_variant = spec["style_variant"]

    if not raw_md:
        raw_md = (
            f"# {title}\n\n"
            f"Format: {default_ar} | Category: {category}\n"
            f"Archetype: {archetype} ({style_variant})\n"
            f"Style DNA: {' • '.join(spec['dna_tags'])}\n\n"
            f"Visual & Pacing Rules:\n{desc}\n"
        )

    return SkillDNA(
        skill_id=clean_id,
        title=title,
        subtitle=subtitle,
        archetype=archetype,
        style_variant=style_variant,
        default_aspect_ratio=default_ar if default_ar in ("9:16", "16:9", "1:1") else "9:16",
        category=category,
        dna_tags=list(spec["dna_tags"]),
        palette=dict(spec["palette"]),
        fonts=dict(spec["fonts"]),
        caption_style=dict(spec["caption_style"]),
        default_sfx=spec["default_sfx"],
        scene_count=int(spec.get("scene_count", 6)),
        target_duration_sec=int(spec.get("target_duration_sec", 30)),
        supported_scene_types=list(spec["supported_scene_types"]),
        raw_skill_markdown=raw_md,
        has_local_skill_md=has_local_md,
        github_url=github_url,
        preview_url=preview_url,
        source_badge=source_badge,
    )


def get_dna_summary_for_skill(skill_id: str) -> Dict[str, Any]:
    """Fast lightweight DNA summary for /api/skills catalog enrichment (avoids recursive catalog calls)."""
    spec = _CURATED_DNA_MAP.get(skill_id)
    if not spec:
        raw_md, has_md = _read_skill_markdown(skill_id)
        archetype = _infer_archetype_for_custom_skill(skill_id, skill_id, raw_md)
        spec = _fallback_curated_spec(archetype)
        return {
            "archetype": archetype,
            "style_variant": spec["style_variant"],
            "dna_tags": list(spec["dna_tags"]),
            "default_aspect_ratio": "9:16",
            "scene_count": int(spec.get("scene_count", 6)),
            "palette": dict(spec["palette"]),
            "has_local_skill_md": has_md,
        }
    local_dir = SKILLS_DIR / skill_id
    has_md = (local_dir / "SKILL.md").is_file()
    return {
        "archetype": spec["archetype"],
        "style_variant": spec["style_variant"],
        "dna_tags": list(spec["dna_tags"]),
        "scene_count": int(spec.get("scene_count", 6)),
        "palette": dict(spec["palette"]),
        "has_local_skill_md": has_md,
    }
