import type { IpoEntry } from '../lib/types';

export interface XraySummary {
  good: string;
  catchLine: string;
  buyerBadge: string;
  buyerTone: 'green' | 'amber' | 'red';
}

export function buildXray(ipo: IpoEntry): XraySummary {
  const fresh = Number(ipo.fresh_pct || 0);
  const ofs = Number(ipo.ofs_pct || 0);
  const qib = Number(ipo.sub_qib || 0);
  const retail = Number(ipo.sub_retail || 0);
  const gmp = Number(ipo.gmp_pct || 0);

  let good = 'Check the DRHP for 3-year sales & profit consistency.';
  if (fresh >= 60) good = `Fresh capital (${fresh}%) actually goes into growing the business.`;
  else if (qib >= 10) good = `Strong institutional demand (QIB ${qib.toFixed(1)}x) backs the issue.`;
  else if (gmp >= 15) good = `Healthy grey-market cushion (+${gmp.toFixed(1)}% GMP, unofficial).`;

  let catchLine = 'Verify peer P/E valuation and margin stability before bidding.';
  if (ofs >= 70) catchLine = `Majority OFS (${ofs}%) — existing investors are cashing out.`;
  else if (gmp >= 20 && qib < 2) catchLine = `High GMP (+${gmp.toFixed(1)}%) vs. weak QIB (${qib.toFixed(1)}x) — hype risk.`;
  else if (qib < 1) catchLine = `Low QIB (${qib.toFixed(1)}x) so far — big funds haven't committed.`;
  else if (retail >= 50) catchLine = `Crowded retail (${retail.toFixed(1)}x) crushes allotment odds.`;

  let buyerBadge = 'Too Early to Tell';
  let buyerTone: XraySummary['buyerTone'] = 'amber';
  if (qib >= 8) {
    buyerBadge = 'Big Funds Backing';
    buyerTone = 'green';
  } else if (retail >= 10 && qib < 2) {
    buyerBadge = 'Mostly Retail Noise';
    buyerTone = 'red';
  }

  return { good, catchLine, buyerBadge, buyerTone };
}

export function detectFomoHype(ipo: IpoEntry): { hyped: boolean; reason: string } {
  const gmp = Number(ipo.gmp_pct || 0);
  const qib = Number(ipo.sub_qib || 0);
  const ofs = Number(ipo.ofs_pct || 0);
  if (gmp >= 35 && qib < 2) {
    return {
      hyped: true,
      reason: `High GMP (+${gmp.toFixed(0)}%) feels exciting, but QIB is only ${qib.toFixed(1)}x. Take 10 seconds to check where the money goes.`
    };
  }
  if (gmp >= 35 && ofs >= 70) {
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

export function getAnchorLockinBadge(listingDateStr: string | undefined, now: Date = new Date()): LockinBadge | null {
  if (!listingDateStr || /tbd|n\/a/i.test(listingDateStr)) return null;
  const parsed = Date.parse(`${listingDateStr} ${now.getFullYear()}`);
  const ts = Number.isFinite(parsed) ? parsed : Date.parse(listingDateStr);
  if (!Number.isFinite(ts)) return null;

  const daysSince = Math.floor((now.getTime() - ts) / 86400000);
  if (daysSince < 0) return null;
  if (daysSince < 30) {
    const left = 30 - daysSince;
    return {
      label: left <= 14 ? `30d Anchor unlocks in ${left}d — watch volatility` : `30d Anchor lock active (${left}d left)`,
      urgent: left <= 7
    };
  }
  if (daysSince < 90) {
    const left = 90 - daysSince;
    return {
      label: left <= 14 ? `90d Anchor unlocks in ${left}d — expect supply` : `30d unlock passed · 90d in ${left}d`,
      urgent: left <= 7
    };
  }
  return { label: '90d Anchor unlock passed', urgent: false };
}
