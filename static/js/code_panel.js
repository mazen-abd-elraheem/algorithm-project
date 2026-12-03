/**
 * Custom Python algorithm editor controller with active-line gutter, presets, and live AST analysis.
 */

const PRESETS = {
  bubble: `def bubble_sort(data):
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
`,
  insertion: `def insertion_sort(data):
    """Plain Python Insertion Sort without yield."""
    for i in range(1, len(data)):
        key = data[i]
        j = i - 1
        while j >= 0 and data[j] > key:
            data[j + 1] = data[j]
            j -= 1
        data[j + 1] = key
    return data
`,
  quick: `def quick_sort(data, low, high):
    """Recursive Quick Sort with auto-detected range arguments."""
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
`,
  binary: `def binary_search(data, target):
    """Binary Search on sorted data — O(log N)."""
    low, high = 0, len(data) - 1
    while low <= high:
        mid = (low + high) // 2
        if data[mid] == target:
            return mid
        if data[mid] < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1
`,
  yield: `def custom_sort(data):
    """Explicit yield generator syntax is also fully supported."""
    n = len(data)
    for i in range(n):
        for j in range(0, n - i - 1):
            yield data, j, j + 1, "Comparing"
            if data[j] > data[j + 1]:
                data[j], data[j + 1] = data[j + 1], data[j]
                yield data, j, j + 1, "Swapping"
    yield data, [], [], "Sorted"
`,
};

export class CodePanelController {
  constructor({ onCompile, onAnalysis } = {}) {
    this.textarea = document.getElementById('code-editor');
    this.lineNumbersEl = document.getElementById('line-numbers');
    this.validationEl = document.getElementById('code-validation');
    this.onCompile = onCompile;
    this.onAnalysis = onAnalysis;
    this._validateTimer = null;
    this.activeLine = null;

    this.textarea.value = PRESETS.bubble;
    this._updateLineNumbers();
    this._bindEvents();
  }

  setCode(code) {
    this.textarea.value = code;
    this.activeLine = null;
    this._updateLineNumbers();
    this.validateLive();
  }

  getCode() {
    return this.textarea.value;
  }

  getLines() {
    return this.textarea.value.split('\n');
  }

  setValidation(isValid, message) {
    this.validationEl.textContent = message;
    this.validationEl.className = isValid ? 'validation-msg ok' : 'validation-msg err';
  }

  setActiveLine(lineno) {
    this.activeLine = lineno || null;
    const nodes = this.lineNumbersEl.querySelectorAll('.ln-item');
    nodes.forEach((el) => {
      el.classList.toggle('active', Number(el.dataset.ln) === this.activeLine);
    });
  }

  loadPreset(name) {
    if (PRESETS[name]) {
      this.setCode(PRESETS[name]);
      if (this.onCompile) this.onCompile(this.getCode());
    }
  }

  _updateLineNumbers() {
    const count = this.textarea.value.split('\n').length;
    const items = [];
    for (let i = 1; i <= count; i++) {
      const cls = i === this.activeLine ? 'ln-item active' : 'ln-item';
      items.push(`<div class="${cls}" data-ln="${i}">${i}</div>`);
    }
    this.lineNumbersEl.innerHTML = items.join('');
  }

  _bindEvents() {
    this.textarea.addEventListener('input', () => {
      this.activeLine = null;
      this._updateLineNumbers();
      clearTimeout(this._validateTimer);
      this._validateTimer = setTimeout(() => this.validateLive(), 300);
    });

    this.textarea.addEventListener('scroll', () => {
      this.lineNumbersEl.scrollTop = this.textarea.scrollTop;
    });

    this.textarea.addEventListener('keydown', (e) => {
      if (e.key === 'Tab') {
        e.preventDefault();
        const start = this.textarea.selectionStart;
        const end = this.textarea.selectionEnd;
        const val = this.textarea.value;
        this.textarea.value = `${val.slice(0, start)}    ${val.slice(end)}`;
        this.textarea.selectionStart = this.textarea.selectionEnd = start + 4;
        this._updateLineNumbers();
      }
    });

    document.getElementById('preset-bubble-btn')?.addEventListener('click', () => this.loadPreset('bubble'));
    document.getElementById('preset-insertion-btn')?.addEventListener('click', () => this.loadPreset('insertion'));
    document.getElementById('preset-quick-btn')?.addEventListener('click', () => this.loadPreset('quick'));
    document.getElementById('preset-binary-btn')?.addEventListener('click', () => this.loadPreset('binary'));
    document.getElementById('preset-yield-btn')?.addEventListener('click', () => this.loadPreset('yield'));
    document.getElementById('compile-run-btn')?.addEventListener('click', () => {
      if (this.onCompile) this.onCompile(this.getCode());
    });
  }

  async validateLive() {
    try {
      const res = await fetch('/api/custom/validate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code: this.textarea.value }),
      });
      const data = await res.json();
      if (data.valid) {
        const algoName = data.analysis?.detected_algorithm || 'Custom';
        const timeO = data.analysis?.time_complexity || 'O(?)';
        this.setValidation(true, `AST Valid · ${algoName} · ${timeO}`);
        if (data.analysis && this.onAnalysis) {
          this.onAnalysis(data.analysis);
        }
      } else {
        this.setValidation(false, data.error || 'Invalid syntax');
      }
      return data.valid;
    } catch {
      return true;
    }
  }
}
