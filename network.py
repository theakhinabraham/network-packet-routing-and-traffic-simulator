from packet_queue import Queue

ROUTERS = {
    "R1": (90, 270), "R2": (250, 115), "R3": (250, 425), "R4": (440, 270),
    "R5": (480, 75), "R6": (630, 440), "R7": (690, 195), "R8": (860, 305),
}

LINKS = [
    ("R1", "R2"), ("R1", "R3"), ("R2", "R4"), ("R2", "R5"), ("R3", "R4"),
    ("R3", "R6"), ("R4", "R6"), ("R4", "R7"), ("R5", "R7"), ("R6", "R8"),
    ("R7", "R8"),
]


def bfs(neighbours, source, destination):
    previous = {source: None}
    queue = Queue(len(neighbours))
    queue.enqueue(source)
    trace = []

    while not queue.is_empty():
        current = queue.dequeue()
        added = []
        if current != destination:
            for neighbour in neighbours[current]:
                if neighbour not in previous:
                    previous[neighbour] = current
                    queue.enqueue(neighbour)
                    added.append(neighbour)
        trace.append({"visit": current, "added": added,
                      "queue": queue.to_list()})
        if current == destination:
            break

    if destination not in previous:
        return None, trace

    route = []
    router = destination
    while router is not None:
        route.append(router)
        router = previous[router]
    route.reverse()
    return route, trace
