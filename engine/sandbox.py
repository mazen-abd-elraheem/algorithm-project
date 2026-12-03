"""AST-validated Python sandbox supporting both yield generators and plain Python auto-instrumentation."""

from __future__ import annotations

import ast
import copy
import inspect
import time
from collections.abc import Iterator
from typing import Any

from .models import SortStep

MAX_CODE_LENGTH = 12_000
DEFAULT_MAX_STEPS = 20_000
DEFAULT_TIMEOUT_SECONDS = 2.5

_DISALLOWED_AST_NODES = (
    ast.Import,
    ast.ImportFrom,
    ast.Global,
    ast.Nonlocal,
    ast.AsyncFunctionDef,
    ast.Await,
    ast.With,
    ast.AsyncWith,
    ast.ClassDef,
)

_BLOCKED_NAMES = frozenset(
    {
        "__import__",
        "eval",
        "exec",
        "compile",
        "open",
        "input",
        "breakpoint",
        "getattr",
        "setattr",
        "delattr",
        "hasattr",
        "globals",
        "locals",
        "vars",
        "dir",
        "exit",
        "quit",
        "memoryview",
        "object",
        "type",
        "super",
    }
)

_BLOCKED_ATTRS = frozenset(
    {
        "gi_frame",
        "gi_code",
        "gi_yieldfrom",
        "cr_frame",
        "cr_code",
        "f_globals",
        "f_locals",
        "f_builtins",
        "f_back",
        "func_globals",
        "func_code",
        "mro",
    }
)

_SAFE_BUILTINS: dict[str, Any] = {
    "abs": abs,
    "all": all,
    "any": any,
    "bool": bool,
    "dict": dict,
    "divmod": divmod,
    "enumerate": enumerate,
    "float": float,
    "int": int,
    "isinstance": isinstance,
    "len": len,
    "list": list,
    "max": max,
    "min": min,
    "pow": pow,
    "range": range,
    "reversed": reversed,
    "round": round,
    "set": set,
    "sorted": sorted,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "zip": zip,
    "True": True,
    "False": False,
    "None": None,
}

DEFAULT_CUSTOM_TEMPLATE = '''def bubble_sort(data):
    """Plain Python — steps, comparisons, swaps & Big-O are auto-detected."""
    n = len(data)
    for i in range(n):
        swapped = False
        for j in range(0, n - i - 1):
            if data[j] > data[j + 1]:
                data[j], data[j + 1] = data[j + 1], data[j]
                swapped = True
        if not swapped:
            break
    return data
'''


class SandboxValidationError(ValueError):
    """Raised when user Python code fails AST safety validation."""


class SandboxExecutionError(RuntimeError):
    """Raised when sandboxed execution times out, overflows steps, or raises."""


def validate_custom_code(code: str) -> ast.Module:
    """Parse and validate user code against AST safety rules."""
    if not code or not code.strip():
        raise SandboxValidationError("Custom code cannot be empty.")
    if len(code) > MAX_CODE_LENGTH:
        raise SandboxValidationError(f"Code exceeds maximum length of {MAX_CODE_LENGTH} characters.")

    try:
        tree = ast.parse(code, filename="<custom_algorithm>", mode="exec")
    except SyntaxError as exc:
        raise SandboxValidationError(f"Syntax error on line {exc.lineno}: {exc.msg}") from exc

    has_function = False
    for node in ast.walk(tree):
        if isinstance(node, _DISALLOWED_AST_NODES):
            raise SandboxValidationError(
                f"Disallowed Python construct '{type(node).__name__}' is blocked in the sandbox."
            )
        if isinstance(node, ast.FunctionDef):
            has_function = True
        if isinstance(node, ast.Name) and node.id in _BLOCKED_NAMES:
            raise SandboxValidationError(f"Access to '{node.id}' is blocked in the sandbox.")
        if isinstance(node, ast.Attribute):
            if node.attr.startswith("__") or node.attr in _BLOCKED_ATTRS:
                raise SandboxValidationError(
                    f"Access to attribute '{node.attr}' is blocked in the sandbox."
                )

    if not has_function:
        raise SandboxValidationError(
            "Define at least one function, e.g. `def bubble_sort(data):`."
        )

    return tree


def has_yield_statements(tree: ast.AST) -> bool:
    """Return True if any function in the AST yields values explicitly."""
    return any(isinstance(node, (ast.Yield, ast.YieldFrom)) for node in ast.walk(tree))


class _ExecutionTracker:
    """Records reads, writes, comparisons, swaps, and line numbers during execution."""

    def __init__(
        self,
        initial_array: list[int],
        *,
        max_steps: int,
        timeout_seconds: float,
    ) -> None:
        self.max_steps = max_steps
        self.timeout_seconds = timeout_seconds
        self.started_at = time.monotonic()
        self.step = 0
        self.comparisons = 0
        self.swaps = 0
        self.accesses = 0
        self.line_reads: list[int] = []
        self.line_writes: list[int] = []
        self.steps: list[dict[str, Any]] = [
            SortStep(
                step=0,
                array=list(initial_array),
                action="Initialized Auto-Instrumented Runner",
            ).to_dict()
        ]
        self.root_list: TrackedList | None = None

    def check_budget(self) -> None:
        if self.step >= self.max_steps:
            raise SandboxExecutionError(
                f"Step limit ({self.max_steps}) exceeded. Check for infinite loops."
            )
        if time.monotonic() - self.started_at > self.timeout_seconds:
            raise SandboxExecutionError(
                f"Execution exceeded {self.timeout_seconds:.1f}s compute budget."
            )

    def _snapshot_array(self) -> list[int]:
        if self.root_list is None:
            return []
        return [int(x) for x in list.__iter__(self.root_list)]

    def record_cond(self, lineno: int, result: Any) -> Any:
        self.check_budget()
        reads = self._dedupe_preserve(self.line_reads)
        self.line_reads.clear()
        self.line_writes.clear()

        if reads:
            self.step += 1
            self.comparisons += 1
            cmp_indices = reads[-2:] if len(reads) >= 2 else reads[-1:]
            arr = self._snapshot_array()
            vals = " & ".join(str(arr[i]) for i in cmp_indices if 0 <= i < len(arr))
            self.steps.append(
                SortStep(
                    step=self.step,
                    array=arr,
                    comparing=cmp_indices,
                    action=f"Comparing {vals}" if vals else "Comparing",
                    comparisons=self.comparisons,
                    swaps=self.swaps,
                    accesses=self.accesses,
                    active_line=lineno,
                ).to_dict()
            )
        return result

    def record_stmt(self, lineno: int) -> None:
        self.check_budget()
        writes = self._dedupe_preserve(self.line_writes)
        reads = self._dedupe_preserve(self.line_reads)
        self.line_writes.clear()
        self.line_reads.clear()

        if writes:
            self.step += 1
            self.swaps += 1
            arr = self._snapshot_array()
            action = "Swapping" if len(writes) >= 2 else "Writing"
            vals = " & ".join(str(arr[i]) for i in writes[:2] if 0 <= i < len(arr))
            self.steps.append(
                SortStep(
                    step=self.step,
                    array=arr,
                    swapping=writes,
                    action=f"{action} {vals}" if vals else action,
                    comparisons=self.comparisons,
                    swaps=self.swaps,
                    accesses=self.accesses,
                    active_line=lineno,
                ).to_dict()
            )
        elif len(reads) >= 2:
            self.step += 1
            self.comparisons += 1
            cmp_indices = reads[-2:]
            arr = self._snapshot_array()
            self.steps.append(
                SortStep(
                    step=self.step,
                    array=arr,
                    comparing=cmp_indices,
                    action="Inspecting elements",
                    comparisons=self.comparisons,
                    swaps=self.swaps,
                    accesses=self.accesses,
                    active_line=lineno,
                ).to_dict()
            )

    def record_return(self, lineno: int, value: Any) -> Any:
        self.record_stmt(lineno)
        return value

    @staticmethod
    def _dedupe_preserve(items: list[int]) -> list[int]:
        seen: set[int] = set()
        out: list[int] = []
        for x in items:
            if x not in seen:
                seen.add(x)
                out.append(x)
        return out


class TrackedList(list):
    """List proxy that logs indexed reads and writes to an _ExecutionTracker."""

    def __init__(self, iterable: Any, tracker: _ExecutionTracker) -> None:
        super().__init__(iterable)
        self._tracker = tracker

    def _norm_idx(self, idx: int) -> int | None:
        n = super().__len__()
        if n == 0:
            return None
        if idx < 0:
            idx += n
        return idx if 0 <= idx < n else None

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, slice):
            start, stop, step = key.indices(super().__len__())
            indices = range(start, stop, step)
            self._tracker.accesses += len(indices)
            return super().__getitem__(key)
        if isinstance(key, int):
            norm = self._norm_idx(key)
            if norm is not None:
                self._tracker.line_reads.append(norm)
                self._tracker.accesses += 1
        return super().__getitem__(key)

    def __setitem__(self, key: Any, value: Any) -> None:
        if isinstance(key, int):
            norm = self._norm_idx(key)
            if norm is not None:
                self._tracker.line_writes.append(norm)
                self._tracker.accesses += 1
        super().__setitem__(key, value)


class _YieldTagger(ast.NodeTransformer):
    """Tags explicit yield values with their source line number."""

    def visit_Yield(self, node: ast.Yield) -> ast.AST:
        self.generic_visit(node)
        val = node.value if node.value is not None else ast.Constant(value=None)
        node.value = ast.Call(
            func=ast.Name(id="__tag_yield__", ctx=ast.Load()),
            args=[ast.Constant(value=node.lineno), val],
            keywords=[],
        )
        return node


class _AutoInstrumentTransformer(ast.NodeTransformer):
    """Instruments plain Python functions with condition and statement step hooks."""

    def _hook_call(self, name: str, lineno: int, extra_arg: ast.expr | None = None) -> ast.Call:
        args: list[ast.expr] = [ast.Constant(value=lineno)]
        if extra_arg is not None:
            args.append(extra_arg)
        return ast.Call(func=ast.Name(id=name, ctx=ast.Load()), args=args, keywords=[])

    def _instrument_block(self, stmts: list[ast.stmt]) -> list[ast.stmt]:
        out: list[ast.stmt] = []
        for stmt in stmts:
            transformed = self.visit(stmt)
            if isinstance(transformed, list):
                out.extend(transformed)
            elif transformed is not None:
                out.append(transformed)
        return out

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST:
        node.body = self._instrument_block(node.body)
        return node

    def visit_If(self, node: ast.If) -> ast.AST:
        node.test = self._hook_call("__trace_cond__", node.lineno, node.test)
        node.body = self._instrument_block(node.body)
        node.orelse = self._instrument_block(node.orelse)
        return node

    def visit_While(self, node: ast.While) -> ast.AST:
        node.test = self._hook_call("__trace_cond__", node.lineno, node.test)
        node.body = self._instrument_block(node.body)
        node.orelse = self._instrument_block(node.orelse)
        return node

    def visit_For(self, node: ast.For) -> ast.AST:
        node.body = self._instrument_block(node.body)
        node.orelse = self._instrument_block(node.orelse)
        return node

    def visit_Try(self, node: ast.Try) -> ast.AST:
        node.body = self._instrument_block(node.body)
        for handler in node.handlers:
            handler.body = self._instrument_block(handler.body)
        node.orelse = self._instrument_block(node.orelse)
        node.finalbody = self._instrument_block(node.finalbody)
        return node

    def visit_Assign(self, node: ast.Assign) -> list[ast.stmt]:
        trace = ast.Expr(value=self._hook_call("__trace_stmt__", node.lineno))
        return [node, trace]

    def visit_AugAssign(self, node: ast.AugAssign) -> list[ast.stmt]:
        trace = ast.Expr(value=self._hook_call("__trace_stmt__", node.lineno))
        return [node, trace]

    def visit_AnnAssign(self, node: ast.AnnAssign) -> list[ast.stmt]:
        trace = ast.Expr(value=self._hook_call("__trace_stmt__", node.lineno))
        return [node, trace]

    def visit_Expr(self, node: ast.Expr) -> list[ast.stmt]:
        trace = ast.Expr(value=self._hook_call("__trace_stmt__", node.lineno))
        return [node, trace]

    def visit_Return(self, node: ast.Return) -> ast.AST:
        if node.value is not None:
            node.value = self._hook_call("__trace_return__", node.lineno, node.value)
        return node


def _coerce_indices(val: Any, length: int) -> list[int]:
    if val is None:
        return []
    if isinstance(val, int):
        return [val] if 0 <= val < length else []
    if isinstance(val, (list, tuple, set)):
        return [int(x) for x in val if isinstance(x, int) and 0 <= x < length]
    return []


def _normalize_yield(
    raw: Any,
    step: int,
    counters: dict[str, int],
) -> dict[str, Any]:
    active_line: int | None = None
    if isinstance(raw, dict) and raw.get("__tagged__") is True:
        active_line = int(raw["line"])
        raw = raw["value"]

    if isinstance(raw, dict):
        arr = [int(x) for x in raw.get("array", [])]
        comparing = _coerce_indices(raw.get("comparing"), len(arr))
        swapping = _coerce_indices(raw.get("swapping"), len(arr))
        sorted_indices = _coerce_indices(raw.get("sorted_indices"), len(arr))
        pivot = raw.get("pivot") if isinstance(raw.get("pivot"), int) else None
        action = str(raw.get("action", "Step"))
    elif isinstance(raw, tuple):
        if len(raw) == 0:
            raise SandboxExecutionError("Yielded an empty tuple.")
        arr = [int(x) for x in raw[0]]
        comparing = []
        swapping = []
        sorted_indices = []
        pivot = None
        action = "Step"

        if len(raw) == 2:
            if isinstance(raw[1], str):
                action = raw[1]
            else:
                comparing = _coerce_indices(raw[1], len(arr))
                action = "Comparing"
        elif len(raw) == 3:
            indices = _coerce_indices(raw[1], len(arr))
            if isinstance(raw[2], str):
                action = raw[2]
                if "swap" in action.lower() or "writ" in action.lower():
                    swapping = indices
                elif "sort" in action.lower():
                    sorted_indices = indices
                else:
                    comparing = indices
            else:
                comparing = _coerce_indices([raw[1], raw[2]], len(arr))
                action = "Comparing"
        else:
            idx_a, idx_b = raw[1], raw[2]
            action = str(raw[3])
            if isinstance(idx_a, (list, tuple, set)) or isinstance(idx_b, (list, tuple, set)):
                combined = _coerce_indices(idx_a, len(arr)) + _coerce_indices(idx_b, len(arr))
            else:
                combined = _coerce_indices([idx_a, idx_b], len(arr))
            lowered = action.lower()
            if "swap" in lowered or "writ" in lowered or "insert" in lowered:
                swapping = combined
            elif "sort" in lowered:
                sorted_indices = combined if combined else list(range(len(arr)))
            else:
                comparing = combined
    elif isinstance(raw, list):
        arr = [int(x) for x in raw]
        comparing, swapping, sorted_indices, pivot, action = [], [], [], None, "Step"
    else:
        raise SandboxExecutionError(
            "Unsupported yield format. Yield `(data, i, j, 'Comparing')` or write plain Python."
        )

    lowered_action = action.lower()
    if swapping or "swap" in lowered_action or "writ" in lowered_action:
        counters["swaps"] += 1
        counters["accesses"] += max(2, len(swapping) * 2)
    elif comparing or "compar" in lowered_action:
        counters["comparisons"] += 1
        counters["accesses"] += max(2, len(comparing))

    return SortStep(
        step=step,
        array=arr,
        comparing=comparing,
        swapping=swapping,
        sorted_indices=sorted_indices,
        pivot=pivot,
        action=action,
        comparisons=counters["comparisons"],
        swaps=counters["swaps"],
        accesses=counters["accesses"],
        active_line=active_line,
    ).to_dict()


def _select_target_function(namespace: dict[str, Any]) -> Any:
    if callable(namespace.get("custom_sort")):
        return namespace["custom_sort"]
    # Prefer the last top-level function or first non-helper sorting/search candidate
    candidates = [
        obj
        for name, obj in namespace.items()
        if not name.startswith("_") and callable(obj) and name not in _SAFE_BUILTINS
    ]
    if not candidates:
        raise SandboxValidationError("Could not find a callable function in your code.")
    for fn in candidates:
        if any(k in fn.__name__.lower() for k in ("sort", "search", "algo", "main")):
            return fn
    return candidates[0]


def _invoke_with_matched_args(target_fn: Any, arr: Any, raw_data: list[int]) -> Any:
    sig = inspect.signature(target_fn)
    required = [
        p
        for p in sig.parameters.values()
        if p.default is inspect.Parameter.empty
        and p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    if len(required) <= 1:
        return target_fn(arr)
    if len(required) == 2:
        # Handle 2-argument search functions like binary_search(arr, target);
        # choose a near-tail element so both linear and binary search exercise realistic depth.
        target_val = raw_data[max(0, len(raw_data) - 2)] if raw_data else 0
        return target_fn(arr, target_val)
    if len(required) == 3:
        # Handle recursive range signatures like quick_sort(arr, low, high)
        return target_fn(arr, 0, len(raw_data) - 1)
    raise SandboxValidationError(
        f"Function '{target_fn.__name__}' expects {len(required)} required arguments; expected 1-3."
    )


def compile_custom_generator(
    code: str,
    data: list[int],
    *,
    max_steps: int = DEFAULT_MAX_STEPS,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> Iterator[dict[str, Any]]:
    """Compile validated user code (yield generator OR plain Python) into a SortStep iterator."""
    tree = validate_custom_code(code)
    is_yield_mode = has_yield_statements(tree)
    arr_copy = list(data)

    if is_yield_mode:
        tagged_tree = _YieldTagger().visit(copy.deepcopy(tree))
        ast.fix_missing_locations(tagged_tree)
        compiled = compile(tagged_tree, "<custom_algorithm>", "exec")

        def __tag_yield__(lineno: int, val: Any) -> dict[str, Any]:
            return {"__tagged__": True, "line": lineno, "value": val}

        namespace: dict[str, Any] = {
            "__builtins__": dict(_SAFE_BUILTINS),
            "__tag_yield__": __tag_yield__,
        }
        try:
            exec(compiled, namespace, namespace)  # noqa: S102 — AST & builtins strictly sandboxed
        except Exception as exc:
            raise SandboxExecutionError(f"Failed to load custom code: {exc}") from exc

        target_fn = _select_target_function(namespace)
        if not inspect.isgeneratorfunction(target_fn):
            raise SandboxValidationError("Generator function must use `yield`.")

        def _safe_yield_runner() -> Iterator[dict[str, Any]]:
            yield SortStep(
                step=0,
                array=list(arr_copy),
                action="Initialized Custom Yield Generator",
            ).to_dict()

            counters = {"comparisons": 0, "swaps": 0, "accesses": 0}
            active_elapsed = 0.0
            gen = _invoke_with_matched_args(target_fn, list(arr_copy), arr_copy)
            step = 0
            last_arr = list(arr_copy)

            try:
                while True:
                    step_start = time.monotonic()
                    try:
                        raw = next(gen)
                    except StopIteration:
                        break
                    finally:
                        active_elapsed += time.monotonic() - step_start

                    step += 1
                    if step > max_steps:
                        raise SandboxExecutionError(
                            f"Step limit ({max_steps}) exceeded. Check for infinite loops."
                        )
                    if active_elapsed > timeout_seconds:
                        raise SandboxExecutionError(
                            f"Execution exceeded {timeout_seconds:.1f}s active compute budget."
                        )
                    snap = _normalize_yield(raw, step, counters)
                    last_arr = snap["array"]
                    yield snap
            except SandboxExecutionError:
                raise
            except Exception as exc:
                raise SandboxExecutionError(f"Runtime error in custom code: {exc}") from exc

            yield SortStep(
                step=step + 1,
                array=last_arr,
                sorted_indices=list(range(len(last_arr))),
                action="Sorted",
                comparisons=counters["comparisons"],
                swaps=counters["swaps"],
                accesses=counters["accesses"],
            ).to_dict()

        return _safe_yield_runner()

    # Plain Python Auto-Instrumentation Mode (no explicit yield needed)
    inst_tree = _AutoInstrumentTransformer().visit(copy.deepcopy(tree))
    ast.fix_missing_locations(inst_tree)
    compiled = compile(inst_tree, "<custom_algorithm>", "exec")

    tracker = _ExecutionTracker(
        arr_copy,
        max_steps=max_steps,
        timeout_seconds=timeout_seconds,
    )
    tracked_arr = TrackedList(arr_copy, tracker)
    tracker.root_list = tracked_arr

    namespace = {
        "__builtins__": dict(_SAFE_BUILTINS),
        "__trace_cond__": tracker.record_cond,
        "__trace_stmt__": tracker.record_stmt,
        "__trace_return__": tracker.record_return,
    }

    try:
        exec(compiled, namespace, namespace)  # noqa: S102 — AST & builtins strictly sandboxed
        target_fn = _select_target_function(namespace)
        result = _invoke_with_matched_args(target_fn, tracked_arr, arr_copy)
    except SandboxExecutionError:
        raise
    except Exception as exc:
        raise SandboxExecutionError(f"Runtime error in custom code: {exc}") from exc

    # Determine final array & completion state (supports in-place sort, returned list, or search index)
    if isinstance(result, list):
        final_arr = [int(x) for x in result]
    else:
        final_arr = tracker._snapshot_array()

    is_search_result = isinstance(result, int) and not isinstance(result, bool)
    if is_search_result and 0 <= result < len(final_arr):
        final_step = SortStep(
            step=tracker.step + 1,
            array=final_arr,
            sorted_indices=[result],
            action=f"Found target at index {result}",
            comparisons=tracker.comparisons,
            swaps=tracker.swaps,
            accesses=tracker.accesses,
        ).to_dict()
    else:
        final_step = SortStep(
            step=tracker.step + 1,
            array=final_arr,
            sorted_indices=list(range(len(final_arr))) if final_arr == sorted(arr_copy) else [],
            action="Sorted" if final_arr == sorted(arr_copy) else "Completed",
            comparisons=tracker.comparisons,
            swaps=tracker.swaps,
            accesses=tracker.accesses,
        ).to_dict()

    tracker.steps.append(final_step)
    return iter(tracker.steps)
