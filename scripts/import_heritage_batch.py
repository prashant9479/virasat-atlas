"""Add many Street View / map embeds at once from one text file.

    python scripts/import_heritage_batch.py heritage_inbox.txt

File format: blocks separated by a blank line. Each block is a header line and then the pasted <iframe ...> text:

    Adalaj Stepwell | Entrance | walk=yes
    <iframe src="https://www.google.com/maps/embed?pb=..." width="600" height="450" ...></iframe>

    Adalaj Stepwell | Steps | walk=no
    <iframe src="https://www.google.com/maps/embed?pb=..."></iframe>

    Modhera Sun Temple | map
    <iframe src="https://www.google.com/maps/embed?pb=..."></iframe>

Header: exact site name | viewpoint label (or the word "map" for a normal map embed) | walk=yes / walk=no / leave out.
A monument with one viewpoint can use the label "360". Every block is checked (official Google embed within 1 km of the
monument) before it is written; bad blocks are listed and skipped, the rest are added. The local server must be running
on port 8002 so site coordinates can be read from the archive.
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def blocks(text: str):
    for raw in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        lines = [line for line in raw.strip().split("\n") if line.strip() and not line.lstrip().startswith("#")]
        if len(lines) >= 2:
            yield lines[0], "\n".join(lines[1:])


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    added, failed = 0, []
    for header, iframe in blocks(Path(sys.argv[1]).read_text(encoding="utf-8")):
        parts = [p.strip() for p in header.split("|")]
        name = parts[0]
        label = parts[1] if len(parts) > 1 else "360"
        walk = next((p.split("=", 1)[1].lower() for p in parts[2:] if p.lower().startswith("walk=")), None)
        cmd = [sys.executable, str(HERE / "add_heritage_view.py"), name]
        if label.lower() == "map":
            cmd += ["--map", iframe]
        else:
            cmd += ["--street-view", iframe]
            if label.lower() != "360":
                cmd += ["--label", label]
            if walk in ("yes", "no"):
                cmd += ["--walk", walk]
        result = subprocess.run(cmd, capture_output=True, text=True)
        text = (result.stdout + result.stderr).strip().splitlines()
        if result.returncode == 0:
            added += 1
            print("added  ", header)
        else:
            failed.append(header)
            print("FAILED ", header, "|", " ".join(text[-2:])[:160])
    print(f"\n{added} added, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
