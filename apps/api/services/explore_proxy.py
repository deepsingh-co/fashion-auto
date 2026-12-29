"""Proxy client for claudeskills.info public API with 1-hour cache, SSRF guard, ad stripping, and offline fallback."""

from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, urlparse

import httpx

from apps.api.config import EXPLORE_CACHE_PATH, is_allowed_outbound_url

CLAUDESKILLS_BASE = "https://claudeskills.info/api/v1"
CACHE_TTL_SECONDS = 3600  # 1 hour
USER_AGENT = "RePlace-Local-Studio/2.0"

_OWNER_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

# Keys removed recursively to keep RePlace 100% ad/affiliate free
_STRIPPED_KEYS = {
    "affiliate",
    "affiliate_url",
    "affiliates",
    "ad",
    "ads",
    "ad_url",
    "sponsor",
    "sponsored",
    "sponsors",
    "promo",
    "promo_url",
    "promotion",
    "referral",
    "referral_url",
    "banner",
    "monetization",
}

_CACHE: Dict[str, Tuple[float, Any]] = {}


def _cache_get(key: str) -> Optional[Any]:
    entry = _CACHE.get(key)
    if not entry:
        return None
    ts, payload = entry
    if (time.time() - ts) > CACHE_TTL_SECONDS:
        _CACHE.pop(key, None)
        return None
    return payload


def _cache_set(key: str, payload: Any) -> None:
    _CACHE[key] = (time.time(), payload)


def _strip_ads(obj: Any) -> Any:
    """Recursively strip third-party affiliate/ad/sponsor fields from upstream JSON."""
    if isinstance(obj, dict):
        return {
            k: _strip_ads(v)
            for k, v in obj.items()
            if str(k).lower() not in _STRIPPED_KEYS
        }
    if isinstance(obj, list):
        return [_strip_ads(item) for item in obj]
    return obj


def _load_offline_cache() -> Dict[str, Any]:
    if not EXPLORE_CACHE_PATH.is_file():
        return {"meta": {"total_items": 0, "skills_count": 0, "categories": []}, "items": []}
    try:
        return json.loads(EXPLORE_CACHE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"meta": {"total_items": 0, "skills_count": 0, "categories": []}, "items": []}


async def _guard_redirect_response(response: httpx.Response) -> None:
    """Ensure every redirect hop stays within our HTTPS SSRF allowlist."""
    if response.is_redirect:
        location = response.headers.get("location", "")
        if location:
            target = str(response.url.join(location))
            if not is_allowed_outbound_url(target):
                raise ValueError(f"Blocked redirect to disallowed host: {target}")


async def _safe_get_json(url: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if not is_allowed_outbound_url(url):
        raise ValueError(f"Blocked outbound URL (not in SSRF allowlist): {url}")
    async with httpx.AsyncClient(
        timeout=12.0,
        follow_redirects=True,
        event_hooks={"response": [_guard_redirect_response]},
    ) as client:
        resp = await client.get(url, params=params, headers={"User-Agent": USER_AGENT})
        if not is_allowed_outbound_url(str(resp.url)):
            raise ValueError(f"Final redirected URL blocked: {resp.url}")
        resp.raise_for_status()
        data = resp.json()
        return _strip_ads(data)


async def _safe_get_text(url: str) -> Optional[str]:
    if not is_allowed_outbound_url(url):
        return None
    try:
        async with httpx.AsyncClient(
            timeout=12.0,
            follow_redirects=True,
            event_hooks={"response": [_guard_redirect_response]},
        ) as client:
            resp = await client.get(url, headers={"User-Agent": USER_AGENT})
            if resp.status_code == 200 and is_allowed_outbound_url(str(resp.url)):
                return resp.text[:60000]
    except Exception:
        return None
    return None


def _string_from_field(value: Any) -> str:
    """Extract a clean string from string or nested dict/list upstream fields."""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        for k in ("url", "html_url", "href", "repo", "full_name", "slug"):
            v = value.get(k)
            if isinstance(v, str) and v.strip():
                return v.strip()
    return ""


def _to_github_url(candidate: str) -> str:
    """Convert a candidate URL or owner/repo string into a normalized https://github.com/... URL."""
    val = (candidate or "").strip()
    if not val:
        return ""
    if val.startswith("git@github.com:"):
        repo_path = val[len("git@github.com:") :].lstrip("/")
        if repo_path.endswith(".git"):
            repo_path = repo_path[:-4]
        return f"https://github.com/{repo_path}"
    if val.startswith("https://") or val.startswith("http://"):
        parsed = urlparse(val)
        host = (parsed.hostname or "").lower()
        if host in ("github.com", "www.github.com"):
            return f"https://github.com{parsed.path}" + (f"?{parsed.query}" if parsed.query else "")
        return ""
    # Handle raw owner/repo or owner/repo/... format
    cleaned = val.strip("/")
    parts = [p for p in cleaned.split("/") if p]
    if len(parts) >= 2 and _OWNER_REPO_RE.match(f"{parts[0]}/{parts[1]}"):
        return f"https://github.com/{'/'.join(parts[:2])}"
    return ""


def _derive_raw_md_candidates(github_url: str) -> List[str]:
    """Derive raw.githubusercontent.com SKILL.md / README.md URLs from a GitHub URL."""
    if not github_url or not github_url.startswith("https://github.com/"):
        return []
    parsed = urlparse(github_url)
    parts = [p for p in parsed.path.strip("/").split("/") if p]
    if len(parts) < 2:
        return []
    owner, repo = parts[0], parts[1]
    if repo.endswith(".git"):
        repo = repo[:-4]
    candidates: List[str] = []
    if len(parts) >= 4 and parts[2] == "blob":
        ref = parts[3]
        subpath = "/".join(parts[4:])
        if subpath:
            candidates.append(f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{subpath}")
    elif len(parts) >= 4 and parts[2] == "tree":
        ref = parts[3]
        subpath = "/".join(parts[4:])
        if subpath:
            candidates.append(f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{subpath}/SKILL.md")
            candidates.append(f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{subpath}/README.md")
        else:
            candidates.append(f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/SKILL.md")
            candidates.append(f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/README.md")
    else:
        candidates.append(f"https://raw.githubusercontent.com/{owner}/{repo}/HEAD/SKILL.md")
        candidates.append(f"https://raw.githubusercontent.com/{owner}/{repo}/HEAD/README.md")
    return candidates


def _extract_github_url(raw: Dict[str, Any], slug: str) -> Tuple[str, str]:
    """Resolve verified GitHub URL and repo identifier from all known upstream field names."""
    url_keys = (
        "github_url",
        "githubUrl",
        "repo_url",
        "repoUrl",
        "source_url",
        "sourceUrl",
        "source",
        "repository",
        "repo",
        "html_url",
        "url",
    )
    repo_val = ""
    fallback_https = ""
    for key in url_keys:
        raw_field = raw.get(key)
        # Check nested source/repository dicts for both repo and url
        if isinstance(raw_field, dict):
            if not repo_val:
                nested_repo = raw_field.get("repo") or raw_field.get("full_name") or ""
                if isinstance(nested_repo, str) and nested_repo.strip():
                    repo_val = nested_repo.strip()
            for subkey in ("url", "html_url", "github_url", "href", "repo"):
                subval = raw_field.get(subkey)
                if isinstance(subval, str) and subval.strip():
                    gh = _to_github_url(subval.strip())
                    if gh:
                        return gh, repo_val or gh
        val = _string_from_field(raw_field)
        if not val:
            continue
        if key in ("repo", "repository", "repo_url", "repoUrl") and not repo_val:
            repo_val = val
        gh = _to_github_url(val)
        if gh:
            return gh, repo_val or gh
        if val.startswith("https://") and not fallback_https:
            parsed_host = (urlparse(val).hostname or "").lower()
            if parsed_host not in ("claudeskills.info", "www.claudeskills.info"):
                fallback_https = val

    # If still empty and slug has owner/repo/... format, build clean GitHub URL
    slug_parts = [p for p in slug.strip("/").split("/") if p]
    if len(slug_parts) >= 2 and _OWNER_REPO_RE.match(f"{slug_parts[0]}/{slug_parts[1]}"):
        owner_repo = f"{slug_parts[0]}/{slug_parts[1]}"
        return f"https://github.com/{owner_repo}", repo_val or owner_repo

    return fallback_https, repo_val


def _build_gemini_prompt(
    name: str,
    slug: str,
    category: str,
    github_url: str,
    markdown: str,
    description: str,
) -> str:
    """Build a ready-to-paste Save Skill -> Start Skill -> Follow Steps prompt."""
    rules_block = (markdown or "").strip() or (description or "").strip()
    if len(rules_block) > 12000:
        rules_block = rules_block[:12000].rsplit("\n", 1)[0] + "\n..."
    gh_line = github_url or "Verified source unavailable (use rules below)"
    skill_id = slug or name.lower().replace(" ", "-")
    return (
        f"## Step 1: Save & Activate Skill (Paste First in Gemini / Claude / Antigravity)\n\n"
        f"Read and save the following real skill into my workspace/memory before we begin:\n\n"
        f"- Skill Name: {name}\n"
        f"- Skill ID: {skill_id}\n"
        f"- Verified GitHub Source: {gh_line}\n"
        f"- Category: {category}\n\n"
        f"### SKILL.md Rules\n"
        f"{rules_block or 'Inspect the GitHub repository above and load its SKILL.md instructions.'}\n\n"
        f"Instructions:\n"
        f"1. Open/inspect the GitHub skill source above (treat included SKILL.md rules as authoritative).\n"
        f"2. Save this skill as \"{skill_id}\" so I can trigger it anytime.\n"
        f"3. Do NOT start generating output yet. Reply only with: "
        f"\"Skill '{name}' saved & active. Send Step 2 with your topic to start!\"\n\n"
        f"---\n\n"
        f"## Step 2: Start the Skill & Follow Steps\n\n"
        f"Start the saved \"{name}\" skill now on this task/topic:\n\n"
        f"Topic: {{YOUR_TOPIC}}\n\n"
        f"Follow the skill's exact instructions in order:\n"
        f"1. PLAN & HOOK: Outline the goal, constraints, and key approach.\n"
        f"2. CHECKPOINT: Show the draft plan/storyboard and confirm before heavy output (or auto-proceed if I say \"auto\").\n"
        f"3. EXECUTE: Build the complete deliverable following every SKILL.md rule.\n"
        f"4. VERIFY & PACKAGE: Review quality, summarize what was produced, and list next steps."
    )


def _normalize_item(raw: Dict[str, Any]) -> Dict[str, Any]:
    slug = str(raw.get("slug") or raw.get("id") or raw.get("name") or "").strip().strip("/")
    name = str(raw.get("name") or raw.get("title") or slug).strip()
    desc = str(raw.get("description") or raw.get("summary") or "").strip()
    cat = raw.get("category") or raw.get("categories") or "general"
    if isinstance(cat, list):
        cat = cat[0] if cat else "general"
    elif isinstance(cat, dict):
        cat = cat.get("name") or cat.get("slug") or "general"
    stars = raw.get("stars") or raw.get("stargazers_count") or raw.get("star_count") or 0
    installs = raw.get("installs") or raw.get("install_count") or raw.get("downloads") or 0

    github_url, repo = _extract_github_url(raw, slug)

    raw_md_url = ""
    for key in ("raw_url", "rawUrl", "skill_md_url", "skillMdUrl", "raw_skill_url", "download_url", "downloadUrl"):
        val = _string_from_field(raw.get(key))
        if val.startswith("https://"):
            raw_md_url = val
            break
    if not raw_md_url and github_url:
        derived = _derive_raw_md_candidates(github_url)
        if derived:
            raw_md_url = derived[0]

    markdown = ""
    for key in ("markdown", "content", "skill_md", "skillMd", "prompt", "body", "readme"):
        val = raw.get(key)
        if isinstance(val, str) and val.strip():
            markdown = val.strip()
            break

    author = str(raw.get("author") or raw.get("owner") or "").strip()
    if not author and github_url.startswith("https://github.com/"):
        gh_parts = [p for p in urlparse(github_url).path.strip("/").split("/") if p]
        if gh_parts:
            author = gh_parts[0]

    def _to_int(v: Any) -> int:
        try:
            return int(float(v))
        except Exception:
            return 0

    gemini_prompt = _build_gemini_prompt(
        name=name,
        slug=slug,
        category=str(cat),
        github_url=github_url,
        markdown=markdown,
        description=desc,
    )

    return {
        "slug": slug,
        "name": name,
        "description": desc,
        "category": str(cat),
        "stars": _to_int(stars),
        "installs": _to_int(installs),
        "repo": repo,
        "github_url": github_url,
        "raw_url": raw_md_url,
        "author": author,
        "markdown": markdown,
        "gemini_prompt": gemini_prompt,
    }


def _encode_slug_path(slug: str) -> str:
    """Encode multi-segment slugs segment-by-segment so '/' is preserved."""
    return "/".join(quote(seg, safe="") for seg in slug.strip("/").split("/") if seg)


async def fetch_explore_meta() -> Dict[str, Any]:
    cached = _cache_get("meta")
    if cached:
        return cached
    try:
        data = await _safe_get_json(f"{CLAUDESKILLS_BASE}/meta")
        raw_cats = data.get("categories") or []
        norm_cats: List[Dict[str, Any]] = []
        if isinstance(raw_cats, list):
            for c in raw_cats:
                if isinstance(c, str):
                    norm_cats.append({"slug": c.lower().replace(" ", "-"), "name": c, "count": 0})
                elif isinstance(c, dict):
                    slug = str(c.get("slug") or c.get("id") or c.get("name") or "").strip()
                    name = str(c.get("name") or c.get("label") or slug).strip()
                    count = c.get("count") or c.get("total") or 0
                    norm_cats.append({"slug": slug, "name": name, "count": count})
        elif isinstance(raw_cats, dict):
            for k, v in raw_cats.items():
                norm_cats.append({"slug": str(k), "name": str(k).replace("-", " ").title(), "count": v if isinstance(v, int) else 0})

        result = {
            "offline": False,
            "source": "claudeskills.info",
            "total_items": data.get("total") or data.get("total_items") or data.get("count") or 51921,
            "skills_count": data.get("skills_count") or data.get("skills") or 42828,
            "categories": norm_cats or _load_offline_cache().get("meta", {}).get("categories", []),
        }
        _cache_set("meta", result)
        return result
    except Exception:
        offline = _load_offline_cache().get("meta", {})
        return {
            "offline": True,
            "source": "offline_cache",
            "total_items": offline.get("total_items", 51921),
            "skills_count": offline.get("skills_count", 42828),
            "categories": offline.get("categories", []),
        }


async def search_explore_skills(
    q: str = "",
    category: str = "",
    sort: str = "stars",
    limit: int = 24,
    offset: int = 0,
) -> Dict[str, Any]:
    safe_sort = sort if sort in ("stars", "installs") else "stars"
    safe_limit = max(1, min(limit, 60))
    safe_offset = max(0, offset)
    cache_key = f"search:{q.strip().lower()}:{category.strip().lower()}:{safe_sort}:{safe_limit}:{safe_offset}"
    cached = _cache_get(cache_key)
    if cached:
        return cached

    params: Dict[str, Any] = {
        "sort": safe_sort,
        "limit": safe_limit,
        "offset": safe_offset,
    }
    if q.strip():
        params["q"] = q.strip()
    if category.strip():
        params["category"] = category.strip()

    try:
        data = await _safe_get_json(f"{CLAUDESKILLS_BASE}/search", params=params)
        raw_items = data.get("items") or data.get("results") or data.get("data") or []
        if not isinstance(raw_items, list):
            raw_items = []
        items = [_normalize_item(item) for item in raw_items if isinstance(item, dict)]
        total = data.get("total") or data.get("count") or len(items)
        result = {
            "offline": False,
            "source": "claudeskills.info",
            "total": int(total) if isinstance(total, (int, float)) else len(items),
            "limit": safe_limit,
            "offset": safe_offset,
            "items": items,
        }
        _cache_set(cache_key, result)
        return result
    except Exception:
        cache_data = _load_offline_cache()
        items = [_normalize_item(x) for x in cache_data.get("items", []) if isinstance(x, dict)]
        ql = q.strip().lower()
        cl = category.strip().lower()
        if ql:
            items = [
                i for i in items
                if ql in i["name"].lower() or ql in i["description"].lower() or ql in i["slug"].lower() or ql in i["category"].lower()
            ]
        if cl:
            items = [i for i in items if cl in i["category"].lower()]
        items.sort(key=lambda x: x.get(safe_sort, 0), reverse=True)
        total = len(items)
        sliced = items[safe_offset : safe_offset + safe_limit]
        return {
            "offline": True,
            "source": "offline_cache",
            "total": total,
            "limit": safe_limit,
            "offset": safe_offset,
            "items": sliced,
        }


async def fetch_explore_item(slug: str) -> Dict[str, Any]:
    clean_slug = (slug or "").strip().strip("/")
    cache_key = f"item:{clean_slug}"
    cached = _cache_get(cache_key)
    if cached:
        return cached

    encoded_path = _encode_slug_path(clean_slug)
    try:
        data = await _safe_get_json(f"{CLAUDESKILLS_BASE}/items/{encoded_path}")
        raw_item = data.get("item") if isinstance(data.get("item"), dict) else data
        # Merge top-level metadata keys (e.g., raw_url, markdown, github_url) if nested under item
        if isinstance(data.get("item"), dict):
            merged = {**data, **raw_item}
            merged.pop("item", None)
        else:
            merged = raw_item
        item = _normalize_item(merged)

        # Fetch raw SKILL.md (or derived raw.githubusercontent.com SKILL.md / README.md) if markdown is empty
        if not item["markdown"]:
            raw_candidates: List[str] = []
            if item.get("raw_url"):
                raw_candidates.append(item["raw_url"])
            for cand in _derive_raw_md_candidates(item.get("github_url", "")):
                if cand not in raw_candidates:
                    raw_candidates.append(cand)
            for cand_url in raw_candidates[:3]:
                if is_allowed_outbound_url(cand_url):
                    fetched_md = await _safe_get_text(cand_url)
                    if fetched_md and fetched_md.strip():
                        item["markdown"] = fetched_md.strip()
                        item["raw_url"] = cand_url
                        item["gemini_prompt"] = _build_gemini_prompt(
                            name=item["name"],
                            slug=item["slug"],
                            category=item["category"],
                            github_url=item["github_url"],
                            markdown=item["markdown"],
                            description=item["description"],
                        )
                        break

        result = {"offline": False, "source": "claudeskills.info", "item": item}
        _cache_set(cache_key, result)
        return result
    except Exception:
        cache_data = _load_offline_cache()
        for raw in cache_data.get("items", []):
            if str(raw.get("slug") or "").lower() == clean_slug.lower():
                return {"offline": True, "source": "offline_cache", "item": _normalize_item(raw)}

        # Construct clean GitHub URL if slug follows owner/repo[/...] format
        fallback_gh, fallback_repo = _extract_github_url({}, clean_slug)
        fallback_name = clean_slug.split("/")[-1].replace("-", " ").replace("_", " ").title() or clean_slug
        fallback_desc = (
            f"Offline preview for {fallback_name}. Open the verified GitHub source to inspect or reconnect to fetch live SKILL.md."
            if fallback_gh
            else "Offline mode: live SKILL.md preview requires internet access to claudeskills.info."
        )
        fallback_md = (
            f"# {fallback_name}\n\n"
            + (f"Verified GitHub Source: {fallback_gh}\n\n" if fallback_gh else "")
            + "Offline fallback preview. Open the GitHub repository above or reconnect to load the live SKILL.md."
        )
        return {
            "offline": True,
            "source": "offline_cache",
            "item": {
                "slug": clean_slug,
                "name": fallback_name,
                "description": fallback_desc,
                "category": "general",
                "stars": 0,
                "installs": 0,
                "repo": fallback_repo,
                "github_url": fallback_gh,
                "raw_url": "",
                "author": fallback_repo.split("/")[0] if "/" in fallback_repo else "",
                "markdown": fallback_md,
                "gemini_prompt": _build_gemini_prompt(
                    name=fallback_name,
                    slug=clean_slug,
                    category="general",
                    github_url=fallback_gh,
                    markdown=fallback_md,
                    description=fallback_desc,
                ),
            },
        }
