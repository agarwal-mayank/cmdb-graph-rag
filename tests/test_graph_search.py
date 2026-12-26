"""Tests for answering by walking the graph (Level 3, #23), on a small hand-made CMDB."""

import networkx as nx
import pytest

from cmdb_graph_rag.graph_search import answer

GROUPS = {"Ops": True, "Old Team": False}


@pytest.fixture
def graph():
    g = nx.DiGraph()
    for ci, name, cls, extra in [
        ("S1", "Ship Goods", "business_service", {}),
        ("A1", "Parcel App", "application", {"owner_group": "Old Team"}),
        ("D1", "parcel-db-prod", "database", {"owner_group": None}),
        ("H1", "host-one", "host", {}),
        ("H2", "host-one", "host", {"location": "South DC"}),
        ("O1", "lonely-ftp-01", "app_server", {}),
        ("R1", "retired-web-01", "app_server", {"status": "retired"}),
    ]:
        g.add_node(ci, **{"name": name, "class": cls, "status": "operational", "owner_group": "Ops",
                          "location": "North DC", **extra})
    for a, t, b in [("S1", "depends_on", "A1"), ("A1", "depends_on", "D1"), ("D1", "hosted_on", "H1"), ("A1", "runs_on", "R1")]:
        g.add_edge(a, b, type=t)
    return g


def test_impact_is_filtered_to_the_class(graph):
    r = answer("If parcel-db-prod fails, which business services are affected?", graph, GROUPS)
    assert (r["status"], r["ids"], r["value"]) == ("ok", ["S1"], 1)


def test_root_cause(graph):
    assert answer("Which databases does Ship Goods depend on?", graph, GROUPS)["ids"] == ["D1"]


def test_lookup_reads_the_record(graph):
    r = answer("Where is parcel-db-prod located?", graph, GROUPS)
    assert (r["ids"], r["value"]) == (["D1"], "North DC")


def test_missing_value_is_said_plainly(graph):
    assert answer("Which group owns parcel-db-prod?", graph, GROUPS)["value"] == "not recorded"


def test_counting_returns_a_number(graph):
    r = answer("How many hosts in South DC?", graph, GROUPS)
    assert (r["ids"], r["value"]) == (["H2"], 1)


def test_nothing_affected_is_a_real_answer(graph):
    r = answer("If lonely-ftp-01 fails, which business services are affected?", graph, GROUPS)
    assert (r["status"], r["ids"], r["value"]) == ("ok", [], 0)


def test_unknown_ci_is_not_the_same_as_nothing_affected(graph):
    r = answer("If zzz fails, which business services are affected?", graph, GROUPS)
    assert (r["status"], r["value"]) == ("ci_not_found", None)


def test_duplicate_name_reports_every_value_with_a_warning(graph):
    r = answer("Where is host-one located?", graph, GROUPS)
    assert r["value"] == "North DC / South DC"
    assert any("ambiguous" in w for w in r["warnings"])


def test_stale_owner_and_retired_warnings(graph):
    r = answer("Which app servers does Parcel App depend on?", graph, GROUPS)
    assert r["ids"] == ["R1"]
    assert any("stale owner" in w for w in r["warnings"])
    assert any("retired" in w for w in r["warnings"])


def test_a_given_intent_overrides_the_rules(graph):
    intent = {"type": "impact", "answer_class": "application", "attribute": None, "filters": None}
    assert answer("tell me about parcel-db-prod", graph, GROUPS, intent=intent)["ids"] == ["A1"]
