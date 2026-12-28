# Held-out set 3: the blind test of the whole pipeline

Wording: Mayank, exactly as written (28 Dec 2026). Model claude-haiku-5-5; system sealed 2026-12-28 (sha256 f90532ace6a3) before the wording existed. 10 calls, $0.0080 (cap $1.00). The scripted user always clicks the button the answer key points to, which flatters "right after".

| Question | Type | Right as written | Asked | Right after one follow-up | Right CI among the buttons |
|---|---|---|---|---|---|
| H3-01 | impact | yes | no | yes | n/a |
| H3-02 | impact | yes | no | yes | n/a |
| H3-03 | impact | yes | no | yes | n/a |
| H3-04 | root_cause | no | yes | no | n/a |
| H3-05 | root_cause | no | yes | yes | n/a |
| H3-06 | root_cause | no | yes | yes | n/a |
| H3-07 | lookup | yes | no | yes | n/a |
| H3-08 | lookup | yes | no | yes | n/a |
| H3-09 | counting | yes | no | yes | n/a |
| H3-10 | counting | yes | no | yes | n/a |
| **All** | | 7 of 10 | 3 | 9 of 10 | |

Needless questions (asked when already right): 0. Right CI missing from the buttons: 0.

- H3-04 asked: What should I list? [databases, app servers, storage arrays, hosts, everything it depends on, what it affects instead] → databases
- H3-05 asked: What should I list? [databases, app servers, storage arrays, hosts, everything it depends on, what it affects instead] → app servers
- H3-06 asked: What should I list? [databases, app servers, storage arrays, hosts, everything it depends on, what it affects instead] → storage arrays
