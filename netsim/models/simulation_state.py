"""Simulation lifecycle states, settings and log events."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


class SimState:
    IDLE = "Idle"
    RUNNING = "Running"
    PAUSED = "Paused"
    COMPLETED = "Completed"


@dataclass
class Settings:
    algorithm: str = "dijkstra"            # dijkstra | bfs
    speed: float = 1.0                     # 0.5 | 1 | 2 | 5 (visual/execution rate, client-driven)
    scheduler_window: int = 4              # packets the priority scheduler may hold per router
    congestion_low: int = 30               # 0..low %        -> Low
    congestion_moderate: int = 60          # low..moderate % -> Moderate
    congestion_high: int = 85              # moderate..high% -> High, above -> Critical
    auto_generate: bool = False
    generation_rate: float = 0.5           # packets per tick (fractional rates accumulate)
    seed: int = 42                         # RNG seed for automatic traffic (determinism)
    priority_mix: dict = field(default_factory=lambda: {"Critical": 10, "High": 20, "Normal": 50, "Low": 20})
    payload_choices: list = field(default_factory=lambda: [1, 4, 16, 64])
    max_hops: int = 16                     # TTL
    log_limit: int = 4000                  # oldest log events are removed beyond this

    def to_dict(self) -> dict:
        return asdict(self)

    def update(self, data: dict) -> None:
        for key, value in data.items():
            if not hasattr(self, key):
                continue
            current = getattr(self, key)
            if isinstance(current, bool):
                value = bool(value)
            elif isinstance(current, int) and not isinstance(current, bool):
                value = int(value)
            elif isinstance(current, float):
                value = float(value)
            setattr(self, key, value)
        self.validate()

    def validate(self) -> None:
        if self.algorithm not in ("dijkstra", "bfs"):
            self.algorithm = "dijkstra"
        self.scheduler_window = max(1, min(32, self.scheduler_window))
        self.congestion_low = max(1, min(98, self.congestion_low))
        self.congestion_moderate = max(self.congestion_low + 1, min(99, self.congestion_moderate))
        self.congestion_high = max(self.congestion_moderate + 1, min(100, self.congestion_high))
        self.generation_rate = max(0.0, min(20.0, self.generation_rate))
        self.max_hops = max(2, min(64, self.max_hops))
        self.log_limit = max(200, min(50000, self.log_limit))
        if self.speed not in (0.5, 1.0, 2.0, 5.0):
            self.speed = 1.0
        mix = {}
        for name in ("Critical", "High", "Normal", "Low"):
            try:
                mix[name] = max(0.0, float((self.priority_mix or {}).get(name, 0)))
            except (TypeError, ValueError):
                mix[name] = 0.0
        if sum(mix.values()) <= 0:
            mix = {"Critical": 10, "High": 20, "Normal": 50, "Low": 20}
        self.priority_mix = mix
        payloads = []
        for v in self.payload_choices or []:
            try:
                f = float(v)
            except (TypeError, ValueError):
                continue
            if 0 < f <= 1024:
                payloads.append(f)
        self.payload_choices = payloads or [1, 4, 16, 64]


@dataclass
class LogEvent:
    seq: int
    tick: int
    type: str
    message: str
    packet_id: str | None = None
    router_id: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


EVENT_TYPES = [
    "packet_created", "packet_enqueued", "packet_dequeued", "packet_scheduled",
    "packet_transmitted", "packet_received", "packet_delivered", "packet_dropped",
    "packet_rerouted", "router_added", "router_removed", "router_updated",
    "router_online", "router_offline", "link_added", "link_removed",
    "link_activated", "link_deactivated", "link_updated", "simulation",
]
