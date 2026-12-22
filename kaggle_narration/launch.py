"""Upload stories.json to Kaggle and start the narration notebook on a free GPU.

    python kaggle_narration/launch.py          # after: python scripts/export_story_scripts.py

Creates (or updates) the private dataset {user}/virasat-story-scripts and pushes the private notebook
{user}/virasat-voice (narrate.py as one notebook cell). The notebook needs a Kaggle secret HF_TOKEN attached (Add-ons > Secrets) to download the
gated AI4Bharat model; attach it once in the notebook editor, then use "Save Version" to run it again.
Bring the recordings into the app with: python kaggle_narration/finish.py
"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def kaggle(*args: str) -> str:
    out = subprocess.run(["kaggle", *args], cwd=HERE, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (out.stdout + out.stderr).strip()


def main() -> int:
    user = json.loads((Path.home() / ".kaggle" / "kaggle.json").read_text(encoding="utf-8"))["username"]
    data = HERE / "dataset"
    shutil.rmtree(data, ignore_errors=True)
    data.mkdir()
    shutil.copy(HERE / "stories.json", data / "stories.json")
    dataset_id = f"{user}/virasat-story-scripts"
    (data / "dataset-metadata.json").write_text(json.dumps({"title": "virasat-story-scripts", "id": dataset_id,
                                                            "licenses": [{"name": "CC-BY-SA-4.0"}]}), encoding="utf-8")
    status = kaggle("datasets", "status", dataset_id)
    if "ready" in status:
        print(kaggle("datasets", "version", "-p", "dataset", "-m", "updated story scripts")[-300:])
    else:
        print(kaggle("datasets", "create", "-p", "dataset")[-300:])
    for _ in range(40):
        if kaggle("datasets", "status", dataset_id).endswith("ready"):
            break
        time.sleep(10)

    # The Hugging Face read key, in its own private dataset, for runs started from here (they get no Kaggle secrets).
    key_id = f"{user}/virasat-hf-key"
    env = (HERE.parent / ".env").read_text(encoding="utf-8")
    token = next((line.split("=", 1)[1].strip() for line in env.splitlines() if line.startswith("HF_TOKEN=")), "")
    key_dir = HERE / "key"
    shutil.rmtree(key_dir, ignore_errors=True)
    key_dir.mkdir()
    (key_dir / "hf_token.txt").write_text(token, encoding="utf-8")
    (key_dir / "dataset-metadata.json").write_text(json.dumps({"title": "virasat-hf-key", "id": key_id,
                                                               "licenses": [{"name": "other"}]}), encoding="utf-8")
    if "ready" in kaggle("datasets", "status", key_id):
        print(kaggle("datasets", "version", "-p", "key", "-m", "key")[-120:])
    else:
        print(kaggle("datasets", "create", "-p", "key")[-120:])        # private unless --public is given
    shutil.rmtree(key_dir, ignore_errors=True)                         # no copy of the key left in the project folder
    for _ in range(40):
        if kaggle("datasets", "status", key_id).endswith("ready"):
            break
        time.sleep(10)

    kernel = HERE / "kernel2"
    shutil.rmtree(kernel, ignore_errors=True)
    kernel.mkdir()
    source = (HERE / "narrate.py").read_text(encoding="utf-8")
    notebook = {"cells": [{"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
                           "source": source.splitlines(keepends=True)}],
                "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                             "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 4}
    (kernel / "narrate.ipynb").write_text(json.dumps(notebook, indent=1), encoding="utf-8")
    kernel_id = f"{user}/virasat-voice"
    (kernel / "kernel-metadata.json").write_text(json.dumps({
        "id": kernel_id, "title": "virasat-voice", "code_file": "narrate.ipynb", "language": "python", "kernel_type": "notebook",
        "is_private": "true", "enable_gpu": "true", "enable_internet": "true",
        "dataset_sources": [dataset_id, key_id], "competition_sources": [], "kernel_sources": []}, indent=2), encoding="utf-8")
    print(kaggle("kernels", "push", "-p", "kernel2"))
    print(f"Notebook: https://www.kaggle.com/code/{kernel_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
