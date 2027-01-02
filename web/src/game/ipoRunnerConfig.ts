/** Keep the arcade game's rules, progression, and local save schema in one deterministic module. */
export type MarketPhase = 'BULL' | 'CHOP' | 'BEAR' | 'LISTING DAY';
import { safeGetStorage, safeSetStorage } from '../utils/storageGuard';
import { debugLog } from '../utils/debugLog';

export type DifficultyMode = 'beginner' | 'intermediate' | 'pro';
export type EntityKind = 'green' | 'red' | 'powerup' | 'macro' | 'barrier' | 'gate' | 'compound';
export type EntityId =
  | 'strong_qib'
  | 'anchor_lockin'
  | 'dii_support'
  | 'clean_drhp'
  | 'fresh_capex'
  | 'debt_free'
  | 'promoter_hold'
  | 'fair_pe'
  | 'growing_margins'
  | 'sector_tailwind'
  | 'steady_retail'
  | 'customer_trust'
  | 'low_qib'
  | 'no_anchor'
  | 'ofs_100'
  | 'heavy_debt'
  | 'related_party'
  | 'pre_ipo_jump'
  | 'hype_gmp'
  | 'influencer_pump'
  | 'blind_retail'
  | 'overpriced_pe'
  | 'tiny_float'
  | 'gmp_boost'
  | 'stoploss_shield'
  | 'drhp_lens'
  | 'rate_cut'
  | 'global_selloff'
  | 'allotment_barrier'
  | 'dividend_orb'
  | 'earnings_beat'
  | 'market_leader';

export interface ModeConfig {
  id: DifficultyMode;
  name: string;
  subtitle: string;
  trustShields: number;
  baseSpeed: number;
  spawnInterval: number;
  redProb: number;
  bearRedProb: number;
  showHints: boolean;
  autoLensSeconds: number;
  fakeoutProb: number;
  scoreMultBase: number;
  maxStreakMult: number;
  accent: string;
}

export const MODE_CONFIGS: Record<DifficultyMode, ModeConfig> = {
  beginner: {
    id: 'beginner',
    name: 'BEGINNER',
    subtitle: 'Guided Retail',
    trustShields: 4,
    baseSpeed: 0.35,
    spawnInterval: 1.28,
    redProb: 0.38,
    bearRedProb: 0.52,
    showHints: true,
    autoLensSeconds: 30,
    fakeoutProb: 0,
    scoreMultBase: 1,
    maxStreakMult: 2,
    accent: '#10b981'
  },
  intermediate: {
    id: 'intermediate',
    name: 'INTERMEDIATE',
    subtitle: 'Active Applicant',
    trustShields: 3,
    baseSpeed: 0.49,
    spawnInterval: 0.96,
    redProb: 0.50,
    bearRedProb: 0.68,
    showHints: false,
    autoLensSeconds: 0,
    fakeoutProb: 0.10,
    scoreMultBase: 1,
    maxStreakMult: 5,
    accent: '#f59e0b'
  },
  pro: {
    id: 'pro',
    name: 'PRO',
    subtitle: 'Anchor Desk',
    trustShields: 2,
    baseSpeed: 0.64,
    spawnInterval: 0.72,
    redProb: 0.62,
    bearRedProb: 0.78,
    showHints: false,
    autoLensSeconds: 0,
    fakeoutProb: 0.28,
    scoreMultBase: 2,
    maxStreakMult: 8,
    accent: '#f43f5e'
  }
};

export interface EntityDef {
  id: EntityId;
  kind: EntityKind;
  label: string;
  short: string;
  hint: string;
  cashDelta?: number;
  cashPct?: number;
  trustDelta?: number;
  toast: string;
  lesson: string;
}

export const STARTING_CAPITAL = 15000;
export const STORAGE_KEY = 'weloveipo_runner_v2';

export interface LevelDef {
  level: number;
  minDistance: number;
  name: string;
  tagline: string;
  maxItemsPerWave: number;
  greenIds: EntityId[];
  redIds: EntityId[];
  allowPowerups: boolean;
  allowBarriers: boolean;
  allowMacro: boolean;
  speedBonus: number;
  spawnFactor: number;
}

export const LEVELS: LevelDef[] = [
  {
    level: 1,
    minDistance: 0,
    name: 'Day 1 Basics',
    tagline: 'Spot QIB vs Hype GMP',
    maxItemsPerWave: 1,
    greenIds: ['strong_qib', 'fresh_capex', 'steady_retail'],
    redIds: ['low_qib', 'hype_gmp'],
    allowPowerups: false,
    allowBarriers: false,
    allowMacro: false,
    speedBonus: 0,
    spawnFactor: 1.38
  },
  {
    level: 2,
    minDistance: 260,
    name: 'Anchor & Trust',
    tagline: 'Locks, DRHP & OFS exits',
    maxItemsPerWave: 2,
    greenIds: ['strong_qib', 'fresh_capex', 'anchor_lockin', 'clean_drhp', 'promoter_hold', 'debt_free'],
    redIds: ['low_qib', 'hype_gmp', 'ofs_100', 'no_anchor'],
    allowPowerups: true,
    allowBarriers: false,
    allowMacro: false,
    speedBonus: 0.04,
    spawnFactor: 1.18
  },
  {
    level: 3,
    minDistance: 620,
    name: 'Market Cycles',
    tagline: 'Barriers, P/E & Debt traps',
    maxItemsPerWave: 2,
    greenIds: ['strong_qib', 'fresh_capex', 'anchor_lockin', 'clean_drhp', 'fair_pe', 'growing_margins', 'dii_support', 'customer_trust'],
    redIds: ['low_qib', 'hype_gmp', 'ofs_100', 'overpriced_pe', 'heavy_debt', 'related_party', 'influencer_pump'],
    allowPowerups: true,
    allowBarriers: true,
    allowMacro: true,
    speedBonus: 0.09,
    spawnFactor: 1.0
  },
  {
    level: 4,
    minDistance: 1100,
    name: 'Anchor Desk',
    tagline: 'Full deck & fast discipline',
    maxItemsPerWave: 2,
    greenIds: ['strong_qib', 'anchor_lockin', 'dii_support', 'clean_drhp', 'fresh_capex', 'debt_free', 'promoter_hold', 'fair_pe', 'growing_margins', 'sector_tailwind', 'steady_retail', 'customer_trust'],
    redIds: ['low_qib', 'no_anchor', 'ofs_100', 'heavy_debt', 'related_party', 'pre_ipo_jump', 'hype_gmp', 'influencer_pump', 'blind_retail', 'overpriced_pe', 'tiny_float'],
    allowPowerups: true,
    allowBarriers: true,
    allowMacro: true,
    speedBonus: 0.14,
    spawnFactor: 0.88
  }
];

export const GREEN_SIGNALS: EntityDef[] = [
  { id: 'strong_qib', kind: 'green', label: 'Strong QIB (50x+)', short: 'QIB 50x+', hint: 'Big money', cashDelta: 4500, toast: 'SMART MONEY', lesson: 'High QIB demand means institutions checked the RHP and committed real capital.' },
  { id: 'anchor_lockin', kind: 'green', label: 'Anchor Lock-In', short: 'Anchor Lock', hint: '30-90d hold', cashDelta: 3000, toast: 'LOCKED', lesson: 'Anchor investors cannot sell for 30–90 days, cushioning listing-day supply.' },
  { id: 'dii_support', kind: 'green', label: 'DII Support', short: 'DII Buy', hint: 'Mutual funds', cashDelta: 2500, toast: 'INSTITUTION', lesson: 'Domestic mutual funds provide steady long-term demand beyond listing hype.' },
  { id: 'clean_drhp', kind: 'green', label: 'Clean DRHP', short: 'Clean DRHP', hint: '+1 Trust', trustDelta: 1, toast: '+1 TRUST', lesson: 'Transparent risk disclosures and clean audits build real investor trust.' },
  { id: 'fresh_capex', kind: 'green', label: 'Fresh Issue (Capex)', short: 'Fresh Capex', hint: 'Builds growth', cashDelta: 3500, toast: 'GROWTH', lesson: 'Fresh capital funding factories and capacity grows future earnings.' },
  { id: 'debt_free', kind: 'green', label: 'Debt-Free Balance', short: 'Debt-Free', hint: 'Low risk', cashDelta: 3000, toast: 'CLEAN', lesson: 'Low leverage protects margins when interest rates or cycles turn.' },
  { id: 'promoter_hold', kind: 'green', label: 'Promoter Hold >70%', short: 'Promoter 70%+', hint: '+1 Trust', trustDelta: 1, toast: '+1 TRUST', lesson: 'High post-IPO promoter holding aligns founders with retail shareholders.' },
  { id: 'fair_pe', kind: 'green', label: 'Fair P/E', short: 'Fair P/E', hint: 'Good value', cashDelta: 3000, toast: 'VALUE', lesson: 'Leaving value on the table versus peers lowers downside on listing day.' },
  { id: 'growing_margins', kind: 'green', label: 'Growing Margins', short: 'Margins ↑', hint: 'Profit power', cashDelta: 4000, toast: 'QUALITY', lesson: 'Expanding EBITDA margins show pricing power and operating efficiency.' },
  { id: 'sector_tailwind', kind: 'green', label: 'Sector Tailwind', short: 'Tailwind', hint: 'Strong theme', cashDelta: 3500, toast: 'MOMENTUM', lesson: 'Strong industry demand helps good businesses compound faster.' },
  { id: 'steady_retail', kind: 'green', label: 'Steady Retail Sub', short: 'Retail OK', hint: 'Healthy bid', cashDelta: 2000, toast: 'DEMAND', lesson: 'Balanced retail participation without reckless frenzy keeps volatility sane.' },
  { id: 'customer_trust', kind: 'green', label: 'High Customer Trust', short: 'Brand Trust', hint: 'Real moat', cashDelta: 2500, toast: 'MOAT', lesson: 'Repeat customers and low churn support durable revenue growth.' }
];

export const RED_FLAGS: EntityDef[] = [
  { id: 'low_qib', kind: 'red', label: 'Low QIB (<1x)', short: 'Low QIB', hint: 'Weak demand', cashPct: -0.15, toast: 'WEAK', lesson: 'When institutions stay away (<1x QIB), question why big money is skeptical.' },
  { id: 'no_anchor', kind: 'red', label: 'No Anchor Buyers', short: 'No Anchor', hint: 'Volatile open', cashPct: -0.10, toast: 'THIN', lesson: 'Lack of credible anchor buyers increases listing-day price swings.' },
  { id: 'ofs_100', kind: 'red', label: '100% OFS', short: '100% OFS', hint: 'Exit trap', cashPct: -0.12, toast: 'EXITING', lesson: 'Promoters cashing out 100% via OFS puts zero fresh cash into the business.' },
  { id: 'heavy_debt', kind: 'red', label: 'Heavy Debt Payoff', short: 'Heavy Debt', hint: 'Old loans', cashPct: -0.15, toast: 'DEBT', lesson: 'IPO cash mostly repaying old loans does not directly fund growth.' },
  { id: 'related_party', kind: 'red', label: 'Related-Party Risk', short: 'RPT Risk', hint: '-1 Trust', trustDelta: -1, toast: '-1 TRUST', lesson: 'Large transactions with promoter-linked entities can hide governance risks.' },
  { id: 'pre_ipo_jump', kind: 'red', label: 'Sudden Pre-IPO Jump', short: 'Pre-IPO Spike', hint: '-1 Trust', trustDelta: -1, toast: '-1 TRUST', lesson: 'Sharp profit jumps right before filing DRHP deserve extra skepticism.' },
  { id: 'hype_gmp', kind: 'red', label: 'Hype-Only GMP', short: 'Hype GMP', hint: 'Noise trap', cashPct: -0.20, toast: 'TRAP', lesson: 'High grey market noise with weak QIB/financials often flips red on listing.' },
  { id: 'influencer_pump', kind: 'red', label: 'Influencer Pump', short: 'Pump Trap', hint: 'Skip hype', cashPct: -0.15, toast: 'NOISE', lesson: 'Verify numbers in the RHP instead of chasing loud social-media hype.' },
  { id: 'blind_retail', kind: 'red', label: '100x Blind Retail', short: 'Overheated', hint: 'Low odds', cashPct: -0.10, toast: 'CROWDED', lesson: 'Overheated retail bids crush allotment odds and invite listing-day dumps.' },
  { id: 'overpriced_pe', kind: 'red', label: 'Overpriced P/E', short: 'High P/E', hint: 'No safety', cashPct: -0.18, toast: 'PRICEY', lesson: 'Extreme valuations leave zero margin of safety if growth slows.' },
  { id: 'tiny_float', kind: 'red', label: 'Tiny Float Trap', short: 'Tiny Float', hint: 'Circuit risk', cashPct: -0.12, toast: 'ILLIQUID', lesson: 'Tiny issue sizes can lock into ±5% circuits where exits become impossible.' }
];

export const POWER_UPS: EntityDef[] = [
  { id: 'gmp_boost', kind: 'powerup', label: 'GMP Booster', short: 'GMP 2x', hint: 'Speed + 2x', toast: '2X BOOST', lesson: 'Short speed & 2x score burst — grey market momentum works best with strong QIB.' },
  { id: 'stoploss_shield', kind: 'powerup', label: 'Stop-Loss Shield', short: 'Shield', hint: 'Blocks 1 hit', toast: 'SHIELDED', lesson: 'A clear stop-loss protects capital by absorbing your next bad hit.' },
  { id: 'drhp_lens', kind: 'powerup', label: 'DRHP Lens', short: 'DRHP Lens', hint: 'Spots traps', toast: 'LENS ON', lesson: 'Reading the DRHP exposes fake hype traps before you commit money.' }
];

export const MACRO_EVENTS: EntityDef[] = [
  { id: 'rate_cut', kind: 'macro', label: 'Rate Cut Boost', short: 'Rate Cut', hint: 'Tailwind', cashDelta: 3000, toast: 'TAILWIND', lesson: 'Lower interest rates generally support liquidity and equity valuations.' },
  { id: 'global_selloff', kind: 'macro', label: 'Global Sell-off', short: 'Sell-off', hint: 'Bear wave', cashPct: -0.05, toast: 'BEAR WAVE', lesson: 'Global risk-off moves can drag even good IPO listings briefly.' }
];

export const COMPOUND_ORBS: EntityDef[] = [
  { id: 'dividend_orb', kind: 'compound', label: 'Dividend', short: 'Dividend', hint: 'Steady cash', cashDelta: 6500, toast: 'COMPOUND', lesson: 'Consistent dividends reward patient long-term shareholders.' },
  { id: 'earnings_beat', kind: 'compound', label: 'Earnings Beat', short: 'Beat Est.', hint: 'Re-rating', cashDelta: 9000, toast: 'BEAT', lesson: 'Quarterly earnings beats re-rate quality businesses higher over years.' },
  { id: 'market_leader', kind: 'compound', label: 'Market Leader', short: 'Leader', hint: 'Cycle winner', cashDelta: 11000, toast: 'MOAT+', lesson: 'Category leaders compound cash flows across full market cycles.' }
];

export const ALLOTMENT_BARRIER: EntityDef = {
  id: 'allotment_barrier',
  kind: 'barrier',
  label: 'Allotment Trap',
  short: 'JUMP!',
  hint: 'Swipe Up',
  cashPct: -0.14,
  toast: 'SKIPPED?',
  lesson: 'Jump/Skip weak allotments to keep cash free for stronger setups.'
};

export interface GateDef {
  id: number;
  capitalThreshold: number;
  title: string;
  leftLabel: string;
  rightLabel: string;
  leftSub: string;
  rightSub: string;
}

export const MILESTONE_GATES: GateDef[] = [
  { id: 2, capitalThreshold: 25000, title: 'Listing Day!', leftLabel: 'BOOK PROFIT', rightLabel: 'HOLD LONG', leftSub: 'Safe +₹5,000', rightSub: 'Trust≥2: +₹15k / else -₹4k' },
  { id: 3, capitalThreshold: 50000, title: 'Market Shift', leftLabel: 'DEFENSIVE', rightLabel: 'STAY CALM', leftSub: 'Enter Bear Phase', rightSub: 'Dodge Hype Traps' },
  { id: 4, capitalThreshold: 100000, title: 'Q1 Results', leftLabel: 'BUY THE DIP', rightLabel: 'EXIT WEAK', leftSub: 'Full Trust: +₹22k', rightSub: 'Safe +₹8,000' },
  { id: 5, capitalThreshold: 250000, title: 'Compounder Mode', leftLabel: 'BULL RUN', rightLabel: 'STAY PATIENT', leftSub: 'Compounder Orbs!', rightSub: 'Keep Discipline' }
];

export const ALL_DEFS: Record<string, EntityDef> = Object.fromEntries(
  [...GREEN_SIGNALS, ...RED_FLAGS, ...POWER_UPS, ...MACRO_EVENTS, ...COMPOUND_ORBS, ALLOTMENT_BARRIER].map((d) => [d.id, d])
);

/** Map a best in-run capital value and selected mode to the configured game rank. */
export function rankForCapital(peak: number, mode: DifficultyMode): string {
  if (mode === 'pro') {
    if (peak >= 300000) return 'Anchor Desk Chief';
    if (peak >= 120000) return 'Syndicate Ace';
  }
  if (peak >= 250000) return 'Patient Compounder';
  if (peak >= 100000) return 'Risk Manager';
  if (peak >= 40000) return 'Smart Allocator';
  return 'GMP Chaser';
}

export interface RunnerStats {
  bestByMode: Record<DifficultyMode, number>;
  bestRankByMode: Record<DifficultyMode, string>;
  unlockedGlossaryIds: string[];
  showControls: boolean;
  soundOn: boolean;
}

/** Load local game progress, repairing malformed or outdated fields to safe defaults. */
export function loadRunnerStats(): RunnerStats {
  const def: RunnerStats = {
    bestByMode: { beginner: 0, intermediate: 0, pro: 0 },
    bestRankByMode: { beginner: 'GMP Chaser', intermediate: 'GMP Chaser', pro: 'GMP Chaser' },
    unlockedGlossaryIds: [],
    showControls: true,
    soundOn: true
  };
  const stored = safeGetStorage(STORAGE_KEY);
  if (stored === null) return def;
  try {
    const parsed: unknown = JSON.parse(stored);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      safeSetStorage(STORAGE_KEY, JSON.stringify(def));
      debugLog.warn('storage.runner_stats_schema_invalid', { store: 'runner_stats' });
      return def;
    }
    const raw = parsed as Partial<RunnerStats>;
    const bestByMode = { ...def.bestByMode };
    const bestRankByMode = { ...def.bestRankByMode };
    for (const mode of Object.keys(def.bestByMode) as DifficultyMode[]) {
      const score = raw.bestByMode?.[mode];
      const rank = raw.bestRankByMode?.[mode];
      if (typeof score === 'number' && Number.isFinite(score) && score >= 0) bestByMode[mode] = score;
      if (typeof rank === 'string' && rank.length <= 40) bestRankByMode[mode] = rank;
    }
    const clean: RunnerStats = {
      bestByMode,
      bestRankByMode,
      unlockedGlossaryIds: Array.isArray(raw.unlockedGlossaryIds)
        ? raw.unlockedGlossaryIds.filter((id): id is string => typeof id === 'string' && id.length <= 80).slice(0, 100)
        : [],
      showControls: typeof raw.showControls === 'boolean' ? raw.showControls : def.showControls,
      soundOn: typeof raw.soundOn === 'boolean' ? raw.soundOn : def.soundOn
    };
    if (JSON.stringify(clean) !== stored) {
      safeSetStorage(STORAGE_KEY, JSON.stringify(clean));
      debugLog.info('storage.runner_stats_repaired', { store: 'runner_stats' });
    }
    return clean;
  } catch {
    safeSetStorage(STORAGE_KEY, JSON.stringify(def));
    debugLog.warn('storage.runner_stats_json_invalid', { store: 'runner_stats' });
    return def;
  }
}

/** Persist validated game progress through the guarded localStorage writer. */
export function saveRunnerStats(stats: RunnerStats): void {
  safeSetStorage(STORAGE_KEY, JSON.stringify(stats));
}
