from netsim.data_structures.queue import Queue


def test_enqueue_dequeue_fifo_order():
    q = Queue()
    for x in ["P1", "P2", "P3"]:
        assert q.enqueue(x)
    assert q.dequeue() == "P1"
    assert q.dequeue() == "P2"
    q.enqueue("P4")
    assert q.to_list() == ["P3", "P4"]


def test_peek_does_not_remove():
    q = Queue()
    q.enqueue("A")
    q.enqueue("B")
    assert q.peek() == "A"
    assert q.size() == 2


def test_empty_queue_behaviour():
    q = Queue()
    assert q.is_empty()
    assert q.dequeue() is None
    assert q.peek() is None
    assert q.size() == 0


def test_size_tracks_operations():
    q = Queue()
    for i in range(5):
        q.enqueue(i)
    assert q.size() == 5
    q.dequeue()
    assert q.size() == 4
    assert len(q) == 4


def test_clear():
    q = Queue()
    for i in range(3):
        q.enqueue(i)
    q.clear()
    assert q.is_empty() and q.size() == 0 and q.dequeue() is None


def test_capacity_rejects_when_full():
    q = Queue(capacity=2)
    assert q.enqueue(1) and q.enqueue(2)
    assert q.is_full()
    assert q.enqueue(3) is False
    assert q.to_list() == [1, 2]
    q.dequeue()
    assert q.enqueue(3)


def test_remove_where():
    q = Queue()
    for i in range(6):
        q.enqueue(i)
    assert q.remove_where(lambda x: x % 2 == 0) == 3
    assert q.to_list() == [1, 3, 5]
    assert q.dequeue() == 1
