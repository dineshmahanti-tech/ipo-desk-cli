import type { IpoEntry } from '../lib/types';
import { finiteMetric } from '../lib/ipoMetrics';

export interface PeerCallout {
  label: 'Good' | 'Catch' | 'Red Flag';
  title: string;
  detail: string;
}

export function computePeerValuation(ipo: IpoEntry): PeerCallout[] {
  const callouts: PeerCallout[] = [];
  const pe = finiteMetric(ipo.pe_ratio ?? ipo.pe);
  if (pe === null) {
    // Why: Missing peer-comparable P/E is not treated as a valuation claim.
  } else if (pe <= 25) {
    callouts.push({ label: 'Good', title: 'P/E valuation', detail: `${pe.toFixed(1)}x — at or below the 25x quality threshold.` });
  } else if (pe <= 40) {
    callouts.push({ label: 'Catch', title: 'P/E valuation', detail: `${pe.toFixed(1)}x — moderate premium; verify growth.` });
  } else {
    // Why: 40x is a transparent valuation guard, not a guarantee of poor returns.
    callouts.push({ label: 'Red Flag', title: 'P/E valuation', detail: `${pe.toFixed(1)}x — above the 40x caution threshold.` });
  }

  const ofs = finiteMetric(ipo.ofs_pct);
  if (ofs === null) {
    // No OFS claim when unavailable.
  } else if (ofs >= 80) {
    // Why: 80%+ OFS means most proceeds do not fund the issuer's growth.
    callouts.push({ label: 'Red Flag', title: 'OFS share', detail: `${ofs.toFixed(0)}% OFS — mostly shareholder exit.` });
  } else if (ofs >= 50) {
    callouts.push({ label: 'Catch', title: 'OFS share', detail: `${ofs.toFixed(0)}% OFS — significant insider exit.` });
  } else {
    callouts.push({ label: 'Good', title: 'OFS share', detail: `${ofs.toFixed(0)}% OFS — majority proceeds are fresh issue.` });
  }

  if (!callouts.length) {
    callouts.push({ label: 'Catch', title: 'Peer data unavailable', detail: 'P/E and OFS data are unavailable; review the RHP directly.' });
  }
  return callouts;
}
