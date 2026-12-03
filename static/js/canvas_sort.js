/**
 * HiDPI 60fps Canvas Renderer for Sorting Arrays (Bars & Sized Circular Bubbles)
 */

const COLORS = {
  navy900: '#0A192F',
  normalTop: '#2563EB',
  normalBot: '#1E3A8A',
  comparing: '#F59E0B',
  swapping: '#EF4444',
  pivot: '#6366F1',
  sorted: '#10B981',
  gridLine: 'rgba(15, 23, 42, 0.05)',
  label: '#0A192F',
};

export class SortCanvasRenderer {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.shape = 'bars'; // 'bars' | 'bubbles'
    this.lastState = null;

    this._ro = new ResizeObserver(() => {
      if (this.lastState) this.render(this.lastState);
    });
    if (canvas.parentElement) {
      this._ro.observe(canvas.parentElement);
    }
  }

  setShape(shape) {
    this.shape = shape === 'bubbles' ? 'bubbles' : 'bars';
    if (this.lastState) this.render(this.lastState);
  }

  _resize() {
    const parent = this.canvas.parentElement;
    const width = Math.max(240, parent ? parent.clientWidth : this.canvas.clientWidth || 640);
    const height = Math.max(200, parent ? parent.clientHeight : this.canvas.clientHeight || 340);
    const dpr = window.devicePixelRatio || 1;
    this.canvas.width = Math.floor(width * dpr);
    this.canvas.height = Math.floor(height * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { width, height };
  }

  _colorForIndex(idx, state) {
    if (state.swapping && state.swapping.includes(idx)) return COLORS.swapping;
    if (state.comparing && state.comparing.includes(idx)) return COLORS.comparing;
    if (state.pivot === idx) return COLORS.pivot;
    if (state.sorted_indices && state.sorted_indices.includes(idx)) return COLORS.sorted;
    return null;
  }

  render(state) {
    this.lastState = state;
    const { width, height } = this._resize();
    const ctx = this.ctx;
    ctx.clearRect(0, 0, width, height);

    // Subtle crisp horizontal guide lines
    ctx.strokeStyle = COLORS.gridLine;
    ctx.lineWidth = 1;
    for (let i = 1; i <= 4; i++) {
      const y = Math.round((height / 5) * i) + 0.5;
      ctx.beginPath();
      ctx.moveTo(16, y);
      ctx.lineTo(width - 16, y);
      ctx.stroke();
    }

    const arr = state?.array || [];
    if (!arr.length) return;

    const maxVal = Math.max(...arr, 1);
    if (this.shape === 'bubbles') {
      this._renderBubbles(ctx, width, height, arr, maxVal, state);
    } else {
      this._renderBars(ctx, width, height, arr, maxVal, state);
    }
  }

  _renderBars(ctx, width, height, arr, maxVal, state) {
    const padX = 20;
    const padTop = 24;
    const padBottom = arr.length <= 32 ? 26 : 14;
    const usableW = width - padX * 2;
    const usableH = height - padTop - padBottom;
    const n = arr.length;
    const gap = n > 60 ? 1.5 : n > 30 ? 3 : 5;
    const barW = Math.max(2, (usableW - gap * (n - 1)) / n);
    const radius = Math.min(6, barW * 0.4);

    for (let i = 0; i < n; i++) {
      const val = arr[i];
      const barH = Math.max(8, (val / maxVal) * usableH);
      const x = padX + i * (barW + gap);
      const y = height - padBottom - barH;

      const semantic = this._colorForIndex(i, state);
      if (semantic) {
        ctx.fillStyle = semantic;
        if (state.swapping?.includes(i) || state.comparing?.includes(i)) {
          ctx.shadowColor = semantic;
          ctx.shadowBlur = 10;
        }
      } else {
        const grad = ctx.createLinearGradient(x, y, x, y + barH);
        grad.addColorStop(0, COLORS.normalTop);
        grad.addColorStop(1, COLORS.normalBot);
        ctx.fillStyle = grad;
        ctx.shadowBlur = 0;
      }

      this._roundTopRect(ctx, x, y, barW, barH, radius);
      ctx.fill();
      ctx.shadowBlur = 0;

      if (n <= 32) {
        ctx.fillStyle = COLORS.label;
        ctx.font = '600 10.5px "JetBrains Mono", monospace';
        ctx.textAlign = 'center';
        ctx.fillText(String(val), x + barW / 2, height - 8);
      }
    }
  }

  _renderBubbles(ctx, width, height, arr, maxVal, state) {
    const padX = 24;
    const usableW = width - padX * 2;
    const n = arr.length;
    const slotW = usableW / n;
    const maxR = Math.max(5, Math.min(28, slotW * 0.46));
    const minR = Math.max(3, maxR * 0.28);

    // Baseline rail
    const baselineY = height * 0.84;
    ctx.strokeStyle = 'rgba(10, 25, 47, 0.08)';
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(padX, baselineY);
    ctx.lineTo(width - padX, baselineY);
    ctx.stroke();

    for (let i = 0; i < n; i++) {
      const val = arr[i];
      const ratio = val / maxVal;
      const r = minR + ratio * (maxR - minR);
      const cx = padX + i * slotW + slotW / 2;
      const cy = baselineY - ratio * (height * 0.56) - r;

      const semantic = this._colorForIndex(i, state);
      const fill = semantic || COLORS.normalTop;

      ctx.save();
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.fillStyle = fill;
      if (semantic && (state.swapping?.includes(i) || state.comparing?.includes(i))) {
        ctx.shadowColor = fill;
        ctx.shadowBlur = 14;
      } else {
        ctx.shadowColor = 'rgba(10, 25, 47, 0.14)';
        ctx.shadowBlur = 6;
        ctx.shadowOffsetY = 3;
      }
      ctx.fill();
      ctx.restore();

      // Subtle glossy rim
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.55)';
      ctx.lineWidth = 1.25;
      ctx.beginPath();
      ctx.arc(cx, cy, Math.max(1, r - 0.75), 0, Math.PI * 2);
      ctx.stroke();

      if (n <= 28 && r >= 11) {
        ctx.fillStyle = '#FFFFFF';
        ctx.font = '700 10px "JetBrains Mono", monospace';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(String(val), cx, cy);
      }
    }
  }

  _roundTopRect(ctx, x, y, w, h, r) {
    const cr = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x, y + h);
    ctx.lineTo(x, y + cr);
    ctx.quadraticCurveTo(x, y, x + cr, y);
    ctx.lineTo(x + w - cr, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + cr);
    ctx.lineTo(x + w, y + h);
    ctx.closePath();
  }
}
