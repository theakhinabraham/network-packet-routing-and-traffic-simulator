"""
Breadth-First Search over the network graph, using the custom Queue.

BFS explores the graph level by level, so the first time it reaches the goal
it has found a path with the FEWEST LINKS (hops). It ignores latency, so the
BFS route is NOT necessarily the fastest route.

Rules:
  * inactive links are skipped when ``active_only`` is True
  * vertices rejected by ``vertex_ok`` (e.g. offline routers) are skipped,
    except the start vertex itself
  * neighbours are explored in adjacency-list order, so the result is
    deterministic for a given topology

Complexity with adjacency lists: every vertex is enqueued/dequeued at most
once (O(V)) and every adjacency entry is scanned once per endpoint (O(E)),
giving O(V + E) time and O(V) extra space (queue + visited + parent).
The initial lookup of the start vertex by id is an O(V) linear search.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from netsim.data_structures.graph import Graph, Vertex
from netsim.data_structures.queue import Queue


@dataclass
class BFSStep:
    current: str
    queue: list[str]            # queue contents (front -> back) after this step
    visited: list[str]          # visit order so far
    discovered: list[str]       # vertices newly discovered from ``current``
    explored: list[list[str]]   # edges examined from ``current`` [from, to]
    skipped: list[list[str]]    # edges skipped (inactive / unusable vertex)

    def to_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class BFSResult:
    found: bool
    path: list[str]
    hops: int
    latency: float
    visit_order: list[str]
    steps: list[BFSStep] = field(default_factory=list)
    algorithm: str = "bfs"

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


def bfs(
    graph: Graph,
    start_id: str,
    goal_id: Optional[str],
    active_only: bool = True,
    vertex_ok: Optional[Callable[[Vertex], bool]] = None,
    record_steps: bool = True,
) -> BFSResult:
    start = graph.get_vertex(start_id)
    if start is None:
        return BFSResult(False, [], 0, 0, [])

    queue: Queue[Vertex] = Queue()
    visited: set[str] = {start.id}               # auxiliary hash set, O(1) average
    parent: dict[str, tuple[Vertex, Any]] = {}   # child id -> (parent vertex, edge)
    visit_order: list[str] = []
    steps: list[BFSStep] = []

    queue.enqueue(start)
    found = start_id == goal_id

    while not queue.is_empty() and not found:
        current = queue.dequeue()
        assert current is not None
        visit_order.append(current.id)
        discovered: list[str] = []
        explored: list[list[str]] = []
        skipped: list[list[str]] = []

        for entry in current.adjacency:          # O(deg(current))
            nxt = entry.vertex
            if active_only and not entry.edge.active:
                skipped.append([current.id, nxt.id])
                continue
            if vertex_ok is not None and not vertex_ok(nxt):
                skipped.append([current.id, nxt.id])
                continue
            explored.append([current.id, nxt.id])
            if nxt.id in visited:
                continue
            visited.add(nxt.id)
            parent[nxt.id] = (current, entry.edge)
            discovered.append(nxt.id)
            queue.enqueue(nxt)
            if nxt.id == goal_id:
                found = True
                break

        if record_steps:
            steps.append(
                BFSStep(
                    current=current.id,
                    queue=[v.id for v in queue.to_list()],
                    visited=list(visit_order),
                    discovered=discovered,
                    explored=explored,
                    skipped=skipped,
                )
            )

    if goal_id is None or not found:
        return BFSResult(False if goal_id else True, [], 0, 0, visit_order, steps)

    if goal_id not in visit_order:
        visit_order.append(goal_id)
    path, latency = reconstruct_path(parent, start_id, goal_id)
    return BFSResult(True, path, len(path) - 1, latency, visit_order, steps)


def reconstruct_path(parent: dict, start_id: str, goal_id: str) -> tuple[list[str], float]:
    """Follow parent pointers from goal back to start, then reverse."""
    path = [goal_id]
    latency = 0.0
    node = goal_id
    while node != start_id:
        prev_vertex, edge = parent[node]
        latency += edge.latency
        node = prev_vertex.id
        path.append(node)
    path.reverse()
    return path, latency
