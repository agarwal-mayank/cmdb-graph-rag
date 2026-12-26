"""Score graph search and vector search on the held-out questions (#30).

    uv run python scripts/run_heldout.py                                   # as Mayank wrote them
    uv run python scripts/run_heldout.py --wording heldout_wording_clarified.json --name heldout_clarified

Needs the wording in data/ ({"H01": "...", ...}) and Ollama. Refuses to run if the rules
changed after the slots were sealed. Writes results/<name>.*
"""

import argparse
import json

from cmdb_graph_rag.cmdb import DATA_DIR, load_graph, read_jsonl
from cmdb_graph_rag.exam import fill_messy
from cmdb_graph_rag.graph_search import answer
from cmdb_graph_rag.heldout import rules_fingerprint
from cmdb_graph_rag.scoring import score_question, summarise
from cmdb_graph_rag.vector_search import OllamaEmbedder, VectorIndex, load_or_build_vectors

ROOT = DATA_DIR.parent


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--wording", default="heldout_wording.json")
    parser.add_argument("--name", default="heldout_as_written")
    args = parser.parse_args()
    sealed = json.loads((DATA_DIR / "heldout_rules.json").read_text(encoding="utf-8"))
    if rules_fingerprint() != sealed["sha256"]:
        raise SystemExit("linking.py or intent.py changed after sealing, so this would not be a blind test.")
    wording = DATA_DIR / args.wording
    if not wording.exists():
        raise SystemExit(f"No wording yet: data/{args.wording} is missing.")
    texts = json.loads(wording.read_text(encoding="utf-8"))
    written_by = texts.pop("_written_by", "Mayank")
    questions = fill_messy(read_jsonl(DATA_DIR / "heldout_slots.jsonl"), texts)

    graph = load_graph(DATA_DIR)
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA_DIR / "groups.jsonl")}
    embedder = OllamaEmbedder()
    documents = read_jsonl(DATA_DIR / "ci_documents.jsonl")
    index = VectorIndex(embedder, load_or_build_vectors(embedder, documents, ROOT / "runs" / "vectors"))

    vector = [score_question(q, index.search(q["question"], k=len(documents))) for q in questions]
    graph_rows = []
    for q in questions:
        r = answer(q["question"], graph, groups, index)
        linked_ok = q["target"] in r["linked"] if q.get("target") else None
        exact = r["status"] == "ok" and r["ids"] == q["answer_ids"] and r["value"] == q["answer_value"]
        true = {f: q.get(f) for f in ("type", "answer_class", "attribute", "filters")}
        graph_rows.append({**score_question(q, r["ids"]), "question": q["question"], "status": r["status"],
                           "intent_ok": r["intent"] == true, "true_intent": true, "value": r["value"],
                           "method": r["method"], "linked": [graph.nodes[i]["name"] for i in r["linked"]],
                           "linked_ok": linked_ok, "intent": r["intent"], "exact": exact,
                           "sound": exact and linked_ok is not False})

    lines = ["| Question | Type | Linked by | Right CI | Read right | Vector recall@n | Graph recall@n | Exactly right |", "|---|---|---|---|---|---:|---:|---|"]
    for v, g in zip(vector, graph_rows):
        right = {True: "yes", False: "no", None: "n/a"}[g["linked_ok"]]
        lines.append(f"| {g['id']} | {g['type']} | {g['method'] or 'n/a'} | {right} | {'yes' if g['intent_ok'] else 'no'} | {v['recall@n']:.2f} | {g['recall@n']:.2f} | {'yes' if g['exact'] else 'no'} |")
    lines.append(f"| **All** | | | | {sum(g['intent_ok'] for g in graph_rows)} | {summarise(vector)['all']['recall@n']:.2f} | {summarise(graph_rows)['all']['recall@n']:.2f} | "
                 f"{sum(g['exact'] for g in graph_rows)} of {len(graph_rows)} (sound: {sum(g['sound'] for g in graph_rows)}) |")
    table = "\n".join(lines)
    with (ROOT / "results" / f"{args.name}.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in graph_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    (ROOT / "results" / f"{args.name}.md").write_text(f"# Held-out questions: {args.name}\n\nWording: {written_by}. Rules sealed {sealed['sealed_on']}, before the wording was written.\n\n{table}\n", encoding="utf-8", newline="\n")
    print(table)
    for g in graph_rows:
        if not g["exact"]:
            print(g["id"], "linked", g["linked"], "intent", g["intent"], "want", g["true_intent"], "value", g["value"])


if __name__ == "__main__":
    main()
