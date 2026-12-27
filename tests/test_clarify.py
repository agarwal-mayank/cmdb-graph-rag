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


import networkx as nx  # noqa: E402

from cmdb_graph_rag.clarify import apply_click, question_text  # noqa: E402


def small_graph():
    g = nx.DiGraph()
    for i, name, loc in [("CI0248", "qf-blob-c-01", "Cloud Region A"), ("CI0249", "qf-blob-c-02", "Cloud Region A"),
                         ("CI0250", "qf-blob-c-03", "Cloud Region B")]:
        g.add_node(i, name=name, location=loc)
    return g


def test_buttons_use_names_and_offer_none_of_these():
    r = reading(ids=["CI0248", "CI0249", "CI0250"])
    ask, kind, options = needs_clarification(r)
    assert question_text(kind, options, r, small_graph())[1] == ["qf-blob-c-01", "qf-blob-c-02", "qf-blob-c-03", NONE_OF_THESE]


def test_clicking_a_ci_keeps_only_that_ci():
    r = reading(ids=["CI0248", "CI0249", "CI0250"])
    assert apply_click(r, "which_ci", "qf-blob-c-03", small_graph())["ids"] == ["CI0250"]


def test_none_of_these_gives_no_answer():
    assert apply_click(reading(ids=["CI0248", "CI0249"]), "which_ci", NONE_OF_THESE, small_graph()) is None


def test_narrowing_needs_one_ci_left():
    g = small_graph()
    r = reading(ids=["CI0248", "CI0249", "CI0250"])
    assert apply_click(r, "narrow", "Cloud Region B", g)["ids"] == ["CI0250"]
    assert apply_click(r, "narrow", "Cloud Region A", g) is None  # still two: no second follow-up


def test_choosing_a_kind_fills_the_blank():
    r = reading(type="root_cause", answer_class=None)
    assert apply_click(r, "which_kind", "databases", small_graph())["intent"]["answer_class"] == "database"
    switched = apply_click(r, "which_kind", "what it affects instead", small_graph())["intent"]
    assert (switched["type"], switched["answer_class"]) == ("impact", "business_service")


def twins_graph():
    g = nx.DiGraph()
    g.add_node("CI0137", name="qf-vm-n-006", environment="test", source="discovery", location="North DC")
    g.add_node("CI0194", name="qf-vm-n-006", environment="production", source="import", location="North DC")
    g.add_node("CI0199", name="qf-vm-n-007", environment="production", source="import", location="North DC")
    return g


def test_clashing_names_get_the_details_that_differ_and_a_warning():  # E08: the planted duplicate
    from cmdb_graph_rag.clarify import ci_labels
    labels, warnings = ci_labels(["CI0137", "CI0194", "CI0199"], twins_graph())
    assert labels == ["qf-vm-n-006 (test, discovery)", "qf-vm-n-006 (production, import)", "qf-vm-n-007"]
    assert warnings == ["possible duplicate: 2 CIs named qf-vm-n-006; the CMDB should be cleaned"]


def test_identical_twins_fall_back_to_the_id():
    from cmdb_graph_rag.clarify import ci_labels
    g = nx.DiGraph()
    g.add_node("CI0001", name="x", environment="production")
    g.add_node("CI0002", name="x", environment="production")
    assert ci_labels(["CI0001", "CI0002"], g)[0] == ["x (CI0001)", "x (CI0002)"]


def test_clicking_a_labelled_twin_keeps_only_that_one():
    r = reading(ids=["CI0137", "CI0194"])
    assert apply_click(r, "which_ci", "qf-vm-n-006 (production, import)", twins_graph())["ids"] == ["CI0194"]


def test_a_lookup_where_every_candidate_agrees_needs_no_question():
    from cmdb_graph_rag.clarify import candidates_agree
    r = {**reading(ids=["CI0137", "CI0194"], type="lookup", answer_class=None)}
    r["intent"]["attribute"] = "location"
    assert candidates_agree(r, twins_graph())  # both in North DC
    r["intent"]["attribute"] = "environment"
    assert not candidates_agree(r, twins_graph())  # test vs production: ask
    r = {**reading(ids=["CI0194", "CI0199"], type="lookup", answer_class=None)}
    r["intent"]["attribute"] = "location"
    assert not candidates_agree(r, twins_graph())  # different CIs, even in one place: ask


def test_two_blanks_go_on_one_screen():  # H04: "the dashboard ... can we do the rca?"
    from cmdb_graph_rag.clarify import one_screen
    r = reading(ids=["CI0012", "CI0042"], type="root_cause", answer_class=None)
    assert [k for k, _ in one_screen(r)] == ["which_ci", "which_kind"]


def test_one_blank_is_one_question_and_a_clear_question_none():
    from cmdb_graph_rag.clarify import one_screen
    assert [k for k, _ in one_screen(reading(type="root_cause", answer_class=None))] == ["which_kind"]
    assert one_screen(reading()) == []
