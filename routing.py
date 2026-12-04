"""Routing algorithms. Both return a list of routers, or None if no route."""

from data_structures import PriorityQueue, Queue


def bfs(graph, source, destination):
    """Find the route with the fewest hops."""
    previous = {source: None}  # also records which routers were visited
    queue = Queue()
    queue.enqueue(source)

    while not queue.is_empty():
        current = queue.dequeue()
        if current == destination:
            return build_path(previous, destination)
        for neighbour in graph.adjacent[current]:
            if neighbour not in previous:
                previous[neighbour] = current
                queue.enqueue(neighbour)
    return None


def dijkstra(graph, source, destination):
    """Find the route with the lowest total latency."""
    distance = {source: 0}
    previous = {source: None}
    visited = set()
    queue = PriorityQueue()
    queue.insert(0, source)

    while not queue.is_empty():
        _, current = queue.remove_min()
        if current == destination:
            return build_path(previous, destination)
        if current in visited:
            continue
        visited.add(current)
        for neighbour, latency in graph.adjacent[current].items():
            new_distance = distance[current] + latency
            if neighbour not in distance or new_distance < distance[neighbour]:
                distance[neighbour] = new_distance
                previous[neighbour] = current
                queue.insert(new_distance, neighbour)
    return None


def build_path(previous, destination):
    """Walk backwards from the destination to the source, then reverse."""
    path = []
    current = destination
    while current is not None:
        path.append(current)
        current = previous[current]
    path.reverse()
    return path


def path_latency(graph, path):
    return sum(graph.adjacent[a][b] for a, b in zip(path, path[1:]))
