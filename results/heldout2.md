# Held-out set 2: the blind test for the Haiku reader

Model claude-haiku-5-5; reader sealed 2026-12-26 (sha256 71105fd02a9d), before the wording existed. 20 calls, $0.0129 spent (cap $1.00).

**As written** (Mayank, exactly as written (27 Dec 2026))

| Question | Type | Rules: exactly right | Haiku: exactly right | Haiku: read right | Haiku: right CI | Haiku unsure |
|---|---|---|---|---|---|---|
| H2-01 | impact | no | no | yes | yes | yes |
| H2-02 | impact | no | yes | yes | yes | yes |
| H2-03 | impact | no | yes | yes | yes | no |
| H2-04 | root_cause | no | no | no | no | yes |
| H2-05 | root_cause | no | no | no | yes | no |
| H2-06 | root_cause | no | no | no | yes | no |
| H2-07 | lookup | yes | yes | yes | yes | yes |
| H2-08 | lookup | no | yes | yes | yes | no |
| H2-09 | counting | yes | yes | yes | n/a | no |
| H2-10 | counting | yes | yes | yes | n/a | no |
| **All** | | 3 of 10 | 6 of 10 | | | |

**Clarified** (Mayank's wording, minimally clarified by Claude (27 Dec 2026, at his invitation): only the missing CI detail or answer type added to H2-01, H2-04, H2-05, H2-06)

| Question | Type | Rules: exactly right | Haiku: exactly right | Haiku: read right | Haiku: right CI | Haiku unsure |
|---|---|---|---|---|---|---|
| H2-01 | impact | no | yes | yes | yes | no |
| H2-02 | impact | no | yes | yes | yes | yes |
| H2-03 | impact | no | yes | yes | yes | yes |
| H2-04 | root_cause | yes | yes | yes | no | yes |
| H2-05 | root_cause | yes | yes | yes | yes | no |
| H2-06 | root_cause | yes | yes | yes | yes | no |
| H2-07 | lookup | yes | yes | yes | yes | yes |
| H2-08 | lookup | no | yes | yes | yes | no |
| H2-09 | counting | yes | yes | yes | n/a | no |
| H2-10 | counting | yes | yes | yes | n/a | no |
| **All** | | 6 of 10 | 10 of 10 | | | |
