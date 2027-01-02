export interface ReviewItem {
  title: string;
  url: string;
  source: string;
  sentiment: 'Bullish' | 'Neutral' | 'Bearish' | string;
  pillar: 'brokerage' | 'youtube' | 'reddit' | string;
  score?: number;
}

export interface CommunityBuzz {
  bullish?: string[];
  red_flags?: string[];
  sources?: Array<{ title: string; url: string; pillar?: string }>;
  summary?: string;
  consensus?: {
    bullish_pct: number;
    neutral_pct: number;
    bearish_pct: number;
    verdict: string;
    summary: string;
    total_mentions: number;
  };
  brokerage_reviews?: ReviewItem[];
  youtube_reviews?: ReviewItem[];
  reddit_chatter?: ReviewItem[];
}

export type CognitiveVerdict = 'STRONG_APPLY' | 'SPECULATIVE_APPLY' | 'WAIT_FOR_DATA' | 'SKIP';
export type CognitiveProvider = 'gemini' | 'groq' | 'openrouter' | 'cloudflare_ai' | 'deterministic';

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

export interface IpoEntry {
  name: string;
  sector?: string;
  is_sme?: boolean;
  lifecycle_stage?: string;
  verdict: string;
  badge_color?: 'green' | 'amber' | 'red' | string;
  score_out_of_5?: string;
  score_num?: number;
  issue_size?: string;
  fresh_issue?: string;
  ofs?: string;
  pe_ratio?: number | string;
  pe?: number | string;
  price_band?: string;
  cutoff_price?: string;
  lot_cost?: string;
  lot_cost_num?: number;
  shares?: number;
  fresh_pct?: number;
  ofs_pct?: number;
  max_day1_move?: string;
  open_date?: string | null;
  close_date?: string;
  countdown_target?: string | null;
  allotment_date?: string;
  allotment_status?: string;
  allotment_url?: string | null;
  listing_date?: string;
  registrar?: string | null;
  sub_total?: string;
  sub_qib?: number;
  sub_nii?: number;
  sub_retail?: number;
  gmp_amount?: number;
  gmp_pct?: number;
  gmp_text?: string;
  gmp_profit?: string;
  gmp_warning?: string;
  retail_odds_prob?: number;
  retail_odds_label?: string;
  net_gain_per_lot?: number;
  ev_per_pan?: number;
  plain_reason?: string;
  summary_fingerprint?: string;
  summary_en?: string;
  summary_te?: string;
  summary_hi?: string;
  exit_guidance?: string;
  red_flags?: string[];
  breakdown?: Record<string, number>;
  confidence_reason?: string;
  smart_money_signal?: string;
  is_late_surge?: boolean;
  qib_velocity_per_hr?: number;
  ai_summary?: string | null;
  ai_bull_case?: string | null;
  ai_bear_case?: string | null;
  ai_judge_verdict?: string | null;
  ai_provider?: string | null;
  community_buzz?: CommunityBuzz;
  cognitive_analysis?: CognitiveAnalysis;
  category_strategy?: {
    retail_capital?: number;
    snii_capital?: number;
    bnii_capital?: number;
  };
  roe?: number | string;
  debt_to_equity?: number | string;
  pre_ipo_profit_jump_pct?: number | string;
}

export interface DashboardPayload {
  schema_version?: string;
  last_updated_ist: string;
  generated_at_ist?: string;
  status?: string;
  fetch_status?: string;
  market_mood?: string;
  market_mood_plain?: string;
  summary?: {
    open_count?: number;
    closing_today_count?: number;
    upcoming_count?: number;
    allotment_count?: number;
    top_ev_name?: string;
    track_record?: {
      total?: number;
      hit_rate_pct?: number;
      avg_apply_gain_pct?: number;
      avg_skip_gain_pct?: number;
    };
  };
  recent_listings?: Array<{
    name: string;
    date?: string;
    issue_price?: string;
    listing_price?: string;
    current_price?: string;
    actual_gain?: string;
    previous_verdict?: string;
    good?: boolean;
  }>;
  agent_meta?: {
    last_run_ist?: string;
    changed?: boolean;
    calls_used?: number;
    budget_cap?: number;
    tokens_saved_runs?: number;
    health_diagnosis?: string;
  };
  ipos: IpoEntry[];
}

export interface HistorySnapshot {
  timestamp_ist: string;
  ipos: Array<{
    name: string;
    qib: number;
    nii: number;
    retail: number;
    gmp_pct: number;
    score_num?: number;
    verdict?: string;
  }>;
}

export interface MetaPayload {
  last_run_ist?: string;
  fetch_status?: string;
  ai_status?: string;
  ai_provider?: string;
  model_used?: string;
  last_ai_attempt_ist?: string;
  last_ai_success_ist?: string;
  sources_health?: Record<string, { status: string; count: number }>;
  agent_meta?: DashboardPayload['agent_meta'];
}

export interface AnalyticsPayload {
  hit_rate_pct?: number | null;
  apply_hit_rate_pct?: number | null;
  skip_saved_count?: number;
  avg_gmp_error_pct?: number | null;
  avg_listing_gain_pct?: number | null;
  calibration_note?: string;
}

export interface TrackRecordEntry {
  name: string;
  list_date?: string;
  issue_price?: number | string;
  listing_price?: number | string;
  gmp_day3_pct?: number | null;
  actual_listing_pct?: number | null;
  current_gain_pct?: number | null;
  previous_verdict?: string;
  actual_gain_pct?: number;
  hit?: boolean;
  anchor_lockin_30d?: string;
  anchor_lockin_90d?: string;
}

export interface HealthPayload {
  updated_at_ist?: string;
  degraded_count?: number;
  sources?: Array<{
    source: string;
    status: string;
    count?: number;
    stale_source?: boolean;
    fallback_used?: boolean;
  }>;
}

export interface FeedFreshness {
  status: 'live' | 'cached' | 'offline';
  fetchedAt: number | null;
  source: string | null;
}

export interface DeskBundle {
  data: DashboardPayload;
  meta: MetaPayload | null;
  history: HistorySnapshot[];
  analytics: AnalyticsPayload | null;
  health: HealthPayload | null;
  trackRecord: TrackRecordEntry[];
  schemaWarn: string | null;
  swCache: string;
  freshness: FeedFreshness;
  feedFreshness: Record<string, FeedFreshness>;
}

export { REGISTRARS } from './config';
