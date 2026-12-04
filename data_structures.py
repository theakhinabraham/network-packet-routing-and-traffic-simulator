"""The four data structures used in the project, written from scratch."""


class Node:
    def __init__(self, data):
        self.data = data
        self.next = None


class LinkedList:
    """Singly linked list. Used for the activity log (newest entry first)."""

    def __init__(self):
        self.head = None

    def insert_front(self, data):
        node = Node(data)
        node.next = self.head
        self.head = node

    def to_list(self):
        result = []
        current = self.head
        while current is not None:
            result.append(current.data)
            current = current.next
        return result


class Queue:
    """FIFO queue made of linked nodes. Used for router buffers and BFS."""

    def __init__(self):
        self.front = None
        self.rear = None
        self.size = 0

    def is_empty(self):
        return self.size == 0

    def enqueue(self, data):
        node = Node(data)
        if self.is_empty():
            self.front = node
        else:
            self.rear.next = node
        self.rear = node
        self.size += 1

    def dequeue(self):
        if self.is_empty():
            raise IndexError("Queue is empty")
        data = self.front.data
        self.front = self.front.next
        self.size -= 1
        if self.front is None:
            self.rear = None
        return data


class PriorityQueue:
    """Binary min-heap: the smallest priority number comes out first.

    Used to choose which packet a router sends next, and in Dijkstra.
    """

    def __init__(self):
        self.heap = []
        self.counter = 0  # keeps items of equal priority in arrival order

    def is_empty(self):
        return len(self.heap) == 0

    def insert(self, priority, data):
        self.heap.append((priority, self.counter, data))
        self.counter += 1
        # Move the new item up until its parent is smaller
        i = len(self.heap) - 1
        while i > 0:
            parent = (i - 1) // 2
            if not self._smaller(i, parent):
                break
            self._swap(i, parent)
            i = parent

    def remove_min(self):
        """Remove the top item and return it as (priority, data)."""
        if self.is_empty():
            raise IndexError("Priority queue is empty")
        self._swap(0, len(self.heap) - 1)
        priority, _, data = self.heap.pop()
        # Move the new top item down until both children are larger
        i = 0
        while True:
            smallest = i
            for child in (2 * i + 1, 2 * i + 2):
                if child < len(self.heap) and self._smaller(child, smallest):
                    smallest = child
            if smallest == i:
                break
            self._swap(i, smallest)
            i = smallest
        return priority, data

    def _smaller(self, i, j):
        # Compare (priority, counter) only
        return self.heap[i][:2] < self.heap[j][:2]

    def _swap(self, i, j):
        self.heap[i], self.heap[j] = self.heap[j], self.heap[i]


class Graph:
    """Undirected weighted graph (adjacency list). Used for the network.

    Example: {"R1": {"R2": 4}, "R2": {"R1": 4}}
    """

    def __init__(self):
        self.adjacent = {}

    def add_vertex(self, vertex):
        self.adjacent[vertex] = {}

    def add_edge(self, a, b, weight):
        self.adjacent[a][b] = weight
        self.adjacent[b][a] = weight

    def remove_edge(self, a, b):
        self.adjacent[a].pop(b, None)
        self.adjacent[b].pop(a, None)

    def has_edge(self, a, b):
        return b in self.adjacent[a]

    def edges(self):
        """Return every edge once as (a, b, weight)."""
        return [(a, b, weight)
                for a in self.adjacent
                for b, weight in self.adjacent[a].items() if a < b]
