import {
  ALLOTMENT_BARRIER,
  COMPOUND_ORBS,
  GREEN_SIGNALS,
  MACRO_EVENTS,
  MILESTONE_GATES,
  MODE_CONFIGS,
  POWER_UPS,
  RED_FLAGS,
  STARTING_CAPITAL,
  rankForCapital,
  type DifficultyMode,
  type EntityDef,
  type GateDef,
  type MarketPhase,
  type ModeConfig
} from './ipoRunnerConfig';
import { drawEntityIcon } from './ipoRunnerIcons';
import { runnerAudio } from './ipoRunnerAudio';

export interface HudSnapshot {
  mode: DifficultyMode;
  capital: number;
  peakCapital: number;
  trust: number;
  maxTrust: number;
  streak: number;
  streakMult: number;
  phase: MarketPhase;
  milestone: number;
  distance: number;
  paused: boolean;
  hasShield: boolean;
  gmpBoostSec: number;
  drhpLensSec: number;
  toast: string;
  activeGate: GateDef | null;
  nextGateCapital: number | null;
  nextGateProgress: number;
  fever: boolean;
}

export interface RunSummary {
  mode: DifficultyMode;
  finalCapital: number;
  peakCapital: number;
  highestMilestone: number;
  rank: string;
  fatalCause: string;
  fatalLesson: string;
  encounteredIds: string[];
}

interface SpawnItem {
  id: number;
  lane: number;
  y: number;
  def: EntityDef;
  hit: boolean;
  isFakeout: boolean;
}

interface FloatingPopup {
  x: number;
  y: number;
  text: string;
  color: string;
  life: number;
}

interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  color: string;
  life: number;
  size: number;
}

const PHASE_RGB: Record<MarketPhase, [number, number, number]> = {
  BULL: [16, 185, 129],
  CHOP: [245, 158, 11],
  BEAR: [244, 63, 94],
  'LISTING DAY': [56, 189, 248]
};

export class IpoRunnerEngine {
  private canvas: HTMLCanvasElement;
  private ctx: CanvasRenderingContext2D;
  private onHud: (s: HudSnapshot) => void;
  private onEnd: (s: RunSummary) => void;
  private raf = 0;
  private lastTs = 0;
  private width = 390;
  private height = 520;
  private reducedMotion = false;

  private mode: DifficultyMode = 'intermediate';
  private cfg: ModeConfig = MODE_CONFIGS.intermediate;
  private running = false;
  private paused = false;
  private playerLane = 1;
  private visualLane = 1;
  private prevVisualLane = 1;
  private jumpT = 0;

  private capital = STARTING_CAPITAL;
  private peakCapital = STARTING_CAPITAL;
  private trust = 3;
  private streak = 0;
  private distance = 0;
  private milestone = 1;
  private phase: MarketPhase = 'BULL';
  private phaseTimer = 0;
  private curRgb: [number, number, number] = [16, 185, 129];

  private hasShield = false;
  private gmpBoostSec = 0;
  private drhpLensSec = 0;
  private elapsedSec = 0;
  private shakeSec = 0;
  private flashSec = 0;
  private hitstopSec = 0;
  private toast = '';
  private toastSec = 0;

  private items: SpawnItem[] = [];
  private popups: FloatingPopup[] = [];
  private particles: Particle[] = [];
  private trail: Array<{ x: number; y: number; life: number }> = [];
  private spawnTimer = 0.6;
  private nextId = 1;
  private triggeredGates = new Set<number>();
  private activeGate: GateDef | null = null;
  private encountered = new Set<string>();
  private lastFatal: EntityDef | null = null;
  private scrollOff = 0;
  private hudTick = 0;
  private haloAngle = 0;

  constructor(
    canvas: HTMLCanvasElement,
    onHud: (s: HudSnapshot) => void,
    onEnd: (s: RunSummary) => void
  ) {
    this.canvas = canvas;
    const context = canvas.getContext('2d');
    if (!context) throw new Error('Canvas 2D unavailable');
    this.ctx = context;
    this.onHud = onHud;
    this.onEnd = onEnd;
    this.reducedMotion = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    this.resize();
  }

  resize(): void {
    const rect = this.canvas.getBoundingClientRect();
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    this.width = Math.max(300, rect.width || 390);
    this.height = Math.max(360, rect.height || 520);
    this.canvas.width = Math.round(this.width * dpr);
    this.canvas.height = Math.round(this.height * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  start(mode: DifficultyMode = this.mode): void {
    this.mode = mode;
    this.cfg = MODE_CONFIGS[mode];
    this.playerLane = 1;
    this.visualLane = 1;
    this.prevVisualLane = 1;
    this.jumpT = 0;
    this.capital = STARTING_CAPITAL;
    this.peakCapital = STARTING_CAPITAL;
    this.trust = this.cfg.trustShields;
    this.streak = 0;
    this.distance = 0;
    this.milestone = 1;
    this.phase = 'BULL';
    this.phaseTimer = 0;
    this.curRgb = [...PHASE_RGB.BULL];
    this.hasShield = false;
    this.gmpBoostSec = 0;
    this.drhpLensSec = this.cfg.autoLensSeconds;
    this.elapsedSec = 0;
    this.shakeSec = 0;
    this.flashSec = 0;
    this.toast = this.cfg.name;
    this.toastSec = 1.2;
    this.items = [];
    this.popups = [];
    this.particles = [];
    this.trail = [];
    this.spawnTimer = 0.55;
    this.triggeredGates.clear();
    this.activeGate = null;
    this.encountered.clear();
    this.lastFatal = null;
    this.paused = false;
    this.running = true;
    this.lastTs = performance.now();
    this.emitHud();
    cancelAnimationFrame(this.raf);
    this.raf = requestAnimationFrame(this.loop);
  }

  stop(): void {
    this.running = false;
    cancelAnimationFrame(this.raf);
  }

  togglePause(): void {
    if (!this.running || this.activeGate) return;
    this.paused = !this.paused;
    this.lastTs = performance.now();
    this.emitHud();
  }

  moveLeft(): void {
    if (!this.running || this.paused) return;
    if (this.activeGate) return this.resolveGate('left');
    if (this.playerLane > 0) {
      this.playerLane -= 1;
      runnerAudio.lane();
      navigator.vibrate?.(12);
    }
  }

  moveRight(): void {
    if (!this.running || this.paused) return;
    if (this.activeGate) return this.resolveGate('right');
    if (this.playerLane < 2) {
      this.playerLane += 1;
      runnerAudio.lane();
      navigator.vibrate?.(12);
    }
  }

  jump(): void {
    if (!this.running || this.paused || this.activeGate || this.jumpT > 0) return;
    this.jumpT = 0.62;
    runnerAudio.jump();
    navigator.vibrate?.(15);
  }

  resolveGate(choice: 'left' | 'right'): void {
    const g = this.activeGate;
    if (!g) return;
    this.activeGate = null;
    if (g.id === 2) {
      if (choice === 'left') {
        this.capital += 5000;
        this.showToast('PROFIT BOOKED', '+₹5,000', '#10b981');
      } else if (this.trust >= 2) {
        this.capital += 15000;
        this.showToast('CONVICTION WIN', '+₹15,000', '#10b981');
      } else {
        this.capital = Math.max(0, this.capital - 4000);
        this.showToast('LOW TRUST DROP', '-₹4,000', '#f43f5e');
      }
      this.phase = 'LISTING DAY';
      this.phaseTimer = 6;
    } else if (g.id === 3) {
      this.phase = 'BEAR';
      this.phaseTimer = this.mode === 'pro' ? 16 : 12;
      this.showToast('BEAR MARKET', 'DODGE HYPE', '#f43f5e');
    } else if (g.id === 4) {
      if (choice === 'left') {
        if (this.trust >= this.cfg.trustShields) {
          this.capital += 22000;
          this.showToast('DIP BOUGHT!', '+₹22,000', '#10b981');
        } else {
          this.capital = Math.max(0, this.capital - 8000);
          this.showToast('RISKY DIP', '-₹8,000', '#f43f5e');
        }
      } else {
        this.capital += 8000;
        this.showToast('SAFE EXIT', '+₹8,000', '#f59e0b');
      }
    } else if (g.id === 5) {
      this.phase = 'BULL';
      this.phaseTimer = 25;
      this.showToast('COMPOUNDER MODE', 'BULL RUN!', '#10b981');
    }
    this.peakCapital = Math.max(this.peakCapital, this.capital);
    this.milestone = Math.max(this.milestone, g.id);
    runnerAudio.milestone();
    this.emitHud();
  }

  private getStreakMult(): number {
    return Math.min(this.cfg.maxStreakMult, this.cfg.scoreMultBase + Math.floor(this.streak / 5));
  }

  private loop = (ts: number): void => {
    if (!this.running) return;
    const dt = Math.min(0.05, Math.max(0.001, (ts - this.lastTs) / 1000));
    this.lastTs = ts;
    if (!this.paused && !this.activeGate) {
      this.update(dt);
    }
    this.render();
    this.raf = requestAnimationFrame(this.loop);
  };

  private update(dt: number): void {
    this.elapsedSec += dt;
    this.haloAngle += dt * 2.8;
    const escalate = Math.min(0.32, this.elapsedSec * 0.0028);
    const phaseMul = this.phase === 'BEAR' ? 1.18 : 1;
    const boostMul = this.gmpBoostSec > 0 ? 1.26 : 1;
    const speed = (this.cfg.baseSpeed + escalate) * phaseMul * boostMul;
    this.distance += dt * speed * 100;
    this.scrollOff = (this.scrollOff + dt * speed * 4.4) % 1;

    if (this.jumpT > 0) this.jumpT = Math.max(0, this.jumpT - dt);
    if (this.gmpBoostSec > 0) this.gmpBoostSec = Math.max(0, this.gmpBoostSec - dt);
    if (this.drhpLensSec > 0) this.drhpLensSec = Math.max(0, this.drhpLensSec - dt);
    if (this.toastSec > 0) this.toastSec = Math.max(0, this.toastSec - dt);
    if (this.shakeSec > 0) this.shakeSec = Math.max(0, this.shakeSec - dt);
    if (this.flashSec > 0) this.flashSec = Math.max(0, this.flashSec - dt);
    if (this.hitstopSec > 0) {
      this.hitstopSec = Math.max(0, this.hitstopSec - dt);
      return;
    }
    if (this.phaseTimer > 0) {
      this.phaseTimer -= dt;
      if (this.phaseTimer <= 0) this.phase = this.mode === 'pro' && Math.random() < 0.35 ? 'CHOP' : 'BULL';
    }

    // Smooth RGB phase lighting interpolation
    const targetRgb = PHASE_RGB[this.phase];
    const cLerp = Math.min(1, dt * 3.5);
    this.curRgb = [
      this.curRgb[0] + (targetRgb[0] - this.curRgb[0]) * cLerp,
      this.curRgb[1] + (targetRgb[1] - this.curRgb[1]) * cLerp,
      this.curRgb[2] + (targetRgb[2] - this.curRgb[2]) * cLerp
    ];

    this.prevVisualLane = this.visualLane;
    const laneLerp = this.reducedMotion ? 1 : Math.min(1, dt * 16);
    this.visualLane += (this.playerLane - this.visualLane) * laneLerp;

    // Runner trail ribbon
    const px = this.laneX(this.visualLane, 0.88);
    const jumpArc = this.jumpT > 0 ? Math.sin((this.jumpT / 0.62) * Math.PI) * 38 : 0;
    const py = this.roadY(0.88) - jumpArc;
    if (!this.reducedMotion) {
      this.trail.push({ x: px, y: py + 12, life: 0.22 });
      this.trail = this.trail.map((t) => ({ ...t, y: t.y + dt * 95, life: t.life - dt })).filter((t) => t.life > 0);
    }

    this.spawnTimer -= dt;
    if (this.spawnTimer <= 0) {
      this.spawnWave();
      const jitter = 0.92 + Math.random() * 0.16;
      this.spawnTimer = Math.max(0.56, this.cfg.spawnInterval * (this.phase === 'BEAR' ? 0.86 : 1) * jitter);
    }

    for (const item of this.items) {
      item.y += dt * speed;
      if (!item.hit && item.y >= 0.82 && item.y <= 0.94 && item.lane === this.playerLane) {
        if (item.def.kind === 'barrier' && this.jumpT > 0.08) {
          this.streak += 1;
          item.hit = true;
          this.showToast('SKIPPED!', 'CLEAN JUMP', '#38bdf8');
          continue;
        }
        item.hit = true;
        this.applyEntity(item.def, px, py);
      }
    }
    this.items = this.items.filter((i) => i.y < 1.12 && !i.hit);
    this.popups = this.popups.map((p) => ({ ...p, y: p.y - dt * 56, life: p.life - dt })).filter((p) => p.life > 0);
    this.particles = this.particles
      .map((pt) => ({ ...pt, x: pt.x + pt.vx * dt, y: pt.y + pt.vy * dt, life: pt.life - dt }))
      .filter((pt) => pt.life > 0);

    for (const g of MILESTONE_GATES) {
      if (this.capital >= g.capitalThreshold && !this.triggeredGates.has(g.id)) {
        this.triggeredGates.add(g.id);
        this.activeGate = g;
        this.emitHud();
        return;
      }
    }

    if (this.capital <= 0 || this.trust <= 0) {
      this.running = false;
      this.onEnd({
        mode: this.mode,
        finalCapital: Math.max(0, Math.round(this.capital)),
        peakCapital: Math.round(this.peakCapital),
        highestMilestone: this.milestone,
        rank: rankForCapital(this.peakCapital, this.mode),
        fatalCause: this.lastFatal?.label || 'Capital depleted',
        fatalLesson: this.lastFatal?.lesson || 'Always check QIB demand and fresh-vs-OFS split before applying.',
        encounteredIds: Array.from(this.encountered)
      });
      return;
    }

    this.hudTick += dt;
    if (this.hudTick >= 0.08) {
      this.hudTick = 0;
      this.emitHud();
    }
  }

  private spawnWave(): void {
    const r = Math.random();
    if (r < 0.09) {
      for (let lane = 0; lane < 3; lane++) {
        this.items.push({ id: this.nextId++, lane, y: 0.02, def: ALLOTMENT_BARRIER, hit: false, isFakeout: false });
      }
      return;
    }

    const lanes = [0, 1, 2].sort(() => Math.random() - 0.5);
    const poolGreen = this.milestone >= 5 ? [...GREEN_SIGNALS, ...COMPOUND_ORBS] : GREEN_SIGNALS;
    const redProb = this.phase === 'BEAR' ? this.cfg.bearRedProb : this.cfg.redProb;

    const firstDef = Math.random() < 0.14
      ? POWER_UPS[Math.floor(Math.random() * POWER_UPS.length)]
      : poolGreen[Math.floor(Math.random() * poolGreen.length)];
    this.items.push({ id: this.nextId++, lane: lanes[0], y: 0.02, def: firstDef, hit: false, isFakeout: false });

    if (Math.random() < redProb) {
      const red = RED_FLAGS[Math.floor(Math.random() * RED_FLAGS.length)];
      const isFakeout = red.id === 'hype_gmp' && Math.random() < this.cfg.fakeoutProb;
      this.items.push({ id: this.nextId++, lane: lanes[1], y: 0.02, def: red, hit: false, isFakeout });
    }
    if (Math.random() < (this.mode === 'pro' ? 0.36 : 0.22)) {
      const extra = Math.random() < 0.14
        ? MACRO_EVENTS[Math.floor(Math.random() * MACRO_EVENTS.length)]
        : RED_FLAGS[Math.floor(Math.random() * RED_FLAGS.length)];
      this.items.push({ id: this.nextId++, lane: lanes[2], y: 0.02, def: extra, hit: false, isFakeout: extra.id === 'hype_gmp' && Math.random() < this.cfg.fakeoutProb });
    }
  }

  private burst(x: number, y: number, color: string, count = 10): void {
    if (this.reducedMotion) return;
    for (let i = 0; i < count; i++) {
      const a = (Math.PI * 2 * i) / count + Math.random() * 0.4;
      const spd = 65 + Math.random() * 110;
      this.particles.push({ x, y, vx: Math.cos(a) * spd, vy: Math.sin(a) * spd, color, life: 0.38 + Math.random() * 0.22, size: 2.5 + Math.random() * 2.5 });
    }
  }

  private applyEntity(def: EntityDef, px: number, py: number): void {
    this.encountered.add(def.id);
    const mult = this.getStreakMult() * (this.gmpBoostSec > 0 ? 2 : 1);

    if (def.kind === 'powerup') {
      if (def.id === 'gmp_boost') this.gmpBoostSec = 5;
      if (def.id === 'stoploss_shield') this.hasShield = true;
      if (def.id === 'drhp_lens') this.drhpLensSec = 6;
      this.burst(px, py, '#a855f7', 12);
      runnerAudio.powerup();
      this.showToast(def.toast, def.short, '#c084fc');
      return;
    }

    if (def.kind === 'macro') {
      if (def.id === 'global_selloff') {
        this.phase = 'BEAR';
        this.phaseTimer = 8;
        this.capital = Math.max(0, Math.round(this.capital * 0.95));
        this.burst(px, py, '#f43f5e', 10);
        this.showToast('BEAR WAVE', '-5%', '#f43f5e');
      } else {
        this.capital += def.cashDelta || 0;
        this.phase = 'BULL';
        this.phaseTimer = 6;
        this.burst(px, py, '#10b981', 12);
        this.showToast('RATE CUT', '+₹3,000', '#10b981');
      }
      this.peakCapital = Math.max(this.peakCapital, this.capital);
      return;
    }

    if (def.kind === 'red' || def.kind === 'barrier') {
      if (this.hasShield) {
        this.hasShield = false;
        this.burst(px, py, '#38bdf8', 12);
        runnerAudio.shieldBlock();
        this.showToast('SHIELDED', 'HIT BLOCKED', '#38bdf8');
        return;
      }
      this.streak = 0;
      this.lastFatal = def;
      runnerAudio.hit();
      if (!this.reducedMotion) {
        this.shakeSec = 0.24;
        this.flashSec = 0.26;
        this.hitstopSec = 0.055;
      }
      this.burst(px, py, '#f43f5e', 12);
      if (def.trustDelta) {
        this.trust = Math.max(0, this.trust + def.trustDelta);
        this.showToast(def.toast, '-1 TRUST', '#f43f5e');
      } else if (def.cashPct) {
        const loss = Math.round(this.capital * Math.abs(def.cashPct));
        this.capital = Math.max(0, this.capital - loss);
        this.showToast(def.toast, `-₹${loss.toLocaleString('en-IN')}`, '#f43f5e');
      }
      navigator.vibrate?.(35);
      return;
    }

    this.streak += 1;
    this.burst(px, py, this.streak >= 10 ? '#fbbf24' : '#10b981', this.streak >= 10 ? 16 : 10);
    runnerAudio.pickup(this.streak);
    if (def.trustDelta) {
      this.trust = Math.min(this.cfg.trustShields, this.trust + def.trustDelta);
      this.showToast(def.toast, '+1 TRUST', '#10b981');
    } else if (def.cashDelta) {
      const gain = def.cashDelta * mult;
      this.capital += gain;
      this.showToast(def.toast, `+₹${gain.toLocaleString('en-IN')}`, '#10b981');
    }
    this.peakCapital = Math.max(this.peakCapital, this.capital);
  }

  private showToast(toast: string, popup: string, color: string): void {
    this.toast = toast;
    this.toastSec = 1.1;
    this.popups.push({ x: this.laneX(this.visualLane, 0.86), y: this.height * 0.72, text: popup, color, life: 0.9 });
  }

  private laneX(lane: number, yNorm: number): number {
    const cx = this.width / 2;
    const topW = this.width * 0.22;
    const botW = this.width * 0.95;
    const roadW = topW + (botW - topW) * yNorm;
    return cx - roadW / 2 + (roadW / 3) * (lane + 0.5);
  }

  private roadY(yNorm: number): number {
    return this.height * 0.14 + this.height * 0.82 * Math.pow(yNorm, 1.38);
  }

  private render(): void {
    const ctx = this.ctx;
    const w = this.width;
    const h = this.height;
    const [r, g, b] = this.curRgb.map((v) => Math.round(v));
    const accent = `rgb(${r},${g},${b})`;

    ctx.save();
    if (this.shakeSec > 0 && !this.reducedMotion) {
      const mag = (this.shakeSec / 0.22) * 5;
      ctx.translate((Math.random() - 0.5) * mag, (Math.random() - 0.5) * mag);
    }

    ctx.fillStyle = '#000000';
    ctx.fillRect(0, 0, w, h);

    // Ambient horizon glow
    const hGrad = ctx.createRadialGradient(w / 2, this.roadY(0), 10, w / 2, this.roadY(0), w * 0.65);
    hGrad.addColorStop(0, `rgba(${r},${g},${b},0.22)`);
    hGrad.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = hGrad;
    ctx.fillRect(0, 0, w, h * 0.45);

    // Minimalist glowing skyline silhouette at the horizon (Dalal Street vibe)
    const skyBase = this.roadY(0) + 2;
    ctx.fillStyle = `rgba(${r},${g},${b},0.09)`;
    const towers = [
      [0.06, 20, 26], [0.13, 16, 40], [0.20, 24, 32], [0.29, 14, 52],
      [0.37, 20, 38], [0.46, 26, 46], [0.56, 18, 56], [0.64, 22, 34],
      [0.73, 16, 44], [0.80, 24, 28], [0.89, 18, 36]
    ];
    for (const [fx, tw, th] of towers) {
      ctx.fillRect(w * fx - tw / 2, skyBase - th, tw, th);
    }

    // Subtle speed lines during boost / pro / fever streak (10+)
    const fever = this.streak >= 10;
    if (!this.reducedMotion && (this.gmpBoostSec > 0 || this.mode === 'pro' || fever)) {
      ctx.strokeStyle = fever ? 'rgba(251,191,36,0.22)' : `rgba(${r},${g},${b},0.16)`;
      ctx.lineWidth = fever ? 1.5 : 1;
      const count = fever ? 10 : 6;
      for (let i = 0; i < count; i++) {
        const lx = ((i * 73 + this.scrollOff * 40) % w);
        const ly = ((this.scrollOff + i * 0.19) % 1) * h;
        ctx.beginPath();
        ctx.moveTo(lx, ly);
        ctx.lineTo(lx, ly + (fever ? 42 : 28));
        ctx.stroke();
      }
    }

    // 3D perspective road
    const topY = this.roadY(0);
    const botY = this.roadY(1);
    const topL = this.laneX(-0.5, 0);
    const topR = this.laneX(2.5, 0);
    const botL = this.laneX(-0.5, 1);
    const botR = this.laneX(2.5, 1);

    ctx.fillStyle = '#08080a';
    ctx.beginPath();
    ctx.moveTo(topL, topY);
    ctx.lineTo(topR, topY);
    ctx.lineTo(botR, botY);
    ctx.lineTo(botL, botY);
    ctx.closePath();
    ctx.fill();

    // Glowing rails
    ctx.strokeStyle = accent;
    ctx.lineWidth = 2.8;
    ctx.shadowColor = accent;
    ctx.shadowBlur = this.reducedMotion ? 0 : 10;
    ctx.beginPath();
    ctx.moveTo(topL, topY);
    ctx.lineTo(botL, botY);
    ctx.moveTo(topR, topY);
    ctx.lineTo(botR, botY);
    ctx.stroke();
    ctx.shadowBlur = 0;

    // Receding horizontal distance markers
    ctx.strokeStyle = 'rgba(255,255,255,0.06)';
    ctx.lineWidth = 1;
    for (let i = 0; i < 6; i++) {
      const yn = (i / 6 + this.scrollOff * (1 / 6)) % 1;
      const ry = this.roadY(yn);
      ctx.beginPath();
      ctx.moveTo(this.laneX(-0.5, yn), ry);
      ctx.lineTo(this.laneX(2.5, yn), ry);
      ctx.stroke();
    }

    // Dashed lane dividers
    ctx.strokeStyle = 'rgba(255,255,255,0.18)';
    ctx.lineWidth = 1.5;
    ctx.setLineDash([12, 14]);
    ctx.lineDashOffset = -this.scrollOff * 52;
    for (const div of [0.5, 1.5]) {
      ctx.beginPath();
      ctx.moveTo(this.laneX(div, 0), topY);
      ctx.lineTo(this.laneX(div, 1), botY);
      ctx.stroke();
    }
    ctx.setLineDash([]);

    // Runner trail ribbon
    for (const t of this.trail) {
      ctx.globalAlpha = Math.max(0, t.life * 1.9);
      ctx.fillStyle = this.hasShield ? '#38bdf8' : accent;
      ctx.beginPath();
      ctx.arc(t.x, t.y, 10 * (t.life / 0.22), 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;

    // Spawned entities with custom vector icons
    for (const item of this.items) {
      const x = this.laneX(item.lane, item.y);
      const y = this.roadY(item.y);
      const scale = 0.44 + item.y * 0.72;
      const bw = 72 * scale;
      const bh = (this.cfg.showHints ? 52 : 44) * scale;
      const revealed = this.drhpLensSec > 0 || item.y >= 0.48;
      const disguised = item.isFakeout && !revealed;

      const isGreen = item.def.kind === 'green' || item.def.kind === 'compound';
      const isPower = item.def.kind === 'powerup' || item.def.kind === 'macro';
      const exposedTrap = this.drhpLensSec > 0 && item.def.id === 'hype_gmp';

      const strokeCol = disguised
        ? '#f59e0b'
        : exposedTrap
          ? '#ff2a55'
          : isGreen
            ? '#10b981'
            : isPower
              ? '#c084fc'
              : '#f43f5e';
      const fillCol = disguised ? '#2b1d05' : isGreen ? '#05261c' : isPower ? '#1f1038' : '#2f0a15';

      // Orbiting halo ring for power-ups
      if (isPower && !this.reducedMotion) {
        ctx.strokeStyle = strokeCol;
        ctx.lineWidth = 1.4;
        ctx.beginPath();
        ctx.ellipse(x, y, bw * 0.62, bh * 0.66, Math.sin(this.haloAngle) * 0.2, 0, Math.PI * 2);
        ctx.stroke();
      }

      ctx.fillStyle = fillCol;
      ctx.strokeStyle = strokeCol;
      ctx.lineWidth = exposedTrap ? 2.8 : 1.8;
      if (exposedTrap) ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.roundRect(x - bw / 2, y - bh / 2, bw, bh, 9 * scale);
      ctx.fill();
      ctx.stroke();
      ctx.setLineDash([]);

      // Vector icon
      drawEntityIcon(
        ctx,
        disguised ? 'gmp_boost' : item.def.id,
        x,
        y - (this.cfg.showHints ? 10 : 7) * scale,
        20 * scale,
        strokeCol
      );

      // Short bold label
      ctx.fillStyle = '#f1f5f9';
      ctx.font = `800 ${Math.max(8, Math.round(9.5 * scale))}px system-ui, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(disguised ? 'GMP +40%' : item.def.short, x, y + (this.cfg.showHints ? 8 : 11) * scale);

      if (this.cfg.showHints && !disguised) {
        ctx.fillStyle = '#94a3b8';
        ctx.font = `600 ${Math.max(7, Math.round(7.5 * scale))}px system-ui, sans-serif`;
        ctx.fillText(item.def.hint, x, y + 19 * scale);
      }
    }

    // Player shadow + tilted runner
    const px = this.laneX(this.visualLane, 0.88);
    const groundY = this.roadY(0.88);
    const jumpArc = this.jumpT > 0 ? Math.sin((this.jumpT / 0.62) * Math.PI) * 38 : 0;
    const py = groundY - jumpArc;
    const tilt = Math.max(-0.32, Math.min(0.32, (this.visualLane - this.prevVisualLane) * 3.8));

    ctx.fillStyle = 'rgba(0,0,0,0.55)';
    ctx.beginPath();
    ctx.ellipse(px, groundY + 12, 16 + jumpArc * 0.25, 6, 0, 0, Math.PI * 2);
    ctx.fill();

    ctx.save();
    ctx.translate(px, py);
    ctx.rotate(tilt);
    // Pulsing golden Fever aura ring when streak >= 10
    if (this.streak >= 10 && !this.reducedMotion) {
      ctx.strokeStyle = '#fbbf24';
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.arc(0, 0, 22 + Math.sin(this.haloAngle * 4) * 3, 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.fillStyle = this.hasShield ? '#38bdf8' : this.streak >= 10 ? '#fbbf24' : accent;
    ctx.shadowColor = this.hasShield ? '#38bdf8' : this.streak >= 10 ? '#fbbf24' : accent;
    ctx.shadowBlur = this.reducedMotion ? 0 : 14;
    ctx.beginPath();
    ctx.arc(0, 0, 16, 0, Math.PI * 2);
    ctx.fill();
    ctx.shadowBlur = 0;
    ctx.fillStyle = '#000000';
    ctx.font = '900 14px system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('₹', 0, 1);
    ctx.restore();

    // Particles
    for (const pt of this.particles) {
      ctx.globalAlpha = Math.max(0, pt.life * 2);
      ctx.fillStyle = pt.color;
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, pt.size, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;

    // Floating popups
    for (const p of this.popups) {
      ctx.globalAlpha = Math.max(0, p.life);
      ctx.fillStyle = p.color;
      ctx.font = '900 14px ui-monospace, monospace';
      ctx.textAlign = 'center';
      ctx.fillText(p.text, p.x, p.y);
      ctx.globalAlpha = 1;
    }

    // Crimson vignette flash on hit
    if (this.flashSec > 0 && !this.reducedMotion) {
      ctx.fillStyle = `rgba(244,63,94,${(this.flashSec / 0.24) * 0.25})`;
      ctx.fillRect(0, 0, w, h);
    }

    ctx.restore();
  }

  private emitHud(): void {
    const nextGate = MILESTONE_GATES.find((g) => !this.triggeredGates.has(g.id)) || null;
    const prevThreshold = nextGate
      ? (MILESTONE_GATES[MILESTONE_GATES.indexOf(nextGate) - 1]?.capitalThreshold ?? STARTING_CAPITAL)
      : STARTING_CAPITAL;
    const progress = nextGate
      ? Math.max(0, Math.min(1, (this.capital - prevThreshold) / Math.max(1, nextGate.capitalThreshold - prevThreshold)))
      : 1;
    this.onHud({
      mode: this.mode,
      capital: Math.round(this.capital),
      peakCapital: Math.round(this.peakCapital),
      trust: this.trust,
      maxTrust: this.cfg.trustShields,
      streak: this.streak,
      streakMult: this.getStreakMult(),
      phase: this.phase,
      milestone: this.milestone,
      distance: Math.round(this.distance),
      paused: this.paused,
      hasShield: this.hasShield,
      gmpBoostSec: Math.ceil(this.gmpBoostSec),
      drhpLensSec: Math.ceil(this.drhpLensSec),
      toast: this.toastSec > 0 ? this.toast : '',
      activeGate: this.activeGate,
      nextGateCapital: nextGate?.capitalThreshold ?? null,
      nextGateProgress: progress,
      fever: this.streak >= 10
    });
  }
}
