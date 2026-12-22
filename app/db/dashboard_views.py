"""A readable dashboard of the live data, for PostgreSQL (Supabase).

The app's own tables stay as they are (ids, JSON, binary files). On every start this adds, in a separate `dashboard`
schema, plain views that show one thing each: monument names instead of ids, newest first, times in India time,
no file contents and no password hashes. In Supabase: Table Editor > schema "dashboard".

It also describes every app table and switches on Row Level Security for them. Supabase publishes the `public`
schema through its web API; with RLS on and no policies, that API returns nothing, while the app (which connects as the
tables' owner) is unaffected. The `dashboard` schema is not published.
Two workers start at once, so the work runs under an advisory lock; a failure is logged and never stops the app.
"""
import os

from sqlalchemy import text

from app.db.session import engine
from app.utils.logger import get_logger

logger = get_logger("dashboard")

IST = "AT TIME ZONE 'Asia/Kolkata'"
# Photos are stored as file data, which Supabase's table view cannot show: the views give a link that opens each one
# through the live site instead. Render sets RENDER_EXTERNAL_URL to the site's own address.
SITE = os.environ.get("RENDER_EXTERNAL_URL", "https://virasat-atlas.onrender.com").rstrip("/").replace("'", "")
WHEN = f"to_char({{col}} {IST}, 'DD Mon YYYY, HH24:MI')"

TABLE_NOTES = {
    "sites": "The monuments on the map (one row per monument). Readable copy: dashboard.monuments.",
    "entries": "Field entries (notes, photos, folklore) added by visitors and researchers. Readable: dashboard.field_entries.",
    "entry_images": "Photo files attached to field entries (binary).",
    "users": "Accounts. Passwords are bcrypt hashes. Readable without hashes: dashboard.users.",
    "archive_documents": "Preserve uploads: the original file and its processing status. Readable: dashboard.archive_uploads.",
    "archive_source_units": "The text of each page, image or slide of an upload, as read by OCR.",
    "archive_claims": "Facts drafted from uploads. Approved ones are public. Readable: dashboard.facts_approved, dashboard.facts_to_review.",
    "archive_decisions": "Every review decision on a fact (who, when, what). Readable: dashboard.review_history.",
    "archive_unit_edits": "Corrections researchers made to OCR text. Readable: dashboard.ocr_corrections.",
    "photo_contributions": "Photos visitors gave for 3D reconstruction, waiting for review. Readable: dashboard.photo_contributions.",
    "ai_jobs": "AI drafting jobs run in Preserve. Readable: dashboard.ai_jobs.",
    "ai_budget": "Running total of the paid AI budget reserved.",
    "real_model_reviews": "Researcher decisions on matched 3D scans.",
    "landmark_assets": "3D models uploaded for monuments (binary).",
}

VIEWS = {
    "summary": """
        SELECT 'Monuments' AS "What", count(*) AS "How many" FROM sites
        UNION ALL SELECT 'States with monuments', count(DISTINCT state) FROM sites
        UNION ALL SELECT 'UNESCO World Heritage monuments', count(*) FROM sites WHERE unesco
        UNION ALL SELECT 'Field entries', count(*) FROM entries
        UNION ALL SELECT 'Field entries with a photo', count(*) FROM entries WHERE image_path IS NOT NULL
        UNION ALL SELECT 'Preserve uploads', count(*) FROM archive_documents
        UNION ALL SELECT 'Facts approved (public)', count(*) FROM archive_claims WHERE status = 'approved'
        UNION ALL SELECT 'Facts waiting for review', count(*) FROM archive_claims WHERE status NOT IN ('approved', 'rejected')
        UNION ALL SELECT 'OCR corrections', count(*) FROM archive_unit_edits
        UNION ALL SELECT 'Photo contributions waiting', count(*) FROM photo_contributions WHERE status = 'pending'
        UNION ALL SELECT 'Accounts', count(*) FROM users""",
    "live_activity": f"""
        SELECT {{when}} AS "When (IST)", feed."What happened", feed."Monument", feed."Details", feed."By" FROM (
          SELECT e.created_at AS t, 'New field entry' AS "What happened", s.name AS "Monument",
                 e.title || ' (' || e.kind || ', ' || e.language || ')' AS "Details", e.author AS "By" FROM entries e LEFT JOIN sites s ON s.id = e.site_id
          UNION ALL
          SELECT d.created_at, 'Upload to Preserve', NULL, d.filename || ' (' || d.status || ')', u.name
            FROM archive_documents d LEFT JOIN users u ON u.id = d.uploaded_by
          UNION ALL
          SELECT x.created_at, 'Fact ' || x.status, s.name, left(x.statement, 120), u.name
            FROM archive_decisions x LEFT JOIN sites s ON s.id = x.site_id LEFT JOIN users u ON u.id = x.actor_id
          UNION ALL
          SELECT o.created_at, 'OCR text corrected', NULL, 'page ' || o.unit_number || coalesce(': ' || o.note, ''), u.name
            FROM archive_unit_edits o LEFT JOIN users u ON u.id = o.editor_id
          UNION ALL
          SELECT p.created_at, 'Photo contributed (' || p.status || ')', s.name, p.width || ' x ' || p.height || ' px', p.contributor
            FROM photo_contributions p LEFT JOIN sites s ON s.id = p.site_id
          UNION ALL
          SELECT created_at, 'New account', NULL, role, name FROM users
        ) feed
        ORDER BY feed.t DESC LIMIT 500""".replace("{when}", WHEN.format(col="feed.t")),
    "monuments": """
        SELECT s.name AS "Monument", s.state AS "State", s.district AS "District",
               replace(s.site_type, '-', ' ') AS "Type", s.era AS "Era",
               CASE WHEN s.century < 0 THEN (-s.century) || ' century BCE' WHEN s.century IS NOT NULL THEN s.century || ' century' END AS "Century",
               s.unesco AS "UNESCO",
               (SELECT count(*) FROM entries e WHERE e.site_id = s.id) AS "Field entries",
               (SELECT count(*) FROM archive_claims c WHERE c.site_id = s.id AND c.status = 'approved') AS "Approved facts",
               (SELECT count(*) FROM photo_contributions p WHERE p.site_id = s.id) AS "Photos contributed",
               s.description AS "Description", s.description_source AS "Description source",
               s.lat AS "Latitude", s.lng AS "Longitude", s.id AS "Id"
          FROM sites s ORDER BY s.state, s.name""",
    "field_entries": f"""
        SELECT {WHEN.format(col='e.created_at')} AS "Added (IST)", e.title AS "Title", s.name AS "Monument",
               coalesce(e.state, s.state) AS "State", e.kind AS "Kind", e.language AS "Language", e.author AS "Author",
               CASE WHEN e.image_path IS NOT NULL THEN '{SITE}/media/' || e.image_path END AS "Photo (open link)", e.body AS "Text", e.lat AS "Latitude", e.lng AS "Longitude", e.id AS "Id"
          FROM entries e LEFT JOIN sites s ON s.id = e.site_id ORDER BY e.created_at DESC""",
    "photos": f"""
        SELECT {WHEN.format(col='i.created_at')} AS "Added (IST)", '{SITE}/media/' || i.name AS "Photo (open link)",
               e.title AS "Field entry", s.name AS "Monument", e.author AS "By", i.content_type AS "Type",
               round(octet_length(i.data) / 1024.0) AS "Size (KB)", i.name AS "File name"
          FROM entry_images i LEFT JOIN entries e ON e.image_path = i.name LEFT JOIN sites s ON s.id = e.site_id
         ORDER BY i.created_at DESC""",
    "facts_approved": """
        SELECT s.name AS "Monument", c.statement AS "Fact", c.excerpt AS "Quoted from the source",
               d.filename AS "Source file", d.source AS "Source", c.unit_number AS "Page",
               c.public_original AS "Original is public", c.id AS "Id"
          FROM archive_claims c JOIN sites s ON s.id = c.site_id JOIN archive_documents d ON d.id = c.document_id
         WHERE c.status = 'approved' ORDER BY s.name, c.unit_number""",
    "facts_to_review": """
        SELECT s.name AS "Monument", c.status AS "Status", c.statement AS "Fact", c.excerpt AS "Quoted from the source",
               d.filename AS "Source file", c.unit_number AS "Page", c.id AS "Id"
          FROM archive_claims c JOIN sites s ON s.id = c.site_id JOIN archive_documents d ON d.id = c.document_id
         WHERE c.status NOT IN ('approved', 'rejected') ORDER BY s.name""",
    "review_history": f"""
        SELECT {WHEN.format(col='x.created_at')} AS "When (IST)", u.name AS "Reviewer", x.status AS "Decision",
               s.name AS "Monument", x.statement AS "Fact", x.note AS "Note", x.revision AS "Revision"
          FROM archive_decisions x LEFT JOIN users u ON u.id = x.actor_id LEFT JOIN sites s ON s.id = x.site_id
         ORDER BY x.created_at DESC""",
    "archive_uploads": f"""
        SELECT {WHEN.format(col='d.created_at')} AS "Uploaded (IST)", d.filename AS "File", d.media_type AS "Type",
               round(d.size_bytes / 1024.0) AS "Size (KB)", d.source AS "Source", d.rights AS "Rights",
               d.ocr_language AS "OCR language", d.ocr_engine AS "Read by", d.status AS "Status",
               (SELECT count(*) FROM archive_source_units su WHERE su.document_id = d.id) AS "Pages",
               (SELECT count(*) FROM archive_claims c WHERE c.document_id = d.id AND c.status = 'approved') AS "Approved facts",
               u.name AS "Uploaded by", d.error AS "Error", d.id AS "Id"
          FROM archive_documents d LEFT JOIN users u ON u.id = d.uploaded_by ORDER BY d.created_at DESC""",
    "ocr_corrections": f"""
        SELECT {WHEN.format(col='o.created_at')} AS "When (IST)", d.filename AS "File", o.unit_number AS "Page",
               u.name AS "Corrected by", o.before AS "Before", o.after AS "After", o.note AS "Note"
          FROM archive_unit_edits o LEFT JOIN archive_documents d ON d.id = o.document_id LEFT JOIN users u ON u.id = o.editor_id
         ORDER BY o.created_at DESC""",
    "photo_contributions": f"""
        SELECT {WHEN.format(col='p.created_at')} AS "Given (IST)", s.name AS "Monument", p.contributor AS "Contributor",
               p.width || ' x ' || p.height AS "Size (px)", p.status AS "Status", u.name AS "Reviewed by",
               {WHEN.format(col='p.reviewed_at')} AS "Reviewed (IST)",
               'Private until approved: open Preserve > Photo review ({SITE}/preserve.html)' AS "How to see the photo", p.id AS "Id"
          FROM photo_contributions p LEFT JOIN sites s ON s.id = p.site_id LEFT JOIN users u ON u.id = p.reviewed_by
         ORDER BY p.created_at DESC""",
    "ai_jobs": f"""
        SELECT {WHEN.format(col='j.created_at')} AS "When (IST)", d.filename AS "File", j.provider AS "Provider", j.model AS "Model",
               j.status AS "Status", j.consent AS "Consent given", u.name AS "Run by", j.error AS "Error"
          FROM ai_jobs j LEFT JOIN archive_documents d ON d.id = j.document_id LEFT JOIN users u ON u.id = j.actor_id
         ORDER BY j.created_at DESC""",
    "users": f"""
        SELECT name AS "Name", email AS "Email", role AS "Role", {WHEN.format(col='created_at')} AS "Joined (IST)", id AS "Id"
          FROM users ORDER BY created_at DESC""",
}

VIEW_NOTES = {
    "summary": "Totals at a glance.",
    "live_activity": "Everything that happened, newest first: entries, uploads, review decisions, corrections, photos, accounts.",
    "photos": "Every field-entry photo, newest first. Copy the link into the browser to see the picture.",
    "monuments": "Every monument with its counts of entries, approved facts and photos.",
    "field_entries": "Field entries, newest first, with the monument name.",
    "facts_approved": "Public facts with the exact quote and the page they come from.",
    "facts_to_review": "Drafted facts still waiting for a researcher.",
    "review_history": "Every review decision, newest first.",
    "archive_uploads": "Preserve uploads, newest first, with pages and approved facts.",
    "ocr_corrections": "OCR text corrections: before and after.",
    "photo_contributions": "Photos visitors gave for 3D, and their review status.",
    "ai_jobs": "AI drafting jobs in Preserve.",
    "users": "Accounts, without password hashes.",
}


def quote(value: str) -> str:
    """A SQL string literal (COMMENT takes no parameters); the notes are fixed text in this file."""
    return "'" + value.replace("'", "''") + "'"


async def create_dashboard() -> None:
    try:   # 1. describe the app's tables and close Supabase's public web API to them
        async with engine.begin() as conn:
            await conn.execute(text("SELECT pg_advisory_xact_lock(8202611)"))   # one worker at a time
            existing = set((await conn.execute(text(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()"))).scalars())
            for table, note in TABLE_NOTES.items():
                if table in existing:
                    await conn.execute(text(f"COMMENT ON TABLE {table} IS {quote(note)}"))
                    await conn.execute(text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
        logger.info("table_notes_and_rls_ready")
    except Exception as error:
        logger.error(f"table_notes_or_rls_failed: {error}")
    try:   # 2. the readable views
        async with engine.begin() as conn:
            await conn.execute(text("SELECT pg_advisory_xact_lock(8202611)"))
            await conn.execute(text("CREATE SCHEMA IF NOT EXISTS dashboard"))
            await conn.execute(text("COMMENT ON SCHEMA dashboard IS 'Readable views of the live Virasat Atlas data. Read only.'"))
            for name, sql in VIEWS.items():
                await conn.execute(text(f"DROP VIEW IF EXISTS dashboard.{name}"))
                await conn.execute(text(f"CREATE VIEW dashboard.{name} AS {sql}"))
                await conn.execute(text(f"COMMENT ON VIEW dashboard.{name} IS {quote(VIEW_NOTES[name])}"))
        logger.info("dashboard_views_ready")
    except Exception as error:            # never stop the app over a convenience view
        logger.error(f"dashboard_views_failed: {error}")
