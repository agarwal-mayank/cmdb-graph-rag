"""Tests for the ask-back decision (#37). Written first: they fail until needs_clarification is filled in."""

from cmdb_graph_rag.clarify import KIND_OPTIONS, NARROW_BY, NONE_OF_THESE, needs_clarification


def reading(ids=("CI0001",), type="impact", answer_class="business_service", unsure=False):
    return {"ids": list(ids), "intent": {"type": type, "answer_class": answer_class, "attribute": None, "filters": None},
            "unsure": unsure, "reason": "", "warnings": []}


def test_a_clear_question_is_answered():
    assert needs_clarification(reading()) == (False, None, [])


def test_several_cis_fit_so_ask_which_one():  # H2-01: three cloud arrays
    assert needs_clarification(reading(ids=["CI0248", "CI0249", "CI0250"])) == (True, "which_ci", ["CI0248", "CI0249", "CI0250", NONE_OF_THESE])


def test_five_choices_are_listed():
    ids = [f"CI00{i:02d}" for i in range(10, 15)]
    assert needs_clarification(reading(ids=ids)) == (True, "which_ci", ids + [NONE_OF_THESE])


def test_more_than_five_narrows_down_first():  # two clicks, but nothing cut off at random
    ids = [f"CI00{i:02d}" for i in range(10, 18)]
    assert needs_clarification(reading(ids=ids)) == (True, "narrow", NARROW_BY)


def test_root_cause_without_a_kind_asks_which_kind():  # H2-05: "can we check the root cause?"
    assert needs_clarification(reading(type="root_cause", answer_class=None)) == (True, "which_kind", KIND_OPTIONS)


def test_root_cause_with_a_kind_is_answered():
    assert needs_clarification(reading(type="root_cause", answer_class="database")) == (False, None, [])


def test_unsure_alone_does_not_ask():  # "unsure" has no fixed meaning; logged, not a trigger
    assert needs_clarification(reading(ids=["CI0018"], unsure=True)) == (False, None, [])


def test_which_one_comes_before_which_kind():
    r = reading(ids=["CI0005", "CI0021"], type="root_cause", answer_class=None, unsure=True)
    assert needs_clarification(r)[1] == "which_ci"


def test_counting_never_asks_which_ci():  # counting has no CI ids
    assert needs_clarification(reading(ids=[], type="counting", answer_class=None)) == (False, None, [])
