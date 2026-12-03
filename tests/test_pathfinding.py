"""Tests for grid pathfinding generators and maze generation."""

from __future__ import annotations

import pytest

from engine.pathfinding import PATHFINDING_ALGORITHMS, generate_maze


@pytest.mark.parametrize("algo_id", list(PATHFINDING_ALGORITHMS.keys()))
def test_pathfinding_finds_valid_path(algo_id: str) -> None:
    walls = {(1, 1), (1, 2), (2, 2), (3, 2)}
    start = (0, 0)
    end = (4, 4)

    states = list(PATHFINDING_ALGORITHMS[algo_id](6, 6, walls, start, end))
    final = states[-1]

    assert final["found"] is True
    path = final["path"]
    assert path[0] == list(start)
    assert path[-1] == list(end)
    for r, c in path:
        assert (r, c) not in walls
    for (r1, c1), (r2, c2) in zip(path, path[1:]):
        assert abs(r1 - r2) + abs(c1 - c2) == 1


@pytest.mark.parametrize("algo_id", ["astar", "dijkstra", "bfs"])
def test_optimal_algorithms_find_shortest_path_length(algo_id: str) -> None:
    states = list(PATHFINDING_ALGORITHMS[algo_id](5, 5, set(), (0, 0), (4, 4)))
    assert states[-1]["found"] is True
    assert states[-1]["path_length"] == 8


@pytest.mark.parametrize("algo_id", list(PATHFINDING_ALGORITHMS.keys()))
def test_pathfinding_handles_blocked_target(algo_id: str) -> None:
    walls = {(0, 1), (1, 0), (1, 1)}
    states = list(PATHFINDING_ALGORITHMS[algo_id](4, 4, walls, (0, 0), (3, 3)))
    assert states[-1]["found"] is False
    assert states[-1]["path"] == []


def test_generate_maze_keeps_start_and_end_clear() -> None:
    start = (2, 2)
    end = (10, 12)
    walls = generate_maze(14, 16, start, end, density=0.35, seed=99)
    wall_set = {(r, c) for r, c in walls}
    assert start not in wall_set
    assert end not in wall_set

