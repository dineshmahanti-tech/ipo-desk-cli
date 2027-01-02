/** Validate provider analysis and build a deterministic, evidence-bounded IPO debate. */
import ipoHeuristics from "../../../config/ipo_heuristics.json";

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
    conviction_pct: number | null;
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

/** Convert a runtime Date to the strict ISO-like Asia/Kolkata representation. */
function formatIstTimestamp(date: Date): string {
  // Why: Explicit Asia/Kolkata formatting keeps provenance independent of the Worker host timezone.
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23'
  }).formatToParts(date);
  const values = Object.fromEntries(parts.map(({ type, value }) => [type, value]));
  return `${values.year}-${values.month}-${values.day}T${values.hour}:${values.minute}:${values.second}+05:30`;
}

/** Return a schema-checked analysis or null when provider output is incomplete or invalid. */
export function validateCognitiveAnalysis(input: unknown): CognitiveAnalysis | null {
  if (!input || typeof input !== 'object') return null;
  const obj = input as Record<string, unknown>;
  const judge = obj.decision_judge as Record<string, unknown> | undefined;
  if (!judge || typeof judge !== 'object') return null;

  const verdict = String(judge.verdict || '') as CognitiveVerdict;
  const conviction = judge.conviction_pct === null ? null : Number(judge.conviction_pct);
  const provider = String(obj.provider_used || 'deterministic') as CognitiveProvider;

  if (!VALID_VERDICTS.has(verdict)) return null;
  if (conviction !== null && (!Number.isInteger(conviction) || conviction < 0 || conviction > 100)) return null;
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

/** Build a qualitative debate from available evidence and configured policy thresholds. */
export function buildDeterministicDebate(ipo: Record<string, unknown>, lessons = ''): CognitiveAnalysis {
  // Why: Invalid and absent metrics remain unavailable rather than becoming invented zero values.
  const numberOrNull = (value: unknown): number | null => {
    if (value === null || value === undefined || (typeof value === 'string' && value.trim() === '')) return null;
    const parsed = typeof value === 'number' ? value : Number(String(value).replace(/,/g, ''));
    return Number.isFinite(parsed) ? parsed : null;
  };
  const gmpPct = numberOrNull(ipo.gmp_pct);
  const qib = numberOrNull(ipo.sub_qib);
  const freshPct = numberOrNull(ipo.fresh_pct);
  const ofsPct = numberOrNull(ipo.ofs_pct);
  const isSme = Boolean(ipo.is_sme);
  const maxMove = String(ipo.max_day1_move || '');
  const policy = ipoHeuristics.cognitive_debate;

  const bull: string[] = [];
  if (freshPct !== null && freshPct >= policy.fresh_majority_pct) bull.push(`Healthy ${freshPct}% fresh issue capital supports growth.`);
  if (qib !== null && qib >= policy.qib_backing_x) bull.push(`Institutional QIB demand at ${qib.toFixed(1)}x signals conviction.`);
  if (gmpPct !== null && gmpPct >= policy.gmp_healthy_pct) bull.push(`Unofficial GMP indicates +${gmpPct.toFixed(1)}% listing buffer.`);
  if (!bull.length) bull.push('Insufficient live metrics to establish an upside case; review the RHP.');

  const bear: string[] = [];
  if (ofsPct !== null && ofsPct >= policy.ofs_majority_pct) bear.push(`High OFS (${ofsPct}%) means proceeds exit to existing owners.`);
  if (maxMove.includes('5%')) bear.push('±5% Day-1 circuit limits exit liquidity on weak opens.');
  if (isSme) bear.push('SME lot size & lower secondary-market depth increase gap risk.');
  if (gmpPct !== null && gmpPct <= policy.gmp_thin_margin_pct) bear.push('Flat/weak GMP leaves thin margin of safety after charges.');
  if (!bear.length) bear.push('Insufficient live metrics to establish a downside case; monitor source updates.');

  let verdict: CognitiveVerdict = 'WAIT_FOR_DATA';
  let conviction: number | null = null;
  if (qib !== null && gmpPct !== null && ofsPct !== null) conviction = policy.conviction_default_pct;
  if (qib !== null && gmpPct !== null && ofsPct !== null &&
      qib >= policy.qib_strong_x && gmpPct >= policy.gmp_strong_pct && ofsPct < policy.ofs_majority_pct) {
    verdict = 'STRONG_APPLY';
    conviction = policy.conviction_strong_pct;
  } else if (gmpPct !== null && qib !== null && gmpPct >= policy.gmp_speculative_pct && qib >= policy.qib_speculative_x) {
    verdict = 'SPECULATIVE_APPLY';
    conviction = policy.conviction_speculative_pct;
  } else if (gmpPct !== null && qib !== null && gmpPct <= policy.gmp_weak_pct && qib < policy.qib_weak_x) {
    verdict = 'SKIP';
    conviction = policy.conviction_skip_pct;
  }
  const missingEvidence = [
    qib === null ? 'QIB subscription unavailable' : '',
    gmpPct === null ? 'GMP unavailable' : '',
    freshPct === null || ofsPct === null ? 'Fresh/OFS split incomplete' : ''
  ].filter(Boolean);
  const displayed = (value: number | null) => value === null ? 'Unavailable' : String(value);

  return {
    bull_thesis: bull.slice(0, 3),
    bear_thesis: bear.slice(0, 3),
    decision_judge: {
      verdict,
      conviction_pct: conviction,
      reasoning_narrative: `Deterministic debate weighs QIB (${qib === null ? 'Unavailable' : `${qib.toFixed(1)}x`}), GMP (${gmpPct === null ? 'Unavailable' : `${gmpPct.toFixed(1)}%`}), and ${displayed(freshPct)}% fresh / ${displayed(ofsPct)}% OFS mix.`,
      what_would_change_my_mind:
        verdict === 'SKIP'
          ? `Strong Day-3 QIB surge above ${policy.qib_strong_x}x with sustained GMP expansion.`
          : 'Sharp GMP reversal or muted final-day institutional participation.',
      missing_evidence: missingEvidence
    },
    lessons_applied: lessons || 'Weighted QIB conviction alongside GMP margin of safety.',
    provider_used: 'deterministic',
    generated_at_ist: formatIstTimestamp(new Date())
  };
}
