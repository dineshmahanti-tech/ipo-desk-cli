/** Deterministic quick-check and allotment calculations using configured policy thresholds. */
import type { IpoEntry } from '../lib/types';
import { finiteMetric } from '../lib/ipoMetrics';
import ipoHeuristics from '../lib/ipoPolicy';
import { formatAgeIst } from '../lib/api';
import { debugLog } from './debugLog';

export type QuickGoal = 'listing' | 'hold';
export type QuickRisk = 'safe' | 'balanced' | 'aggressive';
export type QuickCapital = 'single' | 'family';

export interface QuickCheckInput {
  goal: QuickGoal;
  risk: QuickRisk;
  capital: QuickCapital;
  snapshotUpdatedIst?: string;
  snapshotStatus?: string;
  snapshotNowMs?: number;
}

export interface QuickCheckResult {
  badge: string;
  tone: 'green' | 'amber' | 'red';
  headline: string;
  bullets: string[];
}

/** Score a supplied IPO snapshot against the user's goal, risk, capital, and freshness context. */
export function evaluateQuickCheck(ipo: IpoEntry, input: QuickCheckInput): QuickCheckResult {
  const qib = finiteMetric(ipo.sub_qib);
  const retail = finiteMetric(ipo.sub_retail);
  const gmp = finiteMetric(ipo.gmp_pct);
  const fresh = finiteMetric(ipo.fresh_pct);
  const ofs = finiteMetric(ipo.ofs_pct);
  const stage = String(ipo.lifecycle_stage || '').toLowerCase();
  const isClosed = ['allotment_pending', 'allotment_out', 'listed'].includes(stage);
  const policy = ipoHeuristics.quick_check;
  const finish = (result: QuickCheckResult): QuickCheckResult => {
    debugLog.debug('decision.quick_check_completed', {
      trigger: result.badge,
      reasons: result.bullets,
      availableMetricCount: [qib, gmp, fresh, ofs].filter((value) => value !== null).length,
      freshness: input.snapshotStatus || 'Unavailable'
    });
    return result;
  };

  let score = 0;
  const bullets: string[] = [];

  if (qib === null) {
    bullets.push('QIB subscription data unavailable.');
  } else if (qib >= policy.qib_strong) {
    score += 2;
    bullets.push(`Strong institutional demand (QIB ${qib.toFixed(1)}x) supports real conviction.`);
  } else if (qib >= policy.qib_moderate) {
    score += 1;
    bullets.push(`Moderate QIB (${qib.toFixed(1)}x) — confirm final-day pace.`);
  } else {
    score -= 1;
    bullets.push(`Low QIB (${qib.toFixed(1)}x) right now — smart money hasn't piled in.`);
  }

  if (fresh !== null && fresh >= policy.fresh_majority_pct) {
    score += 1;
    bullets.push(`Mostly Fresh Issue (${fresh}%) — money funds company growth.`);
  } else if (ofs !== null && ofs >= policy.ofs_majority_pct) {
    score -= 1;
    bullets.push(`Heavy OFS (${ofs}%) — mostly an exit for existing shareholders.`);
  }

  if (gmp !== null && qib !== null && gmp >= policy.gmp_hype_pct && qib < policy.qib_moderate) {
    score -= 1;
    bullets.push(`GMP (${gmp.toFixed(1)}%) looks ahead of QIB — watch out for hype risk.`);
  } else if (gmp !== null && gmp >= policy.gmp_healthy_pct) {
    score += 1;
    bullets.push(`Healthy unofficial GMP (+${gmp.toFixed(1)}%) backs listing-day cushion.`);
  } else if (gmp !== null && gmp <= 0 && input.goal === 'listing') {
    score -= 1;
    bullets.push(`Flat/zero GMP makes short-term listing flips tight.`);
  }

  if (retail !== null && retail >= policy.retail_crowded_x && input.capital === 'family') {
    bullets.push(`High Retail sub (${retail.toFixed(1)}x) — extra PANs slightly raise odds but block cash.`);
  }

  const availableMetrics = [qib, gmp, fresh, ofs].filter((value) => value !== null).length;
  if (availableMetrics === 0) {
    return finish({
      badge: 'INSUFFICIENT DATA',
      tone: 'amber',
      headline: 'Live IPO metrics are unavailable. Check the source status before making a decision.',
      bullets
    });
  }

  const age = formatAgeIst(input.snapshotUpdatedIst, input.snapshotNowMs);
  if (
    age.level !== 'fresh' ||
    input.snapshotStatus === 'cached' ||
    input.snapshotStatus === 'partial' ||
    input.snapshotStatus === 'offline' ||
    input.snapshotStatus === 'failed'
  ) {
    bullets.push(`Feed freshness is ${input.snapshotStatus === 'offline' || input.snapshotStatus === 'failed' ? 'offline' : age.label}; verify a fresh timestamp before acting.`);
    return finish({
      badge: 'FRESHNESS CHECK',
      tone: 'amber',
      headline: 'Strong conclusions are blocked until the live feed is fresh and timestamped.',
      bullets
    });
  }

  if (input.risk === 'safe' && score < policy.constructive_score) {
    return finish({
      badge: isClosed ? 'REVIEW / CAUTIOUS' : 'WAIT / SKIP FOR SAFE',
      tone: 'amber',
      headline: isClosed
        ? 'Bidding closed — track allotment & avoid chasing open-market spikes.'
        : 'Wait until Day 3 2:00 PM IST to confirm strong QIB before applying.',
      bullets
    });
  }

  if (score >= policy.constructive_score || (score >= policy.aggressive_score && input.risk === 'aggressive')) {
    return finish({
      badge: input.goal === 'hold' ? 'STRONG FUNDAMENTAL FIT' : 'CONSTRUCTIVE SETUP',
      tone: 'green',
      headline:
        input.goal === 'hold'
          ? 'Clean Fresh Issue & institutional backing fit a disciplined long-term view.'
          : 'QIB demand and GMP align well for a listing-gain watchlist setup.',
      bullets
    });
  }

  if (score <= 0) {
    return finish({
      badge: 'HIGH RISK / SKIP',
      tone: 'red',
      headline:
        qib !== null && qib < policy.low_qib_x
          ? 'Weak QIB demand & elevated risk signals — safer to skip and keep UPI cash free.'
          : 'Risk-reward looks stretched right now — avoid rushing on hype.',
      bullets
    });
  }

  return finish({
    badge: 'MIXED / STUDY DRHP',
    tone: 'amber',
    headline: 'Mixed signals — read the Fresh vs. OFS split and peer valuation before deciding.',
    bullets
  });
}

export interface AllotmentCalcResult {
  probabilityPct: number | null;
  oneInN: string;
  totalBlocked: number | null;
  realityHint: string;
}

/** Estimate allotment probability and blocked capital from finite PAN, subscription, and lot inputs. */
export function calcAllotmentOdds(pans: number, retailSub: number, lotSize: number): AllotmentCalcResult {
  if (![pans, retailSub, lotSize].every(Number.isFinite) || pans < 1 || retailSub <= 0 || lotSize <= 0) {
    debugLog.debug('decision.allotment_input_unavailable', { fields: ['pans', 'retailSub', 'lotSize'] });
    return {
      probabilityPct: null,
      oneInN: 'Unavailable',
      totalBlocked: null,
      realityHint: 'Enter finite PAN, subscription, and lot-cost values to calculate an estimate.'
    };
  }
  const n = Math.max(1, Math.min(6, Math.round(pans)));
  const sub = Math.max(1, retailSub);
  const lot = Math.max(1000, Math.round(lotSize));
  // Why: Independent-application odds compound as the complement of missing every application.
  const prob = 1 - Math.pow(1 - 1 / sub, n);
  const pct = Math.min(100, Math.max(0, prob * 100));
  const totalBlocked = n * lot;
  if (!Number.isFinite(pct) || !Number.isFinite(totalBlocked)) {
    debugLog.debug('decision.allotment_result_non_finite');
    return {
      probabilityPct: null,
      oneInN: 'Unavailable',
      totalBlocked: null,
      realityHint: 'Values are outside the supported calculation range.'
    };
  }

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
