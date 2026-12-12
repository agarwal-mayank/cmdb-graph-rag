"""Write one text document per CI to data/ci_documents.jsonl (Level 2).

    uv run python scripts/build_documents.py
"""

import json

from cmdb_graph_rag.cmdb import DATA_DIR, load_graph
from cmdb_graph_rag.documents import build_documents


def main() -> None:
    docs = build_documents(load_graph(DATA_DIR))
    with (DATA_DIR / "ci_documents.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for doc in docs:
            f.write(json.dumps(doc, ensure_ascii=False) + "\n")
    words = [len(d["text"].split()) for d in docs]
    print(f"{len(docs)} documents, {min(words)}-{max(words)} words (median {sorted(words)[len(words) // 2]})")


if __name__ == "__main__":
    main()
