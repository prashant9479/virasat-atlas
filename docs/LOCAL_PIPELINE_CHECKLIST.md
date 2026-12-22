# Local application pipeline

Requested 9 November 2026. Scope is the full local application, including miniature landmarks on the map. Deployment remains deferred.

10 November design correction: the user rejected the new miniature-map appearance. Restore the original atlas and walkable scene as the main navigation. Keep `/landmarks.html` as an unfinished, separate experiment. Continue the archive pipeline without replacing the established map design.

- [x] Persist draft-generation jobs with source references, consent, deduplication and spending controls.
- [x] Provide a free local excerpt path and a separately configured Adaption adapter (SDK tested with mocked transport; live account run pending).
- [x] Support batch source intake, authenticated PDF/image previews, draft review and publishing. Word and slide layout inspection uses original download.
- [x] Connect approved evidence to searchable sites and the walkable pilot; experimental miniatures use the same evidence.
- [x] Add a shared landmark manifest, model attribution, and local GLB intake.
- [x] Prepare optional Sketchfab discovery without exposing credentials (mocked provider validation; account check pending).
- [x] Run backend tests: **151 passed**, one dependency deprecation warning. Browser verified sign-in, local candidate generation, claim review and approval, persisted state after restart, and private PDF page preview using a separate synthetic test archive.
- [x] Restore the original atlas and original walkable view as the main application navigation.
- [ ] Finish the miniature map visual design to the user's satisfaction. The current experiment is not an accepted design or an accurate digital twin.
- [ ] Supply provider configuration and approved limits, then verify live Adaption model access and one consented draft run.
- [ ] Check licensed models from the actual provider account and import suitable detailed landmark assets.
- [ ] Complete browser/device performance checks and remaining Phase 1 release gates.

- [x] 10 November, later: English translation of Hindi/Gujarati entries and extracted pages (free MyMemory API, cached, budgeted, labelled).
- [x] A 3D viewer for every site: embedded real Sketchfab scans with researcher approve/reject in Preserve, a generic walk-inside model by site type, and an optional real ground-plan from OpenStreetMap.
- [x] Claim search matches words in any order. CORS allows PATCH.
- [x] Real database: 93 sites across 17 states imported from Wikidata, two sample sources and three approved claims loaded.
- [ ] Photo-to-3D pipeline (the problem statement's pathway 1). Deferred. A free one-photo AI test was rejected on quality; paid tools are out of budget.
- [x] Ask the archive: grounded, cited answers from approved claims, site records and entries only; withheld when ungrounded; falls back to plain records without Gemini.
- [x] Identify a monument from a photo with Gemini vision over the archive's own site list; opt-in consent; low confidence is never a match.
- [x] Knowledge graph with an evidence status on every edge, and a viewer.
- [x] Per-line OCR confidence and a correction screen with history that protects claim excerpts.
- [x] Deployment prep: bundled Wikidata sites, sample archive loaded on start, Dockerfile and start script updated. A push to GitHub and the Render service's GEMINI_API_KEY are still needed for the live link.
- [x] Optional Gemini (vision-language model) page reading in Preserve: opt-in with rights and consent, daily page budget, Tesseract fallback, engine recorded per source, re-read allowed only while no claim quotes the text. Tested on one degraded Hindi scan (exact vs two Tesseract errors).
- [x] Pathway 2 tested on real historical material (Sanskrit and 1674 Devanagari manuscripts, an 1902 Gujarati-language journal page, a 17th-century Jain folio, a Modi verse). Tesseract failed on all (27 to 49 per cent confidence); Gemini read them. Found and fixed: AI output stored without checking for runaway repetition, no retry on Google overload, no hint when confidence is low.
- [x] Gemini translation with a heritage glossary, automatic fallback to the free service, explicit consent for private pages, and a visible warning about the free service.
- [ ] Not verified: Gujarati-script handwriting (no free sample found), Modi script accuracy, and a measured accuracy figure. Confirm the free-tier data terms before using AI reading on private archives.
- [ ] Import the remaining Wikidata building types (temples, forts, palaces, mausoleums, memorials) when Wikidata lifts its rate limit.

Working local pipeline: upload → extraction → draft candidate → explicit human review → approved claim → search / site / 3D feature. No cloud deployment or paid provider call was performed.

See [local setup and provider controls](LOCAL_PIPELINE_GUIDE.md). The full application is a working local pilot, not a completed production release.

No credential-dependent or paid result is considered verified without an actual authorized provider run. Optional hosted preprocessing, production storage migration and deployment remain separate release gates in the Phase 1 plan.
