import pytest

from netsim.services import persistence
from netsim.services.lab import DataStructuresLab
from netsim.web.app import create_app


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def test_index_and_state(client):
    assert client.get("/").status_code == 200
    s = client.get("/api/state").get_json()
    assert s["state"] == "Idle" and len(s["routers"]) == 8 and len(s["links"]) == 14


def test_full_packet_lifecycle_over_api(client):
    r = client.post("/api/packets", json={"source": "R1", "destination": "R4", "priority": "Critical", "payload_kb": 4})
    assert r.status_code == 200
    pid = r.get_json()["created"][0]["id"]
    client.post("/api/sim/start")
    for _ in range(60):
        s = client.post("/api/sim/tick", json={"count": 1}).get_json()
        if s["state"] == "Completed":
            break
    assert s["metrics"]["delivered"] == 1
    detail = client.get(f"/api/packets/{pid}").get_json()
    assert detail["packet"]["status"] == "Delivered"
    assert detail["nodes_visited"] == 1
    assert any(ev["type"] == "packet_delivered" for ev in detail["history"])


def test_validation_errors_return_400(client):
    assert client.post("/api/packets", json={"source": "R1", "destination": "R1"}).status_code == 400
    assert client.post("/api/links", json={"source": "R1", "target": "R2"}).status_code == 400  # duplicate
    assert client.get("/api/packets/P999").status_code == 404


def test_topology_editing(client):
    s = client.post("/api/routers", json={"x": 500, "y": 300, "buffer_capacity": 3}).get_json()
    rid = s["router_id"]
    assert rid == "R9"
    s = client.post("/api/links", json={"source": "R9", "target": "R1", "latency": 7}).get_json()
    lid = s["link_id"]
    s = client.patch(f"/api/links/{lid}", json={"active": False, "latency": 3}).get_json()
    link = next(l for l in s["links"] if l["id"] == lid)
    assert link["active"] is False and link["latency"] == 3
    s = client.delete(f"/api/routers/{rid}").get_json()
    assert len(s["routers"]) == 8 and all(l["id"] != lid for l in s["links"])
    s = client.post("/api/topology/reset").get_json()
    assert len(s["links"]) == 14


def test_routing_compare(client):
    d = client.get("/api/routing/compare?source=R1&destination=R4").get_json()
    assert d["bfs"]["path"] == ["R1", "R2", "R3", "R4"]
    assert d["dijkstra"]["path"] == ["R1", "R2", "R7", "R8", "R4"]
    assert d["used"] == "dijkstra" and d["bfs"]["steps"] and d["dijkstra"]["steps"]


def test_logs_and_filters(client):
    client.post("/api/packets", json={"source": "R1", "destination": "R4", "count": 3})
    logs = client.get("/api/logs?type=packet_created").get_json()
    assert len(logs["events"]) == 3
    pk = client.get("/api/packets?priority=Normal").get_json()
    assert pk["matched"] == 3 and pk["packets"][0]["id"] == "P003"   # newest first


def test_export_import_roundtrip(client, tmp_path, monkeypatch):
    doc = client.get("/api/topology/export").get_json()
    doc["topology"]["routers"][0]["name"] = "Renamed"
    s = client.post("/api/topology/import", json=doc).get_json()
    assert s["routers"][0]["name"] == "Renamed"
    assert client.post("/api/topology/import", json={"bad": 1}).status_code == 400

    monkeypatch.setattr(persistence, "SAVE_FILE", tmp_path / "net.json")
    path = persistence.save({"routers": [{"id": "X"}, {"id": "Y"}], "links": [{"source": "X", "target": "Y"}]}, {})
    assert path == tmp_path / "net.json"
    loaded = persistence.load()
    assert loaded["topology"]["routers"][0]["id"] == "X"
    # the API save/load round trip uses the same (patched) file
    assert client.post("/api/topology/save").status_code == 200
    s = client.post("/api/topology/load").get_json()
    assert len(s["routers"]) == 8


def test_settings_patch(client):
    s = client.patch("/api/settings", json={"algorithm": "bfs", "speed": 2, "congestion_low": 20}).get_json()
    assert s["settings"]["algorithm"] == "bfs" and s["settings"]["speed"] == 2.0 and s["settings"]["congestion_low"] == 20


def test_lab_endpoints(client):
    for _ in range(3):
        r = client.post("/api/lab/queue", json={"op": "enqueue"}).get_json()
    assert r["state"]["size"] == 3
    assert client.post("/api/lab/queue", json={"op": "dequeue"}).get_json()["result"]["label"] == "P001"
    r = client.post("/api/lab/pq", json={"op": "heapify", "count": 7}).get_json()
    assert r["state"]["valid"] and r["state"]["size"] == 7 and r["frames"][0]["event"] == "array"
    r = client.post("/api/lab/ll", json={"op": "append", "label": "E1"}).get_json()
    r = client.post("/api/lab/ll", json={"op": "search", "label": "E1"}).get_json()
    assert r["found_index"] == 0
    assert client.get("/api/graph/adjacency").get_json()["vertices"][0]["id"] == "R1"
    assert "Problem Statement" in client.get("/api/docs").get_json()["html"]


def test_lab_heap_frames_show_sift_up():
    lab = DataStructuresLab()
    for prio in ["Low", "Normal", "High"]:
        lab.pq_op("insert", priority=prio)
    r = lab.pq_op("insert", priority="Critical")
    assert r["frames"][0]["event"] == "append"
    assert sum(1 for f in r["frames"] if f["event"] == "swap") == 2   # index 3 -> 1 -> 0
    assert r["state"]["heap"][0]["priority_name"] == "Critical"
    out = lab.pq_op("extract")
    assert out["result"]["priority_name"] == "Critical" and out["state"]["valid"]
