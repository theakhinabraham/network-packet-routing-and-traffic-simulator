"""Routing facade: pick BFS or Dijkstra and compare the two."""

from __future__ import annotations

from typing import Callable, Optional

from netsim.data_structures.graph import Graph, Vertex

from .bfs import BFSResult, bfs
from .dijkstra import DijkstraResult, dijkstra

ALGORITHMS = ("dijkstra", "bfs")


def compute_route(
    graph: Graph,
    source: str,
    destination: str,
    algorithm: str = "dijkstra",
    vertex_ok: Optional[Callable[[Vertex], bool]] = None,
    record_steps: bool = False,
) -> BFSResult | DijkstraResult:
    if algorithm == "bfs":
        return bfs(graph, source, destination, vertex_ok=vertex_ok, record_steps=record_steps)
    return dijkstra(graph, source, destination, vertex_ok=vertex_ok, record_steps=record_steps)


def compare_routes(
    graph: Graph,
    source: str,
    destination: str,
    vertex_ok: Optional[Callable[[Vertex], bool]] = None,
) -> dict:
    b = bfs(graph, source, destination, vertex_ok=vertex_ok, record_steps=True)
    d = dijkstra(graph, source, destination, vertex_ok=vertex_ok, record_steps=True)
    return {"bfs": b.to_dict(), "dijkstra": d.to_dict()}
