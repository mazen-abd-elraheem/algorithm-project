"""Lazy history session wrappers enabling O(1) time-travel over Python generators."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any


class LazyHistorySession:
    """Consumes a Python generator lazily and caches visited snapshots in memory."""

    def __init__(self, generator: Iterator[dict[str, Any]]) -> None:
        self._generator = generator
        self.history: list[dict[str, Any]] = []
        self.cursor: int = 0
        self.exhausted: bool = False
        self._pull_next()

    def _pull_next(self) -> bool:
        if self.exhausted:
            return False
        try:
            state = next(self._generator)
            self.history.append(state)
            return True
        except StopIteration:
            self.exhausted = True
            return False

    def current(self) -> dict[str, Any]:
        if not self.history:
            return {"step": 0, "action": "Empty", "array": []}
        return self.history[self.cursor]

    def step_forward(self) -> dict[str, Any]:
        if self.cursor + 1 < len(self.history):
            self.cursor += 1
        elif self._pull_next():
            self.cursor = len(self.history) - 1
        return self.current()

    def step_backward(self) -> dict[str, Any]:
        if self.cursor > 0:
            self.cursor -= 1
        return self.current()

    def seek(self, index: int) -> dict[str, Any]:
        target = max(0, index)
        while target >= len(self.history) and not self.exhausted:
            if not self._pull_next():
                break
        if self.history:
            self.cursor = min(target, len(self.history) - 1)
        return self.current()

    def run_to_end(self, max_extra_steps: int = 50_000) -> dict[str, Any]:
        pulled = 0
        while not self.exhausted and pulled < max_extra_steps:
            if not self._pull_next():
                break
            pulled += 1
        if self.history:
            self.cursor = len(self.history) - 1
        return self.current()

    def reset(self) -> dict[str, Any]:
        self.cursor = 0
        return self.current()

    def meta(self) -> dict[str, Any]:
        return {
            "cursor": self.cursor,
            "cached_total": len(self.history),
            "exhausted": self.exhausted,
        }


class ComparisonSession:
    """Synchronizes two LazyHistorySession instances on cloned input arrays."""

    def __init__(
        self,
        left_generator: Iterator[dict[str, Any]],
        right_generator: Iterator[dict[str, Any]],
    ) -> None:
        self.left = LazyHistorySession(left_generator)
        self.right = LazyHistorySession(right_generator)

    def current(self) -> dict[str, Any]:
        return {
            "kind": "comparison",
            "left": self.left.current(),
            "right": self.right.current(),
            "left_meta": self.left.meta(),
            "right_meta": self.right.meta(),
            "both_exhausted": (
                self.left.exhausted
                and self.right.exhausted
                and self.left.cursor == len(self.left.history) - 1
                and self.right.cursor == len(self.right.history) - 1
            ),
        }

    def step_forward(self) -> dict[str, Any]:
        self.left.step_forward()
        self.right.step_forward()
        return self.current()

    def step_backward(self) -> dict[str, Any]:
        target = max(0, max(self.left.cursor, self.right.cursor) - 1)
        self.left.seek(min(target, len(self.left.history) - 1))
        self.right.seek(min(target, len(self.right.history) - 1))
        return self.current()

    def seek(self, index: int) -> dict[str, Any]:
        self.left.seek(index)
        self.right.seek(index)
        return self.current()

    def reset(self) -> dict[str, Any]:
        self.left.reset()
        self.right.reset()
        return self.current()

    def meta(self) -> dict[str, Any]:
        return {
            "cursor": max(self.left.cursor, self.right.cursor),
            "cached_total": max(len(self.left.history), len(self.right.history)),
            "exhausted": self.left.exhausted and self.right.exhausted,
            "left": self.left.meta(),
            "right": self.right.meta(),
        }

