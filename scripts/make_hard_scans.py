"""Make harder "phone scans" of the receipts and payslips, at three difficulty levels.

    python scripts/make_hard_scans.py        # -> data/hard_scans/<level>/...

mild    like the existing scans: small tilt, light blur, light noise
medium  more tilt and blur, lower resolution, uneven lighting, JPEG artefacts
hard    strong tilt, heavy blur, low resolution, dark corner, heavy JPEG compression

Each image keeps the answer key of its source next to it (LR-*.json for receipts,
truth.json for payslips), so evals/run_hard_scans_eval.py can score how reading degrades,
and the receipts can be sent to Reducto the same way as the clean ones:
    python -m loanlens.parse --raw data/hard_scans/hard/receipts --out data/parsed_hard
"""

import json
import random
import shutil
import sys
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from loanlens.config import GENERATED_DIR  # noqa: E402

OUT = ROOT / "data" / "hard_scans"
RECEIPTS = ROOT / "data" / "raw" / "receipts"
LEVELS = {  # render scale, max tilt (deg), blur radius, speckle density, shadow, JPEG quality
    "mild": dict(scale=2.0, tilt=1.5, blur=0.6, speckle=1 / 400, shadow=0.0, quality=80),
    "medium": dict(scale=1.5, tilt=3.5, blur=1.0, speckle=1 / 200, shadow=0.25, quality=55),
    "hard": dict(scale=1.2, tilt=6.0, blur=1.4, speckle=1 / 120, shadow=0.45, quality=35),
}


def degrade(pdf: Path, out: Path, level: str, seed: int) -> None:
    p, rng = LEVELS[level], random.Random(seed)
    doc = pdfium.PdfDocument(str(pdf))
    page = doc[0].render(scale=p["scale"]).to_pil().convert("L")
    doc.close()
    page = page.rotate(rng.uniform(-p["tilt"], p["tilt"]), expand=True, fillcolor=255)
    page = page.filter(ImageFilter.GaussianBlur(p["blur"]))
    if p["shadow"]:  # uneven lighting: one corner darker, like a phone photo near a window
        w, h = page.size
        gradient = Image.linear_gradient("L").resize((w, h)).rotate(rng.choice([0, 90, 180, 270]))
        dark = Image.eval(gradient, lambda v: int(255 - v * p["shadow"]))
        page = Image.composite(page, Image.new("L", page.size, 0),
                               dark).point(lambda v: min(255, v))
    pixels, (w, h) = page.load(), page.size
    for _ in range(int(w * h * p["speckle"])):
        pixels[rng.randrange(w), rng.randrange(h)] = rng.choice([0, 255])
    page.save(out, quality=p["quality"])


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    receipts = sorted(RECEIPTS.glob("LR-*.pdf"))
    payslips = sorted(GENERATED_DIR.glob("*/payslip.pdf"))[:20]
    for level in LEVELS:
        (OUT / level / "receipts").mkdir(parents=True)
        (OUT / level / "payslips").mkdir(parents=True)
        for i, pdf in enumerate(receipts):
            degrade(pdf, OUT / level / "receipts" / f"{pdf.stem}.jpg", level, seed=i)
            truth = json.loads(pdf.with_suffix(".json").read_text())
            truth["file"] = f"{pdf.stem}.jpg"
            (OUT / level / "receipts" / f"{pdf.stem}.json").write_text(json.dumps(truth, indent=2))
        for i, pdf in enumerate(payslips):
            app = pdf.parent.name
            degrade(pdf, OUT / level / "payslips" / f"{app}.jpg", level, seed=100 + i)
            shutil.copy(pdf.parent / "truth.json", OUT / level / "payslips" / f"{app}.json")
    print(f"{len(receipts)} receipts and {len(payslips)} payslips x {len(LEVELS)} levels -> {OUT}")


if __name__ == "__main__":
    main()
