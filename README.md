# Network Packet Routing and Traffic Simulator

MCA Data Structures mini project. It simulates packets travelling through a network of 8 routers. The whole project is built around **one data structure, the Queue**, written from scratch in Python. No real network traffic is sent.

![Screenshot of the simulator](docs/screenshot.png)

## How to run

Requires Python 3.10 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:8000 in a browser. To run the tests: `python -m unittest`

## Using it

- **Play / Step:** run the simulation tick by tick and watch packets move between routers. Keyboard shortcuts: Space plays or pauses, S steps.
- **Send packets:** send 1 or 5 packets between two routers. **Show route** displays the BFS route, along with a table of every enqueue and dequeue BFS made.
- **Traffic settings:** change random traffic, queue capacity and router speed. Raise the traffic or lower the capacity to cause congestion and dropped packets.
- **Click a router** to see its queue as a circular array, with front (F) and rear (R) markers.
- **Click a link** to take it down or bring it back up. Packets automatically route around a link that is down.

## Files

| File | Contents |
|---|---|
| `packet_queue.py` | The Queue (circular array) |
| `network.py` | Routers, links and Breadth-First Search |
| `simulator.py` | Packets, router buffers and the steps of the simulation |
| `app.py` | Flask web server with a small JSON API |
| `templates/index.html`, `static/` | The web page: layout, styles and animation |
| `test_project.py` | Tests |

## The Queue

A queue is First In, First Out: the first packet to arrive is the first to leave.

It is stored as a **circular array** of fixed size:

- `front` is the index of the oldest item.
- A new item is written at index `(front + size) % capacity`. When it reaches the end of the array, writing wraps around to index 0, so freed space is reused without shifting any items.

| Operation | What it does | Time |
|---|---|---|
| `enqueue(item)` | Add at the rear (error if full) | O(1) |
| `dequeue()` | Remove from the front (error if empty) | O(1) |
| `peek()` | Look at the front item | O(1) |
| `is_empty()`, `is_full()` | Check the size | O(1) |
| `to_list()` | Items from front to rear | O(n) |

Space: O(capacity).

### Where the Queue is used

1. **Router buffers.** Each router has a queue of fixed capacity. Arriving packets are enqueued. If the queue is full, the packet is **dropped**, which is how congestion works in real routers.
2. **Breadth-First Search (BFS).** BFS uses a queue to visit routers in order of distance, so the first time it reaches the destination, it has found the route with the fewest hops. Time: O(V + E), where V is the number of routers and E the number of links.

## How a tick works

1. Every router dequeues up to *router speed* packets from the front of its queue.
2. Each of those packets moves one hop. The next router is found with BFS from the packet's current router, so a packet adapts if a link goes down. If there is no route at all, the packet is dropped.
3. A packet that reaches its destination is **delivered**. Any other packet is enqueued at the next router, or dropped if that router's queue is full.
4. New random packets are created and enqueued at their source routers. They start moving in the next tick.

**Avg delay** is the average number of ticks from a packet's creation to its delivery. **Delivery rate** is delivered ÷ (delivered + dropped).

## License

MIT, see [LICENSE](LICENSE).
