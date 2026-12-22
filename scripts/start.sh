#!/bin/sh
# Container start: seed demo data if the database is empty, then serve on $PORT (Render sets it).
set -e
python scripts/seed.py --if-empty
# Indian heritage sites bundled from Wikidata, then the sample archive (a failure here must not stop the app).
python scripts/load_bundled_sites.py
python scripts/seed_archive_demo.py || echo "Sample archive not loaded; the app still starts."
python scripts/seed_site_descriptions.py || echo "Site descriptions not loaded; the app still starts."
python scripts/seed_reference_facts.py || echo "Reference facts not loaded; the app still starts."
python scripts/seed_indore_data.py || echo "Indore test data not loaded; the app still starts."
# Two worker processes answer requests in parallel; set WEB_CONCURRENCY to change it (1 on very small machines).
# --proxy-headers: Render's proxy says the visitor's real address and that the page came over HTTPS.
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers "${WEB_CONCURRENCY:-2}" --proxy-headers --forwarded-allow-ips="*"
