"""Schema creation, shared by app startup and the seed script.

lat/lng columns are the source of truth on every database. On PostgreSQL a generated
geography column and GIST index are added on top, so nearby queries can use ST_DWithin.
SQLite has neither and falls back to Haversine in Python.
"""
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

import app.models  # noqa: F401  (registers every table on Base.metadata)
from app.core.config import settings
from app.db.base import Base
from app.db.session import engine

_GEO_TABLES = ("sites", "entries")


async def _apply_postgis(conn: AsyncConnection) -> None:
    """Add the PostGIS column and spatial index. Safe to run repeatedly."""
    for table in _GEO_TABLES:
        await conn.execute(text(
            f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS geog geography(Point, 4326) "
            "GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(lng, lat), 4326)::geography) STORED"
        ))
        await conn.execute(text(
            f"CREATE INDEX IF NOT EXISTS ix_{table}_geog ON {table} USING GIST (geog)"
        ))


async def _add_state_columns(conn: AsyncConnection) -> None:
    """Add the `state` column to databases created before regions existed, then backfill.

    Sites that predate the column were all Gujarat. Entries inherit their site's state.
    """
    for table in ("sites", "entries"):
        if settings.is_postgres:
            await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS state VARCHAR(60)"))
        else:
            columns = (await conn.execute(text(f"PRAGMA table_info({table})"))).all()
            if "state" not in {c[1] for c in columns}:
                await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN state VARCHAR(60)"))
        await conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_{table}_state ON {table} (state)"))
    await conn.execute(text("UPDATE sites SET state = 'Gujarat' WHERE state IS NULL"))
    await conn.execute(text(
        "UPDATE entries SET state = (SELECT s.state FROM sites s WHERE s.id = entries.site_id) "
        "WHERE state IS NULL AND site_id IS NOT NULL"
    ))


async def _add_site_description_source(conn: AsyncConnection) -> None:
    """Add sites.description_source to databases created before descriptions carried a source note."""
    if settings.is_postgres:
        await conn.execute(text("ALTER TABLE sites ADD COLUMN IF NOT EXISTS description_source VARCHAR(300)"))
    else:
        columns = (await conn.execute(text("PRAGMA table_info(sites)"))).all()
        if "description_source" not in {c[1] for c in columns}:
            await conn.execute(text("ALTER TABLE sites ADD COLUMN description_source VARCHAR(300)"))


async def init_db() -> None:
    """Create all tables, plus spatial columns when running on PostGIS."""
    async with engine.begin() as conn:
        if settings.use_postgis:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
        await conn.run_sync(Base.metadata.create_all)
        for table in ("archive_claims", "archive_decisions"):
            for column, default in (("classification", "uncertain"), ("field_kind", "evidence")):
                if settings.is_postgres:
                    await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} VARCHAR(30) NOT NULL DEFAULT '{default}'"))
                else:
                    columns = (await conn.execute(text(f"PRAGMA table_info({table})"))).all()
                    if column not in {item[1] for item in columns}:
                        await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} VARCHAR(30) NOT NULL DEFAULT '{default}'"))
        if settings.is_postgres:
            await conn.execute(text("ALTER TABLE archive_documents ADD COLUMN IF NOT EXISTS ocr_engine VARCHAR(30) NOT NULL DEFAULT 'tesseract'"))
        else:
            columns = (await conn.execute(text("PRAGMA table_info(archive_documents)"))).all()
            if "ocr_engine" not in {item[1] for item in columns}:
                await conn.execute(text("ALTER TABLE archive_documents ADD COLUMN ocr_engine VARCHAR(30) NOT NULL DEFAULT 'tesseract'"))
        for column, kind in (("confidence", "JSON"), ("original_text", "TEXT")):
            if settings.is_postgres:
                await conn.execute(text(f"ALTER TABLE archive_source_units ADD COLUMN IF NOT EXISTS {column} {kind}"))
            else:
                columns = (await conn.execute(text("PRAGMA table_info(archive_source_units)"))).all()
                if column not in {item[1] for item in columns}:
                    await conn.execute(text(f"ALTER TABLE archive_source_units ADD COLUMN {column} {kind}"))
        await conn.execute(text("INSERT INTO ai_budget (id, reserved_microusd) VALUES (1, 0) ON CONFLICT (id) DO NOTHING"))
        # Interrupted paid requests must never silently resend or release their reservation.
        await conn.execute(text("UPDATE ai_jobs SET status = 'uncertain', error = 'Server restarted during processing. Reconcile usage before retrying.' WHERE status = 'running'"))
        await _add_state_columns(conn)
        await _add_site_description_source(conn)
        if settings.is_postgres:
            mime_type = await conn.scalar(text(
                "SELECT data_type FROM information_schema.columns "
                "WHERE table_schema = current_schema() AND table_name = 'archive_documents' "
                "AND column_name = 'media_type'"
            ))
            if mime_type == "character varying":
                await conn.execute(text("ALTER TABLE archive_documents ALTER COLUMN media_type TYPE TEXT"))
            if settings.use_postgis:
                await _apply_postgis(conn)
    if settings.is_postgres:
        from app.db.dashboard_views import create_dashboard
        await create_dashboard()           # readable views for the Supabase dashboard; never fails the start


async def drop_db() -> None:
    """Drop all tables. Only used by `scripts/seed.py --reset`."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
