"""OCR digitisation through Tesseract (pytesseract).

The result is returned for review; saving it as a field entry goes through
POST /entries with kind="ocr", so the entry is tagged and indexed like any other.
"""
import io
import os
import re

import pytesseract
from PIL import Image
from pytesseract import TesseractError, TesseractNotFoundError

from app.core.config import settings

# "hin+eng", "guj", "hin_vert+eng": 3-letter codes joined by "+". Keeps arguments out of the CLI.
LANG_PATTERN = re.compile(r"^[a-z]{3}(_[a-z]+)?(\+[a-z]{3}(_[a-z]+)?)*$")
MAX_LANG_LENGTH = 40
OCR_TIMEOUT_SECONDS = 60


class OcrUnavailable(RuntimeError):
    """Tesseract or the requested language data is not installed."""


def _configure() -> None:
    if settings.TESSERACT_CMD:
        pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
    if settings.TESSDATA_PREFIX:
        os.environ["TESSDATA_PREFIX"] = settings.TESSDATA_PREFIX


def valid_lang(lang: str) -> bool:
    return len(lang) <= MAX_LANG_LENGTH and bool(LANG_PATTERN.match(lang))


def tesseract_available() -> bool:
    """True when the tesseract binary can be executed."""
    _configure()
    try:
        pytesseract.get_tesseract_version()
        return True
    except (TesseractNotFoundError, OSError):
        return False


def run_ocr(data: bytes, lang: str) -> str:
    """Extract text from image bytes. Blocking: call it from a worker thread.

    Raises OcrUnavailable when tesseract or the language data is missing, and
    ValueError when the bytes are not an image.
    """
    _configure()
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception:
        raise ValueError("File is not a valid image")
    try:
        return pytesseract.image_to_string(
            image.convert("RGB"), lang=lang, timeout=OCR_TIMEOUT_SECONDS
        ).strip()
    except TesseractNotFoundError as exc:
        raise OcrUnavailable("Tesseract is not installed") from exc
    except TesseractError as exc:
        raise OcrUnavailable(
            f"Tesseract could not load language data for '{lang}'. "
            "Install the matching traineddata files (for example hin, guj, eng)."
        ) from exc


def lines_from_data(data: dict, size: tuple[int, int] | None = None) -> list[dict]:
    """Group Tesseract's word-level output into lines: [{"text": ..., "conf": 0-100}], in reading order.

    With the image size, each line also gets "box": [left, top, width, height] as fractions (0-1) of the page,
    so a viewer can outline the line on the scan at any zoom.
    """
    lines: dict[tuple, dict] = {}
    for index, word in enumerate(data["text"]):
        word = (word or "").strip()
        try:
            confidence = float(data["conf"][index])
        except (TypeError, ValueError):
            confidence = -1.0
        if not word or confidence < 0:
            continue
        key = (data["block_num"][index], data["par_num"][index], data["line_num"][index])
        line = lines.setdefault(key, {"words": [], "conf": [], "left": [], "top": [], "right": [], "bottom": []})
        line["words"].append(word)
        line["conf"].append(confidence)
        if size and all(k in data for k in ("left", "top", "width", "height")):
            line["left"].append(data["left"][index])
            line["top"].append(data["top"][index])
            line["right"].append(data["left"][index] + data["width"][index])
            line["bottom"].append(data["top"][index] + data["height"][index])
    result = []
    for line in lines.values():
        entry = {"text": " ".join(line["words"]), "conf": round(sum(line["conf"]) / len(line["conf"]))}
        if size and line["left"] and size[0] > 0 and size[1] > 0:
            left, top, right, bottom = min(line["left"]), min(line["top"]), max(line["right"]), max(line["bottom"])
            entry["box"] = [round(left / size[0], 4), round(top / size[1], 4),
                            round((right - left) / size[0], 4), round((bottom - top) / size[1], 4)]
        result.append(entry)
    return result


def run_ocr_lines(data: bytes, lang: str) -> list[dict]:
    """Per-line confidence for an image. Blocking: call it from a worker thread."""
    _configure()
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception:
        raise ValueError("File is not a valid image")
    try:
        output = pytesseract.image_to_data(image.convert("RGB"), lang=lang, output_type=pytesseract.Output.DICT,
                                           timeout=OCR_TIMEOUT_SECONDS)
    except TesseractNotFoundError as exc:
        raise OcrUnavailable("Tesseract is not installed") from exc
    except TesseractError as exc:
        raise OcrUnavailable(f"Tesseract could not load language data for '{lang}'.") from exc
    return lines_from_data(output, image.size)
