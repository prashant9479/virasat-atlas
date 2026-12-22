"""Upload one monument's photo pack to Kaggle and start the free-GPU reconstruction.

    python scripts/kaggle_photo3d/launch.py "Gateway of India" photo_packs/gateway/gateway-of-india

The pack is the folder made by scripts/photo_pack.py (photos/ and CREDITS.csv). This creates a PRIVATE Kaggle dataset
and a private notebook on the account in ~/.kaggle/kaggle.json, using the free GPU. Then run finish.py to wait for
the result and add it to the app.
Note: the Kaggle command mishandles paths with slashes on Windows, so it runs from the pack's parent folder.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def kaggle(*args: str, cwd: Path) -> str:
    exe = ROOT / ".venv" / ("Scripts/kaggle.exe" if sys.platform == "win32" else "bin/kaggle")
    result = subprocess.run([str(exe), *args], cwd=cwd, capture_output=True, text=True)
    out = (result.stdout + result.stderr)
    return re.sub(r"[^\n]*\d+%\|[^\n]*", "", out)   # drop progress bars


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("name", help='Monument name, e.g. "Gateway of India"')
    ap.add_argument("pack", help="Folder from photo_pack.py (contains photos/ and CREDITS.csv)")
    args = ap.parse_args()

    user = json.loads((Path.home() / ".kaggle" / "kaggle.json").read_text(encoding="utf-8"))["username"]
    slug = re.sub(r"[^a-z0-9]+", "-", args.name.lower()).strip("-")
    pack = Path(args.pack).resolve()
    work = ROOT / "photo_packs"
    dataset_dir = work / f"ds-{slug}"
    shutil.rmtree(dataset_dir, ignore_errors=True)
    shutil.copytree(pack / "photos", dataset_dir / "photos")
    shutil.copy(pack / "CREDITS.csv", dataset_dir / "CREDITS.csv")
    dataset_id = f"{user}/{slug}-photos"
    (dataset_dir / "dataset-metadata.json").write_text(json.dumps(
        {"title": f"{slug}-photos", "id": dataset_id, "licenses": [{"name": "CC-BY-SA-4.0"}]}), encoding="utf-8")
    print("uploading photos...", flush=True)
    print(kaggle("datasets", "create", "-p", dataset_dir.name, "--dir-mode", "zip", cwd=work).strip()[-300:], flush=True)
    for _ in range(40):   # wait until Kaggle has processed the dataset
        if kaggle("datasets", "status", dataset_id, cwd=work).strip().endswith("ready"):
            break
        time.sleep(15)

    kernel_dir = work / f"k-{slug}"
    shutil.rmtree(kernel_dir, ignore_errors=True)
    kernel_dir.mkdir(parents=True)
    shutil.copy(HERE / "photos_to_glb.py", kernel_dir / "photos_to_glb.py")
    kernel_id = f"{user}/{slug}-3d"
    (kernel_dir / "kernel-metadata.json").write_text(json.dumps({
        "id": kernel_id, "title": f"{slug}-3d", "code_file": "photos_to_glb.py", "language": "python", "kernel_type": "script",
        "is_private": "true", "enable_gpu": "true", "enable_internet": "true",
        "dataset_sources": [dataset_id], "competition_sources": [], "kernel_sources": []}, indent=2), encoding="utf-8")
    print(kaggle("kernels", "push", "-p", kernel_dir.name, cwd=work).strip(), flush=True)
    print(f"KERNEL {kernel_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
