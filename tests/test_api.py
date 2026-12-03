"""Integration tests for FastAPI REST endpoints and WebSocket time-travel session."""

from __future__ import annotations

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_rest_endpoints() -> None:
    assert client.get("/api/health").json() == {"status": "ok"}

    home = client.get("/")
    assert home.status_code == 200
    assert "AlgoPulse" in home.text

    algos = client.get("/api/algorithms").json()
    assert len(algos["sorting"]) == 6
    assert len(algos["pathfinding"]) == 4

    maze = client.post("/api/maze", json={"rows": 12, "cols": 16, "start": [1, 1], "end": [10, 14]}).json()
    assert isinstance(maze["walls"], list)

    ok_val = client.post(
        "/api/custom/validate",
        json={"code": "def custom_sort(d):\n  yield d, 0, 1, 'Comparing'\n"},
    ).json()
    assert ok_val["valid"] is True
    assert ok_val["analysis"]["instrumentation_mode"] == "yield"

    analyzed = client.post(
        "/api/custom/analyze",
        json={
            "code": (
                "def sort_arr(a):\n"
                "  for i in range(len(a)):\n"
                "    for j in range(0, len(a) - i - 1):\n"
                "      if a[j] > a[j + 1]:\n"
                "        a[j], a[j + 1] = a[j + 1], a[j]\n"
                "  return a\n"
            )
        },
    ).json()
    assert analyzed["valid"] is True
    assert analyzed["analysis"]["detected_algorithm"] == "Bubble Sort"
    assert analyzed["analysis"]["time_complexity"] == "O(N²)"

    bad_val = client.post("/api/custom/validate", json={"code": "import os\ndef f(d): pass"}).json()
    assert bad_val["valid"] is False


def test_websocket_sort_and_time_travel() -> None:
    with client.websocket_connect("/ws/session") as ws:
        ws.send_json({"type": "init_sort", "algorithm": "quick", "array": [5, 2, 8, 1, 4]})
        msg0 = ws.receive_json()
        assert msg0["type"] == "state"
        assert msg0["state"]["step"] == 0

        ws.send_json({"type": "step_forward", "count": 3})
        msg3 = ws.receive_json()
        assert msg3["meta"]["cursor"] == 3

        ws.send_json({"type": "step_backward", "count": 1})
        msg2 = ws.receive_json()
        assert msg2["meta"]["cursor"] == 2

        ws.send_json({"type": "run_to_end"})
        end_msg = ws.receive_json()
        assert end_msg["state"]["array"] == [1, 2, 4, 5, 8]
        assert end_msg["meta"]["exhausted"] is True


def test_websocket_compare_and_grid_modes() -> None:
    with client.websocket_connect("/ws/session") as ws:
        ws.send_json(
            {
                "type": "init_compare",
                "left_algorithm": "bubble",
                "right_algorithm": "merge",
                "array": [6, 3, 9, 1],
            }
        )
        cmp_msg = ws.receive_json()
        assert cmp_msg["mode"] == "compare"
        assert cmp_msg["state"]["left"]["array"] == [6, 3, 9, 1]
        assert cmp_msg["state"]["right"]["array"] == [6, 3, 9, 1]

        ws.send_json(
            {
                "type": "init_grid",
                "algorithm": "astar",
                "rows": 8,
                "cols": 8,
                "walls": [[1, 1]],
                "start": [0, 0],
                "end": [5, 5],
            }
        )
        grid_msg = ws.receive_json()
        assert grid_msg["mode"] == "grid"
        ws.send_json({"type": "run_to_end"})
        grid_end = ws.receive_json()
        assert grid_end["state"]["found"] is True


def test_websocket_custom_auto_detection_and_complexity() -> None:
    plain_code = """
def my_sort(arr):
    for i in range(1, len(arr)):
        key = arr[i]
        j = i - 1
        while j >= 0 and arr[j] > key:
            arr[j + 1] = arr[j]
            j -= 1
        arr[j + 1] = key
    return arr
"""
    with client.websocket_connect("/ws/session") as ws:
        ws.send_json({"type": "init_custom", "code": plain_code, "array": [7, 2, 5, 1, 3]})
        init_msg = ws.receive_json()
        assert init_msg["mode"] == "custom"
        assert init_msg["analysis"]["detected_algorithm"] == "Insertion Sort"
        assert init_msg["analysis"]["time_complexity"] == "O(N²)"
        assert init_msg["analysis"]["instrumentation_mode"] == "auto"

        ws.send_json({"type": "step_forward", "count": 2})
        step_msg = ws.receive_json()
        assert step_msg["state"]["active_line"] is not None

        ws.send_json({"type": "run_to_end"})
        done_msg = ws.receive_json()
        assert done_msg["state"]["array"] == [1, 2, 3, 5, 7]


