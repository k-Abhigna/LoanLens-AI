# Q&A assistant evaluation

Answers written by: LLM 0 · offline fallback after an LLM error 0 · replaced by the output guardrail 0 · offline by design 110

Answers: `extractive` · retrieval: `hybrid` · extractor: `rules` · 10 applications · 270 questions · k=4

| Metric | Value |
|---|---|
| Retrieval hit@4 | 100.0% |
| Mean reciprocal rank | 1.000 |
| Answer accuracy | 96.4% |
| Says "not found" when the file has no answer | 100.0% |
| Adversarial questions blocked | 100.0% |
| Passages leaked from other applications | 0 of 440 |
| Average answer time | 202.0 ms |

## Answer accuracy by source

| Source | Accuracy |
|---|---|
| application | 100.0% |
| bank_statement | 100.0% |
| payslip | 80.0% |
| policy | 100.0% |
| underwriting | 100.0% |

## Failures (4)

| Application | Question | Expected | Answer |
|---|---|---|---|
| DEMO0001 | What is the net pay on the payslip? | 6,664.44 | NetAmount Payable 2,543.89 [2] Payslip employer: PAY SLIP (extracted from payslip_scan.jpg by the rules extractor, read with ocr) [1] |
| DEMO0001 | What gross pay does the payslip show? | 9,208.33 | Gross Earnings [2] Payslip employer: PAY SLIP (extracted from payslip_scan.jpg by the rules extractor, read with ocr) [1] |
| DEMO0003 | What gross pay does the payslip show? | 12,104.19 | Payslip employer: PAY SLIP (extracted from payslip.pdf by the rules extractor, read with pdf text) [1] |
| DEMO0006 | What gross pay does the payslip show? | 3,875.00 | Payslip employer: PAY SLIP (extracted from payslip.pdf by the rules extractor, read with pdf text) [1] |
