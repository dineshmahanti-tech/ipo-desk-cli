import type { IpoEntry } from '../lib/types';

export type QuickGoal = 'listing' | 'hold';
export type QuickRisk = 'safe' | 'balanced' | 'aggressive';
export type QuickCapital = 'single' | 'family';

export interface QuickCheckInput {
  goal: QuickGoal;
  risk: QuickRisk;
  capital: QuickCapital;
}

export interface QuickCheckResult {
  badge: string;
  tone: 'green' | 'amber' | 'red';
  headline: string;
  bullets: string[];
}

export function evaluateQuickCheck(ipo: IpoEntry, input: QuickCheckInput): QuickCheckResult {
  const qib = Number(ipo.sub_qib || 0);
  const retail = Number(ipo.sub_retail || 0);
  const gmp = Number(ipo.gmp_pct || 0);
  const fresh = Number(ipo.fresh_pct || 0);
  const ofs = Number(ipo.ofs_pct || 0);
  const stage = String(ipo.lifecycle_stage || '').toLowerCase();
  const isClosed = ['allotment_pending', 'allotment_out', 'listed'].includes(stage);

  let score = 0;
  const bullets: string[] = [];

  if (qib >= 10) {
    score += 2;
    bullets.push(`Strong institutional demand (QIB ${qib.toFixed(1)}x) supports real conviction.`);
  } else if (qib >= 2) {
    score += 1;
    bullets.push(`Moderate QIB (${qib.toFixed(1)}x) — confirm final-day pace.`);
  } else {
    score -= 1;
    bullets.push(`Low QIB (${qib.toFixed(1)}x) right now — smart money hasn't piled in.`);
  }

  if (fresh >= 60) {
    score += 1;
    bullets.push(`Mostly Fresh Issue (${fresh}%) — money funds company growth.`);
  } else if (ofs >= 70) {
    score -= 1;
    bullets.push(`Heavy OFS (${ofs}%) — mostly an exit for existing shareholders.`);
  }

  if (gmp >= 20 && qib < 2) {
    score -= 1;
    bullets.push(`GMP (${gmp.toFixed(1)}%) looks ahead of QIB — watch out for hype risk.`);
  } else if (gmp >= 15) {
    score += 1;
    bullets.push(`Healthy unofficial GMP (+${gmp.toFixed(1)}%) backs listing-day cushion.`);
  } else if (gmp <= 0 && input.goal === 'listing') {
    score -= 1;
    bullets.push(`Flat/zero GMP makes short-term listing flips tight.`);
  }

  if (retail >= 50 && input.capital === 'family') {
    bullets.push(`High Retail sub (${retail.toFixed(1)}x) — extra PANs slightly raise odds but block cash.`);
  }

  if (input.risk === 'safe' && score < 3) {
    return {
      badge: isClosed ? 'REVIEW / CAUTIOUS' : 'WAIT / SKIP FOR SAFE',
      tone: 'amber',
      headline: isClosed
        ? 'Bidding closed — track allotment & avoid chasing open-market spikes.'
        : 'Wait until Day 3 2:00 PM IST to confirm strong QIB before applying.',
      bullets
    };
  }

  if (score >= 3 || (score >= 2 && input.risk === 'aggressive')) {
    return {
      badge: input.goal === 'hold' ? 'STRONG FUNDAMENTAL FIT' : 'CONSTRUCTIVE SETUP',
      tone: 'green',
      headline:
        input.goal === 'hold'
          ? 'Clean Fresh Issue & institutional backing fit a disciplined long-term view.'
          : 'QIB demand and GMP align well for a listing-gain watchlist setup.',
      bullets
    };
  }

  if (score <= 0) {
    return {
      badge: 'HIGH RISK / SKIP',
      tone: 'red',
      headline:
        qib < 1
          ? 'Weak QIB demand & elevated risk signals — safer to skip and keep UPI cash free.'
          : 'Risk-reward looks stretched right now — avoid rushing on hype.',
      bullets
    };
  }

  return {
    badge: 'MIXED / STUDY DRHP',
    tone: 'amber',
    headline: 'Mixed signals — read the Fresh vs. OFS split and peer valuation before deciding.',
    bullets
  };
}

export interface AllotmentCalcResult {
  probabilityPct: number;
  oneInN: string;
  totalBlocked: number;
  realityHint: string;
}

export function calcAllotmentOdds(pans: number, retailSub: number, lotSize: number): AllotmentCalcResult {
  const n = Math.max(1, Math.min(6, Math.round(pans || 1)));
  const sub = Math.max(1, Number(retailSub || 1));
  const lot = Math.max(1000, Math.round(lotSize || 15000));
  const prob = 1 - Math.pow(1 - 1 / sub, n);
  const pct = Math.min(100, Math.max(0, prob * 100));
  const totalBlocked = n * lot;

  let realityHint = 'Solid odds — keep UPI mandate approved before 5:00 PM IST.';
  if (sub >= 50) {
    realityHint = 'Heavy crowding — extra PANs still give low odds while blocking substantial cash.';
  } else if (sub >= 15) {
    realityHint = 'Lottery territory — apply only with spare cash you don’t need for other IPOs.';
  }

  return {
    probabilityPct: Number(pct.toFixed(1)),
    oneInN: sub <= 1 ? '1 in 1' : `~1 in ${Math.max(1, Math.round(1 / Math.max(0.0001, prob)))}`,
    totalBlocked,
    realityHint
  };
}
