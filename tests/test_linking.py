"""Tests for entity linking (Level 3, #20), on a small hand-made CMDB."""

import networkx as nx
import pytest

from cmdb_graph_rag.linking import fuzzy_score, link, words


@pytest.fixture
def graph():
    g = nx.DiGraph()
    for ci, name, cls in [
        ("S1", "Track a Parcel", "business_service"),
        ("A1", "Quill Routes", "application"),
        ("A2", "Quill Routes v2", "application"),
        ("A3", "Quorbit Mail Relay", "application"),
        ("D1", "trackportal-db-prod", "database"),
        ("D2", "booking-db-prod", "database"),
        ("D3", "booking_db_prod", "database"),
        ("V1", "qf-vm-n-006", "host"),
        ("V2", "qf-vm-n-006", "host"),
        ("ST2", "qf-san-n-02", "storage"),
        ("ST3", "qf-san-n-03", "storage"),
        ("X1", "mailgw-relay-01", "app_server"),
    ]:
        g.add_node(ci, name=name, **{"class": cls})
    return g


class FakeIndex:
    def search(self, question, k):
        return ["S1"]


def test_words_apply_site_synonyms_and_drop_leading_zeros():
    assert words("North DC SAN 02") == ["n", "dc", "san", "2"]
    assert words("qf-vm-n-006") == ["qf", "vm", "n", "6"]


def test_exact(graph):
    r = link("If Quill Routes fails, what breaks?", graph)
    assert (r["ids"], r["method"]) == (["A1"], "exact")


def test_longest_exact_name_wins(graph):
    assert link("Which databases does Quill Routes v2 depend on?", graph)["ids"] == ["A2"]


def test_normalised_name(graph):
    r = link("Who owns trackportal db prod?", graph)
    assert (r["ids"], r["method"]) == (["D1"], "normalised")


def test_duplicate_name_returns_both_with_a_warning(graph):
    r = link("Where is qf-vm-n-006 located?", graph)
    assert r["ids"] == ["V1", "V2"]
    assert r["warnings"] and "ambiguous" in r["warnings"][0]


def test_fuzzy_picks_the_right_number(graph):
    r = link("North DC SAN 02 is down", graph)
    assert (r["ids"], r["method"]) == (["ST2"], "fuzzy")


def test_short_words_alone_do_not_match(graph):
    # "n" and "02" match qf-san-n-02's short words, but no long word does.
    assert fuzzy_score(words("n 02"), "qf-san-n-02") == 0.0


def test_whole_words_beat_prefixes(graph):
    # "mail" only starts "mailgw"; Quorbit Mail Relay has both words whole.
    assert link("Which storage does Mail Relay need?", graph)["ids"] == ["A3"]


def test_a_class_word_steers_the_match(graph):
    # "Track a Parcel" matches more words, but "db" says a database is meant.
    assert link("where is track your parcel db located?", graph)["ids"] == ["D1"]


def test_vector_is_the_last_resort(graph):
    r = link("the page that shows deliveries is slow", graph, FakeIndex())
    assert (r["ids"], r["method"]) == (["S1"], "vector")


def test_nothing_found_without_an_index(graph):
    assert link("the page that shows deliveries is slow", graph)["ids"] == []
