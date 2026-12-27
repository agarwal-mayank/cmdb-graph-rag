"""Decide whether to answer or ask one clarifying question first (#37). Written by Mayank (boss fight).

A reading is what reader.to_intent returns: {"ids", "intent", "unsure", "reason", "warnings"}.
needs_clarification looks only at the reading, so it's pure and free: no graph, no API.
"""

MAX_OPTIONS = 5
KIND_OPTIONS = ["database", "app_server", "storage", "host", "everything", "impact instead"]


def needs_clarification(reading: dict) -> tuple[bool, str | None, list]:
    """Return (ask, kind, options).

    Check in this order, and stop at the first rule that fires:
    1. More than one CI fits (and it's not a counting question): ask "which one?"
       -> (True, "which_ci", the first MAX_OPTIONS ids)
    2. A root-cause question with no answer_class: ask "which kind?"
       -> (True, "which_kind", KIND_OPTIONS)
    3. Haiku says it's unsure: ask "did you mean ...?"
       -> (True, "confirm", the ids)
    Otherwise it's clear enough to answer: -> (False, None, [])
    """
    ids = reading["ids"]

    # Rule 1: several CIs fit, so ask "which one?"
    if len(ids) > 1:
        return True, "which_ci", ids[:MAX_OPTIONS]

    # Rule 2: root cause, but no kind of CI asked for, so ask "which kind?"
    if reading["intent"]["type"] == "root_cause" and reading["intent"]["answer_class"] is None:
        return True, "which_kind", KIND_OPTIONS

    # Rule 3: Haiku isn't sure, so ask "did you mean X?"
    if reading["unsure"]:
        return True, "confirm", ids

    # Clear question: answer it
    return False, None, []
