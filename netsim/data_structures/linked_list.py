"""
Doubly Linked List (custom implementation).

Storage is a chain of ``ListNode`` objects joined by ``next`` / ``prev``
references. No Python list is used as the underlying storage.

Used for:
  * Graph adjacency lists (one linked list per vertex)
  * The Queue (router packet buffers, BFS frontier)
  * Packet history, the activity/event log, in-flight packets, metric samples

Complexity (n = number of nodes):
  append / prepend ............ O(1)   (head and tail pointers)
  remove_first / remove_last .. O(1)
  remove_node(node) ........... O(1)   (reference already known)
  remove(predicate) ........... O(n)   (linear search, then O(1) unlink)
  search(predicate) ........... O(n)
  traverse .................... O(n)
  size ........................ O(1)   (counter updated on every change)
  clear ....................... O(1)   (drops head/tail references)
"""

from __future__ import annotations

from typing import Callable, Generic, Iterator, Optional, TypeVar

T = TypeVar("T")


class ListNode(Generic[T]):
    __slots__ = ("value", "next", "prev")

    def __init__(self, value: T) -> None:
        self.value: T = value
        self.next: Optional[ListNode[T]] = None
        self.prev: Optional[ListNode[T]] = None


class LinkedList(Generic[T]):
    def __init__(self) -> None:
        self._head: Optional[ListNode[T]] = None
        self._tail: Optional[ListNode[T]] = None
        self._count = 0

    # ------------------------------------------------------------------ insert
    def append(self, value: T) -> ListNode[T]:
        """Insert at the tail. O(1)"""
        node = ListNode(value)
        if self._tail is None:
            self._head = self._tail = node
        else:
            node.prev = self._tail
            self._tail.next = node
            self._tail = node
        self._count += 1
        return node

    def prepend(self, value: T) -> ListNode[T]:
        """Insert at the head. O(1)"""
        node = ListNode(value)
        if self._head is None:
            self._head = self._tail = node
        else:
            node.next = self._head
            self._head.prev = node
            self._head = node
        self._count += 1
        return node

    # ------------------------------------------------------------------ remove
    def remove_first(self) -> Optional[T]:
        """Remove and return the head value. O(1)"""
        if self._head is None:
            return None
        node = self._head
        self._unlink(node)
        return node.value

    def remove_last(self) -> Optional[T]:
        """Remove and return the tail value. O(1)"""
        if self._tail is None:
            return None
        node = self._tail
        self._unlink(node)
        return node.value

    def remove_node(self, node: ListNode[T]) -> T:
        """Unlink a node whose reference is already known. O(1)"""
        self._unlink(node)
        return node.value

    def remove(self, predicate: Callable[[T], bool]) -> Optional[T]:
        """Remove the first value matching ``predicate``. O(n)"""
        current = self._head
        while current is not None:
            if predicate(current.value):
                self._unlink(current)
                return current.value
            current = current.next
        return None

    def remove_all(self, predicate: Callable[[T], bool]) -> int:
        """Remove every matching value; returns how many were removed. O(n)"""
        removed = 0
        current = self._head
        while current is not None:
            nxt = current.next
            if predicate(current.value):
                self._unlink(current)
                removed += 1
            current = nxt
        return removed

    # ------------------------------------------------------------------ search
    def search(self, predicate: Callable[[T], bool]) -> Optional[T]:
        """Linear search from head to tail. O(n)"""
        current = self._head
        while current is not None:
            if predicate(current.value):
                return current.value
            current = current.next
        return None

    def search_with_index(self, predicate: Callable[[T], bool]) -> tuple[Optional[T], int, int]:
        """Linear search returning (value, index, nodes_visited)."""
        current = self._head
        index = 0
        while current is not None:
            if predicate(current.value):
                return current.value, index, index + 1
            current = current.next
            index += 1
        return None, -1, index

    def contains(self, predicate: Callable[[T], bool]) -> bool:
        return self.search(predicate) is not None

    # --------------------------------------------------------------- traversal
    def traverse(self, visit: Callable[[T, int], Optional[bool]]) -> None:
        """Visit head -> tail. Returning ``False`` from ``visit`` stops early. O(n)"""
        current = self._head
        index = 0
        while current is not None:
            nxt = current.next  # allows the callback to remove the current node
            if visit(current.value, index) is False:
                return
            current = nxt
            index += 1

    def traverse_reverse(self, visit: Callable[[T, int], Optional[bool]]) -> None:
        """Visit tail -> head (possible in O(n) because the list is doubly linked)."""
        current = self._tail
        index = self._count - 1
        while current is not None:
            prv = current.prev
            if visit(current.value, index) is False:
                return
            current = prv
            index -= 1

    def filter(self, predicate: Callable[[T], bool]) -> "LinkedList[T]":
        """Return a new LinkedList with the matching values. O(n)"""
        out: LinkedList[T] = LinkedList()
        current = self._head
        while current is not None:
            if predicate(current.value):
                out.append(current.value)
            current = current.next
        return out

    # ------------------------------------------------------------------ access
    def first(self) -> Optional[T]:
        return self._head.value if self._head else None

    def last(self) -> Optional[T]:
        return self._tail.value if self._tail else None

    def at(self, index: int) -> Optional[T]:
        """Value at 0-based ``index``. O(n)"""
        if index < 0 or index >= self._count:
            return None
        current = self._head
        for _ in range(index):
            current = current.next  # type: ignore[union-attr]
        return current.value if current else None

    def head_node(self) -> Optional[ListNode[T]]:
        return self._head

    def tail_node(self) -> Optional[ListNode[T]]:
        return self._tail

    def size(self) -> int:
        return self._count

    def is_empty(self) -> bool:
        return self._count == 0

    def clear(self) -> None:
        self._head = None
        self._tail = None
        self._count = 0

    # --------------------------------------------------------------- rendering
    def to_list(self) -> list[T]:
        """Copy head -> tail into a Python list. For JSON/rendering only."""
        out: list[T] = []
        current = self._head
        while current is not None:
            out.append(current.value)
            current = current.next
        return out

    def to_list_reverse(self, limit: Optional[int] = None) -> list[T]:
        """Copy the newest ``limit`` values (tail backwards). For rendering only."""
        out: list[T] = []
        current = self._tail
        while current is not None and (limit is None or len(out) < limit):
            out.append(current.value)
            current = current.prev
        return out

    def __iter__(self) -> Iterator[T]:
        current = self._head
        while current is not None:
            nxt = current.next
            yield current.value
            current = nxt

    def __len__(self) -> int:
        return self._count

    def __repr__(self) -> str:
        return "LinkedList([" + " <-> ".join(repr(v) for v in self) + "])"

    # ----------------------------------------------------------------- private
    def _unlink(self, node: ListNode[T]) -> None:
        if node.prev is not None:
            node.prev.next = node.next
        else:
            self._head = node.next
        if node.next is not None:
            node.next.prev = node.prev
        else:
            self._tail = node.prev
        node.next = None
        node.prev = None
        self._count -= 1
