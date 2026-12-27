"""Tests that held-out set 2 stays held out (#34): a blind test for the Haiku reader."""

import json
from collections import Counter
from pathlib import Path

import networkx as nx

from cmdb_graph_rag.cmdb import load_graph, read_jsonl
from cmdb_graph_rag.exam import dependency_graph
from cmdb_graph_rag.heldout import HELDOUT2_IMPACT_CLASSES, HELDOUT2_SEED, READER_FILES, build_slots, rules_fingerprint

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SLOTS = read_jsonl(DATA / "heldout2_slots.jsonl")
EXAM = read_jsonl(DATA / "exam.jsonl")
SET1 = read_jsonl(DATA / "heldout_slots.jsonl")


def test_same_mix_as_set_1():
    assert Counter(q["type"] for q in SLOTS) == Counter(q["type"] for q in SET1)


def test_nothing_reused_from_the_exam_or_set_1():
    targets = [q["target"] for q in SLOTS if q.get("target")]
    assert len(set(targets)) == 8
    assert not set(targets) & {q.get("target") for q in EXAM + SET1}
    earlier_answers = [q["answer_ids"] for q in EXAM + SET1 if q["type"] in ("impact", "root_cause")]
    assert not [q for q in SLOTS if q["type"] in ("impact", "root_cause") and q["answer_ids"] in earlier_answers]
    earlier_filters = [q["filters"] for q in EXAM + SET1 if q["type"] == "counting"]
    assert not [q for q in SLOTS if q["type"] == "counting" and q["filters"] in earlier_filters]


def test_sealed_slots_match_the_seed():
    mess = json.loads((DATA / "mess_manifest.json").read_text(encoding="utf-8"))["mess"]
    groups = {g["name"]: g["active"] for g in read_jsonl(DATA / "groups.jsonl")}
    assert SLOTS == build_slots(load_graph(DATA), read_jsonl(DATA / "hidden_relationships.jsonl"), mess, groups,
                                EXAM, seed=HELDOUT2_SEED, earlier=SET1 + EXAM, prefix="H2-",
                                impact_classes=HELDOUT2_IMPACT_CLASSES)


def test_walk_answers_agree_with_networkx():
    graph = load_graph(DATA)
    deps = dependency_graph(graph)
    for q in SLOTS:
        if q["type"] in ("impact", "root_cause"):
            reached = (nx.ancestors if q["type"] == "impact" else nx.descendants)(deps, q["target"])
            assert q["answer_ids"] == sorted(i for i in reached if graph.nodes[i]["class"] == q["answer_class"])


def test_reader_has_not_changed_since_sealing():
    """Haiku's instructions and schema are frozen until set 2 is scored. Delete this test after that run is merged."""
    sealed = json.loads((DATA / "heldout2_reader.json").read_text(encoding="utf-8"))
    assert sealed["files"] == READER_FILES
    assert rules_fingerprint(READER_FILES) == sealed["sha256"]


def test_the_reader_never_reads_held_out_files():
    for f in [*READER_FILES, "graph_search.py"]:
        assert "heldout" not in (ROOT / "src" / "cmdb_graph_rag" / f).read_text(encoding="utf-8")


def test_both_wordings_cover_all_ten_and_the_clarified_copy_only_adds():
    texts = [json.loads((DATA / f).read_text(encoding="utf-8")) for f in ("heldout2_wording.json", "heldout2_wording_clarified.json")]
    ids = [q["id"] for q in SLOTS]
    for t in texts:
        assert sorted(k for k in t if not k.startswith("_")) == ids
    as_written, clarified = texts
    changed = [k for k in ids if as_written[k] != clarified[k]]
    assert changed == ["H2-01", "H2-04", "H2-05", "H2-06"]
    for k in ("H2-04", "H2-05", "H2-06"):
        assert clarified[k].startswith(as_written[k])  # only a clause added at the end
