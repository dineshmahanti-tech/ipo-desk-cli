/** Produce optional procedural game sound through browser-native Web Audio without downloaded assets. */
import { debugLog } from '../utils/debugLog';

class RunnerAudio {
  private ctx: AudioContext | null = null;
  public enabled = true;

  private ensure(): AudioContext | null {
    if (!this.enabled || typeof window === 'undefined') return null;
    if (!this.ctx) {
      const AC = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AC) return null;
      this.ctx = new AC();
    }
    if (this.ctx.state === 'suspended') {
      void this.ctx.resume().catch(() => {
        debugLog.debug('game.audio_resume_blocked');
      });
    }
    return this.ctx;
  }

  private tone(freq: number, dur: number, type: OscillatorType = 'sine', gainVal = 0.08, endFreq?: number): void {
    const ctx = this.ensure();
    if (!ctx) return;
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);
    if (endFreq) osc.frequency.exponentialRampToValueAtTime(endFreq, now + dur);
    g.gain.setValueAtTime(gainVal, now);
    g.gain.exponentialRampToValueAtTime(0.001, now + dur);
    osc.connect(g);
    g.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + dur);
  }

  lane(): void {
    this.tone(280, 0.055, 'triangle', 0.045, 360);
  }

  jump(): void {
    this.tone(260, 0.14, 'sine', 0.06, 560);
  }

  pickup(streak = 0): void {
    const base = Math.min(880, 440 + streak * 24);
    this.tone(base, 0.09, 'triangle', 0.075, base * 1.3);
  }

  powerup(): void {
    this.tone(440, 0.18, 'sine', 0.07, 920);
    setTimeout(() => this.tone(660, 0.16, 'triangle', 0.06, 1100), 60);
  }

  hit(): void {
    this.tone(160, 0.22, 'sawtooth', 0.09, 68);
  }

  shieldBlock(): void {
    this.tone(520, 0.14, 'square', 0.04, 240);
  }

  milestone(): void {
    [523, 659, 784].forEach((f, i) => {
      setTimeout(() => this.tone(f, 0.14, 'triangle', 0.07), i * 70);
    });
  }
}

export const runnerAudio = new RunnerAudio();
