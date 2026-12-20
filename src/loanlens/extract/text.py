"""Get plain text out of a document: PDF text layer, or OCR for scans/photos."""

from functools import lru_cache
from pathlib import Path

import pdfplumber

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"}


@lru_cache(maxsize=1)
def _ocr_engine():
    from rapidocr_onnxruntime import RapidOCR  # imported lazily: it is slow to load
    return RapidOCR()


def _clean_scan(path: str):
    """Remove salt-and-pepper speckle before OCR (3x3 median filter, same image size).

    Measured on degraded receipts (evals/run_hard_scans_eval.py): it lifts field accuracy on
    mild scans and classification on medium ones; contrast stretching added nothing and
    upscaling hurt, so neither is applied.
    """
    import numpy as np
    from PIL import Image, ImageFilter

    with Image.open(path) as im:
        return np.asarray(im.convert("L").filter(ImageFilter.MedianFilter(3)).convert("RGB"))


@lru_cache(maxsize=64)
def ocr_boxes(path: str) -> tuple[dict, ...]:
    """OCR text fragments with their pixel boxes. Cached: the evidence view reuses them."""
    result, _ = _ocr_engine()(_clean_scan(path))
    boxes = []
    for points, text, _score in result or []:
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        boxes.append({"x0": min(xs), "y0": min(ys), "x1": max(xs), "y1": max(ys), "text": text})
    return tuple(boxes)


def ocr_image(path: Path) -> str:
    """Run OCR and rebuild reading order: group word boxes into lines by their height."""
    boxes = [{"x": b["x0"], "y": (b["y0"] + b["y1"]) / 2, "h": b["y1"] - b["y0"],
              "text": b["text"]} for b in ocr_boxes(str(path))]
    if not boxes:
        return ""
    boxes.sort(key=lambda b: b["y"])

    lines, current = [], [boxes[0]]
    for box in boxes[1:]:
        if abs(box["y"] - current[-1]["y"]) < max(box["h"], current[-1]["h"]) * 0.6:
            current.append(box)
        else:
            lines.append(current)
            current = [box]
    lines.append(current)
    return "\n".join(" ".join(b["text"] for b in sorted(line, key=lambda b: b["x"]))
                     for line in lines)


def get_text(path: str | Path) -> tuple[str, str]:
    """Return (text, method) where method is 'pdf_text' or 'ocr'.

    A PDF with (almost) no text layer is a scan saved as PDF: its pages are rendered and OCR'd.
    """
    path = Path(path)
    if path.suffix.lower() in IMAGE_EXTS:
        return ocr_image(path), "ocr"
    with pdfplumber.open(path) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    if len(text.strip()) >= 40:
        return text, "pdf_text"
    return _ocr_pdf(path), "ocr"


def _ocr_pdf(path: Path) -> str:
    import tempfile

    import pypdfium2 as pdfium

    pages = []
    doc = pdfium.PdfDocument(str(path))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for i, page in enumerate(doc):
                img = Path(tmp) / f"page{i}.png"
                page.render(scale=2).to_pil().save(img)
                pages.append(ocr_image(img))
    finally:
        doc.close()
    return "\n".join(pages)
