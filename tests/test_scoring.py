"""Tests for the retrieval scorer (Level 2, #14)."""

import pytest

from cmdb_graph_rag.scoring import score_question, summarise


def q(id, type, answer, style="clean"):
    return {"id": id, "type": type, "style": style, "answer_ids": answer}


def test_lookup_ranked_first():
    row = score_question(q("E01", "lookup", ["a"]), ["a", "b", "c"])
    assert (row["recall@10"], row["recall@n"], row["rr"]) == (1.0, 1.0, 1.0)


def test_lookup_ranked_third():
    row = score_question(q("E01", "lookup", ["a"]), ["x", "y", "a"])
    assert (row["recall@10"], row["recall@n"]) == (1.0, 0.0)
    assert row["rr"] == pytest.approx(1 / 3)


def test_lookup_missed():
    row = score_question(q("E01", "lookup", ["a"]), [f"x{i}" for i in range(20)] + ["a"])
    assert (row["recall@10"], row["rr"]) == (0.0, 0.0)


def test_lookup_on_a_duplicate_name_counts_either_record():
    row = score_question(q("E08", "lookup", ["a", "b"]), ["b", "x", "a"])
    assert row["rr"] == 1.0


def test_set_answer_uses_both_cutoffs():
    ranked = ["a", "x", "b", "y", "c"]
    row = score_question(q("E09", "impact", ["a", "b", "c", "d"]), ranked)
    assert row["recall@10"] == 0.75
    assert row["recall@n"] == 0.5  # top 4 holds a and b
    assert "rr" not in row


def test_big_answer_can_score_full_at_n():
    answer = [f"h{i}" for i in range(61)]
    row = score_question(q("M10", "counting", answer, "messy"), answer)
    assert row["recall@n"] == 1.0
    assert row["recall@10"] == pytest.approx(10 / 61)


def test_empty_answer_is_reported_not_scored():
    row = score_question(q("E16", "impact", []), ["a", "b"])
    assert row["empty_answer"] is True
    assert "recall@10" not in row


def test_summary_by_type_and_style():
    rows = [
        score_question(q("E01", "lookup", ["a"]), ["a"]),
        score_question(q("M07", "lookup", ["a"], "messy"), ["x", "a"]),
        score_question(q("E09", "impact", ["a", "b"]), ["a", "x"]),
        score_question(q("E16", "impact", []), ["a"]),
    ]
    s = summarise(rows)
    assert s["all"] == {"questions": 4, "scored": 3, "recall@10": 0.833, "recall@n": 0.5, "mrr": 0.75}
    assert s["impact"]["questions"] == 2 and s["impact"]["scored"] == 1
    assert s["messy"]["recall@n"] == 0.0
    assert "root_cause" not in s
