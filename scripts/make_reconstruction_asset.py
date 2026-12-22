"""Prepare one reconstruction for the app: a web-sized point cloud, its photo credits and a manifest entry.

Usage:
    python scripts/make_reconstruction_asset.py "Taj Mahal" photo_packs/taj_points_upright.ply \
        photo_packs/ds-taj/CREDITS.csv --photos-used 102 --target 450000

Writes frontend/assets/reconstructions/<slug>/points.ply (coloured points only, no normals) and CREDITS.csv,
and records the monument in manifest.json. The photos are CC BY / CC BY-SA, so the credits must ship with the model.
Needs: pip install open3d numpy
"""
import argparse
import csv
import json
import re
import shutil
import sys
from pathlib import Path

import numpy as np
import open3d as o3d

ROOT = Path(__file__).resolve().parent.parent / "frontend" / "assets" / "reconstructions"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("site_name", help="Exact site name in the archive, e.g. 'Taj Mahal'")
    ap.add_argument("points", help="Upright coloured point cloud (.ply)")
    ap.add_argument("credits", help="CREDITS.csv from photo_pack.py")
    ap.add_argument("--photos-used", type=int, required=True, help="Photos COLMAP could place in 3D")
    ap.add_argument("--colmap-orientation", action="store_true", help="the cloud comes straight from COLMAP (stored upside down): stand it upright first")
    ap.add_argument("--target", type=int, default=450_000, help="Approximate number of points to keep")
    args = ap.parse_args()

    slug = re.sub(r"[^a-z0-9]+", "-", args.site_name.lower()).strip("-")
    out = ROOT / slug
    out.mkdir(parents=True, exist_ok=True)

    pc = o3d.io.read_point_cloud(args.points)
    print("read", len(pc.points), "points")
    if args.colmap_orientation:
        pc.rotate(np.diag([1.0, -1.0, -1.0]), center=(0, 0, 0))   # COLMAP cameras look along +z with y down
    P = np.asarray(pc.points)
    lo, hi = np.percentile(P, 1, axis=0), np.percentile(P, 99, axis=0)
    span = float((hi - lo).max())
    keep = np.where(np.all((P >= lo - 0.1 * span) & (P <= hi + 0.1 * span), axis=1))[0]
    pc = pc.select_by_index(keep)
    # Grow the voxel until about `target` points remain.
    voxel = span / 1200
    for _ in range(14):
        small = pc.voxel_down_sample(voxel)
        if len(small.points) <= args.target:
            break
        voxel *= 1.15
    small, _ = small.remove_statistical_outlier(nb_neighbors=16, std_ratio=2.2)
    xyz = np.asarray(small.points, dtype="<f4")
    rgb = (np.clip(np.asarray(small.colors), 0, 1) * 255).astype("u1")
    record = np.empty(len(xyz), dtype=[("p", "<f4", 3), ("c", "u1", 3)])
    record["p"], record["c"] = xyz, rgb
    lines = ["ply", "format binary_little_endian 1.0", f"element vertex {len(xyz)}",
             "property float x", "property float y", "property float z",
             "property uchar red", "property uchar green", "property uchar blue", "end_header"]
    header = "\n".join(lines) + "\n"
    (out / "points.ply").write_bytes(header.encode("ascii") + record.tobytes())  # 15 bytes per point
    view = small
    shutil.copy(args.credits, out / "CREDITS.csv")
    with open(args.credits, encoding="utf-8", newline="") as fh:
        total = sum(1 for _ in csv.DictReader(fh))

    manifest_path = ROOT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    manifest[args.site_name] = {
        "slug": slug, "points": f"/assets/reconstructions/{slug}/points.ply",
        "credits": f"/assets/reconstructions/{slug}/CREDITS.csv",
        "point_count": len(view.points), "photos_used": args.photos_used, "photos_total": total,
        "method": "COLMAP structure-from-motion and multi-view stereo on free Wikimedia Commons photos",
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    size = (out / "points.ply").stat().st_size / 1e6
    print(f"{args.site_name}: {len(view.points)} points, {size:.1f} MB, {total} credited photos -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
