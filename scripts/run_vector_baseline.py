"""Run the vector baseline on the frozen 40-question exam and save the scores (Level 2, #16).

    uv run python scripts/run_vector_baseline.py

Needs the Ollama app running with nomic-embed-text. Free and local. Writes
results/vector_baseline.jsonl (one row per question) and results/vector_baseline.md (the table).
"""

import json

from cmdb_graph_rag.cmdb import DATA_DIR, read_jsonl
from cmdb_graph_rag.scoring import TYPES, score_question, summarise
from cmdb_graph_rag.vector_search import OllamaEmbedder, VectorIndex, load_or_build_vectors

ROOT = DATA_DIR.parent
LABELS = {"all": "All", "lookup": "Lookup", "impact": "Impact (downstream)",
          "root_cause": "Root cause (upstream)", "counting": "Counting", "clean": "Clean wording", "messy": "Messy wording"}


def table(summary: dict) -> str:
    lines = ["| Group | Questions | Scored | recall@10 | recall@n | MRR (lookups) |", "|---|---|---|---|---|---|"]
    for key in ["all"] + TYPES + ["clean", "messy"]:
        s = summary[key]
        lines.append(f"| {LABELS[key]} | {s['questions']} | {s['scored']} | {s['recall@10']:.2f} | "
                     f"{s['recall@n']:.2f} | {s['mrr']:.2f} |" if "mrr" in s else
                     f"| {LABELS[key]} | {s['questions']} | {s['scored']} | {s['recall@10']:.2f} | {s['recall@n']:.2f} | n/a |")
    return "\n".join(lines)


def main() -> None:
    documents = read_jsonl(DATA_DIR / "ci_documents.jsonl")
    exam = read_jsonl(DATA_DIR / "exam.jsonl")
    embedder = OllamaEmbedder()
    index = VectorIndex(embedder, load_or_build_vectors(embedder, documents, ROOT / "runs" / "vectors"))
    rankings = index.search_many([q["question"] for q in exam], k=len(documents))
    rows = [score_question(q, ranked) for q, ranked in zip(exam, rankings)]
    summary = summarise(rows)

    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    with (out / "vector_baseline.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps({**row, "embedder": embedder.name}) + "\n")
    md = (f"# Vector baseline\n\nEmbedder: `{embedder.name}` (local Ollama). "
          f"Exam: 40 frozen questions. E16 has an empty answer, so it's reported, not scored.\n\n{table(summary)}\n")
    (out / "vector_baseline.md").write_text(md, encoding="utf-8", newline="\n")
    print(table(summary))


if __name__ == "__main__":
    main()
