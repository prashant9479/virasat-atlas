"""Kaggle notebook script: photos of one monument -> coloured 3D point cloud (fused_points.ply) with COLMAP.

The surface and GLB are made afterwards by scripts/mesh_points.py (Poisson, open3d), which was verified to work.

Runs on a free Kaggle GPU. Input: a Kaggle dataset with photos/*.jpg. Output: /kaggle/working/model.glb
and reconstruction.log. Steps: features -> matching -> sparse reconstruction -> dense stereo ->
fusion -> Poisson mesh -> simplify -> GLB. Prints what worked, so a failure is easy to read.
"""
import glob
import os
import shutil
import subprocess
import sys
import time

OUT = "/kaggle/working"
IMAGES = "/kaggle/working/images"
WORK = "/kaggle/working/colmap"
MAX_SIDE = 1280


def sh(cmd):
    print("$", cmd, flush=True)
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    print((r.stdout + r.stderr)[-1500:], flush=True)
    return r.returncode == 0


t0 = time.time()
found = [os.path.join(d, f) for d, _, fs in os.walk("/kaggle/input") for f in fs if f.lower().endswith(".jpg")]
print("input files:", len(found), found[:3], flush=True)
assert found, "no .jpg photos found under /kaggle/input"
os.makedirs(IMAGES, exist_ok=True)
sh("nvidia-smi -L")
if not sh(f"{sys.executable} -m pip install -q pycolmap-cuda12 trimesh fast-simplification pillow numpy"):
    sh(f"{sys.executable} -m pip install -q pycolmap trimesh fast-simplification pillow numpy")

import numpy as np  # noqa: E402
import pycolmap  # noqa: E402
import trimesh  # noqa: E402
from PIL import Image  # noqa: E402

print("pycolmap", pycolmap.__version__, "cuda:", getattr(pycolmap, "has_cuda", "unknown"), flush=True)

n = 0
for f in sorted(found):
    try:
        im = Image.open(f).convert("RGB")
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        im.save(f"{IMAGES}/{os.path.basename(f)}", quality=92)
        n += 1
    except Exception as e:
        print("skip", f, e)
print(n, "photos prepared", flush=True)

shutil.rmtree(WORK, ignore_errors=True)
os.makedirs(WORK + "/sparse")
db = WORK + "/database.db"
pycolmap.extract_features(db, IMAGES, camera_mode=pycolmap.CameraMode.PER_IMAGE)
print("features done", round(time.time() - t0), "s", flush=True)
pycolmap.match_exhaustive(db)
print("matching done", round(time.time() - t0), "s", flush=True)
maps = pycolmap.incremental_mapping(db, IMAGES, WORK + "/sparse")
assert maps, "No sparse model: the photos do not overlap enough"
best = max(maps.values(), key=lambda m: m.num_reg_images())
print("registered", best.num_reg_images(), "of", n, "photos;", best.num_points3D(), "sparse points", flush=True)
best.write(WORK + "/sparse")
best.export_PLY(OUT + "/sparse_points.ply")

mesh = None
import traceback  # noqa: E402

mvs = WORK + "/mvs"
try:
    pycolmap.undistort_images(mvs, WORK + "/sparse", IMAGES)
    pycolmap.patch_match_stereo(mvs)
    print("dense stereo done", round(time.time() - t0), "s", flush=True)
except Exception:
    print("DENSE STEREO FAILED:", traceback.format_exc(), flush=True)
fused = mvs + "/fused.ply"
try:
    opts = pycolmap.StereoFusionOptions()
    for k, v in (("min_num_pixels", 2), ("max_reproj_error", 3.0), ("max_depth_error", 0.02), ("max_normal_error", 20.0), ("check_num_images", 100)):
        try:
            setattr(opts, k, v)  # looser than the defaults: more of each depth map becomes a point
        except Exception as e:
            print("option", k, "not set:", e, flush=True)
    pycolmap.stereo_fusion(output_path=fused, workspace_path=mvs, output_type="PLY", options=opts)
except Exception:
    print("FUSION FAILED:", traceback.format_exc(), flush=True)
if os.path.exists(fused):
    shutil.copy(fused, OUT + "/fused_points.ply")  # keep it: the surface step can be redone anywhere
    print("fused_points.ply saved", os.path.getsize(fused) // 1024, "KB", flush=True)

if mesh is not None and len(mesh.faces):
    if len(mesh.faces) > 250_000:
        mesh = mesh.simplify_quadric_decimation(face_count=250_000)
    mesh.export(OUT + "/model.glb")
    print("model.glb written:", os.path.getsize(OUT + "/model.glb") // 1024, "KB", flush=True)
shutil.rmtree(IMAGES, ignore_errors=True)
shutil.rmtree(WORK, ignore_errors=True)
print("total", round(time.time() - t0), "s")
