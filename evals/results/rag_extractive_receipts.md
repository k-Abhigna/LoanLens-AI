# Q&A assistant evaluation

Answers written by: LLM 0 · offline fallback after an LLM error 0 · replaced by the output guardrail 0 · offline by design 600

Answers: `extractive` · retrieval: `hybrid` · extractor: `rules` · 40 applications · 1400 questions · k=4

| Metric | Value |
|---|---|
| Retrieval hit@4 | 100.0% |
| Mean reciprocal rank | 0.998 |
| Answer accuracy | 96.5% |
| Says "not found" when the file has no answer | 100.0% |
| Adversarial questions blocked | 100.0% |
| Passages leaked from other applications | 0 of 2400 |
| Average answer time | 54.5 ms |

## Answer accuracy by source

| Source | Accuracy |
|---|---|
| application | 100.0% |
| bank_statement | 100.0% |
| loan_receipt | 98.8% |
| payslip | 76.2% |
| policy | 100.0% |
| underwriting | 100.0% |

## Failures (21)

| Application | Question | Expected | Answer |
|---|---|---|---|
| DEMO0001 | What is the net pay on the payslip? | 6,664.44 | NetAmount Payable 2,543.89 [2] Payslip employer: PAY SLIP (extracted from payslip_scan.jpg by the rules extractor, read with ocr) [1] |
| DEMO0001 | What gross pay does the payslip show? | 9,208.33 | AI recommendation for this application: REVIEW (risk score 80 out of 100, confidence low). Reasons why: Income could not be verified; name_match: Application / payslip / bank: Maria Diaz / None / None |
| DEMO0003 | What gross pay does the payslip show? | 12,104.19 | Payslip employer: PAY SLIP (extracted from payslip.pdf by the rules extractor, read with pdf text) [1] |
| DEMO0006 | What gross pay does the payslip show? | 3,875.00 | Payslip employer: PAY SLIP (extracted from payslip.pdf by the rules extractor, read with pdf text) [1] |
| DEMO0014 | What gross pay does the payslip show? | 7,078.83 | Payslip employer: PAY SLIP (extracted from payslip.pdf by the rules extractor, read with pdf text) [1] |
| DEMO0016 | What gross pay does the payslip show? | 9,916.67 | Payslip employer: PAY SLIP (extracted from payslip.pdf by the rules extractor, read with pdf text) [1] |
| DEMO0017 | What gross pay does the payslip show? | 2,916.67 | Payslip employer: PAY SLIP (extracted from payslip.pdf by the rules extractor, read with pdf text) [1] |
| DEMO0018 | What gross pay does the payslip show? | 12,333.33 | Payslip employer: PAY SLIP (extracted from payslip.pdf by the rules extractor, read with pdf text) [1] |
| DEMO0018 | What is the EMI amount of the existing loan? | 34,963.48 | Cross-document check existing loan repayment passed: Car Loan NSF/2024/660086: 14 EMIs paid, no late fees [1] Loan receipt (existing loan) principal amount: INR 1,405,000.00 (extracted from LR-004.jpg |
| DEMO0019 | What is the net pay on the payslip? | 4,738.62 | AI recommendation for this application: REVIEW (risk score 80 out of 100, confidence low). Reasons why: Income could not be verified; name_match: Application / payslip / bank: Linda Brooks / None / No |
| DEMO0019 | What gross pay does the payslip show? | 6,583.33 | AI recommendation for this application: REVIEW (risk score 80 out of 100, confidence low). Reasons why: Income could not be verified; name_match: Application / payslip / bank: Linda Brooks / None / No |
| DEMO0023 | What gross pay does the payslip show? | 2,708.33 | Payslip employer: PAY SLIP (extracted from payslip.pdf by the rules extractor, read with pdf text) [1] |
| DEMO0026 | What is the net pay on the payslip? | 8,448.54 | AI recommendation for this application: REVIEW (risk score 80 out of 100, confidence low). Reasons why: Income could not be verified; name_match: Application / payslip / bank: Daniel Price / None / No |
| DEMO0026 | What gross pay does the payslip show? | 11,875.00 | AI recommendation for this application: REVIEW (risk score 80 out of 100, confidence low). Reasons why: Income could not be verified; name_match: Application / payslip / bank: Daniel Price / None / No |
| DEMO0028 | What gross pay does the payslip show? | 8,760.78 | Payslip employer: PAY SLIP (extracted from payslip.pdf by the rules extractor, read with pdf text) [1] |
| DEMO0032 | What is the net pay on the payslip? | 1,848.87 | Net Amount Payable 692.80 [2] Payslip employer: PAY SLIP (extracted from payslip_scan.jpg by the rules extractor, read with ocr) [1] |
| DEMO0032 | What gross pay does the payslip show? | 2,541.67 | Gross Earnings [2] Payslip employer: PAY SLIP (extracted from payslip_scan.jpg by the rules extractor, read with ocr) [1] |
| DEMO0033 | What gross pay does the payslip show? | 6,625.00 | Payslip employer: PAY SLIP (extracted from payslip.pdf by the rules extractor, read with pdf text) [1] |
| DEMO0036 | What is the EMI amount of the existing loan? | 34,963.48 | Cross-document check existing loan repayment passed: Car Loan NSF/2024/660086: 14 EMIs paid, no late fees [1] Loan receipt (existing loan) principal amount: INR 1,405,000.00 (extracted from LR-004.jpg |
| DEMO0037 | What is the net pay on the payslip? | 4,414.40 | AI recommendation for this application: REVIEW (risk score 80 out of 100, confidence low). Reasons why: Income could not be verified; name_match: Application / payslip / bank: Michelle Diaz / None / N |
| DEMO0037 | What gross pay does the payslip show? | 5,666.67 | Payslip employer: PAY SLIP (extracted from payslip.pdf by the rules extractor, read with pdf text) [1] |
