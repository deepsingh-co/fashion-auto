"""Dynamic loader for the bundled video skills (skills/<id>/config.json)."""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from . import config
from .security import ValidationError

log = logging.getLogger("replace.skills")

PREFERRED_ORDER = [
    "crimson-editorial-reel",
    "crime-doc-dossier-editor",
    "unable-tech-dev-reel",
    "overthinking-whatif-reel",
]

_SKILL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}$")
_REQUIRED_KEYS = {
    "id",
    "name",
    "tagline",
    "description",
    "aspect_ratio",
    "duration_range_seconds",
    "scene_count_range",
    "gemini_system_prompt",
}


def _load_config(directory: Path) -> dict | None:
    config_path = directory / "config.json"
    if not config_path.is_file():
        return None
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except Exception as exc:
        log.warning("Skipping skill %s — invalid config.json: %s", directory.name, exc)
        return None
    missing = _REQUIRED_KEYS - set(data)
    if missing:
        log.warning("Skipping skill %s — missing keys: %s", directory.name, sorted(missing))
        return None
    skill_id = str(data.get("id", ""))
    if not _SKILL_ID_RE.match(skill_id) or skill_id != directory.name:
        log.warning("Skipping skill %s — id must match folder name (lowercase a-z, 0-9, -).", directory.name)
        return None
    dur = data.get("duration_range_seconds")
    scenes = data.get("scene_count_range")
    if not (isinstance(dur, list) and len(dur) == 2 and 0 < dur[0] <= dur[1] <= 180):
        log.warning("Skipping skill %s — invalid duration_range_seconds.", skill_id)
        return None
    if not (isinstance(scenes, list) and len(scenes) == 2 and 1 <= scenes[0] <= scenes[1] <= 12):
        log.warning("Skipping skill %s — invalid scene_count_range.", skill_id)
        return None

    preview = data.get("preview_image") or "preview.png"
    preview_path = directory / Path(preview).name
    skill = {
        "id": skill_id,
        "name": str(data["name"])[:80],
        "tagline": str(data["tagline"])[:160],
        "description": str(data["description"])[:600],
        "aspect_ratio": str(data["aspect_ratio"]),
        "resolution": data.get("resolution") or [1080, 1920],
        "duration_range_seconds": [float(dur[0]), float(dur[1])],
        "scene_count_range": [int(scenes[0]), int(scenes[1])],
        "preview_image": preview_path.name,
        "preview_path": str(preview_path) if preview_path.is_file() else "",
        "accent_color": str(data.get("accent_color") or "#DC2626"),
        "sample_cues": [str(c)[:180] for c in (data.get("sample_cues") or [])][:6],
        "gemini_system_prompt": str(data["gemini_system_prompt"]),
        "config": data,
    }
    return skill


def load_skills() -> list[dict]:
    directory = config.skills_dir()
    if not directory.is_dir():
        return []
    found: dict[str, dict] = {}
    for child in sorted(directory.iterdir()):
        if not child.is_dir() or child.name.startswith(".") or child.name == "__pycache__":
            continue
        skill = _load_config(child)
        if skill:
            found[skill["id"]] = skill
    ordered: list[dict] = []
    for skill_id in PREFERRED_ORDER:
        if skill_id in found:
            ordered.append(found.pop(skill_id))
    ordered.extend(sorted(found.values(), key=lambda s: s["name"].lower()))
    return ordered


def get_skill(skill_id: str) -> dict:
    if not isinstance(skill_id, str) or not _SKILL_ID_RE.match(skill_id):
        raise ValidationError("Unknown video skill.")
    for skill in load_skills():
        if skill["id"] == skill_id:
            return skill
    raise ValidationError("Unknown video skill.")


def public_skill(skill: dict) -> dict:
    """Shape returned to the frontend (hides the long system prompt)."""
    return {
        "id": skill["id"],
        "name": skill["name"],
        "tagline": skill["tagline"],
        "description": skill["description"],
        "aspect_ratio": skill["aspect_ratio"],
        "resolution": skill["resolution"],
        "duration_range_seconds": skill["duration_range_seconds"],
        "scene_count_range": skill["scene_count_range"],
        "accent_color": skill["accent_color"],
        "sample_cues": skill["sample_cues"],
        "has_preview": bool(skill.get("preview_path")),
        "preview_url": f"/api/skill-previews/{skill['id']}.png",
    }
