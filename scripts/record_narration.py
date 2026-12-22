"""Record the narration of monument stories once, as small MP3 files.

    python scripts/record_narration.py                      # the featured monuments
    python scripts/record_narration.py --site rani-ki-vav   # one monument
    python scripts/record_narration.py --engine gemini --voice Sulafat   # Gemini's voice model instead

The default voice is AI4Bharat's Indic Parler-TTS (an open model, Apache 2.0), called through its free public demo on
Hugging Face. The voice is chosen by a plain description (warm, clear, Indian English, storyteller pace); unlike a
spoken instruction, the description is never read aloud. Each scene of a story (GET /api/v1/story/...) is saved under
frontend/assets/narration/{monument}/, listed in manifest.json with the exact words it was made from. Scenes already recorded with the same words are skipped, so the script can be stopped and run
again (for example after Google's free daily limit). If a story's text changes later, only the changed scenes need
recording; until then the player reads those with the browser's voice.

Parler needs nothing but internet (an HF_TOKEN in .env helps with the demo's queue). Gemini needs GEMINI_API_KEY and
the MP3 encoder used only by this script: pip install lameenc. The narration is an AI voice; the story player says so.
"""
import argparse
import asyncio
import os
import base64
import io
import json
import sys
import time
import wave
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import settings  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.session import AsyncSessionLocal, engine  # noqa: E402
from app.routes.story import NARRATION, story_for  # noqa: E402

MODEL = "gemini-3.8-flash-tts"
PARLER = "https://ai4bharat-indic-parler-tts.hf.space"
PARLER_VOICE = ("Mary speaks in a warm, clear, expressive voice with an Indian English accent, at a calm, slightly slow pace, "
                "like a storyteller narrating a documentary. The recording is very high quality with no background noise.")
FEATURED = ["rani-ki-vav", "adalaj-stepwell", "modhera-sun-temple", "sidi-saiyyed-mosque", "jama-masjid-ahmedabad",
            "champaner-pavagadh-archaeological-park", "dholavira", "somnath-temple", "taj-mahal", "qutb-minar"]
DIRECTION = ("Read this like a warm, clear museum guide telling a story to visitors, with gentle wonder and natural pauses, "
             "in Indian English: ")
TITLE_DIRECTION = "Announce this softly and warmly, like the opening of a heritage documentary, in Indian English: "


class DailyLimit(Exception):
    """Google's free allowance for the voice model is used up for now."""


def to_mp3(audio: bytes) -> tuple[bytes, float]:
    import lameenc

    if audio[:4] == b"RIFF":
        with wave.open(io.BytesIO(audio), "rb") as w:
            rate, channels, pcm = w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())
    else:
        rate, channels, pcm = 24000, 1, audio
    encoder = lameenc.Encoder()
    encoder.set_bit_rate(64)
    encoder.set_in_sample_rate(rate)
    encoder.set_channels(channels)
    encoder.set_quality(2)
    return encoder.encode(pcm) + encoder.flush(), len(pcm) / (2 * channels * rate)


async def speak(client: httpx.AsyncClient, text: str, voice: str, title: bool) -> bytes:
    body = {"contents": [{"parts": [{"text": (TITLE_DIRECTION if title else DIRECTION) + text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    for attempt in range(3):
        response = await client.post(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                                     json=body, headers={"x-goog-api-key": settings.GEMINI_API_KEY})
        if response.status_code == 429:
            if "quota" in response.text.lower() or attempt == 2:
                raise DailyLimit()
            await asyncio.sleep(20 * (attempt + 1))
            continue
        if response.status_code >= 500 and attempt < 2:
            await asyncio.sleep(5 * (attempt + 1))
            continue
        response.raise_for_status()
        return base64.b64decode(response.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    raise DailyLimit()


async def speak_parler(client: httpx.AsyncClient, text: str) -> bytes:
    """One passage from the Indic Parler-TTS demo: start a job, wait for it, download the MP3 it made."""
    token = os.environ.get("HF_TOKEN") or env_value("HF_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    for attempt in range(4):
        start = await client.post(f"{PARLER}/gradio_api/call/generate_finetuned", json={"data": [text, PARLER_VOICE]}, headers=headers)
        if start.status_code != 200:
            await asyncio.sleep(15 * (attempt + 1))
            continue
        event, kind, payload = start.json()["event_id"], None, None
        async with client.stream("GET", f"{PARLER}/gradio_api/call/generate_finetuned/{event}", headers=headers) as stream:
            async for line in stream.aiter_lines():
                if line.startswith("event:"):
                    kind = line.split(":", 1)[1].strip()
                elif line.startswith("data:") and kind in ("complete", "error"):
                    payload = line.split(":", 1)[1].strip()
                    break
        if kind != "complete" or not payload:
            await asyncio.sleep(15 * (attempt + 1))          # the free demo was busy: wait and try again
            continue
        item = json.loads(payload)[0]
        audio = await client.get(f"{PARLER}/gradio_api/file={item['path']}", headers=headers)
        if audio.status_code == 200 and audio.content.startswith((b"ID3", b"\xff\xfb", b"\xff\xf3")):
            return audio.content
    raise DailyLimit()


def env_value(name: str) -> str | None:
    env = Path(__file__).resolve().parent.parent / ".env"
    if not env.exists():
        return None
    return next((line.split("=", 1)[1].strip() for line in env.read_text(encoding="utf-8").splitlines() if line.startswith(f"{name}=")), None)


async def main(slugs: list[str], voice: str, provider: str) -> None:
    if provider == "gemini" and not settings.GEMINI_API_KEY:
        raise SystemExit("GEMINI_API_KEY is not set in .env.")
    if provider == "parler":
        voice = "Indic Parler-TTS (AI4Bharat)"
    await init_db()
    manifest_path = NARRATION / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    made = 0
    try:
        async with httpx.AsyncClient(timeout=600, follow_redirects=True) as client:
            for slug in slugs:
                async with AsyncSessionLocal() as db:
                    story = await story_for(db, slug)
                entry = manifest.get(slug) or {}
                if entry.get("voice") not in (None, voice):
                    entry = {}                                   # a different voice: record the whole story again
                done = {item["key"]: item for item in entry.get("scenes", []) if (NARRATION / slug / item["file"]).exists()}
                folder = NARRATION / slug
                folder.mkdir(parents=True, exist_ok=True)
                scenes = []
                for index, scene in enumerate(story["scenes"]):
                    if scene["key"] in done:
                        scenes.append(done[scene["key"]])
                        continue
                    started = time.time()
                    if provider == "parler":
                        mp3 = await speak_parler(client, scene["say"])
                        seconds = None                      # the demo's MP3 does not say its length; the player does not need it
                    else:
                        audio = await speak(client, scene["say"], voice, scene["kind"] == "title")
                        mp3, seconds = to_mp3(audio)
                    name = f"{index:02d}-{scene['key']}.mp3"
                    (folder / name).write_bytes(mp3)
                    scenes.append({"key": scene["key"], "file": name, "seconds": round(seconds, 1) if seconds else None, "words": scene["say"][:80]})
                    made += 1
                    print(f"  {story['site']['name']} scene {index + 1}/{len(story['scenes'])}: {(f'{seconds:.1f} s, ' if seconds else '')}{len(mp3) // 1024} KB ({time.time() - started:.0f} s)")
                    manifest[slug] = {"voice": voice, "model": "ai4bharat/indic-parler-tts" if provider == "parler" else MODEL, "scenes": scenes}      # save as we go
                    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
                # drop recordings whose words are no longer in the story
                keep = {s["file"] for s in scenes}
                for old in folder.glob("*.mp3"):
                    if old.name not in keep:
                        old.unlink()
                manifest[slug] = {"voice": voice, "model": "ai4bharat/indic-parler-tts" if provider == "parler" else MODEL, "scenes": scenes}
                manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"{story['site']['name']}: {len(scenes)} scenes recorded")
    except DailyLimit:
        print("The voice service is busy or its free allowance is used up for now. Run this again later: it continues where it stopped.")
    finally:
        await engine.dispose()
    print(f"Recorded {made} new scene(s).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", action="append", help="a monument's readable name, e.g. rani-ki-vav (repeatable)")
    parser.add_argument("--engine", choices=["parler", "gemini"], default="parler")
    parser.add_argument("--voice", default="Sulafat", help="Gemini voice name (only with --engine gemini)")
    args = parser.parse_args()
    asyncio.run(main(args.site or FEATURED, args.voice, args.engine))
