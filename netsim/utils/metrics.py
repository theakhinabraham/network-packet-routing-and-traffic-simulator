"""
Performance metrics, computed from real simulation records.

All packet-based figures come from one traversal of the packet-history
LinkedList (O(n) in the number of packets).

Definitions
-----------
* total generated  – every packet ever created (including packets dropped at
                     their source).
* Packet Delivery Ratio (PDR) = delivered / total generated x 100.
  The denominator INCLUDES packets still in the network (queued / processing /
  in transit), so PDR rises as those packets are delivered.
  ``completed_delivery_ratio`` = delivered / (delivered + dropped) x 100 counts
  finished packets only.
* Packet Loss Ratio = dropped / total generated x 100 (same denominator).
* Average latency  – mean end-to-end delay of DELIVERED packets in ticks (ms):
                     delivered_tick - created_tick. Includes queueing,
                     serialization and propagation delay.
* Average hop count – mean number of LINKS traversed by delivered packets
                     (R1 -> R2 -> R4 = 2 hops = routers on the path - 1).
* Throughput       – delivered packets / elapsed ticks (packets per ms).
                     ``recent_throughput`` uses the last 50 ticks only.
* Router utilization – occupancy / buffer capacity x 100, where occupancy =
                     FIFO buffer length + packets in the scheduler window.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from netsim.models.packet import PRIORITY_NAMES, PacketStatus
from netsim.utils.helpers import CONGESTION_LEVELS, congestion_level, pct

if TYPE_CHECKING:  # pragma: no cover
    from netsim.simulation.engine import SimulationEngine


def compute_metrics(engine: "SimulationEngine") -> dict:
    status_counts = {s: 0 for s in PacketStatus.ALL}
    latency_sum = hops_sum = queue_sum = 0
    per_priority = {name: {"generated": 0, "delivered": 0, "dropped": 0, "latency_sum": 0} for name in PRIORITY_NAMES}
    drop_reasons: dict[str, int] = {}

    for p in engine.packets:                     # LinkedList traversal
        status_counts[p.status] += 1
        pr = per_priority[p.priority_name]
        pr["generated"] += 1
        if p.status == PacketStatus.DELIVERED:
            latency_sum += p.total_latency or 0
            hops_sum += p.hops
            queue_sum += p.queue_delay
            pr["delivered"] += 1
            pr["latency_sum"] += p.total_latency or 0
        elif p.status == PacketStatus.DROPPED:
            pr["dropped"] += 1
            key = _reason_group(p.drop_reason or "Unknown")
            drop_reasons[key] = drop_reasons.get(key, 0) + 1

    total = engine.packets.size()
    delivered = status_counts[PacketStatus.DELIVERED]
    dropped = status_counts[PacketStatus.DROPPED]
    in_transit = status_counts[PacketStatus.IN_TRANSIT]
    queued = status_counts[PacketStatus.QUEUED] + status_counts[PacketStatus.PROCESSING] + status_counts[PacketStatus.CREATED]

    s = engine.settings
    congestion = {level: 0 for level in CONGESTION_LEVELS}
    congestion["Offline"] = 0
    utilization = []
    for r in engine.network.routers():
        u = r.utilization()
        level = "Offline" if not r.online else congestion_level(u, s.congestion_low, s.congestion_moderate, s.congestion_high)
        congestion[level] += 1
        utilization.append({"id": r.id, "utilization": round(u, 1), "level": level,
                            "occupancy": r.occupancy(), "capacity": r.buffer_capacity})

    online_utils = [u["utilization"] for u in utilization if u["level"] != "Offline"]
    links = list(engine.network.links())

    recent = _recent_throughput(engine, 50)

    return {
        "routers": engine.network.router_count(),
        "links": len(links),
        "active_links": sum(1 for l in links if l.active),
        "generated": total,
        "delivered": delivered,
        "dropped": dropped,
        "in_transit": in_transit,
        "queued": queued,
        "status_counts": status_counts,
        "delivery_ratio": pct(delivered, total),
        "completed_delivery_ratio": pct(delivered, delivered + dropped),
        "loss_ratio": pct(dropped, total),
        "avg_latency": round(latency_sum / delivered, 2) if delivered else 0,
        "avg_queue_delay": round(queue_sum / delivered, 2) if delivered else 0,
        "avg_hops": round(hops_sum / delivered, 2) if delivered else 0,
        "throughput": round(delivered / engine.tick, 4) if engine.tick else 0,
        "recent_throughput": recent,
        "avg_utilization": round(sum(online_utils) / len(online_utils), 1) if online_utils else 0,
        "congestion": congestion,
        "utilization": utilization,
        "per_priority": [
            {
                "priority": name,
                "generated": v["generated"],
                "delivered": v["delivered"],
                "dropped": v["dropped"],
                "avg_latency": round(v["latency_sum"] / v["delivered"], 2) if v["delivered"] else None,
            }
            for name, v in per_priority.items()
        ],
        "drop_reasons": drop_reasons,
    }


def _reason_group(reason: str) -> str:
    if reason.startswith("Buffer full"):
        return "Buffer full"
    if reason.startswith("Link") and "removed" in reason:
        return "Link removed"
    if reason.startswith("TTL"):
        return "TTL exceeded"
    return reason


def _recent_throughput(engine: "SimulationEngine", window: int) -> float:
    last = engine.samples.last()
    if last is None:
        return 0.0
    first = None
    # walk backwards from the tail until the sample is ``window`` ticks old
    node = engine.samples.tail_node()
    while node is not None and last["tick"] - node.value["tick"] <= window:
        first = node.value
        node = node.prev
    if first is None or last["tick"] == first["tick"]:
        return 0.0
    return round((last["delivered"] - first["delivered"]) / (last["tick"] - first["tick"]), 4)
