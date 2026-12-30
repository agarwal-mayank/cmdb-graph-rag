"""Tests for Level 5 with a fake Haiku ($0): the evidence, and the check that catches made-up answers."""

import networkx as nx

from cmdb_graph_rag.answer import check, evidence


def graph():
    g = nx.DiGraph()
    for i, name, cls in [("S1", "Pay Suppliers", "business_service"), ("A1", "Ombrell Ledger", "application"),
                         ("D1", "ledger-db-prod", "database"), ("S2", "Bill Customers", "business_service")]:
        g.add_node(i, name=name, **{"class": cls})
    g.add_edge("S1", "A1", type="depends_on")
    g.add_edge("A1", "D1", type="depends_on")
    g.add_edge("S2", "A1", type="depends_on")
    return g


def result():  # "If ledger-db-prod fails, which business services are affected?"
    return {"status": "ok", "ids": ["S1", "S2"], "value": 2, "linked": ["D1"], "warnings": [],
            "intent": {"type": "impact", "answer_class": "business_service", "attribute": None, "filters": None}}


def faithful_reply():
    return {"answer": "2 business services are affected: Pay Suppliers and Bill Customers, both through Ombrell Ledger.",
            "claims": [{"text": "Pay Suppliers", "ci_ids": ["S1"], "path": ["S1", "A1", "D1"]},
                       {"text": "Bill Customers", "ci_ids": ["S2"], "path": ["S2", "A1", "D1"]}]}


def test_evidence_gives_each_answer_ci_a_real_path_in_edge_direction():
    ev = evidence("q", result(), graph())
    assert [c["path"] for c in ev["answer"]] == [["S1", "A1", "D1"], ["S2", "A1", "D1"]]
    assert ev["answer"][0]["path_names"] == "Pay Suppliers -> Ombrell Ledger -> ledger-db-prod"


def test_a_faithful_answer_passes():
    assert check(faithful_reply(), evidence("q", result(), graph()), graph())["faithful"]


def test_a_made_up_ci_fails():
    r = faithful_reply()
    r["claims"][0]["ci_ids"] = ["GHOST"]
    out = check(r, evidence("q", result(), graph()), graph())
    assert not out["faithful"] and "not in the evidence" in out["problems"][0]


def test_a_fake_link_fails():  # Pay Suppliers doesn't depend on the database directly
    r = faithful_reply()
    r["claims"][0]["path"] = ["S1", "D1"]
    assert not check(r, evidence("q", result(), graph()), graph())["faithful"]


def test_leaving_an_answer_ci_out_fails():
    r = faithful_reply()
    r["claims"] = r["claims"][:1]
    out = check(r, evidence("q", result(), graph()), graph())
    assert not out["faithful"] and out["covered"] == 0.5


def test_a_wrong_count_fails():
    r = faithful_reply()
    r["answer"] = r["answer"].replace("2 business", "3 business")
    assert not check(r, evidence("q", result(), graph()), graph())["faithful"]


def test_naming_a_ci_outside_the_evidence_in_the_text_fails():
    g = graph()
    g.add_node("X9", name="Quill Rates", **{"class": "application"})
    r = faithful_reply()
    r["answer"] += " Quill Rates may also be down."
    assert not check(r, evidence("q", result(), g), g)["faithful"]


def test_a_longer_name_is_not_also_read_as_its_prefix():  # "Quill Routes v2" is not "Quill Routes"
    g = graph()
    g.add_node("X1", name="Ombrell", **{"class": "application"})
    r = faithful_reply()
    assert check(r, evidence("q", result(), g), g)["faithful"]  # "Ombrell Ledger" doesn't count as "Ombrell"


def test_a_count_in_words_is_stated():
    r = faithful_reply()
    r["answer"] = r["answer"].replace("2 business", "Two business")
    assert check(r, evidence("q", result(), graph()), graph())["faithful"]
