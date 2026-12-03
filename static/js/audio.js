/**
 * Web Audio API Sonification Engine
 * Maps algorithm element values and grid frontier activity to smooth harmonic tones.
 */

export class SonificationEngine {
  constructor() {
    this.ctx = null;
    this.enabled = true;
    this.waveform = 'sine';
    this.lastPlayedAt = 0;
  }

  _ensureContext() {
    if (!this.ctx && typeof window !== 'undefined') {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) {
        this.ctx = new AudioCtx();
      }
    }
    if (this.ctx && this.ctx.state === 'suspended') {
      this.ctx.resume().catch(() => {});
    }
    return this.ctx;
  }

  setEnabled(enabled) {
    this.enabled = Boolean(enabled);
  }

  setWaveform(waveform) {
    if (['sine', 'triangle', 'square'].includes(waveform)) {
      this.waveform = waveform;
    }
  }

  playTone(freq, duration = 0.065, gainPeak = 0.07) {
    if (!this.enabled) return;
    const ctx = this._ensureContext();
    if (!ctx) return;

    const now = ctx.currentTime;
    if (now - this.lastPlayedAt < 0.014) return;
    this.lastPlayedAt = now;

    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = this.waveform;
    osc.frequency.setValueAtTime(Math.max(110, Math.min(1400, freq)), now);

    // Click-free ADSR envelope
    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.exponentialRampToValueAtTime(gainPeak, now + 0.008);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);

    osc.connect(gain);
    gain.connect(ctx.destination);

    osc.start(now);
    osc.stop(now + duration + 0.01);
  }

  playSortStep(state) {
    if (!this.enabled || !state || !Array.isArray(state.array) || !state.array.length) return;
    const arr = state.array;
    const maxVal = Math.max(...arr, 1);

    const activeIndices = state.swapping?.length
      ? state.swapping
      : state.comparing?.length
        ? state.comparing
        : [];

    if (!activeIndices.length) return;

    const idx = activeIndices[0];
    const val = arr[idx] ?? 1;
    const ratio = Math.max(0, Math.min(1, val / maxVal));
    // Musical range 210 Hz -> 920 Hz
    const freq = 210 + ratio * 710;
    const isSwap = Boolean(state.swapping?.length);
    this.playTone(freq, isSwap ? 0.08 : 0.05, isSwap ? 0.085 : 0.05);
  }

  playGridStep(state, rows = 20, cols = 36) {
    if (!this.enabled || !state) return;
    if (state.found) {
      this.playVictoryChord();
      return;
    }
    if (Array.isArray(state.current) && state.current.length === 2) {
      const [r, c] = state.current;
      const ratio = (r + c) / Math.max(1, rows + cols - 2);
      const freq = 240 + ratio * 520;
      this.playTone(freq, 0.045, 0.045);
    }
  }

  playVictoryChord() {
    if (!this.enabled) return;
    const ctx = this._ensureContext();
    if (!ctx) return;

    const notes = [523.25, 659.25, 783.99, 1046.5];
    notes.forEach((freq, i) => {
      setTimeout(() => {
        this.lastPlayedAt = 0;
        this.playTone(freq, 0.14, 0.075);
      }, i * 55);
    });
  }
}
