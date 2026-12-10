"""The one data structure of this project: a Queue, written from scratch.

It is a circular array of fixed size. `front` is the index of the oldest
item. New items are written at (front + size) % capacity, so when the end
of the array is reached, writing wraps around to index 0.

Used for:
  * every router's packet buffer (packets leave in the order they came)
  * Breadth-First Search, which finds the route of each packet
"""


class Queue:
    def __init__(self, capacity):
        if capacity < 1:
            raise ValueError("Capacity must be at least 1")
        self.items = [None] * capacity
        self.capacity = capacity
        self.front = 0
        self.size = 0

    def is_empty(self):
        return self.size == 0

    def is_full(self):
        return self.size == self.capacity

    def rear(self):
        """Index of the newest item."""
        return (self.front + self.size - 1) % self.capacity

    def enqueue(self, item):
        """Add an item at the rear. O(1)"""
        if self.is_full():
            raise OverflowError("Queue is full")
        index = (self.front + self.size) % self.capacity
        self.items[index] = item
        self.size += 1

    def dequeue(self):
        """Remove and return the item at the front. O(1)"""
        if self.is_empty():
            raise IndexError("Queue is empty")
        item = self.items[self.front]
        self.items[self.front] = None
        self.front = (self.front + 1) % self.capacity
        self.size -= 1
        return item

    def peek(self):
        """Return the front item without removing it. O(1)"""
        if self.is_empty():
            raise IndexError("Queue is empty")
        return self.items[self.front]

    def to_list(self):
        """Items from front to rear. O(n)"""
        return [self.items[(self.front + i) % self.capacity]
                for i in range(self.size)]
