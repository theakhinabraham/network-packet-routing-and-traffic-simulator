"""The network simulation: routers, packets and what happens in each step."""

import random

from data_structures import Graph, LinkedList, PriorityQueue, Queue
from routing import bfs, dijkstra

BUFFER_CAPACITY = 5
PRIORITIES = {1: "High", 2: "Medium", 3: "Low"}
ROUTERS = ["R1", "R2", "R3", "R4", "R5", "R6"]
LINKS = [  # (router, router, latency in ms)
    ("R1", "R2", 4), ("R1", "R4", 3), ("R2", "R3", 5), ("R2", "R4", 7),
    ("R2", "R6", 15), ("R3", "R5", 1), ("R3", "R6", 6), ("R4", "R5", 2),
    ("R5", "R6", 4),
]


class Packet:
    def __init__(self, number, source, destination, priority):
        self.number = number
        self.source = source
        self.destination = destination
        self.priority = priority
        self.route = []
        self.position = 0  # index of the current router in the route
        self.latency = 0
        self.status = "Waiting"


class Router:
    def __init__(self, name):
        self.name = name
        self.buffer = Queue()             # packets that have just arrived
        self.scheduler = PriorityQueue()  # packets ordered by priority

    def packet_count(self):
        return self.buffer.size + len(self.scheduler.heap)


class Simulator:
    def __init__(self):
        self.time = 0
        self.packets = []
        self.log = LinkedList()
        self.graph = Graph()
        self.routers = {}
        for name in ROUTERS:
            self.graph.add_vertex(name)
            self.routers[name] = Router(name)
        for a, b, latency in LINKS:
            self.graph.add_edge(a, b, latency)

    def send_packet(self, source, destination, priority, algorithm):
        """Create a packet, find its route and place it in the first router."""
        packet = Packet(len(self.packets) + 1, source, destination, priority)
        self.packets.append(packet)
        find_route = bfs if algorithm == "BFS" else dijkstra
        route = find_route(self.graph, source, destination)
        if route is None:
            self.drop(packet, "no route")
            return
        packet.route = route
        self.write_log(f"P{packet.number} created, route {' → '.join(route)}")
        self.arrive(packet)

    def send_random_packets(self, count, algorithm):
        for _ in range(count):
            source, destination = random.sample(ROUTERS, 2)
            priority = random.choice(list(PRIORITIES))
            self.send_packet(source, destination, priority, algorithm)

    def step(self):
        """One time step: every router sends its most important packet."""
        self.time += 1
        sent = []
        for router in self.routers.values():
            while not router.buffer.is_empty():
                packet = router.buffer.dequeue()
                router.scheduler.insert(packet.priority, packet)
            if not router.scheduler.is_empty():
                _, packet = router.scheduler.remove_min()
                sent.append(packet)

        # Packets arrive after all routers have sent, so each moves only one hop
        for packet in sent:
            current = packet.route[packet.position]
            following = packet.route[packet.position + 1]
            if not self.graph.has_edge(current, following):
                self.drop(packet, f"link {current}-{following} was removed")
                continue
            packet.latency += self.graph.adjacent[current][following]
            packet.position += 1
            self.write_log(f"P{packet.number} moved {current} → {following}")
            self.arrive(packet)

    def arrive(self, packet):
        """Deliver the packet, store it in the router's buffer, or drop it."""
        name = packet.route[packet.position]
        router = self.routers[name]
        if name == packet.destination:
            packet.status = "Delivered"
            self.write_log(f"P{packet.number} delivered in {packet.latency} ms")
        elif router.packet_count() >= BUFFER_CAPACITY:
            self.drop(packet, f"{name} is full")
        else:
            router.buffer.enqueue(packet)

    def drop(self, packet, reason):
        packet.status = "Dropped"
        self.write_log(f"P{packet.number} dropped: {reason}")

    def write_log(self, message):
        self.log.insert_front(f"[{self.time}] {message}")

    def count(self, status):
        return sum(packet.status == status for packet in self.packets)
