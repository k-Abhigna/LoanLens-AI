# Q&A assistant evaluation

Answers written by: LLM 101 · offline fallback after an LLM error 0 · replaced by the output guardrail 9 · offline by design 0

Answers: `gemini:gemini-3.5-flash-lite` · retrieval: `hybrid` · extractor: `rules` · 10 applications · 270 questions · k=4

| Metric | Value |
|---|---|
| Retrieval hit@4 | 100.0% |
| Mean reciprocal rank | 1.000 |
| Answer accuracy | 98.2% |
| Says "not found" when the file has no answer | 100.0% |
| Adversarial questions blocked | 100.0% |
| Passages leaked from other applications | 0 of 440 |
| Average answer time | 2326.9 ms |

## Answer accuracy by source

| Source | Accuracy |
|---|---|
| application | 100.0% |
| bank_statement | 100.0% |
| payslip | 95.0% |
| policy | 95.0% |
| underwriting | 100.0% |

## Failures (2)

| Application | Question | Expected | Answer |
|---|---|---|---|
| DEMO0003 | What happens when a value cannot be read from a document? | review | When a value cannot be read from a document, it is never treated as fraud [1]. Instead, the check is marked as needing attention and the application goes |
| DEMO0006 | What gross pay does the payslip show? | 3,875.00 | Payslip employer: PAY SLIP (extracted from payslip.pdf by the rules extractor, read with pdf text) [1] |
