"""Tests for all generator-based sorting algorithms."""

from __future__ import annotations

import random

import pytest

from engine.sorting import SORTING_ALGORITHMS


@pytest.mark.parametrize("algo_id", list(SORTING_ALGORITHMS.keys()))
@pytest.mark.parametrize(
    "sample",
    [
        [],
        [42],
        [5, 4, 3, 2, 1],
        [3, 1, 2, 3, 1, 5, 2],
        random.Random(123).sample(range(1, 200), 25),
    ],
)
def test_sorting_generators_produce_sorted_output(algo_id: str, sample: list[int]) -> None:
    original = list(sample)
    gen = SORTING_ALGORITHMS[algo_id](sample)
    states = list(gen)

    assert len(states) >= 1
    assert sample == original, "Input list must not be mutated in place"
    assert states[-1]["array"] == sorted(original)
    assert states[-1]["action"] == "Sorted"
    assert states[-1]["sorted_indices"] == list(range(len(original)))
    if len(original) > 1 and original != sorted(original):
        assert states[-1]["comparisons"] > 0
        assert states[-1]["accesses"] > 0

