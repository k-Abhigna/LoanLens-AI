"""Decide what kind of document this is, from keywords in its text."""

from loanlens.schemas import DocType

KEYWORDS: dict[str, list[str]] = {
    "application": ["loan application", "applicant name", "loan amount", "purpose",
                    "monthly installment", "i certify"],
    "payslip": ["earnings statement", "pay slip", "gross pay", "gross earnings", "net pay",
                "net amount", "deductions", "year to date", "employee name", "staff name",
                "pay period", "period covered"],
    "bank_statement": ["account statement", "account summary", "account holder",
                       "customer name", "opening balance", "beginning balance",
                       "closing balance", "ending balance", "deposit", "withdrawals"],
    # Indian salary slips use their own vocabulary; they are reported as "payslip"
    "payslip_in": ["salary slip", "payslip", "provident fund", "professional tax",
                   "house rent allowance", "basic", "total earnings", "gross earnings",
                   "total deductions", "net pay", "net salary", "uan"],
    # Indian Form 16 (Part B): annual salary and tax deducted, issued by the employer
    "form16": ["form no. 16", "form16", "part b", "assessment year", "tax deducted at source",
               "pan of the employee", "standard deduction", "income-tax act"],
    # Repayment receipt / EMI statement of an existing loan
    "loan_receipt": ["repayment schedule", "emi", "instalment", "outstanding", "late fee",
                     "penalty", "late charges", "next due", "next emi", "next instalment",
                     "tenure", "term", "repayment period", "disburs"],
}


ALIASES = {"payslip_in": "payslip"}


def classify(text: str) -> tuple[DocType, float]:
    """Return (doc_type, confidence 0-1). 'unknown' if nothing matches well."""
    squashed = "".join(text.lower().split())  # OCR may drop spaces between words
    scores = {doc: sum("".join(k.split()) in squashed for k in words) / len(words)
              for doc, words in KEYWORDS.items()}
    best = max(scores, key=scores.get)
    if scores[best] < 0.3:
        return "unknown", scores[best]
    return ALIASES.get(best, best), round(scores[best], 2)
