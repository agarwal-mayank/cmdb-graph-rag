"""Embed the CI documents and search them by cosine similarity (Level 2, the vector baseline).

The approach is retrieval-scoreboard's: nomic-embed-text served by a local Ollama, with its
search_document / search_query prefixes, and document vectors cached on disk by model digest.
Any embedder with `name`, `embed_documents(texts)` and `embed_queries(texts)` works, so the
tests use a fake one and need no Ollama.
"""

from __future__ import annotations

import json
import math
import urllib.error
import urllib.request
from pathlib import Path


class OllamaEmbedder:
    """nomic-embed-text (or another embedding model) served by a local Ollama."""

    # nomic-embed-text was trained with these task labels; leaving them off lowers accuracy.
    document_prefix = "search_document: "
    query_prefix = "search_query: "

    # 127.0.0.1, not "localhost": on Windows, "localhost" tries IPv6 first and adds about
    # 2 seconds to every request (found in retrieval-scoreboard's latency trace).
    def __init__(self, model="nomic-embed-text", host="http://127.0.0.1:11434", batch_size=32):
        self.model = model
        self.host = host
        self.batch_size = batch_size
        self.digest = self._digest()
        self.name = f"{model.split(':')[0]}_{self.digest[:12]}"

    def _call(self, path, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(self.host + path, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return json.load(response)
        except urllib.error.URLError as e:
            raise SystemExit(f"Can't reach Ollama at {self.host} ({e.reason}). Is the Ollama app running?") from e

    def _digest(self):
        for m in self._call("/api/tags")["models"]:
            if m["name"].split(":")[0] == self.model.split(":")[0]:
                return m["digest"]
        raise SystemExit(f"Model '{self.model}' isn't in Ollama. Run: ollama pull {self.model}")

    def _embed(self, texts):
        vectors = []
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i : i + self.batch_size]
            vectors.extend(self._call("/api/embed", {"model": self.model, "input": batch})["embeddings"])
        return vectors

    def embed_documents(self, texts):
        return self._embed([self.document_prefix + t for t in texts])

    def embed_queries(self, texts):
        return self._embed([self.query_prefix + t for t in texts])


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def load_or_build_vectors(embedder, documents, cache_dir):
    """Return {CI id: vector}. Reuses the cache if it holds exactly these documents."""
    cache = Path(cache_dir) / f"{embedder.name}.jsonl"
    wanted = [(d["id"], d["text"]) for d in documents]
    if cache.exists():
        rows = [json.loads(line) for line in cache.read_text(encoding="utf-8").splitlines()]
        if [(r["id"], r["text"]) for r in rows] == wanted:
            return {r["id"]: r["vector"] for r in rows}
    vectors = embedder.embed_documents([text for _, text in wanted])
    cache.parent.mkdir(parents=True, exist_ok=True)
    with cache.open("w", encoding="utf-8", newline="\n") as f:
        for (ci, text), vector in zip(wanted, vectors):
            f.write(json.dumps({"id": ci, "text": text, "vector": vector}) + "\n")
    return {ci: vector for (ci, _), vector in zip(wanted, vectors)}


class VectorIndex:
    """The 250 CI vectors, searchable by a question."""

    def __init__(self, embedder, vectors: dict[str, list[float]]):
        self.embedder = embedder
        self.vectors = vectors

    def search(self, question: str, k: int = 10) -> list[str]:
        """The k CI ids most similar to the question, best first (ties broken by id)."""
        return self.search_many([question], k)[0]

    def search_many(self, questions: list[str], k: int = 10) -> list[list[str]]:
        results = []
        for q in self.embedder.embed_queries(questions):
            scored = sorted(self.vectors, key=lambda ci: (-cosine(q, self.vectors[ci]), ci))
            results.append(scored[:k])
        return results
