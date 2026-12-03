/**
 * AlgoPulse Main Studio Controller
 * Connects FastAPI WebSocket Time-Travel Engine to HiDPI Canvases, Audio, and VCR Controls.
 */

import { SonificationEngine } from './audio.js';
import { GridCanvasRenderer } from './canvas_grid.js';
import { SortCanvasRenderer } from './canvas_sort.js';
import { CodePanelController } from './code_panel.js';

const MODE_TITLES = {
  sort: [
    'Sorting Studio',
    'Step through Python generators with O(1) history rewind.',
  ],
  compare: [
    'Side-by-Side Comparison',
    'Compare two sorting algorithms on identical cloned arrays.',
  ],
  grid: [
    'Pathfinding Grid',
    'Draw walls or generate mazes, then inspect shortest-path search step by step.',
  ],
  custom: [
    'Custom Python Sandbox',
    'Paste Python sorting or search code to detect steps and Big-O complexity.',
  ],
};

class AlgoPulseApp {
  constructor() {
    this.mode = 'sort';
    this.metadata = { sorting: [], pathfinding: [] };
    this.dataset = [];
    this.playing = false;
    this.delayMs = 35;
    this.timerId = null;
    this.awaitingStep = false;
    this.lastMeta = { cursor: 0, cached_total: 1, exhausted: false };
    this.lastAnalysis = null;

    this.audio = new SonificationEngine();
    this.mainRenderer = new SortCanvasRenderer(document.getElementById('main-sort-canvas'));
    this.leftRenderer = new SortCanvasRenderer(document.getElementById('left-sort-canvas'));
    this.rightRenderer = new SortCanvasRenderer(document.getElementById('right-sort-canvas'));
    this.customRenderer = new SortCanvasRenderer(document.getElementById('custom-sort-canvas'));
    this.gridRenderer = new GridCanvasRenderer(document.getElementById('grid-canvas'), {
      rows: 20,
      cols: 36,
      onGridMutated: () => {
        if (this.mode === 'grid') {
          this.pause();
          this.initActiveSession();
        }
      },
    });

    this.codePanel = new CodePanelController({
      onCompile: () => {
        if (this.mode === 'custom') {
          this.pause();
          this.initActiveSession();
          this.showToast('Analyzed & loaded custom Python algorithm');
        }
      },
      onAnalysis: (analysis) => {
        this.lastAnalysis = analysis;
        if (this.mode === 'custom') {
          this._renderCodeAnalysis(analysis);
        }
      },
    });

    this.ws = null;
    this._bindDOM();
    this._bootstrap();
  }

  _bindDOM() {
    this.els = {
      sidebar: document.getElementById('sidebar'),
      sidebarBackdrop: document.getElementById('sidebar-backdrop'),
      mobileMenuBtn: document.getElementById('mobile-menu-btn'),
      closeSidebarBtn: document.getElementById('close-sidebar-btn'),
      wsStatus: document.getElementById('ws-status'),
      algoSelect: document.getElementById('algo-select'),
      leftAlgoSelect: document.getElementById('left-algo-select'),
      rightAlgoSelect: document.getElementById('right-algo-select'),
      gridAlgoSelect: document.getElementById('grid-algo-select'),
      singleAlgoField: document.getElementById('single-algo-field'),
      compareAlgoFields: document.getElementById('compare-algo-fields'),
      gridAlgoField: document.getElementById('grid-algo-field'),
      sortDatasetFields: document.getElementById('sort-dataset-fields'),
      sizeSlider: document.getElementById('size-slider'),
      sizeReadout: document.getElementById('size-readout'),
      distSelect: document.getElementById('dist-select'),
      shapeBarsBtn: document.getElementById('shape-bars-btn'),
      shapeBubblesBtn: document.getElementById('shape-bubbles-btn'),
      regenBtn: document.getElementById('regen-btn'),
      speedSlider: document.getElementById('speed-slider'),
      speedReadout: document.getElementById('speed-readout'),
      audioToggleBtn: document.getElementById('audio-toggle-btn'),
      waveSelect: document.getElementById('wave-select'),
      traceList: document.getElementById('trace-list'),
      viewTitle: document.getElementById('view-title'),
      viewSubtitle: document.getElementById('view-subtitle'),
      statusDot: document.getElementById('status-dot'),
      statusText: document.getElementById('status-text'),
      metricTime: document.getElementById('metric-time'),
      metricBest: document.getElementById('metric-best'),
      metricSpace: document.getElementById('metric-space'),
      metricStable: document.getElementById('metric-stable'),
      metricLabel1: document.getElementById('metric-label-1'),
      metricStep: document.getElementById('metric-step'),
      metricCached: document.getElementById('metric-cached'),
      metricLabel2: document.getElementById('metric-label-2'),
      metricComparisons: document.getElementById('metric-comparisons'),
      metricLabel3: document.getElementById('metric-label-3'),
      metricSwaps: document.getElementById('metric-swaps'),
      metricLabel4: document.getElementById('metric-label-4'),
      metricAccesses: document.getElementById('metric-accesses'),
      algoBadgeName: document.getElementById('algo-badge-name'),
      algoBadgeDesc: document.getElementById('algo-badge-desc'),
      sortLegend: document.getElementById('sort-legend'),
      gridLegend: document.getElementById('grid-legend'),
      singleSortView: document.getElementById('single-sort-view'),
      compareView: document.getElementById('compare-view'),
      gridView: document.getElementById('grid-view'),
      customView: document.getElementById('custom-view'),
      leftTitle: document.getElementById('left-title'),
      rightTitle: document.getElementById('right-title'),
      leftStats: document.getElementById('left-stats'),
      rightStats: document.getElementById('right-stats'),
      vcrReset: document.getElementById('vcr-reset'),
      vcrBack: document.getElementById('vcr-back'),
      vcrPlay: document.getElementById('vcr-play'),
      playIcon: document.getElementById('play-icon'),
      playLabel: document.getElementById('play-label'),
      vcrForward: document.getElementById('vcr-forward'),
      vcrEnd: document.getElementById('vcr-end'),
      timelineSlider: document.getElementById('timeline-slider'),
      timelineReadout: document.getElementById('timeline-readout'),
      toastStack: document.getElementById('toast-stack'),
      intelAlgo: document.getElementById('intel-algo'),
      intelMode: document.getElementById('intel-mode'),
      intelEmpiricalBadge: document.getElementById('intel-empirical-badge'),
      intelReasons: document.getElementById('intel-reasons'),
      intelSamples: document.getElementById('intel-samples'),
    };

    // Mobile drawer
    const closeDrawer = () => {
      this.els.sidebar.classList.remove('open');
      this.els.sidebarBackdrop.classList.remove('visible');
      this.els.closeSidebarBtn.classList.add('hidden');
    };
    this.els.mobileMenuBtn.addEventListener('click', () => {
      this.els.sidebar.classList.add('open');
      this.els.sidebarBackdrop.classList.add('visible');
      this.els.closeSidebarBtn.classList.remove('hidden');
    });
    this.els.closeSidebarBtn.addEventListener('click', closeDrawer);
    this.els.sidebarBackdrop.addEventListener('click', closeDrawer);

    // Mode tabs
    document.querySelectorAll('.mode-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.setMode(btn.dataset.mode);
        closeDrawer();
      });
    });

    // Algorithm selectors
    this.els.algoSelect.addEventListener('change', () => {
      this.pause();
      this._updateAlgorithmHUD();
      this.initActiveSession();
    });
    this.els.leftAlgoSelect.addEventListener('change', () => {
      this.pause();
      this._updateAlgorithmHUD();
      this.initActiveSession();
    });
    this.els.rightAlgoSelect.addEventListener('change', () => {
      this.pause();
      this._updateAlgorithmHUD();
      this.initActiveSession();
    });
    this.els.gridAlgoSelect.addEventListener('change', () => {
      this.pause();
      this._updateAlgorithmHUD();
      this.initActiveSession();
    });

    // Dataset controls
    this.els.sizeSlider.addEventListener('input', () => {
      this.els.sizeReadout.textContent = this.els.sizeSlider.value;
    });
    this.els.sizeSlider.addEventListener('change', () => {
      this.pause();
      this._generateDataset();
      this.initActiveSession();
    });
    this.els.distSelect.addEventListener('change', () => {
      this.pause();
      this._generateDataset();
      this.initActiveSession();
    });
    this.els.regenBtn.addEventListener('click', () => {
      this.pause();
      this._generateDataset();
      this.initActiveSession();
      this.showToast('Generated fresh dataset');
    });

    // Bars vs Bubbles toggle
    this.els.shapeBarsBtn.addEventListener('click', () => {
      this.els.shapeBarsBtn.classList.add('active');
      this.els.shapeBubblesBtn.classList.remove('active');
      [this.mainRenderer, this.leftRenderer, this.rightRenderer, this.customRenderer].forEach((r) =>
        r.setShape('bars'),
      );
    });
    this.els.shapeBubblesBtn.addEventListener('click', () => {
      this.els.shapeBubblesBtn.classList.add('active');
      this.els.shapeBarsBtn.classList.remove('active');
      [this.mainRenderer, this.leftRenderer, this.rightRenderer, this.customRenderer].forEach((r) =>
        r.setShape('bubbles'),
      );
    });

    // Speed & Audio
    this.els.speedSlider.addEventListener('input', () => {
      this.delayMs = Number(this.els.speedSlider.value);
      this.els.speedReadout.textContent = `${this.delayMs} ms`;
    });
    this.els.audioToggleBtn.addEventListener('click', () => {
      const next = !this.audio.enabled;
      this.audio.setEnabled(next);
      this.els.audioToggleBtn.textContent = next ? 'ON' : 'OFF';
      this.els.audioToggleBtn.classList.toggle('active', next);
    });
    this.els.waveSelect.addEventListener('change', () => {
      this.audio.setWaveform(this.els.waveSelect.value);
    });

    // Grid toolbar
    document.querySelectorAll('[data-grid-tool]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('[data-grid-tool]').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        this.gridRenderer.setTool(btn.dataset.gridTool);
      });
    });

    document.getElementById('maze-btn')?.addEventListener('click', async () => {
      this.pause();
      try {
        const res = await fetch('/api/maze', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            rows: this.gridRenderer.rows,
            cols: this.gridRenderer.cols,
            start: this.gridRenderer.start,
            end: this.gridRenderer.end,
            density: 0.28,
          }),
        });
        const data = await res.json();
        this.gridRenderer.setWalls(data.walls);
        this.initActiveSession();
        this.showToast('Generated maze obstacles');
      } catch {
        this.showToast('Failed to generate maze', true);
      }
    });

    document.getElementById('clear-walls-btn')?.addEventListener('click', () => {
      this.pause();
      this.gridRenderer.clearWalls();
      this.showToast('Cleared grid walls');
    });

    // VCR Time-Travel Controls
    this.els.vcrReset.addEventListener('click', () => {
      this.pause();
      this._send({ type: 'reset' });
    });
    this.els.vcrBack.addEventListener('click', () => {
      this.pause();
      this._send({ type: 'step_backward', count: 1 });
    });
    this.els.vcrPlay.addEventListener('click', () => {
      if (this.playing) this.pause();
      else this.play();
    });
    this.els.vcrForward.addEventListener('click', () => {
      this.pause();
      this._send({ type: 'step_forward', count: 1 });
    });
    this.els.vcrEnd.addEventListener('click', () => {
      this.pause();
      this._send({ type: 'run_to_end' });
    });
    this.els.timelineSlider.addEventListener('input', () => {
      this.pause();
      this._send({ type: 'seek', index: Number(this.els.timelineSlider.value) });
    });

    // Keyboard shortcuts (disabled while typing inside editor/selects)
    window.addEventListener('keydown', (e) => {
      const tag = document.activeElement?.tagName;
      if (tag === 'TEXTAREA' || tag === 'INPUT' || tag === 'SELECT') return;
      if (e.code === 'Space') {
        e.preventDefault();
        if (this.playing) this.pause();
        else this.play();
      } else if (e.code === 'ArrowLeft') {
        e.preventDefault();
        this.pause();
        this._send({ type: 'step_backward', count: 1 });
      } else if (e.code === 'ArrowRight') {
        e.preventDefault();
        this.pause();
        this._send({ type: 'step_forward', count: 1 });
      } else if (e.code === 'Home') {
        e.preventDefault();
        this.pause();
        this._send({ type: 'reset' });
      }
    });
  }

  async _bootstrap() {
    try {
      const res = await fetch('/api/algorithms');
      this.metadata = await res.json();
      this._populateSelects();
      if (this.metadata.custom_template) {
        this.codePanel.setCode(this.metadata.custom_template);
      }
    } catch {
      this.showToast('Failed to fetch algorithm metadata', true);
    }

    this._generateDataset();
    this._updateAlgorithmHUD();
    this._connectWebSocket();
  }

  _populateSelects() {
    const sortOpts = (this.metadata.sorting || [])
      .map((m) => `<option value="${m.id}">${m.name} (${m.time_avg})</option>`)
      .join('');
    this.els.algoSelect.innerHTML = sortOpts;
    this.els.leftAlgoSelect.innerHTML = sortOpts;
    this.els.rightAlgoSelect.innerHTML = sortOpts;
    this.els.algoSelect.value = 'quick';
    this.els.leftAlgoSelect.value = 'bubble';
    this.els.rightAlgoSelect.value = 'quick';

    const gridOpts = (this.metadata.pathfinding || [])
      .map((m) => `<option value="${m.id}">${m.name}</option>`)
      .join('');
    this.els.gridAlgoSelect.innerHTML = gridOpts;
    this.els.gridAlgoSelect.value = 'astar';
  }

  _generateDataset() {
    const size = Number(this.els.sizeSlider.value);
    const dist = this.els.distSelect.value;
    const arr = [];

    if (dist === 'reversed') {
      for (let i = 0; i < size; i++) {
        arr.push(Math.round(8 + ((size - i) / size) * 90));
      }
    } else if (dist === 'nearly') {
      for (let i = 0; i < size; i++) {
        arr.push(Math.round(8 + ((i + 1) / size) * 90));
      }
      const swaps = Math.max(2, Math.floor(size * 0.12));
      for (let s = 0; s < swaps; s++) {
        const a = Math.floor(Math.random() * size);
        const b = Math.min(size - 1, Math.max(0, a + (Math.random() > 0.5 ? 1 : -1)));
        [arr[a], arr[b]] = [arr[b], arr[a]];
      }
    } else if (dist === 'unique') {
      const palette = [18, 36, 54, 72, 92];
      for (let i = 0; i < size; i++) {
        arr.push(palette[Math.floor(Math.random() * palette.length)]);
      }
    } else {
      for (let i = 0; i < size; i++) {
        arr.push(Math.floor(8 + Math.random() * 91));
      }
    }

    this.dataset = arr;
  }

  setMode(mode) {
    this.pause();
    this.mode = mode;

    document.querySelectorAll('.mode-btn').forEach((btn) => {
      const isActive = btn.dataset.mode === mode;
      btn.classList.toggle('active', isActive);
      btn.setAttribute('aria-selected', String(isActive));
    });

    this.els.singleAlgoField.classList.toggle('hidden', mode !== 'sort');
    this.els.compareAlgoFields.classList.toggle('hidden', mode !== 'compare');
    this.els.gridAlgoField.classList.toggle('hidden', mode !== 'grid');
    this.els.sortDatasetFields.classList.toggle('hidden', mode === 'grid');

    this.els.singleSortView.classList.toggle('hidden', mode !== 'sort');
    this.els.compareView.classList.toggle('hidden', mode !== 'compare');
    this.els.gridView.classList.toggle('hidden', mode !== 'grid');
    this.els.customView.classList.toggle('hidden', mode !== 'custom');

    this.els.sortLegend.classList.toggle('hidden', mode === 'grid');
    this.els.gridLegend.classList.toggle('hidden', mode !== 'grid');

    const [title, sub] = MODE_TITLES[mode] || MODE_TITLES.sort;
    this.els.viewTitle.textContent = title;
    this.els.viewSubtitle.textContent = sub;

    this._updateAlgorithmHUD();
    this.initActiveSession();
  }

  _updateAlgorithmHUD() {
    if (this.mode === 'grid') {
      const meta = (this.metadata.pathfinding || []).find((m) => m.id === this.els.gridAlgoSelect.value);
      if (meta) {
        this.els.metricTime.textContent = meta.time_avg;
        this.els.metricBest.textContent = `Best: ${meta.time_best}`;
        this.els.metricSpace.textContent = meta.space;
        this.els.metricStable.textContent = 'Grid Search';
        this.els.algoBadgeName.textContent = meta.name;
        this.els.algoBadgeDesc.textContent = meta.description;
        this._renderTrace(meta.pseudocode, null);
      }
      this.els.metricLabel1.textContent = 'Current Step';
      this.els.metricLabel2.textContent = 'Nodes Visited';
      this.els.metricLabel3.textContent = 'Frontier Size';
      this.els.metricLabel4.textContent = 'Path Length';
      return;
    }

    this.els.metricLabel1.textContent = 'Current Step';
    this.els.metricLabel2.textContent = 'Comparisons';
    this.els.metricLabel3.textContent = 'Swaps / Writes';
    this.els.metricLabel4.textContent = 'Array Accesses';

    if (this.mode === 'custom') {
      if (this.lastAnalysis) {
        this._renderCodeAnalysis(this.lastAnalysis);
      } else {
        this.els.metricTime.textContent = 'Analyzing...';
        this.els.metricBest.textContent = 'AST + Empirical';
        this.els.metricSpace.textContent = 'Dynamic';
        this.els.metricStable.textContent = 'Auto-Tracked';
        this.els.algoBadgeName.textContent = 'Custom Python';
        this.els.algoBadgeDesc.textContent = 'Paste any Python sorting or search code — no yield needed.';
        this._renderTrace(this.codePanel.getLines(), null);
      }
      return;
    }

    const algoId = this.mode === 'compare' ? this.els.leftAlgoSelect.value : this.els.algoSelect.value;
    const meta = (this.metadata.sorting || []).find((m) => m.id === algoId);
    if (!meta) return;

    this.els.metricTime.textContent = `${meta.time_avg} / ${meta.time_worst}`;
    this.els.metricBest.textContent = `Best: ${meta.time_best}`;
    this.els.metricSpace.textContent = meta.space;
    this.els.metricStable.textContent = `Stable: ${meta.stable ? 'Yes' : 'No'}`;

    if (this.mode === 'compare') {
      const rightMeta = (this.metadata.sorting || []).find((m) => m.id === this.els.rightAlgoSelect.value);
      this.els.algoBadgeName.textContent = `${meta.name} vs ${rightMeta?.name || ''}`;
      this.els.algoBadgeDesc.textContent = 'Both generators run simultaneously on cloned copies of the same array.';
      this.els.leftTitle.textContent = `${meta.name} · ${meta.time_avg}`;
      this.els.rightTitle.textContent = `${rightMeta?.name || ''} · ${rightMeta?.time_avg || ''}`;
    } else {
      this.els.algoBadgeName.textContent = meta.name;
      this.els.algoBadgeDesc.textContent = meta.description;
    }
    this._renderTrace(meta.pseudocode, null);
  }

  _renderTrace(lines, activeLine) {
    this.els.traceList.innerHTML = (lines || [])
      .map(
        (line, idx) =>
          `<li class="trace-line${activeLine === idx ? ' active' : ''}">${this._escape(line)}</li>`,
      )
      .join('');
  }

  _escape(str) {
    return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  _connectWebSocket() {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    this.ws = new WebSocket(`${proto}//${window.location.host}/ws/session`);

    this.ws.onopen = () => {
      this.els.wsStatus.textContent = 'LIVE';
      this.els.wsStatus.style.color = '#34D399';
      this.initActiveSession();
    };

    this.ws.onclose = () => {
      this.pause();
      this.els.wsStatus.textContent = 'RETRY';
      this.els.wsStatus.style.color = '#FBBF24';
      setTimeout(() => this._connectWebSocket(), 1400);
    };

    this.ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      this.awaitingStep = false;

      if (msg.type === 'error') {
        this.pause();
        this.showToast(msg.message, true);
        if (this.mode === 'custom') {
          this.codePanel.setValidation(false, msg.message);
        }
        return;
      }

      if (msg.type === 'state') {
        this._handleState(msg);
      }
    };
  }

  _send(payload) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(payload));
    }
  }

  initActiveSession() {
    this.awaitingStep = false;
    if (this.mode === 'sort') {
      this._send({
        type: 'init_sort',
        algorithm: this.els.algoSelect.value || 'quick',
        array: this.dataset,
      });
    } else if (this.mode === 'compare') {
      this._send({
        type: 'init_compare',
        left_algorithm: this.els.leftAlgoSelect.value || 'bubble',
        right_algorithm: this.els.rightAlgoSelect.value || 'quick',
        array: this.dataset,
      });
    } else if (this.mode === 'grid') {
      this._send({
        type: 'init_grid',
        algorithm: this.els.gridAlgoSelect.value || 'astar',
        rows: this.gridRenderer.rows,
        cols: this.gridRenderer.cols,
        walls: this.gridRenderer.getWallsArray(),
        start: this.gridRenderer.start,
        end: this.gridRenderer.end,
      });
    } else if (this.mode === 'custom') {
      this._send({
        type: 'init_custom',
        code: this.codePanel.getCode(),
        array: this.dataset,
      });
    }
  }

  _renderCodeAnalysis(analysis, activeLine = null) {
    if (!analysis) return;
    this.els.metricTime.textContent =
      analysis.time_complexity === analysis.time_worst
        ? analysis.time_complexity
        : `${analysis.time_complexity} / ${analysis.time_worst}`;
    this.els.metricBest.textContent = `Best: ${analysis.time_best}`;
    this.els.metricSpace.textContent = analysis.space_complexity;
    this.els.metricStable.textContent =
      analysis.instrumentation_mode === 'yield' ? 'Yield Mode' : 'Auto-Tracked';

    const confLabel =
      analysis.algorithm_id === 'custom'
        ? 'Custom Algorithm'
        : `${analysis.detected_algorithm} (${analysis.confidence}%)`;
    this.els.algoBadgeName.textContent = confLabel;
    this.els.algoBadgeDesc.textContent =
      analysis.signals?.[0] || 'Auto-detected execution steps & Big-O complexity.';

    if (this.els.intelAlgo) {
      this.els.intelAlgo.textContent = `Detected: ${confLabel}`;
      this.els.intelMode.textContent =
        analysis.instrumentation_mode === 'yield' ? 'Manual Yield' : 'Auto-Instrumented';

      const emp = analysis.empirical;
      if (emp && emp.empirical_big_o) {
        const pct = Math.round((emp.fit_confidence || 0) * 100);
        this.els.intelEmpiricalBadge.textContent = `Empirical: ${emp.empirical_big_o}${pct ? ` (${pct}%)` : ''}`;
        this.els.intelSamples.innerHTML = (emp.samples || [])
          .map((s) => `<span class="sample-chip">N=${s.n} → ${s.ops} ops</span>`)
          .join('');
      } else {
        this.els.intelEmpiricalBadge.textContent = `Static: ${analysis.time_complexity}`;
        this.els.intelSamples.innerHTML = '';
      }

      this.els.intelReasons.innerHTML = (analysis.reasons || [])
        .map((r) => `<li>${this._escapeHtml(r)}</li>`)
        .join('');
    }

    this._renderTrace(this.codePanel.getLines(), activeLine !== null ? activeLine - 1 : null);
  }

  _handleState(msg) {
    const { mode, state, meta, analysis } = msg;
    this.els.singleSortView.classList.remove('stage-loading');
    this.lastMeta = meta;
    if (analysis) {
      this.lastAnalysis = analysis;
      this._renderCodeAnalysis(analysis, state.active_line ?? null);
    }

    const maxIdx = Math.max(meta.cached_total - 1, meta.cursor, 0);
    this.els.timelineSlider.max = String(maxIdx);
    this.els.timelineSlider.value = String(meta.cursor);
    this.els.timelineReadout.textContent = `${meta.cursor} / ${meta.cached_total - 1}${meta.exhausted ? '' : '+'}`;
    this.els.metricCached.textContent = `Cached: ${meta.cached_total}${meta.exhausted ? ' (Done)' : ''}`;
    this.els.vcrBack.disabled = meta.cursor <= 0;

    if (mode === 'compare') {
      const { left, right } = state;
      this.leftRenderer.render(left);
      this.rightRenderer.render(right);
      this.audio.playSortStep(right);

      this.els.leftStats.textContent = `Step ${left.step} · Cmp ${left.comparisons} · Swp ${left.swaps}`;
      this.els.rightStats.textContent = `Step ${right.step} · Cmp ${right.comparisons} · Swp ${right.swaps}`;

      this.els.metricStep.textContent = `${left.step} | ${right.step}`;
      this.els.metricComparisons.textContent = `${left.comparisons} | ${right.comparisons}`;
      this.els.metricSwaps.textContent = `${left.swaps} | ${right.swaps}`;
      this.els.metricAccesses.textContent = `${left.accesses} | ${right.accesses}`;
      this.els.statusText.textContent = state.both_exhausted
        ? 'Both Completed'
        : `L: ${left.action.slice(0, 22)} · R: ${right.action.slice(0, 22)}`;

      if (state.both_exhausted && this.playing) {
        this.pause();
        this.audio.playVictoryChord();
      }
      return;
    }

    if (mode === 'grid') {
      this.gridRenderer.render(state);
      this.audio.playGridStep(state, this.gridRenderer.rows, this.gridRenderer.cols);

      this.els.metricStep.textContent = String(state.step);
      this.els.metricComparisons.textContent = String(state.nodes_visited);
      this.els.metricSwaps.textContent = String(state.frontier_size);
      this.els.metricAccesses.textContent = String(state.path_length);
      this.els.statusText.textContent = state.action || 'Ready';

      if (meta.exhausted && meta.cursor >= meta.cached_total - 1 && this.playing) {
        this.pause();
      }
      return;
    }

    // Single Sort or Custom Code mode
    const renderer = mode === 'custom' ? this.customRenderer : this.mainRenderer;
    renderer.render(state);
    this.audio.playSortStep(state);

    this.els.metricStep.textContent = String(state.step);
    this.els.metricComparisons.textContent = String(state.comparisons);
    this.els.metricSwaps.textContent = String(state.swaps);
    this.els.metricAccesses.textContent = String(state.accesses);
    this.els.statusText.textContent = state.action || 'Ready';

    if (mode === 'sort') {
      const algoMeta = (this.metadata.sorting || []).find((m) => m.id === this.els.algoSelect.value);
      if (algoMeta) {
        this._renderTrace(algoMeta.pseudocode, state.active_line);
      }
    } else if (mode === 'custom') {
      this.codePanel.setActiveLine(state.active_line ?? null);
      this._renderTrace(
        this.codePanel.getLines(),
        state.active_line ? state.active_line - 1 : null,
      );
    }

    if (meta.exhausted && meta.cursor >= meta.cached_total - 1 && this.playing) {
      this.pause();
      if (state.action === 'Sorted') {
        this.audio.playVictoryChord();
      }
    }
  }

  play() {
    if (this.playing) return;
    if (this.lastMeta.exhausted && this.lastMeta.cursor >= this.lastMeta.cached_total - 1) {
      this._send({ type: 'reset' });
    }
    this.playing = true;
    this.els.playLabel.textContent = 'Pause';
    this.els.playIcon.innerHTML = '<rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/>';
    this.els.statusDot.classList.add('running');
    this._tick();
  }

  pause() {
    this.playing = false;
    clearTimeout(this.timerId);
    this.timerId = null;
    this.els.playLabel.textContent = 'Play';
    this.els.playIcon.innerHTML = '<polygon points="6 4 20 12 6 20 6 4"/>';
    this.els.statusDot.classList.remove('running');
  }

  _tick() {
    if (!this.playing) return;
    this.timerId = setTimeout(() => {
      if (!this.playing) return;
      if (!this.awaitingStep) {
        this.awaitingStep = true;
        const count = this.delayMs <= 10 ? 3 : this.delayMs <= 18 ? 2 : 1;
        this._send({ type: 'step_forward', count });
      }
      this._tick();
    }, this.delayMs);
  }

  showToast(message, isError = false) {
    const toast = document.createElement('div');
    toast.className = `toast${isError ? ' error' : ''}`;
    toast.textContent = message;
    this.els.toastStack.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(-6px)';
      toast.style.transition = 'all 200ms cubic-bezier(0.22, 1, 0.36, 1)';
      setTimeout(() => toast.remove(), 220);
    }, 2800);
  }
}

window.addEventListener('DOMContentLoaded', () => {
  new AlgoPulseApp();
});
