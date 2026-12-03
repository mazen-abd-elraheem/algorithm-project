/**
 * Interactive HiDPI Pathfinding Grid Canvas Renderer
 */

const GRID_COLORS = {
  cellBg: '#FFFFFF',
  cellBorder: '#E2E8F0',
  wall: '#0A192F',
  start: '#2563EB',
  end: '#EF4444',
  frontier: '#F59E0B',
  visited: '#BFDBFE',
  current: '#6366F1',
  path: '#10B981',
};

export class GridCanvasRenderer {
  constructor(canvas, { rows = 20, cols = 36, onGridMutated } = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.rows = rows;
    this.cols = cols;
    this.start = [2, 2];
    this.end = [rows - 3, cols - 3];
    this.walls = new Set();
    this.tool = 'wall'; // 'wall' | 'erase' | 'start' | 'end'
    this.onGridMutated = onGridMutated;
    this.lastState = null;
    this._isDrawing = false;

    this._layout = { offsetX: 0, offsetY: 0, cellSize: 16 };
    this._bindPointerEvents();

    this._ro = new ResizeObserver(() => this.render(this.lastState));
    if (canvas.parentElement) {
      this._ro.observe(canvas.parentElement);
    }
  }

  setTool(tool) {
    this.tool = tool;
  }

  setWalls(wallList) {
    this.walls.clear();
    for (const [r, c] of wallList || []) {
      const key = `${r},${c}`;
      if (key !== `${this.start[0]},${this.start[1]}` && key !== `${this.end[0]},${this.end[1]}`) {
        this.walls.add(key);
      }
    }
    this.render(this.lastState);
  }

  getWallsArray() {
    return Array.from(this.walls).map((k) => k.split(',').map(Number));
  }

  clearWalls() {
    this.walls.clear();
    this.lastState = null;
    this.render(null);
    this.onGridMutated?.();
  }

  _resize() {
    const parent = this.canvas.parentElement;
    const width = Math.max(280, parent ? parent.clientWidth : this.canvas.clientWidth || 720);
    const height = Math.max(220, parent ? parent.clientHeight : this.canvas.clientHeight || 360);
    const dpr = window.devicePixelRatio || 1;
    this.canvas.width = Math.floor(width * dpr);
    this.canvas.height = Math.floor(height * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const pad = 12;
    const cellSize = Math.floor(
      Math.min((width - pad * 2) / this.cols, (height - pad * 2) / this.rows),
    );
    const gridW = cellSize * this.cols;
    const gridH = cellSize * this.rows;
    this._layout = {
      width,
      height,
      cellSize,
      offsetX: Math.floor((width - gridW) / 2),
      offsetY: Math.floor((height - gridH) / 2),
    };
    return this._layout;
  }

  _cellFromEvent(evt) {
    const rect = this.canvas.getBoundingClientRect();
    const x = evt.clientX - rect.left;
    const y = evt.clientY - rect.top;
    const { offsetX, offsetY, cellSize } = this._layout;
    const c = Math.floor((x - offsetX) / cellSize);
    const r = Math.floor((y - offsetY) / cellSize);
    if (r >= 0 && r < this.rows && c >= 0 && c < this.cols) {
      return [r, c];
    }
    return null;
  }

  _applyTool(cell) {
    if (!cell) return false;
    const [r, c] = cell;
    const key = `${r},${c}`;
    const startKey = `${this.start[0]},${this.start[1]}`;
    const endKey = `${this.end[0]},${this.end[1]}`;

    if (this.tool === 'wall') {
      if (key === startKey || key === endKey || this.walls.has(key)) return false;
      this.walls.add(key);
      return true;
    }
    if (this.tool === 'erase') {
      if (!this.walls.has(key)) return false;
      this.walls.delete(key);
      return true;
    }
    if (this.tool === 'start') {
      if (key === endKey || key === startKey) return false;
      this.walls.delete(key);
      this.start = [r, c];
      return true;
    }
    if (this.tool === 'end') {
      if (key === startKey || key === endKey) return false;
      this.walls.delete(key);
      this.end = [r, c];
      return true;
    }
    return false;
  }

  _bindPointerEvents() {
    this.canvas.addEventListener('pointerdown', (e) => {
      this._isDrawing = true;
      const cell = this._cellFromEvent(e);
      if (this._applyTool(cell)) {
        this.lastState = null;
        this.render(null);
      }
    });

    this.canvas.addEventListener('pointermove', (e) => {
      if (!this._isDrawing) return;
      const cell = this._cellFromEvent(e);
      if (this._applyTool(cell)) {
        this.lastState = null;
        this.render(null);
      }
    });

    window.addEventListener('pointerup', () => {
      if (this._isDrawing) {
        this._isDrawing = false;
        this.onGridMutated?.();
      }
    });
  }

  render(state) {
    this.lastState = state;
    const { width, height, cellSize, offsetX, offsetY } = this._resize();
    const ctx = this.ctx;
    ctx.clearRect(0, 0, width, height);

    const openSet = new Set((state?.open_set || []).map(([r, c]) => `${r},${c}`));
    const closedSet = new Set((state?.closed_set || []).map(([r, c]) => `${r},${c}`));
    const pathSet = new Set((state?.path || []).map(([r, c]) => `${r},${c}`));
    const currKey = state?.current ? `${state.current[0]},${state.current[1]}` : null;
    const startKey = `${this.start[0]},${this.start[1]}`;
    const endKey = `${this.end[0]},${this.end[1]}`;

    for (let r = 0; r < this.rows; r++) {
      for (let c = 0; c < this.cols; c++) {
        const key = `${r},${c}`;
        const x = offsetX + c * cellSize;
        const y = offsetY + r * cellSize;

        let fill = GRID_COLORS.cellBg;
        if (this.walls.has(key)) fill = GRID_COLORS.wall;
        else if (key === startKey) fill = GRID_COLORS.start;
        else if (key === endKey) fill = GRID_COLORS.end;
        else if (pathSet.has(key)) fill = GRID_COLORS.path;
        else if (key === currKey) fill = GRID_COLORS.current;
        else if (openSet.has(key)) fill = GRID_COLORS.frontier;
        else if (closedSet.has(key)) fill = GRID_COLORS.visited;

        ctx.fillStyle = fill;
        ctx.fillRect(x + 0.5, y + 0.5, cellSize - 1, cellSize - 1);

        ctx.strokeStyle = GRID_COLORS.cellBorder;
        ctx.lineWidth = 1;
        ctx.strokeRect(x + 0.5, y + 0.5, cellSize - 1, cellSize - 1);

        if (key === startKey || key === endKey) {
          ctx.fillStyle = '#FFFFFF';
          ctx.font = `700 ${Math.max(9, Math.floor(cellSize * 0.52))}px "JetBrains Mono", monospace`;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(key === startKey ? 'S' : 'T', x + cellSize / 2, y + cellSize / 2);
        }
      }
    }

    // Draw smooth emerald centerline along discovered path
    if (state?.path?.length > 1) {
      ctx.save();
      ctx.strokeStyle = '#065F46';
      ctx.lineWidth = Math.max(2.5, cellSize * 0.22);
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      ctx.beginPath();
      state.path.forEach(([r, c], idx) => {
        const cx = offsetX + c * cellSize + cellSize / 2;
        const cy = offsetY + r * cellSize + cellSize / 2;
        if (idx === 0) ctx.moveTo(cx, cy);
        else ctx.lineTo(cx, cy);
      });
      ctx.stroke();
      ctx.restore();
    }
  }
}
