"""Run graph search on the frozen exam and compare it with the vector baseline (Level 3, #24).

    uv run python scripts/run_graph_search.py

Two runs: "rules" (the keyword rules read the question) and "true intent" (the exam says what
is being asked). Both use real entity linking, so a gap between them is the rules' fault and
anything still wrong in "true intent" is the linking's. Needs Ollama for the vector fallback.
Writes results/graph_search.jsonl and results/graph_search.md.
"""

import json

from cmdb_graph_rag.cmdb import DATA_DIR, load_graph, read_jsonl
from cmdb_graph_rag.graph_search import answer
from cmdb_graph_rag.scoring import TYPES, score_question, summarise
from cmdb_graph_rag.vector_search import OllamaEmbedder, VectorIndex, load_or_build_vectors

ROOT = DATA_DIR.parent
LABELS = {"all": "All", "lookup": "Lookup", "impact": "Impact", "root_cause": "Root cause",
          "counting": "Counting", "clean": "Clean wording", "messy": "Messy wording"}

NOTE = """Read with care:
- The answer key was computed from this same graph, so once the CI and the question are read
  correctly, the walk is right by construction. This measures linking and parsing.
- The linking and parsing rules were written with all 40 questions in view. Not a blind test.
- M03 is exactly right for the wrong reason: it linked to the wrong CI, which happens to affect
  the same one service. Counting only sound answers, "rules" scores 38 of 40.
- "Exactly right" means the right CIs, no extras, and the right value. E16 (answer: nothing)
  counts there but has no recall score."""


def main() -> None:
    graph = load_graph(DATA_DIR)
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA_DIR / "groups.jsonl")}
    exam = read_jsonl(DATA_DIR / "exam.jsonl")
    embedder = OllamaEmbedder()
    documents = read_jsonl(DATA_DIR / "ci_documents.jsonl")
    index = VectorIndex(embedder, load_or_build_vectors(embedder, documents, ROOT / "runs" / "vectors"))

    runs = {"rules": [], "true_intent": []}
    for q in exam:
        true = {f: q.get(f) for f in ("type", "answer_class", "attribute", "filters")}
        for run, intent in (("rules", None), ("true_intent", true)):
            r = answer(q["question"], graph, groups, index, intent)
            row = score_question(q, r["ids"])
            row.update(run=run, status=r["status"], linked=r["linked"], method=r["method"], value=r["value"],
                       returned=len(r["ids"]), warnings=r["warnings"],
                       linked_ok=q["target"] in r["linked"] if q.get("target") else None,
                       # Exactly the right CIs (no extras) and the right value.
                       exact=r["status"] == "ok" and r["ids"] == q["answer_ids"] and r["value"] == q["answer_value"])
            runs[run].append(row)

    vector = summarise(read_jsonl(ROOT / "results" / "vector_baseline.jsonl"))
    rules, true = summarise(runs["rules"]), summarise(runs["true_intent"])
    in_group = lambda r, key: key == "all" or key in (r["type"], r["style"])
    exact = lambda run, key: sum(r["exact"] for r in runs[run] if in_group(r, key))
    lines = ["| Group | Questions | Vector recall@n | Graph recall@n | Graph exactly right | ...with true intent |",
             "|---|---:|---:|---:|---:|---:|"]
    for key in ["all"] + TYPES + ["clean", "messy"]:
        lines.append(f"| {LABELS[key]} | {rules[key]['questions']} | {vector[key]['recall@n']:.2f} | "
                     f"{rules[key]['recall@n']:.2f} | {exact('rules', key)} | {exact('true_intent', key)} |")
    table = "\n".join(lines)

    with (ROOT / "results" / "graph_search.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in runs["rules"] + runs["true_intent"]:
            f.write(json.dumps(row) + "\n")
    (ROOT / "results" / "graph_search.md").write_text(f"# Graph search\n\n{NOTE}\n\n{table}\n", encoding="utf-8", newline="\n")
    print(table)
    print("recall@10 vector", vector["all"]["recall@10"], "rules", rules["all"]["recall@10"], "true", true["all"]["recall@10"])
    for run, rows in runs.items():
        for r in rows:
            if not r["exact"] or r["linked_ok"] is False:
                print(run, r["id"], "exact" if r["exact"] else "WRONG", "linked" if r["linked_ok"] else "MISLINKED",
                      [graph.nodes[i]["name"] for i in r["linked"]], "returned", r["returned"], "recall@n", r.get("recall@n"))


if __name__ == "__main__":
    main()
