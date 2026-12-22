# Virasat Atlas | विरासत

**India's heritage as a living archive: on a map, in 360° and 3D, narrated, and answerable, with every fact sourced.**

Submission for **HC26-CULT01**, *Digital Revitalisation of Unstructured Cultural & Architectural Heritage Archives* (IIT Gandhinagar, Blithchron).
Pathways: **Geospatial / Immersive Web** (primary) and **Archival NLP / OCR** (secondary).

**Live:** https://virasat-atlas.onrender.com &nbsp;·&nbsp; **Demo guide:** https://virasat-atlas.onrender.com/guide.html

> Free hosting sleeps when idle: the first visit can take up to a minute to wake the server.

![The map with Rani ki Vav open](docs/screenshots/map.jpg)

## The problem

Heritage knowledge sits in unstructured piles: travel journals, scanned Hindi and Gujarati documents, photographs, folklore notes. It cannot be searched, it is not on a map, and material in Indian languages is invisible to English search. What one researcher learns is lost to the next, and what reaches the public is rarely sourced.

## What Virasat Atlas does

| | |
|---|---|
| **124 monuments in 20 states** | On one map, with type, era, century, 17 UNESCO sites, credited Wikimedia photos and sourced descriptions. Search in English, हिन्दी or ગુજરાતી, with typos and transliteration. |
| **Watch the story** | Every monument has a narrated film of about a minute: its photos, dates and sourced facts, read by an AI narrator (AI4Bharat's Indic Parler-TTS). 1,051 recorded scenes; every sentence is credited on screen. |
| **Ask about this monument** | Ask any question in the monument's panel. The AI answers only from that monument's records, cites a source for every sentence, and says so when the records do not know. |
| **Ask the archive** | The same grounded answers across the whole archive, in English, Hindi or Gujarati, with Hindi sources translated. |
| **360° and Aerial 3D** | Real 360° imagery for 28 monuments (Google Street View and Mapillary, official embeds), moving between viewpoints, and a 3D satellite fly-over with numbered spots that drop you into the 360° view. |
| **Rebuilt from photos** | Rani ki Vav and the Taj Mahal reconstructed in 3D from 168 and 102 free Wikimedia photos (structure from motion), every photo credited. |
| **Preserve** | Researchers upload PDF, Word, PowerPoint or scans; OCR (Tesseract, or Gemini for manuscripts) reads Hindi, Gujarati and English; claims are drafted, checked against the exact quote and approved with a recorded history. |
| **Proof for every fact** | Approved facts link to the page and quote they come from. A monument passport puts photo, dates and sourced facts on one printable page with QR codes. |
| **Knowledge graph** | Sites linked to periods, types, states, themes, nearby sites and reviewed claims, each link labelled with its evidence. |
| **Identify from a photo** | Upload a photo and the AI picks which archive monument it shows, or says it is not sure. |
| **Three languages** | The interface switches between English, हिन्दी and ગુજરાતી; Hindi notes can be shown in Gujarati script, translated and read aloud. |

## Screenshots

| | |
|---|---|
| ![Ask about this monument](docs/screenshots/ask-monument.jpg) **Ask about this monument:** an answer from its own records, with numbered sources | ![Narrated story](docs/screenshots/story.jpg) **Watch the story:** a narrated film built from the monument's records |
| ![360 Tours](docs/screenshots/360-tours.jpg) **360° Tours:** 28 monuments with real street-level imagery | ![Aerial 3D on satellite](docs/screenshots/aerial-3d.jpg) **Aerial 3D:** satellite fly-over with numbered 360° spots |
| ![3D reconstruction](docs/screenshots/reconstruction.jpg) **Rebuilt from photos:** 5,67,305 coloured points from 168 free photos | ![Ask the archive](docs/screenshots/ask-archive.jpg) **Ask the archive:** a Hindi source, quoted and translated |
| ![Knowledge graph](docs/screenshots/knowledge-graph.jpg) **Knowledge graph:** every link labelled with its evidence | ![Monument passport](docs/screenshots/passport.jpg) **Monument passport:** sourced facts on one printable page |

## Try it in 90 seconds

Open the live site and press **Take the tour**. It walks through Rani ki Vav: the map, credited photos, a Hindi field note translated and read aloud, an approved fact with its source, a cited answer, the narrated story, the 360° view and the 3D reconstruction.

## Technology

| Layer | What we use |
|---|---|
| Backend | Python, FastAPI, async SQLAlchemy, Pydantic; PostgreSQL on Supabase for the live site, SQLite locally |
| Frontend | Plain JavaScript, HTML and CSS (no build step); Leaflet, MapLibre GL, three.js, Cytoscape.js |
| Search | Hybrid word and character TF-IDF (scikit-learn), so Hindi, Gujarati, transliteration and typos all match |
| AI | Google Gemini for grounded answers, photo identification, manuscript reading, tagging and translation; AI4Bharat Indic Parler-TTS for narration, recorded once on Kaggle's free GPUs |
| OCR | Tesseract (Hindi, Gujarati, English), with Gemini as the opt-in manuscript reader |
| Maps and imagery | OpenStreetMap and OpenFreeMap, MapTiler satellite through a cached backend proxy, Google Street View and Mapillary embeds, Wikimedia Commons photos |
| 3D | COLMAP structure from motion on Kaggle, viewed with three.js; Sketchfab embeds for existing scans |
| Hosting | Render (Docker), Cloudflare in front |

```mermaid
flowchart LR
    UI["Browser<br/>map, story, 360°, 3D"] -->|REST /api/v1| API["FastAPI"]
    API --> ASK["Ask<br/>retrieve, then Gemini with citations"]
    API --> S["Search index<br/>word + char TF-IDF"]
    API --> P["Preserve<br/>OCR, claims, review"]
    API --> ST["Story<br/>scenes + recorded narration"]
    API --> TL["Tile proxy<br/>MapTiler, cached"]
    API --> DB[("PostgreSQL / SQLite")]
    ASK -.-> S
```

## Trust and sources

- Answers use **public, reviewed records only** and every sentence cites one; an answer that cites nothing real is withheld.
- Facts become public only after a researcher approves them against the exact quoted passage; every decision is recorded.
- Story text comes from the monument's own records and its Wikipedia article (CC BY-SA 4.0), credited under each sentence. Recordings are tied to the exact words: if the text changes, the old audio is not used.
- Photos, imagery and maps carry their photographer, licence or provider on screen.

## Security

- Passwords hashed with bcrypt; signed tokens that expire after 30 minutes; researcher-only routes for Preserve and review.
- Rate limits: 5 sign-in attempts a minute per account, plus limits on OCR, uploads and every AI feature, with daily AI budgets.
- Security headers on every response: a Content-Security-Policy that allows only known scripts, HSTS, X-Frame-Options, Referrer-Policy and Permissions-Policy.
- Uploads are size-limited and type-checked; contributed photos are re-encoded without EXIF location data.
- External APIs are called from the backend only, with caching; keys live in environment settings, never in the code.
- Private sources and drafts are never shown publicly or sent to the AI; instructions inside documents are treated as data.

## Run it locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add keys for the optional features
python scripts/seed.py          # demo data
uvicorn app.main:app --port 8000
```

Open http://localhost:8000. On Windows, `./scripts/start-local.ps1 -Port 8002` does the same. Docker: `docker compose up --build`.

| Optional setting | Turns on |
|---|---|
| `GEMINI_API_KEY` | Ask, Identify, AI manuscript reading, tagging and translation |
| `MAPTILER_KEY` | Satellite imagery in Aerial 3D |
| `DATABASE_URL` | A permanent PostgreSQL database (see [docs/DATABASE.md](docs/DATABASE.md)) |
| Tesseract with `hin`, `guj`, `eng` | OCR in Preserve |

The narration recordings are already in `frontend/assets/narration`. To record new ones: `python scripts/export_story_scripts.py --all`, then `python kaggle_narration/launch.py` (runs on Kaggle's free GPUs) and `python kaggle_narration/finish.py`.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

255 tests cover the tagger, multilingual search, trails, the API, Preserve and the review flow, dates, regions, the story builder and its sentence splitting, grounded answers for one monument, rate limits and security headers.

## Honest limitations

- AI answers, identification and translation can be wrong; the sources are always shown so they can be checked. Gemini's free tier is sometimes busy, and then the most relevant records are shown instead of an answer.
- Narration is an AI voice. Eight monuments have no matching Wikipedia article, so their stories are shorter (6 to 54 seconds).
- 360° imagery exists for 28 of 124 monuments; Google's own arrows inside embedded photo spheres can lead to empty panoramas, so we move between our own verified viewpoints instead.
- Only two monuments have a photo reconstruction; the method needs about 100 good photos of a site.
- Tesseract is weak on manuscripts and handwriting; Gemini reads them far better but sends page images to Google, so it is opt-in.
- Some descriptions come from Wikipedia and are marked unreviewed until a researcher checks them. The field entries are demo content.

## Roadmap

- More photo reconstructions, and visitors contributing photos toward them (the contribution flow exists)
- Narration in Hindi and Gujarati with the same Indic Parler-TTS model
- IndicTrans2 or Bhashini for translation, and a transformer OCR model for manuscripts
- A researcher review queue for Wikipedia descriptions, and more states

## Credits and license

Narration voice: [AI4Bharat Indic Parler-TTS](https://huggingface.co/ai4bharat/indic-parler-tts) (Apache 2.0). Text: Wikipedia contributors (CC BY-SA 4.0). Photos: Wikimedia Commons contributors (licences on each photo). Maps: OpenStreetMap contributors, OpenFreeMap, MapTiler. 360° imagery: Google Street View and Mapillary contributors. Site data: Wikidata (CC0).

The backend started from a FastAPI template written for an earlier project (SafeRoute). Released under the MIT License (see `LICENSE`).
