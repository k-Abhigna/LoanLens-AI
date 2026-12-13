"""Build "loan packets": each application's documents merged into ONE PDF, in random order.

    python scripts/make_packets.py            # -> data/packets/<application_id>.pdf (+ .json)

Scanned payslips (JPG) become image-only pages, so splitting must OCR them. Every third
packet also gets a loan repayment receipt from data/raw/receipts/. The .json next to each
packet records the true document type of every page, for evals/run_split_eval.py.
"""

import argparse
import json
import random
import sys
import tempfile
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from loanlens.config import GENERATED_DIR  # noqa: E402
from loanlens.pipeline import document_files  # noqa: E402

RECEIPTS = ROOT / "data" / "raw" / "receipts"
OUT = ROOT / "data" / "packets"
TYPE_OF = {"application": "application", "payslip": "payslip", "payslip_scan": "payslip",
           "bank_statement": "bank_statement"}


def as_pdf(path: Path, tmp: Path) -> Path:
    if path.suffix.lower() == ".pdf":
        return path
    target = tmp / f"{path.stem}.pdf"
    Image.open(path).convert("RGB").save(target, "PDF", resolution=144)  # image-only page
    return target


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--seed", type=int, default=11)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    receipts = sorted(RECEIPTS.glob("LR-*.pdf")) + sorted(RECEIPTS.glob("LR-*.jpg"))
    OUT.mkdir(parents=True, exist_ok=True)
    folders = sorted(p for p in GENERATED_DIR.iterdir() if p.is_dir())[:args.limit]
    with tempfile.TemporaryDirectory() as tmp:
        for i, folder in enumerate(folders):
            parts = [(TYPE_OF[f.stem], f) for f in document_files(folder)]
            if i % 3 == 0:
                parts.append(("loan_receipt", receipts[(i // 3) % len(receipts)]))
            rng.shuffle(parts)
            packet = pdfium.PdfDocument.new()
            pages = []
            for doc_type, f in parts:
                src = pdfium.PdfDocument(str(as_pdf(f, Path(tmp))))
                packet.import_pages(src)
                pages += [doc_type] * len(src)
                src.close()
            packet.save(str(OUT / f"{folder.name}.pdf"))
            packet.close()
            (OUT / f"{folder.name}.json").write_text(json.dumps(
                {"application_id": folder.name, "page_types": pages,
                 "documents": [{"doc_type": t, "source": f.name} for t, f in parts]}, indent=2))
    print(f"{len(folders)} packets -> {OUT}")


if __name__ == "__main__":
    main()
