# Harder scans: how offline reading degrades

Offline OCR (RapidOCR) + rules, no LLM. 16 receipts and 20 payslips per level; payslip
fields are scored on the layout the rules know, so only scan damage is measured.

| Scan level | Documents classified | Receipt fields | Payslip fields |
|---|---|---|---|
| mild | 100.0% | 80.8% | 97.4% |
| medium | 80.6% | 21.2% | 44.2% |
| hard | 0.0% | 6.7% | 10.4% |

mild = small tilt and blur · medium = more tilt and blur, lower resolution, shadow, JPEG artefacts · hard = strong tilt, heavy blur, low resolution, dark corner, heavy compression
