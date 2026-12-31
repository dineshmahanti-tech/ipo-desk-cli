export type CognitiveVerdict =
  | 'STRONG_APPLY'
  | 'SPECULATIVE_APPLY'
  | 'WAIT_FOR_DATA'
  | 'SKIP';

export type CognitiveProvider =
  | 'gemini'
  | 'groq'
  | 'openrouter'
  | 'cloudflare_ai'
  | 'deterministic';

export interface CognitiveAnalysis {
  bull_thesis: string[];
  bear_thesis: string[];
  decision_judge: {
    verdict: CognitiveVerdict;
    conviction_pct: number;
    reasoning_narrative: string;
    what_would_change_my_mind: string;
    missing_evidence: string[];
  };
  lessons_applied: string;
  provider_used: CognitiveProvider;
  generated_at_ist: string;
}

const VALID_VERDICTS = new Set<CognitiveVerdict>([
  'STRONG_APPLY',
  'SPECULATIVE_APPLY',
  'WAIT_FOR_DATA',
  'SKIP'
]);

const VALID_PROVIDERS = new Set<CognitiveProvider>([
  'gemini',
  'groq',
  'openrouter',
  'cloudflare_ai',
  'deterministic'
]);

export function validateCognitiveAnalysis(input: unknown): CognitiveAnalysis | null {
  if (!input || typeof input !== 'object') return null;
  const obj = input as Record<string, unknown>;
  const judge = obj.decision_judge as Record<string, unknown> | undefined;
  if (!judge || typeof judge !== 'object') return null;

  const verdict = String(judge.verdict || '') as CognitiveVerdict;
  const conviction = Number(judge.conviction_pct);
  const provider = String(obj.provider_used || 'deterministic') as CognitiveProvider;

  if (!VALID_VERDICTS.has(verdict)) return null;
  if (!Number.isInteger(conviction) || conviction < 0 || conviction > 100) return null;
  if (!VALID_PROVIDERS.has(provider)) return null;
  if (!Array.isArray(obj.bull_thesis) || obj.bull_thesis.length === 0) return null;
  if (!Array.isArray(obj.bear_thesis) || obj.bear_thesis.length === 0) return null;

  return {
    bull_thesis: obj.bull_thesis.slice(0, 3).map(String),
    bear_thesis: obj.bear_thesis.slice(0, 3).map(String),
    decision_judge: {
      verdict,
      conviction_pct: conviction,
      reasoning_narrative: String(judge.reasoning_narrative || ''),
      what_would_change_my_mind: String(judge.what_would_change_my_mind || ''),
      missing_evidence: Array.isArray(judge.missing_evidence)
        ? judge.missing_evidence.map(String)
        : []
    },
    lessons_applied: String(obj.lessons_applied || ''),
    provider_used: provider,
    generated_at_ist: String(obj.generated_at_ist || '')
  };
}

export function buildDeterministicDebate(ipo: Record<string, unknown>, lessons = ''): CognitiveAnalysis {
  const gmpPct = Number(ipo.gmp_pct || 0);
  const qib = Number(ipo.sub_qib || 0);
  const freshPct = Number(ipo.fresh_pct || 0);
  const ofsPct = Number(ipo.ofs_pct || 0);
  const isSme = Boolean(ipo.is_sme);
  const maxMove = String(ipo.max_day1_move || '');

  const bull: string[] = [];
  if (freshPct >= 60) bull.push(`Healthy ${freshPct}% fresh issue capital supports growth.`);
  if (qib >= 5) bull.push(`Institutional QIB demand at ${qib.toFixed(1)}x signals conviction.`);
  if (gmpPct >= 15) bull.push(`Unofficial GMP indicates +${gmpPct.toFixed(1)}% listing buffer.`);
  if (!bull.length) bull.push('Review RHP fundamentals and peer valuation before closing.');

  const bear: string[] = [];
  if (ofsPct >= 60) bear.push(`High OFS (${ofsPct}%) means proceeds exit to existing owners.`);
  if (maxMove.includes('5%')) bear.push('±5% Day-1 circuit limits exit liquidity on weak opens.');
  if (isSme) bear.push('SME lot size & lower secondary-market depth increase gap risk.');
  if (gmpPct <= 2) bear.push('Flat/weak GMP leaves thin margin of safety after charges.');
  if (!bear.length) bear.push('Monitor Day-3 final-hour institutional bids for reversal risk.');

  let verdict: CognitiveVerdict = 'WAIT_FOR_DATA';
  let conviction = 55;
  if (qib >= 10 && gmpPct >= 20 && ofsPct < 60) {
    verdict = 'STRONG_APPLY';
    conviction = 82;
  } else if (gmpPct >= 10 && qib >= 2) {
    verdict = 'SPECULATIVE_APPLY';
    conviction = 66;
  } else if (gmpPct <= 0 && qib < 2) {
    verdict = 'SKIP';
    conviction = 74;
  }

  return {
    bull_thesis: bull.slice(0, 3),
    bear_thesis: bear.slice(0, 3),
    decision_judge: {
      verdict,
      conviction_pct: conviction,
      reasoning_narrative: `Deterministic debate weighs QIB (${qib.toFixed(1)}x), GMP (${gmpPct.toFixed(1)}%), and ${freshPct}% fresh / ${ofsPct}% OFS mix.`,
      what_would_change_my_mind:
        verdict === 'SKIP'
          ? 'Strong Day-3 QIB surge above 10x with sustained GMP expansion.'
          : 'Sharp GMP reversal or muted final-day institutional participation.',
      missing_evidence: qib <= 0 ? ['Final QIB demand not yet reported'] : []
    },
    lessons_applied: lessons || 'Weighted QIB conviction alongside GMP margin of safety.',
    provider_used: 'deterministic',
    generated_at_ist: new Date(Date.now() + 5.5 * 3600 * 1000).toISOString()
  };
}
