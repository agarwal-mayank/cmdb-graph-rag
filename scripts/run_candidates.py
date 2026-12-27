"""Which shortlist keeps the right CI in front of Haiku? (#32) No API calls, $0.

    uv run python scripts/run_candidates.py

Candidate recall@10: is the question's target CI among the 10 shown? Scored on the 31 exam
questions that name a CI and the 8 held-out ones (as written, and clarified). Option 0
(all 250 cards) shows every CI, so its recall is 1 by construction.

Also prints a rough prompt size per option. There's no API key on this machine, so the
size is estimated from characters (3 characters per token, on the high side for this text:
ids and hyphenated names split into more tokens than prose). A key would let count_tokens
give the exact figure, free.

Needs Ollama. Writes results/candidates.jsonl and results/candidates.md.
"""

import json

from cmdb_graph_rag.candidates import KeywordIndex, hybrid
from cmdb_graph_rag.cmdb import DATA_DIR, read_jsonl
from cmdb_graph_rag.exam import fill_messy
from cmdb_graph_rag.reader import build_request
from cmdb_graph_rag.vector_search import OllamaEmbedder, VectorIndex, load_or_build_vectors

ROOT = DATA_DIR.parent
K = 10
CHARS_PER_TOKEN = 3


def rank(ranking, target):
    return ranking.index(target) + 1 if target in ranking else None


def prompt_chars(request):
    return sum(len(b["text"]) for b in request["system"]) + len(request["messages"][0]["content"])


def main() -> None:
    documents = read_jsonl(DATA_DIR / "ci_documents.jsonl")
    embedder = OllamaEmbedder()
    vector = VectorIndex(embedder, load_or_build_vectors(embedder, documents, ROOT / "runs" / "vectors"))
    keyword = KeywordIndex(documents)

    sets = [("Exam (40, 31 name a CI)", [q for q in read_jsonl(DATA_DIR / "exam.jsonl") if q.get("target")])]
    slots = read_jsonl(DATA_DIR / "heldout_slots.jsonl")
    for label, file in [("Held-out as written", "heldout_wording.json"), ("Held-out clarified", "heldout_wording_clarified.json")]:
        texts = json.loads((DATA_DIR / file).read_text(encoding="utf-8"))
        texts.pop("_written_by", None)
        sets.append((label, [q for q in fill_messy(slots, texts) if q.get("target")]))

    rows = []
    for label, questions in sets:
        for q in questions:
            v = vector.search(q["question"], k=len(documents))
            kw = keyword.search(q["question"], k=len(documents))
            h = hybrid(q["question"], vector, keyword, k=len(documents))
            rows.append({"set": label, "id": q["id"], "style": q["style"], "question": q["question"], "target": q["target"],
                         "rank_vector": rank(v, q["target"]), "rank_keyword": rank(kw, q["target"]),
                         "rank_hybrid": rank(h, q["target"]),
                         "shortlist_vector": v[:K], "shortlist_hybrid": h[:K]})

    def hit(r, method):
        return r[f"rank_{method}"] is not None and r[f"rank_{method}"] <= K

    lines = [f"| Questions | n | (0) all 250 | (1) vector top {K} | (2) hybrid 70/30 top {K} | keyword only top {K} |",
             "|---|---:|---:|---:|---:|---:|"]
    groups = [(label, [r for r in rows if r["set"] == label]) for label, _ in sets]
    groups.insert(1, ("Exam, messy wording only", [r for r in rows if r["set"] == sets[0][0] and r["style"] == "messy"]))
    for label, group in groups:
        n = len(group)
        cells = [f"{sum(hit(r, m) for r in group)}/{n}" for m in ("vector", "hybrid", "keyword")]
        lines.append(f"| {label} | {n} | {n}/{n} | " + " | ".join(cells) + " |")

    sample = rows[0]["question"]
    full = prompt_chars(build_request(sample, documents)) // CHARS_PER_TOKEN
    short = prompt_chars(build_request(sample, documents, shortlist=rows[0]["shortlist_vector"])) // CHARS_PER_TOKEN
    instructions = len(build_request(sample, documents, shortlist=[])["system"][0]["text"]) // CHARS_PER_TOKEN
    sizes = (f"Estimated prompt size (characters / {CHARS_PER_TOKEN}): option 0 about {full:,} tokens, "
             f"of which all but the question is cacheable; options 1 and 2 about {short:,} tokens, "
             f"of which about {instructions:,} (the instructions) is cacheable.")
    table = "\n".join(lines)

    with (ROOT / "results" / "candidates.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (ROOT / "results" / "candidates.md").write_text(
        f"# Shortlists: is the right CI in front of Haiku?\n\nCandidate recall@{K}, no API calls.\n\n{table}\n\n{sizes}\n",
        encoding="utf-8", newline="\n")
    print(table)
    print(sizes)
    for r in rows:
        if not (hit(r, "vector") and hit(r, "hybrid")):
            print(f"{r['set']} {r['id']}: target rank vector {r['rank_vector']}, hybrid {r['rank_hybrid']}, keyword {r['rank_keyword']} | {r['question']}")


if __name__ == "__main__":
    main()
