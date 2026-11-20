"""Small shared helpers."""

from __future__ import annotations

from datetime import datetime, timezone

CONGESTION_LEVELS = ("Low", "Moderate", "High", "Critical")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def congestion_level(utilization: float, low: int, moderate: int, high: int) -> str:
    """Map buffer utilization (0-100 %) to a congestion level.

    Defaults (configurable in Settings):
      0  .. 30 %  -> Low
      >30 .. 60 % -> Moderate
      >60 .. 85 % -> High
      >85 % -> Critical
    """
    if utilization <= low:
        return "Low"
    if utilization <= moderate:
        return "Moderate"
    if utilization <= high:
        return "High"
    return "Critical"


def pct(numerator: float, denominator: float) -> float:
    return round(numerator / denominator * 100, 2) if denominator else 0.0
