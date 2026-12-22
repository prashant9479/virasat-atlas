"""Knowledge graph of the archive."""
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services import graph

router = APIRouter(tags=["graph"])


@router.get("/graph")
async def knowledge_graph(
    response: Response,
    state: str | None = Query(default=None, max_length=60),
    limit: int = Query(default=150, ge=1, le=graph.MAX_SITES),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Sites, periods, types, states, themes and approved claims, with an evidence status on every edge."""
    response.headers["Cache-Control"] = "no-store"
    return await graph.build(db, state, limit)
