"""
PacketScheduler – the priority-based scheduling layer of a router.

How the two router structures interact
--------------------------------------
                arrival                    refill (FIFO order)          transmit
  link/source  ───────►  FIFO buffer  ───────────────────────►  Priority  ─────────► next link
                         (Queue)       up to ``window`` packets  scheduler
                                                                (Binary heap)

1. Arriving packets are *buffered* in the router's FIFO Queue.
   Admission control (drop-tail) uses the router's buffer capacity.
2. Every tick the scheduler *refills its window*: it dequeues packets from the
   FIFO head, in arrival order, until it holds ``window`` packets.
3. The scheduler then *extracts the highest-priority packet* from its heap
   (Critical < High < Normal < Low; equal priorities by arrival sequence) and
   hands it to the outgoing link, up to the router's processing rate per tick.
4. If the chosen packet's outgoing link is still busy transmitting an earlier
   packet, it is set aside and re-inserted with its ORIGINAL sequence number,
   so it keeps its place in line, and the next candidate is tried.

So the Queue decides *who gets into the router's scheduling window* (FIFO),
and the Priority Queue decides *who leaves the router first* (priority).
"""

from __future__ import annotations

from typing import Callable, Optional

from netsim.data_structures.priority_queue import PQEntry, PriorityQueue
from netsim.data_structures.queue import Queue
from netsim.models.packet import Packet


class PacketScheduler:
    def __init__(self, window: int = 4) -> None:
        self.window = window
        self.heap: PriorityQueue[Packet] = PriorityQueue()

    def size(self) -> int:
        return self.heap.size()

    def is_empty(self) -> bool:
        return self.heap.is_empty()

    def has_room(self) -> bool:
        return self.heap.size() < self.window

    def refill(self, buffer: Queue[Packet]) -> list[Packet]:
        """Move packets FIFO buffer -> heap until the window is full."""
        moved: list[Packet] = []
        while self.has_room() and not buffer.is_empty():
            packet = buffer.dequeue()
            assert packet is not None
            self.heap.insert(packet, packet.priority)
            moved.append(packet)
        return moved

    def select(
        self,
        max_packets: int,
        try_send: Callable[[Packet], str],
    ) -> list[Packet]:
        """
        Extract packets in priority order and offer them to ``try_send``.

        ``try_send`` returns:
          "sent"    – packet left the router
          "dropped" – packet was discarded (no route / TTL)
          "blocked" – outgoing link busy; keep the packet for a later tick
        Returns the packets that were sent.
        """
        sent: list[Packet] = []
        blocked: list[PQEntry[Packet]] = []   # temporary set-aside list
        while len(sent) < max_packets and not self.heap.is_empty():
            entry = self.heap.extract_entry()
            assert entry is not None
            outcome = try_send(entry.item)
            if outcome == "sent":
                sent.append(entry.item)
            elif outcome == "blocked":
                blocked.append(entry)
        for entry in blocked:                 # restore with original arrival order
            self.heap.insert(entry.item, entry.priority, entry.sequence)
        return sent

    def remove_all(self) -> list[Packet]:
        out = []
        while not self.heap.is_empty():
            p = self.heap.extract_min()
            if p is not None:
                out.append(p)
        return out

    def remove(self, packet_id: str) -> Optional[Packet]:
        return self.heap.remove(lambda p: p.id == packet_id)

    def clear(self) -> None:
        self.heap.clear()

    def snapshot(self) -> list[dict]:
        """Heap array (level order) for visualisation."""
        return [
            {"id": e.item.id, "priority": e.priority, "priority_name": e.item.priority_name, "seq": e.sequence}
            for e in self.heap.snapshot()
        ]
