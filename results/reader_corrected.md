# Haiku reads the question (#32)

Model requested claude-haiku-5-5, served claude-haiku-5-5; anthropic SDK 2.4.0. 180 calls, $0.0643 spent (cap $1.00).

Read with care: the reader's instructions were written with the exam and these held-out questions in view, so this is not a blind test. A fresh held-out set is.

**Corrected answer key.** Re-graded from the saved readings, no new API calls. Answer-key corrections after domain review by Mayank, made after scoring: H08 ("Assign a defect" goes to the support group, not the owner group (Mayank). The slot was generated as "Which group owns Quill Fuel?", but his wording asks who takes the defect.) Original scores: results/reader.md.

| Questions | Reader | Exactly right | Sound | Graph recall@n | Read right | Linked right |
|---|---|---:|---:|---:|---:|---:|
| Exam (40) | keyword_rules | 39 | 38 | 0.97 | 39 | 30/31 |
| Exam (40) | all_250 | 38 | 38 | 0.95 | 37 | 30/31 |
| Exam (40) | vector_top10 | 38 | 38 | 0.95 | 37 | 30/31 |
| Exam (40) | hybrid_top10 | 36 | 36 | 0.90 | 36 | 29/31 |
| Held-out as written (10) | keyword_rules | 0 | 0 | 0.00 | 1 | 3/8 |
| Held-out as written (10) | all_250 | 5 | 5 | 0.67 | 6 | 7/8 |
| Held-out as written (10) | vector_top10 | 3 | 3 | 0.47 | 4 | 6/8 |
| Held-out as written (10) | hybrid_top10 | 3 | 3 | 0.47 | 5 | 5/8 |
| Held-out clarified (10) | keyword_rules | 2 | 1 | 0.29 | 3 | 4/8 |
| Held-out clarified (10) | all_250 | 9 | 9 | 0.90 | 9 | 8/8 |
| Held-out clarified (10) | vector_top10 | 8 | 8 | 0.80 | 10 | 6/8 |
| Held-out clarified (10) | hybrid_top10 | 8 | 7 | 0.80 | 10 | 5/8 |
