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

  const roe = finiteMetric(ipo.roe);
  if (roe !== null) {
    // Why: 15%+ ROE is a transparent quality floor; values below 10% are a red flag under this rule set.
    if (roe >= 15) callouts.push({ label: 'Good', title: 'ROE', detail: `${roe.toFixed(1)}% — above the 15% quality threshold.` });
    else if (roe >= 10) callouts.push({ label: 'Catch', title: 'ROE', detail: `${roe.toFixed(1)}% — moderate return on equity; verify trend.` });
    else callouts.push({ label: 'Red Flag', title: 'ROE', detail: `${roe.toFixed(1)}% — below the 10% caution threshold.` });
  }

  const debtToEquity = finiteMetric(ipo.debt_to_equity);
  if (debtToEquity !== null) {
    // Why: Leverage above 1x raises balance-sheet sensitivity; the 0.5x split distinguishes lower leverage.
    if (debtToEquity <= 0.5) callouts.push({ label: 'Good', title: 'Debt-to-equity', detail: `${debtToEquity.toFixed(2)}x — below the 0.5x quality threshold.` });
    else if (debtToEquity <= 1) callouts.push({ label: 'Catch', title: 'Debt-to-equity', detail: `${debtToEquity.toFixed(2)}x — moderate leverage.` });
    else callouts.push({ label: 'Red Flag', title: 'Debt-to-equity', detail: `${debtToEquity.toFixed(2)}x — above the 1.0x caution threshold.` });
  }

  const profitJump = finiteMetric(ipo.pre_ipo_profit_jump_pct);
  if (profitJump !== null) {
    // Why: A 100%+ pre-IPO jump can be a one-time spike; 50–100% remains a verification band.
    if (profitJump >= 100) callouts.push({ label: 'Red Flag', title: 'Pre-IPO profit jump', detail: `${profitJump.toFixed(0)}% — above the 100% pre-IPO spike caution threshold.` });
    else if (profitJump >= 50) callouts.push({ label: 'Catch', title: 'Pre-IPO profit jump', detail: `${profitJump.toFixed(0)}% — verify whether the jump is repeatable.` });
    else callouts.push({ label: 'Good', title: 'Pre-IPO profit jump', detail: `${profitJump.toFixed(0)}% — below the 50% spike band.` });
  }

  if (!callouts.length) {
    callouts.push({ label: 'Catch', title: 'Peer data unavailable', detail: 'P/E and OFS data are unavailable; review the RHP directly.' });
  }
  return callouts;
}
