/** Deterministic canvas game loop for IPO Runner, with frame-bounded physics and no per-frame telemetry. */
import {
  ALLOTMENT_BARRIER,
  ALL_DEFS,
  COMPOUND_ORBS,
  LEVELS,
  MACRO_EVENTS,
  MILESTONE_GATES,
  MODE_CONFIGS,
  POWER_UPS,
  STARTING_CAPITAL,
  rankForCapital,
  type DifficultyMode,
  type EntityDef,
  type GateDef,
  type LevelDef,
  type MarketPhase,
  type ModeConfig
} from './ipoRunnerConfig';
import { drawEntityIcon } from './ipoRunnerIcons';
import { runnerAudio } from './ipoRunnerAudio';
import { createTraceId, debugLog } from '../utils/debugLog';

export interface HudSnapshot {
  mode: DifficultyMode;
  level: number;
  levelName: string;
  levelBanner: string;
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
  levelReached: number;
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

interface Star {
  x: number;
  y: number;
  r: number;
  spd: number;
}

const PHASE_RGB: Record<MarketPhase, [number, number, number]> = {
  BULL: [16, 185, 129],
  CHOP: [245, 158, 11],
  BEAR: [244, 63, 94],
  'LISTING DAY': [56, 189, 248]
};

const JUMP_DURATION = 0.92; // generous airtime so jumping barriers feels crisp & fair
const SIDE_TICKER = ['QIB', 'DRHP', 'ANCHOR', 'FRESH', 'OFS', 'GMP', 'P/E', 'DII', 'CAPEX', 'LISTING'];

/** Own canvas sizing, input state, game physics, drawing, and final run summary callbacks. */
export class IpoRunnerEngine {
  private canvas: HTMLCanvasElement;
  private ctx: CanvasRenderingContext2D;
  private onHud: (s: HudSnapshot) => void;
  private onEnd: (s: RunSummary) => void;
  private raf = 0;
  private lastTs = 0;
  // Why: Keep the canvas's initial logical width aligned with the supported 390px mobile layout.
  private width = 390;
  private height = 700;
  private reducedMotion = false;

  private mode: DifficultyMode = 'intermediate';
  private cfg: ModeConfig = MODE_CONFIGS.intermediate;
  private running = false;
  private paused = false;
  private playerLane = 1;
  private visualLane = 1;
  private prevVisualLane = 1;
  private jumpT = 0;
  private jumpBuffered = false;

  private capital = STARTING_CAPITAL;
  private peakCapital = STARTING_CAPITAL;
  private trust = 3;
  private streak = 0;
  private distance = 0;
  private milestone = 1;
  private curLevel = 1;
  private levelBanner = '';
  private levelBannerSec = 0;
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
  private stars: Star[] = [];
  private spawnTimer = 0.8;
  private nextId = 1;
  private triggeredGates = new Set<number>();
  private activeGate: GateDef | null = null;
  private encountered = new Set<string>();
  private lastFatal: EntityDef | null = null;
  private scrollOff = 0;
  private hudTick = 0;
  private haloAngle = 0;
  private runTraceId = createTraceId();
  private deltaClampCount = 0;
  private deltaClampScheduled = false;
  private stateAnomalyReported = false;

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
    this.stars = Array.from({ length: 32 }, () => ({
      x: Math.random(),
      y: Math.random() * 0.28,
      r: 0.7 + Math.random() * 1.4,
      spd: 0.004 + Math.random() * 0.012
    }));
    this.resize();
  }

  resize(): void {
    const rect = this.canvas.getBoundingClientRect();
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    // Why: Scale the backing bitmap by device pixel ratio while keeping game coordinates in CSS pixels.
    this.width = Math.max(300, rect.width || window.innerWidth || 390);
    this.height = Math.max(360, rect.height || window.innerHeight - 100 || 640);
    this.canvas.width = Math.round(this.width * dpr);
    this.canvas.height = Math.round(this.height * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  start(mode: DifficultyMode = this.mode): void {
    const isRestart = this.lastTs > 0;
    this.runTraceId = createTraceId();
    this.deltaClampCount = 0;
    this.stateAnomalyReported = false;
    this.mode = mode;
    this.cfg = MODE_CONFIGS[mode];
    this.playerLane = 1;
    this.visualLane = 1;
    this.prevVisualLane = 1;
    this.jumpT = 0;
    this.jumpBuffered = false;
    this.capital = STARTING_CAPITAL;
    this.peakCapital = STARTING_CAPITAL;
    this.trust = this.cfg.trustShields;
    this.streak = 0;
    this.distance = 0;
    this.milestone = 1;
    this.curLevel = 1;
    this.levelBanner = `LVL 1 · ${LEVELS[0].name.toUpperCase()}`;
    this.levelBannerSec = 2.0;
    this.phase = 'BULL';
    this.phaseTimer = 0;
    this.curRgb = [...PHASE_RGB.BULL];
    this.hasShield = false;
    this.gmpBoostSec = 0;
    this.drhpLensSec = this.cfg.autoLensSeconds;
    this.elapsedSec = 0;
    this.shakeSec = 0;
    this.flashSec = 0;
    this.hitstopSec = 0;
    this.toast = '';
    this.toastSec = 0;
    this.items = [];
    this.popups = [];
    this.particles = [];
    this.trail = [];
    this.spawnTimer = 0.7;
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
    debugLog.info(isRestart ? 'game.reset' : 'game.started', {
      mode,
      viewport: { width: this.width, height: this.height }
    }, { traceId: this.runTraceId });
  }

  stop(): void {
    const wasRunning = this.running;
    this.running = false;
    cancelAnimationFrame(this.raf);
    if (wasRunning) {
      debugLog.info('game.stopped', { paused: this.paused }, { traceId: this.runTraceId });
      this.flushDeltaClampLog();
    }
  }

  togglePause(): void {
    if (!this.running || this.activeGate) return;
    this.paused = !this.paused;
    this.lastTs = performance.now();
    this.emitHud();
    debugLog.debug(this.paused ? 'game.paused' : 'game.resumed', {}, { traceId: this.runTraceId });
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
    if (!this.running || this.paused || this.activeGate) return;
    if (this.jumpT > 0.16) {
      this.jumpBuffered = true; // buffer jump right before landing
      return;
    }
    if (this.jumpT <= 0.16) {
      this.jumpT = JUMP_DURATION;
      this.jumpBuffered = false;
      runnerAudio.jump();
      navigator.vibrate?.(15);
    }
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

  private getCurrentLevel(): LevelDef {
    let found = LEVELS[0];
    for (const lv of LEVELS) {
      if (this.distance >= lv.minDistance) found = lv;
    }
    return found;
  }

  private getStreakMult(): number {
    return Math.min(this.cfg.maxStreakMult, this.cfg.scoreMultBase + Math.floor(this.streak / 5));
  }

  private loop = (ts: number): void => {
    if (!this.running) return;
    const rawDt = (ts - this.lastTs) / 1000;
    const safeDt = Number.isFinite(rawDt) ? rawDt : 0.001;
    const dt = Math.min(0.05, Math.max(0.001, safeDt));
    if (!Number.isFinite(rawDt) || rawDt < 0.001 || rawDt > 0.05) this.queueDeltaClampLog(rawDt);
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
    const lv = this.getCurrentLevel();
    if (lv.level > this.curLevel) {
      this.curLevel = lv.level;
      this.levelBanner = `LVL ${lv.level} · ${lv.name.toUpperCase()} — ${lv.tagline}`;
      this.levelBannerSec = 2.4;
      runnerAudio.milestone();
    }

    const phaseMul = this.phase === 'BEAR' ? 1.15 : 1;
    const boostMul = this.gmpBoostSec > 0 ? 1.24 : 1;
    const speed = (this.cfg.baseSpeed * 0.86 + lv.speedBonus) * phaseMul * boostMul;
    this.distance += dt * speed * 115;
    this.scrollOff = (this.scrollOff + dt * speed * 4.2) % 1;

    if (this.jumpT > 0) {
      this.jumpT = Math.max(0, this.jumpT - dt);
      if (this.jumpT === 0 && this.jumpBuffered) {
        this.jumpT = JUMP_DURATION;
        this.jumpBuffered = false;
        runnerAudio.jump();
      }
    }
    if (this.gmpBoostSec > 0) this.gmpBoostSec = Math.max(0, this.gmpBoostSec - dt);
    if (this.drhpLensSec > 0) this.drhpLensSec = Math.max(0, this.drhpLensSec - dt);
    if (this.toastSec > 0) this.toastSec = Math.max(0, this.toastSec - dt);
    if (this.levelBannerSec > 0) this.levelBannerSec = Math.max(0, this.levelBannerSec - dt);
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

    const px = this.laneX(this.visualLane, 0.86);
    const jumpArc = this.getJumpArc();
    const py = this.roadY(0.86) - jumpArc;
    if (!this.reducedMotion) {
      this.trail.push({ x: px, y: py + 12, life: 0.24 });
      this.trail = this.trail.map((t) => ({ ...t, y: t.y + dt * 95, life: t.life - dt })).filter((t) => t.life > 0);
      for (const st of this.stars) {
        st.x = (st.x + st.spd * dt) % 1;
      }
    }

    this.spawnTimer -= dt;
    if (this.spawnTimer <= 0) {
      this.spawnWave(lv);
      const jitter = 0.94 + Math.random() * 0.14;
      this.spawnTimer = Math.max(0.75, this.cfg.spawnInterval * lv.spawnFactor * jitter);
    }

    for (const item of this.items) {
      item.y += dt * speed;
      if (!item.hit && item.y >= 0.80 && item.y <= 0.93 && item.lane === this.playerLane) {
        // Generous jump clearance over barriers (any jump height > 4px clears cleanly!)
        if (item.def.kind === 'barrier' && this.jumpT > 0.05) {
          this.streak += 1;
          item.hit = true;
          this.showToast('SKIPPED!', 'CLEAN JUMP', '#38bdf8');
          runnerAudio.pickup(this.streak);
          continue;
        }
        item.hit = true;
        this.applyEntity(item.def, px, py);
      }
    }
    this.items = this.items.filter((i) => i.y < 1.12 && !i.hit);
    this.popups = this.popups.map((p) => ({ ...p, y: p.y - dt * 58, life: p.life - dt })).filter((p) => p.life > 0);
    this.particles = this.particles
      .map((pt) => ({ ...pt, x: pt.x + pt.vx * dt, y: pt.y + pt.vy * dt, life: pt.life - dt }))
      .filter((pt) => pt.life > 0);

    if (!this.stateAnomalyReported && ![this.capital, this.peakCapital, this.trust, this.distance].every(Number.isFinite)) {
      this.stateAnomalyReported = true;
      this.queueDebugEvent('game.state_anomaly', { mode: this.mode });
    }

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
      const summary: RunSummary = {
        mode: this.mode,
        finalCapital: Math.max(0, Math.round(this.capital)),
        peakCapital: Math.round(this.peakCapital),
        highestMilestone: this.milestone,
        levelReached: this.curLevel,
        rank: rankForCapital(this.peakCapital, this.mode),
        fatalCause: this.lastFatal?.label || 'Capital depleted',
        fatalLesson: this.lastFatal?.lesson || 'Always check QIB demand and fresh-vs-OFS split before applying.',
        encounteredIds: Array.from(this.encountered)
      };
      this.queueDebugEvent('game.over', {
        mode: summary.mode,
        levelReached: summary.levelReached,
        fatalEntityPresent: Boolean(this.lastFatal)
      });
      this.onEnd(summary);
      return;
    }

    this.hudTick += dt;
    if (this.hudTick >= 0.08) {
      this.hudTick = 0;
      this.emitHud();
    }
  }

  private queueDebugEvent(event: string, payload: Record<string, unknown>): void {
    const traceId = this.runTraceId;
    setTimeout(() => debugLog.debug(event, payload, { traceId }), 0);
  }

  private queueDeltaClampLog(rawDt: number): void {
    this.deltaClampCount += 1;
    if (this.deltaClampScheduled) return;
    this.deltaClampScheduled = true;
    const reason = Number.isFinite(rawDt) ? 'frame_delta_bounds' : 'non_finite_delta';
    // Why: Defer telemetry out of the animation callback and aggregate nearby frame clamps.
    setTimeout(() => this.flushDeltaClampLog(reason), 0);
  }

  private flushDeltaClampLog(reason = 'stopped'): void {
    if (!this.deltaClampCount) return;
    const count = this.deltaClampCount;
    this.deltaClampCount = 0;
    this.deltaClampScheduled = false;
    debugLog.debug('game.delta_time_clamped', { count, reason }, { traceId: this.runTraceId });
  }

  private getJumpArc(): number {
    if (this.jumpT <= 0) return 0;
    const t = 1 - this.jumpT / JUMP_DURATION; // 0 -> 1
    // Slight apex hang-time curve so jumping feels responsive and generous
    return Math.sin(t * Math.PI) ** 0.85 * Math.min(72, this.height * 0.11);
  }

  private spawnWave(lv: LevelDef): void {
    // Only spawn full-width jump barriers starting Level 3 (never overwhelm beginners!)
    if (lv.allowBarriers && Math.random() < 0.14) {
      for (let lane = 0; lane < 3; lane++) {
        this.items.push({ id: this.nextId++, lane, y: 0.02, def: ALLOTMENT_BARRIER, hit: false, isFakeout: false });
      }
      return;
    }

    const lanes = [0, 1, 2].sort(() => Math.random() - 0.5);
    const greenPool = lv.greenIds.map((id) => ALL_DEFS[id]).filter(Boolean);
    const redPool = lv.redIds.map((id) => ALL_DEFS[id]).filter(Boolean);
    const pickGreen = this.milestone >= 5 && Math.random() < 0.35
      ? COMPOUND_ORBS[Math.floor(Math.random() * COMPOUND_ORBS.length)]
      : greenPool[Math.floor(Math.random() * greenPool.length)];

    // Level 1: ALWAYS exactly 1 clear item per wave so player reads & learns comfortably!
    if (lv.maxItemsPerWave === 1) {
      const def = Math.random() < 0.62
        ? pickGreen
        : redPool[Math.floor(Math.random() * redPool.length)];
      this.items.push({ id: this.nextId++, lane: lanes[0], y: 0.02, def, hit: false, isFakeout: false });
      return;
    }

    // Level 2+: Guaranteed 1 safe lane, max 2 clear items (never a cluttered 3-lane wall!)
    const firstDef = lv.allowPowerups && Math.random() < 0.18
      ? POWER_UPS[Math.floor(Math.random() * POWER_UPS.length)]
      : pickGreen;
    this.items.push({ id: this.nextId++, lane: lanes[0], y: 0.02, def: firstDef, hit: false, isFakeout: false });

    const secondProb = this.phase === 'BEAR' ? this.cfg.bearRedProb : this.cfg.redProb;
    if (Math.random() < secondProb) {
      const def2 = lv.allowMacro && Math.random() < 0.14
        ? MACRO_EVENTS[Math.floor(Math.random() * MACRO_EVENTS.length)]
        : redPool[Math.floor(Math.random() * redPool.length)];
      const isFakeout = def2.id === 'hype_gmp' && Math.random() < this.cfg.fakeoutProb;
      this.items.push({ id: this.nextId++, lane: lanes[1], y: 0.02, def: def2, hit: false, isFakeout });
    }
  }

  private burst(x: number, y: number, color: string, count = 12): void {
    if (this.reducedMotion) return;
    for (let i = 0; i < count; i++) {
      const a = (Math.PI * 2 * i) / count + Math.random() * 0.4;
      const spd = 75 + Math.random() * 120;
      this.particles.push({ x, y, vx: Math.cos(a) * spd, vy: Math.sin(a) * spd, color, life: 0.42 + Math.random() * 0.22, size: 2.5 + Math.random() * 3 });
    }
  }

  private applyEntity(def: EntityDef, px: number, py: number): void {
    this.encountered.add(def.id);
    const mult = this.getStreakMult() * (this.gmpBoostSec > 0 ? 2 : 1);

    if (def.kind === 'powerup') {
      if (def.id === 'gmp_boost') this.gmpBoostSec = 5;
      if (def.id === 'stoploss_shield') this.hasShield = true;
      if (def.id === 'drhp_lens') this.drhpLensSec = 6;
      this.burst(px, py, '#a855f7', 14);
      runnerAudio.powerup();
      this.showToast(def.toast, def.short, '#c084fc');
      return;
    }

    if (def.kind === 'macro') {
      if (def.id === 'global_selloff') {
        this.phase = 'BEAR';
        this.phaseTimer = 8;
        this.capital = Math.max(0, Math.round(this.capital * 0.95));
        this.burst(px, py, '#f43f5e', 12);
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
        this.burst(px, py, '#38bdf8', 14);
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
      this.burst(px, py, '#f43f5e', 14);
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
    this.burst(px, py, this.streak >= 10 ? '#fbbf24' : '#10b981', this.streak >= 10 ? 16 : 12);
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
    this.popups.push({ x: this.laneX(this.visualLane, 0.85), y: this.height * 0.72, text: popup, color, life: 0.95 });
  }

  private isWide(): boolean {
    return this.width >= 700;
  }

  private laneX(lane: number, yNorm: number): number {
    const cx = this.width / 2;
    const topW = this.isWide() ? Math.min(360, this.width * 0.22) : this.width * 0.26;
    const botW = this.isWide() ? Math.min(820, this.width * 0.64) : this.width * 0.96;
    const roadW = topW + (botW - topW) * yNorm;
    return cx - roadW / 2 + (roadW / 3) * (lane + 0.5);
  }

  private roadY(yNorm: number): number {
    const topFrac = this.isWide() ? 0.18 : 0.15;
    return this.height * topFrac + this.height * (0.95 - topFrac) * Math.pow(yNorm, 1.42);
  }

  private render(): void {
    const ctx = this.ctx;
    const w = this.width;
    const h = this.height;
    const wide = this.isWide();
    const [r, g, b] = this.curRgb.map((v) => Math.round(v));
    const accent = `rgb(${r},${g},${b})`;
    const topY = this.roadY(0);
    const botY = this.roadY(1);

    ctx.save();
    if (this.shakeSec > 0 && !this.reducedMotion) {
      const mag = (this.shakeSec / 0.24) * 5;
      ctx.translate((Math.random() - 0.5) * mag, (Math.random() - 0.5) * mag);
    }

    // Pure OLED black sky
    ctx.fillStyle = '#000000';
    ctx.fillRect(0, 0, w, h);

    // Subtle parallax stars
    ctx.fillStyle = 'rgba(241,245,249,0.35)';
    for (const st of this.stars) {
      ctx.beginPath();
      ctx.arc(st.x * w, st.y * h, st.r, 0, Math.PI * 2);
      ctx.fill();
    }

    // Horizon glow + synthwave sun arc
    const hGrad = ctx.createRadialGradient(w / 2, topY, 12, w / 2, topY, wide ? w * 0.48 : w * 0.72);
    hGrad.addColorStop(0, `rgba(${r},${g},${b},0.28)`);
    hGrad.addColorStop(0.45, `rgba(${r},${g},${b},0.08)`);
    hGrad.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = hGrad;
    ctx.fillRect(0, 0, w, h * 0.55);

    // Dalal Street skyline silhouette
    ctx.fillStyle = `rgba(${r},${g},${b},0.11)`;
    const towerCount = wide ? 18 : 11;
    for (let i = 0; i < towerCount; i++) {
      const fx = (i + 0.5) / towerCount;
      const th = 22 + ((i * 37) % 44) * (wide ? 1.3 : 1);
      const tw = (w / towerCount) * 0.62;
      ctx.fillRect(w * fx - tw / 2, topY - th + 2, tw, th);
    }

    // Outer widescreen structural floor grid + vertical ticker rails (laptop/desktop only!)
    if (wide) {
      ctx.strokeStyle = `rgba(${r},${g},${b},0.09)`;
      ctx.lineWidth = 1;
      for (let i = 0; i < 8; i++) {
        const yn = (i / 8 + this.scrollOff * (1 / 8)) % 1;
        const gy = topY + (h - topY) * Math.pow(yn, 1.42);
        ctx.beginPath();
        ctx.moveTo(0, gy);
        ctx.lineTo(w, gy);
        ctx.stroke();
      }
      ctx.fillStyle = `rgba(${r},${g},${b},0.22)`;
      ctx.font = '800 11px ui-monospace, monospace';
      ctx.textAlign = 'center';
      SIDE_TICKER.forEach((lbl, idx) => {
        const ty = ((idx / SIDE_TICKER.length + this.scrollOff * 0.14) % 1) * (h - topY) + topY;
        ctx.fillText(lbl, 46, ty);
        ctx.fillText(lbl, w - 46, ty);
      });
    }

    // 3D perspective highway
    const topL = this.laneX(-0.5, 0);
    const topR = this.laneX(2.5, 0);
    const botL = this.laneX(-0.5, 1);
    const botR = this.laneX(2.5, 1);

    const roadGrad = ctx.createLinearGradient(0, topY, 0, botY);
    roadGrad.addColorStop(0, `rgba(${r},${g},${b},0.08)`);
    roadGrad.addColorStop(0.25, '#09090d');
    roadGrad.addColorStop(1, '#040406');
    ctx.fillStyle = roadGrad;
    ctx.beginPath();
    ctx.moveTo(topL, topY);
    ctx.lineTo(topR, topY);
    ctx.lineTo(botR, botY);
    ctx.lineTo(botL, botY);
    ctx.closePath();
    ctx.fill();

    // Glowing double outer rails
    ctx.strokeStyle = accent;
    ctx.lineWidth = wide ? 3.5 : 2.8;
    ctx.shadowColor = accent;
    ctx.shadowBlur = this.reducedMotion ? 0 : 12;
    ctx.beginPath();
    ctx.moveTo(topL, topY);
    ctx.lineTo(botL, botY);
    ctx.moveTo(topR, topY);
    ctx.lineTo(botR, botY);
    ctx.stroke();
    ctx.shadowBlur = 0;

    // Receding road stripes
    ctx.strokeStyle = 'rgba(255,255,255,0.08)';
    ctx.lineWidth = 1.2;
    for (let i = 0; i < 8; i++) {
      const yn = (i / 8 + this.scrollOff * (1 / 8)) % 1;
      const ry = this.roadY(yn);
      ctx.beginPath();
      ctx.moveTo(this.laneX(-0.5, yn), ry);
      ctx.lineTo(this.laneX(2.5, yn), ry);
      ctx.stroke();
    }

    // Dashed lane dividers
    ctx.strokeStyle = 'rgba(255,255,255,0.2)';
    ctx.lineWidth = 1.6;
    ctx.setLineDash([16, 18]);
    ctx.lineDashOffset = -this.scrollOff * 64;
    for (const div of [0.5, 1.5]) {
      ctx.beginPath();
      ctx.moveTo(this.laneX(div, 0), topY);
      ctx.lineTo(this.laneX(div, 1), botY);
      ctx.stroke();
    }
    ctx.setLineDash([]);

    // Runner trail ribbon
    for (const t of this.trail) {
      ctx.globalAlpha = Math.max(0, t.life * 2);
      ctx.fillStyle = this.hasShield ? '#38bdf8' : this.streak >= 10 ? '#fbbf24' : accent;
      ctx.beginPath();
      ctx.arc(t.x, t.y, 11 * (t.life / 0.24), 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;

    // Spawned entities with distinct crystal / hazard-hex / orbital / striped-barrier silhouettes
    const baseScale = wide ? 1.18 : 1.0;
    for (const item of this.items) {
      const x = this.laneX(item.lane, item.y);
      const y = this.roadY(item.y);
      const scale = (0.48 + item.y * 0.78) * baseScale;
      const revealed = this.drhpLensSec > 0 || item.y >= 0.48;
      const disguised = item.isFakeout && !revealed;

      if (item.def.kind === 'barrier') {
        const bw = (wide ? 115 : 88) * scale;
        const bh = 28 * scale;
        ctx.fillStyle = '#3b0a18';
        ctx.strokeStyle = '#f43f5e';
        ctx.lineWidth = 2.4;
        ctx.beginPath();
        ctx.roundRect(x - bw / 2, y - bh / 2, bw, bh, 6 * scale);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = '#fda4af';
        ctx.font = `900 ${Math.max(9, Math.round(10 * scale))}px system-ui, sans-serif`;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText('▲ SKIP ▲', x, y);
        continue;
      }

      const bw = 78 * scale;
      const bh = (this.cfg.showHints ? 56 : 46) * scale;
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
      const fillCol = disguised ? '#2b1d05' : isGreen ? '#04291d' : isPower ? '#21113b' : '#320814';

      ctx.save();
      ctx.fillStyle = fillCol;
      ctx.strokeStyle = strokeCol;
      ctx.lineWidth = exposedTrap ? 3 : 2;
      if (exposedTrap) ctx.setLineDash([5, 3]);
      ctx.shadowColor = strokeCol;
      ctx.shadowBlur = this.reducedMotion ? 0 : 9 * scale;

      if (isPower) {
        // Spinning orbital halo + circle badge
        ctx.beginPath();
        ctx.ellipse(x, y, bw * 0.56, bh * 0.62, Math.sin(this.haloAngle) * 0.25, 0, Math.PI * 2);
        ctx.stroke();
        ctx.beginPath();
        ctx.roundRect(x - bw / 2, y - bh / 2, bw, bh, 18 * scale);
        ctx.fill();
        ctx.stroke();
      } else if (isGreen) {
        // Chamfered crystal diamond card
        const ch = 10 * scale;
        ctx.beginPath();
        ctx.moveTo(x - bw / 2 + ch, y - bh / 2);
        ctx.lineTo(x + bw / 2 - ch, y - bh / 2);
        ctx.lineTo(x + bw / 2, y);
        ctx.lineTo(x + bw / 2 - ch, y + bh / 2);
        ctx.lineTo(x - bw / 2 + ch, y + bh / 2);
        ctx.lineTo(x - bw / 2, y);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      } else {
        // Angled hazard hexagon
        const ch = 11 * scale;
        ctx.beginPath();
        ctx.moveTo(x - bw / 2 + ch, y - bh / 2);
        ctx.lineTo(x + bw / 2 - ch, y - bh / 2);
        ctx.lineTo(x + bw / 2, y - bh / 2 + ch);
        ctx.lineTo(x + bw / 2, y + bh / 2 - ch);
        ctx.lineTo(x + bw / 2 - ch, y + bh / 2);
        ctx.lineTo(x - bw / 2 + ch, y + bh / 2);
        ctx.lineTo(x - bw / 2, y + bh / 2 - ch);
        ctx.lineTo(x - bw / 2, y - bh / 2 + ch);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      }
      ctx.setLineDash([]);
      ctx.shadowBlur = 0;
      ctx.restore();

      drawEntityIcon(ctx, disguised ? 'gmp_boost' : item.def.id, x, y - (this.cfg.showHints ? 11 : 7) * scale, 21 * scale, strokeCol);
      ctx.fillStyle = '#f8fafc';
      ctx.font = `800 ${Math.max(9, Math.round(10 * scale))}px system-ui, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(disguised ? 'GMP +40%' : item.def.short, x, y + (this.cfg.showHints ? 8 : 11) * scale);

      if (this.cfg.showHints && !disguised) {
        ctx.fillStyle = '#cbd5e1';
        ctx.font = `600 ${Math.max(7.5, Math.round(8 * scale))}px system-ui, sans-serif`;
        ctx.fillText(item.def.hint, x, y + 20 * scale);
      }
    }

    // Player shadow + tilted runner beacon
    const px = this.laneX(this.visualLane, 0.86);
    const groundY = this.roadY(0.86);
    const jumpArc = this.getJumpArc();
    const py = groundY - jumpArc;
    const tilt = Math.max(-0.34, Math.min(0.34, (this.visualLane - this.prevVisualLane) * 3.8));
    const pr = wide ? 22 : 18;

    ctx.fillStyle = 'rgba(0,0,0,0.6)';
    ctx.beginPath();
    ctx.ellipse(px, groundY + 14, pr + jumpArc * 0.25, 7, 0, 0, Math.PI * 2);
    ctx.fill();

    ctx.save();
    ctx.translate(px, py);
    ctx.rotate(tilt);
    if (this.streak >= 10 && !this.reducedMotion) {
      ctx.strokeStyle = '#fbbf24';
      ctx.lineWidth = 2.8;
      ctx.beginPath();
      ctx.arc(0, 0, pr + 7 + Math.sin(this.haloAngle * 4) * 3, 0, Math.PI * 2);
      ctx.stroke();
    }
    const playerCol = this.hasShield ? '#38bdf8' : this.streak >= 10 ? '#fbbf24' : accent;
    ctx.fillStyle = playerCol;
    ctx.shadowColor = playerCol;
    ctx.shadowBlur = this.reducedMotion ? 0 : 18;
    ctx.beginPath();
    ctx.arc(0, 0, pr, 0, Math.PI * 2);
    ctx.fill();
    ctx.shadowBlur = 0;
    ctx.fillStyle = '#000000';
    ctx.font = `900 ${wide ? 18 : 15}px system-ui, sans-serif`;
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
      ctx.font = `900 ${wide ? 18 : 15}px ui-monospace, monospace`;
      ctx.textAlign = 'center';
      ctx.fillText(p.text, p.x, p.y);
      ctx.globalAlpha = 1;
    }

    if (this.flashSec > 0 && !this.reducedMotion) {
      ctx.fillStyle = `rgba(244,63,94,${(this.flashSec / 0.26) * 0.26})`;
      ctx.fillRect(0, 0, w, h);
    }

    ctx.restore();
  }

  private emitHud(): void {
    const lv = this.getCurrentLevel();
    const nextGate = MILESTONE_GATES.find((g) => !this.triggeredGates.has(g.id)) || null;
    const prevThreshold = nextGate
      ? (MILESTONE_GATES[MILESTONE_GATES.indexOf(nextGate) - 1]?.capitalThreshold ?? STARTING_CAPITAL)
      : STARTING_CAPITAL;
    const progress = nextGate
      ? Math.max(0, Math.min(1, (this.capital - prevThreshold) / Math.max(1, nextGate.capitalThreshold - prevThreshold)))
      : 1;
    this.onHud({
      mode: this.mode,
      level: lv.level,
      levelName: lv.name,
      levelBanner: this.levelBannerSec > 0 ? this.levelBanner : '',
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
