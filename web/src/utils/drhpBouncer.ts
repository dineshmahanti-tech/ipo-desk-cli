/** Evidence-based issue-mix, demand, and anchor-lock-in summaries for IPO review surfaces. */
import type { IpoEntry } from '../lib/types';
import { finiteMetric } from '../lib/ipoMetrics';
import ipoHeuristics from '../lib/ipoPolicy';
import { parseExplicitIpoDate } from '../lib/ipoDates';

export interface XraySummary {
  good: string;
  catchLine: string;
  buyerBadge: string;
  buyerTone: 'green' | 'amber' | 'red';
}

/** Summarize available issue-mix and demand evidence without inferring missing values. */
export function buildXray(ipo: IpoEntry): XraySummary {
  const fresh = finiteMetric(ipo.fresh_pct);
  const ofs = finiteMetric(ipo.ofs_pct);
  const qib = finiteMetric(ipo.sub_qib);
  const retail = finiteMetric(ipo.sub_retail);
  const gmp = finiteMetric(ipo.gmp_pct);
  const policy = ipoHeuristics.xray;

  let good = 'Live metrics are unavailable. Check the DRHP for sales and profit consistency.';
  if (fresh !== null && fresh >= policy.fresh_majority_pct) good = `Fresh capital (${fresh}%) actually goes into growing the business.`;
  else if (qib !== null && qib >= policy.qib_strong_x) good = `Strong institutional demand (QIB ${qib.toFixed(1)}x) backs the issue.`;
  else if (gmp !== null && gmp >= policy.gmp_healthy_pct) good = `Healthy grey-market cushion (+${gmp.toFixed(1)}% GMP, unofficial).`;

  let catchLine = 'Verify peer P/E valuation and margin stability before bidding.';
  if (ofs !== null && ofs >= policy.ofs_majority_pct) catchLine = `Majority OFS (${ofs}%) — existing investors are cashing out.`;
  else if (gmp !== null && qib !== null && gmp >= policy.gmp_hype_pct && qib < policy.qib_weak_x) catchLine = `High GMP (+${gmp.toFixed(1)}%) vs. weak QIB (${qib.toFixed(1)}x) — hype risk.`;
  else if (qib !== null && qib < policy.qib_missing_x) catchLine = `Low QIB (${qib.toFixed(1)}x) so far — big funds haven't committed.`;
  else if (retail !== null && retail >= policy.retail_crowded_x) catchLine = `Crowded retail (${retail.toFixed(1)}x) crushes allotment odds.`;

  let buyerBadge = 'Too Early to Tell';
  let buyerTone: XraySummary['buyerTone'] = 'amber';
  if (qib !== null && qib >= policy.qib_backing_x) {
    buyerBadge = 'Big Funds Backing';
    buyerTone = 'green';
  } else if (retail !== null && qib !== null && retail >= policy.retail_noise_x && qib < policy.qib_weak_x) {
    buyerBadge = 'Mostly Retail Noise';
    buyerTone = 'red';
  }

  return { good, catchLine, buyerBadge, buyerTone };
}

/** Flag configured hype patterns only when both supporting metrics are available. */
export function detectFomoHype(ipo: IpoEntry): { hyped: boolean; reason: string } {
  const gmp = finiteMetric(ipo.gmp_pct);
  const qib = finiteMetric(ipo.sub_qib);
  const ofs = finiteMetric(ipo.ofs_pct);
  const policy = ipoHeuristics.fomo;
  if (gmp !== null && qib !== null && gmp >= policy.gmp_extreme_pct && qib < policy.qib_weak_x) {
    return {
      hyped: true,
      reason: `High GMP (+${gmp.toFixed(0)}%) feels exciting, but QIB is only ${qib.toFixed(1)}x. Take 10 seconds to check where the money goes.`
    };
  }
  if (gmp !== null && ofs !== null && gmp >= policy.gmp_extreme_pct && ofs >= policy.ofs_majority_pct) {
    return {
      hyped: true,
      reason: `High GMP (+${gmp.toFixed(0)}%) paired with ${ofs}% OFS exit. Take 10 seconds to double-check before applying.`
    };
  }
  return { hyped: false, reason: '' };
}

export interface LockinBadge {
  label: string;
  urgent: boolean;
}

/** Derive anchor lock-in timing from an explicit listing date and the configured policy. */
export function getAnchorLockinBadge(listingDateStr: string | undefined, now: Date = new Date()): LockinBadge | null {
  const listingDate = parseExplicitIpoDate(listingDateStr);
  if (!listingDate) return null;
  // Why: Shift both instants to IST before comparing calendar dates at the UTC day boundary.
  const daysSince = Math.floor((now.getTime() + 19800000) / 86400000) -
    Math.floor((listingDate.getTime() + 19800000) / 86400000);
  if (daysSince < 0) return null;
  const policy = ipoHeuristics.anchor_lockin;
  if (daysSince < policy.first_days) {
    const left = policy.first_days - daysSince;
    return {
      label: left <= policy.warning_days ? `${policy.first_days}d Anchor unlocks in ${left}d — watch volatility` : `${policy.first_days}d Anchor lock active (${left}d left)`,
      urgent: left <= policy.urgent_days
    };
  }
  if (daysSince < policy.second_days) {
    const left = policy.second_days - daysSince;
    return {
      label: left <= policy.warning_days ? `${policy.second_days}d Anchor unlocks in ${left}d — expect supply` : `${policy.first_days}d unlock passed · ${policy.second_days}d in ${left}d`,
      urgent: left <= policy.urgent_days
    };
  }
  return { label: `${policy.second_days}d Anchor unlock passed`, urgent: false };
}
