# AlgoPulse: Python Generator Algorithm Visualizer

An interactive algorithm visualization studio built with Python `yield` generators, FastAPI WebSockets, and a responsive Navy Blue and White HTML5 Canvas interface.

## Core Architecture

- **Generator Engine (`engine/sorting.py`, `engine/pathfinding.py`)**: Algorithms pause at each comparison, swap, or frontier expansion via `yield`, emitting immutable snapshots with live operation counters.
- **O(1) Time-Travel Cache (`engine/session.py`)**: `LazyHistorySession` consumes generators on demand and caches visited frames into a history list for instant Step Backward, Step Forward, and timeline scrubbing.
- **AST Auto-Instrumentation and Sandbox (`engine/sandbox.py`)**: Run either explicit `yield` generators or plain Python sorting and search code without `yield`; a `TrackedList` proxy and AST transformer record reads, writes, comparisons, and active line numbers safely.
- **Algorithm Detector and Big-O Analyzer (`engine/analyzer.py`)**: Detects classic algorithms via AST structural fingerprints, derives static Time (Best, Average, Worst) and Space complexity, and runs empirical scaling probes across `N = [8, 16, 32, 64]`.
- **Web Audio Sonification (`static/js/audio.js`)**: Maps element values to harmonic pitches with smooth gain envelopes and waveform selection.

## Included Algorithms

- **Sorting (Bars and Sized Bubbles)**: Bubble Sort, Selection Sort, Insertion Sort, Merge Sort, Quick Sort, Heap Sort
- **Side-by-Side Comparison**: Run two sorting algorithms simultaneously on identical cloned arrays
- **Pathfinding Grid**: A* Search, Dijkstra's Algorithm, Breadth-First Search (BFS), Depth-First Search (DFS) with interactive wall drawing and maze generation
- **Custom Python Sandbox**: Live AST validation, algorithm detection, Big-O calculation, and line-by-line execution trace

## Running Locally

```bash
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Open `http://127.0.0.1:8000` in your browser.

## Running Tests

```bash
pytest -v
```
