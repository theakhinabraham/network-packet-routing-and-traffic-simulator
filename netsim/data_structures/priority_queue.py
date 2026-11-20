"""
Priority Queue backed by the custom Binary Min-Heap.

Every element is wrapped in a ``PQEntry(priority, sequence, item)``.
The heap orders entries by ``priority`` first and by ``sequence`` second.
``sequence`` is a monotonically increasing insertion counter, so two
elements with the same priority come out in arrival order (FIFO fairness).
This makes the priority queue *stable* without any sorting.

Lower number = served first:
  packets: 0 Critical, 1 High, 2 Normal, 3 Low
  Dijkstra: priority = tentative distance

Complexity: insert O(log n), extract_min O(log n), peek O(1),
heapify O(n), remove O(n).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Generic, Iterable, Optional, TypeVar

from .binary_heap import BinaryHeap, Tracer

T = TypeVar("T")


@dataclass
class PQEntry(Generic[T]):
    priority: float
    sequence: int
    item: T


def _entry_less(a: PQEntry, b: PQEntry) -> bool:
    if a.priority != b.priority:
        return a.priority < b.priority
    return a.sequence < b.sequence


class PriorityQueue(Generic[T]):
    def __init__(self, tracer: Optional[Tracer] = None) -> None:
        self._heap: BinaryHeap[PQEntry[T]] = BinaryHeap(_entry_less, tracer)
        self._next_seq = 0

    def insert(self, item: T, priority: float, sequence: Optional[int] = None) -> PQEntry[T]:
        """Insert with a priority. Pass ``sequence`` to re-insert an element
        while keeping its original arrival order."""
        if sequence is None:
            sequence = self._next_seq
            self._next_seq += 1
        entry = PQEntry(priority, sequence, item)
        self._heap.insert(entry)
        return entry

    def extract_min(self) -> Optional[T]:
        entry = self._heap.extract_min()
        return entry.item if entry else None

    def extract_entry(self) -> Optional[PQEntry[T]]:
        return self._heap.extract_min()

    def peek(self) -> Optional[T]:
        entry = self._heap.peek()
        return entry.item if entry else None

    def peek_entry(self) -> Optional[PQEntry[T]]:
        return self._heap.peek()

    def heapify(self, pairs: Iterable[tuple[T, float]]) -> None:
        """Bulk-build from (item, priority) pairs in O(n)."""
        entries = []
        for item, priority in pairs:
            entries.append(PQEntry(priority, self._next_seq, item))
            self._next_seq += 1
        self._heap.heapify(entries)

    def remove(self, predicate: Callable[[T], bool]) -> Optional[T]:
        entry = self._heap.remove(lambda e: predicate(e.item))
        return entry.item if entry else None

    def size(self) -> int:
        return self._heap.size()

    def is_empty(self) -> bool:
        return self._heap.is_empty()

    def clear(self) -> None:
        self._heap.clear()
        self._next_seq = 0

    def is_valid(self) -> bool:
        return self._heap.is_valid()

    def snapshot(self) -> list[PQEntry[T]]:
        """Entries in heap-array order, for rendering only."""
        return self._heap.snapshot()

    @property
    def tracer(self) -> Optional[Tracer]:
        return self._heap.tracer

    @tracer.setter
    def tracer(self, fn: Optional[Tracer]) -> None:
        self._heap.tracer = fn

    def __len__(self) -> int:
        return self._heap.size()
