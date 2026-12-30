# Findings, caveats and best practices

What Levels 2 and 3 and the Haiku reader showed, where the misses came from, how far to trust the numbers, and the habits worth keeping. Written 27 Dec 2026, after held-out set 2. Every number links back to a file in [`results/`](../results/).

## 1. What we tested

| Step | What answers the question | Cost |
|---|---|---:|
| Level 2: vector search | `nomic-embed-text` finds the most similar CI documents | $0 (runs locally) |
| Level 3: graph search | Keyword rules read the question; the graph walk (`impacted_by`, `depends_on`) answers | $0 |
| Haiku reader (#32, #34) | Claude Haiku 5.5 reads the question into a fixed form; the same graph walk answers | $0.077 in total |

Three question sets:

- **Exam (40):** written while building. The rules were tuned on it, so it measures fit, not reading.
- **Held-out set 1 (10):** answers sealed, then Mayank wrote the wording. Haiku's instructions were written *after* we saw set 1, so its set-1 score isn't blind.
- **Held-out set 2 (10), the blind test:** new targets, and Haiku's instructions frozen with a fingerprint before Mayank wrote the wording.

Each held-out set is scored twice: **as written**, and **clarified**, where only the missing CI detail or the kind of answer was added.

## 2. Findings

**The graph wins on multi-hop questions** (exam, 40 questions; [`vector_baseline.md`](../results/vector_baseline.md), [`graph_search.md`](../results/graph_search.md)):

| Question type | Vector recall@n | Graph recall@n | Graph exactly right |
|---|---:|---:|---:|
| Lookup | 0.90 | 1.00 | 10 of 10 |
| Impact | 0.05 | 0.90 | 10 of 11 |
| Root cause | 0.15 | 1.00 | 10 of 10 |
| Counting | 0.46 | 1.00 | 9 of 9 |
| **All** | **0.39** | **0.97** | **39 of 40** |

Vector search is fine when the answer sits in one record (lookups). Once the answer is spread across linked records (impact, root cause), it fetches almost nothing useful, and it can't count.

**The keyword rules didn't generalise; Haiku did** (exactly right, out of 10; [`reader_corrected.md`](../results/reader_corrected.md), [`heldout2.md`](../results/heldout2.md)):

| Question set | Keyword rules | Haiku (all 250 CIs) |
|---|---:|---:|
| Exam (out of 40) | 39 | 38 |
| Set 1 as written | 0 | 4 → **5** |
| Set 1 clarified | 2 | 8 → **9** |
| Set 2 as written (blind) | 3 | **6** |
| Set 2 clarified (blind) | 6 | **10** (9 for the right reason) |

**Answer-key correction, shown openly.** In set 1, the arrows show H08 before and after the fix. "We are looking to assign a defect for fuel card application" was keyed to the owner group. Every Haiku option answered with the support group, and Mayank confirmed that's right: a defect goes to whoever supports the app. The key was corrected after scoring, in its own labelled commit, without touching the sealed slots; the saved answers were re-graded with no new calls.

**Showing Haiku all 250 CIs beat giving it a shortlist.** A vector top 10 or a 70% vector + 30% keyword top 10 lost the right CI more often, and all 250 cards fit in one cached prompt (~28,000 tokens).

**The graph walk itself never failed.** Every wrong answer came from the step before it: reading the question or picking the CI.

**The blind test of the whole pipeline** (set 3, #40, [`heldout3.md`](../results/heldout3.md)): with the reader, the clarifying rules and the graph walk frozen before Mayank wrote the wording, **7 of 10 were right as written and 9 of 10 after one clarifying question**, with no needless questions and the right CI always among the buttons. The miss (H3-04) named the payroll *database* as broken while the slot was about the payroll *app*. This is the only number here not tuned on the questions it was scored on.

**Plain-English answers** (Level 5, #42, [`answers_rechecked.md`](../results/answers_rechecked.md)), shown with both numbers on purpose: **55 of 70 faithful on the strict first check, 64 of 70 after fixing three checker bugs found after the run, and 0 fake links cited.** The 9 re-graded answers are listed in that file. 6 of them gave counts in words despite the instruction to use digits: the answers were right, but the rule was broken. Of the 6 real failures, 5 are the writer's and none is the user's: long lists summarised instead of cited one by one (4), one CI named that wasn't given (1). The sixth ran out of room. A by-design fix (code writes one citation per CI) is parked for Level 7 (#45).

## 3. Where the misses came from

Every held-out miss by Haiku (all 250 CIs), on both sets, as written and clarified, plus set 1's original H08 and set 2's lucky pass. Twelve in all.

| Cause | Count | Questions |
|---|---:|---|
| **(a) The question doesn't say what to return** | 5 | H03 ("can you check?": cause or impact?), H04, H06, H2-05, H2-06 ("can we check the root cause?": databases? servers? everything?) |
| **(b) Several CIs fit the description** | 3 | H05 ("handheld scanners": the scanning app or the warehouse service?), H07 ("the vehicle tracking server": three servers), H2-01 ("cloud storage region A": three arrays) |
| **(c) Our own error** | 3 | H08 (answer key), H2-04 as written and clarified (our brief called QuillTrack API "the vehicle-tracking API"; it's the parcel-tracking API, and the clarified pass was luck) |
| **(d) Haiku's error** | 1 | H05 clarified (asked for the cause, read it as impact) |

On the exam, Haiku's two misses were E26 ("physical servers": a missing definition, now fixed in its instructions) and M03 (one ticket asking for both the cause and the impact).

So 8 of the 12 come from the question, 3 from us, and 1 from the model.

## 4. Our position

**Mayank:** most misses are very bad questions, which happen in real life but aren't the system's fault, or questions with several right answers, which aren't its fault either. The approach is solid.

**Claude (agreeing, with one pushback):** the count backs this up: 8 of 12 misses were questions that didn't say what to return or fitted several CIs. But real tickets look like that, so a real user would have seen 5 or 6 of 10 right, not 9 or 10. When a question is unclear, the system's job is to notice and ask back, not to guess. Haiku's "unsure" flag isn't enough on its own: it was confident on H2-05 and H2-06, because it knew *which* CI was meant, just not *what to return*.

**Where we agree:**
- The graph walk is solid: it never failed.
- The Haiku reader is solid on well-formed questions: 9 and 10 of 10 clarified.
- The remaining gap is clarification. That's the router's job (Level 6, issue #37): ask "which one?" or "which kind?" when the reader is unsure, picked several CIs, or got a cause question without a kind of CI.

## 5. Caveats

- **Small sets.** Ten questions per held-out set. One question is 10 points. Treat these as signs, not rates.
- **The answer keys come from the same graph** the system walks. A wrong relationship in the data would be wrong in both, and no score here would catch it.
- **Synthetic data.** The CMDB is invented and tidier than a real one, even with the planted mess (duplicates, stale owners, retired CIs still linked).
- **Claude saw the set-2 targets.** Mayank wrote the wording and Haiku's instructions were frozen, so the test is blind for Haiku, but not for the person who built it.
- **One lucky pass.** H2-04 clarified got the right answer through the wrong CI.
- **One run each.** No repeat runs, so we don't know how much Haiku's answers vary from run to run.

## 6. Best practices we'd keep

1. **Freeze the prompt before a blind test.** Fingerprint the file (a hash) before any test wording exists, and have the run refuse to start if it changed.
2. **Seal the answers before anyone writes the wording.** Generate the slots and their answers from a seed first, and fail a test if they move.
3. **Score as written and clarified.** As written shows what users would get. Clarified shows what the system can do. The gap between them is the clarification job.
4. **Get answer keys reviewed by someone who knows the domain.** A "model error" can be a key error (H08). Make any correction in its own labelled commit, after scoring, and show both numbers.
5. **Check the hints you give question writers against the data,** not just the answer key (H2-04).
6. **Quote the cost and set a hard cap.** Count tokens first (free), quote the worst case, get a yes, and stop the run automatically at the cap.
7. **Count misses by cause, not just the score.** "6 of 10" says little; "4 misses, 3 of them unclear questions" says what to build next.
8. **Give the model every CI when the catalogue fits in a cached prompt.** Retrieval adds a way to lose the right CI. Reach for it when the catalogue stops fitting.
9. **Keep the numbers private until they've been blind tested.** Nothing goes on the site, CV or LinkedIn until it's agreed.
