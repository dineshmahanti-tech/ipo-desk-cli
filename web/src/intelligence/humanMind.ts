/** Apply local evidence, freshness, and diary-pattern checks as educational decision nudges. */
import type { IpoEntry } from '../lib/types';
import { formatAgeIst } from '../lib/api';
import { finiteMetric } from '../lib/ipoMetrics';
import ipoHeuristics from '../lib/ipoPolicy';
import { parseExplicitIpoDate } from '../lib/ipoDates';
import { loadDiary, type DiaryEntry } from '../utils/ipoDiaryStore';
import { debugLog } from '../utils/debugLog';

export const EDUCATIONAL_FRAMEWORK_DISCLAIMER = 'Educational framework only — not SEBI investment advice.';

export interface HumanMindContext {
  snapshotUpdatedIst?: string;
  snapshotStatus?: string;
  ipos?: IpoEntry[];
  nowMs?: number;
}

export interface BiasNudge {
  bias: 'FOMO Chasing' | 'Herd Mentality' | 'Loss Aversion' | 'Overconfidence' | 'Stale/Missing Data' | 'Capital Collision' | 'Recency Bias' | 'Calm Discipline';
  severity: 'high' | 'medium' | 'low';
  cooldownSec: number;
  message: string;
  warnings: string[];
  disclaimer: string;
}

export interface BiasMirrorSummary {
  disciplineScore: number;
  dominantBias: string;
  insight: string;
  suggestedHabit: string;
  disclaimer: string;
}

function median(values: number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

/** Detect a recent diary outcome that is unusually large relative to earlier logged outcomes. */
export function detectDiaryRecencyBias(entries: DiaryEntry[]): string | null {
  const parsedOutcomes = entries
    .filter((entry) => entry.status === 'Exited' && entry.amountBlocked > 0 && Number.isFinite(entry.realizedPnl))
    .map((entry) => ({
      at: Date.parse(entry.loggedAt),
      returnPct: (entry.realizedPnl / entry.amountBlocked) * 100
    }));
  const outcomes = parsedOutcomes.filter((entry) => Number.isFinite(entry.at) && Number.isFinite(entry.returnPct))
    .sort((a, b) => a.at - b.at);
  if (outcomes.length < parsedOutcomes.length) {
    debugLog.debug('analytics.diary_invalid_date_or_return', { rejected: parsedOutcomes.length - outcomes.length });
  }
  if (outcomes.length < 4) return null;

  const previousReturns = outcomes.slice(0, -1).map((entry) => entry.returnPct);
  const baseline = median(previousReturns);
  // Why: Median absolute deviation limits the influence of earlier outlier outcomes.
  const mad = median(previousReturns.map((value) => Math.abs(value - baseline)));
  const latest = outcomes[outcomes.length - 1].returnPct;
  if (latest <= baseline || latest - baseline < Math.max(5, mad * 2.5)) return null;
  return `Your latest logged outcome (${latest.toFixed(1)}%) is an outlier versus your earlier diary outcomes (${baseline.toFixed(1)}% median); treat the next IPO as a separate case.`;
}

function findCapitalCollisions(ipo: IpoEntry, ipos: IpoEntry[], nowMs: number): string[] {
  const activeStages = new Set(['open', 'closing_today', 'allotment_pending']);
  if (!activeStages.has(String(ipo.lifecycle_stage || '').toLowerCase())) return [];
  const start = parseExplicitIpoDate(ipo.open_date);
  const end = parseExplicitIpoDate(ipo.allotment_date);
  if (!start || !end || end < start) return [];

  const today = new Date(nowMs);
  const currentDay = Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), today.getUTCDate());
  const currentEnd = end.getTime();
  if (currentEnd < currentDay) return [];

  return ipos
    .filter((other) => other.name !== ipo.name && activeStages.has(String(other.lifecycle_stage || '').toLowerCase()))
    .filter((other) => {
      const otherStart = parseExplicitIpoDate(other.open_date);
      const otherEnd = parseExplicitIpoDate(other.allotment_date);
      return Boolean(otherStart && otherEnd && otherEnd >= otherStart &&
        start.getTime() <= otherEnd.getTime() && otherStart.getTime() <= end.getTime());
    })
    .map((other) => other.name);
}

function snapshotFreshness(context: HumanMindContext): 'fresh' | 'warn' | 'stale' {
  const age = formatAgeIst(context.snapshotUpdatedIst, context.nowMs);
  if (age.level === 'stale' || context.snapshotStatus === 'offline' || context.snapshotStatus === 'failed') return 'stale';
  if (age.level === 'warn' || context.snapshotStatus === 'cached' || context.snapshotStatus === 'partial') return 'warn';
  return 'fresh';
}

/** Evaluate the supplied IPO against freshness and configured behavioral-risk signals. */
export function detectIpoBias(
  ipo: IpoEntry,
  riskAppetite: 'safe' | 'balanced' | 'aggressive' = 'balanced',
  context: HumanMindContext = {}
): BiasNudge {
  const gmpPct = finiteMetric(ipo.gmp_pct);
  const qib = finiteMetric(ipo.sub_qib);
  const nii = finiteMetric(ipo.sub_nii);
  const retail = finiteMetric(ipo.sub_retail);
  const stage = String(ipo.lifecycle_stage || '').toLowerCase();
  const policy = ipoHeuristics.bias;
  const warnings: string[] = [];
  const freshness = snapshotFreshness(context);

  if (freshness === 'stale') warnings.push('Live feed is stale or its timestamp is unavailable; do not treat the current signals as fresh.');
  else if (freshness === 'warn') warnings.push('The feed is aging or cached; verify the source before relying on strong signals.');
  const collisions = findCapitalCollisions(ipo, context.ipos || [], context.nowMs ?? Date.now());
  if (collisions.length) warnings.push(`Capital-slot overlap: allotment windows also overlap for ${collisions.join(', ')}.`);
  const recencyWarning = detectDiaryRecencyBias(loadDiary());
  if (recencyWarning) warnings.push(recencyWarning);

  let bias: BiasNudge['bias'] = 'Calm Discipline';
  let severity: BiasNudge['severity'] = 'low';
  let cooldownSec = 0;
  let reason = '';

  if (gmpPct !== null && qib !== null && gmpPct >= policy.gmp_extreme_pct && qib < policy.qib_weak_x) {
    bias = 'FOMO Chasing';
    severity = 'high';
    cooldownSec = policy.cooldown_fomo_sec;
    reason = `GMP is ${gmpPct.toFixed(0)}% while QIB is only ${qib.toFixed(1)}x. Pause before reacting to hype.`;
  } else if (
    qib !== null &&
    qib < policy.qib_moderate_x &&
    ((retail !== null && retail >= policy.retail_crowded_x) ||
      (nii !== null && nii >= ipoHeuristics.brain.nii_strong_x))
  ) {
    bias = 'Herd Mentality';
    severity = 'high';
    cooldownSec = policy.cooldown_herd_sec;
    reason = `Crowd demand (NII ${nii === null ? 'Unavailable' : `${nii.toFixed(1)}x`}, Retail ${retail === null ? 'Unavailable' : `${retail.toFixed(1)}x`}) is ahead of QIB (${qib.toFixed(1)}x); crowd demand alone is not confirmation.`;
  } else if (freshness !== 'fresh') {
    bias = 'Stale/Missing Data';
    severity = freshness === 'stale' ? 'high' : 'medium';
    reason = 'Strong conclusions are blocked until the loaded feed is current and timestamped.';
  } else if (collisions.length) {
    bias = 'Capital Collision';
    severity = 'medium';
    reason = 'Check whether overlapping allotment windows would lock up cash needed elsewhere.';
  } else if (recencyWarning) {
    bias = 'Recency Bias';
    severity = 'medium';
    reason = recencyWarning;
  } else if (stage === 'open' && qib !== null && qib < policy.qib_early_x && riskAppetite === 'aggressive') {
    bias = 'Overconfidence';
    severity = 'medium';
    cooldownSec = policy.cooldown_overconfidence_sec;
    reason = 'Early bidding can lock up cash before later institutional demand is visible.';
  } else if (gmpPct !== null && gmpPct < 0 && stage === 'allotment_out') {
    bias = 'Loss Aversion';
    severity = 'medium';
    cooldownSec = policy.cooldown_loss_aversion_sec;
    reason = 'Negative pre-listing mood can trigger panic decisions; review your original thesis.';
  } else {
    reason = [gmpPct, qib, retail].every((value) => value === null)
      ? 'Live metrics are unavailable; refresh the IPO feed before reviewing market signals.'
      : 'Available metrics do not trigger a specific warning; double-check issue mix and lot sizing.';
  }

  const message = [reason, ...warnings, EDUCATIONAL_FRAMEWORK_DISCLAIMER].filter(Boolean).join(' ');
  return { bias, severity, cooldownSec, message, warnings, disclaimer: EDUCATIONAL_FRAMEWORK_DISCLAIMER };
}

/** Summarize repeated diary patterns as a non-predictive local discipline mirror. */
export function computeBiasMirror(entries: DiaryEntry[]): BiasMirrorSummary {
  if (!entries.length) {
    return {
      disciplineScore: 0,
      dominantBias: 'Clean Slate',
      insight: 'Log IPO applications in your Diary to unlock a personal decision mirror.',
      suggestedHabit: 'Before applying, record the evidence and the reason for your decision.',
      disclaimer: EDUCATIONAL_FRAMEWORK_DISCLAIMER
    };
  }

  const total = entries.length;
  const maxPans = Math.max(...entries.map((entry) => entry.pans || 1));
  const avgPans = entries.reduce((sum, entry) => sum + (entry.pans || 1), 0) / total;
  const holdingCount = entries.filter((entry) => entry.status === 'Holding').length;
  const exitedLosses = entries.filter((entry) => entry.status === 'Exited' && entry.realizedPnl < 0).length;
  const exitedWins = entries.filter((entry) => entry.status === 'Exited' && entry.realizedPnl > 0).length;
  const recencyWarning = detectDiaryRecencyBias(entries);

  let score = 78;
  let dominantBias = 'Balanced Process';
  let insight = 'Your logged activity shows measured participation across applications.';
  let suggestedHabit = 'Keep logging outcomes to review your process over time.';

  if (maxPans >= 5 && avgPans >= 3.5) {
    score -= 14;
    dominantBias = 'Size Creep / Overconfidence';
    insight = `You frequently apply across ${avgPans.toFixed(1)} PANs on average, blocking more short-term cash.`;
    suggestedHabit = 'Review allotment odds and cash requirements before using additional PANs.';
  } else if (recencyWarning) {
    score -= 8;
    dominantBias = 'Recency Bias Risk';
    insight = recencyWarning;
    suggestedHabit = 'Write a fresh thesis for each IPO instead of extrapolating a recent outlier.';
  } else if (holdingCount > exitedWins + exitedLosses && total >= 3) {
    score -= 8;
    dominantBias = 'Possible Loss Aversion';
    insight = `${holdingCount} of ${total} entries are marked Holding; set a review checkpoint for each.`;
    suggestedHabit = 'Review each holding against its original thesis and current evidence.';
  } else if (exitedWins > 0 && exitedLosses === 0 && total >= 3) {
    score += 10;
    dominantBias = 'Disciplined Profit-Taker';
    insight = `${exitedWins} profitable exits are logged; past wins do not guarantee future outcomes.`;
    suggestedHabit = 'Treat every new IPO independently and record both positive and negative outcomes.';
  }

  return {
    disciplineScore: Math.max(20, Math.min(98, Math.round(score))),
    dominantBias,
    insight,
    suggestedHabit,
    disclaimer: EDUCATIONAL_FRAMEWORK_DISCLAIMER
  };
}
