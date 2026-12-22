# Local application workflow

Updated 10 November 2026. The existing Leaflet atlas and Babylon walkable pilot remain the main experience. The user rejected the first miniature-map design, so `landmarks.html` remains a separate unfinished experiment.

## Start and use

From the project folder run `powershell -File scripts/start-local.ps1`. The default port is 8001. This starts a single local worker, keeps the existing database and binds only to 127.0.0.1. It does not deploy or reset data.

1. Open `http://127.0.0.1:8001/preserve.html` and sign in with an existing researcher or admin account.
2. Select one or more PDF, JPEG, PNG, DOCX or PPTX sources. Record attribution and rights, select an OCR language, then choose **Save and extract**. Each file has its own result; duplicate originals are reused. Failed extraction retains the saved original for retry. Legacy PPT needs LibreOffice.
3. Open a saved source. Preview images or PDFs privately, inspect numbered extracted units, and download the unchanged original when needed. DOCX and PPTX have text-unit previews; original visual layout requires the downloaded file.
4. Choose **Local excerpts** and **Generate draft candidates**. This is deterministic excerpt selection, not AI reasoning. It sends no source data to a provider. Candidate jobs are retained and duplicate requests reuse the same result.
5. Choose **Review as a claim**, select the correct site and optional 3D feature, correct the statement and exact excerpt, and set the field category and evidence classification. Saving creates a draft.
6. Open that draft in **Evidence claims**. Review the source, choose **Approved and searchable**, and add a reviewer note. Public-original permission is separate and covers the entire original file. Approval alone does not expose the original.
7. Find the approved claim through archive search. Open its evidence record, map location or linked feature in the walkable scene. Rejection or withdrawal immediately removes it from public claim queries.

## Adaption setup

Install `requirements-ai.txt` into the same virtual environment. Put `ADAPTION_API_KEY` and `ADAPTION_ORGANIZATION_ID` in the ignored local `.env`, then restart. Do not paste keys into frontend files, Git, or chat.

Use **Check Adaption model access** to run read-only discovery. Set `ADAPTION_MODEL` to a model returned for your account. Verify your organization's current input/output prices and billing currency before setting `AI_INPUT_USD_PER_MILLION`, `AI_OUTPUT_USD_PER_MILLION`, `AI_TOTAL_BUDGET_USD`, and `AI_JOB_CEILING_USD`. The implementation currently budgets USD inference only, not dataset preprocessing credits. Keep `AI_PAID_ENABLED=false` until these are verified. A key alone does not enable paid requests.

After enabling and restarting, choose Adaption for a source, explicitly confirm permission to send its extracted text, and enter a per-request USD limit. No original file is uploaded by this adapter. The request is limited to 12 nonempty units, 24 KB of source JSON, and 2,400 output tokens. Larger sources remain available for manual per-unit review.

The server reserves a conservative byte-based input estimate plus the output bound, records consent and deduplicates before sending one request. Exact excerpts and unit numbers are checked. Malformed output is rejected. Candidate output never creates approved claims. SDK retries are disabled. Ambiguous calls remain `uncertain`; restarts do not resend them.

The budget is a conservative lifetime reservation ledger, not a billing dashboard. Reservations remain held even after success or failure because provider charges are not yet reconciled automatically. Review the provider's usage before increasing the configured total budget. Never delete a job to retry an ambiguous paid call. Multiple worker startup recovery and distributed job execution are not supported in this local pilot.

## Model discovery and import

The experimental map can reuse the three existing GLBs. Preserve includes **Add a miniature to the map** with optional Sketchfab catalogue search. `SKETCHFAB_API_TOKEN` is optional for search and is sent only to the fixed Sketchfab API host. User-entered queries go to Sketchfab only on Search.

Search results link to the original model page and show creator/licence metadata. Download through Sketchfab's authorized account flow, then import a self-contained GLB with embedded textures, creator credit, licence and permission to display/distribute. Import is researcher/admin-only and makes that model available publicly on the local experimental map. Imported models remain labelled illustrative. The local limit is 8 MB by default. Compressed geometry or external texture references must be exported to a compatible embedded GLB first. A new import replaces that site's current miniature; keep your original model files separately.

Automated Sketchfab OAuth download, Meshy generation, automatic model accuracy verification and walkable interiors for arbitrary imported models are not implemented. The three pilot walkable scenes retain their tested collision geometry independently of map miniatures.

## Data and recovery

SQLite stores originals, extracted units, claims, review decisions, draft jobs, budget reservations and imported model bytes. The static pilot GLBs live in `frontend/assets`. Back up the SQLite database with SQLite's backup API or while the server is stopped, plus the `media` directory for legacy field-entry images. Keep backups private. Never run `scripts/seed.py --reset` on a working archive.

Production PostgreSQL/PostGIS and object-storage migration, provider preprocessing and deployment are still release gates.
