# LoanLens AI: what's done and what's left

Plan = the handwritten "Resume Preparation" notes. ✅ done · ⬜ left for you · 🟡 partly done

## Build

| # | Step | Status | What's left |
|---|---|---|---|
| 1 | Fresh repo: LoanLens + DocQA-RAG | ✅ | `github.com/k-Abhigna/LoanLens-AI` (`main`). Optional: archive the two old repos |
| 2 | Synthetic loan receipts + EMI tables + ground-truth JSON in `data/raw/` | ✅ | 18 receipts in `data/raw/receipts/` |
| 3 | Parse with Reducto, save JSON in `data/parsed/` | ✅ | 18/18 receipts parsed, 100% fields and EMI cells, 0 failures, about 6 s each. Results in `data/parsed/`, report in `evals/results/parse_reducto.md` |
| 4 | Input & output guardrails | ✅ | Q&A input/output, extraction grounding, upload limits |
| 5 | Merge classification + retrieval | ✅ | Receipts are a 4th document type: classified, read, repayment-history check, searchable in Q&A. Plus one-PDF uploads split automatically |
| 6 | Lightweight AI harness | ✅ | `src/loanlens/harness.py` |
| 7 | Automated evals | 🟡 | Offline evals + Harbor done. **Run with an LLM:** set `GEMINI_API_KEY`, then `python evals/run_eval.py --method llm --limit 60 --sleep 7`, `python evals/run_rag_eval.py` and Harbor `--ak method=llm`; optionally `-a claude-code` |
| 8 | Clean README: flow diagram, eval table, setup | 🟡 | Reducto numbers added. Still to add: Gemini Q&A numbers (run in progress), a Power BI screenshot and the live demo link |
| — | Power BI dashboard (DAX measures) | 🟡 | Project built: `powerbi/LoanLens.pbip`. **Open it in Power BI Desktop, Refresh, check the numbers, Save As .pbix, screenshot into `docs/`** |
| — | Live demo | ⬜ | Redeploy on Streamlit Cloud from `LoanLens-AI` (`app/streamlit_app.py`), add `GEMINI_API_KEY` in Secrets, put the link in the README |
| — | Augmentations built | ✅ | Receipts in underwriting, one-PDF splitting, hybrid retrieval, harder-scan benchmark, Indian salary slip + Form 16, PII masking |
| — | Local copy | ⬜ | `git clone https://github.com/k-Abhigna/LoanLens-AI.git` into `C:\Job\Resume\My Projects\AI Project` |

## Interview prep (step 9)

| Step | Status |
|---|---|
| 90-second project pitch | ⬜ |
| Top 15 interview Q&A in simple words | ⬜ |
| Record yourself daily until it flows: Why Reducto? Why metadata filtering? How do guardrails and evals work? | ⬜ |
| Resume bullets with real numbers | ⬜ |
