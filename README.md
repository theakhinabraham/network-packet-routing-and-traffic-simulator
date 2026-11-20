# Network Packet Routing and Traffic Simulator

An interactive, educational network simulator built for an MCA Data Structures mini-project. Build a network of routers, send prioritised packets through it, watch them queue, get scheduled, travel along links, congest routers and get dropped — and see the **Graph, Queue, Binary-Heap Priority Queue and Linked List** that make it work.

- All data structures and algorithms are implemented from scratch in Python (no `heapq`, `deque` or sorting).
- BFS (custom Queue) and Dijkstra (custom Priority Queue) routing, compared side by side.
- Discrete-time, deterministic simulation engine with congestion, drops, rerouting and live metrics.
- Browser dashboard: SVG topology editor with animated packets, monitors, charts, activity log.
- **Data Structures Lab** for the viva: operate and animate each structure step by step.
- Works offline (no CDN; icons are vendored).

![Dashboard with live traffic: packets animated along their routes, router congestion rings and the BFS vs Dijkstra route preview](docs/screenshots/dashboard.png)

## Screenshots

### Routing algorithms

| BFS vs Dijkstra on the same network | Dijkstra step by step (heap, distance table, relaxed edges) |
|---|---|
| ![Route comparison](docs/screenshots/routing-comparison.png) | ![Dijkstra traversal player](docs/screenshots/dijkstra-traversal.png) |

### Network and monitoring

| Topology editor | Router monitor (FIFO buffers + scheduler heaps) |
|---|---|
| ![Topology editor](docs/screenshots/topology-editor.png) | ![Router monitor](docs/screenshots/router-monitor.png) |

| Packet monitor with a packet's full event history |
|---|
| ![Packet monitor](docs/screenshots/packet-monitor.png) |

### Data Structures Lab

| Binary heap: insert with sift-up | Linked list: linear search | Graph: real adjacency lists |
|---|---|---|
| ![Binary heap](docs/screenshots/lab-binary-heap.png) | ![Linked list](docs/screenshots/lab-linked-list.png) | ![Graph adjacency lists](docs/screenshots/lab-graph.png) |

## Quick start

Requires Python 3.10+.

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py                      # opens http://127.0.0.1:5000
```

Options: `python run.py --port 8080 --no-browser`.

Run the tests:

```bash
python -m pytest
```

## Using it

1. **Dashboard** — pick a source and destination in *Packet Generator* (the *Route Preview* shows the BFS and Dijkstra routes), press **Generate packet**, then **Start** (or **Step** to go one tick at a time). Turn on *Automatic traffic* to create congestion.
2. **Network Topology** — drag routers; use *Add router*, *Connect* and *Delete*; click a router or link to edit buffer capacity, processing rate, latency and bandwidth or to toggle it. Save / Load / Import / Export the network, or restore the default.
3. **Packet Monitor / Router Monitor / Activity Logs** — inspect packet records, router buffers and schedulers, and every event.
4. **Routing Algorithms** — compare BFS and Dijkstra, choose which one the simulation uses, and replay either traversal step by step.
5. **Data Structures Lab** — enqueue/dequeue, heap insert/extract/heapify with animated sift-up/down, linked-list search/remove/traverse, and the real adjacency lists.

Keyboard: **Space** start / pause / resume · **S** step.

## Project structure

```
run.py                       launcher
netsim/
  data_structures/           linked_list.py, queue.py, binary_heap.py, priority_queue.py, graph.py
  algorithms/                bfs.py, dijkstra.py, routing.py
  models/                    packet.py, router.py, connection.py, simulation_state.py
  simulation/                engine.py, processor.py, scheduler.py, generator.py, network.py
  services/                  persistence.py, lab.py
  utils/                     metrics.py, helpers.py, markdown.py
  web/                       app.py, api.py, templates/, static/ (css, js, vendor)
tests/                       pytest suites for every structure, algorithm and the engine
docs/DOCUMENTATION.md        academic documentation (also shown in the app)
saved/                       created when you press Save
```

## Documentation

See [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md) (also under **Documentation** in the app) for the problem statement, objectives, design of each data structure, how FIFO buffering and priority scheduling interact, algorithm walkthroughs, complexity analysis, metric definitions, limitations and future enhancements.

## License

MIT — see [LICENSE](LICENSE).
