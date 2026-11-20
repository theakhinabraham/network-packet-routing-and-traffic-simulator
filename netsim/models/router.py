"""Router (graph vertex payload): configuration + runtime buffers and counters."""

from __future__ import annotations

from dataclasses import dataclass, field

from netsim.data_structures.queue import Queue
from netsim.models.packet import Packet
from netsim.simulation.scheduler import PacketScheduler


@dataclass
class Router:
    id: str
    name: str
    x: float
    y: float
    buffer_capacity: int = 6       # max packets held (FIFO buffer + scheduler window)
    processing_rate: int = 1       # packets the router can transmit per tick
    online: bool = True
    # --- runtime ---
    buffer: Queue = field(default_factory=Queue)
    scheduler: PacketScheduler = field(default_factory=PacketScheduler)
    received: int = 0
    forwarded: int = 0
    delivered: int = 0
    dropped: int = 0
    peak_occupancy: int = 0

    def __post_init__(self) -> None:
        self.buffer.set_capacity(self.buffer_capacity)

    def occupancy(self) -> int:
        """Packets currently held by the router (FIFO buffer + scheduler)."""
        return self.buffer.size() + self.scheduler.size()

    def has_space(self) -> bool:
        return self.occupancy() < self.buffer_capacity

    def utilization(self) -> float:
        if self.buffer_capacity <= 0:
            return 100.0
        return min(100.0, self.occupancy() / self.buffer_capacity * 100)

    def set_capacity(self, capacity: int) -> None:
        self.buffer_capacity = max(1, int(capacity))
        self.buffer.set_capacity(self.buffer_capacity)

    def reset_runtime(self, window: int) -> None:
        self.buffer = Queue(self.buffer_capacity)
        self.scheduler = PacketScheduler(window)
        self.received = self.forwarded = self.delivered = self.dropped = self.peak_occupancy = 0

    def config(self) -> dict:
        return {
            "id": self.id, "name": self.name, "x": self.x, "y": self.y,
            "buffer_capacity": self.buffer_capacity, "processing_rate": self.processing_rate,
            "online": self.online,
        }
