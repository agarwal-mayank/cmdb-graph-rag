"""The held-out exam: 10 new messy questions to test the linking and parsing rules fairly.

The rules were written with the 40-question exam in view. Here the targets and answers are
fixed first, the rules are frozen, and only then does Mayank write the wording.
"""

from __future__ import annotations

import hashlib
import random
from pathlib import Path

import networkx as nx

from cmdb_graph_rag.exam import CLASS_LABEL, counting, dependency_graph, impact, lookup, root_cause, touches_hidden

HELDOUT_SEED = 20261215
HELDOUT2_SEED = 20261226  # set 2 (#34): a blind test for the Haiku reader
# Set 1's impact targets were storage, database, application. Unused applications with a new
# answer ran out, so set 2 asks about a network device instead (a switch or firewall going down).
HELDOUT2_IMPACT_CLASSES = ("storage", "database", "network_device")
HELDOUT3_SEED = 20261228  # set 3 (#40): a blind test of the reader and the clarifying question
# With 60 questions used, no unused application has storage arrays with a new answer, so the
# third root-cause question asks about a business service's storage instead (smallest change).
HELDOUT3_ROOT_CAUSE_PAIRS = (("application", "database"), ("business_service", "app_server"), ("business_service", "storage"))
SYSTEM_FILES = ["reader.py", "clarify.py", "graph_search.py"]  # what set 3 freezes
RULE_FILES = ["linking.py", "intent.py"]
READER_FILES = ["reader.py"]  # what set 2 freezes: Haiku's instructions and schema
SITES = ["North DC", "South DC", "Cloud Region A"]


def rules_fingerprint(files: list[str] = RULE_FILES) -> str:
    """A hash of the rule files' text (line endings ignored), to show they haven't changed."""
    here = Path(__file__).parent
    text = "".join((here / f).read_text(encoding="utf-8") for f in files)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_slots(graph: nx.DiGraph, hidden: list[dict], mess: dict, groups: dict[str, bool], exam: list[dict],
                seed: int = HELDOUT_SEED, earlier: list[dict] | None = None, prefix: str = "H",
                impact_classes=("storage", "database", "application"),
                root_cause_pairs=(("application", "database"), ("business_service", "app_server"), ("application", "storage"))) -> list[dict]:
    """10 slots with the answer filled in and no question yet.

    `earlier` is every question already used (set 2 passes set 1 and the exam): their targets,
    walk answers and counting filters are all avoided. With that many used, the CMDB runs short
    of storage arrays with a new answer, so set 2 can choose other target classes.

    Virtual machines and physical hosts are left out as targets: with names like
    qf-vm-n-033, nobody has a nickname for them. Walk answers need at least 2 CIs and no two
    slots share an answer, so linking to the wrong CI is unlikely to score by luck (as M03 did).
    """
    rng = random.Random(seed)
    earlier = earlier or []
    deps = dependency_graph(graph)
    deps_full = deps.copy()
    deps_full.add_edges_from((r["source"], r["target"]) for r in hidden)
    used = {q["target"] for q in exam + earlier if q.get("target")} | {ci for ids in mess.values() for ci in ids}
    used_filters = [q["filters"] for q in exam + earlier if q["type"] == "counting"]

    def pick(cls, accept=lambda d: True):
        ci = rng.choice(sorted(i for i, d in graph.nodes(data=True) if d["class"] == cls and i not in used and accept(d)))
        used.add(ci)
        return ci

    answers_seen = [q["answer_ids"] for q in earlier if q["type"] in ("impact", "root_cause")]

    def usable(make):
        while True:
            q = make()
            if (len(q["answer_ids"]) >= 2 and q["answer_ids"] not in answers_seen
                    and not touches_hidden(deps_full, deps, graph, q)):
                answers_seen.append(q["answer_ids"])
                return q

    slots = [usable(lambda: impact(graph, deps, pick(cls), "business_service", groups))
             for cls in impact_classes]
    slots += [usable(lambda: root_cause(graph, deps, pick(cls), wanted, groups))
              for cls, wanted in root_cause_pairs]
    slots += [lookup(graph, pick("app_server"), "location", groups), lookup(graph, pick("application"), "owner_group", groups)]
    while len(slots) < 10:
        cls, site = rng.choice(["database", "app_server", "network_device", "storage", "load_balancer"]), rng.choice(SITES)
        q = counting(graph, {"class": cls, "location": site}, f"How many {CLASS_LABEL[cls]} are in {site}?")
        if q["answer_ids"] and q["filters"] not in used_filters:
            used_filters.append(q["filters"])
            slots.append(q)

    for n, q in enumerate(slots, 1):
        q.update(id=f"{prefix}{n:02d}", template=q.pop("question"), question=None, written_by="Mayank", style="messy")
    return slots


def apply_corrections(slots: list[dict], corrections: dict) -> list[dict]:
    """The sealed slots with answer-key corrections applied on top (data/heldout_corrections.json).

    Only the attribute and the answer can change; the targets and the questions can't.
    """
    out = []
    for q in slots:
        fix = corrections.get(q["id"])
        if fix:
            q = {**q, **{k: fix[k] for k in ("attribute", "answer_value") if k in fix}, "corrected": fix["reason"]}
        out.append(q)
    return out
