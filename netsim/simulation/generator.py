"""
PacketGenerator – automatic traffic.

Determinism: all random choices come from ``random.Random(seed)``, so the same
topology + settings + seed + sequence of user actions produces exactly the same
packets on every run (used by the tests).

Rate: ``generation_rate`` packets per tick. Fractional rates accumulate, e.g.
0.5 creates one packet every second tick.
"""

from __future__ import annotations

import random
from typing import Optional

from netsim.models.packet import PRIORITY_NAMES


class PacketGenerator:
    def __init__(self, seed: int = 42) -> None:
        self.seed = seed
        self.rng = random.Random(seed)
        self._accumulator = 0.0

    def reset(self, seed: Optional[int] = None) -> None:
        if seed is not None:
            self.seed = seed
        self.rng = random.Random(self.seed)
        self._accumulator = 0.0

    def due(self, rate: float) -> int:
        """How many packets should be generated this tick."""
        self._accumulator += max(0.0, rate)
        count = int(self._accumulator)
        self._accumulator -= count
        return count

    def pick(
        self,
        router_ids: list[str],
        priority_mix: dict[str, float],
        payload_choices: list[float],
    ) -> Optional[tuple[str, str, int, float]]:
        """Choose (source, destination, priority, payload) for one packet."""
        if len(router_ids) < 2:
            return None
        source = self.rng.choice(router_ids)
        destination = self.rng.choice([r for r in router_ids if r != source])
        weights = [max(0.0, float(priority_mix.get(name, 0))) for name in PRIORITY_NAMES]
        if sum(weights) <= 0:
            weights = [1.0] * len(PRIORITY_NAMES)
        priority = self.rng.choices(range(len(PRIORITY_NAMES)), weights=weights)[0]
        payload = float(self.rng.choice(payload_choices or [4]))
        return source, destination, priority, payload
