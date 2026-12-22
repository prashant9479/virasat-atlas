"""Find the dates a heritage text mentions and put them on a timeline.

Indian sources rarely use only the Common Era, so besides "1498", "1026-27", "c. 1573", "11th century" and "2600 BCE"
this also reads:
  * Hindi and Gujarati digits and words: "१५५५", "११वीं सदी", "૧૧મી સદી", "ईसा पूर्व";
  * Vikram Samvat years ("Samvat 1555", "संवत् १५५५", "વિક્રમ સંવત ૧૫૫૫"), about 57 years ahead of the Common Era;
  * Shaka years ("Shaka 1420", "शक १४२०"), about 78 years behind it;
  * Hijri years ("980 AH", "हिजरी ९८०"), common in Sultanate and Mughal records.
Each date keeps the words it was written in, says how precise it is, and gives its Common Era equivalent, so a reader can
always see what the source said and what was worked out from it. Nothing is guessed: a number with no date context
outside 500 to 2100 (for example "1000 steps") is not a date.
"""
import re
import unicodedata

from app.services.tagger import _CENTURY_INDIC, _CENTURY_NUM, _CENTURY_WORD, _DIGIT_MAP, _INDIC_BCE, _ORDINALS

QUOTE_WIDTH = 220
_BCE = r"(?:BCE|B\.C\.E\.?|BC|B\.C\.)"
_CE = r"(?:CE|C\.E\.|AD|A\.D\.)"
_CIRCA = r"(?:(c\.|ca\.|circa|about|around|approximately|लगभग|करीब|આશરે|લગભગ)\s*)?"
_NOT_A_YEAR = r"(?!\s*(?:km|kms|m\b|metres|meters|feet|ft|steps|pillars|people|sq|rs|%|years|carvings|panels|sculptures|statues))"

_VIKRAM = re.compile(r"(?:vikram(?:a)?\s*samvat|V\.\s?S\.|samvat|विक्रम\s*संवत्?|संवत्?|વિક્રમ\s*સંવત|સંવત)\s*(\d{3,4})", re.I)
_SHAKA = re.compile(r"(?:shaka|saka|śaka|शक(?:\s*संवत्?)?|શક(?:\s*સંવત)?)\s*(\d{3,4})(?:\s*(?:era|samvat))?", re.I)
_HIJRI = re.compile(r"(?:(\d{3,4})\s*(?:AH|A\.H\.|hijri|हिजरी|હિજરી))|(?:(?:AH|hijri|हिजरी|હિજરી)\s*(\d{3,4}))", re.I)
_RANGE = re.compile(_CIRCA + rf"(?<![\d.,])(\d{{3,4}})\s*(?:–|—|-|to|until|से|થી)\s*(\d{{2,4}})(?!\d|,\d)(?:\s*({_BCE}|{_CE})(?![A-Za-z]))?" + _NOT_A_YEAR, re.I)
_YEAR = re.compile(_CIRCA + rf"(?<![\d.,])(\d{{3,4}})(?!\d|,\d|\.\d)(?:\s*({_BCE}|{_CE})(?![A-Za-z]))?" + _NOT_A_YEAR, re.I)
_YEAR_INDIC_BCE = re.compile(r"(?<![\d.,])(\d{3,4})\s*(ईसा\s*पूर्व|ई\.\s*पू\.?|પૂર્વે|ઈ\.\s*સ\.\s*પૂર્વે)")
# Gujarati and Hindi often put the marker first: "ઈ.સ. પૂર્વે ૨૫૦૦", "ईसा पूर्व 2500"
_YEAR_INDIC_BCE_BEFORE = re.compile(r"(?:ईसा\s*पूर्व|ई\.\s*पू\.?|ઈ\.\s*સ\.\s*પૂર્વે|પૂર્વે)\s*(\d{3,4})(?!\d)")


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _era(year: int) -> str:
    return f"{-year} BCE" if year < 0 else f"{year} CE"


def _quote(text: str, start: int, end: int) -> str:
    """The sentence the date sits in (or a window around it when the sentence is very long)."""
    left = max(text.rfind(mark, 0, start) for mark in (".", "!", "?", "।", "\n")) + 1
    right_candidates = [i for i in (text.find(mark, end) for mark in (".", "!", "?", "।", "\n")) if i != -1]
    right = min(right_candidates) + 1 if right_candidates else len(text)
    if right - left > QUOTE_WIDTH:
        left, right = max(left, start - QUOTE_WIDTH // 2), min(right, end + QUOTE_WIDTH // 2)
    return re.sub(r"\s+", " ", text[left:right]).strip()


def find_dates(text: str) -> list[dict]:
    """Every date in the text, in reading order, each as
    {written, year, end_year, precision, calendar, common_era, approximate, quote, start, end}.
    `year` is the sort key (negative before the Common Era); `end_year` closes a range or a century."""
    if not text:
        return []
    original = unicodedata.normalize("NFC", text)
    t = original.translate(_DIGIT_MAP)          # Hindi and Gujarati digits read as ordinary digits; same length
    taken: list[tuple[int, int]] = []
    found: list[dict] = []

    def free(a: int, b: int) -> bool:
        return all(b <= s or a >= e for s, e in taken)

    def add(m: re.Match, year: int, end_year: int, precision: str, calendar: str, common_era: str, approximate: bool = False):
        a, b = m.span()
        if not free(a, b) or not -4000 <= year <= 2100:
            return
        taken.append((a, b))
        found.append({"written": original[a:b].strip(), "year": year, "end_year": end_year, "precision": precision,
                      "calendar": calendar, "common_era": common_era, "approximate": approximate,
                      "quote": _quote(original, a, b), "start": a, "end": b})

    # Indian calendars first, so "Samvat 1555" is not also read as the year 1555.
    for m in _VIKRAM.finditer(t):
        vs = int(m.group(1))
        add(m, vs - 57, vs - 56, "year", "Vikram Samvat", f"about {vs - 57}-{str(vs - 56)[-2:]} CE", approximate=True)
    for m in _SHAKA.finditer(t):
        sk = int(m.group(1))
        add(m, sk + 78, sk + 79, "year", "Shaka", f"about {sk + 78}-{str(sk + 79)[-2:]} CE", approximate=True)
    for m in _HIJRI.finditer(t):
        ah = int(m.group(1) or m.group(2))
        ce = round(ah * 0.970229 + 621.5643)
        add(m, ce, ce + 1, "year", "Hijri", f"about {ce} CE", approximate=True)
    # Centuries
    for m in _CENTURY_NUM.finditer(t):
        n = int(m.group(1))
        if 1 <= n <= 30:
            bce = bool(m.group(2)) and m.group(2).lower().startswith("b")
            year = -n * 100 if bce else (n - 1) * 100 + 1
            add(m, year, year + 99, "century", "BCE" if bce else "CE", f"{_ordinal(n)} century {'BCE' if bce else 'CE'}")
    for m in _CENTURY_WORD.finditer(t):
        n = _ORDINALS[m.group(1).lower()]
        bce = bool(m.group(2)) and m.group(2).lower().startswith("b")
        year = -n * 100 if bce else (n - 1) * 100 + 1
        add(m, year, year + 99, "century", "BCE" if bce else "CE", f"{_ordinal(n)} century {'BCE' if bce else 'CE'}")
    for m in _CENTURY_INDIC.finditer(t):
        n = int(m.group(1))
        if 1 <= n <= 30:
            bce = bool(_INDIC_BCE.search(t[max(0, m.start() - 14): m.end() + 14]))
            year = -n * 100 if bce else (n - 1) * 100 + 1
            add(m, year, year + 99, "century", "BCE" if bce else "CE", f"{_ordinal(n)} century {'BCE' if bce else 'CE'}")
    # Year ranges ("1026-27", "1411 to 1442", "2600-1900 BCE")
    for m in _RANGE.finditer(t):
        a_text, b_text, marker = m.group(2), m.group(3), m.group(4)
        a, b = int(a_text), int(b_text)
        if len(b_text) < len(a_text):
            b = int(a_text[: len(a_text) - len(b_text)] + b_text)
        bce = bool(marker) and marker.lower().startswith("b")
        if bce:
            if a < b:
                continue
            add(m, -a, -b, "range", "BCE", f"{a}-{b} BCE", approximate=bool(m.group(1)))
        elif (marker or (500 <= a <= 2100 and 500 <= b <= 2100)) and a < b <= a + 300:
            add(m, a, b, "range", "CE", f"{a}-{b} CE", approximate=bool(m.group(1)))
    # Single years
    for m in _YEAR_INDIC_BCE.finditer(t):
        y = int(m.group(1))
        add(m, -y, -y, "year", "BCE", f"{y} BCE")
    for m in _YEAR_INDIC_BCE_BEFORE.finditer(t):
        y = int(m.group(1))
        add(m, -y, -y, "year", "BCE", f"{y} BCE")
    for m in _YEAR.finditer(t):
        y, marker = int(m.group(2)), m.group(3)
        bce = bool(marker) and marker.lower().startswith("b")
        if bce:
            add(m, -y, -y, "year", "BCE", f"{y} BCE", approximate=bool(m.group(1)))
        elif marker or 500 <= y <= 2100:
            add(m, y, y, "year", "CE", f"{y} CE", approximate=bool(m.group(1)))
    found.sort(key=lambda d: d["start"])
    return found


def timeline(items: list[dict]) -> list[dict]:
    """Dates from several passages, oldest first. Each item is {"text": ..., plus any fields to carry along}.
    The same date written the same way in the same passage is listed once."""
    events, seen = [], set()
    for item in items:
        for d in find_dates(item.get("text") or ""):
            key = (item.get("key"), d["written"].lower(), d["year"])
            if key in seen:
                continue
            seen.add(key)
            extra = {k: v for k, v in item.items() if k not in {"text", "key"}}
            events.append({**{k: v for k, v in d.items() if k not in {"start", "end"}}, **extra})
    events.sort(key=lambda e: (e["year"], e["end_year"]))
    return events


def merge_same_dates(events: list[dict]) -> list[dict]:
    """One entry per date: when several passages give the same date, keep one and list every place it is backed by.
    The quote shown is the first one from an approved claim (real evidence), else the first one found."""
    merged: dict[tuple, dict] = {}
    for event in events:
        key = (event["year"], event["end_year"], event["precision"])
        source = {k: event[k] for k in ("source", "url", "claim_id", "source_note", "quote", "written") if k in event}
        if key not in merged:
            merged[key] = {**event, "sources": [source]}
            continue
        entry = merged[key]
        entry["sources"].append(source)
        if event.get("source") == "claim" and entry.get("source") != "claim":
            entry.update({k: event[k] for k in ("quote", "written", "source", "url", "claim_id") if k in event})
    return sorted(merged.values(), key=lambda e: (e["year"], e["end_year"]))
