# Level 5, re-checked after fixing three checker bugs

Same saved answers as [answers.md](answers.md), no new calls. Fixed in check(): a longer name ("Quill Routes v2") was also read as its prefix ("Quill Routes"); a duplicate's twin was read as a different CI; a count in words ("Four") wasn't accepted. Warning mentions now count only answers that had a warning.

| Set | Questions | Faithful (original check) | Faithful (fixed check) | Warnings mentioned |
|---|---:|---:|---:|---:|
| exam | 40 | 31 | 35 | 3 of 4 |
| set1 | 10 | 7 | 9 | 0 of 0 |
| set2 | 10 | 8 | 10 | 1 of 1 |
| set3 | 10 | 9 | 10 | 0 of 0 |
| **All** | 70 | 55 | 64 | |

Still failing:

- exam E09: leaves out 12 of 12 answer CIs
- exam E20: leaves out 21 of 21 answer CIs
- exam E23: names a CI not in the evidence: Quill Routes
- exam M05: leaves out 5 of 5 answer CIs
- exam M06: Haiku stopped early: max_tokens
- set1 H05: leaves out 4 of 6 answer CIs
