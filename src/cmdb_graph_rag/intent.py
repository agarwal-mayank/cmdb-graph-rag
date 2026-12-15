"""Question parsing (Level 3, #21): what is the question asking for? Keyword rules, no AI.

Returns the question type, the class of CI the answer should be, the attribute a lookup
wants, and the filters a counting question sets. Pass the linked CI's name to remove it
first, so a word inside a name ("Customer Support") can't be read as part of the question.

The rules were written with all 40 exam questions in view, so they are not a blind test.
Some cues came from the messy questions: "hit", "down" and "running on", and checking
dependency words before failure words (M04: "...is failing, which databases does the
bridge depend on?"). A held-out set of new questions is the fair check.
"""

from __future__ import annotations

import re

# Checked in this order: the first type whose cue appears wins.
TYPE_CUES = [
    ("counting", [r"\bhow many\b", r"\bnumber of\b", r"\bcount\b"]),
    ("root_cause", [r"\bdepends? on\b", r"\bdepending on\b", r"\brel(y|ies) on\b", r"\bruns? on\b",
                    r"\brunning on\b", r"\bhosted on\b", r"\bneeds?\b"]),
    ("impact", [r"\bfail(s|ed|ing)?\b", r"\bdown\b", r"\baffected\b", r"\bimpacted\b", r"\bhit\b",
                r"\boutage\b", r"\bbroken\b", r"\bbreaks?\b"]),
]

# Longer phrases first, so "app servers" isn't read as "servers".
CLASS_WORDS = [
    (r"\bbusiness services?\b", "business_service"),
    (r"\bapp servers?\b", "app_server"),
    (r"\bload balancers?\b", "load_balancer"),
    (r"\bnetwork devices?\b", "network_device"),
    (r"\bstorage( arrays?)?\b", "storage"),
    (r"\bphysical servers?\b", "host"),
    (r"\bvirtual machines?\b|\bvms?\b", "host"),
    (r"\bhosts?\b", "host"),
    (r"\bdatabases?\b|\bdbs?\b", "database"),
    (r"\bapplications?\b|\bapps\b", "application"),
    (r"\bfirewalls?\b|\bswitch(es)?\b|\brouters?\b", "network_device"),
    (r"\bservices?\b", "business_service"),
]
# An impact question that names no class asks about business services (what users feel).
DEFAULT_IMPACT_CLASS = "business_service"

LOOKUP_CUES = [
    (r"\bsupport group\b|\blooks? after\b|\bsupports?\b", "support_group"),
    (r"\bowns?\b|\bowner\b", "owner_group"),
    (r"\bvendor\b|\bwho makes\b|\bsupplier\b", "vendor"),
    (r"\benvironment\b", "environment"),
    (r"\bwhere\b|\blocated\b|\blocation\b|\bwhich (site|data ?cent(re|er))\b", "location"),
]

FILTER_CUES = [
    (r"\bnorth dc\b", "location", "North DC"),
    (r"\bsouth dc\b", "location", "South DC"),
    (r"\bcloud( region a)?\b", "location", "Cloud Region A"),
    (r"\bproduction\b|\bprod\b", "environment", "production"),
    (r"\btest\b", "environment", "test"),
    (r"\bdr\b|\bdisaster recovery\b", "environment", "dr"),
    (r"\bretired\b", "status", "retired"),
    (r"\bmaintenance\b", "status", "maintenance"),
    (r"\bsaas\b", "product_type", "saas"),
    (r"\bin-house\b", "product_type", "in-house"),
    (r"\bcommercial\b|\bbought\b", "product_type", "commercial"),
    (r"\bhigh criticality\b|\bhigh[- ]critical\b", "criticality", "high"),
    (r"\bmedium criticality\b", "criticality", "medium"),
    (r"\blow criticality\b", "criticality", "low"),
    (r"\bphysical\b", "virtual", False),
    (r"\bvirtual\b|\bvms?\b", "virtual", True),
    (r"\bfirewalls?\b", "device_type", "firewall"),
    (r"\bswitch(es)?\b", "device_type", "switch"),
    (r"\brouters?\b", "device_type", "router"),
]


def _first_class(text: str) -> str | None:
    for pattern, cls in CLASS_WORDS:
        if re.search(pattern, text):
            return cls
    return None


def parse(question: str, ci_name: str | None = None) -> dict:
    """{"type", "answer_class", "attribute", "filters"} for one question."""
    text = question.lower()
    if ci_name:
        text = text.replace(ci_name.lower(), " ")

    qtype = next((t for t, cues in TYPE_CUES if any(re.search(c, text) for c in cues)), "lookup")
    out = {"type": qtype, "answer_class": None, "attribute": None, "filters": None}

    if qtype == "impact":
        out["answer_class"] = _first_class(text) or DEFAULT_IMPACT_CLASS
    elif qtype == "root_cause":
        out["answer_class"] = _first_class(text)
    elif qtype == "lookup":
        out["attribute"] = next((a for p, a in LOOKUP_CUES if re.search(p, text)), None)
    else:
        filters = {}
        cls = _first_class(text)
        if cls:
            filters["class"] = cls
        for pattern, field, value in FILTER_CUES:
            if field not in filters and re.search(pattern, text):
                filters[field] = value
        out["filters"] = filters
    return out
