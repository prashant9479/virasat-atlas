"""Bounded text extraction from uploaded Office files and scanned PDFs."""
import io
import posixpath
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from threading import Lock
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

import pypdfium2 as pdfium
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.config import settings
from app.services import ocr_service

PDF = "application/pdf"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
PPT = "application/vnd.ms-powerpoint"
SOURCE_KINDS = {PDF: "page", PPTX: "slide", PPT: "slide", DOCX: "section"}
MAX_UNITS = 100
MAX_EXTRACTED_CHARS = 2_000_000
MAX_XML_BYTES = 8 * 1024 * 1024
MAX_PACKAGE_BYTES = 64 * 1024 * 1024

WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
PRESENTATION = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
DRAWING = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
OFFICE_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PDFIUM_LOCK = Lock()


class ExtractionError(ValueError):
    """A safe explanation of why an original could not be processed."""


def office_type(data: bytes, filename: str) -> str | None:
    if data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1") and filename.lower().endswith(".ppt"):
        return PPT
    if not data.startswith(b"PK\x03\x04"):
        return None
    try:
        with ZipFile(io.BytesIO(data)) as package:
            files = set(package.namelist())
    except BadZipFile:
        return None
    if "[Content_Types].xml" in files:
        if "word/document.xml" in files:
            return DOCX
        if "ppt/presentation.xml" in files:
            return PPTX
    return None


def package_xml(package: ZipFile, name: str):
    part = package.getinfo(name)
    if part.file_size > MAX_XML_BYTES:
        raise ExtractionError("An Office document part exceeds the extraction limit.")
    return fromstring(package.read(part), forbid_dtd=True)


def paragraph_text(element, namespace: str) -> str:
    return "".join(node.text or "" for node in element.iter(namespace + "t"))


def docx_sections(package: ZipFile) -> list[str]:
    body = package_xml(package, "word/document.xml").find(WORD + "body")
    if body is None:
        raise ExtractionError("The Word document has no readable body.")
    sections = []
    paragraphs = []
    for block in body:
        paragraphs.extend(paragraph_text(paragraph, WORD) for paragraph in block.iter(WORD + "p"))
        if block.find(f"{WORD}pPr/{WORD}sectPr") is not None:
            sections.append("\n".join(paragraphs).strip())
            paragraphs = []
    if paragraphs:
        sections.append("\n".join(paragraphs).strip())
    return sections


def pptx_slides(package: ZipFile) -> list[str]:
    presentation = package_xml(package, "ppt/presentation.xml")
    rels = package_xml(package, "ppt/_rels/presentation.xml.rels")
    targets = {
        node.attrib["Id"]: node.attrib["Target"] for node in rels
        if node.get("Type", "").endswith("/slide") and node.get("TargetMode") != "External"
    }
    ids = presentation.findall(f"{PRESENTATION}sldIdLst/{PRESENTATION}sldId")
    if len(ids) > MAX_UNITS:
        raise ExtractionError(f"Extraction supports up to {MAX_UNITS} slides.")
    slides = []
    for slide in ids:
        target = targets[slide.attrib[OFFICE_REL + "id"]]
        part = posixpath.normpath(target.lstrip("/") if target.startswith("/") else "ppt/" + target)
        if not part.startswith("ppt/slides/"):
            raise ExtractionError("The presentation contains an unsupported slide reference.")
        root = package_xml(package, part)
        slides.append("\n".join(paragraph_text(p, DRAWING) for p in root.iter(DRAWING + "p")).strip())
    return slides


def convert_legacy_ppt(data: bytes) -> bytes:
    command = settings.LIBREOFFICE_CMD or shutil.which("soffice")
    if not command:
        raise ExtractionError("Legacy PPT extraction requires LibreOffice. Set LIBREOFFICE_CMD and retry.")
    with tempfile.TemporaryDirectory(prefix="virasat-ppt-") as directory:
        root = Path(directory)
        original = root / "source.ppt"
        original.write_bytes(data)
        output = root / "source.pptx"
        try:
            subprocess.run(
                [command, f"-env:UserInstallation={(root / 'profile').as_uri()}", "--headless",
                 "--convert-to", "pptx", "--outdir", str(root), str(original)],
                cwd=root, timeout=60, capture_output=True, check=True,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise ExtractionError("LibreOffice could not convert the legacy presentation.") from exc
        if not output.is_file() or output.stat().st_size > MAX_PACKAGE_BYTES:
            raise ExtractionError("LibreOffice did not produce a usable presentation.")
        return output.read_bytes()


def extract_office(data: bytes, media_type: str) -> list[str]:
    if media_type == PPT:
        data = convert_legacy_ppt(data)
    try:
        with ZipFile(io.BytesIO(data)) as package:
            if sum(part.file_size for part in package.infolist()) > MAX_PACKAGE_BYTES:
                raise ExtractionError("The expanded Office package exceeds the extraction limit.")
            return docx_sections(package) if media_type == DOCX else pptx_slides(package)
    except (BadZipFile, KeyError, ParseError, DefusedXmlException, RuntimeError) as exc:
        raise ExtractionError("The original was saved, but the Office file could not be read.") from exc


def raster_page(data: bytes, number: int) -> bytes:
    # PDFium is not thread-safe. Release its lock before starting Tesseract.
    with PDFIUM_LOCK, pdfium.PdfDocument(data) as document:
        page = document[number]
        try:
            longest_edge = max(page.get_size())
            if longest_edge <= 0:
                raise ExtractionError("A PDF page has invalid dimensions.")
            bitmap = page.render(scale=min(2.5, 2400 / longest_edge))
            try:
                with io.BytesIO() as output:
                    bitmap.to_pil().save(output, format="PNG")
                    return output.getvalue()
            finally:
                bitmap.close()
        finally:
            page.close()


def pdf_text_layer(data: bytes) -> list[str]:
    """Selectable text for each page; an empty string marks a scanned page that needs OCR."""
    try:
        with PdfReader(io.BytesIO(data)) as reader:
            if reader.is_encrypted:
                raise ExtractionError("Unlock the PDF before uploading it for extraction.")
            if len(reader.pages) > MAX_UNITS:
                raise ExtractionError(f"PDF extraction supports up to {MAX_UNITS} pages.")
            units = [page.extract_text().strip() for page in reader.pages]
    except PdfReadError:
        raise ExtractionError("The original was saved, but the PDF could not be read.") from None
    return units


def extract_pdf(data: bytes, language: str) -> list[str]:
    units = pdf_text_layer(data)
    scanned = [number for number, text in enumerate(units) if not text]
    if len(scanned) > 12:
        raise ExtractionError("Split the PDF into batches of up to 12 scanned pages and retry.")
    deadline = time.monotonic() + 220
    for number in scanned:
        if time.monotonic() > deadline:
            raise ExtractionError("PDF OCR exceeded the time limit. Try fewer pages.")
        units[number] = ocr_service.run_ocr(raster_page(data, number), language)
    return units
