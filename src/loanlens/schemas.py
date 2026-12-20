"""Data models for every stage of the pipeline.

Pydantic checks types for us, so a bad LLM answer (e.g. a total written as text)
fails loudly instead of silently breaking a decision later.
"""

from typing import Literal, Optional

from pydantic import BaseModel, Field

DocType = Literal["application", "payslip", "bank_statement", "loan_receipt", "form16",
                  "unknown"]


class ApplicationFields(BaseModel):
    applicant_name: Optional[str] = None
    employer: Optional[str] = None
    job_title: Optional[str] = None
    years_employed: Optional[int] = None
    stated_annual_income: Optional[float] = None
    monthly_debt_payments: Optional[float] = None
    loan_amount: Optional[float] = None
    term_months: Optional[int] = None
    monthly_installment: Optional[float] = None
    purpose: Optional[str] = None
    home_ownership: Optional[str] = None


class PayslipFields(BaseModel):
    employee_name: Optional[str] = None
    employer: Optional[str] = None
    pay_period: Optional[str] = None
    gross_pay: Optional[float] = None
    total_deductions: Optional[float] = None
    net_pay: Optional[float] = None
    ytd_gross: Optional[float] = None


class BankStatementFields(BaseModel):
    account_holder: Optional[str] = None
    opening_balance: Optional[float] = None
    closing_balance: Optional[float] = None
    salary_credits: list[float] = Field(default_factory=list)
    salary_payer: Optional[str] = None


class ReceiptFields(BaseModel):
    """Summary of a repayment receipt for an EXISTING loan (the EMI table stays in the text)."""
    lender: Optional[str] = None
    loan_id: Optional[str] = None
    loan_type: Optional[str] = None
    borrower_name: Optional[str] = None
    principal_amount: Optional[float] = None
    interest_rate: Optional[float] = None
    tenure_months: Optional[int] = None
    emi_amount: Optional[float] = None
    installments_paid: Optional[int] = None
    total_paid: Optional[float] = None
    late_fees: Optional[float] = None
    outstanding_principal: Optional[float] = None
    next_due_date: Optional[str] = None


class Form16Fields(BaseModel):
    """Indian Form 16 Part B: salary the employer reported to the Income Tax Department."""
    employee_name: Optional[str] = None
    employer: Optional[str] = None
    pan: Optional[str] = None          # stored masked: XXXXX1234F
    assessment_year: Optional[str] = None
    gross_salary: Optional[float] = None   # annual
    taxable_income: Optional[float] = None
    tax_deducted: Optional[float] = None


class Check(BaseModel):
    name: str
    status: Literal["pass", "warn", "fail"]
    detail: str


class Decision(BaseModel):
    decision: Literal["APPROVE", "REVIEW", "REJECT"]
    reasons: list[str]
    risk_score: float  # 0 (safe) .. 100 (risky)
    confidence: Literal["high", "medium", "low"]
    metrics: dict
