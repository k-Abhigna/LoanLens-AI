"""Baseline extractor: regular expressions. Free, fast, offline - and brittle.

The LLM extractor (llm.py) is compared against this baseline in the evaluation.
"""

import re

from loanlens.schemas import (ApplicationFields, BankStatementFields, PayslipFields,
                              ReceiptFields)

# Amounts always have 2 decimals. OCR may read ',' as ';' or ':' so accept any separator.
MONEY = r"-?\$?\s?-?\d[\d,;:.]*[.,:;]\d{2}(?!\d)"


def parse_money(text: str | None) -> float | None:
    """'$1,103.26' / '$1;103.26' / '-$468.70' -> number."""
    if not text:
        return None
    digits = re.sub(r"\D", "", text)
    if not digits:
        return None
    value = int(digits) / 100
    return -value if "-" in text else value


def _fix_ocr_words(value: str | None) -> str | None:
    """'Angela.Morgan' / 'BrightwaveTelecom' -> 'Angela Morgan' / 'Brightwave Telecom'."""
    if not value:
        return value
    value = re.sub(r"[.'`]", " ", value)
    value = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", value)
    return " ".join(value.split())


SEP = r"[\s:.,;]*"  # OCR often adds stray ':' or '.' between label and value


def _label(label: str) -> str:
    """'Gross Pay' -> regex that also matches 'GrossPay' (OCR drops spaces)."""
    return r"[\s.]*".join(map(re.escape, label.split()))


def _find(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text, flags=re.IGNORECASE)
    return match.group(1).strip(" .:;,") if match else None


def _text_after(label: str, text: str) -> str | None:
    return _find(rf"{_label(label)}{SEP}(.+)", text)


def _money_after(label: str, text: str) -> float | None:
    return parse_money(_find(rf"{_label(label)}{SEP}({MONEY})", text))


def _int_after(label: str, text: str) -> int | None:
    value = _find(rf"{_label(label)}{SEP}(\d+)", text)
    return int(value) if value else None


def extract_application(text: str) -> ApplicationFields:
    return ApplicationFields(
        applicant_name=_text_after("Applicant Name", text),
        employer=_text_after("Employer", text),
        job_title=_text_after("Job Title", text),
        years_employed=_int_after("Years Employed", text),
        stated_annual_income=_money_after("Annual Income", text),
        monthly_debt_payments=_money_after("Monthly Debt Payments", text),
        loan_amount=_money_after("Loan Amount", text),
        term_months=_int_after("Term", text),
        monthly_installment=_money_after("Monthly Installment", text),
        purpose=_text_after("Purpose", text),
        home_ownership=_text_after("Home Ownership", text),
    )


def _clean_period(value: str | None) -> str | None:
    """'20.18-06-01to2018-06-30' -> '2018-06-01 to 2018-06-30'."""
    if not value:
        return None
    value = re.sub(r"(?<=\d)[.:,](?=\d)", "", value)
    dates = re.findall(r"\d{4}-\d{2}-\d{2}", value)
    return " to ".join(dates[:2]) if len(dates) >= 2 else value


def extract_payslip(text: str) -> PayslipFields:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return PayslipFields(
        employee_name=_fix_ocr_words(_text_after("Employee Name", text)),
        employer=_fix_ocr_words(lines[0]) if lines else None,  # letterhead
        pay_period=_clean_period(_text_after("Pay Period", text)),
        gross_pay=_money_after("Gross Pay", text),
        total_deductions=_money_after("Total Deductions", text),
        net_pay=_money_after("Net Pay", text),
        ytd_gross=_money_after("YTD Gross", text),
    )


def clean_ocr_payslip(slip: PayslipFields) -> PayslipFields:
    """Undo OCR damage in text fields, whichever extractor read them."""
    return slip.model_copy(update={
        "employee_name": _fix_ocr_words(slip.employee_name),
        "employer": _fix_ocr_words(slip.employer),
        "pay_period": _clean_period(slip.pay_period),
    })


def extract_bank_statement(text: str) -> BankStatementFields:
    credits, payer = [], None
    for line in text.splitlines():
        if "PAYROLL" in line.upper():
            match = re.search(rf"(PAYROLL.*?)\s+({MONEY})", line, flags=re.IGNORECASE)
            if match:
                payer = payer or match.group(1).strip()
                credits.append(parse_money(match.group(2)))
    return BankStatementFields(
        account_holder=_text_after("Account Holder", text),
        opening_balance=_money_after("Opening Balance", text),
        closing_balance=_money_after("Closing Balance", text),
        salary_credits=credits,
        salary_payer=payer,
    )


# Repayment receipts: every lender prints the same facts under its own labels, often two
# label/value pairs per line ("Loan ID MRB/2024/1 Product Education Loan").
RECEIPT_LABELS = {
    "loan_id": ["Loan Account No", "Loan ID", "Account Number"],
    "loan_type": ["Loan Type", "Product", "Facility"],
    "borrower_name": ["Borrower Name", "Name of Borrower", "Customer"],
    "principal_amount": ["Sanctioned Amount", "Loan Amount", "Principal"],
    "interest_rate": ["Rate of Interest (p.a.)", "Interest Rate", "ROI"],
    "tenure_months": ["Repayment Period", "Tenure", "Term"],
    "emi_amount": ["Equated Monthly Instalment (EMI)", "Instalment (EMI)", "Monthly Instalment",
                   "EMI Amount"],
    "disbursed": ["Disbursement Date", "Date of Disbursal", "Disbursed On"],
    "installments_paid": ["Instalments Paid", "EMIs Received", "No. of EMIs Paid"],
    "total_paid": ["Total Amount Paid", "Total Received", "Total Paid to Date"],
    "principal_repaid": ["Principal Repaid", "Principal Received", "Principal Paid"],
    "interest_paid": ["Interest Paid", "Interest Received"],
    "late_fees": ["Total Late Fees", "Penalty Charged", "Late Payment Charges"],
    "outstanding_principal": ["Outstanding Principal", "Principal Outstanding",
                              "Balance Principal"],
    "next_due_date": ["Next Due Date", "Next Instalment Due", "Next EMI Date"],
}
_ALL_LABELS = sorted({lab for labs in RECEIPT_LABELS.values() for lab in labs}, key=len,
                     reverse=True)  # longest first, so "Principal Repaid" beats "Principal"
_LABEL_RE = re.compile("|".join(rf"(?<![A-Za-z]){_label(lab)}(?![A-Za-z])" for lab in _ALL_LABELS),
                       re.IGNORECASE)
_LABEL_KEY = {_squash: key for key, labs in RECEIPT_LABELS.items()
              for _squash in ("".join(lab.lower().split()) for lab in labs)}
_DATE_FORMATS = ["%d-%m-%Y", "%d %b %Y", "%Y-%m-%d", "%d/%m/%Y"]


def _receipt_pairs(text: str) -> dict[str, list[str]]:
    """label -> value for every known label, where the value runs to the next label.

    Line by line first; then once more over the whole text joined into one line, for labels
    that a narrow column wrapped onto two lines ("Late Payment" / "Charges INR 500.00").
    """
    pairs: dict[str, list[str]] = {}
    for chunk in [*text.splitlines(), " ".join(text.split())]:
        hits = list(_LABEL_RE.finditer(chunk))
        for i, hit in enumerate(hits):
            end = hits[i + 1].start() if i + 1 < len(hits) else len(chunk)
            key = _LABEL_KEY.get("".join(hit.group(0).lower().split()))
            value = chunk[hit.end():end].strip(" :.-：")
            if key and value:
                pairs.setdefault(key, []).append(value)  # in reading order; first usable wins
    return pairs


def _first(values: list[str] | None, parse):
    """The first candidate that parses: skips prose such as the footer's 'late payment
    charges are levied at 2%...' that happens to contain a label."""
    for value in values or []:
        parsed = parse(value)
        if parsed is not None:
            return parsed
    return None


def _money(value: str | None) -> float | None:
    """The first real amount in the value ('INR 1,925.58'); prose like '2% of' is ignored."""
    match = re.search(MONEY, value or "")
    amount = parse_money(match.group()) if match else None
    return abs(amount) if amount is not None else None  # OCR reads "INR-1,045.95" for "INR 1,045.95"


def _to_date(value: str | None) -> str | None:
    from datetime import datetime
    words = (value or "").split()
    for n in (3, 1):  # "26 Apr 2025" or "2025-04-26", ignoring whatever follows
        for fmt in _DATE_FORMATS:
            try:
                return datetime.strptime(" ".join(words[:n]), fmt).date().isoformat()
            except ValueError:
                continue
    return None


def _first_int(value: str | None) -> int | None:
    match = re.search(r"\d+", value or "")
    return int(match.group()) if match else None


def _percent(value: str | None) -> float | None:
    match = re.search(r"\d+(?:\.\d+)?", value or "")
    return float(match.group()) if match else None


def _text(value: str | None) -> str | None:
    value = (value or "").strip()
    return value if value and len(value) <= 60 else None


def extract_receipt(text: str) -> ReceiptFields:
    pairs = _receipt_pairs(text)
    lender = _fix_ocr_words(next((ln.strip() for ln in text.splitlines() if ln.strip()), None))
    return ReceiptFields(
        lender=lender,
        loan_id=_first(pairs.get("loan_id"), lambda v: v.split()[0] if v.split() else None),
        loan_type=_first(pairs.get("loan_type"), _text),
        borrower_name=_fix_ocr_words(_first(pairs.get("borrower_name"), _text)),
        principal_amount=_first(pairs.get("principal_amount"), _money),
        interest_rate=_first(pairs.get("interest_rate"), _percent),
        tenure_months=_first(pairs.get("tenure_months"), _first_int),
        emi_amount=_first(pairs.get("emi_amount"), _money),
        installments_paid=_first(pairs.get("installments_paid"), _first_int),
        total_paid=_first(pairs.get("total_paid"), _money),
        late_fees=_first(pairs.get("late_fees"), _money),
        outstanding_principal=_first(pairs.get("outstanding_principal"), _money),
        next_due_date=_first(pairs.get("next_due_date"), _to_date),
    )


EXTRACTORS = {
    "application": extract_application,
    "payslip": extract_payslip,
    "bank_statement": extract_bank_statement,
    "loan_receipt": extract_receipt,
}


def extract(doc_type: str, text: str):
    return EXTRACTORS[doc_type](text)
