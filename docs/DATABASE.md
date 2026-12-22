# Keeping the data: moving the live site to a permanent database

On Render's free plan the app uses a SQLite file on a temporary disk. It is wiped whenever the server restarts
(after about 15 minutes idle, and on every deploy). Demo data reloads by itself; **anything visitors or researchers add
is lost**: field notes, photo contributions, Preserve uploads, approved claims, photo reviews.

The fix is a PostgreSQL database that lives outside Render. The app already supports it; you only change one setting.

## One-time setup (about 10 minutes, free)

1. Create a free PostgreSQL database with a hosted provider, for example Neon (neon.tech) or Supabase (supabase.com).
   Check the provider's current free limits before relying on it.
2. Copy the connection string. It looks like `postgresql://user:password@host/dbname?sslmode=require`.
   Any `postgres://` or `postgresql://` address works; the app fixes the format and turns on SSL by itself.
3. Copy your current data into it (so nothing is lost):

   ```bash
   python scripts/copy_database.py sqlite+aiosqlite:///./virasat.db "<your connection string>"
   ```
   Add `--dry-run` first to see the row counts. Re-running is safe: rows already there are skipped.
4. On Render: your service, Environment, set `DATABASE_URL` to the connection string and save. Render redeploys.
5. If the provider has no PostGIS extension, also set `USE_POSTGIS` to `false` (nearby search then works the slower way).

From then on the startup script only seeds an empty database, so new data survives restarts and deploys.

## What is and is not in the database

In the database: sites, field entries, Preserve sources and pages, claims and their review history, users, visitor
photo contributions, 3D model imports, photo-model reviews, AI job log.
Not in the database (these are files in the code): the 360° registry, reconstructions, then-and-now pairs.

## Notes

- Keep the connection string secret: only in Render's environment and your own `.env`, never in the code.
- Back up by running `copy_database.py` with the live address as the source and a local SQLite file as the target.
- The Postgres path was written to the same code as SQLite and tested for address handling; the first start on a new
  provider is the real test, so check `/health` and the monument list after switching.
