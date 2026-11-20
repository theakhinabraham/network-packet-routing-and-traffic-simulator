"""
RouterProcessor – what one router does during one simulation tick.

  1. refill   : FIFO buffer (Queue) -> priority scheduler (Binary heap),
                in arrival order, until the scheduler window is full
  2. schedule : extract packets from the heap in priority order, up to the
                router's processing rate, and hand each to the outgoing link
  3. transmit : the link carries the packet for
                serialization delay (size / bandwidth) + propagation latency

Routing is *source routing with local repair*: the route is computed once when
the packet is created. If, when the packet is about to leave a router, its
next link is inactive/removed or the next router is offline, the router
recomputes a route from itself to the destination with the selected algorithm
(``packet_rerouted`` event). If no route exists the packet is dropped.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from netsim.algorithms.routing import compute_route
from netsim.models.packet import Packet, PacketStatus
from netsim.models.router import Router

if TYPE_CHECKING:  # pragma: no cover
    from .engine import SimulationEngine


class RouterProcessor:
    def __init__(self, engine: "SimulationEngine") -> None:
        self.engine = engine

    def process(self, router: Router) -> None:
        eng = self.engine
        moved = router.scheduler.refill(router.buffer)
        for packet in moved:
            packet.status = PacketStatus.PROCESSING
            eng.log(
                "packet_dequeued",
                f"{packet.id} dequeued from {router.id} FIFO buffer -> priority scheduler ({packet.priority_name})",
                packet.id, router.id,
            )
        if router.scheduler.is_empty():
            return
        router.scheduler.select(router.processing_rate, lambda p: self.try_send(router, p))

    # ------------------------------------------------------------------------
    def try_send(self, router: Router, packet: Packet) -> str:
        eng = self.engine
        net = eng.network

        if packet.hops >= eng.settings.max_hops:
            eng.drop(packet, f"TTL exceeded ({eng.settings.max_hops} hops)", router.id)
            return "dropped"

        nxt = packet.next_hop()
        link = net.graph.get_edge(router.id, nxt) if nxt else None
        nxt_router = net.get_router(nxt) if nxt else None
        if link is None or not link.active or nxt_router is None or not nxt_router.online:
            if not self.reroute(router, packet):
                eng.drop(packet, "No route to destination", router.id)
                return "dropped"
            nxt = packet.next_hop()
            assert nxt is not None
            link = net.graph.get_edge(router.id, nxt)
            assert link is not None

        if not link.is_free(router.id, nxt, eng.tick):
            return "blocked"   # transmitter on this link is still sending an earlier packet

        eng.log(
            "packet_scheduled",
            f"{packet.id} selected by {router.id} scheduler (priority {packet.priority_name})",
            packet.id, router.id,
        )
        serialization = link.serialization_delay(packet.payload_kb)
        propagation = math.ceil(link.latency)
        link.busy_until[link.direction_key(router.id, nxt)] = eng.tick + serialization

        packet.status = PacketStatus.IN_TRANSIT
        packet.link_from = router.id
        packet.link_to = nxt
        packet.depart_tick = eng.tick
        packet.arrive_tick = eng.tick + serialization + propagation
        packet.link_latency += serialization + propagation
        if packet.enqueued_tick is not None:
            packet.queue_delay += eng.tick - packet.enqueued_tick
        packet.enqueued_tick = None

        link.packets_carried += 1
        router.forwarded += 1
        eng.in_flight.append(packet)
        eng.log(
            "packet_transmitted",
            f"{packet.id} transmitted {router.id} -> {nxt} on {link.id} "
            f"({serialization} tick serialization + {propagation} ms latency)",
            packet.id, router.id,
        )
        return "sent"

    def reroute(self, router: Router, packet: Packet) -> bool:
        eng = self.engine
        result = compute_route(
            eng.network.graph, router.id, packet.destination,
            eng.settings.algorithm, vertex_ok=eng.router_usable,
        )
        if not result.found or len(result.path) < 2:
            return False
        travelled = packet.route[: packet.route_index]
        packet.route = travelled + result.path
        packet.estimated_latency = packet.link_latency + result.latency
        packet.reroutes += 1
        eng.log(
            "packet_rerouted",
            f"{packet.id} rerouted at {router.id}: {' -> '.join(result.path)}",
            packet.id, router.id,
        )
        return True
