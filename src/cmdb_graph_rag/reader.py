"""Claude Haiku reads the question; the graph does the rest (#32).

The keyword rules (intent.py) and name matching (linking.py) broke on unseen wording. Here
Haiku gets the question plus the CI cards it may choose from, and must answer in a fixed
JSON shape (structured outputs: the API holds the reply to the schema below). Its reading
is checked against the graph, then handed to graph_search.answer unchanged.

Prompt layout, stable parts first so they can be cached (prompt caching reuses an unchanged
start of the prompt at a tenth of the price):
  system: instructions, then the catalogue (option 0: all 250 cards) <- cache breakpoint
  user:   the shortlist (options 1 and 2 only), then the question

Nothing here calls the API by itself: read() takes a client, and the tests pass a fake one.
"""

from __future__ import annotations

import json

import networkx as nx

MODEL = "claude-haiku-5-5"
MAX_TOKENS = 2000  # the reply is ~100 tokens; the rest is room for thinking
EFFORT = "low"  # a short reading task; thinking stays on (Haiku 5.5's default) but brief

TYPES = ["lookup", "impact", "root_cause", "counting"]
CLASSES = ["business_service", "application", "app_server", "database", "host", "storage",
           "network_device", "load_balancer"]
ATTRIBUTES = ["owner_group", "support_group", "location", "vendor", "environment", "status", "criticality"]
FILTER_VALUES = {
    "class": CLASSES,
    "location": ["North DC", "South DC", "Cloud Region A"],
    "environment": ["production", "test", "dr"],
    "status": ["operational", "retired", "maintenance"],
    "criticality": ["high", "medium", "low"],
    "product_type": ["in-house", "commercial", "saas"],
    "device_type": ["switch", "firewall", "router"],
}
DEFAULT_IMPACT_CLASS = "business_service"  # same default as the keyword rules


def _enum_or_null(values):
    return {"anyOf": [{"type": "string", "enum": values}, {"type": "null"}]}


FILTERS_SCHEMA = {
    "type": "object",
    "properties": {**{f: _enum_or_null(v) for f, v in FILTER_VALUES.items()},
                   "virtual": {"anyOf": [{"type": "boolean"}, {"type": "null"}]}},
    "required": [*FILTER_VALUES, "virtual"],
    "additionalProperties": False,
}
SCHEMA = {
    "type": "object",
    "properties": {
        "ci_ids": {"type": "array", "items": {"type": "string"}},
        "type": {"type": "string", "enum": TYPES},
        "answer_class": _enum_or_null(CLASSES),
        "attribute": _enum_or_null(ATTRIBUTES),
        "filters": FILTERS_SCHEMA,
        "unsure": {"type": "boolean"},
        "reason": {"type": "string"},
    },
    "required": ["ci_ids", "type", "answer_class", "attribute", "filters", "unsure", "reason"],
    "additionalProperties": False,
}

INSTRUCTIONS = f"""You read questions from an IT operations team about their CMDB (configuration \
management database) and turn each one into a structured request. A graph program then answers \
it; you never answer the question yourself.

Question types:
- lookup: a fact about one CI (attribute: one of {", ".join(ATTRIBUTES)}).
- impact: something is failing or alarming; what does it affect? answer_class is the kind of CI \
to list. If the question names none, use {DEFAULT_IMPACT_CLASS} (what users feel).
- root_cause: something is misbehaving; what does it depend on that could be the cause? \
answer_class is the kind of CI to list, or null for everything it depends on.
- counting: how many CIs match some filters. ci_ids is empty; set only the filters the question \
asks for and leave the rest null. Physical servers and virtual machines are both class host: a physical server is a host with virtual false, a VM a host with virtual true.

ci_ids: the CI or CIs the question is about, chosen only from the catalogue by id. People \
describe CIs instead of naming them ("the DB behind the integration hub", "the HR system"), so \
match on what each card says, including what it depends on and what depends on it. If two CIs \
share a name, give both.

Set unsure to true if you had to guess the CI or the question type, and say why in reason \
(one short sentence). Leave fields that don't apply to the type null."""


def card_line(document: dict) -> str:
    return f"{document['id']}: {document['text']}"


def catalogue(documents: list[dict]) -> str:
    """Option 0: every CI card, one per line."""
    return "CMDB catalogue (every CI):\n" + "\n".join(card_line(d) for d in documents)


def build_request(question: str, documents: list[dict], shortlist: list[str] | None = None) -> dict:
    """The keyword arguments for client.messages.create.

    shortlist None: option 0, all cards in the cached system prompt.
    shortlist of ids: options 1 and 2, only those cards, in the user turn.
    """
    system = [{"type": "text", "text": INSTRUCTIONS}]
    if shortlist is None:
        system.append({"type": "text", "text": catalogue(documents)})
        user = f"Question: {question}"
    else:
        by_id = {d["id"]: d for d in documents}
        cards = "\n".join(card_line(by_id[ci]) for ci in shortlist)
        user = f"Candidate CIs (choose only from these):\n{cards}\n\nQuestion: {question}"
    system[-1]["cache_control"] = {"type": "ephemeral"}
    return {
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "system": system,
        "messages": [{"role": "user", "content": user}],
        "output_config": {"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
    }


def to_intent(reply: dict, graph: nx.DiGraph, allowed: set[str] | None = None) -> dict:
    """Check Haiku's reply against the graph; return {"ids", "intent", "unsure", "reason", "warnings"}.

    The intent has the same shape as intent.parse(), so graph_search.answer takes it as is.
    Ids that aren't in the graph (or not in the shortlist it was given) are dropped with a warning.
    """
    warnings = []
    ids = []
    for ci in reply["ci_ids"]:
        if ci not in graph or (allowed is not None and ci not in allowed):
            warnings.append(f"reader chose {ci}, which it wasn't shown; ignored")
        elif ci not in ids:
            ids.append(ci)
    qtype = reply["type"]
    intent = {"type": qtype, "answer_class": None, "attribute": None, "filters": None}
    if qtype == "lookup":
        intent["attribute"] = reply["attribute"]
    elif qtype == "counting":
        intent["filters"] = {f: v for f, v in reply["filters"].items() if v is not None}
        ids = []
    else:
        intent["answer_class"] = reply["answer_class"]
        if qtype == "impact" and intent["answer_class"] is None:
            intent["answer_class"] = DEFAULT_IMPACT_CLASS
    if len(ids) > 1:
        warnings.append(f"ambiguous: {len(ids)} CIs chosen ({', '.join(graph.nodes[i]['name'] for i in ids)})")
    return {"ids": sorted(ids), "intent": intent, "unsure": reply["unsure"], "reason": reply["reason"],
            "warnings": warnings}


def read(question: str, graph: nx.DiGraph, documents: list[dict], client, shortlist: list[str] | None = None) -> dict:
    """Ask Haiku to read one question. Raises if the reply can't be used."""
    response = client.messages.create(**build_request(question, documents, shortlist))
    if response.stop_reason != "end_turn":  # max_tokens, refusal, schema_enforcement_failed...
        raise RuntimeError(f"no usable reading: stop_reason={response.stop_reason}")
    text = next(b.text for b in reversed(response.content) if b.type == "text")
    out = to_intent(json.loads(text), graph, None if shortlist is None else set(shortlist))
    out["usage"] = response.usage
    return out
