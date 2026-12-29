"""Tests for the faithfulness check (Level 5). Written first: they fail until path_is_real is filled in."""

import networkx as nx

from cmdb_graph_rag.cite import path_is_real


def graph():
    g = nx.DiGraph()
    g.add_edge("SVC", "APP", type="depends_on")   # the service needs the app
    g.add_edge("APP", "DB", type="depends_on")    # the app needs the database
    g.add_edge("DB", "SAN", type="stores_on")     # the database stores data on the array
    g.add_edge("LB1", "LB2", type="connects_to")  # a peer link: not a dependency
    return g


def test_a_real_path_is_real():
    assert path_is_real(graph(), ["SVC", "APP", "DB", "SAN"])


def test_one_real_ci_is_a_path_of_one():
    assert path_is_real(graph(), ["DB"])


def test_an_empty_path_is_not_real():
    assert not path_is_real(graph(), [])


def test_a_made_up_ci_fails():
    assert not path_is_real(graph(), ["SVC", "APP", "GHOST"])


def test_a_skipped_step_fails():  # SVC doesn't link to DB directly
    assert not path_is_real(graph(), ["SVC", "DB"])


def test_the_wrong_direction_fails():  # the database doesn't depend on the app
    assert not path_is_real(graph(), ["DB", "APP"])


def test_a_peer_link_does_not_count():
    assert not path_is_real(graph(), ["LB1", "LB2"])
