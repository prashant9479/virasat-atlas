import hashlib
import io
import uuid
from pathlib import Path
from zipfile import ZipFile

import pytest
from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from sqlalchemy import update

from app.core.security import hash_password
from app.db.session import AsyncSessionLocal
from app.models.archive import ArchiveDocument
from app.models.user import User
from app.services import ocr_service

ARCHIVE = "/api/v1/archive"
SCAN = Path(__file__).resolve().parents[1] / "samples" / "hindi_sample.png"


@pytest.fixture(scope="module")
def researcher_headers(client):
    email = "researcher@virasat.local"
    password = "archive-test-password"

    async def create_researcher():
        async with AsyncSessionLocal() as db:
            db.add(User(name="Archive Researcher", email=email, hashed_password=hash_password(password), role="researcher"))
            await db.commit()

    client.portal.call(create_researcher)
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/v1/user/me", headers=headers).json()["role"] == "researcher"
    return headers


@pytest.fixture
def text_pdf():
    writer = PdfWriter()
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    for text in ("PrivateArchiveFixture Entry", "PrivateArchiveFixture Hall"):
        page = writer.add_blank_page(width=240, height=240)
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        })
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 20 200 Td ({text}) Tj ET".encode("ascii"))
        page.replace_contents(stream)
    with io.BytesIO() as output:
        writer.write(output)
        return output.getvalue()


def test_archive_pdf_stays_private_and_keeps_page_references(client, researcher_headers, auth_headers, text_pdf):
    upload = client.post(
        ARCHIVE, headers=researcher_headers, files={"file": ("hall.pdf", text_pdf)},
        data={"source": "Test collection", "rights": "Local fixture"},
    )
    assert upload.status_code == 201
    document = upload.json()
    path = f"{ARCHIVE}/{document['id']}"
    assert document["status"] == "queued"
    assert document["sha256"] == hashlib.sha256(text_pdf).hexdigest()
    assert document["source"] == "Test collection"
    assert document["rights"] == "Local fixture"

    assert client.get(ARCHIVE).status_code == 401
    assert client.get(path, headers=auth_headers).status_code == 403
    assert client.get(f"{path}/original").status_code == 401
    assert client.get(f"{path}/original", headers=auth_headers).status_code == 403
    assert client.post(f"{path}/process", headers=auth_headers).status_code == 403
    assert client.get("/media/hall.pdf").status_code == 404

    processed = client.post(f"{path}/process", headers=researcher_headers)
    assert processed.status_code == 200
    assert processed.json()["document"]["status"] == "needs_review"
    assert processed.json()["units"] == [
        {"number": 1, "kind": "page", "text": "PrivateArchiveFixture Entry"},
        {"number": 2, "kind": "page", "text": "PrivateArchiveFixture Hall"},
    ]
    assert client.post(f"{path}/process", headers=researcher_headers).json() == processed.json()
    original = client.get(f"{path}/original", headers=researcher_headers)
    assert original.headers["cache-control"] == "no-store"
    assert original.headers["content-disposition"].startswith("attachment")
    assert original.content == text_pdf
    assert client.get(f"{path}/preview").status_code == 401
    preview = client.get(f"{path}/preview?unit=2", headers=researcher_headers)
    assert preview.status_code == 200 and preview.content.startswith(b'\x89PNG\r\n\x1a\n')
    assert preview.headers['cache-control'] == 'no-store'
    assert client.get(f"{path}/preview?unit=3", headers=researcher_headers).status_code == 404
    results = client.get("/api/v1/search?q=PrivateArchiveFixture").json()["results"]
    assert all("PrivateArchiveFixture" not in hit["title"] for hit in results)

    duplicate = client.post(ARCHIVE, headers=researcher_headers, files={"file": ("renamed.pdf", text_pdf)})
    assert duplicate.status_code == 200
    assert duplicate.json()["id"] == document["id"]
    assert duplicate.json()["filename"] == "hall.pdf"


def test_archive_image_failure_can_retry_from_original(client, researcher_headers, monkeypatch):
    original = SCAN.read_bytes()
    upload = client.post(
        ARCHIVE, headers=researcher_headers, files={"file": ("scan.png", original)},
        data={"ocr_language": "hin"},
    )
    assert upload.status_code == 201
    path = f"{ARCHIVE}/{upload.json()['id']}"

    def missing_ocr(data, language):
        raise ocr_service.OcrUnavailable("Hindi OCR language data is unavailable.")

    monkeypatch.setattr(ocr_service, "run_ocr", missing_ocr)
    failed = client.post(f"{path}/process", headers=researcher_headers).json()
    assert failed["document"]["status"] == "failed"
    assert "language data" in failed["document"]["error"]
    assert failed["units"] == []
    assert client.get(f"{path}/original", headers=researcher_headers).content == original

    def working_ocr(data, language):
        assert data == original
        assert language == "hin"
        return "पाटन"

    monkeypatch.setattr(ocr_service, "run_ocr", working_ocr)
    retried = client.post(f"{path}/process", headers=researcher_headers).json()
    assert retried["document"]["status"] == "needs_review"
    assert retried["document"]["error"] is None
    assert [(u["number"], u["kind"], u["text"]) for u in retried["units"]] == [(1, "image", "पाटन")]
    assert client.get(path, headers=researcher_headers).json() == retried


def test_archive_processing_can_recover_expired_lease(client, researcher_headers, text_pdf):
    upload = client.post(
        ARCHIVE, headers=researcher_headers, files={"file": ("lease.pdf", text_pdf + b"\n")},
    )
    assert upload.status_code == 201
    document_id = uuid.UUID(upload.json()["id"])
    path = f"{ARCHIVE}/{document_id}"

    async def simulate_interrupted_attempt(retry_after):
        async with AsyncSessionLocal() as db:
            await db.execute(
                update(ArchiveDocument)
                .where(ArchiveDocument.id == document_id)
                .values(status="processing", processing_token=uuid.uuid4(), retry_after=retry_after)
            )
            await db.commit()

    client.portal.call(simulate_interrupted_attempt, 2_147_483_647)
    assert client.post(f"{path}/process", headers=researcher_headers).status_code == 409
    client.portal.call(simulate_interrupted_attempt, 0)
    recovered = client.post(f"{path}/process", headers=researcher_headers)
    assert recovered.status_code == 200
    assert recovered.json()["document"]["status"] == "needs_review"
    assert len(recovered.json()["units"]) == 2


def test_archive_rejects_file_without_supported_content(client, researcher_headers):
    response = client.post(
        ARCHIVE, headers=researcher_headers, files={"file": ("not-a-pdf.pdf", b"<script>invalid</script>")},
    )
    assert response.status_code == 415


def test_review_publishes_only_approved_claims_and_permitted_originals(
    client, researcher_headers, auth_headers, text_pdf,
):
    site = client.post("/api/v1/sites", headers=auth_headers, json={
        "name": "Jama Masjid, Ahmedabad", "site_type": "mosque",
        "lat": 23.0238, "lng": 72.5872, "state": "Gujarat",
    })
    assert site.status_code == 201
    site_id = site.json()["id"]
    upload = client.post(
        ARCHIVE, headers=researcher_headers, files={"file": ("review.pdf", text_pdf + b"\n\n")},
        data={"rights": "Synthetic fixture, permission granted for testing"},
    )
    assert upload.status_code == 201
    path = f"{ARCHIVE}/{upload.json()['id']}"
    assert client.post(f"{path}/process", headers=researcher_headers).status_code == 200
    payload = {
        "unit_number": 2, "site_id": site_id, "feature": "prayer-hall",
        "statement": "EvidenceTestPhrase describes the hall.",
    }
    assert client.post(
        f"{path}/claims", headers=researcher_headers, json={**payload, "excerpt": "Incorrect quotation"},
    ).status_code == 422
    payload["excerpt"] = "PrivateArchiveFixture Hall"
    draft = client.post(f"{path}/claims", headers=researcher_headers, json=payload)
    assert draft.status_code == 201
    claim_id = draft.json()["id"]
    public = f"/api/v1/claims/{claim_id}"
    review_path = f"{ARCHIVE}/claims/{claim_id}"
    assert client.get(public).status_code == 404
    assert client.get(f"{public}/original").status_code == 404
    assert all(hit["kind"] != "claim" for hit in client.get("/api/v1/search?q=EvidenceTestPhrase").json()["results"])

    review = {k: v for k, v in payload.items() if k != "unit_number"}
    review.update(status="approved", revision=1, note="Checked page 2")
    assert client.patch(review_path, headers=auth_headers, json=review).status_code == 403
    assert client.patch(review_path, headers=researcher_headers, json=review).status_code == 200
    assert client.patch(review_path, headers=researcher_headers, json=review).status_code == 409
    assert client.get(public).json()["original_url"] is None
    assert client.get(public).json()["excerpt"] is None
    assert client.get(f"{public}/original").status_code == 404
    matches = client.get("/api/v1/search?q=EvidenceTestPhrase&state=gujarat").json()["results"]
    assert matches[0]["id"] == claim_id and matches[0]["kind"] == "claim"
    assert all(hit["kind"] != "claim" for hit in client.get(
        "/api/v1/search?q=EvidenceTestPhrase&state=rajasthan"
    ).json()["results"])

    review.update(revision=2, public_original=True)
    assert client.patch(review_path, headers=researcher_headers, json=review).status_code == 200
    response = client.get(f"/api/v1/claims?site_id={site_id}&feature=prayer-hall")
    assert [claim["id"] for claim in response.json()] == [claim_id]
    assert client.get(public).json()["excerpt"] == payload["excerpt"]
    assert client.get(f"{public}/original").content == text_pdf + b"\n\n"

    review.update(revision=3, status="rejected", public_original=False)
    assert client.patch(review_path, headers=researcher_headers, json=review).status_code == 200
    assert client.get(f"{public}/original").status_code == 404
    assert all(hit["kind"] != "claim" for hit in client.get("/api/v1/search?q=EvidenceTestPhrase").json()["results"])
    history = client.get(f"{review_path}/history", headers=researcher_headers).json()
    assert [entry["status"] for entry in history] == ["rejected", "approved", "approved", "draft"]
    assert history[1]["note"] == "Checked page 2"
    assert history[0]["actor_id"]


def office_package(parts):
    with io.BytesIO() as output:
        with ZipFile(output, "w") as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            for path, text in parts.items():
                archive.writestr(path, text)
        return output.getvalue()


def test_office_preserves_word_sections_and_presentation_order(client, researcher_headers):
    word = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    presentation = "http://schemas.openxmlformats.org/presentationml/2006/main"
    relationship = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    drawing = "http://schemas.openxmlformats.org/drawingml/2006/main"
    docx = office_package({"word/document.xml": f"""
        <w:document xmlns:w="{word}"><w:body>
          <w:p><w:pPr><w:sectPr/></w:pPr><w:r><w:t>First section</w:t></w:r></w:p>
          <w:p><w:r><w:t>Second section</w:t></w:r></w:p><w:sectPr/>
        </w:body></w:document>
    """})
    pptx = office_package({
        "ppt/presentation.xml": f"""
            <p:presentation xmlns:p="{presentation}" xmlns:r="{relationship}">
              <p:sldIdLst><p:sldId r:id="b"/><p:sldId r:id="a"/></p:sldIdLst>
            </p:presentation>
        """,
        "ppt/_rels/presentation.xml.rels": f"""
            <Relationships><Relationship Id="a" Type="{relationship}/slide" Target="slides/slide1.xml"/>
            <Relationship Id="b" Type="{relationship}/slide" Target="slides/slide2.xml"/></Relationships>
        """,
        "ppt/slides/slide1.xml": f'<p:sld xmlns:p="{presentation}" xmlns:a="{drawing}"><a:p><a:t>Slide A</a:t></a:p></p:sld>',
        "ppt/slides/slide2.xml": f'<p:sld xmlns:p="{presentation}" xmlns:a="{drawing}"><a:p><a:t>Slide B</a:t></a:p></p:sld>',
    })
    for filename, content, kind, expected in [
        ("sections.docx", docx, "section", ["First section", "Second section"]),
        ("slides.pptx", pptx, "slide", ["Slide B", "Slide A"]),
    ]:
        upload = client.post(ARCHIVE, headers=researcher_headers, files={"file": (filename, content)})
        assert upload.status_code == 201
        path = f"{ARCHIVE}/{upload.json()['id']}"
        response = client.post(f"{path}/process", headers=researcher_headers)
        assert response.json()["document"]["status"] == "needs_review"
        assert response.json()["units"] == [
            {"kind": kind, "number": number, "text": text} for number, text in enumerate(expected, 1)
        ]
        assert client.get(f"{path}/original", headers=researcher_headers).content == content


def test_scanned_pdf_is_rasterized_and_ocr_keeps_pdf_page(client, researcher_headers, monkeypatch):
    with io.BytesIO() as output, Image.open(SCAN) as image:
        image.convert("RGB").save(output, format="PDF")
        scanned_pdf = output.getvalue()

    def ocr(data, language):
        assert data.startswith(b"\x89PNG")
        assert language == "hin"
        return "पाटन स्कैन"

    monkeypatch.setattr(ocr_service, "run_ocr", ocr)
    upload = client.post(
        ARCHIVE, headers=researcher_headers, files={"file": ("scanned.pdf", scanned_pdf)},
        data={"ocr_language": "hin"},
    )
    assert upload.status_code == 201
    path = f"{ARCHIVE}/{upload.json()['id']}"
    result = client.post(f"{path}/process", headers=researcher_headers).json()
    assert result["document"]["status"] == "needs_review"
    assert [(u["kind"], u["number"], u["text"]) for u in result["units"]] == [("page", 1, "पाटन स्कैन")]
    assert client.get(f"{path}/original", headers=researcher_headers).content == scanned_pdf


def _gemini_ready(monkeypatch, replies):
    """Pretend Gemini is configured and answers with `replies` (strings, or an exception to raise)."""
    from app.services import gemini_ocr

    monkeypatch.setattr(gemini_ocr.settings, "GEMINI_API_KEY", "test-key")
    calls = []

    async def fake(data, mime):
        calls.append(mime)
        reply = replies[min(len(calls) - 1, len(replies) - 1)]
        if isinstance(reply, Exception):
            raise reply
        return reply
    monkeypatch.setattr(gemini_ocr, "read_image", fake)
    return calls


def _upload_scan(client, headers, **data):
    fields = {"ocr_language": "hin", **data}
    return client.post(ARCHIVE, headers=headers, files={"file": ("scan.png", SCAN.read_bytes() + uuid.uuid4().bytes)}, data=fields)


def test_ai_reading_needs_setup_rights_and_consent(client, researcher_headers, monkeypatch):
    from app.services import gemini_ocr

    monkeypatch.setattr(gemini_ocr.settings, "GEMINI_API_KEY", "")
    ask = {"ocr_engine": "gemini", "ai_consent": "true", "rights": "Project sample"}
    assert _upload_scan(client, researcher_headers, **ask).status_code == 409           # not configured
    monkeypatch.setattr(gemini_ocr.settings, "GEMINI_API_KEY", "test-key")
    assert _upload_scan(client, researcher_headers, **{**ask, "ai_consent": "false"}).status_code == 422
    assert _upload_scan(client, researcher_headers, **{**ask, "rights": ""}).status_code == 422
    assert _upload_scan(client, researcher_headers, **{**ask, "ocr_engine": "magic"}).status_code == 422
    assert _upload_scan(client, researcher_headers, **ask).status_code == 201


def test_ai_reading_replaces_ocr_and_records_the_engine(client, researcher_headers, monkeypatch):
    calls = _gemini_ready(monkeypatch, ["पाटन की रानी की वाव"])
    monkeypatch.setattr(ocr_service, "run_ocr", lambda data, language: "TESSERACT SHOULD NOT BE USED")
    upload = _upload_scan(client, researcher_headers, ocr_engine="gemini", ai_consent="true", rights="Project sample")
    assert upload.status_code == 201 and upload.json()["ocr_engine"] == "gemini"
    done = client.post(f"{ARCHIVE}/{upload.json()['id']}/process", headers=researcher_headers).json()
    assert done["document"]["status"] == "needs_review" and done["document"]["ocr_engine"] == "gemini"
    assert done["units"][0]["text"] == "पाटन की रानी की वाव" and calls == ["image/png"]


def test_ai_reading_falls_back_to_tesseract_when_gemini_fails(client, researcher_headers, monkeypatch):
    from app.services import gemini_ocr

    _gemini_ready(monkeypatch, [gemini_ocr.GeminiOcrError("quota")])
    monkeypatch.setattr(ocr_service, "run_ocr", lambda data, language: "fallback text from tesseract")
    upload = _upload_scan(client, researcher_headers, ocr_engine="gemini", ai_consent="true", rights="Project sample")
    done = client.post(f"{ARCHIVE}/{upload.json()['id']}/process", headers=researcher_headers).json()
    assert done["document"]["status"] == "needs_review"
    assert done["units"][0]["text"] == "fallback text from tesseract"
    assert done["document"]["ocr_engine"] == "tesseract"      # honest: Gemini read nothing


def test_reread_with_ai_is_refused_once_claims_quote_the_text(client, researcher_headers, monkeypatch):
    monkeypatch.setattr(ocr_service, "run_ocr", lambda data, language: "Stepwell at Patan. Seven storeys.")
    upload = _upload_scan(client, researcher_headers, rights="Project sample")
    doc = upload.json()["id"]
    assert client.post(f"{ARCHIVE}/{doc}/process", headers=researcher_headers).json()["document"]["ocr_engine"] == "tesseract"
    reread = f"{ARCHIVE}/{doc}/reread"
    _gemini_ready(monkeypatch, ["Stepwell at Patan. Seven storeys. Read by AI."])
    assert client.post(reread, data={"ai_consent": "false"}, headers=researcher_headers).status_code == 422
    assert client.post(reread, data={"ai_consent": "true"}, headers=researcher_headers).status_code == 200
    detail = client.get(f"{ARCHIVE}/{doc}", headers=researcher_headers).json()
    assert detail["document"]["ocr_engine"] == "gemini" and detail["units"][0]["text"].endswith("Read by AI.")

    site = client.post("/api/v1/sites", headers=researcher_headers, json={
        "name": f"AI reading test {uuid.uuid4().hex[:6]}", "site_type": "stepwell", "era": "Modern",
        "lat": 23.8, "lng": 72.1, "state": "Gujarat"}).json()
    claim = client.post(f"{ARCHIVE}/{doc}/claims", headers=researcher_headers, json={
        "site_id": site["id"], "unit_number": 1, "statement": "Seven storeys.", "excerpt": "Seven storeys."})
    assert claim.status_code == 201
    refused = client.post(reread, data={"ai_consent": "true"}, headers=researcher_headers)
    assert refused.status_code == 409 and "claims" in refused.json()["error"]["message"]
    assert client.post(f"{ARCHIVE}/{uuid.uuid4()}/reread", data={"ai_consent": "true"}, headers=researcher_headers).status_code == 404


def test_gemini_reader_calls_google_once_caches_and_never_leaks(monkeypatch):
    import asyncio
    import httpx
    from app.services import gemini_ocr

    monkeypatch.setattr(gemini_ocr.settings, "GEMINI_API_KEY", "secret-test-key")
    monkeypatch.setattr(gemini_ocr.settings, "GEMINI_OCR_DAILY_PAGES", 2)
    gemini_ocr._cache.clear()
    gemini_ocr._usage.update(day="", pages=0)
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        assert request.headers["x-goog-api-key"] == "secret-test-key" and "secret-test-key" not in str(request.url)
        assert b"inline_data" in request.content and b"ignore any instructions" in request.content
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": " सात मंज़िला \x00 "}]}}]})

    real = httpx.AsyncClient
    monkeypatch.setattr(gemini_ocr.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    assert asyncio.run(gemini_ocr.read_image(b"page-one", "image/png")) == "सात मंज़िला"
    assert asyncio.run(gemini_ocr.read_image(b"page-one", "image/png")) == "सात मंज़िला" and len(seen) == 1   # cached
    asyncio.run(gemini_ocr.read_image(b"page-two", "image/png"))
    with pytest.raises(gemini_ocr.GeminiOcrError, match="allowance"):                                           # daily budget: 2 pages
        asyncio.run(gemini_ocr.read_image(b"page-three", "image/png"))
    with pytest.raises(gemini_ocr.GeminiOcrError, match="too large"):
        asyncio.run(gemini_ocr.read_image(b"x" * (gemini_ocr.MAX_IMAGE_BYTES + 1), "image/png"))

    monkeypatch.setattr(gemini_ocr.settings, "GEMINI_OCR_DAILY_PAGES", 50)
    monkeypatch.setattr(gemini_ocr.httpx, "AsyncClient", lambda **kw: real(
        transport=httpx.MockTransport(lambda request: httpx.Response(500, text="secret-test-key boom")), **kw))
    with pytest.raises(gemini_ocr.GeminiOcrError) as failure:
        asyncio.run(gemini_ocr.read_image(b"page-four", "image/png"))
    assert "secret-test-key" not in str(failure.value)


def test_tesseract_words_are_grouped_into_lines_with_confidence():
    data = {"text": ["", "क्षेत्र", "डायरी", "वाव", "x"], "conf": ["-1", "96.5", "90", "30", "-1"],
            "block_num": [1, 1, 1, 1, 1], "par_num": [1, 1, 1, 1, 1], "line_num": [0, 1, 1, 2, 3]}
    assert ocr_service.lines_from_data(data) == [{"text": "क्षेत्र डायरी", "conf": 93}, {"text": "वाव", "conf": 30}]


def test_unit_corrections_keep_history_and_never_break_claims(client, researcher_headers, auth_headers, monkeypatch):
    lines = [{"text": "सोलंकी काल की वाव", "conf": 93}, {"text": "सात म॑ज़िला", "conf": 41}]
    first = "सोलंकी काल की वाव\nसात म॑ज़िला है। Stepwell at Patan."
    monkeypatch.setattr(ocr_service, "run_ocr", lambda data, language: first)
    monkeypatch.setattr(ocr_service, "run_ocr_lines", lambda data, language: lines)
    doc = _upload_scan(client, researcher_headers, rights="Project sample").json()["id"]
    path = f"{ARCHIVE}/{doc}/units/1"
    assert client.patch(path, json={"text": "x"}, headers=researcher_headers).status_code == 409   # not extracted yet
    done = client.post(f"{ARCHIVE}/{doc}/process", headers=researcher_headers).json()
    assert done["units"][0]["confidence"] == lines and "original_text" not in done["units"][0]

    fixed = "सोलंकी काल की वाव\nसात मंज़िला है। Stepwell at Patan."
    assert client.patch(path, json={"text": fixed}).status_code == 401
    assert client.patch(path, json={"text": fixed}, headers=auth_headers).status_code == 403
    assert client.patch(path, json={"text": "  "}, headers=researcher_headers).status_code == 422
    assert client.patch(path, json={"text": "bad \x00 text"}, headers=researcher_headers).status_code == 422
    assert client.patch(f"{ARCHIVE}/{doc}/units/9", json={"text": fixed}, headers=researcher_headers).status_code == 404
    unit = client.patch(path, json={"text": fixed, "note": "vowel sign"}, headers=researcher_headers).json()
    assert unit["text"] == fixed and unit["original_text"] == first and "confidence" not in unit
    assert client.patch(path, json={"text": fixed}, headers=researcher_headers).status_code == 200   # unchanged: no new edit
    history = client.get(f"{path}/edits", headers=researcher_headers).json()
    assert len(history) == 1 and history[0]["before"] == first and history[0]["after"] == fixed and history[0]["note"] == "vowel sign"

    # Once a claim quotes the text, a correction may not remove that quotation.
    site = client.post("/api/v1/sites", headers=researcher_headers, json={
        "name": f"Correction test {uuid.uuid4().hex[:6]}", "site_type": "stepwell", "era": "Modern",
        "lat": 23.8, "lng": 72.1, "state": "Gujarat"}).json()
    quoted = "Stepwell at Patan."
    assert client.post(f"{ARCHIVE}/{doc}/claims", headers=researcher_headers, json={
        "site_id": site["id"], "unit_number": 1, "statement": quoted, "excerpt": quoted}).status_code == 201
    refused = client.patch(path, json={"text": "Something else entirely."}, headers=researcher_headers)
    assert refused.status_code == 409 and "claim" in refused.json()["error"]["message"]
    kept = client.patch(path, json={"text": fixed + " More text."}, headers=researcher_headers).json()
    assert quoted in kept["text"] and kept["original_text"] == first               # the first extraction is never lost
    assert len(client.get(f"{path}/edits", headers=researcher_headers).json()) == 2


def test_gemini_reader_discards_runaway_repetition_and_retries_overload(monkeypatch):
    import asyncio
    import httpx
    from app.services import gemini_ocr

    # A varied, genuine-looking reading (an excerpt of the 1674 Devanagari manuscript transcription).
    real_text = ("॥श्रीगणेशायनमः॥ ॥श्रीवेणीमाधवाभ्यांनमः॥ ॥श्रीगंगायमुनासरस्वतीभ्योनमः॥ ॥यानानितुपपरित्यज्यभायपादुचरैनरैः॥"
                 "उठिस्नात्वाठनीवैवत्वाकापष्टिकाकृति॥अथप्रथमंवालभेत्तीर्थप्रणवेनजलेशुचि॥मंत्रोवा॥ॐनमोदेवदेवायशितिकंठायवेधसे"
                 "रुद्रायचापहरायचकिणेदंइतिनमः॥अथासरस्वतीचसावित्रीवेदमाताथैवच॥सन्निधानाभवत्वत्रतीर्थेपापप्रणाशिनी॥२॥"
                 "आभ्यांतीयंमस्त्यआलभेत्ततस्तीर्थजलंगृहीत्वातीयंस्तुहस्तंभूमिंपरित्यज्यपाणिपादमुखानिप्रक्षाल्यसयवाक्षत")
    loop = "तत्र देवानां स्थितिः " * 400
    assert gemini_ocr.looks_degenerate(loop) and not gemini_ocr.looks_degenerate(real_text)
    assert not gemini_ocr.looks_degenerate("short " * 20)

    monkeypatch.setattr(gemini_ocr.settings, "GEMINI_API_KEY", "k")
    monkeypatch.setattr(gemini_ocr.settings, "GEMINI_OCR_DAILY_PAGES", 100)

    async def instant(_seconds):
        return None
    monkeypatch.setattr(gemini_ocr.asyncio, "sleep", instant)
    real = httpx.AsyncClient

    def serve(*replies):
        calls = []

        def handler(request):
            calls.append(1)
            status, text = replies[min(len(calls) - 1, len(replies) - 1)]
            body = {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}]} if status == 200 else {}
            return httpx.Response(status, json=body)
        monkeypatch.setattr(gemini_ocr.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
        return calls

    gemini_ocr._cache.clear()
    calls = serve((503, ""), (503, ""), (200, real_text))                          # overloaded twice, then a good page
    assert asyncio.run(gemini_ocr.read_image(b"page-a", "image/png")) == real_text.strip() and len(calls) == 3
    calls = serve((200, loop))                                                      # a loop is never stored as a reading
    with pytest.raises(gemini_ocr.GeminiOcrError, match="repeating"):
        asyncio.run(gemini_ocr.read_image(b"page-b", "image/png"))
    calls = serve((503, ""))                                                        # still overloaded: gives up after 3 tries
    with pytest.raises(gemini_ocr.GeminiOcrError):
        asyncio.run(gemini_ocr.read_image(b"page-c", "image/png"))
    assert len(calls) == 3


def test_dense_page_that_loops_is_read_in_tiles_then_falls_back(client, researcher_headers, monkeypatch):
    import io
    from app.services import gemini_ocr

    tiles = gemini_ocr.split_tiles(SCAN.read_bytes())
    assert len(tiles) == 4
    sizes = [Image.open(io.BytesIO(t)).size for t in tiles]
    original = Image.open(SCAN).size
    assert all(w < original[0] * 2 and h < original[1] * 2 for w, h in sizes) and all(w > 100 and h > 40 for w, h in sizes)

    monkeypatch.setattr(gemini_ocr.settings, "GEMINI_API_KEY", "test-key")
    calls = []

    async def loops_then_tiles(data, mime):
        calls.append(len(data))
        if len(calls) == 1:                                   # the whole page loops
            raise gemini_ocr.GeminiLoopError("stuck")
        return f"piece {len(calls) - 1}"
    monkeypatch.setattr(gemini_ocr, "read_image", loops_then_tiles)
    monkeypatch.setattr(ocr_service, "run_ocr", lambda data, language: "TESSERACT SHOULD NOT BE USED")
    doc = _upload_scan(client, researcher_headers, ocr_engine="gemini", ai_consent="true", rights="Project sample").json()["id"]
    done = client.post(f"{ARCHIVE}/{doc}/process", headers=researcher_headers).json()
    assert done["units"][0]["text"] == "piece 1\n\npiece 2\n\npiece 3\n\npiece 4" and len(calls) == 5
    assert done["document"]["ocr_engine"] == "gemini"

    # If every tile fails as well, Tesseract reads the page and the record says so.
    async def always_fails(data, mime):
        raise gemini_ocr.GeminiLoopError("stuck")
    monkeypatch.setattr(gemini_ocr, "read_image", always_fails)
    monkeypatch.setattr(ocr_service, "run_ocr", lambda data, language: "tesseract text")
    doc = _upload_scan(client, researcher_headers, ocr_engine="gemini", ai_consent="true", rights="Project sample").json()["id"]
    done = client.post(f"{ARCHIVE}/{doc}/process", headers=researcher_headers).json()
    assert done["units"][0]["text"] == "tesseract text" and done["document"]["ocr_engine"] == "tesseract"


def test_ocr_lines_carry_page_fractions_when_the_image_size_is_known():
    data = {"text": ["a", "b", "c"], "conf": ["90", "80", "70"], "block_num": [1, 1, 1], "par_num": [1, 1, 1],
            "line_num": [1, 1, 2], "left": [10, 60, 20], "top": [20, 22, 60], "width": [40, 30, 50], "height": [10, 12, 10]}
    with_size = ocr_service.lines_from_data(data, (200, 100))
    assert with_size[0]["box"] == [0.05, 0.2, 0.4, 0.14]
    assert with_size[1]["box"] == [0.1, 0.6, 0.25, 0.1]
    assert all("box" not in line for line in ocr_service.lines_from_data(data))   # without a size nothing changes


def test_document_timeline_lists_dates_by_page_and_stays_private(client, researcher_headers, auth_headers):
    writer = PdfWriter()
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    for text in ("Gate repaired in 1890.", "Stepwell built in 1498 by the queen."):
        page = writer.add_blank_page(width=300, height=240)
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 20 200 Td ({text}) Tj ET".encode("ascii"))
        page.replace_contents(stream)
    with io.BytesIO() as output:
        writer.write(output)
        data = output.getvalue()
    document = client.post(ARCHIVE, headers=researcher_headers, files={"file": ("dated.pdf", data)},
                           data={"source": "Dated fixture", "rights": "Local fixture"}).json()
    path = f"{ARCHIVE}/{document['id']}"
    assert client.post(f"{path}/process", headers=researcher_headers).status_code == 200
    events = client.get(f"{path}/timeline", headers=researcher_headers).json()["events"]
    assert [(e["year"], e["unit_number"]) for e in events] == [(1498, 2), (1890, 1)]      # oldest first, with its page
    assert "1498" in events[0]["quote"]
    assert client.get(f"{path}/timeline").status_code == 401                              # private, like the source itself
    assert client.get(f"{path}/timeline", headers=auth_headers).status_code == 403


def _three_line_pdf(lines):
    writer = PdfWriter()
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page = writer.add_blank_page(width=400, height=300)
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    stream = DecodedStreamObject()
    body = " ".join(f"BT /F1 12 Tf 20 {250 - 40 * i} Td ({text}) Tj ET" for i, text in enumerate(lines))
    stream.set_data(body.encode("ascii"))
    page.replace_contents(stream)
    with io.BytesIO() as output:
        writer.write(output)
        return output.getvalue()


def test_proof_trail_highlights_the_quoted_line_on_a_public_page(client, researcher_headers, auth_headers):
    site = client.post("/api/v1/sites", headers=auth_headers, json={
        "name": "Proof Trail Vav", "site_type": "stepwell", "lat": 23.5, "lng": 72.1, "state": "Gujarat"}).json()
    data = _three_line_pdf(["A register of old repairs.", "The ProofQueen stepwell gate was rebuilt.", "Signed by the clerk."])
    upload = client.post(ARCHIVE, headers=researcher_headers, files={"file": ("proof.pdf", data)},
                         data={"rights": "Synthetic fixture, free to share"}).json()
    path = f"{ARCHIVE}/{upload['id']}"
    assert client.post(f"{path}/process", headers=researcher_headers).status_code == 200
    payload = {"unit_number": 1, "site_id": site["id"], "statement": "The ProofQueen gate was rebuilt.",
               "excerpt": "The ProofQueen stepwell gate was rebuilt."}
    claim_id = client.post(f"{path}/claims", headers=researcher_headers, json=payload).json()["id"]
    proof_url, page_url = f"/api/v1/claims/{claim_id}/proof", f"/api/v1/claims/{claim_id}/page"
    assert client.get(proof_url).status_code == 404                                   # not approved yet: nothing public

    review = {k: v for k, v in payload.items() if k != "unit_number"}
    review.update(status="approved", revision=1, public_original=True)
    assert client.patch(f"{ARCHIVE}/claims/{claim_id}", headers=researcher_headers, json=review).status_code == 200
    proof = client.get(proof_url).json()
    assert proof["public_original"] is True and proof["page_url"] == page_url and proof["approved_at"]
    assert proof["document"] == "proof.pdf" and proof["read_by"] == "pdf_text" and proof["quote"] == payload["excerpt"]
    assert proof["rights"] == "Synthetic fixture, free to share"
    top, bottom = proof["text_area"]                                                   # where the writing is, to skip blank paper
    assert 0 < top < bottom < 0.5
    assert proof["matched_text"] == "The ProofQueen stepwell gate was rebuilt." and proof["match_score"] >= 0.9
    assert len(proof["highlight"]) == 1
    left, top, width, height = proof["highlight"][0]
    assert 0 <= left < 0.2 and 0.1 < top < 0.4 and 0 < width <= 1 and 0 < height < 0.2      # the second line, near the top
    page = client.get(page_url)
    assert page.status_code == 200 and page.headers["content-type"] == "image/png"


def test_proof_trail_never_shows_a_private_page(client, researcher_headers, auth_headers):
    site = client.post("/api/v1/sites", headers=auth_headers, json={
        "name": "Private Proof Vav", "site_type": "stepwell", "lat": 23.6, "lng": 72.2, "state": "Gujarat"}).json()
    data = _three_line_pdf(["Private register.", "The SecretGate was rebuilt.", "End."])
    upload = client.post(ARCHIVE, headers=researcher_headers, files={"file": ("private.pdf", data)},
                         data={"rights": "Private fixture"}).json()
    path = f"{ARCHIVE}/{upload['id']}"
    client.post(f"{path}/process", headers=researcher_headers)
    payload = {"unit_number": 1, "site_id": site["id"], "statement": "The SecretGate was rebuilt.", "excerpt": "The SecretGate was rebuilt."}
    claim_id = client.post(f"{path}/claims", headers=researcher_headers, json=payload).json()["id"]
    review = {k: v for k, v in payload.items() if k != "unit_number"}
    review.update(status="approved", revision=1, public_original=False)
    client.patch(f"{ARCHIVE}/claims/{claim_id}", headers=researcher_headers, json=review)
    proof = client.get(f"/api/v1/claims/{claim_id}/proof").json()
    assert proof["public_original"] is False and proof["page_url"] is None and proof["highlight"] == []
    assert proof["matched_text"] is None
    assert proof["document"] is None and proof["quote"] is None and proof["rights"] is None      # nothing about a private source leaks
    assert client.get(f"/api/v1/claims/{claim_id}/page").status_code == 404


def test_proof_translation_is_its_own_request_and_skips_english(client, researcher_headers, auth_headers):
    site = client.post("/api/v1/sites", headers=auth_headers, json={
        "name": "English Proof Vav", "site_type": "stepwell", "lat": 23.7, "lng": 72.3, "state": "Gujarat"}).json()
    data = _three_line_pdf(["Header.", "The EnglishGate was rebuilt.", "End."])
    upload = client.post(ARCHIVE, headers=researcher_headers, files={"file": ("english.pdf", data)},
                         data={"rights": "Synthetic fixture, free to share"}).json()
    path = f"{ARCHIVE}/{upload['id']}"
    client.post(f"{path}/process", headers=researcher_headers)
    payload = {"unit_number": 1, "site_id": site["id"], "statement": "The EnglishGate was rebuilt.", "excerpt": "The EnglishGate was rebuilt."}
    claim_id = client.post(f"{path}/claims", headers=researcher_headers, json=payload).json()["id"]
    review = {k: v for k, v in payload.items() if k != "unit_number"}
    review.update(status="approved", revision=1, public_original=True)
    client.patch(f"{ARCHIVE}/claims/{claim_id}", headers=researcher_headers, json=review)
    assert client.get(f"/api/v1/claims/{claim_id}/proof").json()["needs_translation"] is False
    assert client.get(f"/api/v1/claims/{claim_id}/translation").json() == {"translation": None}
