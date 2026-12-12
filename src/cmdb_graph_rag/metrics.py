"""Boss fight (#15): recall_at_k, how much of the right answer the search fetched.

Written by Mayank, test-first. The tests are in tests/test_metrics.py.
"""

from __future__ import annotations


def recall_at_k(ranked: list[str], answer_ids: list[str], k: int) -> float:
    """The share of the right CIs that appear in the first k search results, from 0.0 to 1.0.

    Example: the answer is 4 CIs and 3 of them are in the top 10, so recall@10 = 3 / 4 = 0.75.

    - Only the first k results count: `ranked[:k]`.
    - A CI listed twice in the results still counts once: sets help here.
    - "Found" means in both the top k and the answer: set intersection, `a & b`.
    - An empty answer has nothing to find, so it's a mistake upstream: raise a ValueError.
    """
    if not answer_ids:
        raise ValueError("no answer to find")     # 1: which error type?
    top_k = set(ranked[:k])              # 2: how many results count?
    answer = set(answer_ids)
    found = top_k & answer               # 3: symbol for "in both sets"
    return len(found) / len(answer)           # 4: divide by what?
