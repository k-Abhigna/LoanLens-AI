"""Split one combined PDF ("loan packet") into its separate documents.

Applicants often send everything as one PDF: application form, payslip, bank statement and
receipts for existing loans, in any order, sometimes with scanned pages. This module reads
each page (text layer, or OCR when a page is only an image), classifies it, and groups the
pages into documents:

  - a page that carries a document's first-page marker (e.g. "Applicant Name", "Loan
    Details") starts a new document, so two receipts in a row stay two documents;
  - a page without one (a continuation such as page 2 of an EMI table) joins the document
    before it.

    expand_packets(paths, workdir)  ->  paths with every multi-document PDF replaced by
                                        one PDF per document, named after its type
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_raw

from loanlens.extract.classify import classify
from loanlens.extract.text import ocr_image

# Text that appears only on the FIRST page of each document type (OCR may drop spaces)
START_MARKERS = {
    "application": ["applicantname", "loanapplication"],
    "payslip": ["employeename", "staffname", "payslip", "earningsstatement"],
    "bank_statement": ["accountholder", "customername"],
    "loan_receipt": ["loandetails"],
}
MIN_TEXT_CHARS = 40  # fewer characters than this on a PDF page means it is a scan: OCR it


@dataclass
class Segment:
    doc_type: str
    pages: list[int]          # 0-based page numbers in the packet
    confidence: float
    read_with: str            # "pdf_text" or "ocr" (any page needed OCR)


def page_texts(pdf_path: Path) -> list[tuple[str, str]]:
    """(text, method) per page; image-only pages are rendered and OCR'd."""
    out = []
    with pdfplumber.open(pdf_path) as pdf:
        layer = [page.extract_text() or "" for page in pdf.pages]
    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        for i, text in enumerate(layer):
            if len(text.strip()) >= MIN_TEXT_CHARS:
                out.append((text, "pdf_text"))
                continue
            with tempfile.TemporaryDirectory() as tmp:
                img = Path(tmp) / f"page{i}.png"
                doc[i].render(scale=2).to_pil().save(img)
                out.append((ocr_image(img), "ocr"))
    finally:
        doc.close()
    return out


def _starts_document(doc_type: str, text: str) -> bool:
    squashed = "".join(text.lower().split())
    return any(marker in squashed for marker in START_MARKERS.get(doc_type, []))


def segment_pages(texts: list[tuple[str, str]]) -> list[Segment]:
    segments: list[Segment] = []
    for i, (text, method) in enumerate(texts):
        doc_type, conf = classify(text)
        current = segments[-1] if segments else None
        starts = doc_type != "unknown" and _starts_document(doc_type, text)
        if current and not starts and (doc_type in ("unknown", current.doc_type)):
            current.pages.append(i)  # continuation page
            if method == "ocr":
                current.read_with = "ocr"
            continue
        segments.append(Segment(doc_type, [i], conf, method))
    return segments


def split_packet(pdf_path: Path, out_dir: Path,
                 segments: list[Segment] | None = None) -> list[tuple[Segment, Path]]:
    """Write one PDF per document found in the packet. Returns (segment, path) pairs."""
    pdf_path, out_dir = Path(pdf_path), Path(out_dir)
    segments = segments if segments is not None else segment_pages(page_texts(pdf_path))
    out_dir.mkdir(parents=True, exist_ok=True)
    src = pdfium.PdfDocument(str(pdf_path))
    written = []
    try:
        for n, seg in enumerate(segments, 1):
            stem = out_dir / f"{pdf_path.stem}_{n:02d}_{seg.doc_type}"
            image = _scan_image(src, seg, stem)
            if image:  # a scanned page goes back out as its image: OCR and evidence as usual
                written.append((seg, image))
                continue
            target = stem.with_suffix(".pdf")
            part = pdfium.PdfDocument.new()
            part.import_pages(src, seg.pages)
            part.save(str(target))
            part.close()
            written.append((seg, target))
    finally:
        src.close()
    return written


def _scan_image(src: pdfium.PdfDocument, seg: Segment, stem: Path) -> Path | None:
    """For a one-page scanned document, extract the page's single embedded image."""
    if seg.read_with != "ocr" or len(seg.pages) != 1:
        return None
    images = list(src[seg.pages[0]].get_objects(filter=[pdfium_raw.FPDF_PAGEOBJ_IMAGE]))
    if len(images) != 1:
        return None
    images[0].extract(str(stem))  # writes stem.jpg / stem.png, whichever the PDF holds
    found = sorted(stem.parent.glob(stem.name + ".*"))
    return found[0] if found else None


def expand_packets(paths: list[Path], workdir: Path) -> list[Path]:
    """Replace every multi-document PDF in `paths` by its split documents.

    Single-page PDFs and multi-page PDFs that hold one document are kept as they are.
    """
    out: list[Path] = []
    for path in map(Path, paths):
        if path.suffix.lower() == ".pdf":
            with pdfplumber.open(path) as pdf:
                multi_page = len(pdf.pages) > 1
            if multi_page:
                segments = segment_pages(page_texts(path))
                if len(segments) > 1:
                    out += [p for _, p in split_packet(path, Path(workdir), segments)]
                    continue
        out.append(path)
    return out
