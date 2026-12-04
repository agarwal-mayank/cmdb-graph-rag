"""Load the generated CMDB files and turn them into a NetworkX graph."""

from __future__ import annotations

import json
from pathlib import Path

import networkx as nx

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_cis(data_dir: Path = DATA_DIR) -> list[dict]:
    return read_jsonl(data_dir / "cis.jsonl")


def load_relationships(data_dir: Path = DATA_DIR) -> list[dict]:
    return read_jsonl(data_dir / "relationships.jsonl")


def build_graph(cis: list[dict], relationships: list[dict]) -> nx.DiGraph:
    """One node per CI (with all its attributes), one edge per relationship.

    Edges point from the CI that needs something to the CI it needs, and carry
    their relationship `type`. `connects_to` peer links are stored once, as
    written; graph walks for impact should skip them.
    """
    graph = nx.DiGraph()
    for ci in cis:
        graph.add_node(ci["id"], **ci)
    for rel in relationships:
        graph.add_edge(rel["source"], rel["target"], type=rel["type"])
    return graph


def load_graph(data_dir: Path = DATA_DIR) -> nx.DiGraph:
    """The CMDB as the graph sees it. Hidden relationships are deliberately not loaded."""
    return build_graph(load_cis(data_dir), load_relationships(data_dir))
