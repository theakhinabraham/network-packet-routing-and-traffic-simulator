"""
SimulationEngine – the discrete-time packet simulator.

Clock
-----
The simulation advances in integer *ticks*. One tick = 1 simulated millisecond.
Nothing depends on wall-clock time: the browser asks for the next tick
(``/api/sim/tick``) at a rate set by the speed control, or the user presses
Step. Same topology + settings + seed + actions => same results.

One tick (``step``)
-------------------
  1. Arrivals  – every in-flight packet whose ``arrive_tick`` has come reaches
                 the next router: delivered if it is the destination, else it
                 is admitted to the router's FIFO buffer (or DROPPED if full).
  2. Generation– automatic traffic, if enabled.
  3. Routers   – each online router runs RouterProcessor.process
                 (FIFO -> priority scheduler -> link).
  4. Sample    – a metrics sample is appended for the charts.
  5. Completion– with automatic generation off, once every packet has been
                 delivered or dropped the state becomes Completed.

Records
-------
  packets   : LinkedList of every packet ever created (packet history)
  in_flight : LinkedList of packets currently on links
  events    : LinkedList of LogEvent (activity log, oldest trimmed beyond limit)
  samples   : LinkedList of per-tick metric samples (last 600 kept)
"""

from __future__ import annotations

import threading
from typing import Any, Optional

from netsim.algorithms.routing import compute_route
from netsim.data_structures.linked_list import LinkedList
from netsim.models.packet import Packet, PacketStatus, priority_from_name
from netsim.models.router import Router
from netsim.models.simulation_state import LogEvent, Settings, SimState
from netsim.utils.helpers import congestion_level, now_iso

from .generator import PacketGenerator
from .network import NetworkManager, default_topology
from .processor import RouterProcessor

SAMPLE_LIMIT = 600


class SimulationEngine:
    def __init__(self, topology: Optional[dict] = None, settings: Optional[Settings] = None) -> None:
        self.lock = threading.RLock()
        self.settings = settings or Settings()
        self.settings.validate()
        self.network = NetworkManager(self.settings.scheduler_window)
        self.network.load_config(topology if topology is not None else default_topology())
        self.generator = PacketGenerator(self.settings.seed)
        self.processor = RouterProcessor(self)
        self.events: LinkedList[LogEvent] = LinkedList()
        self._log_seq = 0
        self.epoch = 0                  # increments on every reset (lets the UI drop stale log copies)
        self._clear_runtime()

    # ================================================================ lifecycle
    def _clear_runtime(self) -> None:
        self.state = SimState.IDLE
        self.tick = 0
        self.packets: LinkedList[Packet] = LinkedList()
        self.in_flight: LinkedList[Packet] = LinkedList()
        self.samples: LinkedList[dict] = LinkedList()
        self._packet_seq = 0
        self.generated = 0
        self.delivered = 0
        self.dropped = 0
        self.network.reset_runtime()
        self.generator.reset(self.settings.seed)

    def start(self) -> None:
        if self.state in (SimState.IDLE, SimState.PAUSED, SimState.COMPLETED):
            self.state = SimState.RUNNING
            self.log("simulation", f"Simulation started at tick {self.tick}")

    def pause(self) -> None:
        if self.state == SimState.RUNNING:
            self.state = SimState.PAUSED
            self.log("simulation", f"Simulation paused at tick {self.tick}")

    def resume(self) -> None:
        if self.state == SimState.PAUSED:
            self.state = SimState.RUNNING
            self.log("simulation", f"Simulation resumed at tick {self.tick}")

    def reset(self) -> None:
        """Clear packets, statistics, buffers and the log. The topology is kept."""
        self.events.clear()
        self.epoch += 1
        self._clear_runtime()
        self.log("simulation", "Simulation reset")

    def manual_step(self) -> None:
        """Step button: advance exactly one tick while not running."""
        if self.state == SimState.RUNNING:
            return
        if self.state in (SimState.IDLE, SimState.COMPLETED):
            self.state = SimState.PAUSED
        self.step()

    def tick_if_running(self, count: int = 1) -> None:
        for _ in range(max(1, min(50, count))):
            if self.state != SimState.RUNNING:
                return
            self.step()

    # ===================================================================== tick
    def step(self) -> None:
        self.tick += 1

        # 1. arrivals (walk the in-flight linked list, unlinking arrived nodes in O(1))
        node = self.in_flight.head_node()
        while node is not None:
            nxt = node.next
            packet = node.value
            if packet.arrive_tick is not None and packet.arrive_tick <= self.tick:
                self.in_flight.remove_node(node)
                self._arrive(packet)
            node = nxt

        # 2. automatic generation
        if self.settings.auto_generate:
            for _ in range(self.generator.due(self.settings.generation_rate)):
                online = [r.id for r in self.network.routers() if r.online]
                choice = self.generator.pick(online, self.settings.priority_mix, self.settings.payload_choices)
                if choice is None:
                    break
                src, dst, prio, payload = choice
                self.create_packet(src, dst, prio, payload, origin="auto")

        # 3. router processing
        for router in self.network.routers():
            if router.online:
                self.processor.process(router)
            router.peak_occupancy = max(router.peak_occupancy, router.occupancy())

        # 4. metrics sample
        self._sample()

        # 5. completion
        if (
            self.state == SimState.RUNNING
            and not self.settings.auto_generate
            and self.generated > 0
            and self.active_count() == 0
        ):
            self.state = SimState.COMPLETED
            self.log("simulation", f"Simulation completed at tick {self.tick}: all packets delivered or dropped")

    def _arrive(self, packet: Packet) -> None:
        to_id = packet.link_to
        packet.hops += 1
        packet.route_index += 1
        packet.current = to_id
        packet.link_from = packet.link_to = None
        packet.depart_tick = packet.arrive_tick = None
        router = self.network.get_router(to_id) if to_id else None
        if router is None:
            self.drop(packet, "Next router was removed", None)
            return
        self.log("packet_received", f"{packet.id} received at {router.id}", packet.id, router.id)
        if not router.online:
            self.drop(packet, "Router offline", router.id)
            return
        if router.id == packet.destination:
            self._deliver(packet, router)
            return
        self._admit(packet, router)

    # ================================================================= packets
    def create_packet(
        self,
        source: str,
        destination: str,
        priority: int | str = 2,
        payload_kb: float = 4,
        origin: str = "manual",
    ) -> Packet:
        src = self.network.get_router(source)
        dst = self.network.get_router(destination)
        if src is None or dst is None:
            raise ValueError("Source and destination routers must exist")
        if source == destination:
            raise ValueError("Source and destination must be different")
        payload_kb = float(payload_kb)
        if not (0 < payload_kb <= 1024):
            raise ValueError("Payload must be between 0 and 1024 KB")

        self._packet_seq += 1
        packet = Packet(
            id=f"P{self._packet_seq:03d}",
            source=source,
            destination=destination,
            priority=priority_from_name(priority),
            payload_kb=payload_kb,
            created_at=now_iso(),
            created_tick=self.tick,
            algorithm=self.settings.algorithm,
            origin=origin,
            current=source,
        )
        self.packets.append(packet)
        self.generated += 1
        self.log(
            "packet_created",
            f"{packet.id} created {source} -> {destination} ({packet.priority_name}, {payload_kb:g} KB, {origin})",
            packet.id, source,
        )
        if not src.online:
            self.drop(packet, "Source router offline", source)
            return packet

        result = compute_route(self.network.graph, source, destination, self.settings.algorithm,
                               vertex_ok=self.router_usable)
        if not result.found:
            self.drop(packet, "No route to destination", source)
            return packet
        packet.route = list(result.path)
        packet.estimated_latency = result.latency
        self._admit(packet, src)
        return packet

    def _admit(self, packet: Packet, router: Router) -> None:
        """Admission control (drop-tail): enqueue if the buffer has room."""
        if not router.has_space():
            self.drop(packet, f"Buffer full at {router.id} ({router.buffer_capacity}/{router.buffer_capacity})", router.id)
            return
        router.buffer.enqueue(packet)
        router.received += 1
        packet.status = PacketStatus.QUEUED
        packet.current = router.id
        packet.enqueued_tick = self.tick
        router.peak_occupancy = max(router.peak_occupancy, router.occupancy())
        self.log(
            "packet_enqueued",
            f"{packet.id} enqueued at {router.id} (buffer {router.occupancy()}/{router.buffer_capacity})",
            packet.id, router.id,
        )

    def _deliver(self, packet: Packet, router: Router) -> None:
        packet.status = PacketStatus.DELIVERED
        packet.delivered_tick = self.tick
        router.delivered += 1
        self.delivered += 1
        self.log(
            "packet_delivered",
            f"{packet.id} delivered to {router.id} in {packet.total_latency} ms over {packet.hops} hops",
            packet.id, router.id,
        )

    def drop(self, packet: Packet, reason: str, router_id: Optional[str]) -> None:
        packet.status = PacketStatus.DROPPED
        packet.dropped_tick = self.tick
        packet.drop_reason = reason
        packet.drop_router = router_id
        packet.link_from = packet.link_to = None
        packet.enqueued_tick = None
        router = self.network.get_router(router_id) if router_id else None
        if router is not None:
            router.dropped += 1
        self.dropped += 1
        self.log("packet_dropped", f"{packet.id} dropped: {reason}", packet.id, router_id)

    def find_packet(self, packet_id: str) -> Optional[Packet]:
        """Linear search of the packet-history linked list. O(n)"""
        pid = packet_id.strip().upper()
        return self.packets.search(lambda p: p.id == pid)

    def active_count(self) -> int:
        return self.generated - self.delivered - self.dropped

    def router_usable(self, vertex: Any) -> bool:
        return bool(vertex.data.online)

    # ================================================================ topology
    def add_router(self, **fields: Any) -> Router:
        router = self.network.add_router(**fields)
        self.log("router_added", f"Router {router.id} ({router.name}) added", router_id=router.id)
        return router

    def remove_router(self, router_id: str) -> None:
        router = self.network.get_router(router_id)
        if router is None:
            raise ValueError(f"Router {router_id} not found")
        self._drop_router_packets(router, "Router removed")
        self.network.remove_router(router_id)
        self.log("router_removed", f"Router {router_id} removed with its links", router_id=router_id)

    def update_router(self, router_id: str, **fields: Any) -> Router:
        router = self.network.get_router(router_id)
        if router is None:
            raise ValueError(f"Router {router_id} not found")
        was_online = router.online
        self.network.update_router(router_id, **fields)
        if was_online and not router.online:
            self._drop_router_packets(router, "Router offline")
            self.log("router_offline", f"Router {router_id} taken offline", router_id=router_id)
        elif not was_online and router.online:
            self.log("router_online", f"Router {router_id} back online", router_id=router_id)
        changed = [k for k in fields if k not in ("x", "y", "online")]
        if changed:
            self.log("router_updated", f"Router {router_id} updated ({', '.join(changed)})", router_id=router_id)
        return router

    def _drop_router_packets(self, router: Router, reason: str) -> None:
        for packet in router.scheduler.remove_all():
            self.drop(packet, reason, router.id)
        while not router.buffer.is_empty():
            packet = router.buffer.dequeue()
            if packet is not None:
                self.drop(packet, reason, router.id)

    def connect(self, source: str, target: str, **fields: Any):
        link = self.network.connect(source, target, **fields)
        self.log("link_added", f"Link {link.id} {source} <-> {target} added ({link.latency:g} ms)")
        return link

    def disconnect(self, link_id: str) -> None:
        link = self.network.disconnect(link_id)
        if link is None:
            raise ValueError(f"Link {link_id} not found")
        ends = {link.source, link.target}
        node = self.in_flight.head_node()
        while node is not None:
            nxt = node.next
            p = node.value
            if {p.link_from, p.link_to} == ends:
                self.in_flight.remove_node(node)
                self.drop(p, f"Link {link.id} removed while in transit", p.link_from)
            node = nxt
        self.log("link_removed", f"Link {link.id} {link.source} <-> {link.target} removed")

    def update_link(self, link_id: str, **fields: Any):
        link = self.network.get_link(link_id)
        if link is None:
            raise ValueError(f"Link {link_id} not found")
        was_active = link.active
        self.network.update_link(link_id, **fields)
        if was_active != link.active:
            kind = "link_activated" if link.active else "link_deactivated"
            self.log(kind, f"Link {link.id} {link.source} <-> {link.target} {'activated' if link.active else 'deactivated'}")
        changed = [k for k in fields if k != "active"]
        if changed:
            self.log("link_updated", f"Link {link.id} updated: " + ", ".join(f"{k}={fields[k]}" for k in changed))
        return link

    def load_topology(self, config: dict) -> None:
        """Replace the topology. The running simulation is reset first."""
        self.network.load_config(config)
        self.reset()
        self.log("simulation", f"Topology loaded: {self.network.router_count()} routers, {self.network.link_count()} links")

    def update_settings(self, data: dict) -> None:
        old_seed = self.settings.seed
        self.settings.update(data)
        self.network.set_scheduler_window(self.settings.scheduler_window)
        if self.settings.seed != old_seed:
            self.generator.reset(self.settings.seed)

    # ================================================================== events
    def log(self, kind: str, message: str, packet_id: Optional[str] = None, router_id: Optional[str] = None) -> None:
        self._log_seq += 1
        self.events.append(LogEvent(self._log_seq, self.tick, kind, message, packet_id, router_id))
        while self.events.size() > self.settings.log_limit:
            self.events.remove_first()      # O(1) trim of the oldest event

    @property
    def last_log_seq(self) -> int:
        return self._log_seq

    # ================================================================= metrics
    def _sample(self) -> None:
        queued = sum(r.occupancy() for r in self.network.routers())
        utils = [r.utilization() for r in self.network.routers()]
        self.samples.append({
            "tick": self.tick,
            "generated": self.generated,
            "delivered": self.delivered,
            "dropped": self.dropped,
            "in_transit": self.in_flight.size(),
            "queued": queued,
            "avg_utilization": round(sum(utils) / len(utils), 2) if utils else 0,
        })
        while self.samples.size() > SAMPLE_LIMIT:
            self.samples.remove_first()

    # ================================================================ snapshot
    def router_view(self, router: Router) -> dict:
        s = self.settings
        util = router.utilization()
        d = router.config()
        d.update({
            "occupancy": router.occupancy(),
            "queue_length": router.buffer.size(),
            "scheduler_size": router.scheduler.size(),
            "buffer": [{"id": p.id, "priority": p.priority, "priority_name": p.priority_name} for p in router.buffer],
            "scheduler": router.scheduler.snapshot(),
            "utilization": round(util, 1),
            "congestion": "Offline" if not router.online else congestion_level(
                util, s.congestion_low, s.congestion_moderate, s.congestion_high),
            "received": router.received,
            "forwarded": router.forwarded,
            "delivered": router.delivered,
            "dropped": router.dropped,
            "peak_occupancy": router.peak_occupancy,
            "throughput": round(router.forwarded / self.tick, 3) if self.tick else 0,
            "degree": len(self.network.graph.neighbors(router.id)),
        })
        return d

    def snapshot(self) -> dict:
        from netsim.utils.metrics import compute_metrics

        routers = [self.router_view(r) for r in self.network.routers()]
        links = [l.to_dict(self.tick) for l in self.network.links()]
        in_flight = [
            {"id": p.id, "from": p.link_from, "to": p.link_to, "depart": p.depart_tick,
             "arrive": p.arrive_tick, "priority": p.priority, "priority_name": p.priority_name,
             "destination": p.destination}
            for p in self.in_flight
        ]
        return {
            "state": self.state,
            "tick": self.tick,
            "settings": self.settings.to_dict(),
            "routers": routers,
            "links": links,
            "in_flight": in_flight,
            "metrics": compute_metrics(self),
            "last_log_seq": self._log_seq,
            "epoch": self.epoch,
            "recent_packets": [p.to_dict() for p in self.packets.to_list_reverse(10)],
        }
