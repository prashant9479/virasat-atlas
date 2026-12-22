"""Bring the Kaggle narration recordings into the app.

    python kaggle_narration/finish.py

Downloads the output of {user}/virasat-voice, copies each monument's MP3 files into frontend/assets/narration/,
and adds them to manifest.json (keeping scenes already recorded with the same words). The story player then plays them.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NARRATION = HERE.parent / "frontend" / "assets" / "narration"
VOICE = "Indic Parler-TTS (AI4Bharat)"


def main() -> int:
    user = json.loads((Path.home() / ".kaggle" / "kaggle.json").read_text(encoding="utf-8"))["username"]
    out = HERE / "output"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    result = subprocess.run(["kaggle", "kernels", "output", f"{user}/virasat-voice", "-p", str(out)],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    print((result.stdout + result.stderr).strip()[-300:])
    recorded_file = next(out.rglob("recorded.json"), None)
    if recorded_file is None:
        print("No recordings in the notebook's output yet.")
        return 1
    recorded = json.loads(recorded_file.read_text(encoding="utf-8"))
    manifest_path = NARRATION / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    for slug, scenes in recorded.items():
        target = NARRATION / slug
        target.mkdir(parents=True, exist_ok=True)
        entry = manifest.get(slug) or {"voice": VOICE, "model": "ai4bharat/indic-parler-tts", "scenes": []}
        known = {s["key"] for s in entry["scenes"]}
        added = 0
        for scene in scenes:
            source = recorded_file.parent / slug / scene["file"]
            if not source.exists() or scene["key"] in known:
                continue
            shutil.copy(source, target / scene["file"])
            entry["scenes"].append(scene)
            added += 1
        entry["voice"] = VOICE
        manifest[slug] = entry
        print(f"{slug}: {added} new, {len(entry['scenes'])} in total")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
