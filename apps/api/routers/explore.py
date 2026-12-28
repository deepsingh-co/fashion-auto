"""GET /api/explore/* — Safe proxy to claudeskills.info public API with offline fallback."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from apps.api.services.explore_proxy import (
    fetch_explore_item,
    fetch_explore_meta,
    search_explore_skills,
)

router = APIRouter(prefix="/api/explore", tags=["explore"])


@router.get("/meta")
async def get_explore_meta():
    return await fetch_explore_meta()


@router.get("/search")
async def get_explore_search(
    q: str = Query(default="", max_length=120),
    category: str = Query(default="", max_length=80),
    sort: str = Query(default="stars"),
    limit: int = Query(default=24, ge=1, le=60),
    offset: int = Query(default=0, ge=0, le=5000),
):
    return await search_explore_skills(q=q, category=category, sort=sort, limit=limit, offset=offset)


@router.get("/item/{slug:path}")
async def get_explore_item(slug: str):
    if ".." in slug or "\\" in slug or slug.startswith("/"):
        raise HTTPException(status_code=400, detail="Invalid skill slug.")
    return await fetch_explore_item(slug)
