import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from netsim.data_structures.graph import Graph  # noqa: E402
from netsim.models.connection import Connection  # noqa: E402
from netsim.models.router import Router  # noqa: E402
from netsim.simulation.engine import SimulationEngine  # noqa: E402


def link(a, b, latency=1, active=True, lid=None):
    return Connection(id=lid or f"{a}-{b}", source=a, target=b, latency=latency, active=active)


def make_graph(vertices, edges):
    """edges: (a, b, latency[, active])"""
    g = Graph()
    for v in vertices:
        g.add_vertex(v, Router(id=v, name=v, x=0, y=0))
    for e in edges:
        a, b, lat = e[0], e[1], e[2]
        active = e[3] if len(e) > 3 else True
        g.add_edge(link(a, b, lat, active))
    return g


@pytest.fixture
def engine():
    return SimulationEngine()


def line_topology(capacity=4, latency=2, n=3, rate=1):
    """R1 - R2 - ... - Rn in a line (deterministic, single route)."""
    return {
        "routers": [{"id": f"R{i}", "name": f"R{i}", "x": 100 * i, "y": 100,
                     "buffer_capacity": capacity, "processing_rate": rate} for i in range(1, n + 1)],
        "links": [{"source": f"R{i}", "target": f"R{i + 1}", "latency": latency, "bandwidth": 1000}
                  for i in range(1, n)],
    }
