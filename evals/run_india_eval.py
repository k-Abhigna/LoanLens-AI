"""Evaluate Indian income documents: salary slip + Form 16, and PII masking.

    python scripts/generate_indian_docs.py
    python evals/run_india_eval.py

Metrics (offline rules, no LLM)
  classified           salary slips -> payslip, Form 16 -> form16
  slip_fields          name, employer, month, gross, deductions, net (PDF and scans)
  form16_fields        employee, employer, assessment year, gross salary, taxable income,
                       tax deducted, PAN (masked)
  inflated_caught      inflated salary slips whose Form 16 check FAILED
  false_alarms         honest slips whose Form 16 check failed
  identifiers_in_index PAN / Aadhaar / account numbers left unmasked in the Q&A index
"""

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from loanlens.config import RESULTS_DIR  # noqa: E402
from loanlens.pii import unmasked_identifiers  # noqa: E402
from loanlens.pipeline import document_files, process_documents  # noqa: E402
from loanlens.rag import LoanKnowledgeBase  # noqa: E402

DATA = ROOT / "data" / "raw" / "india"


def same(got, truth) -> bool:
    if isinstance(truth, (int, float)) and not isinstance(truth, bool):
        return got is not None and abs(float(got) - truth) <= max(0.011, abs(truth) * 0.001)
    norm = lambda v: " ".join(str(v).lower().split())  # noqa: E731
    return got is not None and norm(got) == norm(truth)


def main() -> int:
    if not (DATA / "manifest.csv").exists():
        raise SystemExit("Run: python scripts/generate_indian_docs.py")
    rows = list(csv.DictReader((DATA / "manifest.csv").open()))
    cls = [0, 0]
    slip = {"pdf": [0, 0], "scan": [0, 0]}
    f16 = [0, 0]
    caught = alarms = inflated = honest = 0
    kb = LoanKnowledgeBase(retrieval="tfidf")
    failures = []
    for row in rows:
        folder = DATA / row["employee_id"]
        truth = json.loads((folder / "truth.json").read_text())
        files = document_files(folder)
        result = process_documents(files, "rules")
        kb.ingest_application(row["employee_id"], files, result)
        docs = {d["doc_type"]: d for d in result["documents"]}
        for d in result["documents"]:
            expected = "form16" if "form16" in d["file"] else "payslip"
            cls[0] += d["doc_type"] == expected
            cls[1] += 1
        s = (docs.get("payslip") or {}).get("fields") or {}
        kind = "scan" if row["scan"] == "True" else "pdf"
        ts = truth["salary_slip"]
        for field, value in [("employee_name", truth["name"]), ("employer", truth["employer"]),
                             ("pay_period", truth["month"]), ("gross_pay", ts["gross"]),
                             ("total_deductions", ts["total_deductions"]),
                             ("net_pay", ts["net"])]:
            ok = same(s.get(field), value)
            slip[kind][0] += ok
            slip[kind][1] += 1
            if not ok:
                failures.append((row["employee_id"], "payslip", field, s.get(field), value))
        f = (docs.get("form16") or {}).get("fields") or {}
        tf = truth["form16"]
        for field, value in [("employee_name", truth["name"]), ("employer", truth["employer"]),
                             ("assessment_year", tf["assessment_year"]),
                             ("gross_salary", tf["gross_salary"]),
                             ("taxable_income", tf["taxable_income"]),
                             ("tax_deducted", tf["tax_deducted"]),
                             ("pan", "XXXXX" + truth["pan"][5:])]:
            ok = same(f.get(field), value)
            f16[0] += ok
            f16[1] += 1
            if not ok:
                failures.append((row["employee_id"], "form16", field, f.get(field), value))
        flagged = any(c["name"] == "income_vs_form16" and c["status"] == "fail"
                      for c in result["checks"])
        if truth["inflated"]:
            inflated += 1
            caught += flagged
        else:
            honest += 1
            alarms += flagged
    kb._ensure_index()
    leaked = [x for c in kb.chunks for x in unmasked_identifiers(c.text)]
    pct = lambda a: a[0] / max(a[1], 1)  # noqa: E731
    r = {"employees": len(rows), "documents": cls[1], "classified": round(pct(cls), 3),
         "slip_fields_pdf": round(pct(slip["pdf"]), 3),
         "slip_fields_scan": round(pct(slip["scan"]), 3),
         "form16_fields": round(pct(f16), 3),
         "inflated_slips": inflated, "inflated_caught": caught,
         "honest_slips": honest, "false_alarms": alarms,
         "identifiers_in_index": len(leaked), "failures": failures}
    md = "\n".join([
        "# Indian income documents: salary slip + Form 16", "",
        f"{r['employees']} employees · 2 employer layouts · "
        f"{sum(x['scan'] == 'True' for x in rows)} scanned slips · "
        f"{inflated} inflated salary slips · offline rules, no LLM", "",
        "| Metric | Result |", "|---|---|",
        f"| Documents classified correctly | {r['classified']:.1%} |",
        f"| Salary slip fields, PDF / scan | {r['slip_fields_pdf']:.1%} / "
        f"{r['slip_fields_scan']:.1%} |",
        f"| Form 16 fields (incl. masked PAN) | {r['form16_fields']:.1%} |",
        f"| Inflated salary slips caught by the Form 16 check | {caught} of {inflated} |",
        f"| False alarms on honest slips | {alarms} of {honest} |",
        f"| PAN / Aadhaar / account numbers left unmasked in the Q&A index | {len(leaked)} |",
    ]) + "\n"
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "india.md").write_text(md)
    (RESULTS_DIR / "india.json").write_text(json.dumps(r, indent=2, default=str))
    print(md)
    for f in failures[:10]:
        print(f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
