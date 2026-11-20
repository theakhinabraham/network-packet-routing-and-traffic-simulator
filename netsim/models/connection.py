"""Network link between two routers (an undirected graph edge)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class Connection:
    id: str
    source: str
    target: str
    latency: float = 5          # propagation delay, simulated ms
    bandwidth: float = 100      # Mbps (= kilobits per simulated ms)
    active: bool = True
    # --- runtime state (reset with the simulation) ---
    busy_until: dict = field(default_factory=dict)   # "A>B" -> tick the transmitter is free
    packets_carried: int = 0

    def direction_key(self, from_id: str, to_id: str) -> str:
        return f"{from_id}>{to_id}"

    def other_end(self, router_id: str) -> str:
        return self.target if router_id == self.source else self.source

    def serialization_delay(self, payload_kb: float) -> int:
        """Ticks needed to push the packet onto the wire: size(kbit) / bandwidth(kbit/ms), at least 1."""
        return max(1, math.ceil(payload_kb * 8 / self.bandwidth))

    def is_free(self, from_id: str, to_id: str, tick: int) -> bool:
        return self.busy_until.get(self.direction_key(from_id, to_id), 0) <= tick

    def reset_runtime(self) -> None:
        self.busy_until = {}
        self.packets_carried = 0

    def config(self) -> dict:
        return {
            "id": self.id, "source": self.source, "target": self.target,
            "latency": self.latency, "bandwidth": self.bandwidth, "active": self.active,
        }

    def to_dict(self, tick: int = 0) -> dict:
        d = self.config()
        d["packets_carried"] = self.packets_carried
        d["busy"] = [k for k, v in self.busy_until.items() if v > tick]
        return d
