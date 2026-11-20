"""JSON API used by the browser UI. Every call runs under the engine lock."""

from __future__ import annotations

from functools import wraps
from pathlib import Path
from typing import Any, Callable

from flask import Blueprint, current_app, jsonify, request

from netsim.algorithms.routing import compare_routes
from netsim.models.packet import PRIORITY_NAMES
from netsim.services import persistence
from netsim.services.lab import DataStructuresLab
from netsim.simulation.engine import SimulationEngine
from netsim.simulation.network import default_topology
from netsim.utils.markdown import render as render_markdown

api = Blueprint("api", __name__, url_prefix="/api")

DOCS_FILE = Path(__file__).resolve().parents[2] / "docs" / "DOCUMENTATION.md"


def engine() -> SimulationEngine:
    return current_app.config["ENGINE"]


def lab() -> DataStructuresLab:
    return current_app.config["LAB"]


def body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def locked(fn: Callable) -> Callable:
    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any):
        with engine().lock:
            try:
                return fn(*args, **kwargs)
            except (ValueError, KeyError, TypeError) as exc:
                msg = exc.args[0] if exc.args else str(exc)
                if isinstance(exc, KeyError):
                    msg = f"Missing field: {msg}"
                return jsonify({"error": str(msg)}), 400
    return wrapper


def snap(**extra: Any):
    data = engine().snapshot()
    data.update(extra)
    return jsonify(data)


# ================================================================ simulation
@api.get("/state")
@locked
def state():
    return snap()


@api.post("/sim/<action>")
@locked
def sim_action(action: str):
    e = engine()
    if action == "start":
        e.start()
    elif action == "pause":
        e.pause()
    elif action == "resume":
        e.resume()
    elif action == "reset":
        e.reset()
    elif action == "step":
        e.manual_step()
    elif action == "tick":
        e.tick_if_running(int(body().get("count", 1)))
    else:
        return jsonify({"error": f"Unknown action {action}"}), 404
    return snap()


# =================================================================== packets
@api.post("/packets")
@locked
def create_packets():
    d = body()
    count = max(1, min(20, int(d.get("count", 1))))
    created = []
    for _ in range(count):
        p = engine().create_packet(d["source"], d["destination"], d.get("priority", "Normal"),
                                   float(d.get("payload_kb", 4)), origin="manual")
        created.append(p.to_dict())
    return snap(created=created)


@api.get("/packets")
@locked
def list_packets():
    e = engine()
    status = request.args.get("status", "")
    priority = request.args.get("priority", "")
    query = request.args.get("q", "").strip().upper()
    router = request.args.get("router", "")
    limit = max(1, min(500, int(request.args.get("limit", 100))))

    def keep(p) -> bool:
        if status and p.status != status:
            return False
        if priority and p.priority_name != priority:
            return False
        if router and router not in (p.source, p.destination, p.current):
            return False
        if query and query not in p.id:
            return False
        return True

    filtered = e.packets.filter(keep)                    # LinkedList.filter, O(n)
    newest = filtered.to_list_reverse(limit)
    return jsonify({"total": e.packets.size(), "matched": filtered.size(),
                    "packets": [p.to_dict() for p in newest]})


@api.get("/packets/<packet_id>")
@locked
def get_packet(packet_id: str):
    e = engine()
    pid = packet_id.strip().upper()
    value, index, visited = e.packets.search_with_index(lambda p: p.id == pid)
    if value is None:
        return jsonify({"error": f"Packet {pid} not found", "nodes_visited": visited}), 404
    history = e.events.filter(lambda ev: ev.packet_id == pid).to_list()
    return jsonify({"packet": value.to_dict(), "index": index, "nodes_visited": visited,
                    "history": [ev.to_dict() for ev in history]})


# ====================================================================== logs
@api.get("/logs")
@locked
def logs():
    e = engine()
    after = int(request.args.get("after", 0))
    kind = request.args.get("type", "")
    query = request.args.get("q", "").strip().lower()
    limit = max(1, min(1000, int(request.args.get("limit", 200))))

    out = []
    node = e.events.tail_node()                 # newest first, walk backwards via prev
    while node is not None and len(out) < limit:
        ev = node.value
        if ev.seq <= after:
            break
        if (not kind or ev.type == kind) and (not query or query in ev.message.lower()):
            out.append(ev.to_dict())
        node = node.prev
    return jsonify({"events": out, "size": e.events.size(), "last_seq": e.last_log_seq,
                    "limit": e.settings.log_limit})


@api.delete("/logs")
@locked
def clear_logs():
    engine().events.clear()
    return jsonify({"ok": True})


@api.get("/metrics/history")
@locked
def metrics_history():
    return jsonify({"samples": engine().samples.to_list()})


# ================================================================== topology
@api.post("/routers")
@locked
def add_router():
    d = body()
    allowed = {k: d[k] for k in ("router_id", "name", "x", "y", "buffer_capacity", "processing_rate") if k in d}
    if not allowed.get("router_id"):
        allowed.pop("router_id", None)
    r = engine().add_router(**allowed)
    return snap(router_id=r.id)


@api.patch("/routers/<router_id>")
@locked
def update_router(router_id: str):
    d = body()
    allowed = {k: d[k] for k in ("name", "x", "y", "buffer_capacity", "processing_rate", "online") if k in d}
    engine().update_router(router_id, **allowed)
    return snap()


@api.delete("/routers/<router_id>")
@locked
def delete_router(router_id: str):
    engine().remove_router(router_id)
    return snap()


@api.post("/links")
@locked
def add_link():
    d = body()
    link = engine().connect(d["source"], d["target"], latency=d.get("latency", 5),
                            bandwidth=d.get("bandwidth", 100), active=d.get("active", True))
    return snap(link_id=link.id)


@api.patch("/links/<link_id>")
@locked
def update_link(link_id: str):
    d = body()
    allowed = {k: d[k] for k in ("latency", "bandwidth", "active") if k in d}
    engine().update_link(link_id, **allowed)
    return snap()


@api.delete("/links/<link_id>")
@locked
def delete_link(link_id: str):
    engine().disconnect(link_id)
    return snap()


@api.post("/topology/reset")
@locked
def reset_topology():
    engine().load_topology(default_topology())
    return snap()


@api.get("/topology/export")
@locked
def export_topology():
    e = engine()
    return jsonify(persistence.build_document(e.network.to_config(), e.settings.to_dict()))


@api.post("/topology/import")
@locked
def import_topology():
    doc = persistence.validate_document(body())
    _apply_document(doc)
    return snap()


@api.post("/topology/save")
@locked
def save_topology():
    e = engine()
    path = persistence.save(e.network.to_config(), e.settings.to_dict())
    e.log("simulation", f"Network saved to {path.name}")
    return snap(saved=True)


@api.post("/topology/load")
@locked
def load_topology():
    doc = persistence.load()
    if doc is None:
        return jsonify({"error": "No saved network yet - use Save first"}), 404
    _apply_document(doc)
    return snap()


@api.get("/topology/saved")
def saved_status():
    return jsonify({"exists": persistence.saved_exists()})


def _apply_document(doc: dict) -> None:
    e = engine()
    if doc.get("settings"):
        e.update_settings(doc["settings"])
    e.load_topology(doc["topology"])


# ================================================================== settings
@api.get("/settings")
@locked
def get_settings():
    return jsonify(engine().settings.to_dict())


@api.patch("/settings")
@locked
def patch_settings():
    engine().update_settings(body())
    return snap()


# =================================================================== routing
@api.get("/routing/compare")
@locked
def routing_compare():
    e = engine()
    src = request.args.get("source", "")
    dst = request.args.get("destination", "")
    if not e.network.get_router(src) or not e.network.get_router(dst):
        return jsonify({"error": "Choose two existing routers"}), 400
    result = compare_routes(e.network.graph, src, dst, vertex_ok=e.router_usable)
    result["used"] = e.settings.algorithm
    result["source"], result["destination"] = src, dst
    return jsonify(result)


@api.get("/graph/adjacency")
@locked
def graph_adjacency():
    return jsonify({"vertices": DataStructuresLab.adjacency(engine().network.graph)})


# ======================================================================= lab
@api.get("/lab/state")
@locked
def lab_state():
    l = lab()
    return jsonify({"queue": l.queue_state(), "pq": l.pq_state(), "ll": l.ll_state(),
                    "priorities": PRIORITY_NAMES})


@api.post("/lab/queue")
@locked
def lab_queue():
    d = body()
    return jsonify(lab().queue_op(d.get("op", ""), d.get("label"), d.get("priority", "Normal"), d.get("capacity")))


@api.post("/lab/pq")
@locked
def lab_pq():
    d = body()
    return jsonify(lab().pq_op(d.get("op", ""), d.get("label"), d.get("priority", "Normal"), d.get("count", 7)))


@api.post("/lab/ll")
@locked
def lab_ll():
    d = body()
    return jsonify(lab().ll_op(d.get("op", ""), d.get("label"), engine=engine()))


# ====================================================================== docs
@api.get("/docs")
def docs():
    if not DOCS_FILE.exists():
        return jsonify({"html": "<p>Documentation file not found.</p>", "toc": []})
    html, toc = render_markdown(DOCS_FILE.read_text())
    return jsonify({"html": html, "toc": toc})
