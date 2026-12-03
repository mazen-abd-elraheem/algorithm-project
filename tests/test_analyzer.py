"""Tests for AST algorithm detection, auto-instrumentation, and hybrid Big-O analysis."""

from __future__ import annotations

from engine.analyzer import analyze_custom_code
from engine.sandbox import compile_custom_generator


def test_detects_and_visualizes_plain_bubble_sort_without_yield() -> None:
    code = """
def my_algo(arr):
    n = len(arr)
    for i in range(n):
        swapped = False
        for j in range(0, n - i - 1):
            if arr[j] > arr[j + 1]:
                arr[j], arr[j + 1] = arr[j + 1], arr[j]
                swapped = True
        if not swapped:
            break
    return arr
"""
    analysis = analyze_custom_code(code, run_empirical=True)
    assert analysis["detected_algorithm"] == "Bubble Sort"
    assert analysis["instrumentation_mode"] == "auto"
    assert analysis["time_complexity"] == "O(N²)"
    assert analysis["time_best"] == "O(N)"
    assert analysis["space_complexity"] == "O(1)"
    assert analysis["empirical"]["empirical_big_o"] == "O(N²)"

    steps = list(compile_custom_generator(code, [5, 1, 4, 2, 8]))
    assert len(steps) > 4
    assert steps[-1]["array"] == [1, 2, 4, 5, 8]
    assert steps[-1]["action"] == "Sorted"
    assert any(s["active_line"] is not None for s in steps[1:-1])


def test_detects_and_visualizes_plain_insertion_sort() -> None:
    code = """
def sort_items(a):
    for i in range(1, len(a)):
        key = a[i]
        j = i - 1
        while j >= 0 and a[j] > key:
            a[j + 1] = a[j]
            j -= 1
        a[j + 1] = key
    return a
"""
    analysis = analyze_custom_code(code, run_empirical=True)
    assert analysis["detected_algorithm"] == "Insertion Sort"
    assert analysis["time_complexity"] == "O(N²)"
    assert analysis["time_best"] == "O(N)"

    steps = list(compile_custom_generator(code, [9, 3, 7, 1, 4]))
    assert steps[-1]["array"] == [1, 3, 4, 7, 9]


def test_detects_and_visualizes_recursive_quick_sort() -> None:
    code = """
def quick_sort(data, low, high):
    if low < high:
        pivot = data[high]
        i = low - 1
        for j in range(low, high):
            if data[j] <= pivot:
                i += 1
                if i != j:
                    data[i], data[j] = data[j], data[i]
        data[i + 1], data[high] = data[high], data[i + 1]
        p = i + 1
        quick_sort(data, low, p - 1)
        quick_sort(data, p + 1, high)
    return data
"""
    analysis = analyze_custom_code(code, run_empirical=True)
    assert analysis["detected_algorithm"] == "Quick Sort"
    assert analysis["time_complexity"] == "O(N log N)"
    assert analysis["time_worst"] == "O(N²)"

    steps = list(compile_custom_generator(code, [10, 4, 7, 2, 9, 1]))
    assert steps[-1]["array"] == [1, 2, 4, 7, 9, 10]


def test_detects_merge_sort_complexity_and_space() -> None:
    code = """
def merge_sort(arr):
    if len(arr) <= 1:
        return arr
    mid = len(arr) // 2
    left = merge_sort(arr[:mid])
    right = merge_sort(arr[mid:])
    res = []
    i = j = 0
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            res.append(left[i])
            i += 1
        else:
            res.append(right[j])
            j += 1
    res.extend(left[i:])
    res.extend(right[j:])
    return res
"""
    analysis = analyze_custom_code(code, run_empirical=True)
    assert analysis["detected_algorithm"] == "Merge Sort"
    assert analysis["time_complexity"] == "O(N log N)"
    assert analysis["space_complexity"] == "O(N)"

    steps = list(compile_custom_generator(code, [8, 3, 5, 1, 9, 2]))
    assert steps[-1]["array"] == [1, 2, 3, 5, 8, 9]


def test_detects_binary_search_and_logarithmic_complexity() -> None:
    code = """
def search_fn(arr, target):
    low, high = 0, len(arr) - 1
    while low <= high:
        mid = (low + high) // 2
        if arr[mid] == target:
            return mid
        if arr[mid] < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1
"""
    analysis = analyze_custom_code(code, run_empirical=True)
    assert analysis["detected_algorithm"] == "Binary Search"
    assert analysis["time_complexity"] == "O(log N)"
    assert analysis["space_complexity"] == "O(1)"

    steps = list(compile_custom_generator(code, [2, 5, 8, 12, 16, 23, 38]))
    assert "Found target" in steps[-1]["action"]


def test_custom_unrecognized_algorithm_still_visualizes_and_analyzes() -> None:
    code = """
def gnome_walk(a):
    idx = 0
    while idx < len(a):
        if idx == 0 or a[idx] >= a[idx - 1]:
            idx += 1
        else:
            a[idx], a[idx - 1] = a[idx - 1], a[idx]
            idx -= 1
    return a
"""
    analysis = analyze_custom_code(code, run_empirical=True)
    assert analysis["time_complexity"] in ("O(N)", "O(N²)")
    steps = list(compile_custom_generator(code, [4, 2, 5, 1, 3]))
    assert steps[-1]["array"] == [1, 2, 3, 4, 5]

