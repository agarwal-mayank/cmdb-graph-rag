"""Shortlists: which CIs does Haiku get to see? (#32)

Three options, compared on candidate recall@10 (is the CI the question is about in the list?):

0. none: no shortlist, Haiku sees all 250 CIs (see reader.catalogue). Recall is 1 by
   construction; the question is only cost and whether Haiku picks well from 250.
1. vector: the top 10 by meaning (Level 2's VectorIndex).
2. hybrid: 70% vector + 30% keyword. BM25 keyword ranking and the vector ranking are merged
   with weighted Reciprocal Rank Fusion, the same mix as retrieval-scoreboard.

BM25 ranks by shared words, giving rarer words more weight ("inthub" counts for more than
"database"). The keyword index reads the same CI cards as the vector index.
"""

from __future__ import annotations

from rank_bm25 import BM25Okapi

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do", "for", "from", "has",
    "have", "how", "i", "if", "in", "is", "it", "its", "me", "my", "of", "on", "or", "so", "that",
    "the", "then", "this", "to", "was", "we", "what", "when", "which", "with", "you", "your",
}
HYBRID_WEIGHTS = (0.7, 0.3)  # vector, keyword
DEPTH = 50  # how far down each ranking RRF looks


def tokenize(text: str) -> list[str]:
    """Lower-case words and numbers, stop words dropped: 'qf-san-n-01 fails' -> ['qf', 'san', 'n', '01', 'fails']."""
    cleaned = "".join(ch if ch.isalnum() else " " for ch in text.lower())
    return [w for w in cleaned.split() if w not in STOP_WORDS]


class KeywordIndex:
    """BM25 over the CI cards (rank-bm25's default settings)."""

    def __init__(self, documents: list[dict]):
        self.ids = [d["id"] for d in documents]
        self.bm25 = BM25Okapi([tokenize(d["text"]) for d in documents])

    def search(self, question: str, k: int = 10) -> list[str]:
        """The k best-matching CI ids, best first (ties broken by id)."""
        scores = self.bm25.get_scores(tokenize(question))
        ranked = sorted(range(len(self.ids)), key=lambda i: (-scores[i], self.ids[i]))
        return [self.ids[i] for i in ranked[:k]]


def rrf(rankings: list[list[str]], weights: list[float] | tuple[float, ...] | None = None, k: int = 60) -> list[str]:
    """Weighted Reciprocal Rank Fusion: a CI at position r in a ranking gets weight / (k + r).

    Scores add up across rankings; best first, ties broken by id.
    rrf([["A", "B"], ["B", "C"]]) -> ["B", "A", "C"]
    """
    weights = weights or [1.0] * len(rankings)
    if len(weights) != len(rankings):
        raise ValueError("give one weight per ranking")
    scores: dict[str, float] = {}
    for ranking, weight in zip(rankings, weights):
        for position, ci in enumerate(ranking, start=1):
            scores[ci] = scores.get(ci, 0.0) + weight / (k + position)
    return sorted(scores, key=lambda ci: (-scores[ci], ci))


def hybrid(question: str, vector_index, keyword_index: KeywordIndex, k: int = 10,
           weights=HYBRID_WEIGHTS, depth: int = DEPTH) -> list[str]:
    """Top k after fusing the vector and keyword rankings (70/30 by default)."""
    rankings = [vector_index.search(question, k=depth), keyword_index.search(question, k=depth)]
    return rrf(rankings, weights)[:k]
