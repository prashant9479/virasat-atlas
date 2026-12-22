"""Load a reference page of well-known facts about famous monuments, as approved and source-linked claims.

    python scripts/seed_reference_facts.py

Builds a small PDF (one page per monument, each fact on its own line), stores it as a source in Preserve, extracts its
text with the normal pipeline, and records each fact as an approved claim quoted exactly from the page. This gives
Ask, search and the knowledge graph more to work with.

Honest labelling: the page is a project-compiled summary of widely published facts (UNESCO World Heritage Centre
listings, Archaeological Survey of India). The approvals are a demo seed, not an independent scholarly review. Check any
fact against the cited sources before relying on it. Safe to re-run: an existing source is skipped.
"""
import asyncio
import hashlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pypdf import PdfWriter  # noqa: E402
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject  # noqa: E402
from sqlalchemy import select, update  # noqa: E402

from app.db.init_db import init_db  # noqa: E402
from app.db.session import AsyncSessionLocal, engine  # noqa: E402
from app.models.archive import ArchiveClaim, ArchiveDocument, ArchiveSourceUnit  # noqa: E402
from app.models.site import Site  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services import archive_service, claims  # noqa: E402

FILENAME = "virasat-reference-facts.pdf"
SOURCE = "Virasat Atlas reference notes, compiled from public information (UNESCO World Heritage Centre listings, Archaeological Survey of India)"
RIGHTS = "Project-compiled summary of public facts. Check against the cited sources before relying on it."
NOTE = "Demo seed: quoted exactly from the reference page. Not an independent scholarly review."

# (site name in the archive, [(fact, field category)]). Each fact is one line, ASCII only, so it can be quoted exactly.
FACTS = [
    ("Taj Mahal", [
        ("Shah Jahan built the Taj Mahal in Agra as a mausoleum for Mumtaz Mahal.", "history"),
        ("Construction of the Taj Mahal ran from about 1632 to 1653.", "history"),
        ("The Taj Mahal was inscribed as a UNESCO World Heritage Site in 1983.", "culture"),
    ]),
    ("Rani ki Vav", [
        ("Rani ki Vav in Patan was built in the 11th century by Queen Udayamati for her husband Bhimdev I.", "history"),
        ("Rani ki Vav was inscribed as a UNESCO World Heritage Site in 2014.", "culture"),
    ]),
    ("Modhera Sun Temple", [
        ("The Sun Temple at Modhera was built in 1026 to 1027 CE under King Bhima I of the Chaulukya dynasty.", "history"),
        ("The Sun Temple at Modhera is dedicated to Surya, the sun god.", "culture"),
    ]),
    ("Qutb Minar", [
        ("The Qutb Minar in Delhi is about 73 metres tall.", "architecture"),
        ("Construction of the Qutb Minar began in 1192 under Qutb ud-Din Aibak.", "history"),
        ("The Qutb Minar was inscribed as a UNESCO World Heritage Site in 1993.", "culture"),
    ]),
    ("Konark Sun Temple", [
        ("The Konark Sun Temple in Odisha was built in the 13th century under King Narasimhadeva I.", "history"),
        ("The Konark Sun Temple is designed as a giant chariot of the sun god with 24 wheels.", "architecture"),
        ("The Konark Sun Temple was inscribed as a UNESCO World Heritage Site in 1984.", "culture"),
    ]),
    ("Dholavira", [
        ("Dholavira in Kutch, Gujarat, is a Harappan city with an advanced system of water reservoirs.", "architecture"),
        ("Dholavira was inscribed as a UNESCO World Heritage Site in 2021.", "culture"),
    ]),
    ("Charminar", [
        ("The Charminar in Hyderabad was built in 1591 by Muhammad Quli Qutb Shah.", "history"),
    ]),
    ("Humayun's Tomb", [
        ("Humayun's Tomb in Delhi was commissioned by Bega Begum, the widow of Humayun.", "history"),
        ("Humayun's Tomb was inscribed as a UNESCO World Heritage Site in 1993.", "culture"),
    ]),
    ("Adalaj Stepwell", [
        ("The Adalaj Stepwell near Gandhinagar was completed in 1499 under Queen Rudabai.", "history"),
    ]),
    ("Sidi Saiyyed Mosque", [
        ("The Sidi Saiyyed Mosque in Ahmedabad is famous for its carved stone lattice windows.", "architecture"),
    ]),
    ("Somnath Temple", [
        ("The present Somnath Temple at Prabhas Patan was rebuilt and opened in 1951.", "history"),
    ]),
    ("Rajwada Palace", [
        ("Rajwada Palace in Indore was begun around 1747 under Malhar Rao Holkar of the Holkar dynasty.", "history"),
        ("Rajwada Palace has a seven-storey entrance facade blending Maratha, Mughal and European motifs.", "architecture"),
        ("The nearby Gopal Mandir in the Rajwada precinct was built in 1832 by Maharani Krishna Bai Holkar.", "history"),
    ]),
    ("Lal Bagh Palace", [
        ("Lal Bagh Palace in Indore was built between 1886 and 1921 along the bank of the Khan river.", "history"),
        ("Lal Bagh Palace features European neoclassical halls and entrance gates modelled on Buckingham Palace.", "architecture"),
    ]),
    ("Krishnapura Chhatris", [
        ("The Krishnapura Chhatris on the Khan river in Indore commemorate rulers of the Holkar dynasty.", "history"),
        ("The three-spired sandstone cenotaphs at Krishnapura showcase Maratha-style stone carving.", "architecture"),
    ]),
    ("Kanch Mandir", [
        ("Kanch Mandir in Indore was begun in 1903 by Sir Seth Hukumchand Jain.", "history"),
        ("The interior walls, pillars and ceilings of Kanch Mandir are inlaid with glass panels and mirrors.", "architecture"),
    ]),
    ("Phooti Kothi", [
        ("Phooti Kothi in southwest Indore was started around 1886 under Maharaja Shivaji Rao Holkar.", "history"),
        ("Construction of Phooti Kothi halted around 1902 before roofing, leaving an open-air sandstone shell.", "architecture"),
    ]),
    ("Deoguradia Shiva Temple", [
        ("Deoguradia Shiva Temple in southeast Indore has Paramara roots and was rebuilt by Ahilyabai Holkar.", "history"),
        ("A natural water spring flows through a carved stone Gomukh onto the sunken shrine at Deoguradia.", "architecture"),
    ]),
    ("Kajligarh Fort", [
        ("Kajligarh Fort near Simrol served as an 18th-century Holkar military watchpost over the Malwa ghat.", "history"),
    ]),
]


def build_pdf() -> bytes:
    writer = PdfWriter()
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    for site, facts in FACTS:
        page = writer.add_blank_page(width=612, height=792)
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        lines = [f"BT /F1 14 Tf 40 740 Td ({site}) Tj ET"]
        y = 700
        for fact, _kind in facts:
            safe = fact.replace("\\", "").replace("(", "").replace(")", "")
            lines.append(f"BT /F1 10 Tf 40 {y} Td ({safe}) Tj ET")
            y -= 24
        stream = DecodedStreamObject()
        stream.set_data("\n".join(lines).encode("ascii"))
        page.replace_contents(stream)
    with io.BytesIO() as out:
        writer.write(out)
        return out.getvalue()


async def main() -> None:
    await init_db()
    data = build_pdf()
    digest = hashlib.sha256(data).hexdigest()
    async with AsyncSessionLocal() as db:
        user = await db.scalar(select(User).where(User.email == "researcher@virasat.local"))
        if user is None:
            raise SystemExit("researcher@virasat.local is missing. Run scripts/seed.py first.")
        document = await db.scalar(select(ArchiveDocument).where(ArchiveDocument.uploaded_by == user.id, ArchiveDocument.sha256 == digest))
        if document is None:
            document = ArchiveDocument(uploaded_by=user.id, filename=FILENAME, media_type="application/pdf", size_bytes=len(data),
                                       sha256=digest, source=SOURCE, rights=RIGHTS, ocr_language="eng", original=data)
            db.add(document)
            await db.commit()
            await archive_service.process_document(db, document.id)
        have = set((await db.scalars(select(ArchiveClaim.statement).where(ArchiveClaim.document_id == document.id))).all())
        total = 0
        for number, (site_name, facts) in enumerate(FACTS, 1):
            unit = await db.get(ArchiveSourceUnit, (document.id, number))
            site = await db.scalar(select(Site).where(Site.name == site_name))
            if unit is None or site is None:
                print(f"  skipped {site_name!r}: " + ("page missing" if unit is None else "site not in the archive"))
                continue
            for fact, kind in facts:
                quoted = fact.replace("'", "’")   # the text extraction turns straight apostrophes into curly ones
                if quoted not in unit.text:
                    print(f"  skipped a fact: the extracted text no longer contains {fact!r}")
                    continue
                if quoted in have:
                    continue
                claim = ArchiveClaim(document_id=document.id, unit_number=number, site_id=site.id, feature=None, statement=quoted,
                                     excerpt=quoted, classification="source_fact", field_kind=kind, status="draft",
                                     public_original=True, revision=1)   # our own compiled page: safe to show as proof
                db.add(claim)
                await db.flush()
                claims.record_decision(db, claim, user.id)
                claim.status, claim.revision = "approved", 2
                claims.record_decision(db, claim, user.id, NOTE)
                total += 1
        # earlier runs kept this page private; it is our own compiled summary, so its page can be shown as proof
        await db.execute(update(ArchiveClaim).where(ArchiveClaim.document_id == document.id).values(public_original=True))
        await db.commit()
        print(f"{FILENAME}: {total} new approved claims ({len(FACTS)} monuments in the reference page)")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
