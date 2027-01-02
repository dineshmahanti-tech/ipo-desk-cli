/** Answer educational questions from current IPO evidence, learning material, and local profile data. */
import type { IpoEntry } from '../lib/types';
import { LEARN_ITEMS } from '../data/ipoLearnData';
import { formatAgeIst } from '../lib/api';
import { finiteMetric, formatCurrencyMetric, formatMetric } from '../lib/ipoMetrics';
import { loadDiary } from '../utils/ipoDiaryStore';
import { computeReadinessSummary } from './readinessProfile';
import { analyzeIpoBrain, type ReasoningEffort } from './ipoBrain';

export type LocalSourceTag = 'Source: Live Feed' | 'Source: DRHP X-Ray' | 'Source: Learn Hub' | 'Source: Local Profile';
export type LocalAskIntent = 'fact' | 'comparison' | 'strategy' | 'glossary' | 'profile' | 'unknown';

export interface LocalAskContext {
  snapshotUpdatedIst?: string;
  snapshotStatus?: string;
  nowMs?: number;
  reasoningEffort?: ReasoningEffort;
}

export interface LocalAskReply {
  answer: string;
  source: LocalSourceTag;
  followUps: string[];
  intent: LocalAskIntent;
  reasoningEffort: ReasoningEffort;
  fieldsUsed: string[];
  fieldsMissing: string[];
}

const EDUCATIONAL_NOTE = 'Educational framework only — not SEBI investment advice.';

function tokenize(text: string): string[] {
  return text.toLowerCase().replace(/[^a-z0-9\s/%-]/g, ' ').split(/\s+/).filter((word) => word.length >= 2);
}

function classifyIntent(question: string, hasNamedIpo: boolean): { intent: LocalAskIntent; effort: ReasoningEffort } {
  if (/\b(my diary|diary|my profile|my readiness|my experience|my applications|readiness level)\b/.test(question)) {
    return { intent: 'profile', effort: 'fast' };
  }
  if (/\b(explain|define|meaning of)\b/.test(question) ||
      (!hasNamedIpo && /\b(what is|what does)\b/.test(question) &&
      /\b(qib|nii|retail|gmp|ofs|fresh issue|anchor|allotment|p\/e|ev\/pan)\b/.test(question))) {
    return { intent: 'glossary', effort: 'fast' };
  }
  if (/\b(compare|comparison|versus| vs |between|rank|best|top|strongest)\b/.test(` ${question} `)) {
    return { intent: 'comparison', effort: /\b(why|counter|bear|deep|trade-?off)\b/.test(question) ? 'deep' : 'balanced' };
  }
  if (/\b(should|apply|strategy|risk|risk-reward|what if|thesis|recommend)\b/.test(question)) {
    return { intent: 'strategy', effort: /\b(why|counter|bear|deep|trade-?off)\b/.test(question) ? 'deep' : 'balanced' };
  }
  return { intent: 'fact', effort: 'fast' };
}

function feedCitation(fields: string[], context: LocalAskContext): string {
  const timestamp = context.snapshotUpdatedIst?.trim();
  const age = formatAgeIst(timestamp, context.nowMs);
  const fieldLabel = fields.length ? fields.join(', ') : 'requested fields';
  return `Source: live feed · ${fieldLabel} · ${timestamp ? `updated ${timestamp}` : 'timestamp Unavailable'} (${age.label})`;
}

function withDisclaimer(answer: string): string {
  return `${answer} ${EDUCATIONAL_NOTE}`;
}

function findNamedIpos(question: string, ipos: IpoEntry[]): IpoEntry[] {
  return ipos.filter((ipo) => {
    const name = String(ipo.name || '').toLowerCase();
    return name.length > 0 && (question.includes(name) || name.split(/\s+/).some((part) => part.length >= 4 && question.includes(part)));
  });
}

function metricLine(ipo: IpoEntry): string {
  return `QIB ${formatMetric(ipo.sub_qib, 'x')}, NII ${formatMetric(ipo.sub_nii, 'x')}, Retail ${formatMetric(ipo.sub_retail, 'x')}, GMP ${formatMetric(ipo.gmp_pct, '%')}, Fresh ${formatMetric(ipo.fresh_pct, '%')}, OFS ${formatMetric(ipo.ofs_pct, '%')}, P/E ${formatMetric(ipo.pe_ratio ?? ipo.pe, 'x')}, EV/PAN ${formatCurrencyMetric(ipo.ev_per_pan)}`;
}

function renderTrace(ipo: IpoEntry, effort: ReasoningEffort, context: LocalAskContext): string {
  const brain = analyzeIpoBrain(ipo, {
    reasoningEffort: effort,
    snapshotUpdatedIst: context.snapshotUpdatedIst,
    snapshotStatus: context.snapshotStatus,
    nowMs: context.nowMs
  });
  return brain.trace.map((step) => `${step.title}: ${step.detail}`).join(' | ');
}

function hasMetric(ipo: IpoEntry, field: string): boolean {
  switch (field) {
    case 'sub_qib': return finiteMetric(ipo.sub_qib) !== null;
    case 'sub_nii': return finiteMetric(ipo.sub_nii) !== null;
    case 'sub_retail': return finiteMetric(ipo.sub_retail) !== null;
    case 'gmp_pct': return finiteMetric(ipo.gmp_pct) !== null;
    case 'fresh_pct': return finiteMetric(ipo.fresh_pct) !== null;
    case 'ofs_pct': return finiteMetric(ipo.ofs_pct) !== null;
    case 'pe_ratio': return finiteMetric(ipo.pe_ratio ?? ipo.pe) !== null;
    case 'ev_per_pan': return finiteMetric(ipo.ev_per_pan) !== null;
    default: return false;
  }
}

/** Resolve a question locally and label the evidence used or missing instead of guessing. */
export function answerLocally(question: string, ipos: IpoEntry[], context: LocalAskContext = {}): LocalAskReply {
  const q = question.trim().toLowerCase();
  const tokens = tokenize(q);
  const namedIpos = findNamedIpos(q, ipos);
  const classified = classifyIntent(q, namedIpos.length > 0);
  const intent = classified.intent;
  const effort = context.reasoningEffort || classified.effort;
  const active = ipos.filter((ipo) => ['open', 'closing_today'].includes(ipo.lifecycle_stage || ''));
  const pool = active.length > 0 ? active : ipos;
  const diary = loadDiary();
  const readiness = computeReadinessSummary(diary);
  const profileCitation = 'Source: local Diary / Readiness Profile';

  if (intent === 'profile') {
    const answer = `Your local experience level is ${readiness.experienceLevel} (${readiness.score}/100 readiness); ${readiness.diaryCount} diary entries are stored on this device. This profile stays in localStorage. ${profileCitation}.`;
    return {
      answer: withDisclaimer(answer),
      source: 'Source: Local Profile',
      followUps: ['Explain QIB', 'How do I compare IPO demand?', 'Summarize active risks'],
      intent,
      reasoningEffort: effort,
      fieldsUsed: ['local readiness profile', 'local Diary'],
      fieldsMissing: []
    };
  }

  if (intent === 'glossary') {
    let bestTerm = LEARN_ITEMS[0];
    let bestScore = 0;
    for (const item of LEARN_ITEMS) {
      const haystack = `${item.id} ${item.title} ${(item.aliases || []).join(' ')} ${item.category} ${item.simpleMeaning} ${item.example}`.toLowerCase();
      let score = q.includes(item.id.replace('-', ' ')) ? 8 : 0;
      for (const alias of item.aliases || []) if (q.includes(alias.toLowerCase())) score += 6;
      for (const token of tokens) if (haystack.includes(token)) score += 1;
      if (score > bestScore) {
        bestScore = score;
        bestTerm = item;
      }
    }
    if (bestScore >= 2 && bestTerm) {
      return {
        answer: withDisclaimer(`${bestTerm.title}: ${bestTerm.simpleMeaning} Strong sign: ${bestTerm.good}. Example: ${bestTerm.example} Source: Learn Hub · ${bestTerm.id}.`),
        source: 'Source: Learn Hub',
        followUps: ['Compare QIB vs GMP', 'Explain OFS vs Fresh Issue', 'What is anchor lock-in?'],
        intent,
        reasoningEffort: effort,
        fieldsUsed: [`Learn Hub:${bestTerm.id}`],
        fieldsMissing: []
      };
    }
  }

  if (intent === 'comparison' && namedIpos.length >= 2) {
    const compared = namedIpos.slice(0, 3).map((ipo) => ({
      ipo,
      brain: analyzeIpoBrain(ipo, { reasoningEffort: effort, snapshotUpdatedIst: context.snapshotUpdatedIst, snapshotStatus: context.snapshotStatus, nowMs: context.nowMs })
    }));
    const rows = compared.map(({ ipo, brain }) =>
      `${ipo.name}: ${metricLine(ipo)}; evidence score ${brain.score}/100 (${brain.stance}, ${brain.confidencePct}% evidence confidence)`
    );
    const fields = ['sub_qib', 'sub_nii', 'sub_retail', 'gmp_pct', 'fresh_pct', 'ofs_pct', 'pe_ratio', 'ev_per_pan'];
    const missing = fields.flatMap((field) =>
      namedIpos.filter((ipo) => !hasMetric(ipo, field)).map((ipo) => `${ipo.name}.${field}`)
    );
    const trace = effort === 'deep'
      ? ` Deep counter-checks: ${compared.map(({ ipo }) => `${ipo.name}: ${renderTrace(ipo, effort, context)}`).join(' || ')}`
      : '';
    return {
      answer: withDisclaimer(`${rows.join(' | ')}. Compare only fields present in this snapshot; Unavailable values are not inferred.${trace} ${feedCitation(fields, context)}`),
      source: 'Source: Live Feed',
      followUps: ['Summarize active risks', 'Explain Fresh vs OFS', 'What is my readiness level?'],
      intent,
      reasoningEffort: effort,
      fieldsUsed: fields.filter((field) => namedIpos.some((ipo) => hasMetric(ipo, field))),
      fieldsMissing: missing
    };
  }

  if (/\b(ev|ev\/pan|enterprise value)\b/.test(q)) {
    const ranked = [...pool]
      .filter((ipo) => finiteMetric(ipo.ev_per_pan) !== null)
      .sort((a, b) => (finiteMetric(b.ev_per_pan) ?? 0) - (finiteMetric(a.ev_per_pan) ?? 0));
    const top = ranked[0];
    if (!top) {
      return {
        answer: withDisclaimer(`EV/PAN is Unavailable in the current snapshot. ${feedCitation(['ev_per_pan'], context)}`),
        source: 'Source: Live Feed',
        followUps: ['Summarize active risks', 'Explain EV/PAN', 'Compare QIB vs GMP'],
        intent,
        reasoningEffort: effort,
        fieldsUsed: [],
        fieldsMissing: ['ev_per_pan']
      };
    }
    const brain = analyzeIpoBrain(top, { reasoningEffort: effort, snapshotUpdatedIst: context.snapshotUpdatedIst, snapshotStatus: context.snapshotStatus, nowMs: context.nowMs });
    const fields = ['ev_per_pan', 'sub_qib', 'sub_nii', 'sub_retail', 'gmp_pct'];
    return {
      answer: withDisclaimer(`Highest reported EV/PAN in the current feed: ${top.name} — ${formatCurrencyMetric(top.ev_per_pan)}. Evidence score ${brain.score}/100 (${brain.confidencePct}% evidence confidence; uncertainty ${brain.uncertaintyBand.low}–${brain.uncertaintyBand.high}/100; ${brain.stance}). ${feedCitation(fields, context)}`),
      source: 'Source: Live Feed',
      followUps: [`Tell me about ${top.name}`, 'Summarize active risks', 'Compare QIB vs GMP'],
      intent,
      reasoningEffort: effort,
      fieldsUsed: fields.filter((field) => brain.fieldsUsed.includes(field)),
      fieldsMissing: fields.filter((field) => brain.fieldsMissing.includes(field))
    };
  }

  if (/\b(best|top|strongest)\b/.test(q)) {
    const ranked = pool
      .map((ipo) => ({
        ipo,
        brain: analyzeIpoBrain(ipo, { reasoningEffort: effort, snapshotUpdatedIst: context.snapshotUpdatedIst, snapshotStatus: context.snapshotStatus, nowMs: context.nowMs })
      }))
      .filter(({ brain }) => brain.confidencePct > 0)
      .sort((a, b) => b.brain.score - a.brain.score)
      .slice(0, 3);
    if (!ranked.length) {
      return {
        answer: withDisclaimer(`There is not enough current evidence to rank IPO setups. ${feedCitation(['sub_qib', 'gmp_pct', 'fresh_pct', 'ofs_pct', 'pe_ratio'], context)}`),
        source: 'Source: Live Feed',
        followUps: ['Which IPO has the highest EV/PAN?', 'Summarize active risks', 'Explain QIB vs GMP'],
        intent,
        reasoningEffort: effort,
        fieldsUsed: [],
        fieldsMissing: ['sub_qib', 'gmp_pct', 'fresh_pct', 'ofs_pct', 'pe_ratio']
      };
    }
    const summaries = ranked.map(({ ipo, brain }) =>
      `${ipo.name}: evidence score ${brain.score}/100, ${brain.stance}, ${brain.confidencePct}% evidence confidence`
    );
    const trace = effort === 'deep'
      ? ` Deep counter-checks: ${ranked.map(({ ipo }) => `${ipo.name}: ${renderTrace(ipo, effort, context)}`).join(' || ')}`
      : '';
    const used = [...new Set(ranked.flatMap(({ brain }) => brain.fieldsUsed))];
    const missing = [...new Set(ranked.flatMap(({ brain }) => brain.fieldsMissing))];
    return {
      answer: withDisclaimer(`Highest evidence scores in the current snapshot (not a recommendation or return forecast): ${summaries.join(' | ')}.${trace} ${feedCitation(used, context)}`),
      source: 'Source: Live Feed',
      followUps: ['Compare QIB vs GMP', 'Summarize active risks', 'Which IPO has the highest EV/PAN?'],
      intent,
      reasoningEffort: effort,
      fieldsUsed: used,
      fieldsMissing: missing
    };
  }

  if (/\b(risk|trap|hype|danger|red flag)\b/.test(q)) {
    const assessed = pool.map((ipo) => ({
      ipo,
      brain: analyzeIpoBrain(ipo, { reasoningEffort: effort, snapshotUpdatedIst: context.snapshotUpdatedIst, snapshotStatus: context.snapshotStatus, nowMs: context.nowMs })
    }));
    const freshnessBlocked = assessed.some(({ brain }) => brain.freshness !== 'fresh');
    const flagged = assessed.filter(({ brain }) => brain.anomalies.some((anomaly) => anomaly.tone === 'red' || anomaly.tone === 'amber'));
    if (flagged.length) {
      const summary = flagged.slice(0, 3).map(({ ipo, brain }) => {
        const concern = brain.anomalies.find((anomaly) => anomaly.tone === 'red' || anomaly.tone === 'amber');
        return `${ipo.name} (${concern?.label || 'caution signal'})`;
      }).join('; ');
      return {
        answer: withDisclaimer(`Caution signals in the current snapshot: ${summary}.${freshnessBlocked ? ' Feed freshness is insufficient; do not treat this scan as current.' : ''} ${feedCitation(['sub_qib', 'sub_nii', 'sub_retail', 'gmp_pct', 'fresh_pct', 'ofs_pct', 'pe_ratio'], context)}`),
        source: 'Source: DRHP X-Ray',
        followUps: ['Compare QIB vs GMP', 'Explain what 100% OFS means', 'What is my readiness level?'],
        intent,
        reasoningEffort: effort,
        fieldsUsed: [...new Set(flagged.flatMap(({ brain }) => brain.fieldsUsed))],
        fieldsMissing: [...new Set(flagged.flatMap(({ brain }) => brain.fieldsMissing))]
      };
    }
    const assessable = pool.some((ipo) => [ipo.sub_qib, ipo.gmp_pct, ipo.fresh_pct, ipo.ofs_pct, ipo.pe_ratio ?? ipo.pe].some((value) => finiteMetric(value) !== null));
    return {
      answer: withDisclaimer(assessable
        ? `${freshnessBlocked ? 'Feed freshness is insufficient to clear this scan. ' : ''}No configured caution pattern was found in available fields; this does not establish safety. ${feedCitation(['sub_qib', 'gmp_pct', 'fresh_pct', 'ofs_pct', 'pe_ratio'], context)}`
        : `Risk signals are Unavailable because the current snapshot has no assessable metrics. ${feedCitation(['sub_qib', 'gmp_pct', 'fresh_pct', 'ofs_pct', 'pe_ratio'], context)}`),
      source: 'Source: Live Feed',
      followUps: ['What makes fundamentals strong?', 'Explain QIB', 'Compare QIB vs GMP'],
      intent,
      reasoningEffort: effort,
      fieldsUsed: [],
      fieldsMissing: ['sub_qib', 'gmp_pct', 'fresh_pct', 'ofs_pct', 'pe_ratio']
    };
  }

  if (q.includes('qib') && q.includes('gmp') && pool.length > 0) {
    const rows = pool.slice(0, 3).map((ipo) =>
      `${ipo.name}: QIB ${formatMetric(ipo.sub_qib, 'x')} vs GMP ${formatMetric(ipo.gmp_pct, '%')}`
    );
    const missing = pool.slice(0, 3).flatMap((ipo) => [
      ...(finiteMetric(ipo.sub_qib) === null ? ['sub_qib'] : []),
      ...(finiteMetric(ipo.gmp_pct) === null ? ['gmp_pct'] : [])
    ]);
    return {
      answer: withDisclaimer(`${rows.join(' | ')}. QIB is reported public-bucket demand; an explicit ex-anchor field is Unavailable. ${feedCitation(['sub_qib', 'gmp_pct'], context)}`),
      source: 'Source: Live Feed',
      followUps: ['Summarize active risks', 'Explain Anchor lock-in', 'Explain allotment odds'],
      intent,
      reasoningEffort: effort,
      fieldsUsed: ['sub_qib', 'gmp_pct'].filter((field) => !missing.includes(field)),
      fieldsMissing: [...new Set(missing)]
    };
  }

  if (namedIpos.length) {
    const ipo = namedIpos[0];
    const brain = analyzeIpoBrain(ipo, { reasoningEffort: effort, snapshotUpdatedIst: context.snapshotUpdatedIst, snapshotStatus: context.snapshotStatus, nowMs: context.nowMs });
    const requestedFields = [
      ...(q.includes('qib') ? ['sub_qib'] : []),
      ...(q.includes('nii') ? ['sub_nii'] : []),
      ...(q.includes('retail') ? ['sub_retail'] : []),
      ...(q.includes('gmp') ? ['gmp_pct'] : []),
      ...(q.includes('fresh') ? ['fresh_pct'] : []),
      ...(q.includes('ofs') ? ['ofs_pct'] : []),
      ...(q.includes('p/e') || q.includes('valuation') ? ['pe_ratio'] : []),
      ...(/\b(ev|ev\/pan|enterprise value)\b/.test(q) ? ['ev_per_pan'] : [])
    ];
    const resultFields = requestedFields.length ? requestedFields : ['sub_qib', 'sub_nii', 'sub_retail', 'gmp_pct', 'fresh_pct', 'ofs_pct', 'pe_ratio', 'ev_per_pan'];
    const missingFields = resultFields.filter((field) => !brain.fieldsUsed.includes(field));
    const profileLens = readiness.experienceLevel === 'Beginner'
      ? 'Plain-language lens: QIB is public institutional demand; GMP is unofficial and not a guaranteed return.'
      : readiness.experienceLevel === 'Intermediate'
        ? 'Review the issue mix, reported valuation, and feed freshness together.'
        : 'Separate public QIB from unavailable ex-anchor adjustment and peer-valuation evidence.';
    const analysis = intent === 'strategy'
      ? `Evidence score ${brain.score}/100 (${brain.confidencePct}% evidence confidence; uncertainty ${brain.uncertaintyBand.low}–${brain.uncertaintyBand.high}/100). ${brain.stance}${brain.strongVerdictBlocked ? ' Strong conclusion blocked: feed freshness or evidence coverage is insufficient.' : ''}. ${profileLens}${effort === 'deep' ? ` Deliberation: ${renderTrace(ipo, effort, context)}` : ''}`
      : '';
    return {
      answer: withDisclaimer(`${ipo.name} (${ipo.lifecycle_stage || 'stage Unavailable'}): ${metricLine(ipo)}. ${analysis} Missing: ${missingFields.length ? missingFields.join(', ') : 'none in requested fields'}. ${feedCitation(resultFields, context)}${intent === 'strategy' ? ` Complexity context: ${readiness.experienceLevel} (local profile only; ${profileCitation}).` : ''}`),
      source: 'Source: DRHP X-Ray',
      followUps: ['Compare QIB vs GMP', 'Explain Fresh vs OFS', 'What is my readiness level?'],
      intent,
      reasoningEffort: effort,
      fieldsUsed: resultFields.filter((field) => brain.fieldsUsed.includes(field)),
      fieldsMissing: missingFields
    };
  }

  let bestTerm = LEARN_ITEMS[0];
  let bestScore = 0;
  for (const item of LEARN_ITEMS) {
    const haystack = `${item.id} ${item.title} ${(item.aliases || []).join(' ')} ${item.category} ${item.simpleMeaning} ${item.example}`.toLowerCase();
    let score = q.includes(item.id.replace('-', ' ')) ? 8 : 0;
    for (const alias of item.aliases || []) if (q.includes(alias.toLowerCase())) score += 6;
    for (const token of tokens) if (haystack.includes(token)) score += 1;
    if (score > bestScore) {
      bestScore = score;
      bestTerm = item;
    }
  }
  if (bestScore >= 2 && bestTerm) {
    return {
      answer: withDisclaimer(`${bestTerm.title}: ${bestTerm.simpleMeaning} Source: Learn Hub · ${bestTerm.id}.`),
      source: 'Source: Learn Hub',
      followUps: ['Summarize active risks', 'Which IPO has the highest EV/PAN?', 'What is my readiness level?'],
      intent: 'glossary',
      reasoningEffort: 'fast',
      fieldsUsed: [`Learn Hub:${bestTerm.id}`],
      fieldsMissing: []
    };
  }

  return {
    answer: withDisclaimer('Not available in the current snapshot. Ask for an IPO by name, a live metric, an IPO comparison, a risk scan, a readiness summary, or an IPO term.'),
    source: 'Source: Live Feed',
    followUps: ['Which IPO has the highest EV/PAN?', 'Summarize active risks', 'Explain OFS vs Fresh Issue'],
    intent: 'unknown',
    reasoningEffort: 'fast',
    fieldsUsed: [],
    fieldsMissing: ['requested evidence']
  };
}
