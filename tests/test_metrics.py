"""Tests for recall_at_k, written before the code (red first, then green).

Run:  uv run pytest tests/test_metrics.py
"""

import pytest

from cmdb_graph_rag.metrics import recall_at_k


def test_all_found():
    assert recall_at_k(["a", "b", "c"], ["a", "b"], k=3) == 1.0


def test_none_found():
    assert recall_at_k(["x", "y", "z"], ["a", "b"], k=3) == 0.0


def test_partly_found():
    assert recall_at_k(["a", "x", "b", "y"], ["a", "b", "c", "d"], k=4) == 0.5


def test_only_the_top_k_count():
    # "b" is found, but at rank 3, outside the top 2.
    assert recall_at_k(["a", "x", "b"], ["a", "b"], k=2) == 0.5


def test_order_of_the_answer_does_not_matter():
    assert recall_at_k(["a", "b"], ["b", "a"], k=2) == 1.0


def test_k_larger_than_the_results():
    assert recall_at_k(["a"], ["a", "b"], k=10) == 0.5


def test_a_duplicate_result_counts_once():
    assert recall_at_k(["a", "a", "a"], ["a", "b"], k=3) == 0.5


def test_returns_a_float():
    assert isinstance(recall_at_k(["a"], ["a"], k=1), float)


def test_empty_answer_is_a_mistake():
    with pytest.raises(ValueError):
        recall_at_k(["a"], [], k=1)


def test_big_answer_small_k():
    # Like exam question M10: 61 hosts, but only 10 results looked at. The best possible score is 10/61.
    answer = [f"host{i}" for i in range(61)]
    assert recall_at_k(answer, answer, k=10) == pytest.approx(10 / 61)
