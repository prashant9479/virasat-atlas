"""Semantic search over sites and field entries."""
import unicodedata

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import false, func, select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.archive import ArchiveClaim
from app.models.site import Site
from app.schemas.heritage import SearchResponse, SearchResult, SiteType
from app.services import tagger
from app.services import search_rank
from app.services.search_index import index, normalize, tokenize
from app.utils.states import state_key

router = APIRouter(tags=["search"])


@router.get("/search", response_model=SearchResponse)
async def search(
    response: Response,
    q: str = Query(min_length=1, max_length=200),
    k: int = Query(default=10, ge=1, le=50),
    state: str | None = Query(default=None, max_length=60),
    site_type: SiteType | None = Query(default=None, alias="type"),
    era: str | None = Query(default=None, max_length=50),
    feature: str | None = Query(default=None, max_length=30),
    db: AsyncSession = Depends(get_db),
) -> SearchResponse:
    """Hybrid word and character TF-IDF search; handles Hindi, Gujarati and typos."""
    query = unicodedata.normalize("NFC", q).strip()
    if not query:
        return SearchResponse(query=q, results=[])
    response.headers["Cache-Control"] = "no-store"
    stmt = (
        select(ArchiveClaim, Site)
        .join(Site, Site.id == ArchiveClaim.site_id)
        # Every word must appear somewhere in the claim, its feature or its site name, in any order,
        # so "stone pillars courtyard" finds a claim that mentions all three words.
        .where(ArchiveClaim.status == "approved",
               *[or_(func.lower(ArchiveClaim.statement).contains(word, autoescape=True),
                     func.lower(ArchiveClaim.feature).contains(word, autoescape=True),
                     func.lower(Site.name).contains(word, autoescape=True))
                 for word in search_rank.significant(tokenize(normalize(query)))[:8]])
        .order_by(ArchiveClaim.id)
        .limit(k)
    )
    if not search_rank.significant(tokenize(normalize(query))):
        stmt = stmt.where(false())   # nothing searchable in the query: no claims, rather than every claim
    if region := state_key(state):
        stmt = stmt.where(func.lower(Site.state) == region)
    if site_type:
        stmt = stmt.where(Site.site_type == site_type)
    if era:
        stmt = stmt.where(Site.era == era)
    if feature:
        stmt = stmt.where(ArchiveClaim.feature == feature)
    claims = [
        SearchResult(
            kind="claim", id=claim.id, site_id=site.id, title=f"Approved claim · {site.name}",
            snippet=claim.statement, score=1.0, lat=site.lat, lng=site.lng,
            language=tagger.detect_language(claim.statement),
        )
        for claim, site in (await db.execute(stmt))
    ]
    results = []
    if not feature:
        hits = index.search(query, len(index._state.docs) if (site_type or era) else k, region=state)
        if site_type or era:
            allowed = select(Site.id)
            if site_type:
                allowed = allowed.where(Site.site_type == site_type)
            if era:
                allowed = allowed.where(Site.era == era)
            ids = {str(value) for value in (await db.scalars(allowed)).all()}
            hits = [hit for hit in hits if str(hit["site_id"]) in ids]
        results.extend(SearchResult(**hit) for hit in hits)
    # A query that is a monument's own name lists the monument first, then the approved claims about it.
    # Any other query (a sentence, a topic) keeps the claims that match it first.
    named = any(hit.exact for hit in results)
    return SearchResponse(query=q, results=((results + claims) if named else (claims + results))[:k])
