# One clarifying question (#37)

Saved Haiku readings (all 250 CIs, corrected key), replayed with `needs_clarification`. A scripted user clicks the button the answer key points to. $0: clicks are applied in code, no new calls. Not blind: every question here was seen before the rules were written.

| Questions | Right before | Asked | Fixed by the question | Asked when already right | Right after |
|---|---:|---:|---:|---:|---:|
| exam (40) | 38 | 2 | 0 | 1 | 38 |
| Set 1 as written (10) | 5 | 6 | 4 | 1 | 9 |
| Set 1 clarified (10) | 9 | 1 | 0 | 0 | 9 |
| Set 2 as written (10) | 6 | 4 | 3 | 0 | 9 |
| Set 2 clarified (10) | 9 | 0 | 0 | 0 | 9 |

Data-quality warnings shown to the user:

- exam E08: possible duplicate: 2 CIs named qf-vm-n-006; the CMDB should be cleaned

| Set | Question | Asked [buttons] | Scripted click | Right after |
|---|---|---|---|---|
| exam | M02 | Which one do you mean? [qf-blob-c-01, qf-blob-c-02, qf-blob-c-03, none of these] | qf-blob-c-01 | yes |
| exam | M03 | Which one do you mean? [Bill Customers, Ombrell Billing, none of these] / What should I list? [databases, app servers, storage arrays, hosts, everything it depends on, what it affects instead] | none of these + what it affects instead | no |
| heldout_as_written | H01 | Which one do you mean? [qf-san-n-01, qf-san-n-02, qf-san-n-03, qf-san-n-04, qf-san-n-05, none of these] | qf-san-n-01 | yes |
| heldout_as_written | H03 | What should I list? [databases, app servers, storage arrays, hosts, everything it depends on, what it affects instead] | what it affects instead | yes |
| heldout_as_written | H04 | Which one do you mean? [Report to Management, Quill Insights, none of these] / What should I list? [databases, app servers, storage arrays, hosts, everything it depends on, what it affects instead] | Quill Insights + databases | yes |
| heldout_as_written | H05 | What should I list? [databases, app servers, storage arrays, hosts, everything it depends on, what it affects instead] | app servers | no |
| heldout_as_written | H06 | What should I list? [databases, app servers, storage arrays, hosts, everything it depends on, what it affects instead] | storage arrays | yes |
| heldout_as_written | H07 | Which one do you mean? [telematics-api-01, telematics-ingest-01, telematics-ingest-02, none of these] | telematics-api-01 | yes |
| heldout_clarified | H05 | Which one do you mean? [Run Warehouses, Tessory Scan, none of these] | Run Warehouses | no |
| as_written | H2-01 | Which one do you mean? [qf-blob-c-01, qf-blob-c-02, qf-blob-c-03, none of these] | qf-blob-c-03 | yes |
| as_written | H2-04 | What should I list? [databases, app servers, storage arrays, hosts, everything it depends on, what it affects instead] | databases | no |
| as_written | H2-05 | What should I list? [databases, app servers, storage arrays, hosts, everything it depends on, what it affects instead] | app servers | yes |
| as_written | H2-06 | What should I list? [databases, app servers, storage arrays, hosts, everything it depends on, what it affects instead] | storage arrays | yes |
