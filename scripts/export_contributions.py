"""Export the approved visitor photos of one place as a photo pack for the 3D pipeline.

    python scripts/export_contributions.py "Rani ki Vav" --out photo_packs/contrib

Writes <out>/<slug>/photos/NNN.jpg and CREDITS.csv (file, title, author, license, page), the same layout as
scripts/photo_pack.py, so the result can go straight to scripts/kaggle_photo3d. Only photos a researcher approved are exported.
Every contributor released their photo under CC BY-SA 4.0 when they sent it, so keep CREDITS.csv with the pack and the model.
"""
import argparse
import asyncio
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.db.session import AsyncSessionLocal  # noqa: E402
from app.models.contribution import PhotoContribution  # noqa: E402
from app.models.site import Site  # noqa: E402


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("site_name")
    ap.add_argument("--out", default="photo_packs/contrib")
    args = ap.parse_args()
    async with AsyncSessionLocal() as db:
        site = await db.scalar(select(Site).where(Site.name == args.site_name))
        if site is None:
            print(f"No site called {args.site_name!r}.")
            return 1
        rows = (await db.execute(select(PhotoContribution).where(PhotoContribution.site_id == site.id,
                                                                 PhotoContribution.status == "approved")
                                 .order_by(PhotoContribution.created_at))).scalars().all()
    if not rows:
        print("No approved photos for this place yet.")
        return 1
    root = Path(args.out) / re.sub(r"[^a-z0-9]+", "-", args.site_name.lower()).strip("-")
    (root / "photos").mkdir(parents=True, exist_ok=True)
    with open(root / "CREDITS.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["file", "title", "author", "license", "page"])
        for number, row in enumerate(rows, 1):
            name = f"{number:03d}.jpg"
            (root / "photos" / name).write_bytes(row.data)
            writer.writerow([name, f"{args.site_name} (visitor photo {number})", row.contributor or "Anonymous contributor",
                             "CC BY-SA 4.0", ""])
    print(f"Exported {len(rows)} approved photos to {root}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
