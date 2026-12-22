# Virasat Atlas architecture

## Current application

FastAPI serves the static frontend and `/api/v1`. Leaflet provides the map at `/index.html`. Babylon.js loads the Old Ahmedabad pilot at `/`. Preserve uses backend JWT authentication and archive roles. SQLAlchemy uses SQLite locally and has a PostGIS configuration for Docker. Existing site and field-entry search uses word and character TF-IDF, with optional dense matching. Approved archive statements use a live SQL query so withdrawal is immediately reflected. [Application](../app/main.py) · [Configuration](../app/core/config.py) · [Search](../app/routes/search.py)

Current archive originals are bytes in the local database, separate from the public field-entry media directory. The four archive tables hold original documents, numbered extracted units, claims linked to a unit and site UUID, and append-only review revisions. The API exposes an original publicly only when its linked claim is approved and original sharing is enabled. The browser resolves pilot structures by seeded site name today. [Archive models](../app/models/archive.py) · [Archive routes](../app/routes/archive.py) · [Explore](../frontend/explore.js)

## Architecture evaluation

| Component | Recommendation and rationale |
| --- | --- |
| Frontend | Preserve the static JS and Leaflet map. Keep Babylon.js isolated in Explore. Introduce TypeScript gradually for the manifest, typed API responses and job state where the added build step pays off. |
| Backend | Keep FastAPI, Pydantic and SQLAlchemy. Put remote operations in a worker with durable job ownership and an adapter. Retain existing field OCR and optional Gemini tagging as their own workflows. |
| Database | Keep SQLite for local development. Use PostgreSQL/PostGIS for release persistence and geospatial queries. Add versioned migrations and a SQLite-to-PostgreSQL rehearsal with stable UUIDs and source-unit numbers. |
| 3D | Deliver GLB/glTF via a versioned manifest. Use Blender for editable meshes and low-detail/collision exports. Consider photogrammetry where captures, permissions and hardware are available. Keep the verified illustrative meshes for the initial pilot. |
| Storage | Use private S3-compatible buckets for originals and derived evidence. Keep object keys, hashes, rights and relationships in PostgreSQL. Deliver rights-cleared GLBs through an independently cacheable asset path. Add a local storage adapter for development. |
| AI | Put Adaption behind the archive provider interface. Maintain deterministic local extraction and manual review. Keep provider job accounting and source-linked draft creation on the backend. |
| Search | Preserve the current multilingual baseline first. Evaluate PostgreSQL FTS with a simple configuration and Unicode normalization, and compare trigram or existing character matching on the three pilot languages. Keep approval filtering authoritative in the database. |

## API contracts

All paths below are relative to `/api/v1`.

| Contract | Current or proposed behavior |
| --- | --- |
| `POST /archive` | Current researcher/admin upload for one file plus source, rights and OCR language. Returns metadata and state, including the existing record for duplicate bytes from the same uploader. Batch intake can initially orchestrate multiple independent calls. |
| `GET /archive/{id}`, `POST /archive/{id}/process`, `GET /archive/{id}/original` | Current private detail, extraction or retry, and unchanged original download. Keep the local contract for users without Adaption access. |
| `POST /archive/{id}/claims`, `PATCH /archive/claims/{id}`, `GET /archive/claims/{id}/history` | Current draft creation, revision-checked review, and decision history. Add structured candidate fields and evidence classification behind compatible schemas. |
| `GET /claims?site_id=…&feature=…`, `GET /claims/{id}`, `GET /claims/{id}/original` | Current public approved evidence. The original endpoint additionally requires a separate grant. Add scoped preview endpoints for permitted source units. |
| `GET /search?q=…&state=…` | Current sites, field entries and approved claims. Add optional type, period and feature filters while retaining the unfiltered response shape. |
| `POST /archive/{id}/ai-jobs`, `GET /archive/ai-jobs/{job_id}`, `POST /archive/ai-jobs/{job_id}/confirm` | Proposed app endpoints for a scoped quote or job request, redacted job status, and explicit launch confirmation. Persist idempotency, scoped quote and expiry. Use role checks, and handle stale confirmation and budget denial without submitting a job. |
| `GET /pilot/manifest` | Proposed release contract for version, local origin, site UUIDs, entrances, stable feature keys, asset URLs/checksums, levels of detail and rights attribution. Keep existing map URLs as fallback. |

## Data and asset migration

Preserve existing users, entries, sites, documents, review revisions and source numbering. Add structured candidate metadata, egress and publication rights, AI jobs and usage reservations, and a pilot manifest referencing site UUIDs. Backfill object keys from the database blobs. Verify hashes and authorization on every staged copy before switching reads. Keep old blob reads available until restore and rollback pass. Check which deployment role can enable PostGIS and run migrations before moving the service.

Maintain original capture or model sources with an attribution and rights record. Document the coordinate origin, metre scale and model alignment in the manifest. Export small GLBs and low-detail geometry separately from simplified colliders. Load the flagship first, fetch other assets as needed, and show a bounded fallback when an asset fails. Validate assets for geometry, texture size, placement and hotspot IDs. [Pilot source inventory](../samples/pilot-sources.md)

## Deployment and reliability

The checked-in Render blueprint describes a free service with ephemeral SQLite. Treat it as a demo target until durable persistence is provisioned. The release needs managed PostgreSQL/PostGIS, private object storage, backend secrets, worker ownership, health checks, bounded request sizes and observable job errors. Extend CI to cover archive migrations and role access on PostGIS, then rehearse object recovery and deployment rollback. [Render blueprint](../render.yaml) · [Docker Compose](../docker-compose.yml) · [CI](../.github/workflows/ci.yml)

Prioritize data loss, accidental publication or egress, duplicate charges, mixed-script OCR errors, mismatched provider page indices, unsupported provider capabilities, and broken CDN/model loads. Release testing must cover a restart with the same database and storage, plus a browser trace of the full journey on the approved target.
