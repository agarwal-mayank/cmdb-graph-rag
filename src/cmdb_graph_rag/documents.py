"""Turn each CI into one text document for vector search (Level 2).

A document holds the CI's attributes plus its direct (one-hop) relationships in
both directions, written as short sentences. This is what an ordinary RAG over a
CMDB export would index: each record with the related items listed on its page.
Hidden relationships are never used.
"""

from __future__ import annotations

import networkx as nx

CLASS_NAME = {
    "business_service": "business service",
    "application": "application",
    "app_server": "app server",
    "database": "database",
    "host": "host",
    "load_balancer": "load balancer",
    "network_device": "network device",
    "storage": "storage array",
}
PRODUCT_TYPE = {"in-house": "in-house", "commercial": "commercial", "saas": "SaaS"}

# (outgoing label, incoming label) per relationship type.
RELATION_WORDS = {
    "depends_on": ("Depends on", "Depended on by"),
    "runs_on": ("Runs on", "Runs the application"),
    "hosted_on": ("Hosted on", "Hosts"),
    "stores_on": ("Stores data on", "Stores data for"),
    "uplinks_to": ("Uplinks to", "Uplink for"),
    "routes_to": ("Routes traffic to", "Receives traffic from"),
    "connects_to": ("Peer link with", "Peer link with"),
}


def describe(ci: dict) -> str:
    """One or two sentences from the CI's own attributes."""
    name, cls = ci["name"], ci["class"]
    if cls == "application":
        kind = f"{PRODUCT_TYPE[ci['product_type']]} application"
        vendor = f" from {ci['vendor']}" if ci.get("vendor") else ""
        first = f"{name} is an {kind}{vendor}." if kind[0] in "aeiou" else f"{name} is a {kind}{vendor}."
    elif cls == "business_service":
        first = f"{name} is a business service with {ci['criticality']} criticality."
    else:
        kind = CLASS_NAME[cls]
        if cls == "host":
            kind = "virtual machine" if ci["virtual"] else "physical server"
        elif cls == "network_device":
            kind = ci["device_type"]
        article = "an" if kind[0] in "aeiou" else "a"
        first = f"{name} is {article} {kind} in {ci['location']}."
    owner = ci["owner_group"] or "no owner recorded"
    second = (f"Environment: {ci['environment']}. Status: {ci['status']}. "
              f"Owner group: {owner}. Support group: {ci['support_group']}.")
    return f"{first} {second}"


def ci_to_text(graph: nx.DiGraph, ci: str) -> str:
    """The full document for one CI: description, then one line per relationship type and direction."""
    lines = [describe(graph.nodes[ci])]
    for rel_type, (out_label, in_label) in RELATION_WORDS.items():
        outgoing = sorted(graph.nodes[t]["name"] for t in graph.successors(ci) if graph.edges[ci, t]["type"] == rel_type)
        incoming = sorted(graph.nodes[s]["name"] for s in graph.predecessors(ci) if graph.edges[s, ci]["type"] == rel_type)
        if outgoing:
            lines.append(f"{out_label}: {', '.join(outgoing)}.")
        if incoming:
            lines.append(f"{in_label}: {', '.join(incoming)}.")
    return " ".join(lines)


def build_documents(graph: nx.DiGraph) -> list[dict]:
    return [{"id": ci, "text": ci_to_text(graph, ci)} for ci in sorted(graph.nodes)]
