export type MarketPhase = 'BULL' | 'CHOP' | 'BEAR' | 'LISTING DAY';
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

export interface EntityDef {
  id: EntityId;
  kind: EntityKind;
  label: string;
  short: string;
  icon: string;
  cashDelta?: number; // absolute ₹
  cashPct?: number; // fraction of capital, e.g. -0.15
  trustDelta?: number;
  toast: string;
  lesson: string;
}

export const STARTING_CAPITAL = 15000;
export const MAX_TRUST = 3;
export const STORAGE_KEY = 'weloveipo_runner_v1';

export const GREEN_SIGNALS: EntityDef[] = [
  { id: 'strong_qib', kind: 'green', label: 'Strong QIB (50x+)', short: 'QIB 50x+', icon: '🏦', cashDelta: 4500, toast: 'SMART MONEY', lesson: 'High QIB demand means institutions checked the RHP and committed real capital.' },
  { id: 'anchor_lockin', kind: 'green', label: 'Anchor Lock-In', short: 'Anchor Lock', icon: '🔒', cashDelta: 3000, toast: 'LOCKED', lesson: 'Anchor investors cannot sell for 30–90 days, cushioning listing-day supply.' },
  { id: 'dii_support', kind: 'green', label: 'DII Support', short: 'DII Buy', icon: '🛡️', cashDelta: 2500, toast: 'INSTITUTION', lesson: 'Domestic mutual funds provide steady long-term demand beyond listing hype.' },
  { id: 'clean_drhp', kind: 'green', label: 'Clean DRHP', short: 'Clean DRHP', icon: '📄', trustDelta: 1, toast: '+1 TRUST', lesson: 'Transparent risk disclosures and clean audits build real investor trust.' },
  { id: 'fresh_capex', kind: 'green', label: 'Fresh Issue (Capex)', short: 'Fresh Capex', icon: '🏗️', cashDelta: 3500, toast: 'GROWTH', lesson: 'Fresh capital funding factories/capacity grows future earnings.' },
  { id: 'debt_free', kind: 'green', label: 'Debt-Free Balance', short: 'Debt-Free', icon: '💎', cashDelta: 3000, toast: 'CLEAN', lesson: 'Low leverage protects margins when interest rates or cycles turn.' },
  { id: 'promoter_hold', kind: 'green', label: 'Promoter Hold >70%', short: 'Promoter 70%+', icon: '🤝', trustDelta: 1, toast: '+1 TRUST', lesson: 'High post-IPO promoter holding aligns founders with retail shareholders.' },
  { id: 'fair_pe', kind: 'green', label: 'Fair P/E', short: 'Fair P/E', icon: '⚖️', cashDelta: 3000, toast: 'VALUE', lesson: 'Leaving value on the table versus peers lowers downside on listing day.' },
  { id: 'growing_margins', kind: 'green', label: 'Growing Margins', short: 'Margins ↑', icon: '📈', cashDelta: 4000, toast: 'QUALITY', lesson: 'Expanding EBITDA margins show pricing power and operating efficiency.' },
  { id: 'sector_tailwind', kind: 'green', label: 'Sector Tailwind', short: 'Tailwind', icon: '💨', cashDelta: 3500, toast: 'MOMENTUM', lesson: 'Strong industry demand helps good businesses compound faster.' },
  { id: 'steady_retail', kind: 'green', label: 'Steady Retail Sub', short: 'Retail OK', icon: '👥', cashDelta: 2000, toast: 'DEMAND', lesson: 'Balanced retail participation without reckless frenzy keeps volatility sane.' },
  { id: 'customer_trust', kind: 'green', label: 'High Customer Trust', short: 'Brand Trust', icon: '⭐', cashDelta: 2500, toast: 'MOAT', lesson: 'Repeat customers and low churn support durable revenue growth.' }
];

export const RED_FLAGS: EntityDef[] = [
  { id: 'low_qib', kind: 'red', label: 'Low QIB (<1x)', short: 'Low QIB', icon: '🚫', cashPct: -0.15, toast: 'WEAK', lesson: 'When institutions stay away (<1x QIB), question why big money is skeptical.' },
  { id: 'no_anchor', kind: 'red', label: 'No Anchor Buyers', short: 'No Anchor', icon: '⚠️', cashPct: -0.10, toast: 'THIN', lesson: 'Lack of credible anchor buyers increases listing-day price swings.' },
  { id: 'ofs_100', kind: 'red', label: '100% OFS', short: '100% OFS', icon: '🚪', cashPct: -0.12, toast: 'EXITING', lesson: 'Promoters cashing out 100% via OFS puts zero fresh cash into the business.' },
  { id: 'heavy_debt', kind: 'red', label: 'Heavy Debt Payoff', short: 'Debt Trap', icon: '💣', cashPct: -0.15, toast: 'DEBT', lesson: 'IPO cash mostly repaying old loans does not directly fund growth.' },
  { id: 'related_party', kind: 'red', label: 'Related-Party Risk', short: 'RPT Risk', icon: '🕸️', trustDelta: -1, toast: '-1 TRUST', lesson: 'Large transactions with promoter-linked entities can hide governance risks.' },
  { id: 'pre_ipo_jump', kind: 'red', label: 'Sudden Pre-IPO Jump', short: 'Pre-IPO Spike', icon: '🎭', trustDelta: -1, toast: '-1 TRUST', lesson: 'Sharp profit jumps right before filing DRHP deserve extra skepticism.' },
  { id: 'hype_gmp', kind: 'red', label: 'Hype-Only GMP', short: 'Hype GMP', icon: '🔥', cashPct: -0.20, toast: 'TRAP', lesson: 'High grey market noise with weak QIB/financials often flips red on listing.' },
  { id: 'influencer_pump', kind: 'red', label: 'Influencer Pump', short: 'Pump Trap', icon: '📢', cashPct: -0.15, toast: 'NOISE', lesson: 'Verify numbers in the RHP instead of chasing loud social-media hype.' },
  { id: 'blind_retail', kind: 'red', label: '100x Blind Retail', short: 'Overheated', icon: '🫠', cashPct: -0.10, toast: 'CROWDED', lesson: 'Overheated retail bids crush allotment odds and invite listing-day dumps.' },
  { id: 'overpriced_pe', kind: 'red', label: 'Overpriced P/E', short: 'High P/E', icon: '💸', cashPct: -0.18, toast: 'PRICEY', lesson: 'Extreme valuations leave zero margin of safety if growth slows.' },
  { id: 'tiny_float', kind: 'red', label: 'Tiny Float Trap', short: 'Tiny Float', icon: '🪤', cashPct: -0.12, toast: 'ILLIQUID', lesson: 'Tiny issue sizes can lock into ±5% circuits where exits become impossible.' }
];

export const POWER_UPS: EntityDef[] = [
  { id: 'gmp_boost', kind: 'powerup', label: 'GMP Booster', short: 'GMP 2x', icon: '⚡', toast: '2X BOOST', lesson: 'Short speed & 2x score burst — grey market momentum works best with strong QIB.' },
  { id: 'stoploss_shield', kind: 'powerup', label: 'Stop-Loss Shield', short: 'Shield', icon: '🛡', toast: 'SHIELDED', lesson: 'A clear stop-loss protects capital by absorbing your next bad hit.' },
  { id: 'drhp_lens', kind: 'powerup', label: 'DRHP Lens', short: 'DRHP Lens', icon: '🔍', toast: 'LENS ON', lesson: 'Reading the DRHP highlights hidden hype traps before you commit money.' }
];

export const MACRO_EVENTS: EntityDef[] = [
  { id: 'rate_cut', kind: 'macro', label: 'Rate Cut Boost', short: 'Rate Cut', icon: '🏦', cashDelta: 3000, toast: 'TAILWIND', lesson: 'Lower interest rates generally support liquidity and equity valuations.' },
  { id: 'global_selloff', kind: 'macro', label: 'Global Sell-off', short: 'Sell-off', icon: '🌪️', cashPct: -0.05, toast: 'BEAR WAVE', lesson: 'Global risk-off moves can drag even good IPO listings briefly.' }
];

export const COMPOUND_ORBS: EntityDef[] = [
  { id: 'dividend_orb', kind: 'compound', label: 'Dividend', short: 'Dividend', icon: '💰', cashDelta: 6500, toast: 'COMPOUND', lesson: 'Consistent dividends reward patient long-term shareholders.' },
  { id: 'earnings_beat', kind: 'compound', label: 'Earnings Beat', short: 'Beat Est.', icon: '🚀', cashDelta: 9000, toast: 'BEAT', lesson: 'Quarterly earnings beats re-rate quality businesses higher over years.' },
  { id: 'market_leader', kind: 'compound', label: 'Market Leader', short: 'Leader', icon: '👑', cashDelta: 11000, toast: 'MOAT+', lesson: 'Category leaders compound cash flows across full market cycles.' }
];

export const ALLOTMENT_BARRIER: EntityDef = {
  id: 'allotment_barrier',
  kind: 'barrier',
  label: 'Allotment Trap',
  short: 'JUMP!',
  icon: '🚧',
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
  kind: 'choice' | 'phase';
}

export const MILESTONE_GATES: GateDef[] = [
  { id: 2, capitalThreshold: 25000, title: 'Listing Day!', leftLabel: 'BOOK PROFIT', rightLabel: 'HOLD LONG', leftSub: 'Safe +₹5,000', rightSub: 'Trust≥2: +₹15k / else -₹4k', kind: 'choice' },
  { id: 3, capitalThreshold: 50000, title: 'Market Shift', leftLabel: 'DEFENSIVE', rightLabel: 'STAY CALM', leftSub: 'Enter Bear Phase', rightSub: 'Dodge Hype Traps', kind: 'phase' },
  { id: 4, capitalThreshold: 100000, title: 'Q1 Results', leftLabel: 'BUY THE DIP', rightLabel: 'EXIT WEAK', leftSub: 'Full Trust: +₹22k', rightSub: 'Safe +₹8,000', kind: 'choice' },
  { id: 5, capitalThreshold: 250000, title: 'Compounder Mode', leftLabel: 'BULL RUN', rightLabel: 'STAY PATIENT', leftSub: 'Compounder Orbs!', rightSub: 'Keep Discipline', kind: 'phase' }
];

export const ALL_DEFS: Record<string, EntityDef> = Object.fromEntries(
  [...GREEN_SIGNALS, ...RED_FLAGS, ...POWER_UPS, ...MACRO_EVENTS, ...COMPOUND_ORBS, ALLOTMENT_BARRIER].map((d) => [d.id, d])
);

export function rankForCapital(peak: number): string {
  if (peak >= 250000) return 'Patient Compounder';
  if (peak >= 100000) return 'Risk Manager';
  if (peak >= 40000) return 'Smart Allocator';
  return 'GMP Chaser';
}

export interface RunnerStats {
  bestCapital: number;
  bestRank: string;
  highestMilestone: number;
  unlockedGlossaryIds: string[];
}

export function loadRunnerStats(): RunnerStats {
  try {
    const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}') as Partial<RunnerStats>;
    return {
      bestCapital: Number(raw.bestCapital || 0),
      bestRank: String(raw.bestRank || 'GMP Chaser'),
      highestMilestone: Number(raw.highestMilestone || 1),
      unlockedGlossaryIds: Array.isArray(raw.unlockedGlossaryIds) ? raw.unlockedGlossaryIds : []
    };
  } catch {
    return { bestCapital: 0, bestRank: 'GMP Chaser', highestMilestone: 1, unlockedGlossaryIds: [] };
  }
}

export function saveRunnerStats(stats: RunnerStats): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(stats));
  } catch {
    // ignore storage quota errors
  }
}
