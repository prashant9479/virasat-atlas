"""Copy every table from one database to another (for example local SQLite into a hosted PostgreSQL).

    python scripts/copy_database.py sqlite+aiosqlite:///./virasat.db "postgresql://user:pw@host/db?sslmode=require"
    python scripts/copy_database.py <from> <to> --dry-run        (only counts rows, writes nothing)

- The target tables are created if missing, then rows are inserted table by table in dependency order.
- Rows that already exist in the target (same primary key) are skipped, so it is safe to run again.
- Nothing is deleted from either side. The addresses are never printed.
- Run `python scripts/copy_database.py` with the OLD database first, then set DATABASE_URL on Render to the new one.
"""
import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.dialects import postgresql, sqlite  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

import app.models  # noqa: E402,F401  (registers every table)
from app.core.config import Settings  # noqa: E402
from app.db.base import Base  # noqa: E402


def engine_for(url: str):
    """An engine with the same address clean-up the app itself uses (postgres:// and sslmode)."""
    settings = Settings(DATABASE_URL=url)
    connect_args = settings.db_connect_args()
    return create_async_engine(settings.DATABASE_URL, connect_args=connect_args), settings.is_postgres


async def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("target")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--batch", type=int, default=200)
    args = ap.parse_args()

    source, _ = engine_for(args.source)
    target, target_pg = engine_for(args.target)
    insert = postgresql.insert if target_pg else sqlite.insert
    if not args.dry_run:
        async with target.begin() as conn:
            if target_pg:
                from app.core.config import settings
                if settings.use_postgis:
                    from sqlalchemy import text
                    await conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
            await conn.run_sync(Base.metadata.create_all)
    totals = []
    for table in Base.metadata.sorted_tables:
        async with source.connect() as src:
            try:
                rows = (await src.execute(select(table))).mappings().all()
            except Exception:
                print(f"{table.name:24} not in the source, skipped")
                continue
        copied = 0
        if rows and not args.dry_run:
            columns = {c.name for c in table.columns}
            async with target.begin() as dst:
                for start in range(0, len(rows), args.batch):
                    chunk = [{k: v for k, v in dict(r).items() if k in columns} for r in rows[start:start + args.batch]]
                    result = await dst.execute(insert(table).values(chunk).on_conflict_do_nothing())
                    copied += result.rowcount if result.rowcount and result.rowcount > 0 else 0
        totals.append((table.name, len(rows), copied))
        print(f"{table.name:24} {len(rows):6} rows in source" + ("" if args.dry_run else f", {copied} newly copied"))
    await source.dispose()
    await target.dispose()
    print("\nDry run: nothing written." if args.dry_run else "\nDone. Existing rows in the target were left as they were.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
