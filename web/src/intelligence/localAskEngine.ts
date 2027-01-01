/* Lightweight client-side zero-hallucination retrieval / Q&A engine for WeLoveIPO.
 * Grounded 100% in live IPO JSON, deterministic ipoBrain analysis, and /learn terms.
 */
import type { IpoEntry } from '../lib/types';
import { LEARN_ITEMS } from '../data/ipoLearnData';
import { analyzeIpoBrain } from './ipoBrain';
import { finiteMetric, formatCurrencyMetric, formatMetric } from '../lib/ipoMetrics';

export type LocalSourceTag = 'Source: Live Feed' | 'Source: DRHP X-Ray' | 'Source: Learn Hub';

export interface LocalAskReply {
  answer: string;
  source: LocalSourceTag;
  followUps: string[];
}

function tokenize(text: string): string[] {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9\s/%-]/g, ' ')
    .split(/\s+/)
    .filter((w) => w.length >= 2);
}

export function answerLocally(question: string, ipos: IpoEntry[]): LocalAskReply {
  const q = question.trim().toLowerCase();
  const tokens = tokenize(q);
  const active = ipos.filter((i) => ['open', 'closing_today'].includes(i.lifecycle_stage || ''));
  const pool = active.length > 0 ? active : ipos;

  // 1. Direct match on an IPO name in the live feed
  const matchedIpo = ipos.find((i) => {
    const name = i.name.toLowerCase();
    return q.includes(name) || name.split(' ').some((part) => part.length >= 4 && q.includes(part));
  });
  if (matchedIpo) {
    const brain = analyzeIpoBrain(matchedIpo);
    const anomalyText = brain.anomalies[0] ? ` Note: ${brain.anomalies[0].label} — ${brain.anomalies[0].detail}` : '';
    return {
      answer: `${matchedIpo.name} (${matchedIpo.is_sme ? 'SME' : 'Mainboard'}, ${matchedIpo.lifecycle_stage || 'tracked'}): Own Brain score ${brain.score > 0 ? `${brain.score}/100` : 'Unavailable'} (${brain.confidence} confidence, ${brain.stance}). QIB ${formatMetric(matchedIpo.sub_qib, 'x')}, Retail ${formatMetric(matchedIpo.sub_retail, 'x')}, GMP ${matchedIpo.gmp_text || formatMetric(matchedIpo.gmp_pct, '%')}, EV ${formatCurrencyMetric(matchedIpo.ev_per_pan)}.${anomalyText} Educational only — not SEBI advice.`,
      source: 'Source: DRHP X-Ray',
      followUps: ['Which IPO has the best EV/PAN?', 'Explain OFS vs Fresh Issue', 'Any hype risks today?']
    };
  }

  // 2. Best EV / strongest setup query
  if (q.includes('ev') || q.includes('best') || q.includes('top') || q.includes('strongest')) {
    const ranked = [...pool]
      .filter((ipo) => finiteMetric(ipo.ev_per_pan) !== null)
      .map((ipo) => ({ ipo, brain: analyzeIpoBrain(ipo) }))
      .sort((a, b) => Number(b.ipo.ev_per_pan) - Number(a.ipo.ev_per_pan) || b.brain.score - a.brain.score);
    const top = ranked[0];
    if (top) {
      return {
        answer: `Highest reported EV/PAN in the current feed: ${top.ipo.name} — EV ${formatCurrencyMetric(top.ipo.ev_per_pan)}, Own Brain ${top.brain.score > 0 ? `${top.brain.score}/100` : 'Unavailable'} (${top.brain.stance}), QIB ${formatMetric(top.ipo.sub_qib, 'x')}, GMP ${top.ipo.gmp_text || formatMetric(top.ipo.gmp_pct, '%')}. Educational only — not SEBI advice.`,
        source: 'Source: Live Feed',
        followUps: [`Tell me about ${top.ipo.name}`, 'Summarize active risks', 'Compare QIB vs GMP']
      };
    }
    return {
      answer: 'EV/PAN data is unavailable in the current live feed.',
      source: 'Source: Live Feed',
      followUps: ['Summarize active risks', 'Compare QIB vs GMP', 'Explain EV/PAN']
    };
  }

  // 3. Risk / hype trap scan
  if (q.includes('risk') || q.includes('trap') || q.includes('hype') || q.includes('danger') || q.includes('red flag')) {
    const flagged = pool
      .map((ipo) => ({ ipo, brain: analyzeIpoBrain(ipo) }))
      .filter((x) => x.brain.anomalies.some((a) => a.tone === 'red' || a.tone === 'amber'));
    if (flagged.length > 0) {
      const summary = flagged
        .slice(0, 3)
        .map((x) => `${x.ipo.name} (${x.brain.anomalies[0].label})`)
        .join('; ');
      return {
        answer: `Flagged caution signals in current snapshot: ${summary}. Always verify Day-3 QIB demand after 2:00 PM IST and DRHP promoter exit/OFS details.`,
        source: 'Source: DRHP X-Ray',
        followUps: ['Which IPO has the best EV/PAN?', 'What is 100% OFS?', 'What is GMP vs reality?']
      };
    }
    const hasAssessableMetrics = pool.some((ipo) =>
      [ipo.sub_qib, ipo.gmp_pct, ipo.fresh_pct, ipo.ofs_pct, ipo.pe_ratio ?? ipo.pe].some((value) => finiteMetric(value) !== null)
    );
    return {
      answer: hasAssessableMetrics
        ? 'No severe hype-vs-QIB traps flagged in the current snapshot. Still inspect Fresh vs. OFS mix, P/E vs. listed peers, and cash-flow quality before applying.'
        : 'Live metrics are unavailable, so risk signals could not be assessed. Refresh the feed before relying on this check.',
      source: 'Source: Live Feed',
      followUps: ['What makes fundamentals strong?', 'Explain QIB', 'Compare QIB vs GMP']
    };
  }

  // 4. QIB vs GMP comparison
  if (q.includes('qib') && q.includes('gmp') && pool.length > 0) {
    const rows = pool.slice(0, 3).map((i) => `${i.name}: QIB ${formatMetric(i.sub_qib, 'x')} vs GMP ${i.gmp_text || formatMetric(i.gmp_pct, '%')}`);
    return {
      answer: `Live QIB vs. GMP check — ${rows.join(' | ')}. Institutional QIB bids reflect deeper due diligence than unofficial grey market premiums.`,
      source: 'Source: Live Feed',
      followUps: ['Summarize active risks', 'Explain Anchor lock-in', 'Explain Allotment odds']
    };
  }

  // 5. Weighted keyword retrieval against /learn knowledge base
  let bestTerm = LEARN_ITEMS[0];
  let bestScore = 0;
  for (const item of LEARN_ITEMS) {
    const haystack = `${item.id} ${item.title} ${(item.aliases || []).join(' ')} ${item.category} ${item.simpleMeaning} ${item.example}`.toLowerCase();
    let score = 0;
    if (q.includes(item.id.replace('-', ' '))) score += 8;
    for (const alias of item.aliases || []) {
      if (q.includes(alias.toLowerCase())) score += 6;
    }
    for (const tok of tokens) {
      if (haystack.includes(tok)) score += 1;
    }
    if (score > bestScore) {
      bestScore = score;
      bestTerm = item;
    }
  }

  if (bestScore >= 2 && bestTerm) {
    return {
      answer: `${bestTerm.title}: ${bestTerm.simpleMeaning} Strong sign: ${bestTerm.good}. Example: ${bestTerm.example}`,
      source: 'Source: Learn Hub',
      followUps: ['Summarize active risks', 'Which IPO has the best EV/PAN?', 'What makes fundamentals strong?']
    };
  }

  return {
    answer: 'I can look up any live IPO by name, rank best EV/PAN, flag hype traps, compare QIB vs. GMP, or explain any IPO term (OFS, Anchor, P/E, Allotment, GMP). Educational only — not SEBI advice.',
    source: 'Source: Learn Hub',
    followUps: ['Which IPO has the best EV/PAN?', 'Summarize active risks', 'Explain OFS vs Fresh Issue']
  };
}
