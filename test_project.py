"""Run with: python -m unittest"""

import unittest

from data_structures import LinkedList, PriorityQueue, Queue
from routing import bfs, dijkstra, path_latency
from simulator import BUFFER_CAPACITY, Simulator


class ProjectTest(unittest.TestCase):
    def test_linked_list_keeps_newest_first(self):
        items = LinkedList()
        for number in (1, 2, 3):
            items.insert_front(number)
        self.assertEqual(items.to_list(), [3, 2, 1])

    def test_queue_is_first_in_first_out(self):
        queue = Queue()
        for number in (1, 2, 3):
            queue.enqueue(number)
        self.assertEqual([queue.dequeue() for _ in range(3)], [1, 2, 3])
        self.assertTrue(queue.is_empty())

    def test_priority_queue_order(self):
        queue = PriorityQueue()
        for priority, name in ((3, "a"), (1, "b"), (2, "c"), (1, "d")):
            queue.insert(priority, name)
        order = [queue.remove_min()[1] for _ in range(4)]
        self.assertEqual(order, ["b", "d", "c", "a"])

    def test_routes(self):
        graph = Simulator().graph
        self.assertEqual(bfs(graph, "R1", "R6"), ["R1", "R2", "R6"])
        path = dijkstra(graph, "R1", "R6")
        self.assertEqual(path, ["R1", "R4", "R5", "R6"])
        self.assertEqual(path_latency(graph, path), 9)

    def test_high_priority_packet_goes_first(self):
        sim = Simulator()
        sim.send_packet("R1", "R2", 3, "BFS")
        sim.send_packet("R1", "R2", 1, "BFS")
        sim.step()
        self.assertEqual([p.status for p in sim.packets], ["Waiting", "Delivered"])

    def test_packet_is_dropped_when_router_is_full(self):
        sim = Simulator()
        for _ in range(BUFFER_CAPACITY + 1):
            sim.send_packet("R1", "R6", 1, "Dijkstra")
        self.assertEqual(sim.count("Dropped"), 1)

    def test_packet_is_dropped_when_link_is_missing(self):
        sim = Simulator()
        sim.send_packet("R1", "R2", 1, "BFS")
        sim.graph.remove_edge("R1", "R2")
        sim.step()
        sim.graph.remove_edge("R1", "R4")
        sim.send_packet("R1", "R2", 1, "BFS")
        self.assertEqual(sim.count("Dropped"), 2)


if __name__ == "__main__":
    unittest.main()
