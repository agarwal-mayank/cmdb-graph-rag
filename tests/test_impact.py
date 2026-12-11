"""Tests for impacted_by(), written before the code (red first, then green).

Run:  uv run pytest tests/test_impact.py
"""

import json
from pathlib import Path

import networkx as nx
import pytest

from cmdb_graph_rag.cmdb import load_graph, read_jsonl
from cmdb_graph_rag.exam import dependency_graph
from cmdb_graph_rag.impact import impacted_by

DATA = Path(__file__).resolve().parents[1] / "data"


def make_graph(*edges, isolated=()):
    """Build a small graph from (needs, type, needed) triples."""
    graph = nx.DiGraph()
    for source, rel_type, target in edges:
        graph.add_edge(source, target, type=rel_type)
    graph.add_nodes_from(isolated)
    return graph


@pytest.fixture
def toy():
    """The 6-node example: a service, an app with a server and a database, both on one VM, on one physical host.

        service --depends_on--> app --runs_on----> server --hosted_on--> vm --hosted_on--> esx
                                 \\--depends_on--> db -----hosted_on--/
    """
    return make_graph(
        ("service", "depends_on", "app"),
        ("app", "runs_on", "server"),
        ("app", "depends_on", "db"),
        ("server", "hosted_on", "vm"),
        ("db", "hosted_on", "vm"),
        ("vm", "hosted_on", "esx"),
    )


# --- the rules, one at a time -------------------------------------------------

def test_returns_a_set(toy):
    assert isinstance(impacted_by(toy, "app"), set)


def test_single_hop(toy):
    assert impacted_by(toy, "app") == {"service"}


def test_multi_hop_chain(toy):
    assert impacted_by(toy, "server") == {"app", "service"}


def test_diamond_reaches_everything_once(toy):
    # server and db both sit on the vm, and both lead back to app: app must still appear once.
    assert impacted_by(toy, "vm") == {"server", "db", "app", "service"}


def test_whole_stack_above_the_physical_host(toy):
    assert impacted_by(toy, "esx") == {"vm", "server", "db", "app", "service"}


def test_direction_is_downstream_only(toy):
    # Nothing needs the service, so nothing is impacted. What the service needs is NOT the answer.
    assert impacted_by(toy, "service") == set()


def test_start_ci_is_not_in_its_own_answer(toy):
    assert "vm" not in impacted_by(toy, "vm")


def test_orphan_impacts_nothing():
    graph = make_graph(("app", "runs_on", "server"), isolated=["legacy-ftp"])
    assert impacted_by(graph, "legacy-ftp") == set()


def test_loop_ends_and_finds_everyone():
    # a needs b, b needs c, c needs a: a loop. The service needs a.
    graph = make_graph(
        ("service", "depends_on", "a"),
        ("a", "depends_on", "b"),
        ("b", "depends_on", "c"),
        ("c", "depends_on", "a"),
    )
    assert impacted_by(graph, "b") == {"a", "c", "service"}


def test_peer_links_are_not_followed():
    # rt1 and rt2 are a redundant pair. The switch uplinks to rt2 only.
    graph = make_graph(
        ("switch", "uplinks_to", "rt2"),
        ("rt1", "connects_to", "rt2"),
    )
    assert impacted_by(graph, "rt2") == {"switch"}


def test_retired_cis_are_still_returned(toy):
    toy.nodes["server"]["status"] = "retired"
    assert "server" in impacted_by(toy, "vm")


# --- the real CMDB ----------------------------------------------------------------

@pytest.fixture(scope="module")
def cmdb():
    return load_graph(DATA)


@pytest.fixture(scope="module")
def exam():
    return {q["id"]: q for q in read_jsonl(DATA / "exam.jsonl")}


def of_class(graph, ids, cls):
    return sorted(i for i in ids if graph.nodes[i]["class"] == cls)


@pytest.mark.parametrize("question_id", ["E10", "E15", "E16", "M03"])
def test_exam_impact_questions(cmdb, exam, question_id):
    """E10 telematics-db-prod, E15 the loop, E16 an orphan, M03 your billing reports question."""
    q = exam[question_id]
    found = impacted_by(cmdb, q["target"])
    assert of_class(cmdb, found, q["answer_class"]) == q["answer_ids"]


def test_matches_networkx_for_every_ci(cmdb):
    """The final check: your BFS agrees with NetworkX's own ancestors() on all 250 CIs."""
    deps = dependency_graph(cmdb)
    for ci in cmdb.nodes:
        assert impacted_by(cmdb, ci) == nx.ancestors(deps, ci), cmdb.nodes[ci]["name"]
