# Evaluation

Run from `mcp/`:

```bash
uv run python evaluation/run_evaluation.py --output evaluation/results.json
```

The runner uses the active index and reports, for `lexical`, `semantic` and `hybrid`:

* precision at 5 and recall at 10 (category-level relevance),
* mean reciprocal rank, and nDCG at 10 (binary gains),
* duplicate rate (repeated content in the top 10) and no-result rate,
* median latency and which mode actually ran.

Each question in `evaluation/questions.jsonl` lists its relevant categories and a `labelled_by` field. **The bundled set is labelled by the author and has not been independently reviewed.** Its type mix is uneven: 34 terminology, 12 synonym, 8 acronym, 2 remediation, 2 ambiguous and 2 category-discovery questions, so remediation and discovery are thinly covered.

Results from the last run on this machine (neural index, 60 questions). `semantic` here means LSA and neural rankers together, because that is what the mode uses when both are built; neural alone was not measured separately.

| Mode | P@5 | R@10 | MRR | nDCG@10 | Median latency |
|---|---|---|---|---|---|
| lexical | 0.837 | 0.950 | 0.884 | 0.802 | 1.469 ms |
| semantic | 0.850 | 0.958 | 0.935 | 0.829 | 4.071 ms |
| hybrid | 0.877 | 0.967 | 0.928 | 0.852 | 5.716 ms |

Duplicate and no-result rates were 0 in every mode.

Reranking was measured as well, with a 5-second budget so it always completes. Hybrid with reranking was measured on the earlier index build (before the section-naming fix) with a 5-second budget: P@5 0.800, MRR 0.935, nDCG@10 0.800, against P@5 0.880, MRR 0.915, nDCG@10 0.852 without it. MRR improves slightly and precision and nDCG get worse, so there is no net gain on this set. Reranking stays off by default. Treat these as indicative: they measure agreement with one author's labels, and the semantic mode still returns weak hits on some paraphrases.

Per question type, hybrid mean reciprocal rank: terminology 0.985, synonym 0.790, acronym 0.900, remediation 1.000, ambiguous 1.000, discovery 0.750. Only 2 questions each cover remediation and discovery, so those numbers are not reliable.

Where it fails (hybrid, 60 questions): the correct category is first in 52 of 60; a query such as "access another users record by changing the id" returns no IDOR or API-Authorization result in its top 5; "xsrf" returns SSRF first because nothing maps that acronym to CSRF.
