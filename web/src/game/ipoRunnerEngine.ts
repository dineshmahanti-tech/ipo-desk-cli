import {
  ALLOTMENT_BARRIER,
  COMPOUND_ORBS,
  GREEN_SIGNALS,
  MACRO_EVENTS,
  MAX_TRUST,
  MILESTONE_GATES,
  POWER_UPS,
  RED_FLAGS,
  STARTING_CAPITAL,
  rankForCapital,
  type EntityDef,
  type GateDef,
  type MarketPhase
} from './ipoRunnerConfig';

export interface HudSnapshot {
  capital: number;
  peakCapital: number;
  trust: number;
  streak: number;
  phase: MarketPhase;
  milestone: number;
  distance: number;
  paused: boolean;
  hasShield: boolean;
  gmpBoostSec: number;
  drhpLensSec: number;
  toast: string;
  activeGate: GateDef | null;
}

export interface RunSummary {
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
  lane: number; // 0, 1, 2
  y: number; // 0 (horizon) -> 1 (player)
  def: EntityDef;
  hit: boolean;
}

interface FloatingPopup {
  x: number;
  y: number;
  text: string;
  color: string;
  life: number;
}

const LANE_COLORS: Record<MarketPhase, string> = {
  BULL: '#10b981',
  CHOP: '#f59e0b',
  BEAR: '#f43f5e',
  'LISTING DAY': '#38bdf8'
};

export class IpoRunnerEngine {
  private canvas: HTMLCanvasElement;
  private ctx: CanvasRenderingContext2D;
  private onHud: (s: HudSnapshot) => void;
  private onEnd: (s: RunSummary) => void;
  private raf = 0;
  private lastTs = 0;
  private width = 390;
  private height = 560;
  private reducedMotion = false;

  private running = false;
  private paused = false;
  private playerLane = 1;
  private visualLane = 1;
  private jumpT = 0; // >0 while jumping

  private capital = STARTING_CAPITAL;
  private peakCapital = STARTING_CAPITAL;
  private trust = MAX_TRUST;
  private streak = 0;
  private distance = 0;
  private milestone = 1;
  private phase: MarketPhase = 'BULL';
  private phaseTimer = 0;
  private hasShield = false;
  private gmpBoostSec = 0;
  private drhpLensSec = 0;
  private toast = '';
  private toastSec = 0;

  private items: SpawnItem[] = [];
  private popups: FloatingPopup[] = [];
  private spawnTimer = 0.7;
  private nextId = 1;
  private triggeredGates = new Set<number>();
  private activeGate: GateDef | null = null;
  private encountered = new Set<string>();
  private lastFatal: EntityDef | null = null;
  private scrollOff = 0;
  private hudTick = 0;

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
    this.height = Math.max(360, rect.height || 540);
    this.canvas.width = Math.round(this.width * dpr);
    this.canvas.height = Math.round(this.height * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  start(): void {
    this.playerLane = 1;
    this.visualLane = 1;
    this.jumpT = 0;
    this.capital = STARTING_CAPITAL;
    this.peakCapital = STARTING_CAPITAL;
    this.trust = MAX_TRUST;
    this.streak = 0;
    this.distance = 0;
    this.milestone = 1;
    this.phase = 'BULL';
    this.phaseTimer = 0;
    this.hasShield = false;
    this.gmpBoostSec = 0;
    this.drhpLensSec = 0;
    this.toast = 'DAY 1 RETAIL';
    this.toastSec = 1.4;
    this.items = [];
    this.popups = [];
    this.spawnTimer = 0.6;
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
    if (this.activeGate) {
      this.resolveGate('left');
      return;
    }
    this.playerLane = Math.max(0, this.playerLane - 1);
    navigator.vibrate?.(10);
  }

  moveRight(): void {
    if (!this.running || this.paused) return;
    if (this.activeGate) {
      this.resolveGate('right');
      return;
    }
    this.playerLane = Math.min(2, this.playerLane + 1);
    navigator.vibrate?.(10);
  }

  jump(): void {
    if (!this.running || this.paused || this.activeGate || this.jumpT > 0) return;
    this.jumpT = 0.58;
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
      this.phaseTimer = 14;
      this.showToast('BEAR MARKET', 'DODGE HYPE', '#f43f5e');
    } else if (g.id === 4) {
      if (choice === 'left') {
        if (this.trust >= MAX_TRUST) {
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
    this.emitHud();
  }

  private loop = (ts: number): void => {
    if (!this.running) return;
    const rawDt = (ts - this.lastTs) / 1000;
    this.lastTs = ts;
    const dt = Math.min(0.05, Math.max(0.001, rawDt));

    if (!this.paused && !this.activeGate) {
      this.update(dt);
    }
    this.render();
    this.raf = requestAnimationFrame(this.loop);
  };

  private update(dt: number): void {
    const baseSpeed = this.phase === 'BEAR' ? 0.56 : this.milestone >= 5 ? 0.58 : 0.44;
    const speed = baseSpeed * (this.gmpBoostSec > 0 ? 1.28 : 1);
    this.distance += dt * speed * 100;
    this.scrollOff = (this.scrollOff + dt * speed * 4) % 1;

    if (this.jumpT > 0) this.jumpT = Math.max(0, this.jumpT - dt);
    if (this.gmpBoostSec > 0) this.gmpBoostSec = Math.max(0, this.gmpBoostSec - dt);
    if (this.drhpLensSec > 0) this.drhpLensSec = Math.max(0, this.drhpLensSec - dt);
    if (this.toastSec > 0) this.toastSec = Math.max(0, this.toastSec - dt);
    if (this.phaseTimer > 0) {
      this.phaseTimer -= dt;
      if (this.phaseTimer <= 0) this.phase = 'BULL';
    }

    const lerpRate = this.reducedMotion ? 1 : Math.min(1, dt * 14);
    this.visualLane += (this.playerLane - this.visualLane) * lerpRate;

    this.spawnTimer -= dt;
    if (this.spawnTimer <= 0) {
      this.spawnWave();
      this.spawnTimer = this.phase === 'BEAR' ? 0.85 : 1.05;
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
        this.applyEntity(item.def);
      }
    }
    this.items = this.items.filter((i) => i.y < 1.12 && !i.hit);
    this.popups = this.popups
      .map((p) => ({ ...p, y: p.y - dt * 52, life: p.life - dt }))
      .filter((p) => p.life > 0);

    // Check milestones
    for (const g of MILESTONE_GATES) {
      if (this.capital >= g.capitalThreshold && !this.triggeredGates.has(g.id)) {
        this.triggeredGates.add(g.id);
        this.activeGate = g;
        this.emitHud();
        return;
      }
    }

    // Check end condition
    if (this.capital <= 0 || this.trust <= 0) {
      this.running = false;
      this.onEnd({
        finalCapital: Math.max(0, Math.round(this.capital)),
        peakCapital: Math.round(this.peakCapital),
        highestMilestone: this.milestone,
        rank: rankForCapital(this.peakCapital),
        fatalCause: this.lastFatal?.label || 'Capital depleted',
        fatalLesson: this.lastFatal?.lesson || 'Always verify QIB demand and fresh-vs-OFS split before applying.',
        encounteredIds: Array.from(this.encountered)
      });
      return;
    }

    this.hudTick += dt;
    if (this.hudTick >= 0.1) {
      this.hudTick = 0;
      this.emitHud();
    }
  }

  private spawnWave(): void {
    const r = Math.random();
    // Occasional full-width jumpable barrier
    if (r < 0.09) {
      for (let lane = 0; lane < 3; lane++) {
        this.items.push({ id: this.nextId++, lane, y: 0.02, def: ALLOTMENT_BARRIER, hit: false });
      }
      return;
    }

    // Guarantee at least 1 safe lane (never block all 3 lanes with unavoidable red flags)
    const lanes = [0, 1, 2].sort(() => Math.random() - 0.5);
    const poolGreen = this.milestone >= 5 ? [...GREEN_SIGNALS, ...COMPOUND_ORBS] : GREEN_SIGNALS;
    const redProb = this.phase === 'BEAR' ? 0.65 : 0.48;

    const firstDef = Math.random() < 0.14
      ? POWER_UPS[Math.floor(Math.random() * POWER_UPS.length)]
      : poolGreen[Math.floor(Math.random() * poolGreen.length)];
    this.items.push({ id: this.nextId++, lane: lanes[0], y: 0.02, def: firstDef, hit: false });

    if (Math.random() < redProb) {
      const red = RED_FLAGS[Math.floor(Math.random() * RED_FLAGS.length)];
      this.items.push({ id: this.nextId++, lane: lanes[1], y: 0.02, def: red, hit: false });
    }
    if (Math.random() < 0.25) {
      const extra = Math.random() < 0.12
        ? MACRO_EVENTS[Math.floor(Math.random() * MACRO_EVENTS.length)]
        : RED_FLAGS[Math.floor(Math.random() * RED_FLAGS.length)];
      this.items.push({ id: this.nextId++, lane: lanes[2], y: 0.02, def: extra, hit: false });
    }
  }

  private applyEntity(def: EntityDef): void {
    this.encountered.add(def.id);
    const mult = this.gmpBoostSec > 0 ? 2 : 1;

    if (def.kind === 'powerup') {
      if (def.id === 'gmp_boost') this.gmpBoostSec = 5;
      if (def.id === 'stoploss_shield') this.hasShield = true;
      if (def.id === 'drhp_lens') this.drhpLensSec = 5;
      this.showToast(def.toast, def.short, '#a855f7');
      return;
    }

    if (def.kind === 'macro') {
      if (def.id === 'global_selloff') {
        this.phase = 'BEAR';
        this.phaseTimer = 8;
        this.capital = Math.max(0, Math.round(this.capital * 0.95));
        this.showToast('BEAR WAVE', '-5%', '#f43f5e');
      } else {
        this.capital += def.cashDelta || 0;
        this.phase = 'BULL';
        this.phaseTimer = 6;
        this.showToast('RATE CUT', '+₹3,000', '#10b981');
      }
      this.peakCapital = Math.max(this.peakCapital, this.capital);
      return;
    }

    if (def.kind === 'red' || def.kind === 'barrier') {
      if (this.hasShield) {
        this.hasShield = false;
        this.showToast('SHIELDED', 'HIT BLOCKED', '#38bdf8');
        return;
      }
      this.streak = 0;
      this.lastFatal = def;
      if (def.trustDelta) {
        this.trust = Math.max(0, this.trust + def.trustDelta);
        this.showToast(def.toast, '-1 TRUST', '#f43f5e');
      } else if (def.cashPct) {
        const loss = Math.round(this.capital * Math.abs(def.cashPct));
        this.capital = Math.max(0, this.capital - loss);
        this.showToast(def.toast, `-₹${loss.toLocaleString('en-IN')}`, '#f43f5e');
      }
      navigator.vibrate?.([20, 20, 20]);
      return;
    }

    // Green or Compounder orb
    this.streak += 1;
    if (def.trustDelta) {
      this.trust = Math.min(MAX_TRUST, this.trust + def.trustDelta);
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
    const px = this.laneX(this.visualLane, 0.86);
    this.popups.push({ x: px, y: this.height * 0.72, text: popup, color, life: 0.9 });
  }

  private laneX(lane: number, yNorm: number): number {
    const cx = this.width / 2;
    const topW = this.width * 0.24;
    const botW = this.width * 0.94;
    const roadW = topW + (botW - topW) * yNorm;
    const laneW = roadW / 3;
    return cx - roadW / 2 + laneW * (lane + 0.5);
  }

  private roadY(yNorm: number): number {
    const topY = this.height * 0.14;
    const botY = this.height * 0.96;
    return topY + (botY - topY) * Math.pow(yNorm, 1.35);
  }

  private render(): void {
    const ctx = this.ctx;
    const w = this.width;
    const h = this.height;
    const accent = LANE_COLORS[this.phase];

    ctx.fillStyle = '#000000';
    ctx.fillRect(0, 0, w, h);

    // Glowing perspective highway
    const topY = this.roadY(0);
    const botY = this.roadY(1);
    const topL = this.laneX(-0.5, 0);
    const topR = this.laneX(2.5, 0);
    const botL = this.laneX(-0.5, 1);
    const botR = this.laneX(2.5, 1);

    ctx.fillStyle = '#09090b';
    ctx.beginPath();
    ctx.moveTo(topL, topY);
    ctx.lineTo(topR, topY);
    ctx.lineTo(botR, botY);
    ctx.lineTo(botL, botY);
    ctx.closePath();
    ctx.fill();

    ctx.strokeStyle = accent;
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(topL, topY);
    ctx.lineTo(botL, botY);
    ctx.moveTo(topR, topY);
    ctx.lineTo(botR, botY);
    ctx.stroke();

    // Inner lane dividers
    ctx.strokeStyle = 'rgba(255,255,255,0.16)';
    ctx.lineWidth = 1.5;
    ctx.setLineDash([12, 12]);
    ctx.lineDashOffset = -this.scrollOff * 48;
    for (const div of [0.5, 1.5]) {
      ctx.beginPath();
      ctx.moveTo(this.laneX(div, 0), topY);
      ctx.lineTo(this.laneX(div, 1), botY);
      ctx.stroke();
    }
    ctx.setLineDash([]);

    // Spawned entities
    for (const item of this.items) {
      const x = this.laneX(item.lane, item.y);
      const y = this.roadY(item.y);
      const scale = 0.42 + item.y * 0.72;
      const bw = 64 * scale;
      const bh = 38 * scale;
      const isTrapHighlighted = this.drhpLensSec > 0 && item.def.id === 'hype_gmp';

      const bg = item.def.kind === 'green' || item.def.kind === 'compound'
        ? '#052e22'
        : item.def.kind === 'red' || item.def.kind === 'barrier'
          ? '#3b0b19'
          : '#261447';
      const br = item.def.kind === 'green' || item.def.kind === 'compound'
        ? '#10b981'
        : item.def.kind === 'red' || item.def.kind === 'barrier'
          ? '#f43f5e'
          : '#a855f7';

      ctx.fillStyle = bg;
      ctx.strokeStyle = isTrapHighlighted ? '#ff2a55' : br;
      ctx.lineWidth = isTrapHighlighted ? 3 : 1.8;
      if (isTrapHighlighted) ctx.setLineDash([5, 3]);
      ctx.beginPath();
      ctx.roundRect(x - bw / 2, y - bh / 2, bw, bh, 8 * scale);
      ctx.fill();
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.fillStyle = '#f1f5f9';
      ctx.font = `700 ${Math.max(8, Math.round(10 * scale))}px system-ui, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(`${item.def.icon} ${item.def.short}`, x, y);
    }

    // Player token
    const px = this.laneX(this.visualLane, 0.88);
    const jumpArc = this.jumpT > 0 ? Math.sin((this.jumpT / 0.58) * Math.PI) * 34 : 0;
    const py = this.roadY(0.88) - jumpArc;
    ctx.fillStyle = this.hasShield ? '#38bdf8' : '#10b981';
    ctx.beginPath();
    ctx.arc(px, py, 16, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#000000';
    ctx.font = '900 14px system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('₹', px, py + 1);

    // Floating popups
    for (const p of this.popups) {
      ctx.globalAlpha = Math.max(0, p.life);
      ctx.fillStyle = p.color;
      ctx.font = '900 14px ui-monospace, monospace';
      ctx.fillText(p.text, p.x, p.y);
      ctx.globalAlpha = 1;
    }
  }

  private emitHud(): void {
    this.onHud({
      capital: Math.round(this.capital),
      peakCapital: Math.round(this.peakCapital),
      trust: this.trust,
      streak: this.streak,
      phase: this.phase,
      milestone: this.milestone,
      distance: Math.round(this.distance),
      paused: this.paused,
      hasShield: this.hasShield,
      gmpBoostSec: Math.ceil(this.gmpBoostSec),
      drhpLensSec: Math.ceil(this.drhpLensSec),
      toast: this.toastSec > 0 ? this.toast : '',
      activeGate: this.activeGate
    });
  }
}
