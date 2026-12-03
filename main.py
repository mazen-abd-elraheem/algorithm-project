"""FastAPI server exposing the Python Generator Algorithm Visualizer and WebSocket Time-Travel API."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from engine.analyzer import analyze_custom_code
from engine.pathfinding import PATHFINDING_ALGORITHMS, PATHFINDING_METADATA, Coord, generate_maze
from engine.sandbox import (
    DEFAULT_CUSTOM_TEMPLATE,
    SandboxExecutionError,
    SandboxValidationError,
    compile_custom_generator,
)
from engine.session import ComparisonSession, LazyHistorySession
from engine.sorting import SORTING_ALGORITHMS, SORTING_METADATA

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="AlgoPulse — Generator-Driven Algorithm Visualizer",
    version="1.0.0",
    description="Python generator-based algorithm visualizer with O(1) time-travel, side-by-side comparison, pathfinding grid, sonification, and AST-sandboxed custom code execution.",
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class MazeRequest(BaseModel):
    rows: int = Field(default=20, ge=8, le=45)
    cols: int = Field(default=36, ge=10, le=70)
    start: tuple[int, int] = (2, 2)
    end: tuple[int, int] = (17, 33)
    density: float = Field(default=0.28, ge=0.05, le=0.55)
    seed: int | None = None


class CustomCodeValidateRequest(BaseModel):
    code: str


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/algorithms")
async def get_algorithms() -> dict[str, Any]:
    return {
        "sorting": [m.to_dict() for m in SORTING_METADATA],
        "pathfinding": [m.to_dict() for m in PATHFINDING_METADATA],
        "custom_template": DEFAULT_CUSTOM_TEMPLATE,
    }


@app.post("/api/maze")
async def create_maze(req: MazeRequest) -> dict[str, Any]:
    sr = max(0, min(req.rows - 1, req.start[0]))
    sc = max(0, min(req.cols - 1, req.start[1]))
    er = max(0, min(req.rows - 1, req.end[0]))
    ec = max(0, min(req.cols - 1, req.end[1]))
    walls = generate_maze(req.rows, req.cols, (sr, sc), (er, ec), density=req.density, seed=req.seed)
    return {"walls": walls}


@app.post("/api/custom/validate")
async def validate_custom(req: CustomCodeValidateRequest) -> dict[str, Any]:
    try:
        analysis = analyze_custom_code(req.code, run_empirical=False)
        return {"valid": True, "error": None, "analysis": analysis}
    except SandboxValidationError as exc:
        return {"valid": False, "error": str(exc), "analysis": None}


@app.post("/api/custom/analyze")
async def analyze_custom(req: CustomCodeValidateRequest) -> dict[str, Any]:
    try:
        analysis = analyze_custom_code(req.code, run_empirical=True)
        return {"valid": True, "error": None, "analysis": analysis}
    except (SandboxValidationError, SandboxExecutionError) as exc:
        return {"valid": False, "error": str(exc), "analysis": None}


def _sanitize_array(raw_array: Any, max_len: int = 160) -> list[int]:
    if not isinstance(raw_array, list) or not raw_array:
        raise ValueError("Array must be a non-empty list of integers.")
    if len(raw_array) > max_len:
        raise ValueError(f"Array length cannot exceed {max_len} elements.")
    return [int(x) for x in raw_array]


def _sanitize_coord(raw: Any, rows: int, cols: int, default: Coord) -> Coord:
    if isinstance(raw, (list, tuple)) and len(raw) == 2:
        r = max(0, min(rows - 1, int(raw[0])))
        c = max(0, min(cols - 1, int(raw[1])))
        return (r, c)
    return default


@app.websocket("/ws/session")
async def visualizer_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    session: LazyHistorySession | ComparisonSession | None = None
    mode = "sort"
    last_analysis: dict[str, Any] | None = None

    async def send_state(include_analysis: bool = False) -> None:
        if session is None:
            return
        payload: dict[str, Any] = {
            "type": "state",
            "mode": mode,
            "state": session.current(),
            "meta": session.meta(),
        }
        if include_analysis and last_analysis is not None:
            payload["analysis"] = last_analysis
        await websocket.send_json(payload)

    try:
        while True:
            msg = await websocket.receive_json()
            msg_type = msg.get("type")

            try:
                if msg_type == "init_sort":
                    algo_id = str(msg.get("algorithm", "bubble"))
                    if algo_id not in SORTING_ALGORITHMS:
                        raise ValueError(f"Unknown sorting algorithm: {algo_id}")
                    arr = _sanitize_array(msg.get("array"))
                    session = LazyHistorySession(SORTING_ALGORITHMS[algo_id](arr))
                    mode = "sort"
                    await send_state()

                elif msg_type == "init_compare":
                    left_id = str(msg.get("left_algorithm", "bubble"))
                    right_id = str(msg.get("right_algorithm", "quick"))
                    if left_id not in SORTING_ALGORITHMS or right_id not in SORTING_ALGORITHMS:
                        raise ValueError("Unknown sorting algorithm in comparison.")
                    arr = _sanitize_array(msg.get("array"))
                    session = ComparisonSession(
                        SORTING_ALGORITHMS[left_id](list(arr)),
                        SORTING_ALGORITHMS[right_id](list(arr)),
                    )
                    mode = "compare"
                    await send_state()

                elif msg_type == "init_custom":
                    code = str(msg.get("code", ""))
                    arr = _sanitize_array(msg.get("array"))
                    last_analysis = analyze_custom_code(code, run_empirical=True)
                    if last_analysis["algorithm_id"] == "binary_search":
                        arr = sorted(arr)
                    gen = compile_custom_generator(code, arr)
                    session = LazyHistorySession(gen)
                    mode = "custom"
                    await send_state(include_analysis=True)

                elif msg_type == "init_grid":
                    algo_id = str(msg.get("algorithm", "astar"))
                    if algo_id not in PATHFINDING_ALGORITHMS:
                        raise ValueError(f"Unknown pathfinding algorithm: {algo_id}")
                    rows = max(6, min(45, int(msg.get("rows", 20))))
                    cols = max(8, min(70, int(msg.get("cols", 36))))
                    start = _sanitize_coord(msg.get("start"), rows, cols, (2, 2))
                    end = _sanitize_coord(msg.get("end"), rows, cols, (rows - 3, cols - 3))
                    raw_walls = msg.get("walls", [])
                    walls: set[Coord] = set()
                    if isinstance(raw_walls, list):
                        for item in raw_walls:
                            if isinstance(item, (list, tuple)) and len(item) == 2:
                                coord = (int(item[0]), int(item[1]))
                                if coord not in (start, end) and 0 <= coord[0] < rows and 0 <= coord[1] < cols:
                                    walls.add(coord)
                    session = LazyHistorySession(
                        PATHFINDING_ALGORITHMS[algo_id](rows, cols, walls, start, end)
                    )
                    mode = "grid"
                    await send_state()

                elif msg_type == "step_forward":
                    if session is None:
                        raise ValueError("No active session. Initialize an algorithm first.")
                    count = max(1, min(100, int(msg.get("count", 1))))
                    for _ in range(count):
                        session.step_forward()
                    await send_state()

                elif msg_type == "step_backward":
                    if session is None:
                        raise ValueError("No active session.")
                    count = max(1, min(100, int(msg.get("count", 1))))
                    for _ in range(count):
                        session.step_backward()
                    await send_state()

                elif msg_type == "seek":
                    if session is None:
                        raise ValueError("No active session.")
                    index = int(msg.get("index", 0))
                    session.seek(index)
                    await send_state()

                elif msg_type == "reset":
                    if session is None:
                        raise ValueError("No active session.")
                    session.reset()
                    await send_state()

                elif msg_type == "run_to_end":
                    if isinstance(session, LazyHistorySession):
                        session.run_to_end()
                        await send_state()
                    elif isinstance(session, ComparisonSession):
                        session.left.run_to_end()
                        session.right.run_to_end()
                        await send_state()

                else:
                    await websocket.send_json(
                        {"type": "error", "message": f"Unsupported command: {msg_type}"}
                    )

            except (SandboxValidationError, SandboxExecutionError, ValueError) as exc:
                await websocket.send_json({"type": "error", "message": str(exc)})

    except WebSocketDisconnect:
        return

