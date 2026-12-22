"""Proof trail: from an approved fact to the exact line on the original page.

For a claim whose original the researcher allowed to be public, this finds where its quoted excerpt sits on the page:
  * if the page was read by Tesseract after line positions were stored, those positions are used as they are;
  * a PDF page with a text layer gives the position of each printed line directly (no OCR, nothing guessed);
  * a scanned image without stored positions is read once more with Tesseract, only to locate the lines.
The excerpt is then matched against runs of 1 to 6 neighbouring lines, tolerating small reading differences. If nothing
matches well enough, no highlight is drawn: the page is still shown, but nothing is pointed at that cannot be backed up.
Positions are fractions of the page (left, top, width, height), so the viewer can draw them at any size.
"""
import difflib
import re
import time
import unicodedata

from app.services import ocr_service

MATCH_FLOOR = 0.6          # below this the highlight would be a guess, so none is drawn
CACHE_SECONDS = 600
_cache: dict[tuple, tuple[float, list[dict]]] = {}
_KEEP = re.compile(r"[\wऀ-ॣ०-ॿ઀-૯]+")


def _norm(text: str) -> str:
    """Compare letters and digits only: spacing, punctuation and curly quotes from OCR do not count."""
    return "".join(_KEEP.findall(unicodedata.normalize("NFC", text or "").lower()))


def locate(excerpt: str, lines: list[dict]) -> dict:
    """The run of neighbouring lines that best matches the excerpt: {"indices": [...], "score": 0-1}."""
    want = _norm(excerpt)
    best = {"indices": [], "score": 0.0}
    if not want:
        return best
    texts = [_norm(line.get("text", "")) for line in lines]
    for start in range(len(texts)):
        joined = ""
        for end in range(start, min(start + 6, len(texts))):
            joined += texts[end]
            if not joined:
                continue
            if want in joined:
                # the whole quote is inside these lines; prefer the shortest run that holds it
                score = 0.9 + 0.1 * len(want) / len(joined)
            else:
                matcher = difflib.SequenceMatcher(None, want, joined, autojunk=False)
                score = matcher.ratio()
                # a quote that is part of a long line: judge by how much of the quote is found
                if len(joined) > len(want):
                    found = sum(block.size for block in matcher.get_matching_blocks())
                    score = max(score, 0.95 * found / len(want) if found / len(want) > 0.85 else 0)
            if score > best["score"]:
                best = {"indices": list(range(start, end + 1)), "score": round(score, 3)}
            if len(joined) > len(want) * 1.6:
                break
    if best["score"] < MATCH_FLOOR:
        return {"indices": [], "score": best["score"]}
    return best


def pdf_lines(data: bytes, index: int) -> list[dict]:
    """Printed lines of one PDF page with their positions, from the PDF's own text layer."""
    from app.services.archive_formats import PDFIUM_LOCK, pdfium

    lines = []
    with PDFIUM_LOCK, pdfium.PdfDocument(data) as document:
        page = document[index]
        try:
            width, height = page.get_size()
            text_page = page.get_textpage()
            try:
                for i in range(text_page.count_rects()):
                    left, bottom, right, top = text_page.get_rect(i)
                    text = text_page.get_text_bounded(left, bottom, right, top).strip()
                    if not text or width <= 0 or height <= 0:
                        continue
                    lines.append({"text": text, "box": [round(left / width, 4), round((height - top) / height, 4),
                                                        round((right - left) / width, 4), round((top - bottom) / height, 4)]})
            finally:
                text_page.close()
        finally:
            page.close()
    lines.sort(key=lambda line: (round(line["box"][1], 3), line["box"][0]))
    return lines


def page_lines(key: tuple, media_type: str, data: bytes, unit_number: int, ocr_language: str | None,
               stored: list | None) -> list[dict]:
    """Lines with positions for one page. Blocking (PDF parsing, OCR): call from a worker thread."""
    if stored and all(isinstance(line, dict) and line.get("box") for line in stored):
        return stored
    cached = _cache.get(key)
    if cached and cached[0] > time.monotonic():
        return cached[1]
    if media_type == "application/pdf":
        lines = pdf_lines(data, unit_number - 1)
    elif media_type in {"image/png", "image/jpeg"} and unit_number == 1:
        lines = ocr_service.run_ocr_lines(data, ocr_language or "hin+eng")
    else:
        lines = []
    _cache[key] = (time.monotonic() + CACHE_SECONDS, lines)
    return lines
