"""Indian income documents (salary slip + Form 16) and PII masking."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from loanlens.extract.classify import classify
from loanlens.extract.text import get_text
from loanlens.harness import LLMResult
from loanlens.pii import mask, unmasked_identifiers
from loanlens.pipeline import document_files, process_documents
from loanlens.rag import LoanKnowledgeBase

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "none")
    monkeypatch.setenv("LOANLENS_TRACE", "0")


@pytest.fixture(scope="module")
def employees(tmp_path_factory):
    out = tmp_path_factory.mktemp("india")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "generate_indian_docs.py"),
                    "--n", "8", "--out", str(out)], check=True, capture_output=True)
    return [(p, json.loads((p / "truth.json").read_text()))
            for p in sorted(out.glob("IN-*")) if not list(p.glob("*.jpg"))]


def test_pii_masking():
    text = "PAN ABCPK1234D Aadhaar 1234 5678 9012 A/c 001234567890123 Net Pay 1,23,456.00"
    masked = mask(text)
    assert "ABCPK1234D" not in masked and "XXXXX1234D" in masked
    assert "XXXX XXXX 9012" in masked and "0123" in masked and "001234567890123" not in masked
    assert "1,23,456.00" in masked  # amounts are never touched
    assert unmasked_identifiers(masked) == []


def test_documents_are_classified_and_read(employees):
    for folder, truth in employees:
        result = process_documents(document_files(folder))
        types = sorted(d["doc_type"] for d in result["documents"])
        assert types == ["form16", "payslip"]
        slip = next(d for d in result["documents"] if d["doc_type"] == "payslip")
        assert slip["fields"]["net_pay"] == pytest.approx(truth["salary_slip"]["net"])
        assert slip["currency"] == "INR"
        f16 = next(d for d in result["documents"] if d["doc_type"] == "form16")
        assert f16["fields"]["gross_salary"] == pytest.approx(truth["form16"]["gross_salary"])
        assert f16["fields"]["pan"] == "XXXXX" + truth["pan"][5:]


def test_form16_check_catches_inflated_slips(employees):
    for folder, truth in employees:
        result = process_documents(document_files(folder))
        check = next(c for c in result["checks"] if c["name"] == "income_vs_form16")
        assert check["status"] == ("fail" if truth["inflated"] else "pass"), check


def test_no_identifiers_reach_the_index_or_the_llm(employees, monkeypatch):
    folder, truth = employees[0]
    kb = LoanKnowledgeBase(retrieval="tfidf")
    kb.ingest_application("IN", document_files(folder), process_documents(document_files(folder)))
    kb._ensure_index()
    assert not [x for c in kb.chunks for x in unmasked_identifiers(c.text)]

    prompts = []

    def fake(task, prompt, **kwargs):
        prompts.append(prompt)
        return LLMResult("{}", "gemini", "fake", 1.0)
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setattr("loanlens.extract.llm.complete", fake)
    process_documents(document_files(folder), "llm")
    assert prompts and truth["pan"] not in "".join(prompts)
    assert truth["bank_account"] not in "".join(prompts)
