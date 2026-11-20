import pytest

from netsim.models.router import Router

from .conftest import link, make_graph


def test_add_vertex_and_duplicates():
    g = make_graph(["A", "B"], [])
    assert g.vertex_count() == 2 and g.has_vertex("A")
    with pytest.raises(ValueError):
        g.add_vertex("A", Router(id="A", name="A", x=0, y=0))


def test_add_edge_is_undirected():
    g = make_graph(["A", "B", "C"], [("A", "B", 4), ("B", "C", 2)])
    assert g.edge_count() == 2
    assert g.neighbors("B") == ["A", "C"]
    assert g.get_edge("A", "B") is g.get_edge("B", "A")   # one shared edge object


def test_add_edge_validation():
    g = make_graph(["A", "B"], [("A", "B", 1)])
    with pytest.raises(ValueError):
        g.add_edge(link("A", "B", 1, lid="dup"))
    with pytest.raises(ValueError):
        g.add_edge(link("A", "A", 1, lid="self"))
    with pytest.raises(ValueError):
        g.add_edge(link("A", "Z", 1, lid="missing"))


def test_remove_edge():
    g = make_graph(["A", "B", "C"], [("A", "B", 1), ("B", "C", 1)])
    removed = g.remove_edge("A", "B")
    assert removed.id == "A-B"
    assert g.edge_count() == 1
    assert g.neighbors("A") == [] and g.neighbors("B") == ["C"]
    assert g.remove_edge("A", "B") is None


def test_remove_vertex_removes_incident_edges():
    g = make_graph(["A", "B", "C", "D"], [("A", "B", 1), ("B", "C", 1), ("B", "D", 1), ("C", "D", 1)])
    removed = g.remove_vertex("B")
    assert len(removed) == 3
    assert not g.has_vertex("B")
    assert g.edge_count() == 1
    assert g.neighbors("A") == [] and g.neighbors("C") == ["D"]


def test_update_edge_affects_both_directions():
    g = make_graph(["A", "B"], [("A", "B", 1)])
    g.update_edge("B", "A", latency=9, active=False)
    assert g.get_edge("A", "B").latency == 9
    assert g.neighbors("A", active_only=True) == []


def test_connectivity_and_inactive_links():
    g = make_graph(["A", "B", "C", "D"], [("A", "B", 1), ("B", "C", 1, False)])
    assert g.is_connected("A", "B")
    assert not g.is_connected("A", "C")                      # only path is inactive
    assert g.is_connected("A", "C", active_only=False)
    assert not g.is_connected("A", "D")
    assert not g.is_fully_connected()
    g.update_edge("B", "C", active=True)
    g.add_edge(link("C", "D", 1))
    assert g.is_fully_connected()
