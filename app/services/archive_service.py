"""Extract private archive text without altering the stored original."""
import logging
import time
import uuid

from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import and_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.archive import ArchiveDocument, ArchiveSourceUnit
from app.services import entry_service, gemini_ocr, ocr_service
from app.services.archive_formats import (
    PDF, SOURCE_KINDS, MAX_UNITS, MAX_EXTRACTED_CHARS, ExtractionError,
    extract_office, extract_pdf, office_type, pdf_text_layer, raster_page,
)

logger = logging.getLogger(__name__)
IMAGE_TYPES = {".jpg": "image/jpeg", ".png": "image/png"}
PROCESSING_LEASE_SECONDS = 300


def detect_media_type(data: bytes, filename: str = "") -> str:
    if data.startswith(b"%PDF-"):
        return PDF
    if media_type := office_type(data, filename):
        return media_type
    try:
        media_type = IMAGE_TYPES.get(entry_service.verify_image(data))
    except HTTPException:
        media_type = None
    if media_type is None:
        raise HTTPException(415, "Use PDF, JPEG, PNG, DOCX, PPTX or PPT.")
    return media_type


def extract_units(data: bytes, media_type: str, ocr_language: str | None) -> list[str]:
    language = ocr_language or "hin+eng"
    if media_type == PDF:
        units = extract_pdf(data, language)
    elif media_type in SOURCE_KINDS:
        units = extract_office(data, media_type)
    else:
        units = [ocr_service.run_ocr(data, language)]
    return finalize_units(units)


def finalize_units(units: list[str]) -> list[str]:
    units = [text.replace("\x00", "").strip() for text in units]
    if not any(units):
        raise ExtractionError("No text was found. For scans, check the image quality and OCR language.")
    if len(units) > MAX_UNITS or sum(map(len, units)) > MAX_EXTRACTED_CHARS:
        raise ExtractionError("The source exceeds the extraction limit.")
    return units


async def confidence_lines(data: bytes, media_type: str, language: str) -> dict[int, list[dict]]:
    """Per-line Tesseract confidence for images and scanned PDF pages, keyed by unit number."""
    if media_type in IMAGE_TYPES.values():
        return {1: await run_in_threadpool(ocr_service.run_ocr_lines, data, language)}
    if media_type == PDF:
        layer = await run_in_threadpool(pdf_text_layer, data)
        found: dict[int, list[dict]] = {}
        for number, text in enumerate(layer):
            if not text and len(found) < 12:
                page = await run_in_threadpool(raster_page, data, number)
                found[number + 1] = await run_in_threadpool(ocr_service.run_ocr_lines, page, language)
        return found
    return {}


async def extract_units_gemini(data: bytes, media_type: str, ocr_language: str | None) -> tuple[list[str], str]:
    """Like extract_units, but scanned pages are read by Gemini, one by one.

    A page Gemini cannot read (quota, network, empty answer) falls back to Tesseract. Returns the
    units and the engine that really did the reading: gemini, gemini+tesseract or tesseract.
    """
    language = ocr_language or "hin+eng"
    ai_pages = fallback_pages = 0

    async def read(image: bytes, mime: str) -> str:
        nonlocal ai_pages, fallback_pages
        try:
            text = await gemini_ocr.read_image(image, mime)
            ai_pages += 1
            return text
        except gemini_ocr.GeminiLoopError:
            # A dense page made the model loop. Read it in overlapping pieces, then join them.
            pieces = []
            for tile in await run_in_threadpool(gemini_ocr.split_tiles, image):
                try:
                    pieces.append(await gemini_ocr.read_image(tile, "image/png"))
                except gemini_ocr.GeminiOcrError:
                    continue
            if pieces:
                ai_pages += 1
                return "\n\n".join(pieces)
            fallback_pages += 1
            return await run_in_threadpool(ocr_service.run_ocr, image, language)
        except gemini_ocr.GeminiOcrError:
            fallback_pages += 1
            return await run_in_threadpool(ocr_service.run_ocr, image, language)

    if media_type == PDF:
        units = await run_in_threadpool(pdf_text_layer, data)
        scanned = [number for number, text in enumerate(units) if not text]
        if len(scanned) > gemini_ocr.MAX_PAGES:
            raise ExtractionError(f"AI reading handles up to {gemini_ocr.MAX_PAGES} scanned pages per file. Split the PDF and retry.")
        for number in scanned:
            units[number] = await read(await run_in_threadpool(raster_page, data, number), "image/png")
    elif media_type in SOURCE_KINDS:
        units = await run_in_threadpool(extract_office, data, media_type)
    else:
        units = [await read(data, media_type)]
    engine = "tesseract" if not ai_pages else "gemini+tesseract" if fallback_pages else "gemini"
    return finalize_units(units), engine


async def process_document(db: AsyncSession, document_id: uuid.UUID) -> None:
    """Acquire a bounded processing lease, then publish units in one transaction."""
    now = int(time.time())
    token = uuid.uuid4()
    claim = (
        update(ArchiveDocument)
        .where(
            ArchiveDocument.id == document_id,
            or_(
                ArchiveDocument.status.in_(("queued", "failed")),
                and_(ArchiveDocument.status == "processing", ArchiveDocument.retry_after <= now),
            ),
        )
        .values(
            status="processing",
            error=None,
            processing_token=token,
            retry_after=now + PROCESSING_LEASE_SECONDS,
        )
        .returning(ArchiveDocument.original, ArchiveDocument.media_type, ArchiveDocument.ocr_language,
                   ArchiveDocument.ocr_engine)
    )
    original = (await db.execute(claim)).one_or_none()
    await db.commit()
    if original is None:
        status = await db.scalar(select(ArchiveDocument.status).where(ArchiveDocument.id == document_id))
        if status is None:
            raise HTTPException(404, "Archive document not found.")
        if status == "needs_review":
            return
        raise HTTPException(409, "This document is already processing.")

    error = None
    units = []
    engine = original.ocr_engine
    try:
        if engine == "gemini":
            units, engine = await extract_units_gemini(original.original, original.media_type, original.ocr_language)
        else:
            units = await run_in_threadpool(extract_units, original.original, original.media_type, original.ocr_language)
            engine = "tesseract"
    except (ExtractionError, ocr_service.OcrUnavailable) as exc:
        error = str(exc)
    except Exception as exc:
        logger.warning("archive_extraction_failed id=%s type=%s", document_id, type(exc).__name__)
        error = "Text extraction failed. The original is still available for download and retry."

    finished = await db.execute(
        update(ArchiveDocument)
        .where(ArchiveDocument.id == document_id, ArchiveDocument.processing_token == token)
        .values(
            status="failed" if error else "needs_review",
            error=error,
            processing_token=None,
            retry_after=None,
            **({} if error else {"ocr_engine": engine}),
        )
    )
    if not finished.rowcount:
        raise HTTPException(409, "A newer attempt took over processing.")
    kind = SOURCE_KINDS.get(original.media_type, "image")
    confidences: dict[int, list[dict]] = {}
    if not error and engine == "tesseract":
        try:   # a second pass for per-line confidence; extraction never depends on it
            confidences = await confidence_lines(original.original, original.media_type, original.ocr_language or "hin+eng")
        except Exception:
            logger.info("archive_confidence_skipped id=%s", document_id)
    db.add_all(
        ArchiveSourceUnit(document_id=document_id, number=number, kind=kind, text=text,
                          confidence=confidences.get(number) or None)
        for number, text in enumerate(units, 1)
    )
    await db.commit()
