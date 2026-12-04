# Exam: your 10 messy questions

Each slot already has its target and its answer, computed from the graph. Your job is only the wording:
write the question the way a stressed colleague would type it into a chat (typos, nicknames, vague
words like "the booking thing", half a name). Keep the meaning, so the answer below stays right.

Reply in the thread with `M01: ...` to `M10: ...`, or edit this file. Examples are only ideas.

## M01: Impact (downstream)

- **Plain version:** If qf-san-n-02 fails, which business services are affected?
- **Target:** qf-san-n-02
- **Answer:** 10: Book a Shipment, Track a Parcel, Plan Delivery Routes, Manage the Fleet, Run Warehouses, Pay Drivers, Bill Customers, Pay Suppliers, Staff Email and Collaboration, Report to Management
- **Example messy wording:** "san 02 just went down, what services are hit" / "whats broken if the san 02 thing dies?"
- **Your question:** 

## M02: Impact (downstream)

- **Plain version:** If qf-blob-c-01 fails, which business services are affected?
- **Target:** qf-blob-c-01
- **Answer:** 4: Book a Shipment, Track a Parcel, Bill Customers, Report to Management
- **Example messy wording:** "blob 01 just went down, what services are hit" / "whats broken if the blob 01 thing dies?"
- **Your question:** 

## M03: Impact (downstream)

- **Plain version:** If invoicing-db-rpt fails, which business services are affected?
- **Target:** invoicing-db-rpt
- **Answer:** 1: Bill Customers
- **Example messy wording:** "invoicing rpt just went down, what services are hit" / "whats broken if the invoicing rpt thing dies?"
- **Your question:** 

## M04: Root cause (upstream)

- **Plain version:** Which databases does Quill Bridge depend on, directly or indirectly?
- **Target:** Quill Bridge
- **Answer:** 2: identity-db-prod, inthub-db-prod
- **Example messy wording:** "bridge keeps falling over, which databases is it sitting on" / "what databases does bridge need"
- **Your question:** 

## M05: Root cause (upstream)

- **Plain version:** Which storage arrays does Quorbit Mail Relay depend on, directly or indirectly?
- **Target:** Quorbit Mail Relay
- **Answer:** 5: qf-san-n-01, qf-san-n-02, qf-san-n-03, qf-san-n-04, qf-san-n-05
- **Example messy wording:** "relay keeps falling over, which storage arrays is it sitting on" / "what storage arrays does relay need"
- **Your question:** 

## M06: Root cause (upstream)

- **Plain version:** Which hosts does Quill Data Warehouse depend on, directly or indirectly?
- **Target:** Quill Data Warehouse
- **Answer:** 19: qf-esx-n-01, qf-esx-n-02, qf-esx-n-03, qf-esx-n-04, qf-esx-n-05, qf-esx-n-06, qf-esx-n-07, qf-esx-n-08, qf-db-n-04, qf-vm-n-027, qf-vm-n-028, qf-vm-n-029, qf-vm-n-030, qf-vm-n-031, qf-vm-n-032, qf-vm-n-033, qf-vm-n-034, qf-vm-n-046, qf-vm-n-047
- **Example messy wording:** "warehouse keeps falling over, which hosts is it sitting on" / "what hosts does warehouse need"
- **Your question:** 

## M07: Lookup

- **Plain version:** Where is trackportal-db-prod located?
- **Target:** trackportal-db-prod
- **Answer:** Cloud Region A
- **Example messy wording:** "where does trackportal prod live" / "trackportal prod - which dc?"
- **Your question:** 

## M08: Lookup

- **Plain version:** Where is telematics-ingest-02 located?
- **Target:** telematics-ingest-02
- **Answer:** North DC
- **Example messy wording:** "where does telematics 02 live" / "telematics 02 - which dc?"
- **Your question:** 

## M09: Counting

- **Plain version:** How many databases are in Cloud Region A?
- **Target:** -
- **Answer:** 2
- **Example messy wording:** "how many databases we got in the cloud" / "count of databases the cloud??"
- **Your question:** 

## M10: Counting

- **Plain version:** How many hosts are in North DC?
- **Target:** -
- **Answer:** 61
- **Example messy wording:** "how many hosts we got in north" / "count of hosts north??"
- **Your question:** 
