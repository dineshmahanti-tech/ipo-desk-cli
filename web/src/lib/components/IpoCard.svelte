<script lang="ts">
  /** Render one IPO's evidence, decision state, and user-triggered share or learning actions. */
  import { ArrowRight, CalendarClock, CalendarPlus, ClipboardCopy, Share2, Sparkles, Star, Volume2, VolumeX, Zap } from 'lucide-svelte';
  import type { IpoEntry } from '../types';
  import { parseNum } from '../api';
  import { speechLocale, t, type LangCode } from '../i18n';
  import { shareOrDownloadReportCard } from '../../utils/reportCardCanvas';
  import { buildXray, getAnchorLockinBadge } from '../../utils/drhpBouncer';
  import { downloadSmartIcs } from '../../utils/icsExport';
  import { copyLlmContext } from '../../utils/llmContext';
  import { canSpeak, speakText, stopSpeaking } from '../../utils/speech';
  import { analyzeIpoBrain } from '../../intelligence/ipoBrain';
  import type { ReasoningEffort } from '../../intelligence/ipoBrain';
  import { finiteMetric } from '../ipoMetrics';
  import ipoHeuristics from '../ipoPolicy';

  let {
    ipo,
    lang = 'en',
    snapshotUpdatedIst = '',
    snapshotStatus = 'offline',
    snapshotNowMs = Date.now(),
    isClosed = false,
    isTracked = false,
    isCompared = false,
    onOpen,
    onToggleTrack,
    onToggleCompare,
    onQuickCheck,
    onOpenLearn
  }: {
    ipo: IpoEntry;
    lang?: LangCode;
    snapshotUpdatedIst?: string;
    snapshotStatus?: string;
    snapshotNowMs?: number;
    isClosed?: boolean;
    isTracked?: boolean;
    isCompared?: boolean;
    onOpen: (ipo: IpoEntry) => void;
    onToggleTrack: (name: string) => void;
    onToggleCompare: (name: string) => void;
    onQuickCheck?: (ipo: IpoEntry) => void;
    onOpenLearn?: (hash: string) => void;
  } = $props();

  let showXray = $state(false);
  let speaking = $state(false);
  let llmCopied = $state(false);
  let reasoningEffort = $state<ReasoningEffort>('balanced');
  const xray = $derived(buildXray(ipo));
  const brain = $derived(analyzeIpoBrain(ipo, { reasoningEffort, snapshotUpdatedIst, snapshotStatus, nowMs: snapshotNowMs }));
  const lockin = $derived(ipo.lifecycle_stage === 'listed' ? getAnchorLockinBadge(ipo.listing_date) : null);

  function toggleListen(e: MouseEvent) {
    e.stopPropagation();
    if (speaking) {
      stopSpeaking();
      speaking = false;
      return;
    }
    const text = `${ipo.name}. ${ipo.verdict}. Buyer signal: ${xray.buyerBadge}. Good: ${xray.good} Catch: ${xray.catchLine}`;
    speaking = speakText(text, speechLocale(lang), () => { speaking = false; });
  }

  async function onCopyLlm(e: MouseEvent) {
    e.stopPropagation();
    if (await copyLlmContext(ipo, { snapshotUpdatedIst, snapshotStatus, nowMs: snapshotNowMs })) {
      llmCopied = true;
      setTimeout(() => (llmCopied = false), 1800);
    }
  }

  const scoreMetric = $derived(finiteMetric(ipo.score_num) ?? finiteMetric(parseNum(ipo.score_out_of_5)));
  const scoreVal = $derived(scoreMetric === null ? null : Math.max(0, Math.min(5, scoreMetric)));
  const circum = 94.25;
  const offset = $derived((circum * (1 - (scoreVal ?? 0) / 5)).toFixed(1));
  const ringStroke = $derived(
    brain.freshness !== 'fresh'
      ? '#f59e0b'
      : ipo.badge_color === 'green' ? '#10b981' : ipo.badge_color === 'red' ? '#f43f5e' : '#f59e0b'
  );
  const badgeClass = $derived(
    brain.freshness !== 'fresh'
      ? 'bg-amber-500/15 text-amber-800 dark:text-amber-400 border-amber-500/35'
      : ipo.badge_color === 'green'
      ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400 border-emerald-500/30'
      : ipo.badge_color === 'red'
        ? 'bg-rose-500/15 text-rose-700 dark:text-rose-400 border-rose-500/30'
        : 'bg-amber-500/15 text-amber-800 dark:text-amber-400 border-amber-500/35'
  );
  const cleanSector = $derived.by(() => {
    const s = String(ipo.sector || '').trim();
    const sl = s.toLowerCase();
    return !s || sl === 'mainboard' || sl === 'sme' || sl === 'general' ? '' : s;
  });
  const lotCostValue = $derived(finiteMetric(ipo.lot_cost_num) ?? finiteMetric(parseNum(ipo.lot_cost)));
  const lotMissing = $derived(lotCostValue === null || lotCostValue <= 0 || String(ipo.lot_cost || '').toUpperCase() === 'TBD');
  const slotFit = $derived.by(() => {
    if (lotCostValue === null || lotCostValue <= 0) return null;
    const cost = lotCostValue;
    if (ipo.is_sme || cost > 30000) return { label: 'SME Heavy', cls: 'bg-purple-500/15 text-purple-800 dark:text-purple-300 border-purple-500/30' };
    return { label: '1-Lot Fit', cls: 'bg-emerald-500/15 text-emerald-800 dark:text-emerald-300 border-emerald-500/30' };
  });
  const divergencePill = $derived.by(() => {
    const gmp = finiteMetric(ipo.gmp_pct);
    const qib = finiteMetric(ipo.sub_qib);
    if (gmp !== null && qib !== null && gmp >= ipoHeuristics.quick_check.gmp_healthy_pct && qib < ipoHeuristics.xray.qib_weak_x) {
      return { label: 'Hype Risk', cls: 'bg-rose-500/15 text-rose-800 dark:text-rose-300 border-rose-500/30' };
    }
    if (qib !== null && gmp !== null && qib >= ipoHeuristics.xray.qib_strong_x && gmp >= ipoHeuristics.brain.gmp_backing_pct) {
      return { label: 'Smart Money', cls: 'bg-emerald-500/15 text-emerald-800 dark:text-emerald-300 border-emerald-500/30' };
    }
    return null;
  });

  const raceQibPct = $derived.by(() => {
    const rawQib = finiteMetric(ipo.sub_qib);
    const rawRetail = finiteMetric(ipo.sub_retail);
    if (rawQib === null || rawRetail === null) return null;
    const q = Math.max(0, rawQib);
    const r = Math.max(0, rawRetail);
    const tot = q + r;
    return tot > 0 ? Math.max(8, Math.min(92, Math.round((q / tot) * 100))) : null;
  });
  const qibValue = $derived(finiteMetric(ipo.sub_qib));
  const retailValue = $derived(finiteMetric(ipo.sub_retail));
  const evValue = $derived(finiteMetric(ipo.ev_per_pan));

  function shareSnapshot(e: MouseEvent) {
    e.stopPropagation();
    void shareOrDownloadReportCard(ipo);
  }
</script>

<!-- svelte-ignore a11y_click_events_have_key_events -->
<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
  onclick={() => onOpen(ipo)}
  class="glass-panel cv-auto rounded-2xl p-4 sm:p-5 flex flex-col justify-between cursor-pointer relative transition-transform duration-150 hover:-translate-y-0.5 hover:border-emerald-400/40 min-w-0"
>
      <button
    type="button"
    onclick={(e) => { e.stopPropagation(); onToggleTrack(ipo.name); }}
    class="absolute top-3.5 right-3.5 p-1 rounded-lg hover:bg-slate-200/70 dark:hover:bg-white/10 transition cursor-pointer"
    title="Track IPO"
  >
    <Star class="w-4 h-4 {isTracked ? 'fill-amber-400 text-amber-400' : 'text-slate-400'}" />
  </button>

  <div class="min-w-0">
    <div class="flex items-center gap-1.5 flex-wrap mb-2 pr-7">
      <span
        class="text-[10px] font-black uppercase px-2 py-0.5 rounded border {ipo.is_sme
          ? 'bg-purple-500/15 text-purple-700 dark:text-purple-300 border-purple-500/30'
          : 'bg-sky-500/15 text-sky-700 dark:text-sky-300 border-sky-500/30'}"
      >
        {ipo.is_sme ? 'SME' : 'Mainboard'}
      </span>
      {#if cleanSector}
        <span class="text-[10px] font-bold uppercase px-2 py-0.5 rounded bg-slate-200/70 dark:bg-white/[0.06] text-slate-600 dark:text-slate-300 truncate max-w-[140px]">
          {cleanSector}
        </span>
      {/if}
      {#if ipo.is_late_surge}
        <span class="inline-flex items-center gap-1 text-[10px] font-black uppercase px-2 py-0.5 rounded bg-amber-500/15 text-amber-800 dark:text-amber-300 border border-amber-500/35">
          <Zap class="w-3 h-3" /> Late Surge
        </span>
      {/if}
      {#if isClosed}
        <span class="text-[10px] font-black uppercase px-2 py-0.5 rounded bg-slate-200/80 dark:bg-slate-500/15 text-slate-700 dark:text-slate-300 border border-slate-300/80 dark:border-slate-500/25">Closed</span>
      {/if}
      {#if slotFit}
        <span class="text-[10px] font-bold px-2 py-0.5 rounded border {slotFit.cls}">{slotFit.label}</span>
      {/if}
      {#if divergencePill}
        <span class="text-[10px] font-black uppercase px-2 py-0.5 rounded border {divergencePill.cls}">{divergencePill.label}</span>
      {/if}
    </div>

    <div class="flex items-center justify-between gap-2 mb-3 min-w-0">
      <div class="min-w-0">
        <h3 class="text-[15px] font-extrabold tracking-tight truncate">{ipo.name}</h3>
        <span class="inline-block mt-1 px-2 py-0.5 rounded-full text-[10px] font-black uppercase border {badgeClass}">
          {brain.freshness === 'fresh' ? ipo.verdict : `Feed ${brain.freshness} · verify before relying`}
        </span>
      </div>

      <div class="relative w-11 h-11 shrink-0 flex items-center justify-center">
        <svg class="w-11 h-11 -rotate-90" viewBox="0 0 36 36">
          <circle cx="18" cy="18" r="15" fill="none" stroke="currentColor" class="text-slate-300/40 dark:text-white/10" stroke-width="3" />
          <circle
            cx="18"
            cy="18"
            r="15"
            fill="none"
            stroke={ringStroke}
            stroke-width="3"
            stroke-linecap="round"
            stroke-dasharray={circum}
            stroke-dashoffset={offset}
            class="transition-all duration-500"
          />
        </svg>
        <span class="absolute tabular-mono text-[10px] font-extrabold">{scoreVal === null ? '—' : scoreVal.toFixed(1)}</span>
      </div>
    </div>

    <div class="grid grid-cols-3 gap-1.5 bg-slate-100/80 dark:bg-black/30 rounded-xl p-2.5 mb-2.5 border border-slate-200/70 dark:border-white/[0.06] text-center">
      <div class="min-w-0">
        <div class="text-[9px] uppercase tracking-wider text-slate-600 dark:text-slate-300">Lot</div>
        <div class="tabular-mono text-xs font-bold truncate">{lotMissing ? 'N/A' : ipo.lot_cost}</div>
      </div>
      <div class="min-w-0">
        <div class="text-[9px] uppercase tracking-wider text-slate-600 dark:text-slate-300">GMP</div>
        <div class="tabular-mono text-xs font-bold text-emerald-700 dark:text-emerald-400 truncate">{ipo.gmp_text || 'N/A'}</div>
      </div>
      <div class="min-w-0">
        <div class="text-[9px] uppercase tracking-wider text-slate-600 dark:text-slate-300">Sub</div>
        <div class="tabular-mono text-xs font-bold truncate">{ipo.sub_total || 'Unavailable'}</div>
      </div>
    </div>

    <div class="flex items-center justify-between gap-2 text-[11px] text-slate-600 dark:text-slate-300 tabular-mono mb-2">
      <span class="truncate">{isClosed ? `Allot: ${ipo.allotment_date || 'TBD'}` : ipo.close_date || 'TBD'}</span>
      <span class="truncate">{ipo.retail_odds_label || 'Odds N/A'}</span>
      <span class="font-bold {evValue !== null && evValue > 0 ? 'text-emerald-600 dark:text-emerald-400' : ''}">EV {evValue === null ? 'Unavailable' : `₹${evValue.toLocaleString('en-IN')}`}</span>
    </div>

    {#if !isClosed}
      <div class="mb-2.5 space-y-1">
        <div class="flex justify-between text-[9px] font-bold tabular-mono text-slate-600 dark:text-slate-400">
          <span class="text-emerald-700 dark:text-emerald-400">QIB {qibValue === null ? 'Unavailable' : `${qibValue}x`}</span>
          <span>Smart-Money Race</span>
          <span class="text-amber-700 dark:text-amber-400">Retail {retailValue === null ? 'Unavailable' : `${retailValue}x`}</span>
        </div>
        {#if raceQibPct === null}
          <p class="text-[9px] text-slate-500">Subscription split unavailable.</p>
        {:else}
          <div class="h-1.5 rounded-full overflow-hidden flex bg-slate-200 dark:bg-white/10">
            <div class="bg-emerald-500 h-full transition-all duration-300" style="width:{raceQibPct}%"></div>
            <div class="bg-amber-400 h-full flex-1"></div>
          </div>
        {/if}
        {#if ipo.lifecycle_stage === 'closing_today'}
          <div class="text-[9px] text-amber-700 dark:text-amber-300 font-semibold">Day 3: Smart money typically enters after 2:00 PM IST.</div>
        {/if}
      </div>
    {/if}
      {#if lockin}
        <button
          type="button"
          onclick={(e) => { e.stopPropagation(); onOpenLearn?.('anchor-lockin'); }}
          class="inline-flex items-center gap-1 mb-2 px-2 py-0.5 rounded-lg text-[10px] font-bold border cursor-pointer {lockin.urgent
            ? 'bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/35'
            : 'bg-amber-500/15 text-amber-800 dark:text-amber-300 border-amber-500/35'}"
        >
          <CalendarClock class="w-3 h-3" /> {lockin.label}
        </button>
      {/if}

      {#if showXray}
        <div
          onclick={(e) => e.stopPropagation()}
          class="mb-2.5 p-2.5 rounded-xl bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222] text-[10px] space-y-1.5"
        >
          <div class="flex items-center justify-between gap-2">
            <span class="font-black uppercase tracking-wider text-slate-600 dark:text-slate-400">{t(lang, 'xray_title')}</span>
            <span class="px-1.5 py-0.5 rounded font-black border {xray.buyerTone === 'green'
              ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30'
              : xray.buyerTone === 'red'
                ? 'bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/30'
                : 'bg-amber-500/15 text-amber-800 dark:text-amber-300 border-amber-500/30'}">
              {xray.buyerBadge}
            </span>
          </div>
          <div><strong class="text-emerald-700 dark:text-emerald-400">{t(lang, 'xray_good')}:</strong> {xray.good}</div>
          <div><strong class="text-rose-700 dark:text-rose-400">{t(lang, 'xray_catch')}:</strong> {xray.catchLine}</div>
          <div class="pt-1 border-t border-slate-200 dark:border-[#222222] flex items-center justify-between gap-2 text-[9.5px]">
            <span class="font-bold text-slate-600 dark:text-slate-400">Own Brain: <strong class="tabular-mono text-slate-900 dark:text-slate-100">{brain.confidencePct > 0 ? `${brain.score}/100` : 'Unavailable'}</strong> ({brain.confidencePct}% evidence)</span>
            <span class="font-black {brain.tone === 'green' ? 'text-emerald-600 dark:text-emerald-400' : brain.tone === 'red' ? 'text-rose-600 dark:text-rose-400' : 'text-amber-700 dark:text-amber-400'}">{brain.stance}</span>
          </div>
          {#if brain.anomalies.length > 0}
            <div class="text-[9.5px] font-semibold text-amber-800 dark:text-amber-300">
              • {brain.anomalies[0].label}: {brain.anomalies[0].detail}
            </div>
          {/if}
          <details class="rounded-lg border border-slate-200 dark:border-[#222222] bg-white/70 dark:bg-black p-2">
            <summary class="cursor-pointer font-bold text-slate-700 dark:text-slate-200">
              Thinking Trace · {reasoningEffort} · score range {brain.uncertaintyBand.low}–{brain.uncertaintyBand.high}
            </summary>
            <div class="mt-2 space-y-2">
              <div class="flex flex-wrap gap-1" aria-label="Reasoning effort">
                {#each [['fast', 'Fast'], ['balanced', 'Balanced'], ['deep', 'Deep']] as [mode, label] (mode)}
                  <button
                    type="button"
                    onclick={(e) => { e.stopPropagation(); reasoningEffort = mode as ReasoningEffort; }}
                    aria-pressed={reasoningEffort === mode}
                    class="px-2 py-1 rounded-md border text-[9px] font-bold cursor-pointer {reasoningEffort === mode
                      ? 'bg-emerald-500 text-black border-emerald-500'
                      : 'bg-slate-100 dark:bg-[#121212] border-slate-200 dark:border-[#222222]'}"
                  >
                    {label}
                  </button>
                {/each}
              </div>
              {#each brain.trace as step (step.stage)}
                <div class="border-l-2 border-emerald-500/50 pl-2">
                  <strong>{step.title}:</strong> {step.detail}
                </div>
              {/each}
              <div><strong>Fields used:</strong> {brain.fieldsUsed.length ? brain.fieldsUsed.join(', ') : 'Unavailable'}</div>
              <div><strong>Unavailable:</strong> {brain.fieldsMissing.length ? brain.fieldsMissing.join(', ') : 'None reported'}</div>
              <div><strong>Feed:</strong> {snapshotUpdatedIst || 'timestamp Unavailable'} · {brain.freshness}</div>
              <p class="text-slate-600 dark:text-slate-400">Evidence confidence reflects field coverage and feed freshness; it is not a probability of IPO returns. Educational framework only — not SEBI investment advice.</p>
            </div>
          </details>
          <div class="flex items-center gap-1.5 pt-1">
            {#if canSpeak()}
              <button
                type="button"
                onclick={toggleListen}
                class="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg bg-white dark:bg-black border border-slate-300 dark:border-[#222222] font-bold cursor-pointer hover:border-emerald-400"
              >
                {#if speaking}<VolumeX class="w-3 h-3 text-rose-500" /> {t(lang, 'stop_audio')}{:else}<Volume2 class="w-3 h-3 text-emerald-500" /> {t(lang, 'listen')}{/if}
              </button>
            {/if}
            <button
              type="button"
              onclick={onCopyLlm}
              class="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg bg-white dark:bg-black border border-slate-300 dark:border-[#222222] font-bold cursor-pointer hover:border-sky-400"
            >
              <ClipboardCopy class="w-3 h-3 text-sky-500" /> {llmCopied ? t(lang, 'copied') : t(lang, 'copy_llm')}
            </button>
          </div>
        </div>
      {/if}
  </div>

  <div class="pt-2.5 border-t border-slate-200/70 dark:border-white/[0.06] flex items-center justify-between gap-1.5 text-xs flex-wrap">
    <div class="flex items-center gap-1.5">
      <button
        type="button"
        onclick={(e) => { e.stopPropagation(); showXray = !showXray; }}
        class="px-2 py-0.5 rounded-lg bg-slate-100 dark:bg-[#121212] border border-slate-300 dark:border-[#222222] text-[10px] font-bold cursor-pointer hover:border-emerald-400"
      >
        {showXray ? t(lang, 'xray_hide') : t(lang, 'xray_show')}
      </button>
      {#if onQuickCheck}
        <button
          type="button"
          onclick={(e) => { e.stopPropagation(); onQuickCheck(ipo); }}
          class="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg bg-emerald-500/15 text-emerald-800 dark:text-emerald-300 border border-emerald-500/30 text-[10px] font-bold cursor-pointer"
        >
          <Sparkles class="w-2.5 h-2.5" /> {t(lang, 'quick_check')}
        </button>
      {/if}
      <span class="hidden sm:inline-flex items-center gap-0.5 font-bold text-emerald-700 dark:text-emerald-400 text-[10px]">
        {lotMissing ? 'N/A' : 'Deep'}
        <ArrowRight class="w-3 h-3" />
      </span>
    </div>
    <div class="flex items-center gap-1.5">
      <button
        type="button"
        onclick={(e) => { e.stopPropagation(); downloadSmartIcs(ipo); }}
        aria-label={`Add ${ipo.name} reminder to calendar`}
        title="Add Reminder (.ics)"
        class="p-1.5 rounded-lg border bg-white/60 dark:bg-white/[0.04] border-slate-300 dark:border-white/10 hover:border-amber-400 transition cursor-pointer"
      >
        <CalendarPlus class="w-3 h-3" />
      </button>
      <button
        type="button"
        onclick={shareSnapshot}
        aria-label={`Share ${ipo.name} verdict snapshot`}
        title="Share Verdict PNG"
        class="p-1.5 rounded-lg border bg-white/60 dark:bg-white/[0.04] border-slate-300 dark:border-white/10 hover:border-emerald-400 transition cursor-pointer"
      >
        <Share2 class="w-3 h-3" />
      </button>
      <button
        type="button"
        onclick={(e) => { e.stopPropagation(); onToggleCompare(ipo.name); }}
        class="px-2.5 py-1 rounded-lg text-[10px] font-bold border transition cursor-pointer {isCompared
          ? 'bg-sky-500 text-white border-sky-500'
          : 'bg-white/60 dark:bg-white/[0.04] border-slate-300 dark:border-white/10 hover:border-sky-400'}"
      >
        {isCompared ? '✓ Added' : '+ Compare'}
      </button>
    </div>
  </div>
</div>
