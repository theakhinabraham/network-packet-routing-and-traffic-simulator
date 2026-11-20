"""
NetworkManager – owns the topology Graph (routers = vertices, links = edges)
and provides the editing operations used by the topology editor.

The default demo network (8 routers) is defined here. Its latencies are chosen
so that BFS and Dijkstra give *different* answers for R1 -> R4:

  BFS (fewest hops) ......... R1 - R2 - R3 - R4            3 hops, 26 ms
  Dijkstra (lowest latency) . R1 - R2 - R7 - R8 - R4       4 hops, 12 ms

Two links start inactive (R1-R8 and R3-R7) so they can be toggled on in a demo.
"""

from __future__ import annotations

import copy
from typing import Any, Iterator, Optional

from netsim.data_structures.graph import Graph
from netsim.models.connection import Connection
from netsim.models.router import Router

DEFAULT_TOPOLOGY: dict[str, Any] = {
    "routers": [
        {"id": "R1", "name": "Core Gateway", "x": 90, "y": 280, "buffer_capacity": 8, "processing_rate": 2},
        {"id": "R2", "name": "North Edge", "x": 290, "y": 120, "buffer_capacity": 6, "processing_rate": 1},
        {"id": "R3", "name": "North Relay", "x": 560, "y": 90, "buffer_capacity": 5, "processing_rate": 1},
        {"id": "R4", "name": "Data Center", "x": 900, "y": 280, "buffer_capacity": 8, "processing_rate": 2},
        {"id": "R5", "name": "South Edge", "x": 290, "y": 450, "buffer_capacity": 6, "processing_rate": 1},
        {"id": "R6", "name": "South Relay", "x": 600, "y": 470, "buffer_capacity": 5, "processing_rate": 1},
        {"id": "R7", "name": "Metro A", "x": 430, "y": 315, "buffer_capacity": 4, "processing_rate": 1},
        {"id": "R8", "name": "Metro B", "x": 730, "y": 250, "buffer_capacity": 4, "processing_rate": 1},
    ],
    "links": [
        {"source": "R1", "target": "R2", "latency": 4, "bandwidth": 100},
        {"source": "R2", "target": "R3", "latency": 12, "bandwidth": 100},
        {"source": "R3", "target": "R4", "latency": 10, "bandwidth": 100},
        {"source": "R1", "target": "R5", "latency": 3, "bandwidth": 100},
        {"source": "R5", "target": "R6", "latency": 5, "bandwidth": 50},
        {"source": "R6", "target": "R4", "latency": 15, "bandwidth": 100},
        {"source": "R2", "target": "R7", "latency": 3, "bandwidth": 50},
        {"source": "R7", "target": "R8", "latency": 2, "bandwidth": 50},
        {"source": "R8", "target": "R4", "latency": 3, "bandwidth": 100},
        {"source": "R3", "target": "R6", "latency": 4, "bandwidth": 100},
        {"source": "R5", "target": "R7", "latency": 6, "bandwidth": 50},
        {"source": "R6", "target": "R8", "latency": 3, "bandwidth": 100},
        {"source": "R1", "target": "R8", "latency": 2, "bandwidth": 200, "active": False},
        {"source": "R3", "target": "R7", "latency": 1, "bandwidth": 100, "active": False},
    ],
}


def default_topology() -> dict[str, Any]:
    return copy.deepcopy(DEFAULT_TOPOLOGY)


class NetworkManager:
    def __init__(self, scheduler_window: int = 4) -> None:
        self.graph: Graph[Router] = Graph()
        self.scheduler_window = scheduler_window
        self._link_seq = 0
        self._router_seq = 0

    # ---------------------------------------------------------------- routers
    def add_router(
        self,
        router_id: Optional[str] = None,
        name: Optional[str] = None,
        x: float = 500,
        y: float = 280,
        buffer_capacity: int = 6,
        processing_rate: int = 1,
        online: bool = True,
    ) -> Router:
        if router_id is None:
            router_id = self._next_router_id()
        router_id = str(router_id).strip()
        if not router_id:
            raise ValueError("Router ID is required")
        if self.graph.has_vertex(router_id):
            raise ValueError(f"Router {router_id} already exists")
        router = Router(
            id=router_id,
            name=(name or f"Router {router_id}").strip(),
            x=float(x),
            y=float(y),
            buffer_capacity=max(1, int(buffer_capacity)),
            processing_rate=max(1, int(processing_rate)),
            online=bool(online),
        )
        router.reset_runtime(self.scheduler_window)
        self.graph.add_vertex(router_id, router)
        return router

    def remove_router(self, router_id: str) -> tuple[Optional[Router], list[Connection]]:
        router = self.get_router(router_id)
        if router is None:
            return None, []
        removed = self.graph.remove_vertex(router_id)
        return router, removed

    def get_router(self, router_id: str) -> Optional[Router]:
        return self.graph.get_data(router_id)

    def update_router(self, router_id: str, **fields: Any) -> Router:
        router = self.get_router(router_id)
        if router is None:
            raise ValueError(f"Router {router_id} not found")
        if "name" in fields and fields["name"] is not None:
            router.name = str(fields["name"]).strip() or router.name
        if "x" in fields:
            router.x = float(fields["x"])
        if "y" in fields:
            router.y = float(fields["y"])
        if "buffer_capacity" in fields:
            router.set_capacity(int(fields["buffer_capacity"]))
        if "processing_rate" in fields:
            router.processing_rate = max(1, min(16, int(fields["processing_rate"])))
        if "online" in fields:
            router.online = bool(fields["online"])
        return router

    def routers(self) -> Iterator[Router]:
        for vertex in self.graph.vertices():
            yield vertex.data

    def router_count(self) -> int:
        return self.graph.vertex_count()

    # ------------------------------------------------------------------ links
    def connect(
        self,
        source: str,
        target: str,
        latency: float = 5,
        bandwidth: float = 100,
        active: bool = True,
        link_id: Optional[str] = None,
    ) -> Connection:
        latency = float(latency)
        bandwidth = float(bandwidth)
        if latency < 1:
            raise ValueError("Latency must be at least 1 ms")
        if bandwidth <= 0:
            raise ValueError("Bandwidth must be positive")
        if link_id is None:
            self._link_seq += 1
            link_id = f"L{self._link_seq}"
            while self.graph.get_edge_by_id(link_id) is not None:
                self._link_seq += 1
                link_id = f"L{self._link_seq}"
        conn = Connection(id=link_id, source=source, target=target,
                          latency=latency, bandwidth=bandwidth, active=bool(active))
        self.graph.add_edge(conn)  # validates endpoints, duplicates, self-loops
        return conn

    def disconnect(self, link_id: str) -> Optional[Connection]:
        link = self.get_link(link_id)
        if link is None:
            return None
        return self.graph.remove_edge(link.source, link.target)

    def get_link(self, link_id: str) -> Optional[Connection]:
        return self.graph.get_edge_by_id(link_id)

    def update_link(self, link_id: str, **fields: Any) -> Connection:
        link = self.get_link(link_id)
        if link is None:
            raise ValueError(f"Link {link_id} not found")
        if "latency" in fields:
            value = float(fields["latency"])
            if value < 1:
                raise ValueError("Latency must be at least 1 ms")
            link.latency = value
        if "bandwidth" in fields:
            value = float(fields["bandwidth"])
            if value <= 0:
                raise ValueError("Bandwidth must be positive")
            link.bandwidth = value
        if "active" in fields:
            link.active = bool(fields["active"])
        return link

    def links(self) -> Iterator[Connection]:
        return self.graph.edges()

    def link_count(self) -> int:
        return self.graph.edge_count()

    # ---------------------------------------------------------- configuration
    def to_config(self) -> dict[str, Any]:
        return {
            "routers": [r.config() for r in self.routers()],
            "links": [l.config() for l in self.links()],
        }

    def load_config(self, config: dict[str, Any]) -> None:
        """Replace the whole topology. Validates before touching current state."""
        fresh = NetworkManager(self.scheduler_window)
        for r in config.get("routers", []):
            fresh.add_router(
                router_id=r["id"], name=r.get("name"), x=r.get("x", 500), y=r.get("y", 280),
                buffer_capacity=r.get("buffer_capacity", 6),
                processing_rate=r.get("processing_rate", 1), online=r.get("online", True),
            )
        for l in config.get("links", []):
            fresh.connect(
                l["source"], l["target"], latency=l.get("latency", 5),
                bandwidth=l.get("bandwidth", 100), active=l.get("active", True),
                link_id=l.get("id"),
            )
        self.graph = fresh.graph
        self._link_seq = max(fresh._link_seq, self._max_numeric_suffix("L", (l.id for l in self.links())))
        self._router_seq = self._max_numeric_suffix("R", (r.id for r in self.routers()))

    def reset_runtime(self) -> None:
        for router in self.routers():
            router.reset_runtime(self.scheduler_window)
        for link in self.links():
            link.reset_runtime()

    def set_scheduler_window(self, window: int) -> None:
        self.scheduler_window = window
        for router in self.routers():
            router.scheduler.window = window

    # ---------------------------------------------------------------- helpers
    def _next_router_id(self) -> str:
        self._router_seq = max(self._router_seq, self._max_numeric_suffix("R", (r.id for r in self.routers())))
        self._router_seq += 1
        return f"R{self._router_seq}"

    @staticmethod
    def _max_numeric_suffix(prefix: str, ids: Iterator[str]) -> int:
        best = 0
        for i in ids:
            if i.startswith(prefix) and i[len(prefix):].isdigit():
                best = max(best, int(i[len(prefix):]))
        return best
