"""Build the 40-question exam from the CMDB graph.

Every expected answer is computed here from the graph, never typed by hand.
Question targets are picked with a fixed seed, so the exam is reproducible.

Four question types:
- lookup:     one record answers it ("Which support group looks after X?")
- impact:     downstream, the blast radius ("If X fails, which business services are affected?")
- root_cause: upstream, what something depends on ("Which storage does service Y rely on?")
- counting:   "How many production databases are in South DC?"

Graph walks follow every relationship except `connects_to` (peer links).
No question may depend on the hidden relationships: those belong to Level 4.
"""

from __future__ import annotations

import random
from collections import Counter

import networkx as nx

EXAM_SEED = 20261204

CLASS_LABEL = {
    "business_service": "business services",
    "application": "applications",
    "app_server": "app servers",
    "database": "databases",
    "host": "hosts",
    "load_balancer": "load balancers",
    "network_device": "network devices",
    "storage": "storage arrays",
}
LOOKUP_ATTRIBUTES = {
    "support_group": "Which support group looks after {name}?",
    "owner_group": "Which group owns {name}?",
    "location": "Where is {name} located?",
    "environment": "Which environment is {name} in?",
    "vendor": "Who is the vendor of {name}?",
}
IMPACT_TEMPLATE = "If {name} fails, which {label} are affected?"
ROOT_CAUSE_TEMPLATE = "Which {label} does {name} depend on, directly or indirectly?"


# --- graph walks -------------------------------------------------------------

def dependency_graph(graph: nx.DiGraph) -> nx.DiGraph:
    """The graph without `connects_to` peer links: the one impact and root cause walk on."""
    deps = nx.DiGraph()
    deps.add_nodes_from(graph.nodes(data=True))
    deps.add_edges_from((u, v) for u, v, t in graph.edges(data="type") if t != "connects_to")
    return deps


def affected_by(deps: nx.DiGraph, ci: str) -> set[str]:
    """Everything that needs `ci`, directly or indirectly (walk the arrows backwards)."""
    return nx.ancestors(deps, ci) - {ci}


def depends_on(deps: nx.DiGraph, ci: str) -> set[str]:
    """Everything `ci` needs, directly or indirectly (walk the arrows forwards)."""
    return nx.descendants(deps, ci) - {ci}


def of_class(graph: nx.DiGraph, ids: set[str], cls: str) -> list[str]:
    return sorted(i for i in ids if graph.nodes[i]["class"] == cls)


def warnings_for(graph: nx.DiGraph, target: str, answer_ids: list[str], groups: dict[str, bool]) -> list[str]:
    """Data problems a good answer should mention."""
    out = []
    name = graph.nodes[target]["name"]
    if sum(1 for _, d in graph.nodes(data=True) if d["name"] == name) > 1:
        out.append(f"ambiguous name: more than one CI is called {name}")
    similar = sorted({d["name"] for _, d in graph.nodes(data=True)
                      if d["name"] != name and _normalise(d["name"]) == _normalise(name)})
    for other in similar:
        out.append(f"similar name: don't confuse {name} with {other}")
    for ci in [target, *answer_ids]:
        d = graph.nodes[ci]
        if d["status"] == "retired":
            out.append(f"stale record: {d['name']} is retired but still linked")
        owner = d.get("owner_group")
        if ci == target and owner is not None and not groups.get(owner, True):
            out.append(f"stale owner: {owner} has been disbanded")
    return out


def _normalise(name: str) -> str:
    """Lower case, separators as spaces, a trailing version dropped: 'booking_db_prod' == 'booking-db-prod'."""
    n = name.lower().replace("_", " ").replace("-", " ").strip()
    return n[:-3] if n.endswith(" v2") else n


# --- question builders -------------------------------------------------------

def lookup(graph, target, attribute, groups):
    d = graph.nodes[target]
    value = d.get(attribute)
    return {
        "type": "lookup",
        "question": LOOKUP_ATTRIBUTES[attribute].format(name=d["name"]),
        "target": target,
        "attribute": attribute,
        "answer_ids": sorted(i for i, n in graph.nodes(data=True) if n["name"] == d["name"]),
        "answer_value": value if value is not None else "not recorded",
        "warnings": warnings_for(graph, target, [], groups),
    }


def impact(graph, deps, target, cls, groups):
    d = graph.nodes[target]
    ids = of_class(graph, affected_by(deps, target), cls)
    return {
        "type": "impact",
        "question": IMPACT_TEMPLATE.format(name=d["name"], label=CLASS_LABEL[cls]),
        "target": target,
        "answer_class": cls,
        "answer_ids": ids,
        "answer_value": len(ids),
        "warnings": warnings_for(graph, target, ids, groups),
    }


def root_cause(graph, deps, target, cls, groups):
    d = graph.nodes[target]
    ids = of_class(graph, depends_on(deps, target), cls)
    return {
        "type": "root_cause",
        "question": ROOT_CAUSE_TEMPLATE.format(name=d["name"], label=CLASS_LABEL[cls]),
        "target": target,
        "answer_class": cls,
        "answer_ids": ids,
        "answer_value": len(ids),
        "warnings": warnings_for(graph, target, ids, groups),
    }


def counting(graph, filters: dict, question: str):
    ids = sorted(i for i, d in graph.nodes(data=True) if all(d.get(k) == v for k, v in filters.items()))
    return {
        "type": "counting",
        "question": question,
        "filters": filters,
        "answer_ids": ids,
        "answer_value": len(ids),
        "warnings": [],
    }


# --- the exam ----------------------------------------------------------------

def touches_hidden(deps_full: nx.DiGraph, deps: nx.DiGraph, graph, q: dict) -> bool:
    """True if the answer would change once the hidden relationships are added."""
    if q["type"] == "impact":
        full = of_class(graph, affected_by(deps_full, q["target"]), q["answer_class"])
    elif q["type"] == "root_cause":
        full = of_class(graph, depends_on(deps_full, q["target"]), q["answer_class"])
    else:
        return False
    return full != q["answer_ids"]


def build_exam(graph: nx.DiGraph, hidden: list[dict], mess: dict, groups: dict[str, bool],
               seed: int = EXAM_SEED) -> tuple[list[dict], list[dict]]:
    """Return (the 30 drafted questions, the 10 messy slots for Mayank)."""
    rng = random.Random(seed)
    deps = dependency_graph(graph)
    deps_full = deps.copy()
    deps_full.add_edges_from((r["source"], r["target"]) for r in hidden)
    by_name = {}
    for i, d in graph.nodes(data=True):
        by_name.setdefault(d["name"], i)
    messy_ids = {ci for ids in mess.values() for ci in ids}
    ids_of = lambda cls: sorted(i for i, d in graph.nodes(data=True) if d["class"] == cls)
    used: set[str] = set()

    def pick(pool, accept=lambda ci: True):
        pool = [ci for ci in pool if ci not in used and ci not in messy_ids and accept(ci)]
        ci = rng.choice(pool)
        used.add(ci)
        return ci

    def clean(make):
        """Keep picking until the question doesn't depend on a hidden relationship."""
        while True:
            q = make()
            if not touches_hidden(deps_full, deps, graph, q) and q["answer_ids"]:
                return q

    questions: list[dict] = []
    add = questions.append

    # Lookup: 5 seeded + 3 that hit planted mess.
    for attribute, cls in [("support_group", "database"), ("owner_group", "application"),
                           ("location", "app_server"), ("vendor", "application"), ("environment", "host")]:
        accept = (lambda ci: graph.nodes[ci].get("vendor")) if attribute == "vendor" else (lambda ci: True)
        add(lookup(graph, pick(ids_of(cls), accept), attribute, groups))
    add(lookup(graph, by_name["Wrenmoor Drive"], "owner_group", groups))      # stale owner
    add(lookup(graph, by_name["ledger-db-rpt"], "owner_group", groups))       # missing owner
    add(lookup(graph, by_name["qf-vm-n-006"], "location", groups))            # exact duplicate name

    # Impact: 5 seeded + retired, the loop, an orphan.
    for cls in ["storage", "database", "host", "load_balancer", "app_server"]:
        target_cls = "business_service"
        add(clean(lambda: impact(graph, deps, pick(ids_of(cls)), target_cls, groups)))
    for ci in sorted(mess["retired_linked"]):                                         # retired but linked
        q = impact(graph, deps, ci, "business_service", groups)
        if q["answer_ids"] and not touches_hidden(deps_full, deps, graph, q):
            add(q)
            break
    add(impact(graph, deps, by_name["Tessory Scan"], "application", groups))           # the loop
    orphan = impact(graph, deps, by_name["legacy-ftp-01"], "business_service", groups)  # orphan: nothing
    add(orphan)

    # Root cause: 5 seeded + a SaaS app (nothing of ours) + a near duplicate.
    for cls in ["storage", "database", "load_balancer", "network_device", "host"]:
        add(clean(lambda: root_cause(graph, deps, pick(ids_of("business_service")), cls, groups)))
    add(root_cause(graph, deps, by_name["Callwick Cases"], "app_server", groups))   # SaaS: no servers
    add(root_cause(graph, deps, by_name["Quill Routes v2"], "database", groups))    # near-duplicate name

    # Counting.
    add(counting(graph, {"class": "database", "environment": "production", "location": "South DC"},
                 "How many production databases are in South DC?"))
    add(counting(graph, {"class": "application", "product_type": "saas"}, "How many applications are SaaS?"))
    add(counting(graph, {"class": "host", "virtual": False}, "How many physical servers are there?"))
    add(counting(graph, {"class": "app_server", "location": "Cloud Region A"},
                 "How many app servers run in Cloud Region A?"))
    add(counting(graph, {"status": "retired"}, "How many CIs are marked retired?"))
    add(counting(graph, {"class": "network_device", "device_type": "firewall"}, "How many firewalls are there?"))
    add(counting(graph, {"class": "business_service", "criticality": "high"},
                 "How many business services are high criticality?"))

    if any(touches_hidden(deps_full, deps, graph, q) for q in questions):
        raise ValueError("an exam answer depends on a hidden relationship")

    for n, q in enumerate(questions, 1):
        q["id"] = f"E{n:02d}"
        q["written_by"] = "Claude"
        q["style"] = "clean"

    # Messy slots: seeded targets; Mayank writes the wording, the answer is already fixed.
    slots = []
    slot_types = ["impact", "impact", "impact", "root_cause", "root_cause", "root_cause",
                  "lookup", "lookup", "counting", "counting"]
    for n, kind in enumerate(slot_types, 1):
        if kind == "impact":
            q = clean(lambda: impact(graph, deps, pick(ids_of(rng.choice(["database", "host", "storage"]))),
                                     "business_service", groups))
        elif kind == "root_cause":
            q = clean(lambda: root_cause(graph, deps, pick(ids_of("application"),
                                         lambda ci: graph.nodes[ci]["product_type"] != "saas"),
                                         rng.choice(["database", "host", "storage"]), groups))
        elif kind == "lookup":
            q = lookup(graph, pick(ids_of(rng.choice(["database", "app_server"]))),
                       rng.choice(["support_group", "location"]), groups)
        else:
            cls = rng.choice(["database", "app_server", "host"])
            loc = rng.choice(["North DC", "South DC", "Cloud Region A"])
            q = counting(graph, {"class": cls, "location": loc},
                         f"How many {CLASS_LABEL[cls]} are in {loc}?")
        q["id"] = f"M{n:02d}"
        q["template"] = q.pop("question")
        q["question"] = None
        q["written_by"] = "Mayank"
        q["style"] = "messy"
        slots.append(q)

    if any(touches_hidden(deps_full, deps, graph, q) for q in slots):
        raise ValueError("a messy slot depends on a hidden relationship")
    return questions, slots


def type_counts(questions: list[dict]) -> Counter:
    return Counter(q["type"] for q in questions)


def fill_messy(slots: list[dict], wording: dict[str, str]) -> list[dict]:
    """Put Mayank's wording into the slots. The answers were fixed before he wrote it."""
    missing = [s["id"] for s in slots if s["id"] not in wording]
    if missing:
        raise ValueError(f"no wording yet for {missing}")
    return [{**s, "question": wording[s["id"]]} for s in slots]
