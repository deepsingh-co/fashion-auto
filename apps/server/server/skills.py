"""Dynamic loader & custom Skills Manager for RePlace video skills.

Supports four layouts directly inside ``skills/``:
  1. ``skills/<id>/config.json`` (+ optional ``SKILL.md`` and ``preview.png``)
  2. ``skills/<id>/SKILL.md`` (raw skill repositories, e.g. AST / Meanwhile Mayank,
     including nested ``skills/<id>/<id>/SKILL.md`` repos)
  3. ``skills/<id>.json`` (standalone custom JSON skill file)
  4. ``skills/<id>.md`` (standalone custom Markdown skill with frontmatter)

Heavy binary/media folders (``assets/``, ``fonts/``, ``sfx/``, ``library/``,
``examples/``, ``docs/``, ``node_modules/``, ``public/``, ``colab/``) stay on
disk safely and are **never** pulled into LLM prompts.
"""
from __future__ import annotations

import io
import json
import logging
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from . import config
from .security import ValidationError, safe_resolve_under

log = logging.getLogger("replace.skills")

PREFERRED_ORDER = [
    "crimson-editorial-reel",
    "crime-doc-dossier-editor",
    "unable-tech-dev-reel",
    "overthinking-whatif-reel",
    "ast-cartoon-videos",
    "paise-decode-skill-ast",
    "ast-ai-documentary",
    "meanwhile-mayank",
]
BUNDLED_SKILL_IDS = frozenset(PREFERRED_ORDER[:4])

# Friendly metadata overrides for known raw SKILL.md repos (only used when
# the repo has no config.json; SKILL.md body always stays the source of truth).
_SKILL_DISPLAY_OVERRIDES = {
    "ast-cartoon-videos": {
        "name": "AST Cartoon Videos",
        "tagline": "One-take 2D card cartoon story Shorts inside a painted 3D room.",
        "aspect_ratio": "9:16",
        "duration_range_seconds": [30, 90],
        "scene_count_range": [5, 10],
        "accent_color": "#D97706",
    },
    "paise-decode-skill-ast": {
        "name": "Paise Decode",
        "tagline": "Decode-the-business Indian money & finance explainer reels.",
        "aspect_ratio": "9:16",
        "duration_range_seconds": [30, 90],
        "scene_count_range": [6, 12],
        "accent_color": "#15803D",
    },
    "ast-ai-documentary": {
        "name": "AST AI Documentary",
        "tagline": "Faceless narrated documentaries with maps, cards, and cinematic AI clips.",
        "aspect_ratio": "16:9",
        "duration_range_seconds": [60, 180],
        "scene_count_range": [6, 14],
        "accent_color": "#2563EB",
    },
    "meanwhile-mayank": {
        "name": "Meanwhile Mayank",
        "tagline": "Hinglish health & science myth-buster explainers with golden boards.",
        "aspect_ratio": "9:16",
        "duration_range_seconds": [30, 120],
        "scene_count_range": [6, 12],
        "accent_color": "#B45309",
    },
}

# Binary/media/tooling folders excluded when extracting lightweight prompt rules.
_HEAVY_DIRS = frozenset({
    "assets", "fonts", "sfx", "library", "examples", "docs",
    "node_modules", ".git", ".github", "public", "__pycache__",
    "colab", "phone", "templates", "dist", "build",
})
_LIGHT_TEXT_FILES = ("SKILL.md", "GUIDE.md", "LESSONS.md", "reference.md", "GEMINI.md")
_MAX_TEXT_FILE_BYTES = 48 * 1024
_MAX_PROMPT_CHARS = 12000

_SKILL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}$")
_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_GITHUB_URL_RE = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$")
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
_ALLOWED_ASPECT_RATIOS = {"9:16", "16:9", "1:1", "4:5"}
_MAX_SKILL_BYTES = 128 * 1024
_MAX_ZIP_BYTES = 120 * 1024 * 1024
_MAX_ZIP_UNCOMPRESSED = 200 * 1024 * 1024
_MAX_ZIP_FILES = 1200


def slugify_skill_id(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)[:48].strip("-")
    if len(slug) < 2:
        slug = "custom-skill"
    return slug


def _parse_int_pair(raw, default: list[int], lo: int, hi: int) -> list[int]:
    if isinstance(raw, list) and len(raw) == 2:
        try:
            a, b = int(float(raw[0])), int(float(raw[1]))
            if lo <= a <= b <= hi:
                return [a, b]
        except (TypeError, ValueError):
            pass
    if isinstance(raw, str):
        nums = [int(n) for n in re.findall(r"\d+", raw)]
        if len(nums) >= 2 and lo <= nums[0] <= nums[1] <= hi:
            return [nums[0], nums[1]]
    return list(default)


def _parse_list_value(value: str) -> list[str]:
    text = value.strip()
    if text.startswith("[") and text.endswith("]"):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        except ValueError:
            pass
        inner = text[1:-1]
        return [p.strip().strip("'\"") for p in inner.split(",") if p.strip()]
    return [p.strip() for p in re.split(r"[,|]", text) if p.strip()]


def parse_markdown_skill(text: str, fallback_id: str = "") -> dict:
    """Parse a ``SKILL.md`` or custom ``.md`` skill file (supports block scalars `>-`)."""
    raw = str(text or "").replace("\r\n", "\n").strip()
    if not raw:
        raise ValidationError("The Markdown skill file is empty.")

    meta: dict = {}
    body = raw
    if raw.startswith("---\n"):
        end = raw.find("\n---", 4)
        if end != -1:
            fm = raw[4:end].strip()
            body = raw[end + 4 :].lstrip("\n").strip()
            if fm.startswith("{"):
                try:
                    parsed = json.loads(fm)
                    if isinstance(parsed, dict):
                        meta = parsed
                except ValueError as exc:
                    raise ValidationError("Invalid JSON frontmatter in Markdown skill file.") from exc
            else:
                current_key = ""
                folded_lines: list[str] = []

                def flush_folded() -> None:
                    nonlocal current_key, folded_lines
                    if current_key and folded_lines:
                        meta[current_key] = " ".join(folded_lines).strip()
                    current_key = ""
                    folded_lines = []

                for raw_line in fm.splitlines():
                    if current_key and (raw_line.startswith("  ") or raw_line.startswith("\t")):
                        folded_lines.append(raw_line.strip())
                        continue
                    if current_key:
                        flush_folded()
                    line = raw_line.strip()
                    if not line or line.startswith("#") or ":" not in line:
                        continue
                    key, val = line.split(":", 1)
                    k = key.strip().lower().replace("-", "_")
                    v = val.strip()
                    if v in (">-", ">", "|-", "|"):
                        current_key = k
                        folded_lines = []
                        continue
                    v = v.strip('"').strip("'")
                    if k in ("duration_range_seconds", "duration_range", "duration"):
                        meta["duration_range_seconds"] = _parse_int_pair(v, [30, 90], 5, 300)
                    elif k in ("scene_count_range", "scene_range", "scenes"):
                        meta["scene_count_range"] = _parse_int_pair(v, [4, 10], 1, 16)
                    elif k in ("sample_cues", "cues"):
                        meta["sample_cues"] = _parse_list_value(v)
                    elif k == "resolution":
                        meta["resolution"] = _parse_int_pair(v, [1080, 1920], 320, 3840)
                    else:
                        meta[k] = v
                flush_folded()

    if not body:
        body = str(meta.get("gemini_system_prompt") or meta.get("prompt_template") or "").strip()
    if not body:
        raise ValidationError("Markdown skill must include a prompt template body below the frontmatter.")

    override = _SKILL_DISPLAY_OVERRIDES.get(fallback_id, {})
    name = str(override.get("name") or meta.get("name") or "").strip()
    if not name:
        heading = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
        if heading:
            name = heading.group(1).strip()[:80]
        elif fallback_id:
            name = fallback_id.replace("-", " ").title()[:80]
        else:
            name = "Custom Skill"

    skill_id = slugify_skill_id(str(fallback_id or meta.get("id") or name))
    desc_raw = str(meta.get("description") or "Custom video skill loaded dynamically from skills/.")
    tagline = str(override.get("tagline") or meta.get("tagline") or desc_raw.split(".")[0][:150]).strip()
    pacing_rules = str(meta.get("pacing_rules") or "").strip()[:600]
    prompt = body
    if pacing_rules and "PACING RULES" not in prompt.upper():
        prompt = f"{prompt}\n\nPACING RULES\n{pacing_rules}"

    return {
        "id": skill_id,
        "name": name[:80],
        "tagline": tagline[:160] or f"Custom video style — {name}"[:160],
        "description": desc_raw[:600],
        "aspect_ratio": str(override.get("aspect_ratio") or meta.get("aspect_ratio") or "9:16"),
        "resolution": meta.get("resolution") or _resolution_for_aspect(str(override.get("aspect_ratio") or meta.get("aspect_ratio") or "9:16")),
        "duration_range_seconds": _parse_int_pair(override.get("duration_range_seconds") or meta.get("duration_range_seconds"), [30, 90], 5, 300),
        "scene_count_range": _parse_int_pair(override.get("scene_count_range") or meta.get("scene_count_range"), [4, 10], 1, 16),
        "accent_color": str(override.get("accent_color") or meta.get("accent_color") or "#DC2626"),
        "pacing_rules": pacing_rules,
        "preview_headline": str(meta.get("preview_headline") or name)[:60],
        "sample_cues": [str(c)[:180] for c in (meta.get("sample_cues") or [])][:6],
        "gemini_system_prompt": prompt[:_MAX_PROMPT_CHARS],
    }


def _collect_lightweight_context(directory: Path, primary_md: Path) -> tuple[str, list[str]]:
    """Gather lightweight text instructions from a skill folder, skipping heavy media."""
    parts: list[str] = []
    total = 0
    seen: set[Path] = {primary_md.resolve()}

    def add_file(path: Path) -> None:
        nonlocal total
        if total >= _MAX_PROMPT_CHARS:
            return
        try:
            resolved = path.resolve()
            if resolved in seen or not path.is_file():
                return
            if path.stat().st_size > _MAX_TEXT_FILE_BYTES:
                return
            text = path.read_text(encoding="utf-8", errors="replace").strip()
            if not text:
                return
            seen.add(resolved)
            chunk = f"\n\n### Reference: {path.relative_to(directory).as_posix()}\n{text}"
            budget = _MAX_PROMPT_CHARS - total
            if budget > 200:
                parts.append(chunk[:budget])
                total += min(len(chunk), budget)
        except OSError:
            return

    for name in _LIGHT_TEXT_FILES:
        add_file(directory / name)
    refs_dir = directory / "references"
    if refs_dir.is_dir():
        for ref_file in sorted(refs_dir.iterdir()):
            if ref_file.is_file() and ref_file.suffix.lower() in {".md", ".txt"}:
                add_file(ref_file)

    asset_dirs: list[str] = []
    for child in sorted(directory.iterdir()):
        if child.is_dir() and child.name.lower() in _HEAVY_DIRS and child.name not in (".git", ".github", "__pycache__"):
            asset_dirs.append(child.name)

    return "".join(parts), asset_dirs


def _find_preview_in_dir(directory: Path) -> str:
    candidates = (
        directory / "preview.png",
        directory / "preview.jpg",
        directory / "docs" / "storyboard_example.jpg",
        directory / "docs" / "R36_v10_poster.jpg",
    )
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return ""


def _render_markdown_document(data: dict) -> str:
    cues = data.get("sample_cues") or []
    dur = data.get("duration_range_seconds") or [20, 60]
    scenes = data.get("scene_count_range") or [4, 8]
    lines = [
        "---",
        f"id: {data['id']}",
        f"name: {data['name']}",
        f"tagline: {data['tagline']}",
        f"description: {data['description']}",
        f"aspect_ratio: {data['aspect_ratio']}",
        f"duration_range_seconds: [{int(dur[0])}, {int(dur[1])}]",
        f"scene_count_range: [{int(scenes[0])}, {int(scenes[1])}]",
        f"accent_color: {data.get('accent_color') or '#DC2626'}",
        f"preview_headline: {data.get('preview_headline') or data['name']}",
    ]
    if data.get("pacing_rules"):
        lines.append(f"pacing_rules: {str(data['pacing_rules']).replace(chr(10), ' ')}")
    if cues:
        lines.append(f"sample_cues: {json.dumps(cues, ensure_ascii=False)}")
    lines.extend(["---", "", str(data["gemini_system_prompt"]).strip(), ""])
    return "\n".join(lines)


def _resolution_for_aspect(aspect: str) -> list[int]:
    return {
        "9:16": [1080, 1920],
        "16:9": [1920, 1080],
        "1:1": [1080, 1080],
        "4:5": [1080, 1350],
    }.get(aspect, [1080, 1920])


def _normalize_skill_dict(
    data: dict,
    expected_id: str | None = None,
    *,
    source_format: str = "folder",
    source_path: str = "",
    directory: Path | None = None,
    asset_dirs: list[str] | None = None,
) -> dict | None:
    missing = _REQUIRED_KEYS - set(data)
    if missing:
        log.warning("Skipping skill %s — missing keys: %s", expected_id or data.get("id"), sorted(missing))
        return None
    skill_id = str(data.get("id", ""))
    if not _SKILL_ID_RE.match(skill_id) or (expected_id and skill_id != expected_id):
        log.warning("Skipping skill %s — id must match filename/folder (lowercase a-z, 0-9, -).", expected_id or skill_id)
        return None
    dur = data.get("duration_range_seconds")
    scenes = data.get("scene_count_range")
    if not (isinstance(dur, list) and len(dur) == 2 and 0 < float(dur[0]) <= float(dur[1]) <= 300):
        log.warning("Skipping skill %s — invalid duration_range_seconds.", skill_id)
        return None
    if not (isinstance(scenes, list) and len(scenes) == 2 and 1 <= int(scenes[0]) <= int(scenes[1]) <= 16):
        log.warning("Skipping skill %s — invalid scene_count_range.", skill_id)
        return None

    preview_path_str = ""
    preview_name = "preview.png"
    if directory is not None:
        preview = data.get("preview_image") or "preview.png"
        preview_path = directory / Path(preview).name
        preview_name = preview_path.name
        if preview_path.is_file():
            preview_path_str = str(preview_path)
        else:
            preview_path_str = _find_preview_in_dir(directory)
            if preview_path_str:
                preview_name = Path(preview_path_str).name
    else:
        sidecar = config.skills_dir() / f"{skill_id}.png"
        if sidecar.is_file():
            preview_path_str = str(sidecar)
            preview_name = sidecar.name

    aspect = str(data.get("aspect_ratio") or "9:16")
    if aspect not in _ALLOWED_ASPECT_RATIOS:
        aspect = "9:16"
    accent = str(data.get("accent_color") or "#DC2626")
    if not _HEX_COLOR_RE.match(accent):
        accent = "#DC2626"

    return {
        "id": skill_id,
        "name": str(data["name"])[:80],
        "tagline": str(data["tagline"])[:160],
        "description": str(data["description"])[:600],
        "aspect_ratio": aspect,
        "resolution": data.get("resolution") or _resolution_for_aspect(aspect),
        "duration_range_seconds": [float(dur[0]), float(dur[1])],
        "scene_count_range": [int(scenes[0]), int(scenes[1])],
        "preview_image": preview_name,
        "preview_path": preview_path_str,
        "accent_color": accent,
        "pacing_rules": str(data.get("pacing_rules") or "")[:600],
        "sample_cues": [str(c)[:180] for c in (data.get("sample_cues") or [])][:6],
        "gemini_system_prompt": str(data["gemini_system_prompt"]),
        "is_custom": skill_id not in BUNDLED_SKILL_IDS,
        "source_format": source_format,
        "source_path": source_path,
        "asset_dirs": list(asset_dirs or []),
        "config": data,
    }


def _find_skill_md(directory: Path) -> Path | None:
    direct = directory / "SKILL.md"
    if direct.is_file():
        return direct
    for child in sorted(directory.iterdir()):
        if child.is_dir() and not child.name.startswith(".") and (child / "SKILL.md").is_file():
            return child / "SKILL.md"
    return None


def _load_config(directory: Path) -> dict | None:
    config_path = directory / "config.json"
    if config_path.is_file():
        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
        except Exception as exc:
            log.warning("Skipping skill %s — invalid config.json: %s", directory.name, exc)
            return None
        return _normalize_skill_dict(
            data,
            expected_id=directory.name,
            source_format="folder",
            source_path=str(config_path),
            directory=directory,
        )

    # Support raw SKILL.md skill folders (including nested repos).
    md_path = _find_skill_md(directory)
    if md_path is not None:
        try:
            raw_text = md_path.read_text(encoding="utf-8", errors="replace")
            data = parse_markdown_skill(raw_text, fallback_id=directory.name)
            extra_ctx, asset_dirs = _collect_lightweight_context(md_path.parent, md_path)
            if extra_ctx:
                data["gemini_system_prompt"] = (data["gemini_system_prompt"] + extra_ctx)[:_MAX_PROMPT_CHARS]
            data["id"] = directory.name
            return _normalize_skill_dict(
                data,
                expected_id=directory.name,
                source_format="skill_md",
                source_path=str(md_path),
                directory=directory,
                asset_dirs=asset_dirs,
            )
        except Exception as exc:
            log.warning("Skipping SKILL.md skill %s — %s", directory.name, exc)
            return None
    return None


def _load_standalone_file(path: Path) -> dict | None:
    stem = path.stem
    if not _SKILL_ID_RE.match(stem):
        log.warning("Skipping standalone skill file %s — filename stem must be lowercase a-z, 0-9, -.", path.name)
        return None
    try:
        raw_text = path.read_text(encoding="utf-8")
        if path.suffix.lower() == ".json":
            data = json.loads(raw_text)
            if not isinstance(data, dict):
                return None
            data.setdefault("id", stem)
            return _normalize_skill_dict(data, expected_id=stem, source_format="json", source_path=str(path))
        if path.suffix.lower() == ".md":
            data = parse_markdown_skill(raw_text, fallback_id=stem)
            data["id"] = stem
            return _normalize_skill_dict(data, expected_id=stem, source_format="md", source_path=str(path))
    except Exception as exc:
        log.warning("Skipping standalone skill %s — %s", path.name, exc)
    return None


def load_skills() -> list[dict]:
    directory = config.skills_dir()
    if not directory.is_dir():
        return []
    found: dict[str, dict] = {}
    for child in sorted(directory.iterdir()):
        if child.name.startswith(".") or child.name == "__pycache__":
            continue
        if child.is_dir():
            skill = _load_config(child)
            if skill:
                found[skill["id"]] = skill
        elif child.is_file() and child.suffix.lower() in {".json", ".md"} and child.name.lower() != "readme.md":
            skill = _load_standalone_file(child)
            if skill and skill["id"] not in found:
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
    """Shape returned to the browser by GET /api/skills (hides the system prompt)."""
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
        "pacing_rules": skill.get("pacing_rules") or "",
        "is_custom": bool(skill.get("is_custom", skill["id"] not in BUNDLED_SKILL_IDS)),
        "source_format": skill.get("source_format") or "folder",
        "asset_dirs": skill.get("asset_dirs") or [],
        "has_preview": bool(skill.get("preview_path")),
        "preview_url": f"/api/skill-previews/{skill['id']}.png",
    }


def _validate_custom_payload(payload: dict, *, allow_existing: bool = False) -> dict:
    name = re.sub(r"\s+", " ", str(payload.get("name") or "")).strip()
    if len(name) < 2 or len(name) > 80:
        raise ValidationError("Skill name must be 2–80 characters.")
    raw_id = str(payload.get("id") or "").strip().lower()
    skill_id = slugify_skill_id(raw_id or name)
    if not _SKILL_ID_RE.match(skill_id):
        raise ValidationError("Skill ID must use lowercase letters, numbers, and hyphens (2–49 characters).")
    if skill_id in BUNDLED_SKILL_IDS:
        raise ValidationError(f"'{skill_id}' is a built-in skill and cannot be overwritten. Choose a different ID.")

    tagline = re.sub(r"\s+", " ", str(payload.get("tagline") or "")).strip()[:160]
    if len(tagline) < 3:
        tagline = f"Custom video style — {name}"[:160]
    description = re.sub(r"\s+", " ", str(payload.get("description") or "")).strip()[:600]
    if len(description) < 3:
        description = f"Custom editorial style created in the RePlace Skills Manager for {name}."[:600]

    aspect = str(payload.get("aspect_ratio") or "9:16").strip()
    if aspect not in _ALLOWED_ASPECT_RATIOS:
        raise ValidationError("Aspect ratio must be one of 9:16, 16:9, 1:1 or 4:5.")

    dur = payload.get("duration_range_seconds")
    if isinstance(dur, list) and len(dur) == 2:
        try:
            dur_lo, dur_hi = int(round(float(dur[0]))), int(round(float(dur[1])))
        except (TypeError, ValueError) as exc:
            raise ValidationError("Duration range must contain two numbers.") from exc
    else:
        dur_lo = int(payload.get("duration_min") or 20)
        dur_hi = int(payload.get("duration_max") or 60)
    if not (5 <= dur_lo <= dur_hi <= 300):
        raise ValidationError("Duration range must be between 5 and 300 seconds (min ≤ max).")

    scenes = payload.get("scene_count_range")
    if isinstance(scenes, list) and len(scenes) == 2:
        try:
            sc_lo, sc_hi = int(scenes[0]), int(scenes[1])
        except (TypeError, ValueError) as exc:
            raise ValidationError("Scene count range must contain two whole numbers.") from exc
    else:
        sc_lo = int(payload.get("scenes_min") or 4)
        sc_hi = int(payload.get("scenes_max") or 8)
    if not (1 <= sc_lo <= sc_hi <= 16):
        raise ValidationError("Scene count range must be between 1 and 16 scenes (min ≤ max).")

    accent = str(payload.get("accent_color") or "#DC2626").strip()
    if not _HEX_COLOR_RE.match(accent):
        accent = "#DC2626"

    pacing_rules = str(payload.get("pacing_rules") or "").strip()[:600]
    prompt = str(payload.get("gemini_system_prompt") or payload.get("prompt_template") or "").strip()
    if len(prompt) < 12:
        raise ValidationError("Provide a prompt template of at least 12 characters.")
    if len(prompt) > 20000:
        raise ValidationError("Prompt template is too long (max 20,000 characters).")
    if pacing_rules and "PACING RULES" not in prompt.upper():
        prompt = f"{prompt}\n\nPACING RULES\n{pacing_rules}"

    raw_cues = payload.get("sample_cues") or []
    if isinstance(raw_cues, str):
        cues = [line.strip()[:180] for line in raw_cues.splitlines() if line.strip()][:6]
    elif isinstance(raw_cues, list):
        cues = [str(c).strip()[:180] for c in raw_cues if str(c).strip()][:6]
    else:
        cues = []

    preview_headline = re.sub(r"\s+", " ", str(payload.get("preview_headline") or name)).strip()[:60] or name
    save_format = str(payload.get("save_format") or "folder").strip().lower()
    if save_format not in {"folder", "json", "md"}:
        save_format = "folder"

    if not allow_existing:
        existing_ids = {s["id"] for s in load_skills()}
        if skill_id in existing_ids:
            raise ValidationError(f"A skill with ID '{skill_id}' already exists. Edit it or pick another ID.")

    return {
        "id": skill_id,
        "name": name,
        "tagline": tagline,
        "description": description,
        "aspect_ratio": aspect,
        "resolution": _resolution_for_aspect(aspect),
        "duration_range_seconds": [dur_lo, dur_hi],
        "scene_count_range": [sc_lo, sc_hi],
        "preview_image": "preview.png",
        "preview_headline": preview_headline,
        "accent_color": accent,
        "pacing_rules": pacing_rules,
        "sample_cues": cues,
        "gemini_system_prompt": prompt,
        "_save_format": save_format,
    }


def _generate_preview_file(skill_data: dict, target_png: Path) -> None:
    try:
        from . import renderer

        img = renderer.render_skill_preview({"id": skill_data["id"], "name": skill_data["name"], "config": skill_data})
        target_png.parent.mkdir(parents=True, exist_ok=True)
        img.save(target_png, "PNG")
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not render preview for custom skill %s: %s", skill_data.get("id"), exc)


def save_custom_skill(payload: dict, *, allow_existing: bool = False) -> dict:
    """Create or update a custom skill inside ``skills/``."""
    data = _validate_custom_payload(payload, allow_existing=allow_existing)
    save_format = data.pop("_save_format", "folder")
    skill_id = data["id"]
    root = config.skills_dir()
    root.mkdir(parents=True, exist_ok=True)

    if allow_existing:
        for alt in (root / f"{skill_id}.json", root / f"{skill_id}.md"):
            if alt.is_file() and ((save_format != "json" and alt.suffix == ".json") or (save_format != "md" and alt.suffix == ".md")):
                alt.unlink(missing_ok=True)
        alt_dir = root / skill_id
        if save_format != "folder" and alt_dir.is_dir():
            shutil.rmtree(alt_dir, ignore_errors=True)

    if save_format == "json":
        target = safe_resolve_under(root, f"{skill_id}.json")
        target.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        _generate_preview_file(data, safe_resolve_under(root, f"{skill_id}.png"))
    elif save_format == "md":
        target = safe_resolve_under(root, f"{skill_id}.md")
        target.write_text(_render_markdown_document(data), encoding="utf-8")
        _generate_preview_file(data, safe_resolve_under(root, f"{skill_id}.png"))
    else:
        folder = safe_resolve_under(root, skill_id)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "config.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (folder / "SKILL.md").write_text(_render_markdown_document(data), encoding="utf-8")
        _generate_preview_file(data, folder / "preview.png")

    return get_skill(skill_id)


def import_custom_skill_file(filename: str, content: str) -> dict:
    """Import a user-uploaded ``.json`` or ``.md`` skill file into ``skills/``."""
    safe_name = Path(str(filename or "")).name
    ext = Path(safe_name).suffix.lower()
    if ext not in {".json", ".md"}:
        raise ValidationError("Upload a .json or .md skill definition file.")
    raw = str(content or "")
    if not raw.strip():
        raise ValidationError("The uploaded skill file is empty.")
    if len(raw.encode("utf-8")) > _MAX_SKILL_BYTES:
        raise ValidationError("Skill file is too large (max 128 KB).")

    stem = slugify_skill_id(Path(safe_name).stem)
    if ext == ".json":
        try:
            parsed = json.loads(raw)
        except ValueError as exc:
            raise ValidationError("The .json file is not valid JSON.") from exc
        if not isinstance(parsed, dict):
            raise ValidationError("The .json skill file must contain a JSON object.")
        parsed.setdefault("id", stem)
        parsed.setdefault("save_format", "folder")
        if "prompt_template" in parsed and "gemini_system_prompt" not in parsed:
            parsed["gemini_system_prompt"] = parsed["prompt_template"]
        return save_custom_skill(parsed, allow_existing=True)

    parsed = parse_markdown_skill(raw, fallback_id=stem)
    parsed["save_format"] = "folder"
    return save_custom_skill(parsed, allow_existing=True)


def _install_skill_tree(src_root: Path, skill_id: str) -> dict:
    """Copy a validated skill folder tree into ``skills/<skill_id>/`` cleanly."""
    if skill_id in BUNDLED_SKILL_IDS:
        raise ValidationError(f"'{skill_id}' is a built-in skill and cannot be overwritten.")
    md_path = _find_skill_md(src_root)
    if md_path is not None and md_path.parent != src_root:
        effective_src = md_path.parent
    else:
        effective_src = src_root

    dest = safe_resolve_under(config.skills_dir(), skill_id)
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=False)
    dest.mkdir(parents=True, exist_ok=True)

    ignore = shutil.ignore_patterns(".git", ".github", "node_modules", "__pycache__", "*.pyc")
    shutil.copytree(effective_src, dest, dirs_exist_ok=True, ignore=ignore)

    loaded = _load_config(dest)
    if not loaded:
        shutil.rmtree(dest, ignore_errors=True)
        raise ValidationError("The imported repository/archive does not contain a valid SKILL.md or config.json.")
    if not loaded.get("preview_path"):
        _generate_preview_file({"id": loaded["id"], "name": loaded["name"], **loaded["config"]}, dest / "preview.png")
    return get_skill(skill_id)


def import_skill_from_github(repo_url: str, slug: str | None = None) -> dict:
    """Shallow-clone a public GitHub skill repository into ``skills/<slug>/``."""
    clean_url = str(repo_url or "").strip()
    match = _GITHUB_URL_RE.match(clean_url)
    if not match:
        raise ValidationError("Enter a valid public GitHub repository URL (https://github.com/owner/repo).")
    repo_name = match.group(2)
    skill_id = slugify_skill_id(slug or repo_name)
    if skill_id in BUNDLED_SKILL_IDS:
        raise ValidationError(f"'{skill_id}' is a built-in skill. Choose a different folder ID.")
    git_exe = shutil.which("git")
    if not git_exe:
        raise ValidationError("git is not installed on this PC. Upload the repository as a .zip instead.")

    with tempfile.TemporaryDirectory(prefix="replace_skill_clone_") as tmp:
        clone_dir = Path(tmp) / "repo"
        try:
            proc = subprocess.run(
                [git_exe, "clone", "--depth", "1", clean_url, str(clone_dir)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=120,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise ValidationError("GitHub clone timed out. Try uploading a .zip archive instead.") from exc
        if proc.returncode != 0:
            err = (proc.stderr or b"").decode("utf-8", errors="replace").strip().splitlines()[-2:]
            raise ValidationError("Could not clone repository: " + " | ".join(err)[:240])
        return _install_skill_tree(clone_dir, skill_id)


def import_skill_from_zip(filename: str, raw_bytes: bytes, slug: str | None = None) -> dict:
    """Safely extract an uploaded ``.zip`` skill archive into ``skills/<slug>/``."""
    if not raw_bytes or len(raw_bytes) < 22:
        raise ValidationError("The uploaded .zip file is empty.")
    if len(raw_bytes) > _MAX_ZIP_BYTES:
        raise ValidationError("The uploaded .zip archive exceeds the 120 MB limit.")

    stem = Path(str(filename or "custom-skill.zip")).stem
    stem = re.sub(r"[-_]?updated$", "", stem, flags=re.IGNORECASE)
    skill_id = slugify_skill_id(slug or stem)
    if skill_id in BUNDLED_SKILL_IDS:
        raise ValidationError(f"'{skill_id}' is a built-in skill. Choose a different ID.")

    with tempfile.TemporaryDirectory(prefix="replace_skill_zip_") as tmp:
        extract_root = Path(tmp) / "extract"
        extract_root.mkdir(parents=True, exist_ok=True)
        try:
            zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
        except zipfile.BadZipFile as exc:
            raise ValidationError("The uploaded file is not a valid .zip archive.") from exc

        total_uncompressed = 0
        count = 0
        with zf:
            for member in zf.infolist():
                if member.is_dir():
                    continue
                count += 1
                if count > _MAX_ZIP_FILES:
                    raise ValidationError("The .zip archive contains too many files (max 1,200).")
                total_uncompressed += int(member.file_size or 0)
                if total_uncompressed > _MAX_ZIP_UNCOMPRESSED:
                    raise ValidationError("The extracted .zip archive exceeds the 200 MB limit.")
                name = member.filename.replace("\\", "/")
                if name.startswith("/") or ".." in Path(name).parts or name.startswith("__MACOSX"):
                    continue
                dest_file = (extract_root / name).resolve()
                if not dest_file.is_relative_to(extract_root.resolve()):
                    raise ValidationError("Unsafe path detected inside the .zip archive.")
                dest_file.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member, "r") as src, dest_file.open("wb") as out:
                    shutil.copyfileobj(src, out, length=65536)

        # Unwrap single top-level folder (e.g. meanwhile-mayank/)
        top_entries = [p for p in extract_root.iterdir() if not p.name.startswith(".")]
        src_root = top_entries[0] if len(top_entries) == 1 and top_entries[0].is_dir() else extract_root
        return _install_skill_tree(src_root, skill_id)


def get_custom_skill_editable(skill_id: str) -> dict:
    skill = get_skill(skill_id)
    if not skill.get("is_custom"):
        raise ValidationError("Built-in skills are read-only. Duplicate it with a new ID to customise.")
    return {
        "id": skill["id"],
        "name": skill["name"],
        "tagline": skill["tagline"],
        "description": skill["description"],
        "aspect_ratio": skill["aspect_ratio"],
        "duration_range_seconds": skill["duration_range_seconds"],
        "scene_count_range": skill["scene_count_range"],
        "accent_color": skill["accent_color"],
        "pacing_rules": skill.get("pacing_rules") or "",
        "preview_headline": (skill.get("config") or {}).get("preview_headline") or skill["name"],
        "sample_cues": skill["sample_cues"],
        "prompt_template": skill["gemini_system_prompt"],
        "source_format": skill.get("source_format") or "folder",
        "is_custom": True,
    }


def export_custom_skill(skill_id: str, fmt: str = "md") -> tuple[str, str, str]:
    """Return ``(filename, media_type, content)`` for downloading a custom skill."""
    skill = get_skill(skill_id)
    if not skill.get("is_custom"):
        raise ValidationError("Only custom skills can be exported from the Skills Manager.")
    data = {
        "id": skill["id"],
        "name": skill["name"],
        "tagline": skill["tagline"],
        "description": skill["description"],
        "aspect_ratio": skill["aspect_ratio"],
        "resolution": skill["resolution"],
        "duration_range_seconds": skill["duration_range_seconds"],
        "scene_count_range": skill["scene_count_range"],
        "accent_color": skill["accent_color"],
        "pacing_rules": skill.get("pacing_rules") or "",
        "preview_headline": (skill.get("config") or {}).get("preview_headline") or skill["name"],
        "sample_cues": skill["sample_cues"],
        "gemini_system_prompt": skill["gemini_system_prompt"],
    }
    if fmt == "json":
        return f"{skill_id}.json", "application/json", json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    return f"{skill_id}.md", "text/markdown; charset=utf-8", _render_markdown_document(data)


def delete_custom_skill(skill_id: str) -> bool:
    if not isinstance(skill_id, str) or not _SKILL_ID_RE.match(skill_id):
        raise ValidationError("Unknown video skill.")
    if skill_id in BUNDLED_SKILL_IDS:
        raise ValidationError("Built-in skills cannot be deleted.")
    root = config.skills_dir()
    removed = False
    folder = safe_resolve_under(root, skill_id)
    if folder.is_dir():
        shutil.rmtree(folder, ignore_errors=False)
        removed = True
    for ext in (".json", ".md", ".png"):
        file_path = safe_resolve_under(root, f"{skill_id}{ext}")
        if file_path.is_file():
            file_path.unlink()
            if ext in (".json", ".md"):
                removed = True
    if not removed:
        raise ValidationError("Custom skill not found.")
    return True
