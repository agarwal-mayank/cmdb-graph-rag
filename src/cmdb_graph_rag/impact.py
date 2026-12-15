"""Boss fight (#5): impacted_by(graph, ci), the blast radius of one failing CI.

Written by Mayank, test-first. The tests are in tests/test_impact.py.
"""

from __future__ import annotations

from collections import deque

import networkx as nx


def impacted_by(graph: nx.DiGraph, ci: str) -> set[str]:
    """Return every CI that is affected if `ci` fails: everything that needs it, directly or indirectly.

    - Arrows point from the CI that needs something to the CI it needs, so walk them backwards:
      `graph.predecessors(node)` gives the CIs that point at `node`.
    - Skip `connects_to` edges (peer links between a redundant pair): `graph.edges[u, v]["type"]`.
    - The CMDB has a dependency loop, so remember what you've already visited.
    - Don't include `ci` itself in the answer.
    - Retired CIs are still returned; the warning comes later, in the answer layer.
    """
    visited = {ci}
    queue = deque([ci])
    while queue:
        node = queue.popleft()                      # 1: take from the FRONT
        for needer in graph.predecessors(node):          # 2: who points AT node?
            if graph.edges[needer, node]["type"] == "connects_to":   # 3: which link do we skip?
                continue
            if needer in visited:              # 4: skip ones we've seen
                continue
            visited.add(needer)
            queue.append(needer)                   # 5: join the BACK of the line
    return visited - {ci}


def depends_on(graph: nx.DiGraph, ci: str) -> set[str]:
    """Return every CI that `ci` needs, directly or indirectly: where to look for a root cause.

    Boss fight #22, written by Mayank. Same walk as impacted_by, the other way round:
    - Arrows point from the CI that needs something to the CI it needs, so follow them
      forwards: `graph.successors(node)` gives the CIs that `node` points at.
    - Skip `connects_to` edges: `graph.edges[u, v]["type"]`. Careful, the arrow now runs node -> other.
    - Remember what you've visited (the loop again).
    - Don't include `ci` itself.
    """
    visited = {ci}
    queue = deque([ci])
    while queue:
        node = queue.popleft()
        for needed in graph.successors(node):                          # 1: what does node point AT?
            if graph.edges[node, needed]["type"] == "connects_to":  # 2, 3: which way does the arrow run?
                continue
            if needed in visited:
                continue
            visited.add(needed)
            queue.append(needed)
    return visited - {ci}
