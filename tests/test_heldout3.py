"""Tests that held-out set 3 stays held out (#40): a blind test of the whole pipeline."""

import json
import sys
from collections import Counter
from pathlib import Path

import networkx as nx

from cmdb_graph_rag.cmdb import load_graph, read_jsonl
from cmdb_graph_rag.exam import dependency_graph
from cmdb_graph_rag.heldout import SYSTEM_FILES, rules_fingerprint

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_heldout3 import build, used  # noqa: E402

DATA = ROOT / "data"
SLOTS = read_jsonl(DATA / "heldout3_slots.jsonl")


def test_same_mix_as_sets_1_and_2():
    assert Counter(q["type"] for q in SLOTS) == Counter(q["type"] for q in read_jsonl(DATA / "heldout2_slots.jsonl"))


def test_nothing_reused_from_any_earlier_question():
    earlier = used()
    targets = [q["target"] for q in SLOTS if q.get("target")]
    assert len(set(targets)) == 8 and not set(targets) & {q.get("target") for q in earlier}
    walked = [q["answer_ids"] for q in earlier if q["type"] in ("impact", "root_cause")]
    assert not [q for q in SLOTS if q["type"] in ("impact", "root_cause") and q["answer_ids"] in walked]
    counted = [q["filters"] for q in earlier if q["type"] == "counting"]
    assert not [q for q in SLOTS if q["type"] == "counting" and q["filters"] in counted]


def test_sealed_slots_match_the_seed():
    assert SLOTS == build()


def test_walk_answers_agree_with_networkx():
    graph = load_graph(DATA)
    deps = dependency_graph(graph)
    for q in SLOTS:
        if q["type"] in ("impact", "root_cause"):
            reached = (nx.ancestors if q["type"] == "impact" else nx.descendants)(deps, q["target"])
            assert q["answer_ids"] == sorted(i for i in reached if graph.nodes[i]["class"] == q["answer_class"])


def test_system_has_not_changed_since_sealing():
    """Reader, clarifying rules and graph walk are frozen until set 3 is scored. Delete after that run is merged."""
    sealed = json.loads((DATA / "heldout3_system.json").read_text(encoding="utf-8"))
    assert sealed["files"] == SYSTEM_FILES and rules_fingerprint(SYSTEM_FILES) == sealed["sha256"]


def test_the_system_never_reads_held_out_files():
    for f in SYSTEM_FILES:
        assert "heldout" not in (ROOT / "src" / "cmdb_graph_rag" / f).read_text(encoding="utf-8")


def test_wording_covers_all_ten():
    texts = json.loads((DATA / "heldout3_wording.json").read_text(encoding="utf-8"))
    assert sorted(k for k in texts if not k.startswith("_")) == [q["id"] for q in SLOTS]
