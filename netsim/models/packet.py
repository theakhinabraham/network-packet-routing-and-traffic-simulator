"""Simulated data packet."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

PRIORITY_NAMES = ["Critical", "High", "Normal", "Low"]   # index = heap priority (lower first)


def priority_from_name(name: str | int) -> int:
    if isinstance(name, int):
        if 0 <= name < len(PRIORITY_NAMES):
            return name
        raise ValueError(f"Invalid priority {name}")
    for i, n in enumerate(PRIORITY_NAMES):
        if n.lower() == str(name).lower():
            return i
    raise ValueError(f"Invalid priority {name!r}")


class PacketStatus:
    CREATED = "Created"
    QUEUED = "Queued"            # waiting in a router's FIFO buffer
    PROCESSING = "Processing"    # inside the router's priority scheduler window
    IN_TRANSIT = "In Transit"    # on a link between two routers
    DELIVERED = "Delivered"
    DROPPED = "Dropped"

    FINAL = (DELIVERED, DROPPED)
    ALL = (CREATED, QUEUED, PROCESSING, IN_TRANSIT, DELIVERED, DROPPED)


@dataclass
class Packet:
    id: str
    source: str
    destination: str
    priority: int
    payload_kb: float
    created_at: str              # wall-clock creation timestamp (ISO)
    created_tick: int            # simulation timestamp
    algorithm: str
    origin: str = "manual"       # manual | auto
    current: Optional[str] = None
    status: str = PacketStatus.CREATED
    route: list[str] = field(default_factory=list)
    route_index: int = 0         # position of ``current`` inside ``route``
    hops: int = 0                # links traversed so far
    link_latency: float = 0      # accumulated propagation + serialization delay
    queue_delay: int = 0         # accumulated waiting time inside routers
    estimated_latency: float = 0 # route cost computed by the routing algorithm
    delivered_tick: Optional[int] = None
    dropped_tick: Optional[int] = None
    drop_reason: Optional[str] = None
    drop_router: Optional[str] = None
    reroutes: int = 0
    # transit state
    link_from: Optional[str] = None
    link_to: Optional[str] = None
    depart_tick: Optional[int] = None
    arrive_tick: Optional[int] = None
    enqueued_tick: Optional[int] = None

    @property
    def priority_name(self) -> str:
        return PRIORITY_NAMES[self.priority]

    @property
    def is_final(self) -> bool:
        return self.status in PacketStatus.FINAL

    @property
    def total_latency(self) -> Optional[int]:
        """End-to-end delay = delivery time - creation time (queueing + links)."""
        if self.delivered_tick is None:
            return None
        return self.delivered_tick - self.created_tick

    def next_hop(self) -> Optional[str]:
        if self.route_index + 1 < len(self.route):
            return self.route[self.route_index + 1]
        return None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "source": self.source,
            "destination": self.destination,
            "current": self.current,
            "priority": self.priority,
            "priority_name": self.priority_name,
            "payload_kb": self.payload_kb,
            "created_at": self.created_at,
            "created_tick": self.created_tick,
            "status": self.status,
            "route": self.route,
            "route_index": self.route_index,
            "hops": self.hops,
            "link_latency": self.link_latency,
            "queue_delay": self.queue_delay,
            "estimated_latency": self.estimated_latency,
            "total_latency": self.total_latency,
            "delivered_tick": self.delivered_tick,
            "dropped_tick": self.dropped_tick,
            "drop_reason": self.drop_reason,
            "drop_router": self.drop_router,
            "reroutes": self.reroutes,
            "algorithm": self.algorithm,
            "origin": self.origin,
            "link_from": self.link_from,
            "link_to": self.link_to,
            "depart_tick": self.depart_tick,
            "arrive_tick": self.arrive_tick,
        }
