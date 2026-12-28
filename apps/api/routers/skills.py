"""GET /api/skills & POST /api/skills/import."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from apps.api.config import get_github_repo_url
from apps.api.services.skills_catalog import import_community_skill, list_all_skills

router = APIRouter(prefix="/api/skills", tags=["skills"])


class SkillImportPayload(BaseModel):
    slug: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=120)
    markdown: str = Field(default="")
    repo: str = Field(default="")


@router.get("")
def get_skills():
    skills = list_all_skills()
    local_count = sum(1 for s in skills if s.get("installed_locally"))
    return {
        "status": "ok",
        "total": len(skills),
        "local_count": local_count,
        "github_repo_url": get_github_repo_url(),
        "skills": skills,
    }


@router.post("/import")
def post_skill_import(payload: SkillImportPayload):
    try:
        result = import_community_skill(
            slug=payload.slug,
            name=payload.name,
            markdown=payload.markdown,
            repo=payload.repo,
        )
        return result
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
