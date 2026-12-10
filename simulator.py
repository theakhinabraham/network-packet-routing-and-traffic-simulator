"""The traffic simulation. Every router stores waiting packets in a Queue."""

import random

from network import LINKS, ROUTERS, bfs
from packet_queue import Queue

HISTORY_LENGTH = 60
LOG_LENGTH = 80


class Packet:
    def __init__(self, number, source, destination, created):
        self.number = number
        self.source = source
        self.destination = destination
        self.created = created  # the tick when the packet was made
        self.hops = 0


class Router:
    def __init__(self, name, capacity):
        self.name = name
        self.buffer = Queue(capacity)
        self.forwarded = 0
        self.dropped = 0


class Simulator:
    def __init__(self, capacity=5, rate=1, traffic=2, seed=None):
        self.random = random.Random(seed)
        self.capacity = capacity  # buffer size of every router
        self.rate = rate          # packets each router sends per tick
        self.traffic = traffic    # random packets created per tick
        self.time = 0
        self.next_number = 1
        self.routers = {name: Router(name, capacity) for name in ROUTERS}
        self.links = {link: True for link in LINKS}  # link -> is it up?
        self.generated = self.delivered = self.dropped = 0
        self.total_delay = 0
        self.history = []
        self.log = []
        self.events = []  # what happened in the last action, for animation

    # ---------- routing ----------

    def neighbours(self):
        """Which routers each router can reach through links that are up."""
        result = {name: [] for name in ROUTERS}
        for (a, b), up in self.links.items():
            if up:
                result[a].append(b)
                result[b].append(a)
        for name in result:
            result[name].sort()
        return result

    def find_route(self, source, destination):
        return bfs(self.neighbours(), source, destination)

    def toggle_link(self, a, b):
        link = (a, b) if (a, b) in self.links else (b, a)
        self.links[link] = not self.links[link]
        state = "up" if self.links[link] else "down"
        self.write_log("link", f"Link {a}–{b} is {state}")

    # ---------- packets ----------

    def send(self, source, destination, count=1):
        """Create packets by hand (outside of a tick)."""
        self.events = []
        for _ in range(count):
            self.new_packet(source, destination)

    def new_packet(self, source, destination):
        packet = Packet(self.next_number, source, destination, self.time)
        self.next_number += 1
        self.generated += 1
        self.events.append({"type": "new", "id": packet.number,
                            "at": source, "to": destination})
        self.write_log("new", f"P{packet.number} created at {source} for {destination}")
        self.store(packet, source)

    def store(self, packet, router_name):
        """Put a packet in a router's queue, or drop it if the queue is full."""
        router = self.routers[router_name]
        if router.buffer.is_full():
            router.dropped += 1
            self.drop(packet, router_name, f"{router_name} queue full")
        else:
            router.buffer.enqueue(packet)

    def drop(self, packet, at, reason):
        self.dropped += 1
        self.events.append({"type": "drop", "id": packet.number, "at": at})
        self.write_log("drop", f"P{packet.number} dropped: {reason}")

    # ---------- one tick of time ----------

    def step(self):
        self.time += 1
        self.events = []
        dropped_before = self.dropped
        delivered_before = self.delivered

        # 1. Every router takes packets from the front of its queue
        leaving = []
        for router in self.routers.values():
            for _ in range(self.rate):
                if router.buffer.is_empty():
                    break
                leaving.append((router.buffer.dequeue(), router.name))

        # 2. Each packet moves one hop along the current shortest route.
        #    (Done after step 1, so a packet moves only one hop per tick.)
        for packet, here in leaving:
            route, _ = self.find_route(here, packet.destination)
            if route is None:
                self.drop(packet, here, f"no route from {here}")
                continue
            following = route[1]
            packet.hops += 1
            self.routers[here].forwarded += 1
            self.events.append({"type": "move", "id": packet.number,
                                "from": here, "to": following,
                                "dest": packet.destination})
            if following == packet.destination:
                self.delivered += 1
                delay = self.time - packet.created
                self.total_delay += delay
                self.events.append({"type": "deliver", "id": packet.number,
                                    "at": following})
                self.write_log("deliver", f"P{packet.number} delivered to "
                               f"{following} in {delay} ticks, {packet.hops} hop(s)")
            else:
                self.store(packet, following)

        # 3. New random traffic joins the queues and leaves next tick
        names = list(ROUTERS)
        for _ in range(self.traffic):
            source, destination = self.random.sample(names, 2)
            self.new_packet(source, destination)

        self.history.append({
            "waiting": self.waiting(),
            "dropped": self.dropped - dropped_before,
            "delivered": self.delivered - delivered_before,
        })
        self.history = self.history[-HISTORY_LENGTH:]

    # ---------- settings and helpers ----------

    def set_capacity(self, capacity):
        """Give every router a new queue, keeping packets that still fit."""
        self.capacity = capacity
        for router in self.routers.values():
            waiting = router.buffer.to_list()
            router.buffer = Queue(capacity)
            for packet in waiting:
                self.store(packet, router.name)

    def waiting(self):
        return sum(r.buffer.size for r in self.routers.values())

    def write_log(self, kind, message):
        self.log.insert(0, {"time": self.time, "kind": kind, "text": message})
        del self.log[LOG_LENGTH:]

    def state(self):
        """Everything the web page needs, as plain data."""
        routers = []
        for name, (x, y) in ROUTERS.items():
            r = self.routers[name]
            routers.append({
                "name": name, "x": x, "y": y,
                "queue": [p.number for p in r.buffer.to_list()],
                "colors": [p.destination for p in r.buffer.to_list()],
                "array": [p.number if p else None for p in r.buffer.items],
                "front": r.buffer.front, "rear": r.buffer.rear(),
                "size": r.buffer.size, "capacity": r.buffer.capacity,
                "forwarded": r.forwarded, "dropped": r.dropped,
            })
        finished = self.delivered + self.dropped
        return {
            "time": self.time,
            "settings": {"capacity": self.capacity, "rate": self.rate,
                         "traffic": self.traffic},
            "routers": routers,
            "links": [{"a": a, "b": b, "up": up}
                      for (a, b), up in self.links.items()],
            "stats": {
                "generated": self.generated, "delivered": self.delivered,
                "dropped": self.dropped, "waiting": self.waiting(),
                "delay": round(self.total_delay / self.delivered, 1) if self.delivered else 0,
                "rate": round(100 * self.delivered / finished) if finished else 0,
            },
            "history": self.history,
            "log": self.log,
            "events": self.events,
        }
