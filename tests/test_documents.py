"""Tests for the CI text documents (Level 2, #12)."""

import json
from pathlib import Path

import pytest

from cmdb_graph_rag.cmdb import load_graph
from cmdb_graph_rag.documents import build_documents, ci_to_text

DATA = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="module")
def graph():
    return load_graph(DATA)


def by_name(graph, name):
    return next(n for n, a in graph.nodes(data=True) if a["name"] == name)


def test_one_document_per_ci(graph):
    docs = build_documents(graph)
    assert len(docs) == len(graph) == 250
    assert len({d["id"] for d in docs}) == 250


def test_app_lists_both_directions(graph):
    text = ci_to_text(graph, by_name(graph, "Quill Routes"))
    assert text.startswith("Quill Routes is an in-house application.")
    assert "Depends on: Halvane Telematics, routeplan-db-prod." in text
    assert "Depended on by: Plan Delivery Routes." in text
    assert "Runs on: routeplan-app-01." in text


def test_saas_app_names_vendor_and_has_no_servers(graph):
    text = ci_to_text(graph, by_name(graph, "Callwick Cases"))
    assert "is a SaaS application from Callwick." in text
    assert "Runs on" not in text


def test_orphan_has_no_relationship_lines(graph):
    text = ci_to_text(graph, by_name(graph, "legacy-ftp-01"))
    assert text.startswith("legacy-ftp-01 is an app server in North DC.")
    assert ":" not in text.split("Support group:")[1]


def test_peer_links_are_written_as_peers(graph):
    ci = next(u for u, v, t in graph.edges(data="type") if t == "connects_to")
    assert "Peer link with:" in ci_to_text(graph, ci)


def test_missing_owner_is_said_plainly(graph):
    ci = next(n for n, a in graph.nodes(data=True) if not a["owner_group"])
    assert "Owner group: no owner recorded." in ci_to_text(graph, ci)


def test_hidden_relationships_are_not_written(graph):
    for line in (DATA / "hidden_relationships.jsonl").read_text(encoding="utf-8").splitlines():
        rel = json.loads(line)
        target = graph.nodes[rel["target"]]["name"]
        assert target not in ci_to_text(graph, rel["source"]), rel


def test_committed_documents_are_up_to_date(graph):
    committed = [json.loads(line) for line in (DATA / "ci_documents.jsonl").read_text(encoding="utf-8").splitlines()]
    assert committed == build_documents(graph)
