"""Tests for depends_on(), written before the code (red first, then green).

Run:  uv run pytest tests/test_depends_on.py
"""

from pathlib import Path

import networkx as nx
import pytest

from cmdb_graph_rag.cmdb import load_graph, read_jsonl
from cmdb_graph_rag.exam import dependency_graph
from cmdb_graph_rag.impact import depends_on

DATA = Path(__file__).resolve().parents[1] / "data"


def make_graph(*edges, isolated=()):
    graph = nx.DiGraph()
    for source, rel_type, target in edges:
        graph.add_edge(source, target, type=rel_type)
    graph.add_nodes_from(isolated)
    return graph


@pytest.fixture
def toy():
    """The same 6-node stack as the impacted_by tests.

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


def test_returns_a_set(toy):
    assert isinstance(depends_on(toy, "vm"), set)


def test_single_hop(toy):
    assert depends_on(toy, "vm") == {"esx"}


def test_multi_hop_chain(toy):
    assert depends_on(toy, "server") == {"vm", "esx"}


def test_diamond_reaches_everything_once(toy):
    # app needs server and db; both sit on the same vm.
    assert depends_on(toy, "app") == {"server", "db", "vm", "esx"}


def test_whole_stack_below_the_service(toy):
    assert depends_on(toy, "service") == {"app", "server", "db", "vm", "esx"}


def test_direction_is_upstream_only(toy):
    # The physical host needs nothing. What needs the host is NOT the answer.
    assert depends_on(toy, "esx") == set()


def test_start_ci_is_not_in_its_own_answer(toy):
    assert "app" not in depends_on(toy, "app")


def test_orphan_depends_on_nothing():
    graph = make_graph(("app", "runs_on", "server"), isolated=["legacy-ftp"])
    assert depends_on(graph, "legacy-ftp") == set()


def test_loop_ends_and_finds_everyone():
    graph = make_graph(
        ("a", "depends_on", "b"),
        ("b", "depends_on", "c"),
        ("c", "depends_on", "a"),
        ("c", "hosted_on", "vm"),
    )
    assert depends_on(graph, "a") == {"b", "c", "vm"}


def test_peer_links_are_not_followed():
    # rt1 and rt2 are a redundant pair; the switch uplinks to rt1 only.
    graph = make_graph(
        ("switch", "uplinks_to", "rt1"),
        ("rt1", "connects_to", "rt2"),
    )
    assert depends_on(graph, "switch") == {"rt1"}


# --- the real CMDB ----------------------------------------------------------------

@pytest.fixture(scope="module")
def cmdb():
    return load_graph(DATA)


@pytest.fixture(scope="module")
def exam():
    return {q["id"]: q for q in read_jsonl(DATA / "exam.jsonl")}


@pytest.mark.parametrize("question_id", ["E17", "E20", "M04", "M06"])
def test_exam_root_cause_questions(cmdb, exam, question_id):
    """E17 storage, E20 21 network devices, M04 and M06 your messy ones."""
    q = exam[question_id]
    found = depends_on(cmdb, q["target"])
    assert sorted(i for i in found if cmdb.nodes[i]["class"] == q["answer_class"]) == q["answer_ids"]


def test_matches_networkx_for_every_ci(cmdb):
    """The final check: your walk agrees with NetworkX's own descendants() on all 250 CIs."""
    deps = dependency_graph(cmdb)
    for ci in cmdb.nodes:
        assert depends_on(cmdb, ci) == nx.descendants(deps, ci), cmdb.nodes[ci]["name"]
