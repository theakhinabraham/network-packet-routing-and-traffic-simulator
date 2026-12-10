"""Run with: python -m unittest"""

import unittest

from network import bfs
from packet_queue import Queue
from simulator import Simulator


class QueueTest(unittest.TestCase):
    def test_first_in_first_out(self):
        queue = Queue(3)
        for item in "abc":
            queue.enqueue(item)
        self.assertTrue(queue.is_full())
        self.assertEqual(queue.peek(), "a")
        self.assertEqual([queue.dequeue() for _ in range(3)], list("abc"))
        self.assertTrue(queue.is_empty())

    def test_full_and_empty_errors(self):
        queue = Queue(1)
        queue.enqueue(1)
        self.assertRaises(OverflowError, queue.enqueue, 2)
        queue.dequeue()
        self.assertRaises(IndexError, queue.dequeue)

    def test_wraps_around_the_array(self):
        queue = Queue(3)
        for item in (1, 2, 3):
            queue.enqueue(item)
        queue.dequeue()
        queue.dequeue()
        queue.enqueue(4)  # written at index 0
        self.assertEqual(queue.items, [4, None, 3])
        self.assertEqual((queue.front, queue.rear()), (2, 0))
        self.assertEqual(queue.to_list(), [3, 4])


class RoutingTest(unittest.TestCase):
    def test_bfs_finds_fewest_hops(self):
        neighbours = {"A": ["B", "C"], "B": ["A", "D"], "C": ["A"], "D": ["B"]}
        route, trace = bfs(neighbours, "A", "D")
        self.assertEqual(route, ["A", "B", "D"])
        self.assertEqual([step["visit"] for step in trace], ["A", "B", "C", "D"])

    def test_bfs_no_route(self):
        route, _ = bfs({"A": [], "B": []}, "A", "B")
        self.assertIsNone(route)


class SimulatorTest(unittest.TestCase):
    def setUp(self):
        self.sim = Simulator(capacity=2, rate=1, traffic=0)

    def test_packet_is_delivered(self):
        self.sim.send("R1", "R2")
        self.sim.step()
        self.assertEqual(self.sim.delivered, 1)

    def test_queue_overflow_drops_packet(self):
        self.sim.send("R1", "R8", count=3)
        self.assertEqual(self.sim.dropped, 1)
        self.assertEqual(self.sim.routers["R1"].buffer.size, 2)

    def test_packets_leave_in_arrival_order(self):
        self.sim.send("R1", "R2")
        self.sim.send("R1", "R3")
        self.sim.step()
        moved = [e["id"] for e in self.sim.events if e["type"] == "move"]
        self.assertEqual(moved, [1])

    def test_reroutes_around_a_link_that_is_down(self):
        self.sim.toggle_link("R1", "R2")
        self.sim.send("R1", "R2")
        self.sim.step()
        move = next(e for e in self.sim.events if e["type"] == "move")
        self.assertEqual(move["to"], "R3")

    def test_drop_when_no_route(self):
        self.sim.toggle_link("R1", "R2")
        self.sim.toggle_link("R1", "R3")
        self.sim.send("R1", "R8")
        self.sim.step()
        self.assertEqual(self.sim.dropped, 1)

    def test_smaller_capacity_drops_extra_packets(self):
        self.sim.set_capacity(3)
        self.sim.send("R1", "R8", count=3)
        self.sim.set_capacity(1)
        self.assertEqual(self.sim.dropped, 2)


if __name__ == "__main__":
    unittest.main()
