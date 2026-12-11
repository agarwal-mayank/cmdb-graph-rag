"""Tests for vector search (Level 2, #13), with a fake embedder so no Ollama is needed."""

from cmdb_graph_rag.vector_search import VectorIndex, cosine, load_or_build_vectors

WORDS = ["database", "billing", "storage", "north", "cloud"]


class FakeEmbedder:
    """Counts a few words: enough to make similarity predictable."""

    name = "fake"

    def __init__(self):
        self.document_calls = 0

    def _vec(self, text):
        text = text.lower()
        return [float(text.count(w)) for w in WORDS]

    def embed_documents(self, texts):
        self.document_calls += 1
        return [self._vec(t) for t in texts]

    def embed_queries(self, texts):
        return [self._vec(t) for t in texts]


DOCS = [
    {"id": "CI1", "text": "billing database in North DC"},
    {"id": "CI2", "text": "storage array in Cloud Region A"},
    {"id": "CI3", "text": "billing app"},
]


def test_cosine():
    assert cosine([1, 0], [1, 0]) == 1
    assert cosine([1, 0], [0, 1]) == 0
    assert cosine([0, 0], [1, 1]) == 0


def test_search_ranks_most_similar_first(tmp_path):
    embedder = FakeEmbedder()
    index = VectorIndex(embedder, load_or_build_vectors(embedder, DOCS, tmp_path))
    assert index.search("which database does billing use", k=2) == ["CI1", "CI3"]
    assert index.search("cloud storage", k=1) == ["CI2"]


def test_k_limits_results(tmp_path):
    embedder = FakeEmbedder()
    index = VectorIndex(embedder, load_or_build_vectors(embedder, DOCS, tmp_path))
    assert len(index.search("billing", k=10)) == 3
    assert len(index.search("billing", k=1)) == 1


def test_vectors_are_cached(tmp_path):
    embedder = FakeEmbedder()
    first = load_or_build_vectors(embedder, DOCS, tmp_path)
    second = load_or_build_vectors(embedder, DOCS, tmp_path)
    assert first == second
    assert embedder.document_calls == 1


def test_changed_documents_rebuild_the_cache(tmp_path):
    embedder = FakeEmbedder()
    load_or_build_vectors(embedder, DOCS, tmp_path)
    load_or_build_vectors(embedder, DOCS[:2], tmp_path)
    assert embedder.document_calls == 2
