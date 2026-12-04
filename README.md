# Network Packet Routing and Traffic Simulator

MCA Semester 1 Data Structures mini project. It simulates packets moving through a small network of routers, using data structures written from scratch in Python. No real network traffic is sent.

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

## Files

| File | Contents |
|---|---|
| `data_structures.py` | Linked List, Queue, Priority Queue, Graph |
| `routing.py` | BFS and Dijkstra |
| `simulator.py` | Packets, routers and the simulation steps |
| `app.py`, `templates/index.html` | The web page (Flask) |
| `test_project.py` | Tests |

## Data structures used

V = routers, E = links, n = items stored.

| Structure | Used for | Time complexity |
|---|---|---|
| Graph (adjacency list) | Routers and links | Add, update or remove a link: O(1) |
| Queue (linked nodes) | Packets arriving at a router; BFS | Enqueue, dequeue: O(1) |
| Priority Queue (binary min-heap) | Choosing the next packet to send; Dijkstra | Insert, remove: O(log n) |
| Linked List | Activity log | Insert at front: O(1), traverse: O(n) |

## Routing algorithms

- **BFS** finds the route with the fewest hops: O(V + E).
- **Dijkstra** finds the route with the lowest total latency: O((V + E) log V).

From R1 to R6, BFS gives R1 → R2 → R6 (2 hops, 19 ms), while Dijkstra gives R1 → R4 → R5 → R6 (3 hops, 9 ms).

## How the simulation works

1. A new packet gets a route from BFS or Dijkstra and enters the buffer of its first router.
2. On each step, every router moves its buffered packets into its priority queue and sends the most important one to the next router. Packets with equal priority go in arrival order.
3. A packet is **delivered** when it reaches its destination.
4. A packet is **dropped** if the router is full (5 packets), there is no route, or a link on its route was removed.

A hop always takes one step. Link latency is added to the packet's total, but does not change how many steps it takes.

## License

MIT, see [LICENSE](LICENSE).
