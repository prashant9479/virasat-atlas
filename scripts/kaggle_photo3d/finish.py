"""Wait for a Kaggle reconstruction to finish, then add it to the app as a Reconstruction.

    python scripts/kaggle_photo3d/finish.py "Gateway of India" visheshpandey30/gateway-of-india-3d \
        photo_packs/gateway/gateway-of-india/CREDITS.csv

Downloads fused_points.ply, reads how many photos could be placed in 3D from the notebook log, then runs
scripts/make_reconstruction_asset.py (which stands the model upright and writes the web-sized file, credits and manifest entry).
"""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
EXE = ROOT / ".venv" / ("Scripts/kaggle.exe" if sys.platform == "win32" else "bin/kaggle")
PY = ROOT / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def run(*args, cwd=None) -> str:
    result = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True)
    return result.stdout + result.stderr


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("kernel", help="owner/kernel-name printed by launch.py")
    ap.add_argument("credits", help="CREDITS.csv of the photo pack")
    ap.add_argument("--target", type=int, default=600_000, help="approximate points to keep for the web")
    ap.add_argument("--wait-minutes", type=int, default=150)
    args = ap.parse_args()

    deadline = time.time() + args.wait_minutes * 60
    while time.time() < deadline:
        status = run(EXE, "kernels", "status", args.kernel).strip().splitlines()[-1:]
        text = status[0] if status else ""
        print(time.strftime("%H:%M:%S"), text, flush=True)
        if "COMPLETE" in text:
            break
        if "ERROR" in text or "CANCEL" in text:
            print("The notebook did not finish. See https://www.kaggle.com/code/" + args.kernel)
            return 1
        time.sleep(60)
    else:
        print("Timed out waiting for the notebook.")
        return 1

    slug = re.sub(r"[^a-z0-9]+", "-", args.name.lower()).strip("-")
    out = ROOT / "photo_packs" / f"out-{slug}"
    out.mkdir(parents=True, exist_ok=True)
    run(EXE, "kernels", "output", args.kernel, "-p", out)
    points = out / "fused_points.ply"
    if not points.exists():
        print("No point cloud came out. Check the log in", out)
        return 1
    used = None
    for entry in json.loads(next(out.glob("*.log")).read_text(encoding="utf-8")):
        found = re.match(r"registered (\d+) of (\d+) photos", entry.get("data", "").strip())
        if found:
            used = int(found.group(1))
    if not used:
        print("Could not read how many photos were placed; pass it by hand to make_reconstruction_asset.py.")
        return 1
    print(f"{used} photos placed in 3D. Preparing the web version...", flush=True)
    print(run(PY, ROOT / "scripts" / "make_reconstruction_asset.py", args.name, points, args.credits,
              "--photos-used", used, "--target", args.target, "--colmap-orientation", cwd=ROOT).strip()[-400:])
    return 0


if __name__ == "__main__":
    sys.exit(main())
