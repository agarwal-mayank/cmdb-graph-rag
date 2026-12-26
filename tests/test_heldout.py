"""Tests that the held-out exam stays held out (#30)."""

import json
from collections import Counter
from pathlib import Path

import networkx as nx

from cmdb_graph_rag.cmdb import load_graph, read_jsonl
from cmdb_graph_rag.exam import dependency_graph
from cmdb_graph_rag.heldout import RULE_FILES, apply_corrections, build_slots, rules_fingerprint

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SLOTS = read_jsonl(DATA / "heldout_slots.jsonl")


def test_mix_and_no_overlap_with_the_exam():
    assert Counter(q["type"] for q in SLOTS) == {"impact": 3, "root_cause": 3, "lookup": 2, "counting": 2}
    exam = read_jsonl(DATA / "exam.jsonl")
    targets = [q["target"] for q in SLOTS if q.get("target")]
    assert len(set(targets)) == 8
    assert not set(targets) & {q.get("target") for q in exam}
    assert not [q for q in SLOTS if q.get("filters") and q["filters"] in [e.get("filters") for e in exam]]


def test_sealed_slots_match_the_seed():
    mess = json.loads((DATA / "mess_manifest.json").read_text(encoding="utf-8"))["mess"]
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA / "groups.jsonl")}
    assert SLOTS == build_slots(load_graph(DATA), read_jsonl(DATA / "hidden_relationships.jsonl"), mess, groups,
                                read_jsonl(DATA / "exam.jsonl"))


def test_walk_answers_agree_with_networkx():
    graph = load_graph(DATA)
    deps = dependency_graph(graph)
    for q in SLOTS:
        if q["type"] in ("impact", "root_cause"):
            reached = (nx.ancestors if q["type"] == "impact" else nx.descendants)(deps, q["target"])
            assert q["answer_ids"] == sorted(i for i in reached if graph.nodes[i]["class"] == q["answer_class"])


def test_rules_have_not_changed_since_sealing():
    """Delete this test once the held-out run is merged and the rules may change again."""
    assert rules_fingerprint() == json.loads((DATA / "heldout_rules.json").read_text(encoding="utf-8"))["sha256"]


def test_the_rules_never_read_the_held_out_files():
    for f in [*RULE_FILES, "graph_search.py"]:
        assert "heldout" not in (ROOT / "src" / "cmdb_graph_rag" / f).read_text(encoding="utf-8")


def test_both_wordings_cover_all_ten_and_the_fixed_copy_only_adds():
    texts = [json.loads((DATA / f).read_text(encoding="utf-8")) for f in ("heldout_wording.json", "heldout_wording_clarified.json")]
    for t in texts:
        assert sorted(k for k in t if not k.startswith("_")) == [f"H{n:02d}" for n in range(1, 11)]
    as_written, clarified = texts
    assert [k for k in as_written if as_written[k] != clarified[k] and not k.startswith("_")] == \
        ["H01", "H03", "H04", "H05", "H06", "H07", "H09"]


def test_corrections_only_change_the_answer_and_match_the_graph():
    corrections = json.loads((DATA / "heldout_corrections.json").read_text(encoding="utf-8"))
    corrections.pop("_why")
    graph = load_graph(DATA)
    fixed = apply_corrections(SLOTS, corrections)
    for before, after in zip(SLOTS, fixed):
        changed = {k for k in after if before.get(k) != after[k]}
        if before["id"] in corrections:
            assert changed <= {"attribute", "answer_value", "corrected"}
            assert after["answer_value"] == graph.nodes[after["target"]][after["attribute"]]
        else:
            assert after == before
