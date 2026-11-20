import random

from netsim.data_structures.binary_heap import BinaryHeap
from netsim.data_structures.priority_queue import PriorityQueue


def test_insert_extract_priority_order():
    pq = PriorityQueue()
    pq.insert("low", 3)
    pq.insert("critical", 0)
    pq.insert("normal", 2)
    pq.insert("high", 1)
    assert [pq.extract_min() for _ in range(4)] == ["critical", "high", "normal", "low"]


def test_equal_priority_keeps_arrival_order():
    pq = PriorityQueue()
    for name in ["n1", "n2", "n3"]:
        pq.insert(name, 2)
    pq.insert("c1", 0)
    pq.insert("n4", 2)
    assert [pq.extract_min() for _ in range(5)] == ["c1", "n1", "n2", "n3", "n4"]


def test_peek():
    pq = PriorityQueue()
    pq.insert("a", 5)
    pq.insert("b", 1)
    assert pq.peek() == "b"
    assert pq.size() == 2


def test_empty_heap():
    pq = PriorityQueue()
    assert pq.is_empty()
    assert pq.extract_min() is None
    assert pq.peek() is None
    assert pq.size() == 0


def test_heap_integrity_random_operations():
    rng = random.Random(1)
    pq = PriorityQueue()
    reference = []
    for step in range(400):
        if rng.random() < 0.6 or not reference:
            p = rng.randrange(4)
            pq.insert(step, p)
            reference.append((p, step))
        else:
            reference.sort()
            assert pq.extract_min() == reference.pop(0)[1]
        assert pq.is_valid()
        assert pq.size() == len(reference)


def test_heapify_builds_valid_heap():
    pq = PriorityQueue()
    pq.heapify([(f"p{i}", p) for i, p in enumerate([3, 1, 2, 0, 3, 1, 0, 2])])
    assert pq.is_valid()
    out = [pq.extract_min() for _ in range(8)]
    assert out == ["p3", "p6", "p1", "p5", "p2", "p7", "p0", "p4"]


def test_reinsert_with_original_sequence_keeps_place():
    pq = PriorityQueue()
    first = pq.insert("first", 2)
    pq.insert("second", 2)
    assert pq.extract_entry().item == "first"
    pq.insert(first.item, first.priority, first.sequence)
    assert pq.extract_min() == "first"


def test_remove_arbitrary_element():
    pq = PriorityQueue()
    for i, p in enumerate([2, 0, 3, 1, 2]):
        pq.insert(i, p)
    assert pq.remove(lambda x: x == 3) == 3
    assert pq.is_valid()
    assert [pq.extract_min() for _ in range(4)] == [1, 0, 4, 2]


def test_binary_heap_tracer_records_swaps():
    events = []
    heap = BinaryHeap(lambda a, b: a < b, tracer=lambda e, i, j: events.append(e))
    for v in [5, 4, 3]:
        heap.insert(v)
    assert "swap" in events and "compare" in events
    assert heap.peek() == 3
