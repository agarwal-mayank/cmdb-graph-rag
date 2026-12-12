# Vector baseline

Embedder: `nomic-embed-text_0a109f422b47` (local Ollama). Exam: 40 frozen questions. E16 has an empty answer, so it's reported, not scored.

| Group | Questions | Scored | recall@10 | recall@n | MRR (lookups) |
|---|---|---|---|---|---|
| All | 40 | 39 | 0.56 | 0.39 | 0.95 |
| Lookup | 10 | 10 | 1.00 | 0.90 | 0.95 |
| Impact (downstream) | 11 | 10 | 0.30 | 0.05 | n/a |
| Root cause (upstream) | 10 | 10 | 0.38 | 0.15 | n/a |
| Counting | 9 | 9 | 0.53 | 0.46 | n/a |
| Clean wording | 30 | 29 | 0.57 | 0.43 | 1.00 |
| Messy wording | 10 | 10 | 0.51 | 0.25 | 0.75 |
