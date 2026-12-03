"""Tests for LazyHistorySession and ComparisonSession time-travel."""

from __future__ import annotations

from engine.session import ComparisonSession, LazyHistorySession
from engine.sorting import bubble_sort, quick_sort


def test_lazy_history_time_travel() -> None:
    data = [5, 1, 4, 2, 8]
    session = LazyHistorySession(bubble_sort(data))

    s0 = session.current()
    assert s0["step"] == 0
    assert s0["array"] == [5, 1, 4, 2, 8]

    s1 = session.step_forward()
    s2 = session.step_forward()
    assert s2["step"] > s1["step"]
    assert session.meta()["cursor"] == 2

    # Step backward in O(1) must return exact cached snapshot
    back = session.step_backward()
    assert back == s1
    assert session.meta()["cursor"] == 1

    # Seek forward lazily and then seek backward
    s5 = session.seek(5)
    assert session.meta()["cursor"] == 5
    assert s5["step"] >= 5

    assert session.reset() == s0
    assert session.meta()["cursor"] == 0

    end_state = session.run_to_end()
    assert end_state["array"] == [1, 2, 4, 5, 8]
    assert session.meta()["exhausted"] is True


def test_comparison_session_runs_both_on_cloned_arrays() -> None:
    data = [9, 3, 7, 1, 5, 2, 8, 4, 6]
    comp = ComparisonSession(bubble_sort(list(data)), quick_sort(list(data)))

    for _ in range(200):
        comp.step_forward()
        if comp.current()["both_exhausted"]:
            break

    final = comp.current()
    assert final["both_exhausted"] is True
    assert final["left"]["array"] == sorted(data)
    assert final["right"]["array"] == sorted(data)

    comp.reset()
    assert comp.current()["left"]["step"] == 0
    assert comp.current()["right"]["step"] == 0

