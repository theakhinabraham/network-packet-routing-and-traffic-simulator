import pytest

from netsim.models.packet import PacketStatus
from netsim.models.simulation_state import Settings, SimState
from netsim.simulation.engine import SimulationEngine

from .conftest import line_topology


def run_until_done(e, limit=500):
    e.start()
    for _ in range(limit):
        if e.state != SimState.RUNNING:
            break
        e.tick_if_running()
    return e


# ------------------------------------------------------------ generation
def test_packet_generation_enters_source_buffer():
    e = SimulationEngine(line_topology())
    p = e.create_packet("R1", "R3", "High", 4)
    assert p.id == "P001"
    assert p.status == PacketStatus.QUEUED
    assert p.route == ["R1", "R2", "R3"]
    assert p.priority_name == "High"
    assert e.network.get_router("R1").buffer.size() == 1
    assert e.packets.size() == 1


def test_invalid_packet_requests():
    e = SimulationEngine(line_topology())
    with pytest.raises(ValueError):
        e.create_packet("R1", "R1")
    with pytest.raises(ValueError):
        e.create_packet("R1", "R9")


# --------------------------------------------------------------- delivery
def test_packet_delivery_with_exact_timing():
    e = SimulationEngine(line_topology(latency=2))
    p = e.create_packet("R1", "R3", "Normal", 4)
    run_until_done(e)
    assert e.state == SimState.COMPLETED
    assert p.status == PacketStatus.DELIVERED
    assert p.current == "R3"
    assert p.hops == 2
    # each hop = 1 tick serialization + 2 ms propagation; sent at t=1 and t=4
    assert p.delivered_tick == 7 and p.total_latency == 7


def test_packet_follows_its_route_hop_by_hop():
    e = SimulationEngine()
    p = e.create_packet("R1", "R4", "Normal", 1)
    visited = []
    e.start()
    for _ in range(100):
        e.tick_if_running()
        if p.link_from and (not visited or visited[-1] != (p.link_from, p.link_to)):
            visited.append((p.link_from, p.link_to))
        if p.is_final:
            break
    assert p.status == PacketStatus.DELIVERED
    assert visited == list(zip(p.route, p.route[1:]))
    assert p.route == ["R1", "R2", "R7", "R8", "R4"]


# -------------------------------------------------------- buffer capacity
def test_full_source_buffer_drops_packet():
    e = SimulationEngine(line_topology(capacity=2))
    a = e.create_packet("R1", "R3")
    b = e.create_packet("R1", "R3")
    c = e.create_packet("R1", "R3")
    assert a.status == b.status == PacketStatus.QUEUED
    assert c.status == PacketStatus.DROPPED
    assert c.drop_reason.startswith("Buffer full at R1")
    assert e.network.get_router("R1").dropped == 1
    m = e.snapshot()["metrics"]
    assert m["dropped"] == 1 and m["loss_ratio"] == pytest.approx(33.33, abs=0.01)


def test_congestion_at_bottleneck_router_drops_packets():
    topo = {
        "routers": [
            {"id": "A", "name": "A", "x": 0, "y": 0, "buffer_capacity": 20, "processing_rate": 4},
            {"id": "C", "name": "C", "x": 0, "y": 0, "buffer_capacity": 20, "processing_rate": 4},
            {"id": "B", "name": "B", "x": 0, "y": 0, "buffer_capacity": 2, "processing_rate": 1},
            {"id": "D", "name": "D", "x": 0, "y": 0, "buffer_capacity": 20, "processing_rate": 1},
        ],
        "links": [
            {"source": "A", "target": "B", "latency": 1, "bandwidth": 1000},
            {"source": "C", "target": "B", "latency": 1, "bandwidth": 1000},
            {"source": "B", "target": "D", "latency": 1, "bandwidth": 8},   # 4 KB -> 4 ticks serialization
        ],
    }
    e = SimulationEngine(topo)
    for _ in range(6):
        e.create_packet("A", "D", payload_kb=4)
        e.create_packet("C", "D", payload_kb=4)
    run_until_done(e)
    m = e.snapshot()["metrics"]
    assert m["dropped"] > 0
    assert m["delivered"] + m["dropped"] == 12
    assert m["drop_reasons"].get("Buffer full") == m["dropped"]
    assert e.network.get_router("B").dropped == m["dropped"]
    assert e.network.get_router("B").peak_occupancy == 2


# ---------------------------------------------------- priority scheduling
def test_priority_scheduling_order_at_router():
    e = SimulationEngine(line_topology(capacity=8))
    low = e.create_packet("R1", "R3", "Low")
    normal = e.create_packet("R1", "R3", "Normal")
    critical = e.create_packet("R1", "R3", "Critical")
    e.manual_step()
    e.manual_step()
    e.manual_step()
    assert (critical.depart_tick or 0) <= 1 and critical.status != PacketStatus.QUEUED
    order = [ev.packet_id for ev in e.events if ev.type == "packet_transmitted" and ev.router_id == "R1"]
    assert order == [critical.id, normal.id, low.id]


def test_equal_priority_is_fifo():
    e = SimulationEngine(line_topology(capacity=8))
    ids = [e.create_packet("R1", "R3", "High").id for _ in range(4)]
    for _ in range(5):
        e.manual_step()
    order = [ev.packet_id for ev in e.events if ev.type == "packet_transmitted" and ev.router_id == "R1"]
    assert order == ids


def test_scheduler_window_limits_priority_reordering():
    # window 1: the scheduler only sees the FIFO head, so order stays FIFO
    e = SimulationEngine(line_topology(capacity=8), Settings(scheduler_window=1))
    low = e.create_packet("R1", "R3", "Low")
    crit = e.create_packet("R1", "R3", "Critical")
    for _ in range(3):
        e.manual_step()
    order = [ev.packet_id for ev in e.events if ev.type == "packet_transmitted" and ev.router_id == "R1"]
    assert order == [low.id, crit.id]


# --------------------------------------------------------- state machine
def test_pause_and_resume():
    e = SimulationEngine(line_topology())
    e.create_packet("R1", "R3")
    e.start()
    assert e.state == SimState.RUNNING
    e.tick_if_running()
    assert e.tick == 1
    e.pause()
    assert e.state == SimState.PAUSED
    e.tick_if_running()
    assert e.tick == 1                        # paused: clock does not advance
    e.manual_step()
    assert e.tick == 2                        # Step works while paused
    e.resume()
    assert e.state == SimState.RUNNING
    e.tick_if_running()
    assert e.tick == 3
    e.manual_step()
    assert e.tick == 3                        # Step is ignored while running


def test_reset_clears_runtime_but_keeps_topology():
    e = SimulationEngine()
    e.create_packet("R1", "R4")
    e.create_packet("R5", "R3")
    run_until_done(e, 5)
    e.reset()
    assert e.state == SimState.IDLE and e.tick == 0
    assert e.packets.size() == 0 and e.in_flight.size() == 0
    assert e.generated == e.delivered == e.dropped == 0
    assert all(r.occupancy() == 0 and r.received == 0 for r in e.network.routers())
    assert e.network.router_count() == 8 and e.network.link_count() == 14
    assert e.create_packet("R1", "R2").id == "P001"


def test_completed_state_when_all_packets_final():
    e = SimulationEngine(line_topology())
    e.create_packet("R1", "R3")
    run_until_done(e)
    assert e.state == SimState.COMPLETED
    e.start()
    assert e.state == SimState.RUNNING


# ------------------------------------------------------ failures & routing
def test_no_route_drops_packet():
    e = SimulationEngine(line_topology())
    e.update_link(e.network.graph.get_edge("R2", "R3").id, active=False)
    p = e.create_packet("R1", "R3")
    assert p.status == PacketStatus.DROPPED and p.drop_reason == "No route to destination"


def test_reroute_when_router_goes_offline():
    e = SimulationEngine()
    p = e.create_packet("R1", "R4", "Normal", 1)
    assert p.route == ["R1", "R2", "R7", "R8", "R4"]
    e.update_router("R7", online=False)
    run_until_done(e)
    assert p.status == PacketStatus.DELIVERED
    assert p.reroutes == 1
    assert "R7" not in p.route


def test_offline_router_drops_buffered_packets():
    e = SimulationEngine(line_topology())
    p = e.create_packet("R1", "R3")
    e.update_router("R1", online=False)
    assert p.status == PacketStatus.DROPPED and p.drop_reason == "Router offline"
    assert e.network.get_router("R1").occupancy() == 0


def test_inactive_link_is_never_used():
    e = SimulationEngine()
    l18 = e.network.graph.get_edge("R1", "R8")
    assert not l18.active
    for _ in range(5):
        e.create_packet("R1", "R8", payload_kb=1)
    run_until_done(e)
    assert l18.packets_carried == 0
    e.reset()
    e.update_link(l18.id, active=True)
    p = e.create_packet("R1", "R8", payload_kb=1)
    assert p.route == ["R1", "R8"]


def test_bfs_algorithm_setting_changes_routes():
    e = SimulationEngine()
    e.update_settings({"algorithm": "bfs"})
    p = e.create_packet("R1", "R4")
    assert p.route == ["R1", "R2", "R3", "R4"] and p.algorithm == "bfs"


def test_removing_router_drops_its_packets_and_links():
    e = SimulationEngine()
    p = e.create_packet("R7", "R1")
    e.remove_router("R7")
    assert p.status == PacketStatus.DROPPED
    assert not e.network.graph.has_vertex("R7")
    assert all("R7" not in (l.source, l.target) for l in e.network.links())


# ------------------------------------------------- automatic generation
def test_automatic_generation_rate_and_determinism():
    def run(seed):
        e = SimulationEngine(settings=Settings(auto_generate=True, generation_rate=0.5, seed=seed))
        e.start()
        for _ in range(100):
            e.tick_if_running()
        return e, [(p.id, p.source, p.destination, p.priority, p.payload_kb, p.status) for p in e.packets]

    e1, a = run(7)
    _, b = run(7)
    _, c = run(8)
    assert e1.generated == 50                 # 0.5 packets per tick for 100 ticks
    assert a == b                             # same seed -> identical simulation
    assert a != c


def test_metrics_are_consistent_with_records():
    e = SimulationEngine(settings=Settings(auto_generate=True, generation_rate=1.5, seed=3))
    e.start()
    for _ in range(150):
        e.tick_if_running()
    m = e.snapshot()["metrics"]
    assert m["generated"] == e.packets.size() == e.generated
    assert m["delivered"] + m["dropped"] + m["in_transit"] + m["queued"] == m["generated"]
    delivered = [p for p in e.packets if p.status == PacketStatus.DELIVERED]
    assert m["avg_hops"] == pytest.approx(sum(p.hops for p in delivered) / len(delivered), abs=0.01)
    assert m["delivery_ratio"] == pytest.approx(len(delivered) / m["generated"] * 100, abs=0.01)
    assert m["throughput"] == pytest.approx(len(delivered) / e.tick, abs=1e-3)
    queued_now = sum(r.occupancy() for r in e.network.routers())
    assert queued_now == m["queued"]


def test_log_is_bounded_linked_list():
    e = SimulationEngine(settings=Settings(auto_generate=True, generation_rate=3, log_limit=200))
    e.start()
    for _ in range(60):
        e.tick_if_running()
    assert e.events.size() == 200
    assert e.events.last().seq == e.last_log_seq
