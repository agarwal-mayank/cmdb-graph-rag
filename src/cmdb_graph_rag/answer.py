"""Level 5: Haiku writes a short plain-English answer from the graph's results, and code checks it (#42).

Haiku sees only the evidence built here (the CIs the question is about, the answer CIs, the path
from one to the other, and the warnings), never the CMDB. check() then fails the answer if it
names a CI that isn't in the evidence, cites a path that isn't real (path_is_real), leaves an
answer CI out, or doesn't state the count.
"""

import json
import re

import networkx as nx

from cmdb_graph_rag.cite import path_is_real
from cmdb_graph_rag.exam import dependency_graph
from cmdb_graph_rag.reader import MODEL

MAX_TOKENS = 2000
EFFORT = "low"
SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "claims": {"type": "array", "items": {
            "type": "object",
            "properties": {"text": {"type": "string"}, "ci_ids": {"type": "array", "items": {"type": "string"}},
                           "path": {"type": "array", "items": {"type": "string"}}},
            "required": ["text", "ci_ids", "path"], "additionalProperties": False}},
    },
    "required": ["answer", "claims"],
    "additionalProperties": False,
}
INSTRUCTIONS = """You answer an IT operations question using only the evidence given, which comes \
from a CMDB graph. Never add a CI, a link or a fact that isn't in the evidence.

answer: 1 to 4 plain sentences for the person who asked. Give counts as digits. If the evidence \
has warnings (a retired CI still linked, a duplicate, an inactive group), say so in one sentence.

claims: one per answer CI (for a count, one claim for the count). text says the claim; ci_ids \
are the CIs it is about; path is copied exactly from that CI's evidence path (a list of ids). \
For a count, ci_ids and path are empty."""


def evidence(question: str, result: dict, graph: nx.DiGraph) -> dict:
    """What Haiku may use: the graph's answer, with a real path for each answer CI."""
    deps = dependency_graph(graph)
    kind = result["intent"]["type"]

    def card(i, path=None):
        c = {"id": i, "name": graph.nodes[i]["name"], "class": graph.nodes[i]["class"]}
        if path:
            c["path"] = path
            c["path_names"] = " -> ".join(graph.nodes[p]["name"] for p in path)
        return c

    def path_to(ans):
        for named in result["linked"]:
            try:  # impact: the answer CI needs the named one; root cause: the other way round
                return nx.shortest_path(deps, ans, named) if kind == "impact" else nx.shortest_path(deps, named, ans)
            except nx.NetworkXNoPath:
                continue
        return None

    ev = {"question": question, "type": kind, "about": [card(i) for i in result["linked"]], "warnings": result["warnings"]}
    if kind == "lookup":
        attr = result["intent"]["attribute"]
        ev["attribute"] = attr
        ev["answer"] = [{**card(i, [i]), attr: graph.nodes[i].get(attr) or "not recorded"} for i in result["ids"]]
    elif kind == "counting":
        ev["filters"], ev["count"] = result["intent"]["filters"], result["value"]
        ev["answer"] = [card(i) for i in result["ids"]]
    else:
        ev["answer_class"], ev["count"] = result["intent"]["answer_class"], result["value"]
        ev["answer"] = [card(i, path_to(i)) for i in result["ids"]]
    return ev


def build_request(ev: dict) -> dict:
    return {"model": MODEL, "max_tokens": MAX_TOKENS, "system": INSTRUCTIONS,
            "messages": [{"role": "user", "content": json.dumps(ev, ensure_ascii=False)}],
            "output_config": {"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}}}


NUMBER_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
                "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
                "nineteen", "twenty"]


def _names_in(text: str, graph) -> set[str]:
    """CI names in the text, longest first, so "Quill Routes v2" isn't also read as "Quill Routes"."""
    found = set()
    for name in sorted({d["name"] for _, d in graph.nodes(data=True)}, key=len, reverse=True):
        pattern = r"(?<![\w-])" + re.escape(name) + r"(?![\w-])"
        if re.search(pattern, text):
            found.add(name)
            text = re.sub(pattern, " ", text)
    return found


def _states_count(text: str, count: int) -> bool:
    words = [str(count)] + ([NUMBER_WORDS[count]] if count < len(NUMBER_WORDS) else []) + (["no"] if count == 0 else [])
    return any(re.search(rf"(?<![\w-]){w}(?![\w-])", text, re.I) for w in words)


def check(reply: dict, ev: dict, graph) -> dict:
    """Faithful only if nothing is made up and nothing in the answer is left out."""
    allowed = {c["id"] for c in ev["about"] + ev["answer"]} | {p for c in ev["answer"] for p in c.get("path", [])}
    problems = []
    for claim in reply["claims"]:
        for i in claim["ci_ids"]:
            if i not in allowed:
                problems.append(f"cites a CI not in the evidence: {i}")
        if claim["path"] and not path_is_real(graph, claim["path"]):
            problems.append(f"cites a path that isn't real: {' -> '.join(claim['path'])}")
        if claim["path"] and not set(claim["path"]) <= allowed:
            problems.append(f"cites a path outside the evidence: {' -> '.join(claim['path'])}")
    all_text = reply["answer"] + " " + " ".join(c["text"] for c in reply["claims"])
    allowed_names = {graph.nodes[i]["name"] for i in allowed if i in graph}  # a duplicate's twin shares its name
    for name in sorted(_names_in(all_text, graph) - allowed_names):
        problems.append(f"names a CI not in the evidence: {name}")
    if ev["type"] == "counting":
        covered = 1.0
    else:
        cited = {i for c in reply["claims"] for i in c["ci_ids"]}
        want = {c["id"] for c in ev["answer"]}
        covered = len(want & cited) / len(want) if want else 1.0
        if want - cited:
            problems.append(f"leaves out {len(want - cited)} of {len(want)} answer CIs")
    if "count" in ev and not _states_count(reply["answer"], ev["count"]):
        problems.append(f"doesn't state the count ({ev['count']})")
    cue = r"retired|duplicate|inactive|stale|ambiguous|more than one CI"
    mentions_warning = None if not ev["warnings"] else bool(re.search(cue, all_text, re.I))
    return {"faithful": not problems, "problems": problems, "covered": round(covered, 2), "mentions_warning": mentions_warning}


def write(ev: dict, client):
    """One Haiku call. Returns (reply, response); reply is None if Haiku didn't finish (the call still costs)."""
    response = client.messages.create(**build_request(ev))
    if response.stop_reason != "end_turn":
        return None, response
    return json.loads(next(b.text for b in reversed(response.content) if b.type == "text")), response
