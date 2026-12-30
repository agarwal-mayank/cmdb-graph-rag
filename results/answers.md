# Level 5: plain-English answers, checked against the graph

69 calls, $0.0186 (cap $1.00). The writer is given the right graph result for each question, so this tests the writing alone.

| Set | Questions | Faithful | Mentions warnings when there are some |
|---|---:|---:|---:|
| exam | 40 | 31 | 38 |
| set1 | 10 | 7 | 10 |
| set2 | 10 | 8 | 10 |
| set3 | 10 | 9 | 10 |

Failures:

- exam E08: names a CI not in the evidence: qf-vm-n-006
- exam E09: leaves out 12 of 12 answer CIs
- exam E12: names a CI not in the evidence: Quill Routes
- exam E16: doesn't state the count (0)
- exam E20: leaves out 21 of 21 answer CIs
- exam E23: names a CI not in the evidence: Quill Routes
- exam M02: doesn't state the count (4)
- exam M05: leaves out 5 of 5 answer CIs
- exam M06: Haiku stopped early: max_tokens
- set1 H01: names a CI not in the evidence: Quill Routes
- set1 H04: doesn't state the count (4)
- set1 H05: leaves out 4 of 6 answer CIs
- set2 H2-03: doesn't state the count (7)
- set2 H2-06: doesn't state the count (8)
- set3 H3-02: doesn't state the count (2)

Samples:

- exam E01 (Which support group looks after ap-db-prod?): The Database Team looks after ap-db-prod.
- exam E11 (If qf-vm-c-008 fails, which business services are affected?): If qf-vm-c-008 fails, 1 business service is affected: Report to Management (CI0012). The evidence has no warnings.
- exam E21 (Which hosts does Hire and Onboard Staff depend on, directly or indirectly?): Hire and Onboard Staff depends on 7 hosts, directly or indirectly: qf-esx-n-03, qf-esx-n-04, qf-esx-n-05, qf-db-n-04, qf-vm-n-027, qf-vm-n-028 and qf-vm-n-029. No warnings were reported.
- exam M01 (North DC SAN 02 is down, what all services are hit ?): 10 business services are hit by the failure of qf-san-n-02: Book a Shipment, Track a Parcel, Plan Delivery Routes, Manage the Fleet, Run Warehouses, Pay Drivers, Bill Customers, Pay Suppliers, Staff Email and Collaboration, and Report to Management. No warnings were reported.
- set1 H01 (We are seeing an alarm in North Storage. Is there any impact ?): Yes, the alarm on qf-san-n-01 impacts 12 business services. No warnings were reported in the evidence.
- set2 H2-01 (We are seeing issues in cloud storage region A, what all services might be impacted ?): 3 business services may be impacted by the issues with storage CI qf-blob-c-03: Book a Shipment, Track a Parcel, and Bill Customers. No warnings were reported in the evidence.
- set3 H3-01 (Storage Array 03 in south DC is down, what services might be impacted ?): Storage Array 03 (qf-san-s-03) is linked to 2 business services that could be impacted: Book a Shipment and Manage the Fleet. There are no warnings in the evidence.
