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
