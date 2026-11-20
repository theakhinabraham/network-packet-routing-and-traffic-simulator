from netsim.algorithms.bfs import bfs
from netsim.algorithms.dijkstra import dijkstra
from netsim.simulation.network import default_topology, NetworkManager

from .conftest import make_graph

# A - B - D   (2 hops, latency 10 + 10 = 20)
# A - C - E - D   (3 hops, latency 1 + 1 + 1 = 3)
EDGES = [("A", "B", 10), ("B", "D", 10), ("A", "C", 1), ("C", "E", 1), ("E", "D", 1)]


def graph():
    return make_graph(["A", "B", "C", "D", "E", "F"], EDGES)


# ------------------------------------------------------------------ BFS
def test_bfs_reachable_fewest_hops():
    r = bfs(graph(), "A", "D")
    assert r.found
    assert r.path == ["A", "B", "D"]
    assert r.hops == 2 and r.latency == 20


def test_bfs_unreachable():
    r = bfs(graph(), "A", "F")
    assert not r.found and r.path == []


def test_bfs_traversal_order_is_level_by_level():
    r = bfs(graph(), "A", None)
    assert r.visit_order == ["A", "B", "C", "D", "E"]
    assert r.steps[0].current == "A" and r.steps[0].queue == ["B", "C"]


def test_bfs_path_reconstruction_follows_edges():
    g = graph()
    r = bfs(g, "C", "B")
    assert r.path[0] == "C" and r.path[-1] == "B"
    for a, b in zip(r.path, r.path[1:]):
        assert g.get_edge(a, b) is not None


def test_bfs_skips_inactive_and_unusable_vertices():
    g = graph()
    g.update_edge("A", "B", active=False)
    assert bfs(g, "A", "D").path == ["A", "C", "E", "D"]
    r = bfs(g, "A", "D", vertex_ok=lambda v: v.id != "E")
    assert not r.found


# -------------------------------------------------------------- Dijkstra
def test_dijkstra_shortest_latency_route():
    r = dijkstra(graph(), "A", "D")
    assert r.found
    assert r.path == ["A", "C", "E", "D"]
    assert r.latency == 3 and r.hops == 3


def test_dijkstra_unreachable():
    r = dijkstra(graph(), "A", "F")
    assert not r.found and r.path == []


def test_dijkstra_respects_inactive_links():
    g = graph()
    g.update_edge("C", "E", active=False)
    r = dijkstra(g, "A", "D")
    assert r.path == ["A", "B", "D"] and r.latency == 20


def test_dijkstra_reacts_to_weight_changes():
    g = graph()
    g.update_edge("E", "D", latency=50)
    r = dijkstra(g, "A", "D")
    assert r.path == ["A", "B", "D"] and r.latency == 20


def test_dijkstra_path_reconstruction_cost_matches_edges():
    g = graph()
    r = dijkstra(g, "B", "E")
    total = sum(g.get_edge(a, b).latency for a, b in zip(r.path, r.path[1:]))
    assert total == r.latency


def test_dijkstra_records_lazy_deletion_steps():
    # B is first reached through A (5), then improved through C (1 + 1 = 2)
    g = make_graph(["A", "B", "C"], [("A", "B", 5), ("A", "C", 1), ("C", "B", 1)])
    r = dijkstra(g, "A", None)
    assert r.found
    assert any(s.stale for s in r.steps)          # the outdated (B, 5) entry is skipped
    assert r.steps[-1].distances["B"] == 2


def test_default_network_bfs_and_dijkstra_differ():
    net = NetworkManager()
    net.load_config(default_topology())
    b = bfs(net.graph, "R1", "R4")
    d = dijkstra(net.graph, "R1", "R4")
    assert b.path == ["R1", "R2", "R3", "R4"] and b.latency == 26
    assert d.path == ["R1", "R2", "R7", "R8", "R4"] and d.latency == 12
    assert d.latency < b.latency and d.hops > b.hops
