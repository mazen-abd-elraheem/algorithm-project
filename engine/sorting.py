"""Generator-based sorting algorithms emitting step-by-step visualization snapshots."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

from .models import AlgorithmMeta, SortStep


def _snap(
    step: int,
    arr: list[int],
    *,
    comparing: list[int] | None = None,
    swapping: list[int] | None = None,
    sorted_indices: set[int] | list[int] | None = None,
    pivot: int | None = None,
    action: str = "Idle",
    comparisons: int = 0,
    swaps: int = 0,
    accesses: int = 0,
    active_line: int | None = None,
) -> dict[str, Any]:
    return SortStep(
        step=step,
        array=list(arr),
        comparing=list(comparing) if comparing else [],
        swapping=list(swapping) if swapping else [],
        sorted_indices=sorted(sorted_indices) if sorted_indices else [],
        pivot=pivot,
        action=action,
        comparisons=comparisons,
        swaps=swaps,
        accesses=accesses,
        active_line=active_line,
    ).to_dict()


def bubble_sort(data: list[int]) -> Iterator[dict[str, Any]]:
    arr = list(data)
    n = len(arr)
    step = 0
    comparisons = 0
    swaps = 0
    accesses = 0
    sorted_set: set[int] = set()

    yield _snap(step, arr, action="Initialized Bubble Sort", active_line=0)

    for i in range(n):
        swapped = False
        for j in range(0, n - i - 1):
            comparisons += 1
            accesses += 2
            step += 1
            yield _snap(
                step,
                arr,
                comparing=[j, j + 1],
                sorted_indices=sorted_set,
                action=f"Comparing index {j} ({arr[j]}) and {j + 1} ({arr[j + 1]})",
                comparisons=comparisons,
                swaps=swaps,
                accesses=accesses,
                active_line=2,
            )
            if arr[j] > arr[j + 1]:
                arr[j], arr[j + 1] = arr[j + 1], arr[j]
                swaps += 1
                accesses += 4
                swapped = True
                step += 1
                yield _snap(
                    step,
                    arr,
                    swapping=[j, j + 1],
                    sorted_indices=sorted_set,
                    action=f"Swapping index {j} and {j + 1}",
                    comparisons=comparisons,
                    swaps=swaps,
                    accesses=accesses,
                    active_line=3,
                )
        sorted_set.add(n - i - 1)
        if not swapped:
            for k in range(n - i - 1):
                sorted_set.add(k)
            break

    step += 1
    yield _snap(
        step,
        arr,
        sorted_indices=list(range(n)),
        action="Sorted",
        comparisons=comparisons,
        swaps=swaps,
        accesses=accesses,
        active_line=5,
    )


def selection_sort(data: list[int]) -> Iterator[dict[str, Any]]:
    arr = list(data)
    n = len(arr)
    step = 0
    comparisons = 0
    swaps = 0
    accesses = 0
    sorted_set: set[int] = set()

    yield _snap(step, arr, action="Initialized Selection Sort", active_line=0)

    for i in range(n):
        min_idx = i
        for j in range(i + 1, n):
            comparisons += 1
            accesses += 2
            step += 1
            yield _snap(
                step,
                arr,
                comparing=[min_idx, j],
                sorted_indices=sorted_set,
                pivot=min_idx,
                action=f"Scanning min ({arr[min_idx]}) vs index {j} ({arr[j]})",
                comparisons=comparisons,
                swaps=swaps,
                accesses=accesses,
                active_line=2,
            )
            if arr[j] < arr[min_idx]:
                min_idx = j
        if min_idx != i:
            arr[i], arr[min_idx] = arr[min_idx], arr[i]
            swaps += 1
            accesses += 4
            step += 1
            yield _snap(
                step,
                arr,
                swapping=[i, min_idx],
                sorted_indices=sorted_set,
                action=f"Placing minimum {arr[i]} at index {i}",
                comparisons=comparisons,
                swaps=swaps,
                accesses=accesses,
                active_line=4,
            )
        sorted_set.add(i)

    step += 1
    yield _snap(
        step,
        arr,
        sorted_indices=list(range(n)),
        action="Sorted",
        comparisons=comparisons,
        swaps=swaps,
        accesses=accesses,
        active_line=5,
    )


def insertion_sort(data: list[int]) -> Iterator[dict[str, Any]]:
    arr = list(data)
    n = len(arr)
    step = 0
    comparisons = 0
    swaps = 0
    accesses = 0

    yield _snap(step, arr, sorted_indices=[0] if n else [], action="Initialized Insertion Sort", active_line=0)

    for i in range(1, n):
        key = arr[i]
        accesses += 1
        j = i - 1
        while j >= 0:
            comparisons += 1
            accesses += 1
            step += 1
            yield _snap(
                step,
                arr,
                comparing=[j, j + 1],
                sorted_indices=list(range(i)),
                pivot=j + 1,
                action=f"Comparing key {key} with index {j} ({arr[j]})",
                comparisons=comparisons,
                swaps=swaps,
                accesses=accesses,
                active_line=2,
            )
            if arr[j] > key:
                arr[j + 1] = arr[j]
                swaps += 1
                accesses += 2
                step += 1
                yield _snap(
                    step,
                    arr,
                    swapping=[j, j + 1],
                    sorted_indices=list(range(i)),
                    action=f"Shifting {arr[j]} right to index {j + 1}",
                    comparisons=comparisons,
                    swaps=swaps,
                    accesses=accesses,
                    active_line=3,
                )
                j -= 1
            else:
                break
        arr[j + 1] = key
        accesses += 1
        step += 1
        yield _snap(
            step,
            arr,
            swapping=[j + 1],
            sorted_indices=list(range(i + 1)),
            action=f"Inserted {key} at index {j + 1}",
            comparisons=comparisons,
            swaps=swaps,
            accesses=accesses,
            active_line=4,
        )

    step += 1
    yield _snap(
        step,
        arr,
        sorted_indices=list(range(n)),
        action="Sorted",
        comparisons=comparisons,
        swaps=swaps,
        accesses=accesses,
        active_line=5,
    )


def merge_sort(data: list[int]) -> Iterator[dict[str, Any]]:
    arr = list(data)
    n = len(arr)
    state = {"step": 0, "comparisons": 0, "swaps": 0, "accesses": 0}

    yield _snap(0, arr, action="Initialized Merge Sort", active_line=0)

    def _merge(left: int, mid: int, right: int, is_final: bool) -> Iterator[dict[str, Any]]:
        left_part = arr[left : mid + 1]
        right_part = arr[mid + 1 : right + 1]
        state["accesses"] += len(left_part) + len(right_part)
        i = 0
        j = 0
        k = left

        while i < len(left_part) and j < len(right_part):
            state["comparisons"] += 1
            state["accesses"] += 2
            state["step"] += 1
            yield _snap(
                state["step"],
                arr,
                comparing=[left + i, mid + 1 + j],
                action=f"Merging [{left}..{right}]: comparing {left_part[i]} and {right_part[j]}",
                comparisons=state["comparisons"],
                swaps=state["swaps"],
                accesses=state["accesses"],
                active_line=3,
            )
            if left_part[i] <= right_part[j]:
                arr[k] = left_part[i]
                i += 1
            else:
                arr[k] = right_part[j]
                j += 1
            state["swaps"] += 1
            state["accesses"] += 1
            state["step"] += 1
            yield _snap(
                state["step"],
                arr,
                swapping=[k],
                sorted_indices=list(range(left, k + 1)) if is_final else [],
                action=f"Writing {arr[k]} into index {k}",
                comparisons=state["comparisons"],
                swaps=state["swaps"],
                accesses=state["accesses"],
                active_line=4,
            )
            k += 1

        while i < len(left_part):
            arr[k] = left_part[i]
            state["swaps"] += 1
            state["accesses"] += 2
            state["step"] += 1
            yield _snap(
                state["step"],
                arr,
                swapping=[k],
                sorted_indices=list(range(left, k + 1)) if is_final else [],
                action=f"Flushing left remainder {arr[k]} to index {k}",
                comparisons=state["comparisons"],
                swaps=state["swaps"],
                accesses=state["accesses"],
                active_line=4,
            )
            i += 1
            k += 1

        while j < len(right_part):
            arr[k] = right_part[j]
            state["swaps"] += 1
            state["accesses"] += 2
            state["step"] += 1
            yield _snap(
                state["step"],
                arr,
                swapping=[k],
                sorted_indices=list(range(left, k + 1)) if is_final else [],
                action=f"Flushing right remainder {arr[k]} to index {k}",
                comparisons=state["comparisons"],
                swaps=state["swaps"],
                accesses=state["accesses"],
                active_line=4,
            )
            j += 1
            k += 1

    def _sort(left: int, right: int) -> Iterator[dict[str, Any]]:
        if left >= right:
            return
        mid = (left + right) // 2
        yield from _sort(left, mid)
        yield from _sort(mid + 1, right)
        yield from _merge(left, mid, right, left == 0 and right == n - 1)

    if n > 1:
        yield from _sort(0, n - 1)

    state["step"] += 1
    yield _snap(
        state["step"],
        arr,
        sorted_indices=list(range(n)),
        action="Sorted",
        comparisons=state["comparisons"],
        swaps=state["swaps"],
        accesses=state["accesses"],
        active_line=5,
    )


def quick_sort(data: list[int]) -> Iterator[dict[str, Any]]:
    arr = list(data)
    n = len(arr)
    state = {"step": 0, "comparisons": 0, "swaps": 0, "accesses": 0}
    sorted_set: set[int] = set()

    yield _snap(0, arr, action="Initialized Quick Sort", active_line=0)

    def _partition(low: int, high: int) -> Iterator[dict[str, Any]]:
        pivot_val = arr[high]
        state["accesses"] += 1
        i = low - 1

        for j in range(low, high):
            state["comparisons"] += 1
            state["accesses"] += 1
            state["step"] += 1
            yield _snap(
                state["step"],
                arr,
                comparing=[j, high],
                sorted_indices=sorted_set,
                pivot=high,
                action=f"Comparing index {j} ({arr[j]}) with pivot {pivot_val}",
                comparisons=state["comparisons"],
                swaps=state["swaps"],
                accesses=state["accesses"],
                active_line=2,
            )
            if arr[j] <= pivot_val:
                i += 1
                if i != j:
                    arr[i], arr[j] = arr[j], arr[i]
                    state["swaps"] += 1
                    state["accesses"] += 4
                    state["step"] += 1
                    yield _snap(
                        state["step"],
                        arr,
                        swapping=[i, j],
                        sorted_indices=sorted_set,
                        pivot=high,
                        action=f"Swapping {arr[i]} and {arr[j]} around pivot",
                        comparisons=state["comparisons"],
                        swaps=state["swaps"],
                        accesses=state["accesses"],
                        active_line=3,
                    )

        pivot_pos = i + 1
        if pivot_pos != high:
            arr[pivot_pos], arr[high] = arr[high], arr[pivot_pos]
            state["swaps"] += 1
            state["accesses"] += 4
            state["step"] += 1
            yield _snap(
                state["step"],
                arr,
                swapping=[pivot_pos, high],
                sorted_indices=sorted_set,
                pivot=pivot_pos,
                action=f"Placing pivot {pivot_val} at index {pivot_pos}",
                comparisons=state["comparisons"],
                swaps=state["swaps"],
                accesses=state["accesses"],
                active_line=4,
            )
        sorted_set.add(pivot_pos)
        return pivot_pos

    def _sort(low: int, high: int) -> Iterator[dict[str, Any]]:
        if low < high:
            p = yield from _partition(low, high)
            yield from _sort(low, p - 1)
            yield from _sort(p + 1, high)
        elif low == high and 0 <= low < n:
            sorted_set.add(low)

    if n > 0:
        yield from _sort(0, n - 1)

    state["step"] += 1
    yield _snap(
        state["step"],
        arr,
        sorted_indices=list(range(n)),
        action="Sorted",
        comparisons=state["comparisons"],
        swaps=state["swaps"],
        accesses=state["accesses"],
        active_line=5,
    )


def heap_sort(data: list[int]) -> Iterator[dict[str, Any]]:
    arr = list(data)
    n = len(arr)
    state = {"step": 0, "comparisons": 0, "swaps": 0, "accesses": 0}
    sorted_set: set[int] = set()

    yield _snap(0, arr, action="Initialized Heap Sort", active_line=0)

    def _heapify(heap_size: int, root: int) -> Iterator[dict[str, Any]]:
        largest = root
        left = 2 * root + 1
        right = 2 * root + 2

        if left < heap_size:
            state["comparisons"] += 1
            state["accesses"] += 2
            state["step"] += 1
            yield _snap(
                state["step"],
                arr,
                comparing=[largest, left],
                sorted_indices=sorted_set,
                pivot=root,
                action=f"Heapify: comparing parent {arr[largest]} with left {arr[left]}",
                comparisons=state["comparisons"],
                swaps=state["swaps"],
                accesses=state["accesses"],
                active_line=2,
            )
            if arr[left] > arr[largest]:
                largest = left

        if right < heap_size:
            state["comparisons"] += 1
            state["accesses"] += 2
            state["step"] += 1
            yield _snap(
                state["step"],
                arr,
                comparing=[largest, right],
                sorted_indices=sorted_set,
                pivot=root,
                action=f"Heapify: comparing {arr[largest]} with right {arr[right]}",
                comparisons=state["comparisons"],
                swaps=state["swaps"],
                accesses=state["accesses"],
                active_line=2,
            )
            if arr[right] > arr[largest]:
                largest = right

        if largest != root:
            arr[root], arr[largest] = arr[largest], arr[root]
            state["swaps"] += 1
            state["accesses"] += 4
            state["step"] += 1
            yield _snap(
                state["step"],
                arr,
                swapping=[root, largest],
                sorted_indices=sorted_set,
                action=f"Sifting down: swapped index {root} and {largest}",
                comparisons=state["comparisons"],
                swaps=state["swaps"],
                accesses=state["accesses"],
                active_line=3,
            )
            yield from _heapify(heap_size, largest)

    for i in range(n // 2 - 1, -1, -1):
        yield from _heapify(n, i)

    for end in range(n - 1, 0, -1):
        arr[0], arr[end] = arr[end], arr[0]
        state["swaps"] += 1
        state["accesses"] += 4
        sorted_set.add(end)
        state["step"] += 1
        yield _snap(
            state["step"],
            arr,
            swapping=[0, end],
            sorted_indices=sorted_set,
            action=f"Extracted max {arr[end]} to index {end}",
            comparisons=state["comparisons"],
            swaps=state["swaps"],
            accesses=state["accesses"],
            active_line=4,
        )
        yield from _heapify(end, 0)

    state["step"] += 1
    yield _snap(
        state["step"],
        arr,
        sorted_indices=list(range(n)),
        action="Sorted",
        comparisons=state["comparisons"],
        swaps=state["swaps"],
        accesses=state["accesses"],
        active_line=5,
    )


SORTING_ALGORITHMS: dict[str, Callable[[list[int]], Iterator[dict[str, Any]]]] = {
    "bubble": bubble_sort,
    "selection": selection_sort,
    "insertion": insertion_sort,
    "merge": merge_sort,
    "quick": quick_sort,
    "heap": heap_sort,
}

SORTING_METADATA: list[AlgorithmMeta] = [
    AlgorithmMeta(
        id="bubble",
        name="Bubble Sort",
        category="sorting",
        time_best="O(N)",
        time_avg="O(N²)",
        time_worst="O(N²)",
        space="O(1)",
        stable=True,
        description="Repeatedly steps through the list, compares adjacent pairs, and swaps them if out of order.",
        pseudocode=[
            "for i in range(n):",
            "  for j in range(0, n - i - 1):",
            "    if arr[j] > arr[j + 1]:",
            "      swap(arr[j], arr[j + 1])",
            "  if not swapped: break",
            "return arr",
        ],
    ),
    AlgorithmMeta(
        id="selection",
        name="Selection Sort",
        category="sorting",
        time_best="O(N²)",
        time_avg="O(N²)",
        time_worst="O(N²)",
        space="O(1)",
        stable=False,
        description="Selects the minimum element from the unsorted suffix and places it at the front.",
        pseudocode=[
            "for i in range(n):",
            "  min_idx = i",
            "  for j in range(i + 1, n):",
            "    if arr[j] < arr[min_idx]: min_idx = j",
            "  swap(arr[i], arr[min_idx])",
            "return arr",
        ],
    ),
    AlgorithmMeta(
        id="insertion",
        name="Insertion Sort",
        category="sorting",
        time_best="O(N)",
        time_avg="O(N²)",
        time_worst="O(N²)",
        space="O(1)",
        stable=True,
        description="Builds the sorted prefix one element at a time by shifting larger elements to the right.",
        pseudocode=[
            "for i in range(1, n):",
            "  key = arr[i]; j = i - 1",
            "  while j >= 0 and arr[j] > key:",
            "    arr[j + 1] = arr[j]; j -= 1",
            "  arr[j + 1] = key",
            "return arr",
        ],
    ),
    AlgorithmMeta(
        id="merge",
        name="Merge Sort",
        category="sorting",
        time_best="O(N log N)",
        time_avg="O(N log N)",
        time_worst="O(N log N)",
        space="O(N)",
        stable=True,
        description="Divide-and-conquer algorithm that splits the array in half and merges sorted subarrays.",
        pseudocode=[
            "def merge_sort(l, r):",
            "  if l >= r: return",
            "  mid = (l + r) // 2",
            "  merge_sort(l, mid); merge_sort(mid+1, r)",
            "  merge(l, mid, r)",
            "return arr",
        ],
    ),
    AlgorithmMeta(
        id="quick",
        name="Quick Sort",
        category="sorting",
        time_best="O(N log N)",
        time_avg="O(N log N)",
        time_worst="O(N²)",
        space="O(log N)",
        stable=False,
        description="Partitions elements around a chosen pivot so smaller values sit left and larger values sit right.",
        pseudocode=[
            "def quick_sort(low, high):",
            "  if low < high:",
            "    compare arr[j] <= pivot",
            "    swap(arr[i], arr[j])",
            "    place pivot at i + 1",
            "return arr",
        ],
    ),
    AlgorithmMeta(
        id="heap",
        name="Heap Sort",
        category="sorting",
        time_best="O(N log N)",
        time_avg="O(N log N)",
        time_worst="O(N log N)",
        space="O(1)",
        stable=False,
        description="Transforms the array into a max-heap and repeatedly extracts the root maximum to the sorted suffix.",
        pseudocode=[
            "build_max_heap(arr)",
            "for end in range(n - 1, 0, -1):",
            "  compare root with children",
            "  sift_down(0, end)",
            "  swap(arr[0], arr[end])",
            "return arr",
        ],
    ),
]

