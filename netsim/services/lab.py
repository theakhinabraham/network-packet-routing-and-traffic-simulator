"""
Data Structures Lab – stand-alone instances of the SAME custom classes the
simulator uses (Queue, PriorityQueue/BinaryHeap, LinkedList), driven one
operation at a time from the browser so each can be demonstrated in a viva.

Every operation returns the structure's state after the operation, and the
heap operations also return the sequence of compare / swap "frames" captured
through the BinaryHeap tracer hook, so the browser can animate the sift-up /
sift-down that actually happened inside the Python implementation.
"""

from __future__ import annotations

import random
from typing import Any, Optional

from netsim.data_structures.graph import Graph
from netsim.data_structures.linked_list import LinkedList
from netsim.data_structures.priority_queue import PQEntry, PriorityQueue
from netsim.data_structures.queue import Queue
from netsim.models.packet import PRIORITY_NAMES, priority_from_name

COMPLEXITY = {
    "enqueue": "O(1)", "dequeue": "O(1)", "peek": "O(1)", "clear": "O(1)", "capacity": "O(1)",
    "insert": "O(log n)", "extract": "O(log n)", "heapify": "O(n)", "random": "O(log n)",
    "append": "O(1)", "prepend": "O(1)", "remove": "O(n)", "search": "O(n)", "traverse": "O(n)",
    "load": "O(k)", "remove_first": "O(1)",
}


class DataStructuresLab:
    def __init__(self, seed: int = 7) -> None:
        self.rng = random.Random(seed)
        self.reset_all()

    def reset_all(self) -> None:
        self.queue: Queue[dict] = Queue(6)
        self._queue_seq = 0
        self.pq: PriorityQueue[dict] = PriorityQueue()
        self._pq_seq = 0
        self.ll: LinkedList[dict] = LinkedList()
        self._ll_seq = 0

    # ================================================================== Queue
    def queue_state(self) -> dict:
        items = self.queue.to_list()
        return {
            "items": items,
            "size": self.queue.size(),
            "capacity": int(self.queue.capacity()),
            "front": items[0]["label"] if items else None,
            "back": items[-1]["label"] if items else None,
            "is_empty": self.queue.is_empty(),
            "is_full": self.queue.is_full(),
        }

    def queue_op(self, op: str, label: Optional[str] = None, priority: Any = "Normal",
                 capacity: Optional[int] = None) -> dict:
        result: Any = None
        if op == "enqueue":
            self._queue_seq += 1
            item = {"label": (label or f"P{self._queue_seq:03d}").strip()[:12],
                    "priority": priority_from_name(priority), "arrival": self._queue_seq}
            item["priority_name"] = PRIORITY_NAMES[item["priority"]]
            if self.queue.enqueue(item):
                message = f"enqueue({item['label']}) - appended at the tail"
                result = item
            else:
                message = f"Buffer full ({int(self.queue.capacity())}/{int(self.queue.capacity())}) - {item['label']} DROPPED (drop-tail)"
                result = {"dropped": item}
        elif op == "dequeue":
            item = self.queue.dequeue()
            message = f"dequeue() -> {item['label']} removed from the head (FIFO)" if item else "dequeue() on an empty queue -> None"
            result = item
        elif op == "peek":
            item = self.queue.peek()
            message = f"peek() -> {item['label']} (not removed)" if item else "peek() on an empty queue -> None"
            result = item
        elif op == "clear":
            self.queue.clear()
            message = "clear() - head and tail references dropped"
        elif op == "capacity":
            cap = max(1, min(12, int(capacity or 6)))
            self.queue.set_capacity(cap)
            message = f"Buffer capacity set to {cap}"
        else:
            raise ValueError(f"Unknown queue operation {op}")
        return {"op": op, "message": message, "result": result,
                "complexity": COMPLEXITY.get(op), "state": self.queue_state()}

    # ========================================================= Priority queue
    @staticmethod
    def _entry_view(e: PQEntry[dict]) -> dict:
        return {"label": e.item["label"], "priority": e.priority,
                "priority_name": PRIORITY_NAMES[int(e.priority)], "seq": e.sequence}

    def pq_state(self) -> dict:
        heap = [self._entry_view(e) for e in self.pq.snapshot()]
        return {"heap": heap, "size": self.pq.size(), "valid": self.pq.is_valid(),
                "min": heap[0] if heap else None}

    def _capture(self) -> list[dict]:
        frames: list[dict] = []

        def tracer(event: str, i: int, j: int) -> None:
            frames.append({"event": event, "i": i, "j": j,
                           "heap": [self._entry_view(e) for e in self.pq.snapshot()]})
        self.pq.tracer = tracer
        return frames

    def pq_op(self, op: str, label: Optional[str] = None, priority: Any = "Normal", count: int = 7) -> dict:
        result: Any = None
        frames: list[dict] = []
        if op in ("insert", "random"):
            if op == "random":
                priority = self.rng.randrange(len(PRIORITY_NAMES))
                label = None
            self._pq_seq += 1
            prio = priority_from_name(priority)
            item = {"label": (label or f"P{self._pq_seq:03d}").strip()[:12]}
            before = [self._entry_view(e) for e in self.pq.snapshot()]
            frames = self._capture()
            entry = self.pq.insert(item, prio)
            # first frame: the new entry placed at the next free leaf (before sift-up)
            frames.insert(0, {"event": "append", "i": len(before), "j": len(before),
                              "heap": before + [self._entry_view(entry)]})
            message = (f"insert({item['label']}, {PRIORITY_NAMES[prio]}) - placed at index {len(before)}, "
                       f"sifted up with {sum(1 for f in frames if f['event'] == 'swap')} swap(s)")
            result = self._entry_view(entry)
        elif op == "extract":
            if self.pq.is_empty():
                message = "extract_min() on an empty heap -> None"
            else:
                before = [self._entry_view(e) for e in self.pq.snapshot()]
                frames = self._capture()
                entry = self.pq.extract_entry()
                assert entry is not None
                frames.insert(0, {"event": "remove-root", "i": 0, "j": 0, "heap": before})
                result = self._entry_view(entry)
                message = (f"extract_min() -> {result['label']} ({result['priority_name']}, arrival #{result['seq']}); "
                           f"last leaf moved to root and sifted down with "
                           f"{sum(1 for f in frames if f['event'] == 'swap')} swap(s)")
        elif op == "peek":
            entry = self.pq.peek_entry()
            result = self._entry_view(entry) if entry else None
            message = f"peek() -> {result['label']} ({result['priority_name']})" if result else "peek() on an empty heap -> None"
        elif op == "heapify":
            n = max(2, min(15, int(count)))
            self.pq.clear()
            self._pq_seq = 0
            pairs = []
            for _ in range(n):
                self._pq_seq += 1
                pairs.append(({"label": f"P{self._pq_seq:03d}"}, self.rng.randrange(len(PRIORITY_NAMES))))
            frames = self._capture()
            # initial frame: the unordered array before Floyd's bottom-up build
            unordered = [{"label": it["label"], "priority": p, "priority_name": PRIORITY_NAMES[p], "seq": i}
                         for i, (it, p) in enumerate(pairs)]
            self.pq.heapify(pairs)
            frames.insert(0, {"event": "array", "i": -1, "j": -1, "heap": unordered})
            message = (f"heapify({n} packets) - bottom-up build from index {n // 2 - 1} to 0, "
                       f"{sum(1 for f in frames if f['event'] == 'swap')} swap(s), O(n)")
        elif op == "clear":
            self.pq.clear()
            self._pq_seq = 0
            message = "clear() - heap emptied"
        else:
            raise ValueError(f"Unknown priority queue operation {op}")
        self.pq.tracer = None
        if frames:
            frames.append({"event": "done", "i": -1, "j": -1, "heap": self.pq_state()["heap"]})
        return {"op": op, "message": message, "result": result, "frames": frames,
                "complexity": COMPLEXITY.get(op), "state": self.pq_state()}

    # ============================================================ Linked list
    def ll_state(self) -> dict:
        nodes = self.ll.to_list()
        return {"nodes": nodes, "size": self.ll.size(),
                "head": nodes[0]["label"] if nodes else None,
                "tail": nodes[-1]["label"] if nodes else None}

    def ll_op(self, op: str, label: Optional[str] = None, engine: Any = None) -> dict:
        result: Any = None
        visited: list[int] = []
        found_index = -1
        text = (label or "").strip()
        if op in ("append", "prepend"):
            self._ll_seq += 1
            record = {"label": (text or f"E{self._ll_seq:03d}")[:14], "detail": "manual record", "seq": self._ll_seq}
            (self.ll.append if op == "append" else self.ll.prepend)(record)
            message = f"{op}({record['label']}) - new node linked at the {'tail' if op == 'append' else 'head'}"
            result = record
        elif op == "search":
            value, index, steps = self.ll.search_with_index(lambda r: r["label"].lower() == text.lower())
            visited = list(range(steps if index < 0 else index + 1))
            found_index = index
            result = value
            message = (f"search({text}) -> found at index {index} after visiting {steps} node(s)" if value
                       else f"search({text}) -> not found after visiting all {steps} node(s)")
        elif op == "remove":
            value, index, steps = self.ll.search_with_index(lambda r: r["label"].lower() == text.lower())
            visited = list(range(steps if index < 0 else index + 1))
            found_index = index
            if value is not None:
                self.ll.remove(lambda r: r is value)
                message = f"remove({text}) - found at index {index}; neighbours re-linked around it"
            else:
                message = f"remove({text}) - not found"
            result = value
        elif op == "remove_first":
            value = self.ll.remove_first()
            result = value
            message = f"remove_first() -> {value['label']} (head moved forward)" if value else "remove_first() on an empty list"
        elif op == "traverse":
            order: list[str] = []
            self.ll.traverse(lambda r, i: order.append(r["label"]))
            visited = list(range(len(order)))
            message = "traverse(): " + (" -> ".join(order) if order else "(empty)")
            result = order
        elif op == "clear":
            self.ll.clear()
            message = "clear() - head = tail = None, size = 0"
        elif op == "load":
            self.ll.clear()
            if engine is not None:
                for p in reversed(engine.packets.to_list_reverse(8)):
                    self._ll_seq += 1
                    self.ll.append({"label": p.id, "seq": self._ll_seq,
                                    "detail": f"{p.source}->{p.destination} · {p.status}"})
            message = f"Loaded the {self.ll.size()} most recent packet-history records from the simulator"
        else:
            raise ValueError(f"Unknown linked list operation {op}")
        return {"op": op, "message": message, "result": result, "visited": visited,
                "found_index": found_index, "complexity": COMPLEXITY.get(op), "state": self.ll_state()}

    # ================================================================== Graph
    @staticmethod
    def adjacency(graph: Graph) -> list[dict]:
        """The real adjacency lists: each vertex and its linked list of AdjEntry nodes."""
        out = []
        for vertex in graph.vertices():
            entries = []
            for entry in vertex.adjacency:
                e = entry.edge
                entries.append({"to": entry.vertex.id, "latency": e.latency, "active": e.active, "link": e.id})
            out.append({"id": vertex.id, "online": vertex.data.online, "degree": len(entries), "adjacency": entries})
        return out
