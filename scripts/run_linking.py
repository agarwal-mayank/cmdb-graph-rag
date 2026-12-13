"""Score entity linking on the exam: is the question's target CI among the CIs found? (Level 3, #20)

    uv run python scripts/run_linking.py

Needs Ollama for the vector fallback. Counting questions name no CI, so 31 of the 40 are scored.
Writes results/linking.jsonl and results/linking.md.
"""

import json
from collections import Counter

from cmdb_graph_rag.cmdb import DATA_DIR, load_graph, read_jsonl
from cmdb_graph_rag.linking import link
from cmdb_graph_rag.vector_search import OllamaEmbedder, VectorIndex, load_or_build_vectors

ROOT = DATA_DIR.parent
METHODS = ["exact", "normalised", "fuzzy", "vector", "none"]


def main() -> None:
    graph = load_graph(DATA_DIR)
    documents = read_jsonl(DATA_DIR / "ci_documents.jsonl")
    embedder = OllamaEmbedder()
    index = VectorIndex(embedder, load_or_build_vectors(embedder, documents, ROOT / "runs" / "vectors"))

    rows = []
    for q in read_jsonl(DATA_DIR / "exam.jsonl"):
        if not q.get("target"):
            continue
        r = link(q["question"], graph, index)
        rows.append({"id": q["id"], "style": q["style"], "target": q["target"], "found": r["ids"],
                     "method": r["method"], "correct": q["target"] in r["ids"],
                     "unique": r["ids"] == [q["target"]], "warnings": r["warnings"]})

    lines = ["| Group | Questions | Correct | Correct and unique |", "|---|---:|---:|---:|"]
    for name, group in [("All", rows), ("Clean wording", [r for r in rows if r["style"] == "clean"]),
                        ("Messy wording", [r for r in rows if r["style"] == "messy"])]:
        lines.append(f"| {name} | {len(group)} | {sum(r['correct'] for r in group)} | {sum(r['unique'] for r in group)} |")
    lines += ["", "| Method that found it | Questions | Correct |", "|---|---:|---:|"]
    used = Counter(r["method"] for r in rows)
    for m in METHODS:
        if used[m]:
            lines.append(f"| {m} | {used[m]} | {sum(r['correct'] for r in rows if r['method'] == m)} |")
    table = "\n".join(lines)

    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    with (out / "linking.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    (out / "linking.md").write_text(f"# Entity linking\n\n{table}\n", encoding="utf-8", newline="\n")
    print(table)
    for r in rows:
        if not r["correct"]:
            names = [graph.nodes[i]["name"] for i in r["found"]]
            print(f"missed {r['id']} ({r['method']}): wanted {graph.nodes[r['target']]['name']}, got {names}")


if __name__ == "__main__":
    main()
