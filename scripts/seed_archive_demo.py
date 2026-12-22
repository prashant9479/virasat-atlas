"""Load two sample sources into Preserve so the pipeline can be shown end to end.

    python scripts/seed_archive_demo.py

- samples/hindi_sample.png: a project-made Hindi field-diary page about Rani ki Vav. It is OCR'd, and
  three claims quoted exactly from the OCR text are recorded as approved (reviewed revision history).
- samples/jama-masjid-plan-1866.jpg: a historical plan from the British Library collection. It is
  stored and OCR'd as a source only; the plan is a drawing, so OCR finds just its scale note.

Safe to re-run: a source that already exists for the researcher account is skipped. The decisions are
recorded as a demo seed, not as an independent scholarly review.
"""
import asyncio
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.db.init_db import init_db  # noqa: E402
from app.db.session import AsyncSessionLocal, engine  # noqa: E402
from app.models.archive import ArchiveClaim, ArchiveDocument, ArchiveSourceUnit, ArchiveUnitEdit  # noqa: E402
from app.models.site import Site  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services import archive_service, claims  # noqa: E402

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
NOTE = "Demo seed: quoted exactly from the sample scan. Not an independent scholarly review."

SOURCES = [
    dict(file="hindi_sample.png", ocr="hin+eng", source="Virasat Atlas sample: Hindi field-diary page",
         # The page's known transcription. If this machine's Tesseract reads it slightly differently, the unit
         # is corrected to it through the normal correction record, so the original OCR text is kept.
         reference="क्षेत्र डायरी - गुजरात विरासत\n\nरानी की वाव, पाटन\n\nसोलंकी काल की यह वाव सात मंज़िला है।\n"
                   "दीवारों पर विष्णु के अवतारों की मूर्तियाँ हैं।\nयहाँ पानी का संग्रह और पूजा दोनों होते थे।",
         rights="Project-made demo sample; free to share.", public_original=True, site="Rani ki Vav", claims=[
             ("सोलंकी काल की यह वाव सात मंज़िला है।", "history", "source_fact"),
             ("दीवारों पर विष्णु के अवतारों की मूर्तियाँ हैं।", "architecture", "source_fact"),
             ("यहाँ पानी का संग्रह और पूजा दोनों होते थे।", "culture", "source_fact"),
         ]),
    dict(file="jama-masjid-plan-1866.jpg", ocr="eng",
         source="British Library, Mechanical Curator collection, HMNTS 10057.f.17 (via Wikimedia Commons)",
         rights="No known copyright restrictions (1866 plan).", public_original=False, site=None, claims=[]),
]


async def main() -> None:
    await init_db()
    async with AsyncSessionLocal() as db:
        user = await db.scalar(select(User).where(User.email == "researcher@virasat.local"))
        if user is None:
            raise SystemExit("researcher@virasat.local is missing. Run scripts/seed.py first.")
        for item in SOURCES:
            data = (SAMPLES / item["file"]).read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            existing = await db.scalar(select(ArchiveDocument.id).where(
                ArchiveDocument.uploaded_by == user.id, ArchiveDocument.sha256 == digest))
            if existing:
                print(f"skip  {item['file']}: already loaded")
                continue
            document = ArchiveDocument(
                uploaded_by=user.id, filename=item["file"], media_type=archive_service.detect_media_type(data, item["file"]),
                size_bytes=len(data), sha256=digest, source=item["source"], rights=item["rights"],
                ocr_language=item["ocr"], original=data)
            db.add(document)
            await db.commit()
            await archive_service.process_document(db, document.id)
            unit = await db.get(ArchiveSourceUnit, (document.id, 1))
            print(f"added {item['file']}: OCR text {len(unit.text) if unit else 0} characters")
            if unit is not None and item.get("reference") and unit.text != item["reference"]:
                db.add(ArchiveUnitEdit(document_id=document.id, unit_number=1, editor_id=user.id, before=unit.text,
                                       after=item["reference"], note="Demo seed: set to the sample page's known transcription."))
                unit.original_text, unit.text, unit.confidence = unit.text, item["reference"], None
                await db.commit()
                print("  OCR differed slightly on this machine; corrected to the known transcription (original kept)")
            if not item["claims"] or unit is None:
                continue
            site = await db.scalar(select(Site).where(Site.name == item["site"]))
            if site is None:
                print(f"  site {item['site']!r} not found; no claims added")
                continue
            for excerpt, kind, classification in item["claims"]:
                if excerpt not in unit.text:
                    print(f"  skipped a claim: the OCR text no longer contains {excerpt!r}")
                    continue
                claim = ArchiveClaim(document_id=document.id, unit_number=1, site_id=site.id, feature=None,
                                     statement=excerpt, excerpt=excerpt, classification=classification, field_kind=kind,
                                     status="draft", public_original=False, revision=1)
                db.add(claim)
                await db.flush()
                claims.record_decision(db, claim, user.id)                      # revision 1: the draft
                claim.status, claim.public_original, claim.revision = "approved", item["public_original"], 2
                claims.record_decision(db, claim, user.id, NOTE)                # revision 2: the approval
            await db.commit()
            approved = (await db.scalars(select(ArchiveClaim).where(
                ArchiveClaim.document_id == document.id, ArchiveClaim.status == "approved"))).all()
            print(f"  {len(approved)} approved claim(s) linked to {site.name}")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
