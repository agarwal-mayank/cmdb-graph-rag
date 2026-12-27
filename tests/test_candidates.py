"""Tests for the shortlists (#32): BM25 keyword search, weighted RRF and the 70/30 hybrid."""

from cmdb_graph_rag.candidates import KeywordIndex, hybrid, rrf, tokenize

DOCS = [
    {"id": "CI1", "text": "inthub-db-prod is a database. Depended on by: Integration Hub."},
    {"id": "CI2", "text": "booking-db-prod is a database. Depended on by: QuillBook."},
    {"id": "CI3", "text": "Integration Hub is an application."},
    {"id": "CI4", "text": "qf-san-n-01 is a storage array in North DC."},
    {"id": "CI5", "text": "Track a Parcel is a business service."},
]
# BM25 needs a few cards: on a tiny corpus, a word in half the cards gets a negative weight.


class FixedIndex:
    """A stand-in vector index that always returns the same ranking."""

    def __init__(self, ranking):
        self.ranking = ranking

    def search(self, question, k=10):
        return self.ranking[:k]


def test_tokenize_splits_names_and_drops_stop_words():
    assert tokenize("If qf-san-n-01 fails, what is affected?") == ["qf", "san", "n", "01", "fails", "affected"]


def test_keyword_search_rewards_rare_words():
    # "booking" appears in one card only, "database" in two: the rare word decides.
    assert KeywordIndex(DOCS).search("the booking database", k=1) == ["CI2"]


def test_keyword_search_returns_k_with_ties_by_id():
    assert KeywordIndex(DOCS).search("nothing matches this", k=2) == ["CI1", "CI2"]


def test_keyword_search_finds_a_name_split_into_words():
    assert KeywordIndex(DOCS).search("san n 01 alarm", k=1) == ["CI4"]


def test_rrf_rewards_agreement():
    assert rrf([["A", "B"], ["B", "C"]]) == ["B", "A", "C"]


def test_rrf_weights_favour_the_stronger_ranking():
    # Each list puts a different CI first; the 0.7 list wins.
    assert rrf([["A", "B"], ["B", "A"]], weights=[0.7, 0.3])[0] == "A"
    assert rrf([["A", "B"], ["B", "A"]], weights=[0.3, 0.7])[0] == "B"


def test_rrf_needs_one_weight_per_ranking():
    import pytest
    with pytest.raises(ValueError):
        rrf([["A"], ["B"]], weights=[1.0])


def test_hybrid_weights_pick_between_the_two_rankings():
    vector = FixedIndex(["CI3", "CI2", "CI4", "CI5", "CI1"])  # meaning puts the app first, the db last
    keywords = KeywordIndex(DOCS)  # the name's rare word "inthub" puts CI1 first
    assert hybrid("inthub-db-prod", vector, keywords, k=5, weights=(1.0, 0.0)) == ["CI3", "CI2", "CI4", "CI5", "CI1"]
    assert hybrid("inthub-db-prod", vector, keywords, k=1, weights=(0.0, 1.0)) == ["CI1"]
    assert len(hybrid("inthub-db-prod", vector, keywords, k=2)) == 2
