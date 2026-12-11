"""Ask the vector index a question and print the top CIs (Level 2).

    uv run python scripts/search.py "where is track your parcel db located?" --k 5

Needs the Ollama app running with nomic-embed-text. The first run embeds the 250
documents (cached under runs/vectors/); later runs reuse the cache.
"""

import argparse

from cmdb_graph_rag.cmdb import DATA_DIR, read_jsonl
from cmdb_graph_rag.vector_search import OllamaEmbedder, VectorIndex, load_or_build_vectors

ROOT = DATA_DIR.parent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("question")
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()

    documents = read_jsonl(DATA_DIR / "ci_documents.jsonl")
    text = {d["id"]: d["text"] for d in documents}
    embedder = OllamaEmbedder()
    index = VectorIndex(embedder, load_or_build_vectors(embedder, documents, ROOT / "runs" / "vectors"))
    for rank, ci in enumerate(index.search(args.question, args.k), 1):
        print(f"{rank}. {ci}  {text[ci][:90]}")


if __name__ == "__main__":
    main()
