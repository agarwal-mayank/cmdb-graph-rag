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


KIND_LABELS = {"database": "databases", "app_server": "app servers", "storage": "storage arrays", "host": "hosts",
               "everything": "everything it depends on", "impact instead": "what it affects instead"}


def question_text(kind: str, options: list, reading: dict, graph) -> tuple[str, list[str]]:
    """The question and its buttons, with CI names from the graph (Claude, #37)."""
    if kind == "which_ci":
        return "Which one do you mean?", [graph.nodes[o]["name"] if o in graph else o for o in options]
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
        ids = [i for i in reading["ids"] if graph.nodes[i]["name"] == choice]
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
