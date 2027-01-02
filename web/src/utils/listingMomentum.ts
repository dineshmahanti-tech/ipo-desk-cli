import type { IpoEntry } from '../lib/types';
import { parseNum } from '../lib/api';
import { finiteMetric } from '../lib/ipoMetrics';

export interface MomentumSignal {
  label: string;
  points: number;
  status: 'Good' | 'Catch' | 'Red Flag' | 'Unavailable';
  detail: string;
}

export interface ListingMomentumMatrix {
  score: number | null;
  verdict: 'Listing-Day Exit Lean' | 'Hold / Accumulate Study' | 'Mixed — Verify' | 'Unavailable';
  signals: MomentumSignal[];
  disclaimer: string;
}

export function computeListingMomentum(ipo: IpoEntry, marketRegime: 'Strong' | 'Mixed' | 'Weak'): ListingMomentumMatrix {
  const qib = finiteMetric(ipo.sub_qib);
  const issueCr = parseNum(ipo.issue_size);
  const anchor = Boolean(ipo.anchor_lockin_30d || ipo.anchor_lockin_90d);
  const signals: MomentumSignal[] = [];

  if (qib === null) {
    signals.push({ label: 'Day-3 QIB', points: 0, status: 'Unavailable', detail: 'Unavailable' });
  } else if (qib >= 5) {
    signals.push({ label: 'Day-3 QIB', points: 30, status: 'Good', detail: `${qib.toFixed(1)}x institutional demand` });
  } else if (qib >= 2) {
    signals.push({ label: 'Day-3 QIB', points: 15, status: 'Catch', detail: `${qib.toFixed(1)}x moderate demand` });
  } else {
    signals.push({ label: 'Day-3 QIB', points: -15, status: 'Red Flag', detail: `${qib.toFixed(1)}x weak demand` });
  }

  if (anchor) {
    signals.push({ label: 'Anchor Quality', points: 15, status: 'Good', detail: 'Lock-in information present' });
  } else {
    signals.push({ label: 'Anchor Quality', points: 0, status: 'Unavailable', detail: 'Unavailable' });
  }

  if (!Number.isFinite(issueCr) || issueCr <= 0) {
    signals.push({ label: 'Issue Size', points: 0, status: 'Unavailable', detail: 'Unavailable' });
  } else if (issueCr <= 500) {
    signals.push({ label: 'Issue Size', points: 10, status: 'Catch', detail: `₹${issueCr.toFixed(0)} Cr — smaller float risk` });
  } else {
    signals.push({ label: 'Issue Size', points: 5, status: 'Good', detail: `₹${issueCr.toFixed(0)} Cr issue` });
  }

  const regimePoints = marketRegime === 'Strong' ? 15 : marketRegime === 'Mixed' ? 0 : -15;
  signals.push({
    label: 'Market Regime',
    points: regimePoints,
    status: marketRegime === 'Strong' ? 'Good' : marketRegime === 'Weak' ? 'Red Flag' : 'Catch',
    detail: `${marketRegime} user-selected regime`
  });

  const score = signals.reduce((sum, signal) => sum + signal.points, 0);
  const verdict = score >= 40
    ? 'Hold / Accumulate Study'
    : score <= 5
      ? 'Listing-Day Exit Lean'
      : 'Mixed — Verify';

  return {
    score,
    verdict,
    signals,
    disclaimer: 'Educational rule-based scenario — not a prediction or investment advice.'
  };
}
