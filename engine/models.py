"""Structured state and metadata models for the Algorithm Visualizer engine."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class AlgorithmMeta:
    """Static complexity metadata and pseudocode for a built-in algorithm."""

    id: str
    name: str
    category: str  # "sorting" | "pathfinding"
    time_best: str
    time_avg: str
    time_worst: str
    space: str
    stable: bool | None
    description: str
    pseudocode: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SortStep:
    """Immutable snapshot yielded at each sorting visualization step."""

    step: int
    array: list[int]
    comparing: list[int] = field(default_factory=list)
    swapping: list[int] = field(default_factory=list)
    sorted_indices: list[int] = field(default_factory=list)
    pivot: int | None = None
    action: str = "Ready"
    comparisons: int = 0
    swaps: int = 0
    accesses: int = 0
    active_line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": "sorting",
            "step": self.step,
            "array": self.array,
            "comparing": self.comparing,
            "swapping": self.swapping,
            "sorted_indices": self.sorted_indices,
            "pivot": self.pivot,
            "action": self.action,
            "comparisons": self.comparisons,
            "swaps": self.swaps,
            "accesses": self.accesses,
            "active_line": self.active_line,
        }


@dataclass(slots=True)
class GridStep:
    """Immutable snapshot yielded at each pathfinding visualization step."""

    step: int
    current: list[int] | None = None
    open_set: list[list[int]] = field(default_factory=list)
    closed_set: list[list[int]] = field(default_factory=list)
    path: list[list[int]] = field(default_factory=list)
    action: str = "Ready"
    nodes_visited: int = 0
    frontier_size: int = 0
    path_length: int = 0
    found: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": "pathfinding",
            "step": self.step,
            "current": self.current,
            "open_set": self.open_set,
            "closed_set": self.closed_set,
            "path": self.path,
            "action": self.action,
            "nodes_visited": self.nodes_visited,
            "frontier_size": self.frontier_size,
            "path_length": self.path_length,
            "found": self.found,
        }

