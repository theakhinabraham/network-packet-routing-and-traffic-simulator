"""Web server for the simulator. Run with: python app.py"""

from flask import Flask, abort, jsonify, render_template, request

from network import ROUTERS
from simulator import Simulator

app = Flask(__name__)
simulator = Simulator()


def field_value(field):
    data = request.get_json(silent=True)
    return data.get(field) if isinstance(data, dict) else None


def router_name(field):
    name = field_value(field)
    if name not in ROUTERS:
        abort(400, f"Unknown router: {name}")
    return name


def number(field, low, high):
    value = field_value(field)
    if not isinstance(value, int) or not low <= value <= high:
        abort(400, f"{field} must be a whole number from {low} to {high}")
    return value


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/api/state")
def state():
    return jsonify(simulator.state())


@app.post("/api/step")
def step():
    simulator.step()
    return jsonify(simulator.state())


@app.post("/api/send")
def send():
    source, destination = router_name("source"), router_name("destination")
    if source == destination:
        abort(400, "Source and destination must be different")
    simulator.send(source, destination, number("count", 1, 10))
    return jsonify(simulator.state())


@app.post("/api/route")
def route():
    path, trace = simulator.find_route(router_name("source"),
                                       router_name("destination"))
    return jsonify({"path": path, "trace": trace})


@app.post("/api/link")
def link():
    a, b = router_name("a"), router_name("b")
    if (a, b) not in simulator.links and (b, a) not in simulator.links:
        abort(400, "There is no link between these routers")
    simulator.toggle_link(a, b)
    return jsonify(simulator.state())


@app.post("/api/settings")
def settings():
    simulator.traffic = number("traffic", 0, 6)
    simulator.rate = number("rate", 1, 3)
    capacity = number("capacity", 1, 10)
    if capacity != simulator.capacity:
        simulator.set_capacity(capacity)
    return jsonify(simulator.state())


@app.post("/api/reset")
def reset():
    global simulator
    settings = simulator.state()["settings"]
    simulator = Simulator(**settings)
    return jsonify(simulator.state())


if __name__ == "__main__":
    app.run(port=8000)
