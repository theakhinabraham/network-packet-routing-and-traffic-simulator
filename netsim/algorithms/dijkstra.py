"""
Dijkstra's shortest-path algorithm using the custom Binary-Heap Priority Queue.

Edge weight = link latency (ms). Finds the MINIMUM-TOTAL-LATENCY route, which
may use more hops than the BFS route.

Implementation: "lazy deletion" Dijkstra.
  * When a shorter distance to v is found, a new (distance, v) entry is
    inserted into the heap instead of performing decrease-key.
  * Stale entries (distance larger than the recorded best) are skipped when
    they are extracted.
  * The search stops as soon as the goal is extracted (settled).

Complexity with adjacency lists and a binary heap:
  each edge relaxation can insert one heap entry, so the heap holds at most
  O(E) entries; each insert / extract costs O(log E) = O(log V)
  (because E <= V^2).  Total: O((V + E) log V) time, O(V + E) space.
  Inactive links and unusable vertices are skipped.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from netsim.data_structures.graph import Graph, Vertex
from netsim.data_structures.priority_queue import PriorityQueue


@dataclass
class DijkstraStep:
    current: str
    distance: float
    distances: dict[str, Optional[float]]   # best known distance (None = infinity)
    heap: list[list[Any]]                    # [[vertex, distance], ...] heap-array order
    settled: list[str]
    relaxed: list[dict]                      # [{from, to, old, new, improved}]
    stale: bool = False                      # True when the extracted entry was outdated

    def to_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class DijkstraResult:
    found: bool
    path: list[str]
    hops: int
    latency: float
    visit_order: list[str]
    steps: list[DijkstraStep] = field(default_factory=list)
    algorithm: str = "dijkstra"

    def to_dict(self, include_steps: bool = True) -> dict:
        d = {
            "algorithm": self.algorithm,
            "found": self.found,
            "path": self.path,
            "hops": self.hops,
            "latency": self.latency,
            "visit_order": self.visit_order,
        }
        if include_steps:
            d["steps"] = [s.to_dict() for s in self.steps]
        return d


def _fmt(d: float) -> Optional[float]:
    return None if d == math.inf else d


def dijkstra(
    graph: Graph,
    start_id: str,
    goal_id: Optional[str],
    active_only: bool = True,
    vertex_ok: Optional[Callable[[Vertex], bool]] = None,
    record_steps: bool = True,
) -> DijkstraResult:
    start = graph.get_vertex(start_id)
    if start is None:
        return DijkstraResult(False, [], 0, 0, [])

    dist: dict[str, float] = {v.id: math.inf for v in graph.vertices()}
    parent: dict[str, tuple[Vertex, Any]] = {}
    settled: set[str] = set()
    settle_order: list[str] = []
    steps: list[DijkstraStep] = []

    pq: PriorityQueue[Vertex] = PriorityQueue()
    dist[start.id] = 0
    pq.insert(start, 0)

    while not pq.is_empty():
        entry = pq.extract_entry()
        assert entry is not None
        current, d = entry.item, entry.priority

        if current.id in settled or d > dist[current.id]:
            if record_steps:
                steps.append(_step(current.id, d, dist, pq, settle_order, [], stale=True))
            continue  # stale heap entry (lazy deletion)

        settled.add(current.id)
        settle_order.append(current.id)
        relaxed: list[dict] = []

        if current.id != goal_id:
            for adj in current.adjacency:          # O(deg(current))
                nxt = adj.vertex
                if active_only and not adj.edge.active:
                    continue
                if vertex_ok is not None and not vertex_ok(nxt):
                    continue
                if nxt.id in settled:
                    continue
                new_d = d + adj.edge.latency
                old_d = dist[nxt.id]
                improved = new_d < old_d
                relaxed.append(
                    {"from": current.id, "to": nxt.id, "old": _fmt(old_d), "new": new_d, "improved": improved}
                )
                if improved:
                    dist[nxt.id] = new_d
                    parent[nxt.id] = (current, adj.edge)
                    pq.insert(nxt, new_d)          # O(log V)

        if record_steps:
            steps.append(_step(current.id, d, dist, pq, settle_order, relaxed))

        if current.id == goal_id:
            break

    if goal_id is None:
        return DijkstraResult(True, [], 0, 0, settle_order, steps)
    if dist.get(goal_id, math.inf) == math.inf:
        return DijkstraResult(False, [], 0, 0, settle_order, steps)

    path = [goal_id]
    node = goal_id
    while node != start_id:
        prev_vertex, _edge = parent[node]
        node = prev_vertex.id
        path.append(node)
    path.reverse()
    return DijkstraResult(True, path, len(path) - 1, dist[goal_id], settle_order, steps)


def _step(current, d, dist, pq, settle_order, relaxed, stale=False) -> DijkstraStep:
    return DijkstraStep(
        current=current,
        distance=d,
        distances={k: _fmt(v) for k, v in dist.items()},
        heap=[[e.item.id, e.priority] for e in pq.snapshot()],
        settled=list(settle_order),
        relaxed=relaxed,
        stale=stale,
    )
