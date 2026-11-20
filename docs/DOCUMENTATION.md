# Network Packet Routing and Traffic Simulator

MCA Data Structures mini-project — academic documentation.

> This is an educational simulator. It does not connect to any real network and does not send real packets. Every number shown in the application is produced by the simulation code described here.

---

## 1. Problem Statement

Computer networks consist of routers interconnected through communication links. Data packets must be routed between source and destination nodes while considering connectivity, packet priorities, buffer capacity, link latency and traffic congestion.

Understanding how routing algorithms and data structures manage packets is important in networking. This project simulates a network and demonstrates how **Graphs**, **Queues**, **Priority Queues** and **Linked Lists** can be applied to packet routing and network traffic management.

## 2. Objectives

1. Simulate the topology of a computer network using a Graph.
2. Implement network packet buffering using Queues.
3. Implement packet prioritization using a Priority Queue.
4. Implement packet logging and dynamic record management using Linked Lists.
5. Implement graph traversal (BFS) and shortest-path (Dijkstra) algorithms.
6. Simulate packet transmission, delivery, congestion, delays and packet loss.
7. Visualise routers, connections and packets moving through the network.
8. Display simulation metrics and network performance statistics.
9. Demonstrate the time and space complexity of the implemented data structures and algorithms.
10. Make every data structure visible and demonstrable during a presentation (Data Structures Lab).

## 3. System Overview

| Layer | Location | Responsibility |
|---|---|---|
| Data structures | `netsim/data_structures/` | Linked List, Queue, Binary Heap, Priority Queue, Graph — written from scratch |
| Algorithms | `netsim/algorithms/` | BFS (custom Queue), Dijkstra (custom Priority Queue), routing facade |
| Models | `netsim/models/` | Packet, Router, Connection, Settings, LogEvent |
| Simulation | `netsim/simulation/` | Engine (clock + lifecycle), RouterProcessor, PacketScheduler, PacketGenerator, NetworkManager |
| Services | `netsim/services/` | Persistence (save / load JSON), Data Structures Lab sessions |
| Utilities | `netsim/utils/` | Metrics, congestion levels, Markdown renderer for this page |
| Web | `netsim/web/` | Flask JSON API + browser UI (HTML, CSS, JavaScript, SVG) |

All data structures, algorithms and the simulation run in **Python** on the server. The browser only displays the state it receives and sends user actions.

**Use of Python built-ins.** The core structures never use `list`, `deque`, `heapq`, `sorted()` or `dict` as their storage or ordering mechanism. Python lists appear only to *copy* data out for JSON / rendering (`to_list()`, `snapshot()`), and the algorithms use a hash set / dict for auxiliary bookkeeping (BFS `visited` and `parent`, Dijkstra `dist` and `parent`), which is standard textbook practice and does not replace the Queue / Priority Queue that drive the search.

## 4. Data Structures Used

### 4.1 Doubly Linked List — `linked_list.py`

A chain of `ListNode` objects, each holding `value`, `next` and `prev`. The list keeps `head`, `tail` and a size counter.

**Why:** records are appended continuously and old ones removed from the front; the list does both in O(1) without shifting elements, and its size is unbounded.

**Used for:**

- the **packet history** (every packet ever created) — searched by ID and filtered by status / priority / router in the Packet Monitor
- the **activity log** (every event) — the oldest event is removed from the head when the configurable limit is exceeded
- **adjacency lists** of the graph (one list per router)
- the **in-flight list** (packets currently on links) — arrived packets are unlinked in O(1) with `remove_node`
- the per-tick **metric samples** used by the charts
- the storage underneath the **Queue**

Operations: `append`, `prepend`, `remove(predicate)`, `remove_first`, `remove_last`, `remove_node`, `search`, `search_with_index`, `traverse`, `traverse_reverse`, `filter`, `clear`, `size`.

### 4.2 Queue (FIFO) — `queue.py`

Built on the linked list: `enqueue` appends at the tail, `dequeue` removes the head. An optional capacity turns it into a **bounded drop-tail buffer** — `enqueue` returns `False` when full.

**Why:** a router serves arriving packets in arrival order and has finite memory. BFS also needs a FIFO frontier.

**Used for:** each router's **packet buffer**, and the **BFS frontier**.

Operations: `enqueue`, `dequeue`, `peek`, `is_empty`, `is_full`, `size`, `clear`.

### 4.3 Binary Min-Heap and Priority Queue — `binary_heap.py`, `priority_queue.py`

A complete binary tree stored level by level in an array: `parent(i) = (i-1)//2`, `left(i) = 2i+1`, `right(i) = 2i+2`. Ordering is maintained only by the heap's own **sift-up** and **sift-down**; no sorting is used anywhere.

The Priority Queue wraps each element as `PQEntry(priority, sequence, item)` and compares **(priority, sequence)**. `sequence` is an increasing arrival counter, so equal priorities leave in arrival order — the queue is **stable / fair**.

**Why:** the next packet to transmit and the next vertex to settle in Dijkstra are both "smallest key first" problems, where a heap gives O(log n) insert and extract.

**Used for:**

- the **packet scheduler** of every router (key = packet priority: Critical 0, High 1, Normal 2, Low 3)
- **Dijkstra** (key = tentative distance)

Operations: `insert`, `extract_min`, `peek`, `heapify` (Floyd's bottom-up build), `remove(predicate)`, `is_empty`, `size`, `is_valid`.

### 4.4 Graph (adjacency list) — `graph.py`

An undirected weighted graph. Vertices are stored in a linked list; each `Vertex` owns an adjacency linked list of `AdjEntry(vertex, edge)` nodes. The entry holds a **direct reference** to the neighbouring vertex, so moving to a neighbour needs no lookup. Each link (`Connection`) is a single object referenced from both endpoints' adjacency lists, so changing its latency or status affects both directions.

**Why:** real networks are sparse (E ≪ V²). An adjacency list uses O(V + E) memory and lets BFS / Dijkstra visit only real neighbours.

Each connection has: source, target, latency (ms, the Dijkstra weight), bandwidth (Mbps), active/inactive status, and runtime counters.

Operations: `add_vertex`, `remove_vertex`, `add_edge`, `remove_edge`, `update_edge`, `get_edge`, `neighbors`, `is_connected`, `is_fully_connected`.

### 4.5 How FIFO buffering and priority scheduling interact

```
             arrival            refill (FIFO order)              transmit
link/source ────────► FIFO buffer ──────────────────► Priority  ──────────► next link
                      (Queue)      up to `window`      scheduler
                                   packets             (Binary heap)
```

1. **Admission (Queue).** An arriving packet is enqueued in the router's FIFO buffer if `buffer + scheduler < capacity`; otherwise it is **dropped** (drop-tail) and the drop is recorded.
2. **Refill (Queue → Heap).** Every tick the scheduler dequeues packets from the FIFO head, in arrival order, until it holds `scheduler window` packets (default 4).
3. **Schedule (Heap).** The scheduler extracts the minimum (highest-priority, earliest-arrival) packet and offers it to its outgoing link, up to the router's **processing rate** per tick.
4. **Blocked link.** If that link is still transmitting an earlier packet, the packet is set aside and re-inserted with its **original sequence number**, so it keeps its place, and the next candidate is tried.

So the **Queue decides who gets into the scheduling window (fairness, FIFO)** and the **Heap decides who leaves first (priority)**. With window = 1 the router behaves as pure FIFO; a larger window gives priority more influence. The window size is configurable in Settings.

## 5. Algorithms

### 5.1 Breadth-First Search — `bfs.py`

```
enqueue(start); mark start visited
while queue not empty and goal not found:
    current = dequeue()
    for each (neighbour, link) in current.adjacency:
        skip if link inactive or neighbour router offline
        if neighbour not visited:
            mark visited; parent[neighbour] = current; enqueue(neighbour)
            if neighbour == goal: stop
path = follow parent pointers from goal back to start, then reverse
```

BFS explores level by level, so it returns the route with the **fewest links (hops)**. It ignores latency, so **the BFS route is not necessarily the fastest route**. After every dequeue the implementation records the queue contents, visit order, discovered vertices and examined edges; the Routing page and the Lab replay these steps.

### 5.2 Dijkstra's shortest path — `dijkstra.py`

Edge weight = link latency. Uses the custom Priority Queue with **lazy deletion**:

```
dist[all] = ∞; dist[start] = 0; insert(start, 0)
while heap not empty:
    (u, d) = extract_min()
    if u already settled or d > dist[u]: continue      # stale entry
    settle u; if u == goal: stop
    for each active (v, link) of u, v online and not settled:
        if d + link.latency < dist[v]:
            dist[v] = d + latency; parent[v] = u; insert(v, dist[v])
path = follow parent pointers from goal, reverse
```

Instead of a decrease-key operation, a better distance inserts a new heap entry; outdated entries are skipped when extracted (shown as "stale" in the step player). Dijkstra returns the route with the **minimum total latency**, which may use more hops than BFS.

**Default network example (R1 → R4):**

| Algorithm | Route | Hops | Total latency |
|---|---|---|---|
| BFS | R1 → R2 → R3 → R4 | 3 | 26 ms |
| Dijkstra | R1 → R2 → R7 → R8 → R4 | 4 | 12 ms |

### 5.3 Heap operations

- **Insert:** append at the next free leaf, then **sift up** — swap with the parent while smaller.
- **Extract-min:** take the root, move the last leaf to the root, then **sift down** — swap with the smaller child while larger.
- **Heapify:** copy the items, then sift down every internal node from index ⌊n/2⌋−1 down to 0.
- **Remove (arbitrary):** replace it with the last leaf, then sift down and sift up.

### 5.4 Queue operations

`enqueue` links a new node after the tail; `dequeue` unlinks the head. Neither moves existing elements.

### 5.5 Linked list operations

`append` / `prepend` link a node at the tail / head. `remove(predicate)` walks from the head until a match, then re-links the neighbours (`prev.next = node.next`, `next.prev = node.prev`). `search` walks from the head. `traverse` visits head → tail (and `traverse_reverse` tail → head using `prev`).

## 6. Complexity Analysis

V = routers, E = links, deg(v) = neighbours of v, n = elements in the structure. Figures are for **this implementation**.

### 6.1 Linked List

| Operation | Time | Notes |
|---|---|---|
| append / prepend | O(1) | head & tail pointers |
| remove_first / remove_last | O(1) | |
| remove_node(node) | O(1) | node reference already known |
| remove(predicate), search | O(n) | linear walk from head |
| traverse, filter | O(n) | |
| size | O(1) | counter maintained on every change |
| clear | O(1) | drops head/tail references |
| Space | O(n) | one node (value + 2 pointers) per element |

### 6.2 Queue (linked-list based)

| Operation | Time |
|---|---|
| enqueue (insertion) | O(1) |
| dequeue (deletion) | O(1) |
| peek, size, is_empty, is_full | O(1) |
| clear | O(1) |
| Space | O(n) |

An array-based queue that deletes from index 0 would cost O(n) per dequeue because elements shift; the linked list avoids that.

### 6.3 Binary Heap / Priority Queue

| Operation | Time | Why |
|---|---|---|
| insert (heap insertion) | O(log n) | at most one swap per level of a tree of height ⌊log₂ n⌋ |
| extract_min (heap removal) | O(log n) | one sift-down from the root |
| peek | O(1) | the minimum is at index 0 |
| heapify | O(n) | most nodes are near the leaves and sift down only a few levels (Σ h·n/2^(h+1) = O(n)) |
| remove(predicate) | O(n) | linear search for the element + O(log n) repair |
| Space | O(n) | |

### 6.4 Graph (adjacency list)

| Operation | Time | Notes |
|---|---|---|
| add_vertex | O(V) | duplicate-ID check walks the vertex list |
| get_vertex(id) | O(V) | linear search of the vertex list |
| add_edge | O(V + deg) | find both endpoints, check for a duplicate |
| get_edge(a, b) | O(V + deg(a)) | |
| neighbors(v) | O(V + deg(v)) | find v, then walk its list |
| remove_edge | O(V + deg(a) + deg(b) + E) | unlink from both lists and from the edge list |
| remove_vertex | O(V + Σ deg(neighbour) + deg·E) | each incident edge is unlinked from the neighbour and the edge list |
| Space | O(V + E) | each undirected link appears in two adjacency lists but is one shared object |

The vertex lookup by ID is linear because vertices are kept in the custom linked list rather than a hash map; with the small networks used here (≈ 8–30 routers) this is negligible. A hash index would make lookup O(1).

### 6.5 Algorithms

| Algorithm | Time | Space |
|---|---|---|
| BFS (adjacency list + linked-list Queue) | O(V + E) | O(V) — queue, visited, parent |
| Dijkstra (adjacency list + binary heap, lazy deletion) | O((V + E) log V) | O(V + E) — heap may hold one entry per relaxation |
| Path reconstruction | O(V) | follows parent pointers |

BFS: each vertex is enqueued and dequeued once, each adjacency entry is scanned once → O(V + E). (Finding the start vertex by ID adds an O(V) term, which does not change the bound.)

Dijkstra: up to E successful relaxations each insert into a heap of at most O(E) entries, and every extract costs O(log E). Because E ≤ V², log E ≤ 2 log V, giving O((V + E) log V). With an unsorted array instead of a heap, each extract-min would be O(V), giving O(V²).

### 6.6 Per-tick simulation cost

| Step | Cost |
|---|---|
| Arrivals | O(F) for F packets in flight (linked-list walk, O(1) unlink) |
| Router processing | O(Σ (w log w)) — w ≤ scheduler window per router — plus O(V + deg) per transmission for the link lookup |
| Rerouting (only on failure) | one BFS or Dijkstra |
| Metrics | O(P) traversal of the packet history (P packets) |

## 7. Simulation Model

### 7.1 Clock and lifecycle

- The simulation advances in integer **ticks**; **1 tick = 1 simulated millisecond**.
- States: **Idle → Running ⇄ Paused → Completed**. *Reset* returns to Idle; *Step* advances exactly one tick while not running.
- Speed: the browser requests one tick every 250 ms ÷ speed (0.5× = 2, 1× = 4, 2× = 8, 5× = 20 ticks per second). The speed changes how fast simulated time passes, not the results.
- **Completed** is entered when automatic generation is off and every packet has been delivered or dropped.
- **Determinism:** the engine never reads the wall clock; automatic traffic uses a seeded random generator. The same topology, settings, seed and actions always give the same result (verified in the tests).

### 7.2 One tick

1. **Arrivals** — packets whose arrival time has come reach the next router: delivered if it is the destination, otherwise admitted to the FIFO buffer or **dropped if the buffer is full**.
2. **Automatic generation** — `rate` packets per tick (fractional rates accumulate) between random online routers, with the configured priority mix and payload sizes.
3. **Router processing** — every online router refills its scheduler and transmits (section 4.5).
4. **Metrics sample** for the charts.
5. **Completion check.**

### 7.3 Packet lifecycle and statuses

`Created → Queued (FIFO buffer) → Processing (scheduler window) → In Transit (on a link) → … → Delivered` — or `Dropped` at any point.

A packet is **Delivered only when it arrives at its destination router**. Packets move only along links of their computed route; the UI animates them along those exact links.

### 7.4 Link timing

Sending a packet over a link takes

- **serialization delay** = ⌈payload (KB) × 8 ÷ bandwidth (Mbps)⌉ ticks, minimum 1 — during this time the link's transmitter in that direction is busy (links are full-duplex), and
- **propagation delay** = the link latency (ms).

### 7.5 Routing

Routes are computed with the selected algorithm (Settings → Dijkstra or BFS) **when the packet is created** (source routing). Inactive links and offline routers are excluded. If, when the packet is about to leave a router, its next link has been deactivated/removed or the next router is offline, that router **recomputes** the route from itself (local repair, logged as `packet_rerouted`). If no route exists the packet is dropped with reason *No route to destination*.

### 7.6 Drop reasons

| Reason | When |
|---|---|
| Buffer full at Rx | a router's buffer (FIFO + scheduler) is at capacity when the packet arrives or is created |
| No route to destination | no path over active links and online routers |
| Router offline / Source router offline | the router holding the packet is taken offline, or the packet arrives at an offline router |
| Router removed / Next router was removed | the router was deleted |
| Link removed while in transit | the link the packet was travelling on was deleted |
| TTL exceeded | the packet traversed more links than *Max hops* |

### 7.7 Congestion

Router utilization = (packets in FIFO buffer + packets in scheduler) ÷ buffer capacity × 100. Levels (configurable in Settings):

| Utilization | Level |
|---|---|
| 0 – 30 % | Low |
| 31 – 60 % | Moderate |
| 61 – 85 % | High |
| 86 – 100 % | Critical |

Congestion is caused only by real simulated traffic: when packets arrive faster than a router can forward them (processing rate, busy links), its buffer fills, its level rises and arriving packets are dropped.

## 8. Performance Metrics

All metrics are computed from the packet-history linked list and router counters after every tick.

| Metric | Definition |
|---|---|
| Packet Delivery Ratio | delivered ÷ total generated × 100. **The denominator includes packets still in the network** (queued, processing, in transit), so the ratio rises as they arrive. A second figure, *completed-only*, uses delivered ÷ (delivered + dropped). |
| Packet Loss Ratio | dropped ÷ total generated × 100 (same denominator). |
| Average latency | mean of (delivery tick − creation tick) over delivered packets, in ms. Includes queueing, serialization and propagation. Average queueing delay is shown separately. |
| Average hop count | mean number of **links traversed** by delivered packets. R1 → R2 → R4 counts as 2 hops (routers on the path − 1). |
| Throughput | delivered packets ÷ elapsed ticks (packets per ms); also over the last 50 ticks. |
| Congestion | number of routers at each congestion level. |
| Router utilization | per-router buffer utilization (section 7.7). |

Every packet is counted in "total generated", including packets dropped at their source.

## 9. User Interface

| Page | Shows |
|---|---|
| Dashboard | overview counters, live topology with animated packets, packet generator, route preview (BFS vs Dijkstra), metrics and charts, router monitor, packet monitor, activity log |
| Network Topology | editor — add / move / connect / delete routers and links, edit latency, bandwidth, buffer capacity and processing rate, toggle links and routers, save / load / import / export / reset |
| Packet Monitor | packet history with search by ID (linked-list search, nodes visited shown), filters by status, priority and router, per-packet detail and event history |
| Router Monitor | each router's FIFO buffer slots, scheduler heap, congestion, counters and throughput |
| Routing Algorithms | side-by-side BFS / Dijkstra comparison on the topology and a step-by-step traversal player |
| Activity Logs | all events, filter by type and text, live updates |
| Data Structures Lab | interactive Queue, Binary Heap (tree + array, animated sift-up / sift-down), Linked List (animated search / remove / traverse) and Graph (adjacency lists + traversal player) |
| Settings | algorithm, scheduler window, TTL, congestion thresholds, automatic traffic, seed, priority mix, payload sizes |

Keyboard shortcuts: **Space** = start / pause / resume, **S** = step.

**Persistence:** *Save* writes `saved/network.json` (and keeps a copy in the browser's LocalStorage); *Load* restores it; *Export* / *Import* download and upload the same JSON. Only topology and settings are saved, never runtime state.

## 10. Default Demo Network

Eight routers (R1 Core Gateway … R8 Metro B) with these links:

| Link | Latency | Bandwidth | Status |
|---|---|---|---|
| R1–R2 | 4 ms | 100 | active |
| R2–R3 | 12 ms | 100 | active |
| R3–R4 | 10 ms | 100 | active |
| R1–R5 | 3 ms | 100 | active |
| R5–R6 | 5 ms | 50 | active |
| R6–R4 | 15 ms | 100 | active |
| R2–R7 | 3 ms | 50 | active |
| R7–R8 | 2 ms | 50 | active |
| R8–R4 | 3 ms | 100 | active |
| R3–R6 | 4 ms | 100 | active |
| R5–R7 | 6 ms | 50 | active |
| R6–R8 | 3 ms | 100 | active |
| R1–R8 | 2 ms | 200 | **inactive** (toggle to create a shortcut) |
| R3–R7 | 1 ms | 100 | **inactive** |

Buffer capacities range from 4 (R7, R8 — likely bottlenecks) to 8 (R1, R4). R1 and R4 process 2 packets per tick, the others 1.

**Suggested demonstration:**

1. Route Preview R1 → R4: BFS (3 hops, 26 ms) vs Dijkstra (4 hops, 12 ms).
2. Generate a Critical packet R1 → R4 and press **Step** repeatedly — watch it enter R1's buffer, move to the scheduler and travel link by link.
3. Activate the R1–R8 link and compare again: both algorithms now choose R1 → R8 → R4 (5 ms).
4. Turn on automatic traffic at 2 packets/tick and Start — R7 and R8 become congested and drops appear in the metrics.
5. Take R7 offline — packets are rerouted around it.
6. Open the Data Structures Lab and repeat the operations on each structure.

## 11. Testing

`pytest` suites in `tests/` (run `python -m pytest`):

| File | Covers |
|---|---|
| test_queue.py | enqueue, dequeue, peek, empty queue, FIFO order, size, clear, capacity |
| test_linked_list.py | append, prepend, search, remove (head/middle/tail), empty list, traversal, size, clear, prev links |
| test_priority_queue.py | insert, extract, peek, priority order, equal-priority order, empty heap, heap integrity over 400 random operations, heapify, remove |
| test_graph.py | add / remove vertex, add / remove connection, validation, inactive links, connectivity |
| test_algorithms.py | BFS reachable / unreachable / traversal order / path reconstruction; Dijkstra shortest latency / unreachable / inactive links / weight changes / reconstruction / lazy deletion; default network BFS ≠ Dijkstra |
| test_simulation.py | packet generation, delivery with exact timing, route following, buffer capacity, congestion drops, priority scheduling, FIFO tie-break, pause / resume / step / reset, completion, rerouting, offline routers, inactive links, determinism, metric consistency, bounded log |
| test_api.py | the JSON API used by the UI, topology editing, import / export, lab endpoints |

## 12. Limitations

- It does not simulate real network protocols (no IP, TCP/UDP, ARP or routing protocols such as OSPF/RIP); routes are computed centrally from full knowledge of the topology.
- It does not transmit actual network packets; packets are Python objects.
- Time is discrete (1 tick = 1 ms) and latency is a fixed number per link — no jitter, no random loss.
- Bandwidth and payload size are simplified: they only determine a whole-tick serialization delay per link direction.
- A destination router consumes delivered packets immediately (its buffer is not used for packets addressed to it).
- Packets already travelling on a link when it is deactivated finish that hop; the deactivation affects later hops and new packets.
- Routing decisions are simplified: source routing at creation with local recomputation on failure; no load-aware routing.
- Dropped packets are not retransmitted.
- Vertex lookup by ID is linear (linked list), which is fine for classroom-size networks but would not scale to thousands of routers.
- The simulation clock is driven by the open browser tab; with no page open, a running simulation does not advance.
- Network behaviour is illustrative and not intended to model a production network precisely.

## 13. Future Enhancements

- Additional routing algorithms (Bellman-Ford, A*, link-state / distance-vector protocol simulation).
- Load-aware and multipath routing strategies.
- Adaptive congestion control (e.g. RED / active queue management) and back-pressure.
- Packet retransmission and acknowledgement (reliable-transport simulation).
- Random link failures, jitter and loss models.
- Larger generated topologies (grid, random, scale-free) and a hash index for O(1) vertex lookup.
- More detailed bandwidth and per-link queue modelling.
- Exporting metrics as CSV and recording / replaying scenarios.

## 14. How to Run

```
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py                      # opens http://127.0.0.1:5000
python -m pytest                   # run the tests
```
