"""Field entry endpoints. Submission is open: the capture form has no login."""
import uuid
from typing import Literal, get_args

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.entry import Entry
from app.models.entry_image import EntryImage
from app.models.site import Site
from app.models.user import User
from app.routes.archive import require_archivist
from app.schemas.heritage import EntryKind, EntryList, EntryOut
from app.services import entry_service, site_service, translation

router = APIRouter(prefix="/entries", tags=["entries"])


@router.post("", response_model=EntryOut, status_code=201)
async def create_entry(
    title: str = Form(min_length=1, max_length=300),
    body: str = Form(default="", max_length=50000),
    kind: str = Form(default="journal"),
    author: str | None = Form(default=None),
    site_id: str | None = Form(default=None),
    lat: str | None = Form(default=None),
    lng: str | None = Form(default=None),
    state: str | None = Form(default=None, max_length=60),
    image: UploadFile | None = File(default=None),
    db: AsyncSession = Depends(get_db),
) -> EntryOut:
    """Ingest a field entry (multipart form).

    The text is auto-tagged. Without site_id but with lat/lng, the entry is attached
    to the nearest site within 2 km; `auto_attached` in the response says so.
    """
    return await entry_service.create_entry(
        db,
        title=title,
        body=body,
        kind=kind,
        author=author,
        site_id=site_id,
        lat=lat,
        lng=lng,
        image=image,
        state=state,
    )


@router.get("", response_model=EntryList)
async def list_entries(
    state: str | None = Query(default=None, max_length=60),
    unattached: bool = False,
    db: AsyncSession = Depends(get_db),
) -> EntryList:
    """Entries, newest first. `unattached=true` returns only located entries with no site."""
    return await entry_service.list_entries(db, state, unattached)


@router.get("/{entry_id}/translation")
async def entry_translation(
    entry_id: uuid.UUID, response: Response, engine: Literal["auto", "free", "gemini"] = "auto",
    db: AsyncSession = Depends(get_db),
) -> dict:
    """English translation of a Hindi or Gujarati entry. Only stored, public entry text is translated."""
    entry = await entry_service.get_entry(db, entry_id)
    response.headers["Cache-Control"] = "no-store"
    return await translation.to_english(entry.body, engine)


@router.get("/{entry_id}", response_model=EntryOut)
async def get_entry(entry_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> EntryOut:
    """One entry by id."""
    return await entry_service.get_entry(db, entry_id)


class EntryUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    body: str | None = Field(default=None, max_length=50000)
    kind: Literal["journal", "photo", "document", "folklore", "ocr"] | None = None
    author: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=60)
    site_id: uuid.UUID | None = None
    clear_site: bool = False


@router.patch("/{entry_id}", response_model=EntryOut)
async def update_entry(
    entry_id: uuid.UUID,
    data: EntryUpdate,
    _: User = Depends(require_archivist),
    db: AsyncSession = Depends(get_db),
) -> EntryOut:
    """Edit a field entry (researchers only) and re-index search."""
    entry = await db.get(Entry, entry_id)
    if entry is None:
        raise HTTPException(404, "Entry not found.")
    if data.title is not None:
        title = data.title.strip()
        if not title:
            raise HTTPException(422, "Title cannot be empty.")
        entry.title = title
    if data.body is not None:
        entry.body = data.body.strip()
    if data.kind is not None:
        if data.kind not in get_args(EntryKind):
            raise HTTPException(422, "Invalid entry kind.")
        entry.kind = data.kind
    if data.author is not None:
        entry.author = data.author.strip() or None
    if data.clear_site:
        entry.site_id = None
    elif data.site_id is not None:
        site = await db.get(Site, data.site_id)
        if site is None:
            raise HTTPException(404, "Target site not found.")
        entry.site_id = site.id
        if data.state is None:
            entry.state = site.state
    if data.state is not None:
        entry.state = await site_service.canonical_state(db, data.state) if data.state.strip() else None

    if data.title is not None or data.body is not None:
        tags = await entry_service._tags_for(f"{entry.title}\n\n{entry.body}".strip())
        entry.language = tags.language
        entry.tags = tags.model_dump()

    await db.commit()
    await db.refresh(entry)
    await site_service.reindex(db)
    return entry_service.entry_out(entry)


@router.delete("/{entry_id}", status_code=204)
async def delete_entry(
    entry_id: uuid.UUID,
    _: User = Depends(require_archivist),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a field entry and any uploaded photo (researchers only)."""
    entry = await db.get(Entry, entry_id)
    if entry is None:
        raise HTTPException(404, "Entry not found.")
    image_name = entry.image_path
    await db.delete(entry)
    if image_name:
        await db.execute(delete(EntryImage).where(EntryImage.name == image_name))
    await db.commit()
    await site_service.reindex(db)
    return Response(status_code=204)
