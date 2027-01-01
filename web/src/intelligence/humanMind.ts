/* Behavioral psychology & cognitive bias guardrails for WeLoveIPO.
 * Runs 100% locally in the browser to help retail investors pause before emotional decisions.
 */
import type { IpoEntry } from '../lib/types';
import type { DiaryEntry } from '../utils/ipoDiaryStore';

export interface BiasNudge {
  bias: 'FOMO Chasing' | 'Herd Mentality' | 'Loss Aversion' | 'Overconfidence' | 'Calm Discipline';
  severity: 'high' | 'medium' | 'low';
  cooldownSec: number;
  message: string;
}

export interface BiasMirrorSummary {
  disciplineScore: number; // 0-100
  dominantBias: string;
  insight: string;
  suggestedHabit: string;
}

export function detectIpoBias(ipo: IpoEntry, riskAppetite: 'safe' | 'balanced' | 'aggressive' = 'balanced'): BiasNudge {
  const gmpPct = Number(ipo.gmp_pct || 0);
  const qib = Number(ipo.sub_qib || 0);
  const retail = Number(ipo.sub_retail || 0);
  const stage = String(ipo.lifecycle_stage || '');

  if (gmpPct >= 30 && qib < 2) {
    return {
      bias: 'FOMO Chasing',
      severity: 'high',
      cooldownSec: 12,
      message: `GMP is ${gmpPct.toFixed(0)}% while QIB is only ${qib.toFixed(1)}x. Pause for 12 seconds — hype moves faster than fundamentals.`
    };
  }

  if (retail >= 40 && qib < 3) {
    return {
      bias: 'Herd Mentality',
      severity: 'high',
      cooldownSec: 10,
      message: `Retail crowding (${retail.toFixed(1)}x) is far ahead of institutional buyers (${qib.toFixed(1)}x). Avoid following the crowd blindly.`
    };
  }

  if (stage === 'open' && qib < 1 && riskAppetite === 'aggressive') {
    return {
      bias: 'Overconfidence',
      severity: 'medium',
      cooldownSec: 6,
      message: 'Early-day bidding locks up cash before smart money reveals conviction on Day 3 after 2:00 PM IST.'
    };
  }

  if (gmpPct < 0 && stage === 'allotment_out') {
    return {
      bias: 'Loss Aversion',
      severity: 'medium',
      cooldownSec: 5,
      message: 'Negative pre-listing mood can trigger panic decisions. Review your original thesis instead of the daily rumor mill.'
    };
  }

  return {
    bias: 'Calm Discipline',
    severity: 'low',
    cooldownSec: 0,
    message: 'Balanced metrics right now — double-check Fresh vs. OFS and lot sizing before committing.'
  };
}

export function computeBiasMirror(entries: DiaryEntry[]): BiasMirrorSummary {
  if (!entries.length) {
    return {
      disciplineScore: 70,
      dominantBias: 'Clean Slate',
      insight: 'Log a few IPO applications in your Diary to unlock your personal decision mirror.',
      suggestedHabit: 'Before applying, note whether QIB demand crossed 5x by Day 3.'
    };
  }

  const total = entries.length;
  const maxPans = Math.max(...entries.map((e) => e.pans || 1));
  const avgPans = entries.reduce((s, e) => s + (e.pans || 1), 0) / total;
  const holdingCount = entries.filter((e) => e.status === 'Holding').length;
  const exitedLosses = entries.filter((e) => e.status === 'Exited' && e.realizedPnl < 0).length;
  const exitedWins = entries.filter((e) => e.status === 'Exited' && e.realizedPnl > 0).length;

  let score = 78;
  let dominantBias = 'Balanced Process';
  let insight = 'Your logged activity shows measured participation across applications.';
  let suggestedHabit = 'Keep logging both allotted and unallotted outcomes to track real hit rate.';

  if (maxPans >= 5 && avgPans >= 3.5) {
    score -= 14;
    dominantBias = 'Size Creep / Overconfidence';
    insight = `You frequently apply across ${avgPans.toFixed(1)} PANs on average, blocking substantial short-term cash.`;
    suggestedHabit = 'Check the Odds Calculator before tying up extra family PANs on 50x+ oversubscribed issues.';
  } else if (holdingCount > exitedWins + exitedLosses && total >= 3) {
    score -= 8;
    dominantBias = 'Possible Loss Aversion';
    insight = `${holdingCount} of ${total} entries are still marked Holding — make sure each has a clear Q1 earnings checkpoint.`;
    suggestedHabit = 'Review post-listing 30-day & 90-day anchor lock-in dates to separate investing from hoping.';
  } else if (exitedWins > 0 && exitedLosses === 0 && total >= 3) {
    score += 10;
    dominantBias = 'Disciplined Profit-Taker';
    insight = `Strong realized discipline so far (${exitedWins} profitable exits logged). Watch out for recency bias on hot streaks.`;
    suggestedHabit = 'Treat every new IPO independently — past wins do not guarantee the next allotment or listing.';
  }

  return {
    disciplineScore: Math.max(20, Math.min(98, Math.round(score))),
    dominantBias,
    insight,
    suggestedHabit
  };
}
