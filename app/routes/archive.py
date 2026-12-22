"""Researcher-only Preserve workflow."""
import hashlib
import uuid
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from app.core.rate_limit import rate_limit
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.archive import ArchiveClaim, ArchiveDecision, ArchiveDocument, ArchiveSourceUnit, ArchiveUnitEdit
from app.models.user import User
from app.routes.deps import get_current_user
from app.schemas.archive import (ArchiveDetailOut, ArchiveDocumentOut, ArchiveSourceUnitOut, ClaimCreate, ClaimOut, ClaimReview,
                                 DecisionOut, PublicClaimOut, UnitCorrection, UnitEditOut)
from app.services import archive_service, claims, dates, entry_service, gemini_ocr, ocr_service, proof, tagger, translation


async def require_archivist(
    response: Response, user: User = Depends(get_current_user)
) -> User:
    if user.role not in {"researcher", "admin"}:
        raise HTTPException(403, "Preserve requires a researcher or admin account.")
    response.headers["Cache-Control"] = "no-store"
    return user


router = APIRouter(prefix="/archive", tags=["archive"], dependencies=[Depends(require_archivist)])
public_router = APIRouter(prefix="/claims", tags=["approved evidence"])


def check_ai_reading(rights: str | None, consent: bool, uses_ocr: bool) -> None:
    """AI reading sends page images to Google, so it needs configuration, recorded rights and consent."""
    if not gemini_ocr.configured():
        raise HTTPException(409, "AI reading is not set up on this server. Add GEMINI_API_KEY to .env and restart.")
    if not consent or not (rights or "").strip():
        raise HTTPException(422, "Record the source's rights and confirm permission to send its page images to Google's AI service.")
    if not uses_ocr:
        raise HTTPException(422, "AI reading applies to images and scanned PDFs. Word and slide files are read directly.")


async def archive_detail(db: AsyncSession, document_id: uuid.UUID) -> dict:
    rows = (
        await db.execute(
            select(ArchiveDocument, ArchiveSourceUnit)
            .outerjoin(ArchiveSourceUnit)
            .where(ArchiveDocument.id == document_id)
            .order_by(ArchiveSourceUnit.number)
        )
    ).all()
    if not rows:
        raise HTTPException(404, "Archive document not found.")
    return {"document": rows[0][0], "units": [unit for _, unit in rows if unit is not None]}


@router.get("", response_model=list[ArchiveDocumentOut])
async def list_documents(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    documents = await db.scalars(
        select(ArchiveDocument)
        .order_by(ArchiveDocument.created_at.desc(), ArchiveDocument.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return documents.all()


@router.post("", response_model=ArchiveDocumentOut, status_code=201, dependencies=[Depends(rate_limit("upload", 10, 60))])
async def upload_document(
    response: Response,
    file: UploadFile = File(),
    source: str | None = Form(None, max_length=500),
    rights: str | None = Form(None, max_length=500),
    ocr_language: str = Form("hin+eng"),
    ocr_engine: str = Form("tesseract"),
    ai_consent: bool = Form(False),
    user: User = Depends(require_archivist),
    db: AsyncSession = Depends(get_db),
):
    data = await entry_service.read_upload(file)
    media_type = await run_in_threadpool(archive_service.detect_media_type, data, file.filename or "")
    uses_ocr = media_type == archive_service.PDF or media_type in archive_service.IMAGE_TYPES.values()
    if uses_ocr and not ocr_service.valid_lang(ocr_language):
        raise HTTPException(422, "Choose a valid OCR language.")
    if any("\x00" in value for value in (source, rights) if value):
        raise HTTPException(422, "Source and rights must be plain text.")
    if ocr_engine not in {"tesseract", "gemini"}:
        raise HTTPException(422, "Choose standard reading or AI reading as the text reading engine.")
    if ocr_engine == "gemini":
        check_ai_reading(rights, ai_consent, uses_ocr)

    filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    filename = "".join(char for char in filename if char.isprintable()).strip()[:255]
    document = ArchiveDocument(
        uploaded_by=user.id,
        filename=filename or "archive-original",
        media_type=media_type,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        source=(source or "").strip() or None,
        rights=(rights or "").strip() or None,
        ocr_language=ocr_language if uses_ocr else None,
        ocr_engine=ocr_engine if uses_ocr else "tesseract",
        original=data,
    )
    duplicate = select(ArchiveDocument).where(
        ArchiveDocument.uploaded_by == document.uploaded_by,
        ArchiveDocument.sha256 == document.sha256,
    )
    db.add(document)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        existing = await db.scalar(duplicate)
        if existing is None:
            raise
        response.status_code = 200
        return existing
    return document


@router.get("/{document_id}", response_model=ArchiveDetailOut)
async def get_document(document_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    return await archive_detail(db, document_id)


@router.get("/{document_id}/timeline")
async def document_timeline(document_id: uuid.UUID, response: Response, db: AsyncSession = Depends(get_db)) -> dict:
    """Every date the source mentions, oldest first, each with the page it is on and the sentence around it."""
    response.headers["Cache-Control"] = "no-store"
    detail = await archive_detail(db, document_id)
    items = [{"text": unit.text, "key": unit.number, "unit_number": unit.number, "unit_kind": unit.kind}
             for unit in detail["units"] if unit.text]
    return {"document_id": str(document_id), "events": dates.timeline(items)}


@router.post("/{document_id}/process", response_model=ArchiveDetailOut, dependencies=[Depends(rate_limit("ocr", 10, 60))])
async def process_document(document_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    await archive_service.process_document(db, document_id)
    return await archive_detail(db, document_id)


@router.post("/{document_id}/reread", response_model=ArchiveDetailOut, dependencies=[Depends(rate_limit("ocr", 10, 60))])
async def reread_document(
    document_id: uuid.UUID, ai_consent: bool = Form(False), db: AsyncSession = Depends(get_db),
):
    """Read an already-saved source again with Gemini. Refused once claims quote its current text."""
    document = await db.get(ArchiveDocument, document_id)
    if document is None:
        raise HTTPException(404, "Archive document not found.")
    if document.status == "processing":
        raise HTTPException(409, "This document is already processing.")
    if await db.scalar(select(func.count()).select_from(ArchiveClaim).where(ArchiveClaim.document_id == document_id)):
        raise HTTPException(409, "This source already has claims that quote its text. Re-reading would replace that text.")
    uses_ocr = document.media_type == archive_service.PDF or document.media_type in archive_service.IMAGE_TYPES.values()
    check_ai_reading(document.rights, ai_consent, uses_ocr)
    await db.execute(delete(ArchiveSourceUnit).where(ArchiveSourceUnit.document_id == document_id))
    await db.execute(update(ArchiveDocument).where(ArchiveDocument.id == document_id).values(
        status="queued", error=None, ocr_engine="gemini", processing_token=None, retry_after=None))
    await db.commit()
    await archive_service.process_document(db, document_id)
    return await archive_detail(db, document_id)


@router.get("/{document_id}/original")
async def download_original(document_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    original = (
        await db.execute(
            select(ArchiveDocument.filename, ArchiveDocument.media_type, ArchiveDocument.original)
            .where(ArchiveDocument.id == document_id)
        )
    ).one_or_none()
    if original is None:
        raise HTTPException(404, "Archive document not found.")
    return original_response(*original)


def original_response(filename: str, media_type: str, data: bytes) -> Response:
    return Response(
        data,
        media_type=media_type,
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename, safe='')}",
        },
    )


@router.get("/{document_id}/preview")
async def preview_original(document_id: uuid.UUID, unit: int = Query(1, ge=1), db: AsyncSession = Depends(get_db)):
    row = (await db.execute(select(ArchiveDocument.media_type, ArchiveDocument.original)
                           .where(ArchiveDocument.id == document_id))).one_or_none()
    if row is None:
        raise HTTPException(404, "Source not found.")
    media_type, data = row
    if media_type in {"image/png", "image/jpeg"} and unit == 1:
        return Response(data, media_type=media_type, headers={"Cache-Control": "no-store"})
    if media_type != "application/pdf":
        raise HTTPException(422, "Visual previews support PDF pages and images. Download the original for other formats.")
    source_unit = await db.get(ArchiveSourceUnit, (document_id, unit))
    if source_unit is None:
        raise HTTPException(404, "Extracted page not found.")
    from app.services.archive_formats import raster_page
    try:
        preview = await run_in_threadpool(raster_page, data, unit - 1)
    except Exception:
        raise HTTPException(422, "This page could not be rendered. Download the original to inspect it.") from None
    return Response(preview, media_type="image/png", headers={"Cache-Control": "no-store"})


@router.get("/{document_id}/units/{number}/translation", dependencies=[Depends(rate_limit("ai", 30, 60))])
async def unit_translation(
    document_id: uuid.UUID, number: int, engine: Literal["free", "gemini"] = "free", consent: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """English translation of one extracted page, slide or section (researchers only).

    The free service is the default. engine=gemini sends the text to Google, so it needs the source's rights
    recorded and consent=true."""
    unit = await db.get(ArchiveSourceUnit, (document_id, number))
    if unit is None:
        raise HTTPException(404, "Extracted source unit not found.")
    if engine == "gemini":
        rights = await db.scalar(select(ArchiveDocument.rights).where(ArchiveDocument.id == document_id))
        if not gemini_ocr.configured():
            raise HTTPException(409, "AI reading is not set up on this server. Add GEMINI_API_KEY to .env and restart.")
        if not consent or not (rights or "").strip():
            raise HTTPException(422, "Record the source's rights and confirm permission to send this text to Google's AI service.")
    return await translation.to_english(unit.text, engine)


@router.patch("/{document_id}/units/{number}", response_model=ArchiveSourceUnitOut)
async def correct_unit(
    document_id: uuid.UUID, number: int, data: UnitCorrection,
    user: User = Depends(require_archivist), db: AsyncSession = Depends(get_db),
):
    """Correct the extracted text of one unit. The first extraction is kept, every change is recorded, and a
    correction is refused if it would remove text that an existing claim quotes."""
    status = await db.scalar(select(ArchiveDocument.status).where(ArchiveDocument.id == document_id))
    if status is None:
        raise HTTPException(404, "Archive document not found.")
    if status != "needs_review":
        raise HTTPException(409, "Only a source that has been extracted can be corrected.")
    unit = await db.get(ArchiveSourceUnit, (document_id, number))
    if unit is None:
        raise HTTPException(404, "Extracted source unit not found.")
    new_text = data.text.replace("\r\n", "\n").strip()
    if not new_text:
        raise HTTPException(422, "The corrected text cannot be empty.")
    if new_text == unit.text:
        return unit
    quoted = await db.execute(select(ArchiveClaim.statement, ArchiveClaim.excerpt).where(
        ArchiveClaim.document_id == document_id, ArchiveClaim.unit_number == number))
    for statement, excerpt in quoted.all():
        if excerpt not in new_text:
            raise HTTPException(409, f"This correction would remove text quoted by a claim: \u201c{statement[:50]}\u201d. "
                                     "Review or reject that claim first.")
    db.add(ArchiveUnitEdit(document_id=document_id, unit_number=number, editor_id=user.id,
                           before=unit.text, after=new_text, note=(data.note or "").strip() or None))
    if unit.original_text is None:
        unit.original_text = unit.text
    unit.text, unit.confidence = new_text, None      # the line confidences described the old text
    await db.commit()
    return unit


@router.get("/{document_id}/units/{number}/edits", response_model=list[UnitEditOut])
async def unit_edits(document_id: uuid.UUID, number: int, db: AsyncSession = Depends(get_db)):
    return (await db.scalars(select(ArchiveUnitEdit).where(
        ArchiveUnitEdit.document_id == document_id, ArchiveUnitEdit.unit_number == number
    ).order_by(ArchiveUnitEdit.created_at.desc()))).all()


@router.get("/{document_id}/claims", response_model=list[ClaimOut])
async def list_claims(document_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    return (await db.scalars(select(ArchiveClaim).where(
        ArchiveClaim.document_id == document_id
    ).order_by(ArchiveClaim.unit_number, ArchiveClaim.id))).all()


@router.post("/{document_id}/claims", response_model=ClaimOut, status_code=201)
async def create_claim(
    document_id: uuid.UUID, data: ClaimCreate,
    user: User = Depends(require_archivist), db: AsyncSession = Depends(get_db),
):
    await claims.validate_evidence(db, document_id, data.unit_number, data)
    claim = ArchiveClaim(
        document_id=document_id, **data.model_dump(), status="draft", public_original=False, revision=1,
    )
    db.add(claim)
    await db.flush()
    claims.record_decision(db, claim, user.id)
    await db.commit()
    return claim


@router.patch("/claims/{claim_id}", response_model=ClaimOut)
async def review_claim(
    claim_id: uuid.UUID, data: ClaimReview,
    user: User = Depends(require_archivist), db: AsyncSession = Depends(get_db),
):
    claim = await db.get(ArchiveClaim, claim_id)
    if claim is None:
        raise HTTPException(404, "Claim not found.")
    await claims.validate_evidence(db, claim.document_id, claim.unit_number, data)
    if data.public_original:
        rights = await db.scalar(select(ArchiveDocument.rights).where(ArchiveDocument.id == claim.document_id))
        if data.status != "approved" or not rights:
            raise HTTPException(422, "Record the source rights and approve the claim to share the original.")
    result = await db.execute(
        update(ArchiveClaim)
        .where(ArchiveClaim.id == claim_id, ArchiveClaim.revision == data.revision)
        .values(**data.model_dump(exclude={"note", "revision"}), revision=data.revision + 1)
        .returning(ArchiveClaim)
        .execution_options(populate_existing=True)
    )
    updated = result.scalar_one_or_none()
    if updated is None:
        raise HTTPException(409, "This claim changed. Refresh the library and try again.")
    claims.record_decision(db, updated, user.id, data.note)
    await db.commit()
    return updated


@router.get("/claims/{claim_id}/history", response_model=list[DecisionOut])
async def claim_history(claim_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    return (await db.scalars(select(ArchiveDecision).where(
        ArchiveDecision.claim_id == claim_id
    ).order_by(ArchiveDecision.revision.desc()))).all()


@public_router.get("", response_model=list[PublicClaimOut])
async def list_public_claims(
    response: Response, site_id: uuid.UUID, feature: str | None = Query(None, max_length=30),
    db: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    stmt = claims.public_claims().where(ArchiveClaim.site_id == site_id).order_by(ArchiveClaim.id).limit(100)
    if feature:
        stmt = stmt.where(ArchiveClaim.feature == feature)
    rows = await db.execute(stmt)
    return [claims.public_output(row) for row in rows]


@public_router.get("/{claim_id}", response_model=PublicClaimOut)
async def read_public_claim(
    response: Response, claim_id: uuid.UUID, db: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    row = (await db.execute(claims.public_claims().where(ArchiveClaim.id == claim_id))).one_or_none()
    if row is None:
        raise HTTPException(404, "Approved claim not found.")
    return claims.public_output(row)


async def _public_page(db: AsyncSession, claim_id: uuid.UUID):
    """The approved claim and its page, only when the researcher made the original public. Otherwise None."""
    row = (await db.execute(
        select(ArchiveClaim, ArchiveDocument.media_type, ArchiveDocument.ocr_language, ArchiveDocument.filename,
               ArchiveSourceUnit.kind, ArchiveSourceUnit.confidence, ArchiveDocument.source, ArchiveDocument.rights)
        .join(ArchiveDocument, ArchiveDocument.id == ArchiveClaim.document_id)
        .join(ArchiveSourceUnit, (ArchiveSourceUnit.document_id == ArchiveClaim.document_id)
              & (ArchiveSourceUnit.number == ArchiveClaim.unit_number))
        .where(ArchiveClaim.id == claim_id, ArchiveClaim.status == "approved"))).one_or_none()
    if row is None:
        raise HTTPException(404, "Approved claim not found.")
    return row


@public_router.get("/{claim_id}/proof")
async def claim_proof(claim_id: uuid.UUID, response: Response, db: AsyncSession = Depends(get_db)) -> dict:
    """Where the fact comes from: the page, the highlighted line or lines, how sure the reading was, and when it
    was approved. The page and highlight are given only when the original is public; a private source shows none."""
    response.headers["Cache-Control"] = "no-store"
    claim, media_type, ocr_language, filename, unit_kind, stored, source, rights = await _public_page(db, claim_id)
    approved_at = await db.scalar(select(ArchiveDecision.created_at).where(
        ArchiveDecision.claim_id == claim_id, ArchiveDecision.status == "approved").order_by(ArchiveDecision.revision.desc()))
    result = {"claim_id": str(claim_id), "public_original": claim.public_original, "unit_kind": unit_kind,
              "unit_number": claim.unit_number, "approved_at": approved_at.isoformat() if approved_at else None,
              "page_url": None, "highlight": [], "matched_text": None, "match_score": None, "line_confidence": None,
              "needs_translation": False, "document": None, "source": None, "rights": None, "quote": None, "read_by": None, "text_area": None}
    if not claim.public_original:
        return result
    result.update(document=filename, source=source, rights=rights, quote=claim.excerpt)
    # the English translation is slow (an AI call), so the page asks for it separately and shows the proof at once
    result["needs_translation"] = tagger.detect_language(claim.excerpt) != "en"
    if media_type not in {"application/pdf", "image/png", "image/jpeg"}:
        return result
    result["page_url"] = f"/api/v1/claims/{claim_id}/page"
    data = await db.scalar(select(ArchiveDocument.original).where(ArchiveDocument.id == claim.document_id))
    try:
        lines = await run_in_threadpool(proof.page_lines, (claim.document_id, claim.unit_number), media_type, data,
                                        claim.unit_number, ocr_language, stored)
    except Exception:          # OCR not installed or the page cannot be read: show the page without a highlight
        return result
    # how the words were read: a PDF's own text layer is exact; a scan was read by text recognition (OCR)
    has_stored_boxes = bool(stored) and all(isinstance(x, dict) and x.get("box") for x in stored)
    result["read_by"] = "pdf_text" if media_type == "application/pdf" and not has_stored_boxes else "ocr"
    found = proof.locate(claim.excerpt, lines)
    picked = [lines[i] for i in found["indices"]]
    boxes = [line["box"] for line in lines if line.get("box")]
    if boxes:
        result["text_area"] = [round(min(b[1] for b in boxes), 4), round(max(b[1] + b[3] for b in boxes), 4)]
    result.update(match_score=found["score"], highlight=[line["box"] for line in picked],
                  matched_text=" ".join(line.get("text", "") for line in picked) or None)
    confidences = [line["conf"] for line in picked if isinstance(line.get("conf"), (int, float))]
    if confidences:
        result["line_confidence"] = round(sum(confidences) / len(confidences))
    return result


@public_router.get("/{claim_id}/translation")
async def claim_translation(claim_id: uuid.UUID, response: Response, db: AsyncSession = Depends(get_db)) -> dict:
    """English translation of a public quote in Hindi or Gujarati (cached by the translator)."""
    response.headers["Cache-Control"] = "no-store"
    claim, *_ = await _public_page(db, claim_id)
    if not claim.public_original or tagger.detect_language(claim.excerpt) == "en":
        return {"translation": None}
    try:
        return {"translation": (await translation.to_english(claim.excerpt, "auto")).get("translation")}
    except Exception:          # a budget limit or network trouble: no translation, never an error page
        return {"translation": None}


@public_router.get("/{claim_id}/page")
async def claim_page(claim_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """The page an approved fact comes from, as an image. Only for originals the researcher made public."""
    claim, media_type, *_ = await _public_page(db, claim_id)
    if not claim.public_original:
        raise HTTPException(404, "This original is not public.")
    data = await db.scalar(select(ArchiveDocument.original).where(ArchiveDocument.id == claim.document_id))
    headers = {"Cache-Control": "public, max-age=3600"}
    if media_type in {"image/png", "image/jpeg"} and claim.unit_number == 1:
        return Response(data, media_type=media_type, headers=headers)
    if media_type != "application/pdf":
        raise HTTPException(404, "No page image for this kind of source.")
    from app.services.archive_formats import raster_page
    try:
        image = await run_in_threadpool(raster_page, data, claim.unit_number - 1)
    except Exception:
        raise HTTPException(404, "This page could not be rendered.") from None
    return Response(image, media_type="image/png", headers=headers)


@public_router.get("/{claim_id}/original")
async def public_original(claim_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    original = (await db.execute(
        select(ArchiveDocument.filename, ArchiveDocument.media_type, ArchiveDocument.original)
        .join(ArchiveClaim, ArchiveClaim.document_id == ArchiveDocument.id)
        .where(ArchiveClaim.id == claim_id, ArchiveClaim.status == "approved",
               ArchiveClaim.public_original.is_(True))
    )).one_or_none()
    if original is None:
        raise HTTPException(404, "Public original not found.")
    return original_response(*original)
