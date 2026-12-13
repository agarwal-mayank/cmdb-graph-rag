"""Score retrieval on the exam (Level 2, #14): did the search fetch the CIs needed to answer?

Every question with an answer gets two recall scores, using Mayank's recall_at_k:
- recall@10: share of the answer CIs in the top 10 results.
- recall@n: share in the top n, where n is the answer's size. A perfect search scores 1.0
  here even for big answers, which top 10 can't hold (M10 is 61 hosts).
Lookups usually have one answer CI, so recall@10 is "in the top 10?" and recall@n is "ranked
first?" (a duplicated name has two records, and either one answers it). They also get the
reciprocal rank: 1 / the position of the first answer CI in the top 10, else 0, averaged as MRR.

A question whose answer is empty (an orphan's blast radius) can't be scored with recall:
it's reported on its own. A search always returns k CIs, so it can never say "nothing".
Counting questions are scored on fetching the CIs to be counted: a vector search returns
CIs, not a number, so this is the best it could feed an answer-writer.
"""

from __future__ import annotations

from collections import defaultdict
from statistics import mean

from cmdb_graph_rag.metrics import recall_at_k

TYPES = ["lookup", "impact", "root_cause", "counting"]


def score_question(question: dict, ranked: list[str]) -> dict:
    answer = question["answer_ids"]
    row = {"id": question["id"], "type": question["type"], "style": question["style"], "top10": ranked[:10]}
    if not answer:
        row["empty_answer"] = True
        return row
    row["answer_size"] = len(answer)
    row["recall@10"] = recall_at_k(ranked, answer, 10)
    row["recall@n"] = recall_at_k(ranked, answer, len(answer))
    if question["type"] == "lookup":
        hits = [pos for pos, ci in enumerate(ranked[:10], 1) if ci in answer]
        row["rr"] = 1 / hits[0] if hits else 0.0
    return row


def _summary(rows: list[dict]) -> dict:
    scored = [r for r in rows if not r.get("empty_answer")]
    out = {"questions": len(rows), "scored": len(scored)}
    if scored:
        out["recall@10"] = round(mean(r["recall@10"] for r in scored), 3)
        out["recall@n"] = round(mean(r["recall@n"] for r in scored), 3)
    lookups = [r for r in scored if "rr" in r]
    if lookups:
        out["mrr"] = round(mean(r["rr"] for r in lookups), 3)
    return out


def summarise(rows: list[dict]) -> dict:
    """Averages overall, by question type and by clean vs messy."""
    by = defaultdict(list)
    for r in rows:
        by[r["type"]].append(r)
        by[r["style"]].append(r)
    groups = {"all": _summary(rows)}
    for name in TYPES + ["clean", "messy"]:
        if by[name]:
            groups[name] = _summary(by[name])
    return groups
