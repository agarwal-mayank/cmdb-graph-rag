"""Score the keyword question parser on the exam (Level 3, #21).

    uv run python scripts/run_intent.py

Measures the parser on its own: the exam's target name is passed in as if linking were
perfect (the end-to-end run, with real linking, is #24). No Ollama needed.
Writes results/intent.jsonl and results/intent.md.
"""

import json

from cmdb_graph_rag.cmdb import DATA_DIR, load_graph, read_jsonl
from cmdb_graph_rag.intent import parse

ROOT = DATA_DIR.parent
FIELDS = ["type", "answer_class", "attribute", "filters"]


def main() -> None:
    graph = load_graph(DATA_DIR)
    rows = []
    for q in read_jsonl(DATA_DIR / "exam.jsonl"):
        name = graph.nodes[q["target"]]["name"] if q.get("target") else None
        got = parse(q["question"], name)
        want = {f: q.get(f) for f in FIELDS}
        wrong = [f for f in FIELDS if got[f] != want[f]]
        rows.append({"id": q["id"], "style": q["style"], "type": q["type"], "parsed": got,
                     "type_ok": "type" not in wrong, "all_ok": not wrong, "wrong": wrong})

    lines = ["| Group | Questions | Type right | Everything right |", "|---|---:|---:|---:|"]
    for label, group in [("All", rows), ("Clean wording", [r for r in rows if r["style"] == "clean"]),
                         ("Messy wording", [r for r in rows if r["style"] == "messy"])]:
        lines.append(f"| {label} | {len(group)} | {sum(r['type_ok'] for r in group)} | {sum(r['all_ok'] for r in group)} |")
    table = "\n".join(lines)

    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    with (out / "intent.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    note = ("Rules written with all 40 questions in view, some cues taken from the messy ones "
            "(\"hit\", \"down\", \"running on\", dependency before failure), so this is not a blind test.")
    (out / "intent.md").write_text(f"# Question parser\n\n{note}\n\n{table}\n", encoding="utf-8", newline="\n")
    print(table)
    for r in rows:
        if r["wrong"]:
            print(f"wrong {r['id']}: {r['wrong']} -> {r['parsed']}")


if __name__ == "__main__":
    main()
