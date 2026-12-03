"""Static AST algorithm detector, complexity analyzer, and empirical growth prober."""

from __future__ import annotations

import ast
import math
import random
from typing import Any

from .sandbox import (
    SandboxExecutionError,
    SandboxValidationError,
    compile_custom_generator,
    has_yield_statements,
    validate_custom_code,
)

_RANK_ORDER = ["O(1)", "O(log N)", "O(N)", "O(N log N)", "O(N²)", "O(N³)", "O(2^N)"]


def _rank(label: str) -> int:
    try:
        return _RANK_ORDER.index(label)
    except ValueError:
        return 2


def _max_big_o(a: str, b: str) -> str:
    return a if _rank(a) >= _rank(b) else b


def _combine_loop_factors(factors: list[str]) -> str:
    """Multiply loop complexity factors in a nested stack."""
    n_count = factors.count("N")
    log_count = factors.count("log N")

    if n_count == 0 and log_count == 0:
        return "O(1)"
    if n_count == 0 and log_count >= 1:
        return "O(log N)"
    if n_count == 1 and log_count == 0:
        return "O(N)"
    if n_count == 1 and log_count >= 1:
        return "O(N log N)"
    if n_count == 2 and log_count == 0:
        return "O(N²)"
    if n_count == 2 and log_count >= 1:
        return "O(N² log N)" if "O(N² log N)" in _RANK_ORDER else "O(N³)"
    return "O(N³)"


def _is_halving_expr(node: ast.AST) -> bool:
    for child in ast.walk(node):
        if isinstance(child, ast.BinOp) and isinstance(child.op, (ast.FloorDiv, ast.RShift)):
            if isinstance(child.right, ast.Constant) and child.right.value in (2, 1):
                return True
        if isinstance(child, ast.AugAssign) and isinstance(child.op, (ast.FloorDiv, ast.Mult, ast.RShift, ast.LShift)):
            return True
    return False


def _is_logarithmic_while(node: ast.While) -> bool:
    """Detect binary-search or halving/doubling while loops."""
    for child in ast.walk(node):
        if isinstance(child, ast.AugAssign) and isinstance(child.op, (ast.FloorDiv, ast.Mult, ast.RShift, ast.LShift)):
            return True
        if isinstance(child, ast.Assign):
            if _is_halving_expr(child.value):
                return True
            for target in child.targets:
                if isinstance(target, ast.Name) and target.id.lower() in {"low", "high", "left", "right", "lo", "hi", "l", "r"}:
                    if any(
                        isinstance(n, ast.Name) and n.id.lower() == "mid"
                        for n in ast.walk(child.value)
                    ):
                        return True
    return False


def _is_adjacent_subscript_compare(node: ast.Compare) -> bool:
    """Check if comparison compares arr[j] with arr[j+1] or arr[j-1]."""
    subscripts = [n for n in ast.walk(node) if isinstance(n, ast.Subscript)]
    if len(subscripts) < 2:
        return False
    for sub in subscripts:
        if isinstance(sub.slice, ast.BinOp) and isinstance(sub.slice.op, (ast.Add, ast.Sub)):
            if isinstance(sub.slice.right, ast.Constant) and sub.slice.right.value == 1:
                return True
    return False


def _is_swap_assign(node: ast.Assign) -> bool:
    return (
        len(node.targets) == 1
        and isinstance(node.targets[0], ast.Tuple)
        and isinstance(node.value, ast.Tuple)
        and len(node.targets[0].elts) >= 2
        and len(node.value.elts) >= 2
    )


def _extract_structural_signals(tree: ast.Module, code: str) -> dict[str, Any]:
    func_defs = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    func_names = [f.name.lower() for f in func_defs]

    max_depth = 0
    for_count = 0
    while_count = 0
    has_for_while = False
    has_nested_for = False
    has_adj_compare = False
    has_backward_loop = False
    has_swap = False
    has_shift_write = False
    has_mid_halving = False
    has_slice_split = False
    has_heap_child = False
    has_binary_update = False
    has_min_tracker = False
    has_mutation = False
    has_builtin_sort = False
    max_recursion_calls = 0
    recursive_halving = False
    all_loop_combos: list[str] = []

    def walk_loops(node: ast.AST, stack: list[str], current_fn: str | None) -> None:
        nonlocal max_depth, for_count, while_count, has_for_while, has_nested_for
        if isinstance(node, ast.FunctionDef):
            current_fn = node.name
        if isinstance(node, ast.For):
            for_count += 1
            if "N" in stack:
                has_nested_for = True
            new_stack = stack + ["N"]
            max_depth = max(max_depth, len(new_stack))
            all_loop_combos.append(_combine_loop_factors(new_stack))
            for child in ast.iter_child_nodes(node):
                walk_loops(child, new_stack, current_fn)
            return
        if isinstance(node, ast.While):
            while_count += 1
            if "N" in stack:
                has_for_while = True
            factor = "log N" if _is_logarithmic_while(node) else "N"
            new_stack = stack + [factor]
            max_depth = max(max_depth, len(new_stack))
            all_loop_combos.append(_combine_loop_factors(new_stack))
            for child in ast.iter_child_nodes(node):
                walk_loops(child, new_stack, current_fn)
            return
        for child in ast.iter_child_nodes(node):
            walk_loops(child, stack, current_fn)

    walk_loops(tree, [], None)

    for fn in func_defs:
        rec_calls = 0
        for node in ast.walk(fn):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == fn.name:
                rec_calls += 1
                if any(_is_halving_expr(arg) for arg in node.args):
                    recursive_halving = True
        max_recursion_calls = max(max_recursion_calls, rec_calls)

    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and _is_adjacent_subscript_compare(node):
            has_adj_compare = True
        if isinstance(node, ast.Assign):
            if _is_swap_assign(node):
                has_swap = True
            for target in node.targets:
                if isinstance(target, ast.Subscript):
                    has_mutation = True
                    if (
                        isinstance(target.slice, ast.BinOp)
                        and isinstance(target.slice.op, ast.Add)
                        and isinstance(target.slice.right, ast.Constant)
                        and target.slice.right.value == 1
                        and isinstance(node.value, ast.Subscript)
                    ):
                        has_shift_write = True
                if isinstance(target, ast.Name) and any(
                    tok in target.id.lower() for tok in ("min_idx", "min_i", "smallest", "best_idx", "max_idx")
                ):
                    has_min_tracker = True
                if isinstance(target, ast.Name) and target.id.lower() in {"low", "high", "left", "right", "lo", "hi", "l", "r"}:
                    if any(isinstance(n, ast.Name) and n.id.lower() == "mid" for n in ast.walk(node.value)):
                        has_binary_update = True
        if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Subscript):
            has_mutation = True
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.FloorDiv):
            if isinstance(node.right, ast.Constant) and node.right.value == 2:
                has_mid_halving = True
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
            if (isinstance(node.left, ast.Constant) and node.left.value == 2) or (
                isinstance(node.right, ast.Constant) and node.right.value == 2
            ):
                # Check if paired with + 1 or + 2 (binary heap children)
                has_heap_child = True
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice):
            has_slice_split = True
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == "range":
                if len(node.args) == 3 and isinstance(node.args[2], ast.UnaryOp) and isinstance(node.args[2].op, ast.USub):
                    has_backward_loop = True
            if isinstance(node.func, ast.Name) and node.func.id == "sorted":
                has_builtin_sort = True
            if isinstance(node.func, ast.Attribute) and node.func.attr in {"sort", "append", "pop", "insert"}:
                if node.func.attr == "sort":
                    has_builtin_sort = True
                else:
                    has_mutation = True

    if "mid" in code and "// 2" in code:
        has_mid_halving = True
    if has_mid_halving and max_recursion_calls >= 2:
        recursive_halving = True

    return {
        "func_names": func_names,
        "max_depth": max_depth,
        "for_count": for_count,
        "while_count": while_count,
        "has_for_while": has_for_while,
        "has_nested_for": has_nested_for,
        "has_adj_compare": has_adj_compare,
        "has_backward_loop": has_backward_loop,
        "has_swap": has_swap,
        "has_shift_write": has_shift_write,
        "has_mid_halving": has_mid_halving,
        "has_slice_split": has_slice_split,
        "has_heap_child": has_heap_child,
        "has_binary_update": has_binary_update,
        "has_min_tracker": has_min_tracker,
        "has_mutation": has_mutation,
        "has_builtin_sort": has_builtin_sort,
        "max_recursion_calls": max_recursion_calls,
        "recursive_halving": recursive_halving,
        "all_loop_combos": all_loop_combos,
        "code_lower": code.lower(),
    }


def detect_algorithm(tree: ast.Module, code: str) -> dict[str, Any]:
    """Identify the closest classic algorithm from AST structural fingerprints."""
    s = _extract_structural_signals(tree, code)
    names = " ".join(s["func_names"])

    candidates: list[tuple[str, str, str, float, list[str]]] = []

    # 1. Cocktail Shaker Sort
    score = 0.0
    reasons: list[str] = []
    if s["while_count"] >= 1 and s["for_count"] >= 2 and s["has_backward_loop"] and s["has_adj_compare"]:
        score += 0.82
        reasons.append("While loop with forward and backward adjacent-swap passes")
    if "cocktail" in names or "shaker" in names:
        score += 0.14
    candidates.append(("cocktail", "Cocktail Shaker Sort", "sorting", min(0.99, score), reasons))

    # 2. Bubble Sort
    score, reasons = 0.0, []
    if s["has_nested_for"] and s["has_adj_compare"] and s["has_swap"]:
        score += 0.85
        reasons.append("Nested loops comparing and swapping adjacent indices (j, j+1)")
    elif s["has_nested_for"] and s["has_adj_compare"]:
        score += 0.65
        reasons.append("Nested loops with adjacent index comparison")
    if "bubble" in names:
        score += 0.12
    candidates.append(("bubble", "Bubble Sort", "sorting", min(0.99, score), reasons))

    # 3. Selection Sort
    score, reasons = 0.0, []
    if s["has_nested_for"] and s["has_swap"] and not s["has_adj_compare"]:
        score += 0.62
        reasons.append("Nested loops locating extremum index before outer swap")
    if s["has_min_tracker"]:
        score += 0.25
        reasons.append("Tracks minimum/maximum index across inner scan")
    if "selection" in names:
        score += 0.12
    candidates.append(("selection", "Selection Sort", "sorting", min(0.99, score), reasons))

    # 4. Insertion Sort
    score, reasons = 0.0, []
    if s["has_for_while"] and s["has_shift_write"]:
        score += 0.86
        reasons.append("Outer scan with inner while-loop shifting elements right")
    elif s["has_for_while"] and s["has_mutation"] and not s["has_adj_compare"]:
        score += 0.58
        reasons.append("Outer loop with conditional backward while-loop")
    if "insertion" in names:
        score += 0.12
    candidates.append(("insertion", "Insertion Sort", "sorting", min(0.99, score), reasons))

    # 5. Merge Sort
    score, reasons = 0.0, []
    if s["max_recursion_calls"] >= 2 and (s["has_mid_halving"] or s["has_slice_split"]):
        score += 0.78
        reasons.append("Divide-and-conquer recursion splitting input at midpoint")
        if s["while_count"] >= 1:
            score += 0.14
            reasons.append("Linear merge pass combining sorted halves")
    if "merge" in names:
        score += 0.12
    candidates.append(("merge", "Merge Sort", "sorting", min(0.99, score), reasons))

    # 6. Quick Sort
    score, reasons = 0.0, []
    has_pivot_kw = "pivot" in s["code_lower"] or "partition" in s["code_lower"]
    if (s["max_recursion_calls"] >= 2 or "stack" in s["code_lower"]) and has_pivot_kw:
        score += 0.84
        reasons.append("Pivot-based partitioning with recursive/stack sub-ranges")
    elif s["max_recursion_calls"] >= 2 and s["has_swap"] and not s["has_slice_split"]:
        score += 0.66
        reasons.append("Two-branch recursion with in-place partitioning swaps")
    if "quick" in names:
        score += 0.12
    candidates.append(("quick", "Quick Sort", "sorting", min(0.99, score), reasons))

    # 7. Heap Sort
    score, reasons = 0.0, []
    if s["has_heap_child"] and (s["has_swap"] or "heap" in s["code_lower"]):
        score += 0.78
        reasons.append("Binary heap parent/child (2*i+1) sifting with root extraction")
    if "heap" in names:
        score += 0.16
    candidates.append(("heap", "Heap Sort", "sorting", min(0.99, score), reasons))

    # 8. Binary Search
    score, reasons = 0.0, []
    if s["has_binary_update"] and s["has_mid_halving"] and not s["has_mutation"]:
        score += 0.88
        reasons.append("Logarithmic search space halving (mid = (low + high) // 2)")
    elif s["while_count"] >= 1 and s["has_mid_halving"] and not s["has_mutation"] and s["max_recursion_calls"] <= 1:
        score += 0.72
        reasons.append("Halving loop without array mutations")
    if "binary" in names and "search" in names:
        score += 0.10
    candidates.append(("binary_search", "Binary Search", "searching", min(0.99, score), reasons))

    # 9. Linear Search
    score, reasons = 0.0, []
    if s["max_depth"] == 1 and s["for_count"] == 1 and not s["has_mutation"] and s["max_recursion_calls"] == 0:
        score += 0.64
        reasons.append("Single linear pass inspecting elements without mutation")
    if "linear" in names and "search" in names:
        score += 0.25
    candidates.append(("linear_search", "Linear Search", "searching", min(0.99, score), reasons))

    best = max(candidates, key=lambda item: item[3])
    if best[3] >= 0.55:
        return {
            "algorithm_id": best[0],
            "detected_algorithm": best[1],
            "category": best[2],
            "confidence": round(best[3] * 100),
            "signals": best[4],
            "_raw_signals": s,
        }

    return {
        "algorithm_id": "custom",
        "detected_algorithm": "Custom Algorithm",
        "category": "custom",
        "confidence": 100,
        "signals": ["General Python algorithm structure"],
        "_raw_signals": s,
    }


def analyze_complexity_static(tree: ast.Module, detected: dict[str, Any]) -> dict[str, Any]:
    """Compute static Time & Space complexity with reasoning."""
    s = detected["_raw_signals"]
    reasons: list[str] = []

    loop_big_o = "O(1)"
    for combo in s["all_loop_combos"]:
        loop_big_o = _max_big_o(loop_big_o, combo)

    if s["has_builtin_sort"]:
        loop_big_o = _max_big_o(loop_big_o, "O(N log N)")
        reasons.append("Uses built-in Timsort (`sorted` / `.sort`) → O(N log N)")

    # Combine recursion with per-frame loop work
    time_avg = loop_big_o
    time_best = loop_big_o
    time_worst = loop_big_o

    if s["max_recursion_calls"] >= 2:
        if s["recursive_halving"] or detected["algorithm_id"] == "merge":
            time_avg = "O(N log N)"
            time_best = "O(N log N)"
            time_worst = "O(N log N)"
            reasons.append("Divide-and-conquer recursion (2 subproblems of size N/2) → O(N log N)")
        elif detected["algorithm_id"] == "quick":
            time_best = "O(N log N)"
            time_avg = "O(N log N)"
            time_worst = "O(N²)"
            reasons.append("2-branch partition recursion → O(N log N) avg, O(N²) worst-case")
        else:
            time_avg = "O(2^N)"
            time_best = "O(2^N)"
            time_worst = "O(2^N)"
            reasons.append("Multiple non-halving recursive calls per frame → exponential O(2^N)")
    elif s["max_recursion_calls"] == 1:
        if s["recursive_halving"]:
            time_avg = _max_big_o(loop_big_o, "O(log N)")
            time_best = "O(1)"
            time_worst = time_avg
            reasons.append("Single halving recursive call → O(log N)")
        else:
            time_avg = "O(N²)" if _rank(loop_big_o) >= _rank("O(N)") else "O(N)"
            time_best = time_avg
            time_worst = time_avg
            reasons.append("Linear recursion depth O(N) multiplied by frame work")
    else:
        if loop_big_o == "O(N²)":
            reasons.append(f"Nested loop depth ({s['max_depth']}) over input length → O(N²)")
        elif loop_big_o == "O(N log N)":
            reasons.append("Outer linear loop paired with logarithmic inner step → O(N log N)")
        elif loop_big_o == "O(N)":
            reasons.append("Single linear pass over input → O(N)")
        elif loop_big_o == "O(log N)":
            reasons.append("Logarithmic halving/doubling loop → O(log N)")
        else:
            reasons.append("Constant-time operations without N-dependent loops → O(1)")

    # Refine best/worst for known classic sorting/search signatures
    algo_id = detected["algorithm_id"]
    if algo_id in ("bubble", "insertion", "cocktail"):
        time_best = "O(N)" if ("break" in s["code_lower"] or algo_id == "insertion") else time_avg
        time_avg = "O(N²)"
        time_worst = "O(N²)"
    elif algo_id == "selection":
        time_best, time_avg, time_worst = "O(N²)", "O(N²)", "O(N²)"
    elif algo_id == "heap":
        time_best, time_avg, time_worst = "O(N log N)", "O(N log N)", "O(N log N)"
    elif algo_id == "binary_search":
        time_best, time_avg, time_worst = "O(1)", "O(log N)", "O(log N)"
    elif algo_id == "linear_search":
        time_best, time_avg, time_worst = "O(1)", "O(N)", "O(N)"

    # Space complexity estimation
    if s["has_slice_split"] or "append(" in s["code_lower"] or "list(" in s["code_lower"]:
        space = "O(N)"
        reasons.append("Allocates auxiliary list/slice buffers proportional to N → O(N) space")
    elif s["max_recursion_calls"] >= 1:
        space = "O(log N)" if (s["recursive_halving"] or algo_id == "quick") else "O(N)"
        reasons.append(f"Recursion call stack depth → {space} space")
    else:
        space = "O(1)"
        reasons.append("In-place scalar variables only → O(1) auxiliary space")

    return {
        "time_complexity": time_avg,
        "time_best": time_best,
        "time_worst": time_worst,
        "space_complexity": space,
        "reasons": reasons,
    }


def _fit_empirical_curve(samples: list[dict[str, int]]) -> tuple[str, float]:
    """Fit measured operation counts against canonical Big-O growth models."""
    if len(samples) < 3:
        return "Insufficient", 0.0

    ns = [s["n"] for s in samples]
    ops = [max(1, s["ops"]) for s in samples]

    if max(ops) - min(ops) <= 2:
        return "O(1)", 0.95

    models: dict[str, list[float]] = {
        "O(1)": [1.0 for _ in ns],
        "O(log N)": [math.log2(max(2, n)) for n in ns],
        "O(N)": [float(n) for n in ns],
        "O(N log N)": [n * math.log2(max(2, n)) for n in ns],
        "O(N²)": [float(n * n) for n in ns],
    }

    best_label = "O(N)"
    best_err = float("inf")

    # Normalize each model to match total area of observed ops, compute relative MSE
    obs_sum = sum(ops)
    for label, raw_curve in models.items():
        curve_sum = sum(raw_curve)
        if curve_sum <= 0:
            continue
        scale = obs_sum / curve_sum
        mse = sum(((o - scale * c) / max(1.0, o)) ** 2 for o, c in zip(ops, raw_curve)) / len(ns)
        if mse < best_err:
            best_err = mse
            best_label = label

    confidence = max(0.0, min(0.99, 1.0 - min(1.0, best_err * 2.5)))
    return best_label, round(confidence, 2)


def probe_empirical_complexity(code: str, is_search: bool = False) -> dict[str, Any]:
    """Run the sandboxed code on sizes N=[8, 16, 32, 64] to measure empirical scaling."""
    sizes = [8, 16, 32, 64]
    samples: list[dict[str, int]] = []
    rng = random.Random(42)

    for n in sizes:
        if is_search:
            arr = sorted(rng.sample(range(1, n * 5), n))
        else:
            # Reversed-ish / shuffled array to exercise average/worst behavior
            arr = list(range(n, 0, -1))
        try:
            gen = compile_custom_generator(code, arr, max_steps=8_000, timeout_seconds=0.35)
            last_state = None
            step_count = 0
            for st in gen:
                last_state = st
                step_count += 1
            ops = step_count
            if last_state:
                ops = max(step_count, int(last_state.get("comparisons", 0)) + int(last_state.get("swaps", 0)))
            samples.append({"n": n, "ops": ops})
        except (SandboxValidationError, SandboxExecutionError):
            return {"samples": samples, "empirical_big_o": "Bounded", "fit_confidence": 0.0}

    empirical_o, fit_conf = _fit_empirical_curve(samples)
    return {
        "samples": samples,
        "empirical_big_o": empirical_o,
        "fit_confidence": fit_conf,
    }


def analyze_custom_code(code: str, *, run_empirical: bool = True) -> dict[str, Any]:
    """Perform full AST validation, algorithm detection, static Big-O & empirical scaling."""
    tree = validate_custom_code(code)
    instrumentation_mode = "yield" if has_yield_statements(tree) else "auto"
    detected = detect_algorithm(tree, code)
    static_info = analyze_complexity_static(tree, detected)

    empirical: dict[str, Any] = {"samples": [], "empirical_big_o": None, "fit_confidence": 0.0}
    if run_empirical:
        empirical = probe_empirical_complexity(
            code,
            is_search=(detected["category"] == "searching"),
        )

    return {
        "detected_algorithm": detected["detected_algorithm"],
        "algorithm_id": detected["algorithm_id"],
        "category": detected["category"],
        "confidence": detected["confidence"],
        "signals": detected["signals"],
        "instrumentation_mode": instrumentation_mode,
        "time_complexity": static_info["time_complexity"],
        "time_best": static_info["time_best"],
        "time_worst": static_info["time_worst"],
        "space_complexity": static_info["space_complexity"],
        "reasons": static_info["reasons"],
        "empirical": empirical,
        "line_count": len(code.splitlines()),
    }

