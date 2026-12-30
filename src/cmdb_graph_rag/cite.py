"""Check that an answer only cites what the graph really holds (Level 5). Boss fight: Mayank writes path_is_real.

Edges point from the needer to the needed: graph.has_edge("CI0001", "CI0013") is True because
the business service CI0001 depends on CI0013. The edge type is in graph.edges[a, b]["type"].
"""


def path_is_real(graph, path: list[str]) -> bool:
    """True if every step of the path is a real link, walked in the direction the edges point.

    path is a list of CI ids, e.g. ["CI0001", "CI0013", "CI0100"], meaning CI0001 -> CI0013 -> CI0100.
    - An empty path is not real.
    - Every id must be a CI in the graph (`ci in graph`).
    - Each neighbouring pair (a, b) must be an edge a -> b (`graph.has_edge(a, b)`), and not a
      "connects_to" peer link, which impact and root cause never walk.
    """
    # ____ your code here ____
    if not path:
        return False

    for ci in path:
        if ci not in graph:
            return False

    for a, b in zip(path, path[1:]):
        if not graph.has_edge(a, b):
            return False
        if graph.edges[a, b]["type"] == "connects_to":
            return False

    return True
