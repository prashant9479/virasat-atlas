"""Identify a monument from a photograph."""
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from app.core.rate_limit import rate_limit
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services import entry_service, gemini_client, recognize

router = APIRouter(tags=["recognize"])


@router.post("/recognize", dependencies=[Depends(rate_limit("identify", 60, 60))])
async def recognize_photo(
    response: Response,
    photo: UploadFile = File(),
    consent: bool = Form(False),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Name the archive site a photo shows. The photo goes to Google Gemini and is not stored here."""
    response.headers["Cache-Control"] = "no-store"
    if not consent:
        raise HTTPException(422, "Confirm that you agree to send this photo to Google's AI service to be identified.")
    data = await entry_service.read_upload(photo, 6)
    extension = entry_service.verify_image(data)
    try:
        return await recognize.identify(db, data, extension)
    except gemini_client.GeminiError as error:
        raise HTTPException(503, f"{error} Try again later, or search the map by name instead.") from None
