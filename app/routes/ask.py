"""Ask the archive: grounded answers with citations."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from app.core.rate_limit import rate_limit
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.site import Site
from app.services import ask as ask_service
from app.services import tagger, translation

router = APIRouter(tags=["ask"])


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    site: str | None = Field(default=None, max_length=120)   # a monument's id or readable name: answer from its records only

    @field_validator("question")
    @classmethod
    def plain_text(cls, value: str) -> str:
        if "\x00" in value or not value.strip():
            raise ValueError("Enter a plain-text question.")
        return value.strip()


async def find_site(db: AsyncSession, ref: str) -> Site:
    from app.routes.sites import site_slug
    try:
        site = await db.get(Site, uuid.UUID(ref))
    except ValueError:
        wanted = site_slug(ref)
        site = next((s for s in (await db.execute(select(Site))).scalars().all() if site_slug(s.name) == wanted), None)
    if site is None:
        raise HTTPException(404, "No monument with that name.")
    return site


@router.post("/ask", dependencies=[Depends(rate_limit("ask", 60, 60))])
async def ask(data: AskRequest, response: Response, db: AsyncSession = Depends(get_db)) -> dict:
    """Answer from public, reviewed records only. The answer is withheld unless it cites real passages."""
    response.headers["Cache-Control"] = "no-store"
    site = await find_site(db, data.site) if data.site else None
    result = await ask_service.answer(db, data.question, site)
    # An English question whose sources are in Hindi or Gujarati gets the English translation of each quote (cached by the translator).
    if result.get("language") == "en":
        for cited in (result.get("citations") or [])[:4]:
            text = cited.get("text") or ""
            if text and tagger.detect_language(text) != "en":
                try:
                    cited["translation"] = (await translation.to_english(text, "auto")).get("translation")
                except Exception:      # a budget limit or network trouble: show the quote without a translation
                    cited["translation"] = None
    return result
