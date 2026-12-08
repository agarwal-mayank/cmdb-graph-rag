"""Checks on the exam: right mix, answers computed from the graph, nothing leaks from the hidden file."""

import json
from collections import Counter
from pathlib import Path

import pytest

from cmdb_graph_rag.cmdb import load_graph, read_jsonl
from cmdb_graph_rag.exam import affected_by, build_exam, dependency_graph, depends_on, fill_messy, touches_hidden

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


@pytest.fixture(scope="module")
def graph():
    return load_graph(DATA)


@pytest.fixture(scope="module")
def built(graph):
    hidden = read_jsonl(DATA / "hidden_relationships.jsonl")
    mess = json.loads((DATA / "mess_manifest.json").read_text(encoding="utf-8"))["mess"]
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA / "groups.jsonl")}
    wording = json.loads((DATA / "exam_messy_wording.json").read_text(encoding="utf-8"))
    questions, slots = build_exam(graph, hidden, mess, groups)
    return questions, fill_messy(slots, wording)


@pytest.fixture(scope="module")
def full_exam():
    return read_jsonl(DATA / "exam.jsonl")


@pytest.fixture(scope="module")
def exam(full_exam):
    return [q for q in full_exam if q["style"] == "clean"]


@pytest.fixture(scope="module")
def slots(full_exam):
    return [q for q in full_exam if q["style"] == "messy"]


def test_thirty_drafted_questions_in_the_planned_mix(exam):
    assert len(exam) == 30
    assert Counter(q["type"] for q in exam) == {"lookup": 8, "impact": 8, "root_cause": 7, "counting": 7}
    assert [q["id"] for q in exam] == [f"E{i:02d}" for i in range(1, 31)]


def test_forty_questions_frozen(full_exam):
    assert len(full_exam) == 40
    assert Counter(q["type"] for q in full_exam) == {"lookup": 10, "impact": 11, "root_cause": 10, "counting": 9}


def test_ten_messy_questions_written_by_mayank(slots):
    assert [s["id"] for s in slots] == [f"M{i:02d}" for i in range(1, 11)]
    assert Counter(s["type"] for s in slots) == {"impact": 3, "root_cause": 3, "lookup": 2, "counting": 2}
    for s in slots:
        assert s["written_by"] == "Mayank" and s["question"] and s["template"]
        assert s["question"] != s["template"]


def test_messy_wording_is_missing_a_slot_fails():
    with pytest.raises(ValueError):
        fill_messy([{"id": "M01"}], {})


def test_question_targets_are_all_different(exam, slots):
    targets = [q["target"] for q in exam + slots if "target" in q]
    assert len(targets) == len(set(targets))


def test_every_answer_id_exists_in_the_cmdb(exam, slots, graph):
    for q in exam + slots:
        assert all(graph.has_node(i) for i in q["answer_ids"]), q["id"]


def test_answers_are_recomputed_from_the_graph(exam, slots, graph):
    """An independent re-check with NetworkX, so a hand edit to exam.jsonl would be caught."""
    deps = dependency_graph(graph)
    for q in exam + slots:
        if q["type"] == "impact":
            found = affected_by(deps, q["target"])
        elif q["type"] == "root_cause":
            found = depends_on(deps, q["target"])
        else:
            continue
        expected = sorted(i for i in found if graph.nodes[i]["class"] == q["answer_class"])
        assert q["answer_ids"] == expected, q["id"]
        assert q["answer_value"] == len(expected)


def test_counting_answers_match_their_filters(exam, slots, graph):
    for q in exam + slots:
        if q["type"] == "counting":
            ids = [i for i, d in graph.nodes(data=True) if all(d.get(k) == v for k, v in q["filters"].items())]
            assert q["answer_value"] == len(ids), q["id"]


def test_no_answer_depends_on_a_hidden_relationship(exam, slots, graph):
    hidden = read_jsonl(DATA / "hidden_relationships.jsonl")
    deps = dependency_graph(graph)
    full = deps.copy()
    full.add_edges_from((r["source"], r["target"]) for r in hidden)
    for q in exam + slots:
        assert not touches_hidden(full, deps, graph, q), q["id"]


def test_the_exam_hits_the_planted_mess(exam):
    warnings = " ".join(w for q in exam for w in q["warnings"])
    assert "stale owner" in warnings
    assert "ambiguous name" in warnings
    assert "stale record" in warnings
    assert "similar name" in warnings
    assert any(q["answer_value"] == "not recorded" for q in exam)                     # missing owner
    assert any(q["type"] == "impact" and q["answer_ids"] == [] for q in exam)          # an orphan
    names = {q["question"] for q in exam}
    assert any("Tessory Scan" in n for n in names)                                     # the loop


def test_impact_walk_is_not_trapped_by_the_loop(graph):
    deps = dependency_graph(graph)
    scan = next(i for i, d in graph.nodes(data=True) if d["name"] == "Tessory Scan")
    affected = {graph.nodes[i]["name"] for i in affected_by(deps, scan)}
    assert {"Tessory WMS", "Quill Dock", "Run Warehouses"} <= affected
    assert "Tessory Scan" not in affected


def test_peer_links_are_not_walked(graph):
    deps = dependency_graph(graph)
    assert deps.number_of_edges() == sum(1 for *_, t in graph.edges(data="type") if t != "connects_to")


def test_committed_exam_matches_the_builder(built, full_exam):
    questions, messy = built
    assert questions + messy == full_exam

