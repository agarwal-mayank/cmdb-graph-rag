"""Tests for the Haiku reader (#32), with a fake model: no API calls, no key needed."""

import json
from types import SimpleNamespace

import networkx as nx
import pytest

from cmdb_graph_rag.graph_search import answer
from cmdb_graph_rag.reader import MODEL, SCHEMA, build_request, read, to_intent

DOCS = [
    {"id": "S1", "text": "Ship Goods is a business service. Depends on: Parcel App."},
    {"id": "A1", "text": "Parcel App is an application. Depends on: parcel-db-prod."},
    {"id": "D1", "text": "parcel-db-prod is a database. Depended on by: Parcel App."},
]
NO_FILTERS = {f: None for f in SCHEMA["properties"]["filters"]["required"]}


@pytest.fixture
def graph():
    g = nx.DiGraph()
    for ci, name, cls in [("S1", "Ship Goods", "business_service"), ("A1", "Parcel App", "application"),
                          ("D1", "parcel-db-prod", "database")]:
        g.add_node(ci, name=name, **{"class": cls}, status="operational", owner_group="Ops", location="North DC")
    g.add_edge("S1", "A1", type="depends_on")
    g.add_edge("A1", "D1", type="depends_on")
    return g


def reply(**fields):
    base = {"ci_ids": [], "type": "lookup", "answer_class": None, "attribute": None,
            "filters": dict(NO_FILTERS), "unsure": False, "reason": ""}
    return {**base, **fields}


class FakeClient:
    """Records the request and answers with a fixed reply, like client.messages.create."""

    def __init__(self, data, stop_reason="end_turn"):
        self.data, self.stop_reason, self.requests = data, stop_reason, []
        self.messages = self

    def create(self, **kwargs):
        self.requests.append(kwargs)
        content = [SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=json.dumps(self.data))]
        return SimpleNamespace(stop_reason=self.stop_reason, content=content,
                               usage=SimpleNamespace(input_tokens=100, output_tokens=50))


def test_option_0_puts_every_card_in_the_cached_system_prompt():
    req = build_request("Is there any impact?", DOCS)
    assert req["model"] == MODEL == "claude-haiku-5-5"
    assert "temperature" not in req  # Haiku 5.5 rejects non-default sampling settings
    catalogue = req["system"][-1]
    assert catalogue["cache_control"] == {"type": "ephemeral"}
    assert all(d["id"] in catalogue["text"] for d in DOCS)
    assert req["messages"] == [{"role": "user", "content": "Question: Is there any impact?"}]


def test_shortlist_cards_go_in_the_user_turn_after_the_cache():
    req = build_request("Is there any impact?", DOCS, shortlist=["D1"])
    assert len(req["system"]) == 1 and "cache_control" in req["system"][0]
    user = req["messages"][0]["content"]
    assert "D1: parcel-db-prod" in user and "S1:" not in user


def test_schema_is_strict():
    assert SCHEMA["additionalProperties"] is False
    assert set(SCHEMA["required"]) == set(SCHEMA["properties"])


def test_impact_with_no_class_defaults_to_business_services(graph):
    r = to_intent(reply(ci_ids=["D1"], type="impact"), graph)
    assert r["ids"] == ["D1"]
    assert r["intent"] == {"type": "impact", "answer_class": "business_service", "attribute": None, "filters": None}


def test_ids_not_in_the_graph_or_shortlist_are_dropped(graph):
    r = to_intent(reply(ci_ids=["D1", "CI9999", "A1"], type="root_cause"), graph, allowed={"D1"})
    assert r["ids"] == ["D1"]
    assert len(r["warnings"]) == 2


def test_counting_keeps_only_the_filters_set(graph):
    filters = {**NO_FILTERS, "class": "database", "location": "North DC"}
    r = to_intent(reply(ci_ids=["D1"], type="counting", filters=filters), graph)
    assert r["ids"] == []
    assert r["intent"]["filters"] == {"class": "database", "location": "North DC"}


def test_virtual_false_is_a_filter_not_a_blank(graph):
    r = to_intent(reply(type="counting", filters={**NO_FILTERS, "class": "host", "virtual": False}), graph)
    assert r["intent"]["filters"] == {"class": "host", "virtual": False}


def test_lookup_drops_fields_that_do_not_apply(graph):
    r = to_intent(reply(ci_ids=["A1"], type="lookup", attribute="owner_group", answer_class="database"), graph)
    assert r["intent"] == {"type": "lookup", "answer_class": None, "attribute": "owner_group", "filters": None}


def test_read_then_walk_end_to_end(graph):
    client = FakeClient(reply(ci_ids=["D1"], type="impact", reason="the DB behind Parcel App"))
    reading = read("The parcel database is down, any impact?", graph, DOCS, client)
    r = answer("The parcel database is down, any impact?", graph, {"Ops": True},
               intent=reading["intent"], linked_ids=reading["ids"])
    assert (r["status"], r["ids"], r["method"]) == ("ok", ["S1"], "reader")
    assert len(client.requests) == 1


def test_an_unusable_reply_raises(graph):
    with pytest.raises(RuntimeError, match="schema_enforcement_failed"):
        read("anything", graph, DOCS, FakeClient(reply(), stop_reason="schema_enforcement_failed"))
