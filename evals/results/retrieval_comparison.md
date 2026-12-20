# Retrieval comparison: keyword vs embeddings vs hybrid

Same questions, same 40 applications, offline extractive answers (no LLM), k=4. With
receipts, every application also has a loan repayment receipt and 4 more questions about it,
so the file holds two similar loan documents.

| Question set | Retrieval | Hit@4 | MRR | Answer accuracy | Receipt questions | Leaked passages |
|---|---|---|---|---|---|---|
| Original set (1,080 questions) | Keyword (TF-IDF) | 100.0% | 0.989 | 96.1% | — | 0 |
| Original set (1,080 questions) | Embeddings (bge-small) | 100.0% | 0.955 | 96.1% | — | 0 |
| Original set (1,080 questions) | **Hybrid** (rank fusion) | 100.0% | 1.000 | 95.5% | — | 0 |
| With loan receipts (1,400 questions) | Keyword (TF-IDF) | 100.0% | 0.969 | 88.8% | 90.0% | 0 |
| With loan receipts (1,400 questions) | Embeddings (bge-small) | 100.0% | 0.967 | 97.2% | 100.0% | 0 |
| With loan receipts (1,400 questions) | **Hybrid** (rank fusion) | 100.0% | 1.000 | 96.7% | 100.0% | 0 |

**Finding.** On the original set all three are close. Once a second, similar loan document is
in the file, keyword search loses ground (answer accuracy 88.8%, receipt questions 90%), while
embeddings and hybrid stay near 97% with every receipt question right. Hybrid ranks the right
passage first on both sets (MRR 1.000), so it is the default; it falls back to keyword search
when the embedding model can't be loaded.

Reproduce: `python evals/run_rag_eval.py --retrieval {tfidf|dense|hybrid} [--with-receipts]`.
