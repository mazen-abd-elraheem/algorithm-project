"""Generator-based grid pathfinding algorithms and maze generator."""

from __future__ import annotations

import heapq
import random
from collections import deque
from collections.abc import Callable, Iterator
from typing import Any

from .models import AlgorithmMeta, GridStep

Coord = tuple[int, int]

_DIRS: tuple[Coord, ...] = ((-1, 0), (0, 1), (1, 0), (0, -1))


def _grid_snap(
    step: int,
    *,
    current: Coord | None = None,
    open_set: set[Coord] | list[Coord] | None = None,
    closed_set: set[Coord] | list[Coord] | None = None,
    path: list[Coord] | None = None,
    action: str = "Ready",
    found: bool = False,
) -> dict[str, Any]:
    open_coords = [[r, c] for r, c in (open_set or ())]
    closed_coords = [[r, c] for r, c in (closed_set or ())]
    path_coords = [[r, c] for r, c in (path or ())]
    return GridStep(
        step=step,
        current=[current[0], current[1]] if current else None,
        open_set=open_coords,
        closed_set=closed_coords,
        path=path_coords,
        action=action,
        nodes_visited=len(closed_coords),
        frontier_size=len(open_coords),
        path_length=max(0, len(path_coords) - 1) if path_coords else 0,
        found=found,
    ).to_dict()


def _reconstruct_path(came_from: dict[Coord, Coord], current: Coord) -> list[Coord]:
    path = [current]
    while current in came_from:
        current = came_from[current]
        path.append(current)
    path.reverse()
    return path


def _neighbors(r: int, c: int, rows: int, cols: int, walls: set[Coord]) -> list[Coord]:
    result: list[Coord] = []
    for dr, dc in _DIRS:
        nr, nc = r + dr, c + dc
        if 0 <= nr < rows and 0 <= nc < cols and (nr, nc) not in walls:
            result.append((nr, nc))
    return result


def _manhattan(a: Coord, b: Coord) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def astar(
    rows: int,
    cols: int,
    walls: set[Coord],
    start: Coord,
    end: Coord,
) -> Iterator[dict[str, Any]]:
    step = 0
    counter = 0
    g_score: dict[Coord, int] = {start: 0}
    came_from: dict[Coord, Coord] = {}
    heap: list[tuple[int, int, Coord]] = [(_manhattan(start, end), counter, start)]
    open_set: set[Coord] = {start}
    closed_set: set[Coord] = set()

    yield _grid_snap(step, open_set=open_set, action="Initialized A* Search")

    while heap:
        _, _, current = heapq.heappop(heap)
        if current in closed_set:
            continue
        open_set.discard(current)
        closed_set.add(current)
        step += 1

        if current == end:
            path = _reconstruct_path(came_from, current)
            yield _grid_snap(
                step,
                current=current,
                open_set=open_set,
                closed_set=closed_set,
                path=path,
                action=f"Path found! Length {len(path) - 1} steps",
                found=True,
            )
            return

        yield _grid_snap(
            step,
            current=current,
            open_set=open_set,
            closed_set=closed_set,
            action=f"Exploring ({current[0]}, {current[1]})",
        )

        for nb in _neighbors(current[0], current[1], rows, cols, walls):
            if nb in closed_set:
                continue
            tentative_g = g_score[current] + 1
            if tentative_g < g_score.get(nb, 10**9):
                came_from[nb] = current
                g_score[nb] = tentative_g
                f_score = tentative_g + _manhattan(nb, end)
                counter += 1
                heapq.heappush(heap, (f_score, counter, nb))
                open_set.add(nb)

    step += 1
    yield _grid_snap(
        step,
        open_set=open_set,
        closed_set=closed_set,
        action="No path exists between Start and Target",
        found=False,
    )


def dijkstra(
    rows: int,
    cols: int,
    walls: set[Coord],
    start: Coord,
    end: Coord,
) -> Iterator[dict[str, Any]]:
    step = 0
    counter = 0
    dist: dict[Coord, int] = {start: 0}
    came_from: dict[Coord, Coord] = {}
    heap: list[tuple[int, int, Coord]] = [(0, counter, start)]
    open_set: set[Coord] = {start}
    closed_set: set[Coord] = set()

    yield _grid_snap(step, open_set=open_set, action="Initialized Dijkstra's Algorithm")

    while heap:
        d, _, current = heapq.heappop(heap)
        if current in closed_set:
            continue
        open_set.discard(current)
        closed_set.add(current)
        step += 1

        if current == end:
            path = _reconstruct_path(came_from, current)
            yield _grid_snap(
                step,
                current=current,
                open_set=open_set,
                closed_set=closed_set,
                path=path,
                action=f"Shortest path found! Cost {len(path) - 1}",
                found=True,
            )
            return

        yield _grid_snap(
            step,
            current=current,
            open_set=open_set,
            closed_set=closed_set,
            action=f"Settled ({current[0]}, {current[1]}) at distance {d}",
        )

        for nb in _neighbors(current[0], current[1], rows, cols, walls):
            if nb in closed_set:
                continue
            nd = d + 1
            if nd < dist.get(nb, 10**9):
                dist[nb] = nd
                came_from[nb] = current
                counter += 1
                heapq.heappush(heap, (nd, counter, nb))
                open_set.add(nb)

    step += 1
    yield _grid_snap(
        step,
        open_set=open_set,
        closed_set=closed_set,
        action="No path exists between Start and Target",
        found=False,
    )


def bfs(
    rows: int,
    cols: int,
    walls: set[Coord],
    start: Coord,
    end: Coord,
) -> Iterator[dict[str, Any]]:
    step = 0
    queue: deque[Coord] = deque([start])
    seen: set[Coord] = {start}
    open_set: set[Coord] = {start}
    closed_set: set[Coord] = set()
    came_from: dict[Coord, Coord] = {}

    yield _grid_snap(step, open_set=open_set, action="Initialized Breadth-First Search")

    while queue:
        current = queue.popleft()
        open_set.discard(current)
        closed_set.add(current)
        step += 1

        if current == end:
            path = _reconstruct_path(came_from, current)
            yield _grid_snap(
                step,
                current=current,
                open_set=open_set,
                closed_set=closed_set,
                path=path,
                action=f"Shortest unweighted path found! Length {len(path) - 1}",
                found=True,
            )
            return

        yield _grid_snap(
            step,
            current=current,
            open_set=open_set,
            closed_set=closed_set,
            action=f"Visiting layer node ({current[0]}, {current[1]})",
        )

        for nb in _neighbors(current[0], current[1], rows, cols, walls):
            if nb not in seen:
                seen.add(nb)
                came_from[nb] = current
                queue.append(nb)
                open_set.add(nb)

    step += 1
    yield _grid_snap(
        step,
        open_set=open_set,
        closed_set=closed_set,
        action="No path exists between Start and Target",
        found=False,
    )


def dfs(
    rows: int,
    cols: int,
    walls: set[Coord],
    start: Coord,
    end: Coord,
) -> Iterator[dict[str, Any]]:
    step = 0
    stack: list[Coord] = [start]
    open_set: set[Coord] = {start}
    closed_set: set[Coord] = set()
    came_from: dict[Coord, Coord] = {}

    yield _grid_snap(step, open_set=open_set, action="Initialized Depth-First Search")

    while stack:
        current = stack.pop()
        if current in closed_set:
            continue
        open_set.discard(current)
        closed_set.add(current)
        step += 1

        if current == end:
            path = _reconstruct_path(came_from, current)
            yield _grid_snap(
                step,
                current=current,
                open_set=open_set,
                closed_set=closed_set,
                path=path,
                action=f"Target reached! Path length {len(path) - 1}",
                found=True,
            )
            return

        yield _grid_snap(
            step,
            current=current,
            open_set=open_set,
            closed_set=closed_set,
            action=f"Advancing deep to ({current[0]}, {current[1]})",
        )

        for nb in reversed(_neighbors(current[0], current[1], rows, cols, walls)):
            if nb not in closed_set:
                if nb not in came_from:
                    came_from[nb] = current
                stack.append(nb)
                open_set.add(nb)

    step += 1
    yield _grid_snap(
        step,
        open_set=open_set,
        closed_set=closed_set,
        action="No path exists between Start and Target",
        found=False,
    )


def generate_maze(
    rows: int,
    cols: int,
    start: Coord,
    end: Coord,
    density: float = 0.28,
    seed: int | None = None,
) -> list[list[int]]:
    """Generate a clean obstacle pattern while keeping start and end clear."""
    rng = random.Random(seed)
    walls: set[Coord] = set()

    for r in range(rows):
        for c in range(cols):
            if (r, c) in (start, end):
                continue
            if abs(r - start[0]) + abs(c - start[1]) <= 1:
                continue
            if abs(r - end[0]) + abs(c - end[1]) <= 1:
                continue
            if rng.random() < density:
                walls.add((r, c))

    return [[r, c] for r, c in sorted(walls)]


PATHFINDING_ALGORITHMS: dict[
    str, Callable[[int, int, set[Coord], Coord, Coord], Iterator[dict[str, Any]]]
] = {
    "astar": astar,
    "dijkstra": dijkstra,
    "bfs": bfs,
    "dfs": dfs,
}

PATHFINDING_METADATA: list[AlgorithmMeta] = [
    AlgorithmMeta(
        id="astar",
        name="A* Search",
        category="pathfinding",
        time_best="O(E)",
        time_avg="O(E log V)",
        time_worst="O(V log V)",
        space="O(V)",
        stable=None,
        description="Informed best-first search using f(n) = g(n) + h(n) with Manhattan distance heuristic.",
        pseudocode=[
            "open.push(start, f=h(start))",
            "while open:",
            "  curr = pop_lowest_f(open)",
            "  if curr == end: return path",
            "  relax neighbors with g + h",
        ],
    ),
    AlgorithmMeta(
        id="dijkstra",
        name="Dijkstra's Algorithm",
        category="pathfinding",
        time_best="O(E log V)",
        time_avg="O(E log V)",
        time_worst="O(E log V)",
        space="O(V)",
        stable=None,
        description="Uniform-cost search guaranteeing the shortest path by expanding minimum distance nodes first.",
        pseudocode=[
            "dist[start] = 0",
            "while pq:",
            "  curr = pop_min_dist(pq)",
            "  if curr == end: return path",
            "  relax neighbor distances",
        ],
    ),
    AlgorithmMeta(
        id="bfs",
        name="Breadth-First Search",
        category="pathfinding",
        time_best="O(V + E)",
        time_avg="O(V + E)",
        time_worst="O(V + E)",
        space="O(V)",
        stable=None,
        description="Explores the grid in concentric waves using a FIFO queue; optimal for unweighted grids.",
        pseudocode=[
            "queue.append(start)",
            "while queue:",
            "  curr = queue.popleft()",
            "  if curr == end: return path",
            "  enqueue unvisited neighbors",
        ],
    ),
    AlgorithmMeta(
        id="dfs",
        name="Depth-First Search",
        category="pathfinding",
        time_best="O(V + E)",
        time_avg="O(V + E)",
        time_worst="O(V + E)",
        space="O(V)",
        stable=None,
        description="Plunges down one branch until a dead end or target is reached before backtracking.",
        pseudocode=[
            "stack.append(start)",
            "while stack:",
            "  curr = stack.pop()",
            "  if curr == end: return path",
            "  push unvisited neighbors",
        ],
    ),
]

