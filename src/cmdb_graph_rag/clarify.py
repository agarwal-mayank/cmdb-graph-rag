"""Decide whether to answer or ask one clarifying question first (#37). Written by Mayank (boss fight).

A reading is what reader.to_intent returns: {"ids", "intent", "unsure", "reason", "warnings"}.
needs_clarification looks only at the reading, so it's pure and free: no graph, no API.
"""

MAX_OPTIONS = 5
KIND_OPTIONS = ["database", "app_server", "storage", "host", "everything", "impact instead"]
NONE_OF_THESE = "none of these"
NARROW_BY = ["location", "environment"]  # asked first when too many CIs fit to list


def needs_clarification(reading: dict) -> tuple[bool, str | None, list]:
    """Return (ask, kind, options).

    Check in this order, and stop at the first rule that fires:
    1. More than one CI fits: ask "which one?"
       - up to MAX_OPTIONS: (True, "which_ci", the ids + NONE_OF_THESE)
       - more than that: narrow down first, (True, "narrow", NARROW_BY)
    2. A root-cause question with no answer_class: ask "which kind?"
       -> (True, "which_kind", KIND_OPTIONS)
    Otherwise answer: -> (False, None, [])

    "Unsure" from Haiku is not a trigger (#37: it caught no as-written miss that
    rules 1 and 2 missed, and asked needlessly 4 to 7 times). It stays in the log.
    """
    ids = reading["ids"]

    # Rule 1: several CIs fit, so ask "which one?"
    if len(ids) > MAX_OPTIONS:
        return True, "narrow", NARROW_BY
    if len(ids) > 1:
        return True, "which_ci", ids + [NONE_OF_THESE]

    # Rule 2: root cause, but no kind of CI asked for, so ask "which kind?"
    if reading["intent"]["type"] == "root_cause" and reading["intent"]["answer_class"] is None:
        return True, "which_kind", KIND_OPTIONS

    # Clear question: answer it
    return False, None, []


TIEBREAK_FIELDS = ["environment", "source", "location", "status"]


def ci_labels(ids: list, graph) -> tuple[list[str], list[str]]:
    """Button labels for CIs, plus warnings. Plain code, no model: the details come from the CMDB record.

    Names that clash get the first fields that differ, e.g. "qf-vm-n-006 (test, discovery)".
    If nothing differs, the CI id is the last resort. Either way a clash is flagged as a possible duplicate.
    """
    names = [graph.nodes[i]["name"] for i in ids]
    labels, warnings = [], []
    for i, name in zip(ids, names):
        twins = [j for j, n in zip(ids, names) if n == name and j != i]
        if not twins:
            labels.append(name)
            continue
        differs = [f for f in TIEBREAK_FIELDS if any(graph.nodes[j].get(f) != graph.nodes[i].get(f) for j in twins)]
        detail = ", ".join(str(graph.nodes[i].get(f)) for f in differs[:2]) if differs else i
        labels.append(f"{name} ({detail})")
        warning = f"possible duplicate: {len(twins) + 1} CIs named {name}; the CMDB should be cleaned"
        if warning not in warnings:
            warnings.append(warning)
    return labels, warnings


KIND_LABELS = {"database": "databases", "app_server": "app servers", "storage": "storage arrays", "host": "hosts",
               "everything": "everything it depends on", "impact instead": "what it affects instead"}


def question_text(kind: str, options: list, reading: dict, graph) -> tuple[str, list[str]]:
    """The question and its buttons, with CI names from the graph (Claude, #37)."""
    if kind == "which_ci":
        ids = [o for o in options if o in graph]
        labels, warnings = ci_labels(ids, graph)
        text = "Which one do you mean?" + "".join(f" Warning: {w}." for w in warnings)
        return text, labels + [o for o in options if o not in graph]
    if kind == "narrow":
        places = sorted({graph.nodes[i]["location"] for i in reading["ids"] if graph.nodes[i].get("location")})
        return f"{len(reading['ids'])} CIs fit. Where is it?", places + [NONE_OF_THESE]
    if kind == "which_kind":
        return "What should I list?", [KIND_LABELS[o] for o in options]
    raise ValueError(kind)


def apply_click(reading: dict, kind: str, choice: str, graph) -> dict | None:
    """Turn the user's button into a new reading, with no second model call. None means no usable answer."""
    if choice == NONE_OF_THESE:
        return None
    if kind == "which_ci":
        labels, _ = ci_labels(reading["ids"], graph)
        ids = [i for i, label in zip(reading["ids"], labels) if label == choice]
        return {**reading, "ids": ids} if ids else None
    if kind == "narrow":
        ids = [i for i in reading["ids"] if graph.nodes[i].get("location") == choice]
        return {**reading, "ids": ids} if len(ids) == 1 else None  # one follow-up only
    if kind == "which_kind":
        cls = next(c for c, label in KIND_LABELS.items() if label == choice)
        if cls == "impact instead":
            intent = {**reading["intent"], "type": "impact", "answer_class": "business_service"}
        else:
            intent = {**reading["intent"], "answer_class": None if cls == "everything" else cls}
        return {**reading, "intent": intent}
    raise ValueError(kind)


def candidates_agree(reading: dict, graph) -> bool:
    """Duplicate records of one CI that give the same answer need no question (E08: both twins are in North DC).

    Only for same-named twins: distinct CIs (H07: three different servers) are still asked about.
    Answer it, and show the duplicate warning instead of making the user choose.
    """
    attribute = reading["intent"].get("attribute")
    if reading["intent"]["type"] != "lookup" or not attribute or len(reading["ids"]) < 2:
        return False
    if len({graph.nodes[i]["name"] for i in reading["ids"]}) > 1:
        return False
    return len({graph.nodes[i].get(attribute) for i in reading["ids"]}) == 1


def one_screen(reading: dict) -> list[tuple[str, list]]:
    """Every blank to ask about, all on one screen: still one follow-up (H04: which CI AND which kind).

    Built on needs_clarification: its first question, then "which kind?" too if that blank is also empty.
    """
    ask, kind, options = needs_clarification(reading)
    if not ask:
        return []
    questions = [(kind, options)]
    intent = reading["intent"]
    if kind != "which_kind" and intent["type"] == "root_cause" and intent["answer_class"] is None:
        questions.append(("which_kind", KIND_OPTIONS))
    return questions
