# Graph search

Read with care:
- The answer key was computed from this same graph, so once the CI and the question are read
  correctly, the walk is right by construction. This measures linking and parsing.
- The linking and parsing rules were written with all 40 questions in view. Not a blind test.
- M03 is exactly right for the wrong reason: it linked to the wrong CI, which happens to affect
  the same one service. Counting only sound answers, "rules" scores 38 of 40.
- "Exactly right" means the right CIs, no extras, and the right value. E16 (answer: nothing)
  counts there but has no recall score.

| Group | Questions | Vector recall@n | Graph recall@n | Graph exactly right | ...with true intent |
|---|---:|---:|---:|---:|---:|
| All | 40 | 0.39 | 0.97 | 39 | 40 |
| Lookup | 10 | 0.90 | 1.00 | 10 | 10 |
| Impact | 11 | 0.05 | 0.90 | 10 | 11 |
| Root cause | 10 | 0.15 | 1.00 | 10 | 10 |
| Counting | 9 | 0.46 | 1.00 | 9 | 9 |
| Clean wording | 30 | 0.43 | 1.00 | 30 | 30 |
| Messy wording | 10 | 0.25 | 0.90 | 9 | 10 |
