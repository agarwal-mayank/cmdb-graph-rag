"""Replay the saved Haiku readings with one clarifying question (#37). Free: no API calls.

    uv run python scripts/run_clarify.py

For each saved reading (Haiku, all 250 CIs), needs_clarification decides: answer, or ask.
When it asks, a scripted user clicks the button the sealed answer key points to (or
"none of these"), and the click is applied in code, so no second Haiku call is needed.
Writes results/clarify.md and results/clarify.jsonl.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import run_heldout2  # noqa: E402
from run_reader import grade, question_sets  # noqa: E402

from cmdb_graph_rag.clarify import (KIND_LABELS, NONE_OF_THESE, apply_click, candidates_agree, ci_labels, one_screen,  # noqa: E402
                                    needs_clarification, question_text)
from cmdb_graph_rag.cmdb import DATA_DIR, load_graph, read_jsonl  # noqa: E402
from cmdb_graph_rag.graph_search import answer  # noqa: E402

ROOT = DATA_DIR.parent
SETS = [("exam", "exam", "reader_corrected"), ("heldout_as_written", "Set 1 as written", "reader_corrected"),
        ("heldout_clarified", "Set 1 clarified", "reader_corrected"), ("as_written", "Set 2 as written", "heldout2"),
        ("clarified", "Set 2 clarified", "heldout2")]


def scripted_user(q, kind, buttons, graph, options_ids=()):
    """Click what the answer key says the person meant. Eval only: the real system never sees the key."""
    if kind == "which_ci":
        labels = dict(zip(options_ids, ci_labels(options_ids, graph)[0]))
        choice = labels.get(q.get("target"))
    elif kind == "narrow":
        choice = graph.nodes[q["target"]].get("location") if q.get("target") else None
    elif q["type"] == "root_cause":
        choice = KIND_LABELS["everything" if q["answer_class"] is None else q["answer_class"]]
    elif q["type"] == "impact":
        choice = KIND_LABELS["impact instead"]
    else:
        choice = None
    return choice if choice in buttons else NONE_OF_THESE


def main() -> None:
    graph = load_graph(DATA_DIR)
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA_DIR / "groups.jsonl")}
    slots = {**{f"{n}:{q['id']}": q for n, qs in question_sets(corrected=True).items() for q in qs},
             **{f"{n}:{q['id']}": q for n, qs in run_heldout2.question_sets()[0].items() for q in qs}}
    saved = [r for f in ("reader_corrected", "heldout2") for r in read_jsonl(ROOT / "results" / f"{f}.jsonl")
             if r["option"] == "all_250"]

    rows = []
    for r in saved:
        q = slots[f"{r['set']}:{r['id']}"]
        reading = {"ids": r["linked"], "intent": r["intent"], "unsure": r.get("unsure", False)}
        before = r["exact"] and r["sound"]
        ask, kind, options = needs_clarification(reading)
        warnings = ci_labels(reading["ids"], graph)[1]
        if ask and candidates_agree(reading, graph):
            ask = False  # every candidate gives the same answer: answer, and warn instead
        row = {"set": r["set"], "id": r["id"], "question": q["question"], "right_before": before, "asked": ask,
               "warnings": warnings}
        if not ask:
            rows.append({**row, "right_after": before})
            continue
        prompts, clicks, new = [], [], reading
        for kind, options in one_screen(reading):  # one screen: every blank at once
            prompt, buttons = question_text(kind, options, reading, graph)
            choice = scripted_user(q, kind, buttons, graph, [o for o in options if o in graph])
            prompts.append(f"{prompt} [{', '.join(buttons)}]")
            clicks.append(choice)
            new = apply_click(new, kind, choice, graph) if new is not None else None
        after = False
        if new is not None:
            g = grade(q, answer(q["question"], graph, groups, intent=new["intent"], linked_ids=new["ids"]))
            after = g["exact"] and g["sound"]
        rows.append({**row, "kind": kind, "prompt": " / ".join(prompts), "click": " + ".join(clicks), "right_after": after})

    with (ROOT / "results" / "clarify.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    out = ["# One clarifying question (#37)\n",
           "Saved Haiku readings (all 250 CIs, corrected key), replayed with `needs_clarification`. A scripted user "
           "clicks the button the answer key points to. $0: clicks are applied in code, no new calls. "
           "Not blind: every question here was seen before the rules were written.\n",
           "| Questions | Right before | Asked | Fixed by the question | Asked when already right | Right after |",
           "|---|---:|---:|---:|---:|---:|"]
    for key, label, _ in SETS:
        g = [x for x in rows if x["set"] == key]
        out.append(f"| {label} ({len(g)}) | {sum(x['right_before'] for x in g)} | {sum(x['asked'] for x in g)} | "
                   f"{sum(x['asked'] and not x['right_before'] and x['right_after'] for x in g)} | "
                   f"{sum(x['asked'] and x['right_before'] for x in g)} | {sum(x['right_after'] for x in g)} |")
    flagged = [x for x in rows if x["warnings"]]
    out += ["", "Data-quality warnings shown to the user:", ""] + [f"- {x['set']} {x['id']}: {w}" for x in flagged for w in x["warnings"]]
    out += ["", "| Set | Question | Asked [buttons] | Scripted click | Right after |", "|---|---|---|---|---|"]
    for x in rows:
        if x["asked"]:
            out.append(f"| {x['set']} | {x['id']} | {x['prompt']} | {x['click']} | "
                       f"{'yes' if x['right_after'] else 'no'} |")
    (ROOT / "results" / "clarify.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
