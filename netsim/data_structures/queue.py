"""
FIFO Queue built on the custom doubly linked list.

  enqueue  -> append at the tail      O(1)
  dequeue  -> remove from the head    O(1)
  peek     -> read the head           O(1)
  size     -> stored counter          O(1)
  clear    -> drop all references     O(1)

An optional ``capacity`` makes it a bounded buffer: ``enqueue`` returns
``False`` when the queue is full instead of growing. Routers use this for
drop-tail buffering; BFS uses an unbounded instance as its frontier.
"""

from __future__ import annotations

import math
from typing import Callable, Generic, Iterator, Optional, TypeVar

from .linked_list import LinkedList

T = TypeVar("T")


class QueueFullError(Exception):
    pass


class Queue(Generic[T]):
    def __init__(self, capacity: float = math.inf) -> None:
        self._list: LinkedList[T] = LinkedList()
        self._capacity = capacity

    def enqueue(self, item: T) -> bool:
        """Add to the back. Returns False (and does nothing) if the queue is full."""
        if self.is_full():
            return False
        self._list.append(item)
        return True

    def dequeue(self) -> Optional[T]:
        """Remove from the front. Returns None if the queue is empty."""
        return self._list.remove_first()

    def peek(self) -> Optional[T]:
        """Read the front element without removing it."""
        return self._list.first()

    def is_empty(self) -> bool:
        return self._list.is_empty()

    def is_full(self) -> bool:
        return self._list.size() >= self._capacity

    def size(self) -> int:
        return self._list.size()

    def capacity(self) -> float:
        return self._capacity

    def set_capacity(self, capacity: float) -> None:
        self._capacity = capacity

    def clear(self) -> None:
        self._list.clear()

    def remove_where(self, predicate: Callable[[T], bool]) -> int:
        """Remove matching elements (e.g. when a router goes offline). O(n)"""
        return self._list.remove_all(predicate)

    def traverse(self, visit: Callable[[T, int], Optional[bool]]) -> None:
        self._list.traverse(visit)

    def to_list(self) -> list[T]:
        """Front -> back snapshot, for rendering only."""
        return self._list.to_list()

    def __iter__(self) -> Iterator[T]:
        return iter(self._list)

    def __len__(self) -> int:
        return self._list.size()
