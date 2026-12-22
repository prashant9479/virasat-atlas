"""Measure how accurately Virasat Atlas reads printed Hindi, Gujarati and English pages.

    python scripts/measure_ocr.py              # make the test pages (if missing) and measure
    python scripts/measure_ocr.py --remake     # draw the test pages again first

1. Test pages: three short passages we wrote ourselves (so the correct text is known exactly) are laid out in the
   Nirmala UI font and drawn by Microsoft Edge in headless mode, which shapes Hindi and Gujarati letters correctly.
2. Each page is copied in four conditions a real archive meets: clean, aged paper (yellowed, faded, speckled, slightly
   blurred), tilted by 2 degrees, and low resolution (a quick phone scan).
3. Each copy is read by the same Tesseract set-up the archive uses, and compared with the known text:
   character accuracy = 1 - (edit distance / length of the correct text), and the share of words read exactly right.

The results go to frontend/assets/ocr_accuracy.json and the pages to frontend/assets/ocr_test/, shown on accuracy.html.
These are printed pages with simulated ageing, not handwritten manuscripts: the page says so.
"""
import argparse
import json
import platform
import random
import subprocess
import sys
import tempfile
import time
import unicodedata
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageEnhance, ImageFilter  # noqa: E402

from app.services import ocr_service  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "frontend" / "assets" / "ocr_test"
RESULTS = ROOT / "frontend" / "assets" / "ocr_accuracy.json"
EDGE = [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"), Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")]

PAGES = {
    "hindi": {"label": "Hindi", "ocr": "hin+eng", "text": (
        "रानी की वाव गुजरात के पाटन शहर में स्थित एक प्रसिद्ध बावड़ी है।\n"
        "इसका निर्माण ग्यारहवीं शताब्दी में सोलंकी वंश के समय हुआ था।\n"
        "इसकी दीवारों पर भगवान विष्णु के अवतारों की सुंदर नक्काशी है।\n"
        "वर्ष 2014 में इसे यूनेस्को विश्व धरोहर स्थल घोषित किया गया।")},
    "gujarati": {"label": "Gujarati", "ocr": "guj+eng", "text": (
        "અડાલજની વાવ ગાંધીનગર પાસે આવેલી પાંચ માળની સુંદર વાવ છે.\n"
        "તેનું બાંધકામ ઈ.સ. ૧૪૯૮માં પૂર્ણ થયું હતું.\n"
        "તેના સ્તંભો અને ગોખમાં હિંદુ અને ઇસ્લામી શૈલીનું મિશ્રણ જોવા મળે છે.\n"
        "ઉનાળામાં પણ વાવની અંદર ઠંડક રહે છે.")},
    "english": {"label": "English", "ocr": "eng", "text": (
        "The Sun Temple at Modhera was built in 1026 under King Bhimdev I.\n"
        "Its stepped tank, Surya Kund, lies in front of the temple.\n"
        "The assembly hall has carved pillars showing dancers and musicians.\n"
        "The temple is protected by the Archaeological Survey of India.")},
}
CONDITIONS = {
    "clean": "Clean print",
    "aged": "Aged paper (yellowed, faded, speckled)",
    "tilted": "Tilted by 2 degrees",
    "lowres": "Low resolution (quick phone scan)",
}


def edge() -> Path:
    for path in EDGE:
        if path.exists():
            return path
    raise SystemExit("Microsoft Edge was not found. It is needed once, to draw the test pages with correct lettering.")


def draw_page(key: str, text: str) -> Image.Image:
    lines = "".join(f"<p>{line}</p>" for line in text.split("\n"))
    page = f"""<!doctype html><meta charset="utf-8"><style>
      html,body{{margin:0;background:#fff}} body{{padding:48px 56px;font-family:'Nirmala UI',sans-serif;font-size:30px;color:#111;line-height:1.6}}
      p{{margin:0 0 10px}}</style><body>{lines}</body>"""
    with tempfile.TemporaryDirectory() as tmp:
        html, png = Path(tmp) / f"{key}.html", Path(tmp) / f"{key}.png"
        html.write_text(page, encoding="utf-8")
        subprocess.run([str(edge()), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                        f"--screenshot={png}", "--window-size=1400,420", html.as_uri()],
                       check=True, capture_output=True, timeout=60)
        for _ in range(20):          # Edge can return a moment before the file is complete
            if png.exists() and png.stat().st_size > 0:
                break
            time.sleep(0.25)
        with Image.open(png) as image:
            return image.convert("RGB")


def condition(image: Image.Image, name: str, seed: int) -> Image.Image:
    rng = random.Random(seed)
    if name == "clean":
        return image
    if name == "aged":
        gray = ImageEnhance.Contrast(image.convert("L")).enhance(0.55)
        aged = Image.merge("RGB", [gray.point(lambda v: min(255, v + 18)), gray.point(lambda v: min(255, v + 6)), gray.point(lambda v: max(0, v - 28))])
        pixels = aged.load()
        width, height = aged.size
        for _ in range(width * height // 90):          # speckles and foxing
            x, y = rng.randrange(width), rng.randrange(height)
            shade = rng.randint(90, 170)
            pixels[x, y] = (shade, shade - 10, shade - 40)
        return aged.filter(ImageFilter.GaussianBlur(0.8))
    if name == "tilted":
        return image.rotate(2, resample=Image.BICUBIC, expand=True, fillcolor=(255, 255, 255))
    if name == "lowres":
        small = image.resize((image.width * 45 // 100, image.height * 45 // 100), Image.BILINEAR)
        return small.resize(image.size, Image.BILINEAR)
    raise ValueError(name)


def normalise(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def edit_distance(a: str, b: str) -> int:
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def score(truth: str, read: str) -> dict:
    t, r = normalise(truth), normalise(read)
    chars = max(0.0, 1 - edit_distance(t, r) / max(1, len(t)))
    truth_words, read_words = t.split(), r.split()
    pool = list(read_words)
    exact = 0
    for word in truth_words:
        if word in pool:
            exact += 1
            pool.remove(word)
    return {"character_accuracy": round(chars * 100, 1), "word_accuracy": round(exact / max(1, len(truth_words)) * 100, 1)}


def main(remake: bool) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for key, page in PAGES.items():
        base = OUT_DIR / f"{key}-clean.png"
        if remake or not base.exists():
            draw_page(key, page["text"]).save(base)
        with Image.open(base) as clean:
            clean = clean.convert("RGB")
            for index, (cond, label) in enumerate(CONDITIONS.items()):
                path = OUT_DIR / f"{key}-{cond}.png"
                if cond != "clean" and (remake or not path.exists()):
                    condition(clean, cond, seed=index).save(path, optimize=True)
                with path.open("rb") as handle:
                    read = ocr_service.run_ocr(handle.read(), page["ocr"])
                rows.append({"language": page["label"], "condition": label, "condition_key": cond, "image": f"/assets/ocr_test/{path.name}",
                             "truth": page["text"], "read": normalise(read), **score(page["text"], read)})
                print(f"{page['label']:<9} {label:<40} characters {rows[-1]['character_accuracy']:5.1f}%   words {rows[-1]['word_accuracy']:5.1f}%")
    import pytesseract
    ocr_service._configure()
    RESULTS.write_text(json.dumps({
        "measured_on": date.today().isoformat(), "engine": f"Tesseract {pytesseract.get_tesseract_version()}",
        "machine": platform.platform(terse=True),
        "note": "Printed passages we wrote ourselves, drawn in the Nirmala UI font, with simulated ageing. Not handwritten manuscripts.",
        "results": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Saved {RESULTS.relative_to(ROOT)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--remake", action="store_true", help="draw the test pages again")
    main(parser.parse_args().remake)
