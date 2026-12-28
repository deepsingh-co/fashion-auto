"""Proxy client for claudeskills.info public API with 1-hour cache, SSRF guard, ad stripping, and offline fallback."""

from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

from apps.api.config import EXPLORE_CACHE_PATH, is_allowed_outbound_url

CLAUDESKILLS_BASE = "https://claudeskills.info/api/v1"
CACHE_TTL_SECONDS = 3600  # 1 hour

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


async def _safe_get_json(url: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if not is_allowed_outbound_url(url):
        raise ValueError(f"Blocked outbound URL (not in SSRF allowlist): {url}")
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=False) as client:
        resp = await client.get(url, params=params, headers={"User-Agent": "RePlace-LocalStudio/2.0"})
        resp.raise_for_status()
        data = resp.json()
        return _strip_ads(data)


async def _safe_get_text(url: str) -> Optional[str]:
    if not is_allowed_outbound_url(url):
        return None
    try:
        async with httpx.AsyncClient(timeout=6.0, follow_redirects=False) as client:
            resp = await client.get(url, headers={"User-Agent": "RePlace-LocalStudio/2.0"})
            if resp.status_code == 200:
                return resp.text[:60000]
    except Exception:
        return None
    return None


def _normalize_item(raw: Dict[str, Any]) -> Dict[str, Any]:
    slug = str(raw.get("slug") or raw.get("id") or raw.get("name") or "").strip()
    name = str(raw.get("name") or raw.get("title") or slug).strip()
    desc = str(raw.get("description") or raw.get("summary") or "").strip()
    cat = raw.get("category") or raw.get("categories") or "general"
    if isinstance(cat, list):
        cat = cat[0] if cat else "general"
    stars = raw.get("stars") or raw.get("stargazers_count") or raw.get("star_count") or 0
    installs = raw.get("installs") or raw.get("install_count") or raw.get("downloads") or 0
    repo = str(raw.get("repo") or raw.get("repository") or raw.get("repo_url") or "").strip()
    github_url = str(raw.get("github_url") or raw.get("url") or raw.get("html_url") or "").strip()
    if not github_url and repo:
        github_url = repo if repo.startswith("https://") else f"https://github.com/{repo.lstrip('/')}"
    raw_md_url = str(raw.get("raw_url") or raw.get("skill_md_url") or raw.get("raw_skill_url") or "").strip()
    markdown = str(raw.get("markdown") or raw.get("content") or raw.get("skill_md") or "").strip()
    author = str(raw.get("author") or raw.get("owner") or "").strip()

    return {
        "slug": slug,
        "name": name,
        "description": desc,
        "category": str(cat),
        "stars": int(stars) if isinstance(stars, (int, float, str)) and str(stars).isdigit() else 0,
        "installs": int(installs) if isinstance(installs, (int, float, str)) and str(installs).isdigit() else 0,
        "repo": repo,
        "github_url": github_url,
        "raw_url": raw_md_url,
        "author": author,
        "markdown": markdown,
    }


async def fetch_explore_meta() -> Dict[str, Any]:
    cached = _cache_get("meta")
    if cached:
        return cached
    try:
        data = await _safe_get_json(f"{CLAUDESKILLS_BASE}/meta")
        # Normalize categories list cleanly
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
        # Graceful offline fallback to data/explore_cache.json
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

    try:
        data = await _safe_get_json(f"{CLAUDESKILLS_BASE}/items/{clean_slug}")
        raw_item = data.get("item") if isinstance(data.get("item"), dict) else data
        item = _normalize_item(raw_item)
        if not item["markdown"] and item.get("raw_url") and is_allowed_outbound_url(item["raw_url"]):
            fetched_md = await _safe_get_text(item["raw_url"])
            if fetched_md:
                item["markdown"] = fetched_md
        result = {"offline": False, "source": "claudeskills.info", "item": item}
        _cache_set(cache_key, result)
        return result
    except Exception:
        cache_data = _load_offline_cache()
        for raw in cache_data.get("items", []):
            if str(raw.get("slug") or "").lower() == clean_slug.lower():
                return {"offline": True, "source": "offline_cache", "item": _normalize_item(raw)}
        return {
            "offline": True,
            "source": "offline_cache",
            "item": {
                "slug": clean_slug,
                "name": clean_slug.replace("-", " ").title(),
                "description": "Offline mode: live SKILL.md preview requires internet access to claudeskills.info.",
                "category": "general",
                "stars": 0,
                "installs": 0,
                "repo": "",
                "github_url": "",
                "raw_url": "",
                "author": "",
                "markdown": f"# {clean_slug.replace('-', ' ').title()}\n\nOffline fallback preview. Reconnect to fetch live metadata from claudeskills.info.",
            },
        }
