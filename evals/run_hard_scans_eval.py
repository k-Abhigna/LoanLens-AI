"""How reading degrades as scans get worse (offline OCR + rules, no LLM).

    python scripts/make_hard_scans.py
    python evals/run_hard_scans_eval.py

For each level (mild, medium, hard) it scores:
  classified     document recognised as the right type
  receipt_fields receipt summary fields read correctly (13 fields x 16 receipts)
  payslip_fields payslip fields read correctly, on payslips in the layout the rules know,
                 so the number reflects scan damage, not an unseen layout
The same images can be sent to Reducto or an LLM to see which reader holds up best.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from loanlens.config import RESULTS_DIR  # noqa: E402
from loanlens.extract.classify import classify  # noqa: E402
from loanlens.extract.rules import clean_ocr_payslip, extract_payslip, extract_receipt  # noqa: E402
from loanlens.extract.text import get_text  # noqa: E402
from loanlens.schemas import PayslipFields, ReceiptFields  # noqa: E402

SCANS = ROOT / "data" / "hard_scans"


def same(got, truth) -> bool:
    if isinstance(truth, (int, float)) and not isinstance(truth, bool):
        return got is not None and abs(float(got) - truth) <= max(0.011, abs(truth) * 0.001)
    norm = lambda v: " ".join(str(v).lower().split())  # noqa: E731
    return got is not None and norm(got) == norm(truth)


def score_level(level: Path) -> dict:
    cls = [0, 0]
    rec = [0, 0]
    slip = [0, 0]
    for img in sorted((level / "receipts").glob("*.jpg")):
        text, _ = get_text(img)
        cls[0] += classify(text)[0] == "loan_receipt"
        cls[1] += 1
        truth = json.loads(img.with_suffix(".json").read_text())
        got = extract_receipt(text).model_dump()
        for f in ReceiptFields.model_fields:
            rec[0] += same(got[f], truth[f])
            rec[1] += 1
    n_slips = 0
    for img in sorted((level / "payslips").glob("*.jpg")):
        text, _ = get_text(img)
        cls[0] += classify(text)[0] == "payslip"
        cls[1] += 1
        truth = json.loads(img.with_suffix(".json").read_text())
        if truth["templates"].get("payslip", "A") != "A":
            continue  # unseen layout: rules can't read it at any scan quality
        n_slips += 1
        got = clean_ocr_payslip(extract_payslip(text)).model_dump()
        for f in PayslipFields.model_fields:
            slip[0] += same(got[f], truth["payslip"][f])
            slip[1] += 1
    return {"documents": cls[1], "classified": round(cls[0] / cls[1], 3),
            "receipt_fields": round(rec[0] / rec[1], 3),
            "payslip_fields": round(slip[0] / max(slip[1], 1), 3), "payslips_scored": n_slips}


def main() -> int:
    levels = [p for p in (SCANS / name for name in ("mild", "medium", "hard")) if p.exists()]
    if not levels:
        raise SystemExit("Run: python scripts/make_hard_scans.py")
    results = {lv.name: score_level(lv) for lv in levels}
    rows = [f"| {name} | {r['classified']:.1%} | {r['receipt_fields']:.1%} | "
            f"{r['payslip_fields']:.1%} |" for name, r in results.items()]
    md = "\n".join([
        "# Harder scans: how offline reading degrades", "",
        "Offline OCR (RapidOCR) + rules, no LLM. 16 receipts and 20 payslips per level; payslip",
        "fields are scored on the layout the rules know, so only scan damage is measured.", "",
        "| Scan level | Documents classified | Receipt fields | Payslip fields |",
        "|---|---|---|---|", *rows, "",
        "mild = small tilt and blur · medium = more tilt and blur, lower resolution, shadow, "
        "JPEG artefacts · hard = strong tilt, heavy blur, low resolution, dark corner, heavy "
        "compression",
    ]) + "\n"
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "hard_scans.md").write_text(md)
    (RESULTS_DIR / "hard_scans.json").write_text(json.dumps(results, indent=2))
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
