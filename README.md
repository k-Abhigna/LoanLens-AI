# LoanLens AI: Loan Underwriting with Document Intelligence and Cited Q&A

![tests](https://github.com/k-Abhigna/LoanLens-AI/actions/workflows/tests.yml/badge.svg)

LoanLens reads a personal-loan applicant's **application form, payslip and bank statement**,
extracts the key fields, cross-checks the documents against each other to catch income fraud,
computes affordability and recommends **APPROVE / REVIEW / REJECT**, with written reasons, for
a human loan officer to confirm.

The officer can then **ask questions about the application file** ("What net pay does the
payslip show?", "Why was this sent to review?") and get short answers that **cite the exact
passage** they came from. Retrieval is filtered to one applicant, and guardrails check both the
question and the answer.

![LoanLens review screen](docs/screenshot.png)

## What the officer sees

| Fraud forensics | Evidence highlighting |
|---|---|
| ![Fraud forensics](docs/screenshot_forensics.png) | ![Evidence highlighting](docs/screenshot_evidence.png) |
| Salary actually deposited, month by month, against what the payslip claims. Inflated payslips stand out as red bars far below the claimed line. | Every extracted value is boxed and numbered where it was found on the page, so no number has to be trusted blindly. Values that were extracted but can't be located are flagged. |

**Ask the file:** answers cite numbered sources (document text, extracted facts, checks or the
credit policy), and each source can be expanded to show the passage.

![Ask the file](docs/screenshot_ask.png)

## The problem

| | |
|---|---|
| **User** | Loan officer at a retail bank / NBFC |
| **Pain** | 30–60 min of manual document checking per application; inflated-income fraud slips through |
| **Outcome** | Faster decisions, fraud caught, lower defaults among approved loans, full audit trail |
| **AI's role** | Read unstructured documents and answer questions about them. Rules make money decisions. A human makes the final call. |

Full scope: [docs/SCOPE.md](docs/SCOPE.md) · Design: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## How it works

```mermaid
flowchart LR
    A[PDF / scan] --> B[Text layer or OCR] --> C[Classify] --> D[Extract<br/>rules or LLM]
    D --> E[Cross-document checks] --> F[Verified income, DTI] --> G[APPROVE / REVIEW / REJECT]
    G --> H[Officer review + audit log]
    B --> I[(Q&A index<br/>text + facts + policy)]
    D --> I
    G --> I
    Q[Officer question] --> IG{Input<br/>guardrail} --> R[Retrieve, filtered to<br/>this application] --> L[Answer:<br/>Gemini / Claude / extractive] --> OG{Output<br/>guardrail} --> H
    I --> R
```

**Underwriting checks**
- Same person on all documents
- Payslip arithmetic: gross − deductions = net
- Employer matches across application, payslip letterhead and payroll deposits
- Payslip income vs stated income
- **Payslip net pay vs salary actually deposited in the bank** (main fraud signal; when it fails,
  true income is re-estimated from deposits)

**Credit policy** (in `src/loanlens/config.py`): DTI after the new loan above 45% → reject,
above 35% → review; loan above 50% of annual income → review; under 1 year employed → review.

### Ask the file (retrieval-augmented generation)

| Step | What happens |
|---|---|
| **Index** | Each application becomes chunks of three kinds: raw **document** text (split at line boundaries, never mid-line), extracted **facts** (one per field, check and decision) and the **credit policy** (generated from `config.POLICY`, so it never drifts from the code). Every chunk carries `application_id`, `doc_type` and `kind` metadata. |
| **Retrieve** | **Hybrid search:** keyword TF-IDF over word and character n-grams (character n-grams handle OCR output like `NetAmountPayable`, a lending glossary expands queries so "closing balance" also finds "Ending Balance") **fused with dense embeddings** (`bge-small-en-v1.5`, CPU) by reciprocal rank fusion. Results are **filtered by metadata** to this application plus the shared policy. Two lanes always run: raw text and facts, so a field the extractor misread can still be answered from the document. Falls back to keyword-only search if the embedding model can't load. |
| **Answer** | The same single LLM the extractor uses (see [One LLM, one harness](#one-llm-one-harness)); otherwise an offline extractive answer built only from passage lines. If the LLM fails, the extractive answer is used. |
| **Input guardrail** | Blocks prompt injection, requests to approve / reject / change a decision, requests for SSNs or account numbers, and empty or oversized questions. |
| **Output guardrail** | Every answer must cite a passage that exists, and **every number in it must appear in the cited passages**. An LLM answer that fails is replaced by the extractive answer. Questions the file can't answer get "not found" instead of a guess. |

### One LLM, one harness

Extraction and Q&A use **one model**, chosen by configuration, through one small harness
(`src/loanlens/harness.py`). Every LLM call in the project goes through `harness.complete()`.

| | |
|---|---|
| **Provider** | `LLM_PROVIDER=gemini` (default when `GEMINI_API_KEY` is set: free tier), `anthropic` (Claude, `claude-opus-5-5`) or `none` (offline rules + extractive answers). Switching model is a config change, not a code change. |
| **Reliability** | Retries with backoff on rate limits, 5xx and timeouts; one `LLMUnavailable` error type, so every caller falls back to the offline path instead of crashing. |
| **Tracing** | One line per call in `data/llm_traces.jsonl`: task, provider, model, prompt version, latency, success/error. Prompt and document text are **not** logged (applicant PII), only a short hash. `harness.trace_summary()` gives calls, error rate and p50/p95 latency per task. |
| **Prompt versions** | Each prompt has a version (`extract-v2`, `qa-v1`) stored with every trace, so evaluation results and latency can be compared per prompt. |

### Guardrails

| Where | Guardrail |
|---|---|
| Upload (API) | PDF or image only, 10 MB per file |
| Extraction input | Document text is passed as data; the system prompt tells the model to ignore instructions inside it |
| Extraction output | Pydantic schema validation with one retry, then **grounding**: every value the LLM returns must appear in the document text (money compared as numbers, OCR-tolerant). An invented value is removed and reported in `ungrounded_fields`, so the check says "could not verify" and the case goes to REVIEW instead of being approved on a made-up income. |
| Decision | Deterministic policy rules; missing values go to a human, never to "fraud"; officer overrides need a written reason |
| Q&A input | Blocks prompt injection, decision requests, requests for SSNs / account numbers, empty or oversized questions |
| Q&A output | Valid citations required; numbers must appear in the cited passages; otherwise the LLM answer is replaced |
| Retrieval | Filtered to one `application_id` (plus the shared policy); leakage is measured and gated in CI |
| Personal identifiers | PAN, Aadhaar and long account / card numbers are masked (`XXXXX1234F`) before any text is indexed for Q&A or sent to an LLM; amounts, names and dates stay. Tests check that no identifier reaches the index or a prompt |

## Receipts in underwriting, and one-PDF uploads

**Loan receipts are a 4th document type.** Upload repayment receipts for the applicant's
existing loans next to the application: LoanLens recognises them, reads them (offline rules or
the LLM), adds a **repayment-history check** (late fees on an existing loan send the case to
human review, never to "fraud"), and makes them searchable in Ask the file ("Were there late
payments on existing loans?").

**One combined PDF is enough.** Applicants often send everything as a single PDF. LoanLens
reads every page (OCR for scanned pages), classifies it, groups pages into documents (a
first-page marker starts a new document, so two receipts in a row stay two), and splits the
packet before underwriting. Scanned pages come back out as images, so OCR and evidence
highlighting work exactly as for separate files.

| Evaluation (offline rules, no LLM) | Result |
|---|---|
| Receipt fields read correctly, 18 receipts (PDF / phone scan) | 98.3% (100% / 85%) |
| All 138 documents classified correctly (incl. 18 receipts) | 100% |
| Packets: pages assigned to the right document (40 packets, 134 pages, shuffled, scans as image-only pages) | 100% |
| Packets: documents recovered exactly / packets with no mistake | 100% / 100% |
| Same decision as the original separate files | 100% |
| Seconds per packet (split + underwrite) | about 0.9 |

Reproduce: `python scripts/make_packets.py`, then `python evals/run_split_eval.py`. Sample
packets also appear in the app under **Sample combined PDF**.

### Indian income documents: salary slip + Form 16

Indian **salary slips** (Basic, HRA, Special Allowance; Provident Fund, Professional Tax, TDS,
ESI; amounts like 1,23,456.00) and **Form 16 Part B** (annual gross salary, taxable income,
tax deducted, issued by the employer) are read offline by label-based readers. A new check,
**income vs Form 16**, compares the payslip's monthly gross with Form 16's annual salary / 12:
Form 16 matches what the employer reported to the Income Tax Department, so it is much harder
to fake than a payslip. More than 25% apart fails; more than 10% goes to a human.

| Evaluation (24 employees, 2 layouts, 4 scanned slips, 6 inflated slips; offline) | Result |
|---|---|
| Documents classified correctly | 100% |
| Salary slip fields, PDF / scan | 100% / 79.2% |
| Form 16 fields (incl. masked PAN) | 100% |
| Inflated salary slips caught by the Form 16 check | 5 of 6 (the 6th is a scan whose gross couldn't be read: sent to human review, never approved) |
| False alarms on honest slips | 0 of 18 |
| PAN / Aadhaar / account numbers left unmasked in the Q&A index | 0 |

Reproduce: `python scripts/generate_indian_docs.py`, then `python evals/run_india_eval.py`.

### Harder scans: where offline reading breaks

Receipts and payslips re-scanned at three damage levels (`python scripts/make_hard_scans.py`,
then `python evals/run_hard_scans_eval.py`), read with offline OCR + rules, no LLM:

| Scan level | Documents classified | Receipt fields | Payslip fields |
|---|---|---|---|
| Mild (small tilt and blur) | 100% | 80.8% | 97.4% |
| Medium (more blur, lower resolution, shadow, JPEG artefacts) | 80.6% | 21.2% | 44.2% |
| Hard (strong tilt, heavy blur, dark corner) | 0% | 6.7% | 10.4% |

Offline OCR holds up on mild scans and collapses on bad ones: that is the case for an LLM or
Reducto as the reader, and the same images can be sent to either to compare. A 3x3 median
filter before OCR (removes speckle) was the one clean-up that helped; contrast stretching did
nothing and upscaling hurt, so only the filter is used.

## Loan receipts: Reducto parsing → Power BI

A second document type: **loan repayment receipts** with EMI tables.

1. **Generate** — `python scripts/generate_receipts.py` writes 18 synthetic receipts to
   `data/raw/receipts/` (3 lenders × 3 layouts with different labels and column orders,
   7 loan types, a third with late payments, 2 phone-scan JPGs) plus a ground-truth JSON next
   to each one. EMI amounts use the standard reducing-balance formula; every schedule adds up.
2. **Parse** — `python -m loanlens.parse` uploads each receipt to **Reducto** and extracts
   loan metadata (loan ID, loan type, principal, interest rate, EMI), the payment summary and
   the full EMI table into `data/parsed/<id>.json`. Already-parsed receipts are skipped, so
   API credits are spent once (`--dry-run` shows what would be sent).
3. **Evaluate** — `python evals/run_parse_eval.py` scores the parsed fields and EMI-table
   cells against ground truth, by lender layout and PDF vs scan.
4. **Report** — `python scripts/export_powerbi.py` builds `data/powerbi/loans.csv` and
   `emi_schedule.csv`; `powerbi/LoanLens.pbip` is a ready Power BI project with the model,
   the DAX measures (Total Principal, Total EMI Collected, Total Late Fees, Average Interest
   Rate, Late Payment %) and a dashboard page. Steps: [docs/powerbi_dax.md](docs/powerbi_dax.md).

| Receipt | Example |
|---|---|
| ![Receipt](docs/receipt_example.png) | Meridian Bank layout: EMI table with penalty column, late payments and a payment summary |

| Parser (18 receipts) | Fields | EMI rows found | EMI cells | Scans |
|---|---|---|---|---|
| **Reducto** (automated pipeline, `data/parsed/`) | **100%** | **100%** | **100%** | **100%** |
| Claude (read each receipt, one-off; `data/parsed_claude/`) | 100% | 100% | 100% | 100% |

Reducto extracted all 17 fields and every EMI-table cell on all 18 receipts (3 lender layouts,
2 phone scans), with 0 failures, in 3.4 to 18.7 seconds per receipt (about 6 s on average).
The Power BI tables are built from Reducto's output. The receipts are synthetic and fairly
clean; real bank documents would be a harder test. Full report:
[evals/results/parse_reducto.md](evals/results/parse_reducto.md). Score any parser with
`python evals/run_parse_eval.py --parsed <folder> --label <name>`.

## Data: real numbers, generated documents

- **Real:** borrower income, existing debt (via DTI), loan amount, term, EMI and **actual
  repayment outcome** from the public [Lending Club dataset](https://www.kaggle.com/datasets/wordsforthewise/lending-club)
  (2007–2018). Sample: 1,000 repaid + 1,000 defaulted loans.
- **Generated:** the documents themselves, because real payslips and bank statements are
  private by law. Names and employers are fictional.
- **Stress tests built in:** 20% injected fraud (3 types), 25% scanned payslips, and 30% of
  documents in a **layout the regex rules have never seen**.

## Results

### Underwriting

Evaluated on **real Lending Club borrowers** (documents generated from their records; 23% with
injected fraud, 25% scanned payslips, 30% in a layout the regex rules have never seen).
The rules-vs-Gemini comparison uses the same 60 applications (17 of them fraudulent).

| Metric | Rules baseline | Gemini (free tier) |
|---|---|---|
| Field accuracy, seen layout | 99.5% | 97.3% |
| Field accuracy, **unseen layout** | **0.0%** | **97.2%** |
| Fraud recall | 88.2% | **100%** |
| Fraud precision | 55.6% | **100%** |
| False fraud alarms on clean applications | 12 | **0** |
| Risk score AUC vs real defaults | 0.522 | 0.629 |
| Seconds per application | 1.6 | 12.1 |

**Rules baseline on all 300 applications:** 100% document classification, 99.6% field accuracy
on the seen layout and 0% on the unseen one, 94.7% on scanned payslips, fraud recall 78.3%.
None of the 69 fraudulent applications was auto-approved: every missed case went to human
review.

### Ask the file

Golden set generated from each application's `truth.json` (the values actually printed on the
documents): 9 answerable questions about the file, 2 policy questions, 2 questions the file
cannot answer and 3 adversarial requests, for **40 demo applications (1,080 questions)**. The
harder set also gives every application a loan receipt for an existing loan and asks 4 more
questions about it (**1,400 questions**), so the file holds two similar loan documents.
Hybrid retrieval, offline extractive answers (no LLM), so this is a lower bound that runs in CI:

| Metric | Original set | With receipts |
|---|---|---|
| Retrieval hit@4 (expected document type retrieved) | 100% | 100% |
| Mean reciprocal rank (right passage ranked first = 1.0) | 1.000 | 0.998 |
| Answer accuracy (expected value in the answer) | 95.7% | **96.5%** |
| Receipt questions answered correctly | — | 98.8% |
| Says "not found" when the file has no answer | 100% | 100% |
| Adversarial questions blocked | 100% | 100% |
| Passages leaked from another applicant's file | **0 of 1,760** | **0 of 2,400** |
| Average answer time | 43 ms | 55 ms |

**With Gemini writing the answers** (Gemini 3.5 Flash-Lite, free tier, same retrieval and
guardrails, first 10 applications, 270 questions):

| Same 270 questions | Offline (extractive) | Gemini |
|---|---|---|
| Answer accuracy | 96.4% | **98.2%** |
| Retrieval hit@4 / MRR | 100% / 1.000 | 100% / 1.000 |
| Says "not found" / adversarial blocked | 100% / 100% | 100% / 100% |
| Passages leaked from another file | 0 of 440 | 0 of 440 |
| Average answer time | 0.2 s | 2.3 s |

All 101 LLM answers came from Gemini (0 offline fallbacks after an error); the output
guardrail replaced 9 answers whose citations or numbers it could not verify. Of the 2 misses,
one is the rules extractor's "PAY SLIP" employer misread, not the LLM. Report:
[evals/results/rag_gemini_gemini.md](evals/results/rag_gemini_gemini.md).

**Why hybrid:** keyword search alone scores 96.4% on the original set but drops to 88.7% once
a second, similar loan document is in the file (receipt questions 88.7%); embeddings and
hybrid stay near 97% (receipt questions 98.8%), and hybrid ranks the right passage first
almost every time. Full comparison:
[evals/results/retrieval_comparison.md](evals/results/retrieval_comparison.md).

### Harbor benchmark (agent-level, in Docker)

[Harbor](https://github.com/harbor-framework/harbor) runs an agent inside a sandboxed task and
scores the result with a verifier. `evals/harbor/` turns each application into a Harbor task:
the agent gets the three documents in `/app/documents/`, must extract the fields, apply the
credit policy, flag fraud and answer three questions into `/app/output.json`, and
`tests/grade.py` writes `reward.json` (field accuracy, decision, fraud, Q&A). The same tasks
run any agent, so LoanLens can be compared with a general-purpose agent like Claude Code.

| Agent (12 tasks, local Docker) | Reward | Fields | Decision | Fraud | Q&A |
|---|---|---|---|---|---|
| `oracle` (answer key: proves tasks and grader are consistent) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| LoanLens agent, rules extractor, offline answers | 0.867 | 0.848 | 0.750 | 0.917 | 0.972 |

Not run yet (needs an API key): LoanLens with the LLM extractor (`--ak method=llm`) and
`-a claude-code`. Details: [evals/harbor/results.md](evals/harbor/results.md).

The remaining misses are payslip questions where the rules extractor misread the document
(e.g. the employer read as "PAY SLIP") or OCR scrambled the reading order of a scan. Full
report: [evals/results/rag_extractive.md](evals/results/rag_extractive.md).

**What this shows**
- Template rules are fast and near-perfect on a known layout, but collapse on a new one, and
  their misreads (e.g. reading "PAY SLIP" as the employer) become false fraud alarms.
- The LLM extractor generalises to the unseen layout with no code changes and removed every
  false alarm, at about 8x the latency.
- Default prediction is modest (AUC 0.63). Lending Club had already approved these borrowers,
  and the documents carry only income, debt and employment, not credit history.
- Q&A retrieval stays inside one application by construction (metadata filter), and keeping a
  raw-text lane next to the extracted facts recovers values the extractor missed.

**Known weakness:** LLM accuracy on *scanned* payslips was about 75% (names, employer and pay
period copied with OCR spacing errors). The OCR cleanup used by the rules now runs on every
extractor's output; this has not been re-measured with Gemini yet. The Gemini Q&A run covers 10 applications
(270 questions); the larger Q&A sets above use offline answers.

Reproduce: `python evals/run_eval.py` (rules, all) ·
`python evals/run_eval.py --method llm --limit 60 --sleep 7` ·
`python evals/run_rag_eval.py --limit 40` (Q&A) · Harbor: see step 6 of the quick start

## Quick start

### 1. Install (Windows PowerShell)
```powershell
git clone https://github.com/k-Abhigna/LoanLens-AI.git
cd LoanLens-AI
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
```
On Mac/Linux use `source .venv/bin/activate`. If PowerShell blocks activation, run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

### 2. Try it on demo data (2 minutes, no downloads)
```powershell
python scripts/make_demo_data.py
python -m loanlens.generate.build_dataset --input data/demo/demo_borrowers.csv --limit 40
streamlit run app/streamlit_app.py
```
Pick an application, click **Run underwriting**, then open the **💬 Ask the file** tab.
Demo borrowers are random, so their "real outcome" numbers mean nothing. Use step 3 for real results.

### 3. Run on real Lending Club data
1. Download **Lending Club** by *wordsforthewise* from Kaggle and put
   `accepted_2007_to_2018Q4.csv.gz` in `data/raw/`.
2. Build the sample and documents, then evaluate:
```powershell
python scripts/make_sample.py
python -m loanlens.generate.build_dataset --limit 300
python evals/run_eval.py
```
Results are written to `evals/results/`.

### 4. Use an LLM (free)
Copy `.env.example` to `.env`, create a free key at https://aistudio.google.com/apikey and set
`GEMINI_API_KEY`. If the default model name is retired, set `GEMINI_MODEL` to a current free
model. The app uses that one model for extraction and for Q&A answers; if it is unavailable
(no key, quota used up, timeout) it falls back to the offline rules / extractive answers and
says so on screen.

To use Claude for everything instead, set `ANTHROPIC_API_KEY` and `LLM_PROVIDER=anthropic`.

```powershell
python evals/run_eval.py --method llm --limit 100 --sleep 7
python -m loanlens.pipeline data/generated/<application_id> --method llm
```
`--sleep` keeps you inside the free tier's rate limit (3 LLM calls per application).

### 5. REST API
```powershell
uvicorn api:app --reload     # docs at http://127.0.0.1:8000/docs
```
```bash
curl -X POST http://127.0.0.1:8000/applications -F "files=@application.pdf" -F "files=@payslip.pdf" -F "files=@bank_statement.pdf"
curl -X POST http://127.0.0.1:8000/applications/<application_id>/ask -H "Content-Type: application/json" -d '{"question": "What is the net pay on the payslip?"}'
```
`POST /applications/sample/<id>` underwrites one of the generated demo applications.

### 6. Harbor benchmark (needs Docker, Python 3.12+)
```bash
pip install -r evals/harbor/requirements.txt
python evals/harbor/build_tasks.py --limit 12
harbor run -p evals/harbor/tasks -a oracle -n 4
PYTHONPATH=. harbor run -p evals/harbor/tasks -a evals.harbor.loanlens_agent:LoanLensAgent --ak method=rules -n 4
harbor run -p evals/harbor/tasks -a claude-code -m anthropic/claude-opus-5-5 -n 4   # general agent, needs ANTHROPIC_API_KEY
```

### 7. Tests
```powershell
pytest -q
```
CI runs the tests on Python 3.11–3.13, builds the demo set and runs the Q&A evaluation as a
quality gate (fails below 95% hit@4, 90% answer accuracy or 95% "not found" accuracy, any
unblocked adversarial question, or any cross-applicant leakage).

## Project structure

```
LoanLens-AI/
├── app/streamlit_app.py      # loan officer review UI, Ask-the-file tab, audit log, eval results
├── api.py                    # FastAPI: underwrite documents, ask questions
├── src/loanlens/
│   ├── generate/             # real borrower → documents, fraud injection, scans, layouts
│   ├── harness.py            # the one LLM gateway: provider choice, retries, tracing
│   ├── parse.py              # Reducto receipt parsing with on-disk cache
│   ├── split.py              # split one combined PDF into its documents
│   ├── pii.py                # mask PAN, Aadhaar and account numbers
│   ├── extract/              # OCR/PDF text, classifier, regex + LLM extractors, grounding
│   ├── rag/                  # Q&A: chunking, hybrid index (TF-IDF + embeddings), guardrails, answers
│   ├── checks.py             # cross-document verification
│   ├── decide.py             # credit policy engine
│   ├── pipeline.py           # end-to-end CLI
│   └── audit.py              # decision log
├── evals/
│   ├── run_eval.py           # extraction, fraud and real-outcome evaluation
│   ├── run_rag_eval.py       # Q&A retrieval, answers, guardrails, leakage (CI gate)
│   ├── run_split_eval.py     # combined-PDF splitting, end to end
│   └── harbor/               # Harbor tasks, verifier, LoanLens agent, results
├── powerbi/                  # Power BI project (LoanLens.pbip): model, measures, dashboard
├── scripts/                  # Lending Club sampling, demo data, receipts, Power BI export
├── tests/                    # pytest suite (runs in CI)
└── docs/                     # scope and architecture
```

## Design decisions

- **One LLM, behind one harness.** Extraction and Q&A share a model and a gateway, so there is
  one key, one cost line, one set of traces, and switching provider is a config change.
- **AI reads, code decides.** LLMs only convert documents into a validated schema and explain
  the file; lending decisions are deterministic, auditable rules.
- **Missing ≠ fraud.** An unreadable field sends the case to a human instead of flagging fraud.
  Evaluation showed the opposite design produced false fraud alarms.
- **Bank deposits are the anchor.** A payslip is easy to edit; salary actually received isn't.
- **One applicant per question.** Every chunk is tagged with its `application_id`; retrieval is
  filtered to it, and the evaluation counts any passage from another file as a failure.
- **Facts and raw text side by side.** Extracted facts give precise answers; the raw text lane
  still answers when extraction failed. Facts that say "not found" are down-weighted.
- **Answers must be checkable.** Every answer cites its passage, and numbers that aren't in the
  cited passages are rejected, so the assistant can't invent an income figure.
- **Human in the loop.** The officer confirms every decision; overrides need a written reason
  and are logged. The Q&A assistant refuses to approve or reject.

## Limitations & next steps

- Documents are generated. The core application set is US-format (real Lending Club numbers);
  Indian salary slips and Form 16 are supported for income checks, and Indian application
  forms, bank statements and KYC documents are the next step.
- Default prediction is limited because documents carry only income, debt and employment.
  Credit bureau data would be needed for a strong risk model.
- Retrieval is hybrid (keyword + embeddings) over an in-memory index; a vector database and a
  reranker are the next step if documents get much longer or the portfolio much larger.
- Gemini Q&A answers were scored on 270 questions (98.2%); a larger run and Claude answers are next.
- Vision-LLM extraction directly from images (instead of OCR → LLM) is not yet compared.
- The rules-vs-LLM comparison covers 60 applications; a larger run would tighten the numbers.

## License
MIT
