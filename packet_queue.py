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
        return (self.front + self.size - 1) % self.capacity

    def enqueue(self, item):
        if self.is_full():
            raise OverflowError("Queue is full")
        index = (self.front + self.size) % self.capacity
        self.items[index] = item
        self.size += 1

    def dequeue(self):
        if self.is_empty():
            raise IndexError("Queue is empty")
        item = self.items[self.front]
        self.items[self.front] = None
        self.front = (self.front + 1) % self.capacity
        self.size -= 1
        return item

    def peek(self):
        if self.is_empty():
            raise IndexError("Queue is empty")
        return self.items[self.front]

    def to_list(self):
        return [self.items[(self.front + i) % self.capacity]
                for i in range(self.size)]
