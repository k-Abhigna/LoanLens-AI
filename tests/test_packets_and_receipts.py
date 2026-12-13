"""Loan receipts in the underwriting pipeline, and splitting one combined PDF."""

import json
import subprocess
import sys
from pathlib import Path

import pypdfium2 as pdfium
import pytest
from PIL import Image

from loanlens.extract.classify import classify
from loanlens.extract.rules import extract_receipt
from loanlens.extract.text import get_text
from loanlens.generate.scan import pdf_to_scan
from loanlens.pipeline import document_files, process_documents
from loanlens.split import expand_packets, page_texts, segment_pages

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "none")
    monkeypatch.setenv("LOANLENS_TRACE", "0")


@pytest.fixture(scope="module")
def receipts(tmp_path_factory):
    out = tmp_path_factory.mktemp("receipts")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "generate_receipts.py"), "--n", "6",
                    "--scans", "0", "--out", str(out)], check=True, capture_output=True)
    by_late = {}
    for f in sorted(out.glob("LR-*.json")):
        truth = json.loads(f.read_text())
        by_late.setdefault(truth["late_fees"] > 0, []).append((out / truth["file"], truth))
    return by_late


def test_receipts_are_classified_and_read(receipts):
    for path, truth in receipts[True] + receipts[False]:
        text, _ = get_text(path)
        assert classify(text)[0] == "loan_receipt"
        got = extract_receipt(text)
        assert got.loan_id == truth["loan_id"]
        assert got.emi_amount == pytest.approx(truth["emi_amount"])
        assert got.late_fees == pytest.approx(truth["late_fees"])
        assert got.outstanding_principal == pytest.approx(truth["outstanding_principal"])


def test_late_payments_on_an_existing_loan_go_to_review(make_docs, receipts):
    _, folder = make_docs()
    base = process_documents(document_files(folder))
    assert base["decision"]["decision"] == "APPROVE"

    late, _ = receipts[True][0]
    result = process_documents(document_files(folder) + [late])
    check = next(c for c in result["checks"] if c["name"] == "existing_loan_repayment")
    assert check["status"] == "warn" and "late fees" in check["detail"]
    assert result["decision"]["decision"] == "REVIEW"

    on_time, _ = receipts[False][0]
    result = process_documents(document_files(folder) + [on_time])
    assert result["decision"]["decision"] == "APPROVE"


def merge(paths: list[Path], target: Path) -> Path:
    packet = pdfium.PdfDocument.new()
    for p in paths:
        if p.suffix.lower() != ".pdf":
            as_pdf = p.with_suffix(".page.pdf")
            Image.open(p).convert("RGB").save(as_pdf, "PDF", resolution=144)
            p = as_pdf
        src = pdfium.PdfDocument(str(p))
        packet.import_pages(src)
        src.close()
    packet.save(str(target))
    packet.close()
    return target


def test_combined_pdf_is_split_into_its_documents(make_docs, receipts, tmp_path):
    _, folder = make_docs()
    scan = folder / "payslip_scan.jpg"
    pdf_to_scan(folder / "payslip.pdf", scan, seed=3)
    receipt, _ = receipts[True][0]
    order = [folder / "bank_statement.pdf", receipt, scan, folder / "application.pdf"]
    packet = merge(order, tmp_path / "packet.pdf")

    segments = segment_pages(page_texts(packet))
    assert [s.doc_type for s in segments] == ["bank_statement", "loan_receipt", "payslip",
                                              "application"]
    parts = expand_packets([packet], tmp_path / "split")
    assert len(parts) == 4
    assert parts[2].suffix == ".jpg"  # the scanned page comes back out as an image

    from_packet = process_documents(parts)
    separate = process_documents(order)
    assert from_packet["decision"] == {**separate["decision"]}


def test_single_documents_are_left_alone(make_docs, tmp_path):
    _, folder = make_docs()
    files = document_files(folder)
    assert expand_packets(files, tmp_path) == files


def test_scanned_pdf_is_ocr_read(make_docs, tmp_path):
    _, folder = make_docs()
    scan = tmp_path / "scan.jpg"
    pdf_to_scan(folder / "payslip.pdf", scan, seed=1)
    as_pdf = tmp_path / "scan.pdf"
    Image.open(scan).convert("RGB").save(as_pdf, "PDF", resolution=144)
    text, method = get_text(as_pdf)
    assert method == "ocr" and classify(text)[0] == "payslip"


def test_api_accepts_one_combined_pdf(make_docs, tmp_path):
    from fastapi.testclient import TestClient

    import api

    _, folder = make_docs()
    packet = merge(document_files(folder), tmp_path / "packet.pdf")
    res = TestClient(api.app).post(
        "/applications", files=[("files", ("packet.pdf", packet.read_bytes(), "application/pdf"))])
    assert res.status_code == 200
    body = res.json()
    assert sorted(d["doc_type"] for d in body["documents"]) == ["application", "bank_statement",
                                                                "payslip"]
    assert body["decision"]["decision"] == "APPROVE"
