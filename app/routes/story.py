"""Watch the story: the script of a monument's short narrated film, built from its records, user uploads, and multilingual TTS.

GET /api/v1/story/{site}?lang=en|hi|gu returns the scenes in order:
  * a title scene (name, place, period);
  * the description, one sentence per scene, with its source;
  * more of the story from Wikipedia/article texts;
  * local legend and uploaded community field notes (Entries) attached to the monument;
  * dates from the timeline and approved archive facts.
User-uploaded photos (via field entries, visitor contributions, and approved monument submissions) are prioritised in the gallery.
GET /api/v1/story/tts synthesizes natural Hindi, Gujarati, or Indian English voice audio on demand (cached).
"""
import base64
import hashlib
import io
import json
import re
import time
import uuid
import wave
from pathlib import Path
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.models.archive import ArchiveClaim
from app.models.entry import Entry
from app.models.site import Site
from app.routes.sites import _uploaded_site_photos, site_slug
from app.services import claims, dates, gemini_client, search_rank, site_service, translation
from app.services.tagger import detect_language

router = APIRouter(prefix="/story", tags=["story"])
NARRATION = Path(__file__).resolve().parents[2] / "frontend" / "assets" / "narration"
MAX_DESCRIPTION, MAX_DATES, MAX_FACTS, MAX_ENTRIES = 5, 4, 4, 3
MIN_WORDS, MAX_WORDS = 140, 180
STORY_TEXTS = Path(__file__).resolve().parents[2] / "scripts" / "data" / "story_texts.json"
TTS_MODEL = "gemini-3.8-flash-tts"
_texts: dict | None = None
_tts_cache: dict[str, tuple[float, bytes, str]] = {}
_TTS_CACHE_MAX = 160

CHAPTER_LABELS = {
    "hi": {
        "Virasat Atlas presents": "विरासत एटलस प्रस्तुति",
        "The place": "स्थान परिचय",
        "More of the story": "इतिहास की कहानी",
        "The legend": "लोककथा",
        "Through time": "समय की झलक",
        "From the archive": "संग्रह से प्रमाणित तथ्य",
        "Community field note": "यात्री / क्षेत्रीय विवरण",
    },
    "gu": {
        "Virasat Atlas presents": "વિરાસત એટલાસ પ્રસ્તુતિ",
        "The place": "સ્થળ પરિચય",
        "More of the story": "ઇતિહાસની વાર્તા",
        "The legend": "લોકકથા",
        "Through time": "સમયની ઝલક",
        "From the archive": "સંગ્રહમાંથી પ્રમાણિત હકીકત",
        "Community field note": "યાત્રી / ક્ષેત્રીય નોંધ",
    },
}

TTS_PROMPTS = {
    "hi": "Speak in warm, natural Hindi like a museum documentary narrator at a calm, expressive pace: ",
    "gu": "Speak in warm, natural Gujarati like a museum documentary narrator at a calm, expressive pace: ",
    "en": "Speak in warm, clear Indian English like a museum documentary narrator at a calm, expressive pace: ",
}


def story_texts() -> dict:
    global _texts
    if _texts is None:
        try:
            _texts = json.loads(STORY_TEXTS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _texts = {}
    return _texts


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9\u0900-\u0cff]+", text.lower()))


def repeats(sentence: str, said: list[str]) -> bool:
    """True when most of the sentence's words were already said in one earlier sentence."""
    words = _words(sentence)
    return any(len(words & _words(s)) >= 0.5 * max(len(words), 1) for s in said)


def english(text: str) -> bool:
    """True when at least 90% of alphabetic characters are ASCII."""
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(c.isascii() for c in letters) >= 0.9 * len(letters)


def _language_matches(text: str, lang: str) -> bool:
    if lang == "en":
        return english(text)
    detected = detect_language(text)
    return detected == lang or english(text)


# A sentence ends at . ! ? or । followed by a space and a capital letter (or Devanagari/Gujarati).
_BREAK = re.compile(r"(?<=[.!?।॥])[\"')\]]*\s+(?=[\"'(]?[A-Z\u0900-\u0aff])")
_ABBREVIATION = re.compile(r"(?: (?:c|ca|St|Mt|Dr|Mr|Mrs|Ms|No|Nos|vol|ed|approx|e\.g|i\.e|A\.D|B\.C|lit)| [A-Z])\.$")


def sentences(text: str) -> list[str]:
    out: list[str] = []
    for piece in _BREAK.split(re.sub(r"\s+", " ", text or "").strip()):
        if out and _ABBREVIATION.search(out[-1]):
            out[-1] = f"{out[-1]} {piece}"
        else:
            out.append(piece)
    return [s.strip() for s in out if len(s.strip()) > 2]


def ordinal(n: int) -> str:
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def words_hash(text: str) -> str:
    """Identifies the exact words of a scene, so a recording is only used for the words it was made from."""
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()[:16]


def build_scenes(site, timeline: list[dict], facts: list, more: dict | None = None,
                 entries: list | None = None, lang: str = "en") -> list[dict]:
    place = ", ".join(x for x in (site.district, site.state) if x)
    period = " · ".join(
        x for x in (
            (f"{ordinal(-site.century)} century BCE" if site.century < 0 else f"{ordinal(site.century)} century")
            if site.century is not None else None,
            site.era,
        )
        if x
    )
    title = {
        "kind": "title",
        "chapter": "Virasat Atlas presents",
        "name": site.name,
        "sub": "  ·  ".join(x for x in (place, period) if x),
        "say": f"{site.name}{', in ' + place if place else ''}.",
    }
    count = lambda scene: len(scene["say"].split())
    total = count(title)
    said: list[str] = []

    def take(scene: dict) -> bool:
        nonlocal total
        if total + count(scene) > MAX_WORDS:
            return False
        total += count(scene)
        said.append(scene["say"])
        return True

    short_source = None
    if getattr(site, "description_source", None):
        short_source = "Source: " + site.description_source.split(" (")[0].split(". ")[0]
    place_scenes = [
        s for s in (
            {"kind": "line", "chapter": "The place", "text": x, "say": x, "source": short_source}
            for x in sentences(search_rank.clean_text(site.description))[:MAX_DESCRIPTION]
        )
        if take(s)
    ]

    entry_scenes = []
    for ent in (entries or []):
        if len(entry_scenes) >= MAX_ENTRIES:
            break
        raw_text = (getattr(ent, "body", None) or "").strip() or (getattr(ent, "title", None) or "").strip()
        if not raw_text:
            continue
        author_label = getattr(ent, "author", None) or "Community contributor"
        for line in sentences(search_rank.clean_text(raw_text))[:2]:
            if len(entry_scenes) >= MAX_ENTRIES:
                break
            scene = {
                "kind": "line",
                "chapter": "Community field note",
                "text": line,
                "say": line,
                "source": f"Uploaded by {author_label}",
            }
            if _language_matches(line, lang) and not repeats(line, said) and take(scene):
                entry_scenes.append(scene)

    fact_scenes = []
    for fact in facts:
        if len(fact_scenes) == MAX_FACTS:
            break
        page = f"{ {'page': 'page', 'image': 'scan', 'slide': 'slide'}.get(fact.unit_kind, 'page')} {fact.unit_number}"
        scene = {
            "kind": "line",
            "chapter": "From the archive",
            "text": fact.statement,
            "say": fact.statement,
            "source": f"Approved fact · {page} of the source",
            "link": f"/claim.html?id={fact.id}",
        }
        if _language_matches(fact.statement, lang) and not repeats(fact.statement, said) and take(scene):
            fact_scenes.append(scene)

    date_scenes = []
    for event in timeline:
        if len(date_scenes) == MAX_DATES:
            break
        quote = str(event.get("quote", ""))
        when = ("about " if event.get("approximate") and not event["common_era"].startswith("about ") else "") + event["common_era"].removesuffix(" CE")
        scene = {"kind": "line", "chapter": "Through time", "when": when, "text": quote, "say": quote}
        if quote and _language_matches(quote, lang) and not repeats(quote, said) and take(scene):
            date_scenes.append(scene)

    legend_scenes = [
        s for s in (
            {"kind": "line", "chapter": "The legend", "text": x, "say": x, "source": "Local legend, as recorded in the archive"}
            for x in sentences(getattr(site, "folklore", None) or "")[:2]
        )
        if not repeats(s["say"], said) and take(s)
    ]

    more_scenes = []
    for line in (more or {}).get("sentences", []):
        if total >= MIN_WORDS and total + len(line.split()) > MAX_WORDS:
            break
        scene = {
            "kind": "line",
            "chapter": "More of the story",
            "text": line,
            "say": line,
            "source": f"Source: {more.get('source', 'Wikipedia')}",
            "link": more.get("url"),
        }
        if not repeats(line, said):
            take(scene) and more_scenes.append(scene)

    scenes = [title, *place_scenes, *entry_scenes, *more_scenes, *legend_scenes, *date_scenes, *fact_scenes]
    for scene in scenes:
        scene["key"] = words_hash(scene["say"])
    return scenes


def recorded(slug: str) -> dict:
    """The narration recorded for this monument: {words hash: audio file}, plus the voice used."""
    try:
        manifest = json.loads((NARRATION / "manifest.json").read_text(encoding="utf-8")).get(slug) or {}
    except (OSError, ValueError):
        return {}
    files = {
        item["key"]: f"/assets/narration/{slug}/{item['file']}"
        for item in manifest.get("scenes", [])
        if (NARRATION / slug / item["file"]).exists()
    }
    return {"voice": manifest.get("voice"), "files": files}


async def _localize_scenes(scenes: list[dict], lang: str) -> list[dict]:
    """Translate scene titles, subtitles, captions, spoken text, and sources into lang ('hi' or 'gu')."""
    if lang not in CHAPTER_LABELS:
        return scenes

    chap_map = CHAPTER_LABELS[lang]
    translatable: list[str] = []
    refs: list[tuple[int, str]] = []
    for idx, sc in enumerate(scenes):
        sc["chapter"] = chap_map.get(sc.get("chapter", ""), sc.get("chapter", ""))
        for field in ("name", "sub", "when", "text", "say", "source"):
            val = sc.get(field)
            if isinstance(val, str) and val.strip():
                refs.append((idx, field))
                translatable.append(val)

    translated = await translation.translate_batch(translatable, lang)
    for (idx, field), out_text in zip(refs, translated):
        scenes[idx][field] = out_text
    for sc in scenes:
        sc["key"] = words_hash(sc["say"])
    return scenes


def _pcm_to_wav(pcm: bytes, rate: int = 24000, channels: int = 1) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm)
    return buf.getvalue()


async def _synthesize_neural(text: str, lang: str) -> tuple[bytes, str] | None:
    """Synthesize warm natural voice using Gemini TTS (with Google Translate neural fallback)."""
    if gemini_client.configured():
        prompt = TTS_PROMPTS.get(lang, TTS_PROMPTS["en"]) + text
        voice_name = "Kore"
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}},
            },
        }
        try:
            async with httpx.AsyncClient(timeout=12) as client:
                r = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{TTS_MODEL}:generateContent",
                    headers={"x-goog-api-key": settings.GEMINI_API_KEY},
                    json=body,
                )
            if r.status_code == 200:
                inline = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
                audio_bytes = base64.b64decode(inline["data"])
                mime = str(inline.get("mimeType") or "audio/wav")
                if "l16" in mime.lower() or audio_bytes[:4] != b"RIFF":
                    audio_bytes = _pcm_to_wav(audio_bytes)
                    mime = "audio/wav"
                return audio_bytes, mime
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            pass

    tl = {"hi": "hi", "gu": "gu", "en": "en-IN"}.get(lang, "en-IN")
    words = text.split()
    chunks: list[str] = []
    cur = ""
    for w in words:
        if len(cur) + len(w) + 1 > 180 and cur:
            chunks.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        chunks.append(cur)

    mp3_parts: list[bytes] = []
    try:
        async with httpx.AsyncClient(timeout=10, headers={"User-Agent": "Mozilla/5.0"}) as client:
            for chunk in chunks[:4]:
                r = await client.get(
                    "https://translate.google.com/translate_tts",
                    params={"ie": "UTF-8", "tl": tl, "client": "tw-ob", "q": chunk},
                )
                if r.status_code == 200 and r.content:
                    mp3_parts.append(r.content)
        if mp3_parts:
            return b"".join(mp3_parts), "audio/mpeg"
    except httpx.HTTPError:
        pass
    return None


@router.get("/tts")
async def story_tts(
    text: str = Query(min_length=1, max_length=600),
    lang: Literal["en", "hi", "gu"] = Query(default="hi"),
) -> Response:
    """Natural voice audio synthesis for Hindi, Gujarati, and Indian English story scenes."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    cache_key = hashlib.sha256(f"{lang}\n{cleaned}".encode("utf-8")).hexdigest()
    now = time.monotonic()
    cached = _tts_cache.get(cache_key)
    if cached and cached[0] > now:
        return Response(cached[1], media_type=cached[2], headers={"Cache-Control": "public, max-age=86400"})

    result = await _synthesize_neural(cleaned, lang)
    if result is None:
        raise HTTPException(503, "Natural voice audio is temporarily unavailable.")
    audio_bytes, mime = result
    if len(_tts_cache) >= _TTS_CACHE_MAX:
        _tts_cache.pop(next(iter(_tts_cache)))
    _tts_cache[cache_key] = (now + 3600, audio_bytes, mime)
    return Response(audio_bytes, media_type=mime, headers={"Cache-Control": "public, max-age=86400"})


async def story_for(db: AsyncSession, ref: str, lang: str = "en") -> dict:
    try:
        site_id = uuid.UUID(ref)
    except ValueError:
        match = next((s for s in (await db.execute(select(Site))).scalars().all() if site_slug(s.name) == site_slug(ref)), None)
        if match is None:
            raise HTTPException(404, "No monument with that name.")
        site_id = match.id
    site = await site_service.get_site_detail(db, site_id)
    rows = await db.execute(claims.public_claims().where(ArchiveClaim.site_id == site_id).order_by(ArchiveClaim.id).limit(40))
    facts = [claims.public_output(row) for row in rows]
    entries = (await db.scalars(select(Entry).where(Entry.site_id == site_id).order_by(Entry.created_at.desc()).limit(10))).all()
    items = [{"text": site.description, "key": "description", "source": "description"}]
    items += [{"text": f.statement, "key": str(f.id), "source": "claim"} for f in facts]
    timeline = dates.merge_same_dates(dates.timeline(items))
    scenes = build_scenes(site, timeline, facts, story_texts().get(site.name), entries=entries, lang=lang)
    slug = site_slug(site.name)
    uploaded = await _uploaded_site_photos(db, site)

    voice = None
    if lang == "en":
        audio = recorded(slug)
        for scene in scenes:
            scene["audio"] = audio.get("files", {}).get(scene["key"])
        voice = audio.get("voice") if any(s["audio"] for s in scenes) else None
    else:
        scenes = await _localize_scenes(scenes, lang)
        for scene in scenes:
            scene["audio"] = None

    return {
        "site": {"id": str(site.id), "name": site.name, "slug": slug, "state": site.state, "lat": site.lat, "lng": site.lng},
        "lang": lang,
        "voice": voice,
        "uploaded_photos": len(uploaded),
        "tts_endpoint": "/api/v1/story/tts",
        "scenes": scenes,
    }


@router.get("/{ref}")
async def story(
    ref: str,
    lang: Literal["en", "hi", "gu"] = Query(default="en"),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await story_for(db, ref, lang)
