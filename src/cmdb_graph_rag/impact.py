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
    raise NotImplementedError("Mayank's boss fight: write the breadth-first search here")
