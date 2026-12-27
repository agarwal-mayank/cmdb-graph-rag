"""Answer a question by walking the graph (Level 3, #23).

link() finds the CI, parse() reads what is being asked, then:
- impact: Mayank's impacted_by, kept to the answer class
- root cause: Mayank's depends_on, kept to the answer class
- lookup: read the attribute from the CI's record
- counting: filter every CI and count

An empty list is a real answer ("nothing is affected"). Not finding the CI, or not
understanding the question, is different and gets its own status.
"""

from __future__ import annotations

import networkx as nx

from cmdb_graph_rag.exam import warnings_for
from cmdb_graph_rag.impact import depends_on, impacted_by
from cmdb_graph_rag.intent import parse
from cmdb_graph_rag.linking import link


def answer(question: str, graph: nx.DiGraph, groups: dict[str, bool], vector_index=None, intent: dict | None = None,
           linked_ids: list[str] | None = None) -> dict:
    """Return {"status", "ids", "value", "linked", "method", "intent", "warnings"}.

    `groups` maps a group's name to whether it's still active. Pass `intent` to skip the
    keyword rules and use a known one (the "true intent" run in #24). Pass `intent` and
    `linked_ids` together to skip linking too: that's how Haiku's reading comes in (#32).
    """
    if intent is not None and linked_ids is not None:
        linked = None if intent["type"] == "counting" else {"ids": sorted(linked_ids), "method": "reader", "warnings": []}
    elif intent is None:
        # Counting questions name no CI, so check for one before trying to link.
        intent = parse(question)
        linked = None if intent["type"] == "counting" else link(question, graph, vector_index)
        if linked and linked["ids"]:
            intent = parse(question, graph.nodes[linked["ids"][0]]["name"])
    else:
        linked = None if intent["type"] == "counting" else link(question, graph, vector_index)

    out = {"status": "ok", "ids": [], "value": None, "linked": linked["ids"] if linked else [],
           "method": linked["method"] if linked else None, "intent": intent,
           "warnings": list(linked["warnings"]) if linked else []}

    if intent["type"] == "counting":
        if not intent["filters"]:
            return {**out, "status": "not_understood"}
        out["ids"] = sorted(n for n, d in graph.nodes(data=True)
                            if all(d.get(k) == v for k, v in intent["filters"].items()))
        out["value"] = len(out["ids"])
        return out

    if not out["linked"]:
        return {**out, "status": "ci_not_found"}

    if intent["type"] == "lookup":
        if not intent["attribute"]:
            return {**out, "status": "not_understood"}
        values = sorted({graph.nodes[ci].get(intent["attribute"]) or "not recorded" for ci in out["linked"]})
        out["ids"], out["value"] = out["linked"], " / ".join(values)
    else:
        walk = impacted_by if intent["type"] == "impact" else depends_on
        reached = set().union(*(walk(graph, ci) for ci in out["linked"]))
        cls = intent["answer_class"]
        out["ids"] = sorted(ci for ci in reached if cls is None or graph.nodes[ci]["class"] == cls)
        out["value"] = len(out["ids"])

    walked = [] if intent["type"] == "lookup" else out["ids"]
    for ci in out["linked"]:
        for w in warnings_for(graph, ci, walked, groups):
            if w not in out["warnings"]:
                out["warnings"].append(w)
    return out
