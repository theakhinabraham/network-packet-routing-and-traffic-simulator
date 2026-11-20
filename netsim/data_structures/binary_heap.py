"""
Binary Min-Heap (custom implementation).

The heap is a complete binary tree laid out level by level in a contiguous
array (a Python list used purely as that array):

    parent(i) = (i - 1) // 2      left(i) = 2i + 1      right(i) = 2i + 2

All ordering is done by the heap's own sift-up / sift-down procedures.
Neither ``heapq`` nor any sorting function is used.

The ordering is defined by a ``less(a, b)`` function, so the same heap serves
Dijkstra (ordered by distance) and the packet scheduler (ordered by
(priority, arrival sequence)).

Complexity (n = number of elements):
  insert ........... O(log n)  append + sift-up (at most tree height swaps)
  extract_min ...... O(log n)  move last to root + sift-down
  peek ............. O(1)
  heapify(items) ... O(n)      bottom-up build (Floyd's method)
  remove(pred) ..... O(n)      linear search for the element + O(log n) repair
  size / is_empty .. O(1)

An optional ``tracer`` callback receives ("compare"|"swap", i, j) events so
the Data Structures Lab can animate the heap rearrangement.
"""

from __future__ import annotations

from typing import Callable, Generic, Optional, TypeVar

T = TypeVar("T")
Tracer = Callable[[str, int, int], None]


class BinaryHeap(Generic[T]):
    def __init__(self, less: Callable[[T, T], bool], tracer: Optional[Tracer] = None) -> None:
        self._data: list[T] = []
        self._less = less
        self.tracer = tracer

    # ----------------------------------------------------------------- public
    def insert(self, item: T) -> None:
        """Heap insertion: place at the next free leaf, then sift up. O(log n)"""
        self._data.append(item)
        self._sift_up(len(self._data) - 1)

    def extract_min(self) -> Optional[T]:
        """Heap removal of the root. O(log n)"""
        if not self._data:
            return None
        root = self._data[0]
        last = self._data.pop()
        if self._data:
            self._data[0] = last
            if self.tracer:
                self.tracer("move-last-to-root", len(self._data), 0)
            self._sift_down(0)
        return root

    def peek(self) -> Optional[T]:
        return self._data[0] if self._data else None

    def size(self) -> int:
        return len(self._data)

    def is_empty(self) -> bool:
        return not self._data

    def clear(self) -> None:
        self._data = []

    def heapify(self, items: list[T]) -> None:
        """Build a heap from arbitrary items in O(n) by sifting down every
        internal node, starting from the last parent and moving to the root."""
        self._data = list(items)
        for i in range(len(self._data) // 2 - 1, -1, -1):
            self._sift_down(i)

    def remove(self, predicate: Callable[[T], bool]) -> Optional[T]:
        """Remove an arbitrary element: swap it with the last leaf, shrink,
        then repair in whichever direction is needed. O(n) to find + O(log n)."""
        for i, item in enumerate(self._data):
            if predicate(item):
                last = self._data.pop()
                if i < len(self._data):
                    self._data[i] = last
                    self._sift_down(i)
                    self._sift_up(i)
                return item
        return None

    def is_valid(self) -> bool:
        """Check the heap property: no child is smaller than its parent."""
        n = len(self._data)
        for i in range(n):
            for c in (2 * i + 1, 2 * i + 2):
                if c < n and self._less(self._data[c], self._data[i]):
                    return False
        return True

    def snapshot(self) -> list[T]:
        """Copy of the array in heap (level) order, for rendering only."""
        return list(self._data)

    def __len__(self) -> int:
        return len(self._data)

    # ---------------------------------------------------------------- private
    @staticmethod
    def parent(i: int) -> int:
        return (i - 1) // 2

    def _swap(self, i: int, j: int) -> None:
        self._data[i], self._data[j] = self._data[j], self._data[i]
        if self.tracer:
            self.tracer("swap", i, j)

    def _sift_up(self, i: int) -> None:
        while i > 0:
            p = (i - 1) // 2
            if self.tracer:
                self.tracer("compare", i, p)
            if self._less(self._data[i], self._data[p]):
                self._swap(i, p)
                i = p
            else:
                break

    def _sift_down(self, i: int) -> None:
        n = len(self._data)
        while True:
            left, right = 2 * i + 1, 2 * i + 2
            smallest = i
            if left < n:
                if self.tracer:
                    self.tracer("compare", left, smallest)
                if self._less(self._data[left], self._data[smallest]):
                    smallest = left
            if right < n:
                if self.tracer:
                    self.tracer("compare", right, smallest)
                if self._less(self._data[right], self._data[smallest]):
                    smallest = right
            if smallest == i:
                return
            self._swap(i, smallest)
            i = smallest
