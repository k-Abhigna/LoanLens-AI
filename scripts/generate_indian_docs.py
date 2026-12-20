"""Generate Indian income documents: monthly salary slip + Form 16 (Part B), with answer keys.

    python scripts/generate_indian_docs.py            # 24 employees -> data/raw/india/IN-001/...

Each employee folder has salary_slip.pdf (or salary_slip_scan.jpg), form16.pdf and truth.json.
Salary structure follows common Indian practice: Basic, HRA, Special Allowance, Conveyance;
Provident Fund (12% of Basic), Professional Tax, Income Tax (TDS), ESI when gross is low.
Amounts use Indian digit grouping (1,23,456.00). Two employer layouts.

A quarter of the employees have an INFLATED salary slip (earnings scaled up 30-60%) while
their Form 16 shows the salary actually reported to the tax department, the case the
Form 16 cross-check in LoanLens is meant to catch. All names, employers and IDs are fictional.
"""

import argparse
import csv
import json
import random
import shutil
import string
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from loanlens.generate.scan import pdf_to_scan  # noqa: E402

OUT = ROOT / "data" / "raw" / "india"
EMPLOYERS = ["Deccan Softech Pvt Ltd", "Godavari Pharma Ltd", "Charminar Logistics Pvt Ltd",
             "Krishna Infra Projects Ltd", "Banjara Retail Pvt Ltd", "Nallamala Analytics LLP"]
CITIES = ["Hyderabad", "Bengaluru", "Chennai", "Pune", "Visakhapatnam"]
FIRST = ["Sai", "Lakshmi", "Ravi", "Divya", "Kiran", "Swathi", "Anil", "Harika", "Naveen",
         "Pavani", "Srinivas", "Keerthi", "Mahesh", "Bhavana", "Teja", "Sowmya"]
LAST = ["Reddy", "Rao", "Naidu", "Sharma", "Varma", "Chowdary", "Iyer", "Kumar", "Prasad"]
MONTHS = ["April", "May", "June", "July", "August", "September", "October", "November",
          "December", "January", "February", "March"]


def inr(x: float) -> str:
    """Indian digit grouping: 1234567.5 -> 12,34,567.50"""
    whole, frac = f"{x:.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [tail]) + "." + frac if groups else f"{tail}.{frac}"


def r2(x: float) -> float:
    return round(x + 1e-9, 2)


def pan(rng: random.Random) -> str:
    letters = "".join(rng.choice(string.ascii_uppercase) for _ in range(3)) + "P"
    return letters + rng.choice(string.ascii_uppercase) + f"{rng.randint(1000, 9999)}" + \
        rng.choice(string.ascii_uppercase)


def salary(monthly_gross: float) -> dict:
    basic = r2(monthly_gross * 0.45)
    hra = r2(basic * 0.40)
    conveyance = 1600.0
    special = r2(monthly_gross - basic - hra - conveyance)
    gross = r2(basic + hra + conveyance + special)
    pf = r2(basic * 0.12)
    pt = 200.0 if gross > 20000 else 150.0
    esi = r2(gross * 0.0075) if gross <= 21000 else 0.0
    annual_taxable = max(gross * 12 - 75000, 0)
    tds = r2(max(annual_taxable - 700000, 0) * 0.10 / 12)  # simplified new-regime slab
    deductions = {"Provident Fund": pf, "Professional Tax": pt, "Income Tax (TDS)": tds}
    if esi:
        deductions["ESI"] = esi
    total_ded = r2(sum(deductions.values()))
    return {"earnings": {"Basic": basic, "House Rent Allowance": hra,
                         "Conveyance Allowance": conveyance, "Special Allowance": special},
            "gross": gross, "deductions": deductions, "total_deductions": total_ded,
            "net": r2(gross - total_ded)}


def build_employee(i: int, rng: random.Random, inflate: bool) -> dict:
    true_monthly = float(rng.randrange(18000, 260000, 500))
    true = salary(true_monthly)
    shown = salary(true_monthly * rng.uniform(1.3, 1.6)) if inflate else true
    month_i = rng.randrange(0, 12)
    year = 2025 if month_i < 9 else 2026  # FY 2025-26: April-December 2025, January-March 2026
    employer = rng.choice(EMPLOYERS)
    annual_gross = r2(true["gross"] * 12 * rng.uniform(0.99, 1.03))  # small arrears / bonus
    annual_taxable = r2(max(annual_gross - 75000, 0))
    return {
        "employee_id": f"IN-{i + 1:03d}",
        "name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
        "employer": employer,
        "city": rng.choice(CITIES),
        "designation": rng.choice(["Software Engineer", "Analyst", "Pharmacist",
                                   "Site Engineer", "Store Manager", "Accountant"]),
        "emp_code": f"E{rng.randint(10000, 99999)}",
        "pan": pan(rng),
        "uan": str(rng.randint(10**11, 10**12 - 1)),
        "bank_account": str(rng.randint(10**13, 10**14 - 1)),
        "month": f"{MONTHS[month_i]} {year}",
        "layout": rng.choice(["IN1", "IN2"]),
        "salary_slip": shown,
        "form16": {"assessment_year": "2026-27", "financial_year": "2025-26",
                   "gross_salary": annual_gross, "standard_deduction": 75000.0,
                   "taxable_income": annual_taxable,
                   "tax_deducted": r2(max(annual_taxable - 700000, 0) * 0.10)},
        "inflated": inflate,
    }


def _table(rows, widths, head_color):
    t = Table(rows, colWidths=[w * mm for w in widths])
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"), ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BACKGROUND", (0, 0), (-1, 0), head_color), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b0b7c3")),
        ("ALIGN", (1, 1), (1, -1), "RIGHT"), ("ALIGN", (3, 1), (3, -1), "RIGHT")]))
    return t


def render_slip(e: dict, path: Path) -> None:
    s, styles = e["salary_slip"], getSampleStyleSheet()
    color = colors.HexColor("#7a2e0e" if e["layout"] == "IN1" else "#1d4e89")
    title = ParagraphStyle("t", parent=styles["Title"], fontSize=16, textColor=color, alignment=0)
    small = ParagraphStyle("s", parent=styles["Normal"], fontSize=8.5, textColor=colors.grey)
    if e["layout"] == "IN1":
        heading = f"Salary Slip for the month of {e['month']}"
        info = [["Employee Name", e["name"], "Employee Code", e["emp_code"]],
                ["Designation", e["designation"], "PAN", e["pan"]],
                ["UAN", e["uan"], "Bank A/c No", e["bank_account"]]]
    else:
        heading = f"Payslip - {e['month']}"
        info = [["Name of Employee", e["name"], "Emp. ID", e["emp_code"]],
                ["Designation", e["designation"], "PAN No", e["pan"]],
                ["PF UAN", e["uan"], "Account Number", e["bank_account"]]]
    earn = list(s["earnings"].items())
    ded = list(s["deductions"].items())
    rows = [["Earnings", "Amount (Rs.)", "Deductions", "Amount (Rs.)"]]
    for k in range(max(len(earn), len(ded))):
        a = earn[k] if k < len(earn) else ("", None)
        b = ded[k] if k < len(ded) else ("", None)
        rows.append([a[0], inr(a[1]) if a[1] is not None else "",
                     b[0], inr(b[1]) if b[1] is not None else ""])
    gross_label = "Gross Earnings" if e["layout"] == "IN1" else "Total Earnings"
    rows.append([gross_label, inr(s["gross"]), "Total Deductions", inr(s["total_deductions"])])
    net_label = "Net Pay" if e["layout"] == "IN1" else "Net Salary"
    info_t = Table(info, colWidths=[32 * mm, 58 * mm, 32 * mm, 58 * mm])
    info_t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9),
                                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold")]))
    story = [Paragraph(e["employer"], title),
             Paragraph(f"{e['city']} · {heading}", styles["Normal"]), Spacer(1, 8), info_t,
             Spacer(1, 10), _table(rows, [48, 38, 48, 38], color), Spacer(1, 10),
             Paragraph(f"<b>{net_label}: Rs. {inr(s['net'])}</b>", styles["Normal"]),
             Spacer(1, 12),
             Paragraph("This is a system generated payslip. Synthetic document for testing - "
                       "all names, numbers and identifiers are fictional.", small)]
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm,
                      topMargin=14 * mm).build(story)


def render_form16(e: dict, path: Path) -> None:
    f, styles = e["form16"], getSampleStyleSheet()
    title = ParagraphStyle("t", parent=styles["Title"], fontSize=14)
    small = ParagraphStyle("s", parent=styles["Normal"], fontSize=8.5, textColor=colors.grey)
    rows = [["Particulars", "Amount (Rs.)"],
            ["Gross Salary", inr(f["gross_salary"])],
            ["Less: Standard Deduction u/s 16(ia)", inr(f["standard_deduction"])],
            ["Total Taxable Income", inr(f["taxable_income"])],
            ["Total Tax Deducted at Source", inr(f["tax_deducted"])]]
    head = [["Name of the Employer", e["employer"]],
            ["Name of the Employee", e["name"]],
            ["PAN of the Employee", e["pan"]],
            ["Assessment Year", f["assessment_year"]],
            ["Financial Year", f["financial_year"]]]
    head_t = Table(head, colWidths=[60 * mm, 110 * mm])
    head_t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9.5),
                                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b0b7c3"))]))
    body = Table(rows, colWidths=[110 * mm, 60 * mm])
    body.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9.5),
                              ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                              ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                              ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b0b7c3"))]))
    story = [Paragraph("FORM NO. 16", title),
             Paragraph("PART B - Details of Salary Paid and Tax Deducted at Source",
                       styles["Normal"]), Spacer(1, 10), head_t, Spacer(1, 12), body,
             Spacer(1, 12),
             Paragraph("Certificate under section 203 of the Income-tax Act, 1961. Synthetic "
                       "document for testing - all names, numbers and identifiers are fictional.",
                       small)]
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                      topMargin=16 * mm).build(story)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n", type=int, default=24)
    ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    if args.out.exists():
        shutil.rmtree(args.out)
    args.out.mkdir(parents=True)
    inflated = set(rng.sample(range(args.n), args.n // 4))
    scans = set(rng.sample(range(args.n), args.n // 6))
    manifest = []
    for i in range(args.n):
        e = build_employee(i, rng, i in inflated)
        folder = args.out / e["employee_id"]
        folder.mkdir()
        slip = folder / "salary_slip.pdf"
        render_slip(e, slip)
        if i in scans:
            pdf_to_scan(slip, folder / "salary_slip_scan.jpg", seed=i)
            slip.unlink()
        render_form16(e, folder / "form16.pdf")
        (folder / "truth.json").write_text(json.dumps(e, indent=2))
        manifest.append({"employee_id": e["employee_id"], "inflated": e["inflated"],
                         "layout": e["layout"], "scan": i in scans})
    with (args.out / "manifest.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(manifest[0]))
        w.writeheader()
        w.writerows(manifest)
    print(f"{args.n} employees ({len(inflated)} inflated slips, {len(scans)} scans) -> {args.out}")


if __name__ == "__main__":
    main()
