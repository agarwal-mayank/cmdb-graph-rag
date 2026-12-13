"""Entity linking (Level 3, #20): find the CI a question is about.

Three steps, cheapest and safest first. The method that found the CI is recorded.

1. exact: a CI's name appears in the question as written ("If qf-san-n-03 fails...").
   Normalised too: case, dashes, underscores and spaces ignored, so "booking_db_prod"
   matches "booking-db-prod". The longest name wins ("Quill Routes v2" over "Quill Routes").
2. fuzzy: compare words, not letters ("North DC SAN 02" -> qf-san-n-02). Each CI name is
   split into words; the score is the share of its words found in the question (a whole
   word counts 1, a question word that only starts a name word, "track" for "trackportal",
   counts half). Short words ("n", "02", "db") only count when a longer word also matches,
   so "DC" or "02" alone can't pick a CI. If the question names a class ("db", "box",
   "storage"), candidates of that class are preferred over a higher-scoring one that isn't.
3. vector: if nothing matches, the vector search's top result (Level 2). Last resort:
   embeddings put "SAN 02" and "SAN 03" very close together.

Every CI with the chosen name is returned, with a warning when there is more than one.
"""

from __future__ import annotations

import re

import networkx as nx

# Word forms from the CMDB's naming convention (docs/schema.md): sites are n / s / c in host names.
SYNONYMS = {
    "north": "n", "south": "s", "cloud": "c",
    "database": "db", "databases": "db",
    "first": "1", "second": "2", "third": "3",
}
STOPWORDS = {"a", "an", "the", "of", "to", "is", "in", "on", "and", "for", "what", "which",
             "where", "how", "many", "does", "do", "if", "all", "are", "our", "your", "my", "qf"}
# Words in a question that hint at the class of CI meant.
CLASS_HINTS = {
    "db": "database", "database": "database",
    "server": "app_server", "box": "app_server",
    "host": "host", "vm": "host",
    "san": "storage", "storage": "storage", "array": "storage", "blob": "storage",
    "service": "business_service", "app": "application", "application": "application",
    "switch": "network_device", "router": "network_device", "firewall": "network_device",
}
FUZZY_THRESHOLD = 0.5


def _squash(text: str) -> str:
    """Lower case with separators removed: 'Booking_DB-prod' -> 'bookingdbprod'."""
    return re.sub(r"[\s_\-]+", "", text.lower())


def words(text: str) -> list[str]:
    """Lower-case words, synonyms applied, leading zeros dropped ('006' -> '6')."""
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        w = SYNONYMS.get(w, w)
        if w.isdigit():
            w = str(int(w))
        out.append(w)
    return out


def _is_short(word: str) -> bool:
    return len(word) <= 2 or word.isdigit()


def _match(q_word: str, n_word: str) -> float:
    """1 for the same word, 0.5 for a long question word that starts a name word ('track' -> 'trackportal')."""
    if q_word == n_word:
        return 1.0
    return 0.5 if len(q_word) >= 4 and n_word.startswith(q_word) else 0.0


def fuzzy_score(question_words: list[str], name: str) -> float:
    name_words = [w for w in words(name) if w not in STOPWORDS]
    if not name_words:
        return 0.0
    hit = [max((_match(q, n) for q in question_words), default=0.0) for n in name_words]
    if not any(h and not _is_short(n) for h, n in zip(hit, name_words)):
        return 0.0  # only short words matched: "DC", "02" or "n" alone prove nothing
    return sum(hit) / len(name_words)


def _all_named(graph: nx.DiGraph, ci: str) -> list[str]:
    name = graph.nodes[ci]["name"]
    return sorted(n for n, d in graph.nodes(data=True) if d["name"] == name)


def _result(graph, ids, method, score=None):
    ids = sorted(set(ids))
    warnings = []
    if len(ids) > 1:
        warnings.append(f"ambiguous: {len(ids)} CIs match ({', '.join(graph.nodes[i]['name'] for i in ids)})")
    return {"ids": ids, "method": method, "score": score, "warnings": warnings}


def link(question: str, graph: nx.DiGraph, vector_index=None) -> dict:
    """Return {"ids", "method", "score", "warnings"} for the CI the question is about."""
    # 1. exact, then normalised: the longest name found in the question.
    q_lower, q_squashed = question.lower(), _squash(question)
    for method, found in (
        ("exact", lambda name: re.search(rf"(?<![\w-]){re.escape(name.lower())}(?![\w-])", q_lower)),
        ("normalised", lambda name: len(_squash(name)) >= 6 and _squash(name) in q_squashed),
    ):
        hits = [n for n, d in graph.nodes(data=True) if found(d["name"])]
        if hits:
            longest = max(len(graph.nodes[n]["name"]) for n in hits)
            ids = [n for n in hits if len(graph.nodes[n]["name"]) == longest]
            return _result(graph, ids, method)

    # 2. fuzzy: share of the name's words found in the question.
    q_words = [w for w in words(question) if w not in STOPWORDS]
    hinted = {CLASS_HINTS[w] for w in q_words if w in CLASS_HINTS}
    scored = {}
    for n, d in graph.nodes(data=True):
        s = fuzzy_score(q_words, d["name"])
        if s >= FUZZY_THRESHOLD:
            scored[n] = (d["class"] in hinted, s)
    if scored:
        best = max(scored.values())
        ids = [n for n, v in scored.items() if v == best]
        return _result(graph, [i for ci in ids for i in _all_named(graph, ci)], "fuzzy", round(best[1], 3))

    # 3. vector: the closest CI by meaning.
    if vector_index is not None:
        top = vector_index.search(question, k=1)[0]
        return _result(graph, _all_named(graph, top), "vector")
    return _result(graph, [], "none")
