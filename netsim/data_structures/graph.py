"""
Undirected weighted Graph using an adjacency-list representation.

Structure
---------
* ``vertices`` – a custom LinkedList of ``Vertex`` objects.
* Every ``Vertex`` owns ``adjacency`` – a custom LinkedList of ``AdjEntry``.
  An ``AdjEntry`` holds a *direct reference* to the neighbouring Vertex and to
  the shared edge object (the network link). Because the reference is direct,
  algorithms walk from vertex to neighbour in O(1) without any lookup.
* ``edges`` – a LinkedList of every edge object (one per undirected link),
  used for rendering and counting.

An edge is any object with ``id, source, target, latency, active`` fields
(see ``netsim.models.connection.Connection``). A link between A and B is
stored once in ``edges`` and referenced from both A's and B's adjacency list,
so changing its latency/status updates both directions at once.

Complexity (V vertices, E edges, deg(v) = neighbours of v)
----------------------------------------------------------
  add_vertex ............ O(V)  (duplicate-id check by linear search)
  get_vertex(id) ........ O(V)  (linear search of the vertex list)
  remove_vertex ......... O(V + E)  (unlink every incident edge from neighbours)
  add_edge .............. O(V + deg)  (find both endpoints, check duplicates)
  remove_edge ........... O(V + deg(a) + deg(b) + E)
  get_edge(a, b) ........ O(V + deg(a))
  neighbours(v) ......... O(deg(v))
  space ................. O(V + E)
"""

from __future__ import annotations

from typing import Any, Callable, Generic, Iterator, Optional, Protocol, TypeVar

from .linked_list import LinkedList

D = TypeVar("D")


class EdgeLike(Protocol):
    id: str
    source: str
    target: str
    latency: float
    active: bool


class Vertex(Generic[D]):
    __slots__ = ("id", "data", "adjacency")

    def __init__(self, vid: str, data: D) -> None:
        self.id = vid
        self.data = data
        self.adjacency: LinkedList[AdjEntry] = LinkedList()

    def degree(self) -> int:
        return self.adjacency.size()

    def __repr__(self) -> str:
        return f"Vertex({self.id})"


class AdjEntry:
    __slots__ = ("vertex", "edge")

    def __init__(self, vertex: Vertex, edge: Any) -> None:
        self.vertex = vertex  # neighbouring vertex (direct reference)
        self.edge = edge      # shared link object

    @property
    def neighbor_id(self) -> str:
        return self.vertex.id


class Graph(Generic[D]):
    def __init__(self) -> None:
        self._vertices: LinkedList[Vertex[D]] = LinkedList()
        self._edges: LinkedList[Any] = LinkedList()

    # --------------------------------------------------------------- vertices
    def add_vertex(self, vid: str, data: D) -> Vertex[D]:
        if self.get_vertex(vid) is not None:
            raise ValueError(f"Vertex {vid} already exists")
        vertex = Vertex(vid, data)
        self._vertices.append(vertex)
        return vertex

    def get_vertex(self, vid: str) -> Optional[Vertex[D]]:
        return self._vertices.search(lambda v: v.id == vid)

    def has_vertex(self, vid: str) -> bool:
        return self.get_vertex(vid) is not None

    def get_data(self, vid: str) -> Optional[D]:
        v = self.get_vertex(vid)
        return v.data if v else None

    def remove_vertex(self, vid: str) -> list[Any]:
        """Remove a vertex and every edge touching it. Returns removed edges."""
        vertex = self.get_vertex(vid)
        if vertex is None:
            return []
        removed = []
        for entry in vertex.adjacency:
            # unlink the reverse entry from the neighbour's adjacency list
            entry.vertex.adjacency.remove(lambda e, edge=entry.edge: e.edge is edge)
            self._edges.remove(lambda e, edge=entry.edge: e is edge)
            removed.append(entry.edge)
        vertex.adjacency.clear()
        self._vertices.remove(lambda v: v is vertex)
        return removed

    def vertex_count(self) -> int:
        return self._vertices.size()

    def vertices(self) -> Iterator[Vertex[D]]:
        return iter(self._vertices)

    def vertex_list(self) -> LinkedList[Vertex[D]]:
        return self._vertices

    # ------------------------------------------------------------------ edges
    def add_edge(self, edge: Any) -> Any:
        if edge.source == edge.target:
            raise ValueError("Self-loops are not allowed")
        a = self.get_vertex(edge.source)
        b = self.get_vertex(edge.target)
        if a is None or b is None:
            raise ValueError("Both endpoints must exist")
        if self._find_entry(a, b.id) is not None:
            raise ValueError(f"{a.id} and {b.id} are already connected")
        a.adjacency.append(AdjEntry(b, edge))
        b.adjacency.append(AdjEntry(a, edge))
        self._edges.append(edge)
        return edge

    def get_edge(self, a_id: str, b_id: str) -> Optional[Any]:
        a = self.get_vertex(a_id)
        if a is None:
            return None
        entry = self._find_entry(a, b_id)
        return entry.edge if entry else None

    def get_edge_by_id(self, edge_id: str) -> Optional[Any]:
        return self._edges.search(lambda e: e.id == edge_id)

    def remove_edge(self, a_id: str, b_id: str) -> Optional[Any]:
        a = self.get_vertex(a_id)
        b = self.get_vertex(b_id)
        if a is None or b is None:
            return None
        entry = a.adjacency.remove(lambda e: e.vertex.id == b_id)
        if entry is None:
            return None
        b.adjacency.remove(lambda e: e.edge is entry.edge)
        self._edges.remove(lambda e: e is entry.edge)
        return entry.edge

    def update_edge(self, a_id: str, b_id: str, **changes: Any) -> Optional[Any]:
        edge = self.get_edge(a_id, b_id)
        if edge is None:
            return None
        for key, value in changes.items():
            setattr(edge, key, value)
        return edge

    def edge_count(self) -> int:
        return self._edges.size()

    def edges(self) -> Iterator[Any]:
        return iter(self._edges)

    # -------------------------------------------------------------- adjacency
    def neighbors(self, vid: str, active_only: bool = False) -> list[str]:
        """IDs of adjacent vertices (list returned for display/convenience)."""
        vertex = self.get_vertex(vid)
        if vertex is None:
            return []
        out = []
        for entry in vertex.adjacency:
            if active_only and not entry.edge.active:
                continue
            out.append(entry.vertex.id)
        return out

    def is_connected(
        self,
        a_id: str,
        b_id: str,
        active_only: bool = True,
        vertex_ok: Optional[Callable[[Vertex[D]], bool]] = None,
    ) -> bool:
        """Reachability test using BFS over the adjacency lists."""
        from netsim.algorithms.bfs import bfs  # local import avoids a cycle

        result = bfs(self, a_id, b_id, active_only=active_only, vertex_ok=vertex_ok)
        return result.found

    def is_fully_connected(self, active_only: bool = True) -> bool:
        """True when every vertex is reachable from the first one."""
        from netsim.algorithms.bfs import bfs

        first = self._vertices.first()
        if first is None:
            return True
        result = bfs(self, first.id, None, active_only=active_only)
        return len(result.visit_order) == self.vertex_count()

    # ---------------------------------------------------------------- private
    @staticmethod
    def _find_entry(vertex: Vertex[D], neighbor_id: str) -> Optional[AdjEntry]:
        return vertex.adjacency.search(lambda e: e.vertex.id == neighbor_id)
