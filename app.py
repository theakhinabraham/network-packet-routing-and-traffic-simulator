"""Web page for the simulator. Run with: python app.py"""

from flask import Flask, redirect, render_template, request

from routing import bfs, dijkstra, path_latency
from simulator import BUFFER_CAPACITY, PRIORITIES, ROUTERS, Simulator

app = Flask(__name__)
simulator = Simulator()

# Where each router is drawn on the page (x, y)
POSITIONS = {
    "R1": (50, 160), "R2": (200, 50), "R3": (420, 50),
    "R4": (200, 270), "R5": (420, 270), "R6": (570, 160),
}


@app.get("/")
def home():
    # Compare both algorithms for the selected source and destination
    source = request.args.get("source", "R1")
    destination = request.args.get("destination", "R6")
    if source not in ROUTERS or destination not in ROUTERS:
        return "Unknown router", 400
    routes = []
    for name, find_route in (("BFS", bfs), ("Dijkstra", dijkstra)):
        path = find_route(simulator.graph, source, destination)
        latency = path_latency(simulator.graph, path) if path else 0
        routes.append((name, path, latency))

    return render_template(
        "index.html", sim=simulator, positions=POSITIONS, routes=routes,
        source=source, destination=destination,
        priorities=PRIORITIES, capacity=BUFFER_CAPACITY)


@app.post("/send")
def send():
    source = request.form["source"]
    destination = request.form["destination"]
    if source not in ROUTERS or destination not in ROUTERS:
        return "Unknown router", 400
    if source != destination:
        simulator.send_packet(source, destination,
                              int(request.form["priority"]),
                              request.form["algorithm"])
    return redirect(f"/?source={source}&destination={destination}")


@app.post("/random")
def send_random():
    simulator.send_random_packets(10, request.form["algorithm"])
    return redirect("/")


@app.post("/step")
def step():
    simulator.step()
    return redirect("/")


@app.post("/link")
def change_link():
    a, b = request.form["a"], request.form["b"]
    if a not in ROUTERS or b not in ROUTERS:
        return "Unknown router", 400
    if request.form["action"] == "remove":
        simulator.graph.remove_edge(a, b)
    elif a != b:
        latency = max(1, int(request.form["latency"]))
        simulator.graph.add_edge(a, b, latency)
    return redirect("/")


@app.post("/reset")
def reset():
    global simulator
    simulator = Simulator()
    return redirect("/")


if __name__ == "__main__":
    app.run(port=8000)
