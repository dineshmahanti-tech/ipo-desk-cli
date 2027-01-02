<script lang="ts">
  /** Show a selected IPO's detailed metrics, official links, simulations, and educational context. */
  import { Calendar, Copy, Download, ExternalLink, Volume2, VolumeX, X } from 'lucide-svelte';
  import { downloadPngCard, isEveningAllotmentIst, parseNum } from '../api';
  import { DP_CHARGES_RS, STCG_TAX_RATE } from '../config';
  import { downloadIpoIcs } from '../ics';
  import type { IpoEntry } from '../types';
  import { REGISTRARS } from '../types';
  import { finiteMetric, formatCurrencyMetric, formatMetric } from '../ipoMetrics';
  import { computeListingMomentum, type ListingMomentumMatrix } from '../../utils/listingMomentum';
  import { computePeerValuation } from '../../utils/peerValuation';
  import { canSpeak, speakText, stopSpeaking } from '../../utils/speech';

  let {
    ipo,
    updatedIst,
    onClose
  }: {
    ipo: IpoEntry | null;
    updatedIst: string;
    onClose: () => void;
  } = $props();

  let simPct = $state(0);
  let lang = $state<'en' | 'te' | 'hi'>('en');
  let copied5 = $state(false);
  let askEdgeState = $state<'idle' | 'copied'>('idle');
  let showDeepSubtrees = $state(false);
  let tpinReady = $state(false);
  let marketRegime = $state<'Strong' | 'Mixed' | 'Weak'>('Mixed');
  let speakingBrief = $state(false);
  const eveningHighlight = $derived(
    isEveningAllotmentIst() && (ipo?.lifecycle_stage === 'allotment_pending' || ipo?.lifecycle_stage === 'allotment_out')
  );
  const cognitiveMemo = $derived(ipo?.cognitive_analysis ?? null);

  function isRegistrarMatch(label: string): boolean {
    if (!eveningHighlight || !ipo) return false;
    return String(ipo.registrar || '').toLowerCase().includes(label.toLowerCase().split(' ')[0]);
  }

  function askEdgeBrain() {
    if (!ipo) return;
    const payload = JSON.stringify(
      {
        ipo: {
          name: ipo.name,
          is_sme: ipo.is_sme,
          sub_qib: ipo.sub_qib,
          gmp_pct: ipo.gmp_pct,
          fresh_pct: ipo.fresh_pct,
          ofs_pct: ipo.ofs_pct,
          max_day1_move: ipo.max_day1_move
        }
      },
      null,
      2
    );
    navigator.clipboard?.writeText(payload).then(() => {
      askEdgeState = 'copied';
      setTimeout(() => (askEdgeState = 'idle'), 2000);
    });
  }

  function copyFiveLine() {
    if (!ipo) return;
    const text = [
      `${ipo.name} (${ipo.is_sme ? 'SME' : 'Mainboard'})`,
      `Verdict: ${ipo.verdict} (${ipo.score_out_of_5 || ''})`,
      `Lot: ${ipo.lot_cost || 'Unavailable'} | GMP: ${ipo.gmp_text || 'Unavailable'} | Sub: ${ipo.sub_total || 'Unavailable'}`,
      `Odds: ${ipo.retail_odds_label || 'Unavailable'} | EV/PAN: ${formatCurrencyMetric(ipo.ev_per_pan)}`,
      `Allot: ${ipo.allotment_date || 'TBD'} | List: ${ipo.listing_date || 'TBD'}`
    ].join('\n');
    navigator.clipboard?.writeText(text).then(() => {
      copied5 = true;
      setTimeout(() => (copied5 = false), 1800);
    });
  }

  $effect(() => {
    if (ipo) {
      simPct = Math.max(-20, Math.min(100, Math.round(finiteMetric(ipo.gmp_pct) ?? 0)));
      lang = 'en';
      showDeepSubtrees = false;
      const raf = requestAnimationFrame(() => {
        showDeepSubtrees = true;
      });
      return () => cancelAnimationFrame(raf);
    }
  });

  const lotCost = $derived(ipo ? finiteMetric(ipo.lot_cost_num) ?? finiteMetric(parseNum(ipo.lot_cost)) : null);
  const netAfterTax = $derived.by(() => {
    if (lotCost === null) return null;
    const gross = (lotCost * simPct) / 100;
    const beforeTax = gross - DP_CHARGES_RS;
    const tax = beforeTax > 0 ? beforeTax * STCG_TAX_RATE : 0;
    return Math.round(beforeTax - tax);
  });
  const breakEven = $derived.by(() => {
    if (!ipo) return 'N/A';
    const cp = parseNum(ipo.cutoff_price);
    const sh = Number(ipo.shares || 0);
    return cp > 0 && sh > 0 ? `₹${(cp + DP_CHARGES_RS / sh).toFixed(2)}` : 'N/A';
  });
  const localizedSummary = $derived.by(() => {
    if (!ipo) return '';
    if (lang === 'te') {
      return (
        ipo.summary_te ||
        `${ipo.name}: నిర్ణయం ${ipo.verdict} (${ipo.score_out_of_5 || 'Unavailable'}). GMP: ${ipo.gmp_text || 'Unavailable'} · మొత్తం సబ్‌స్క్రిప్షన్: ${ipo.sub_total || 'Unavailable'}.`
      );
    }
    if (lang === 'hi') {
      return (
        ipo.summary_hi ||
        `${ipo.name}: निर्णय ${ipo.verdict} (${ipo.score_out_of_5 || 'Unavailable'})। GMP: ${ipo.gmp_text || 'Unavailable'} · कुल सब्सक्रिप्शन: ${ipo.sub_total || 'Unavailable'}।`
      );
    }
    return ipo.summary_en || ipo.plain_reason || 'Review official RHP financials before applying.';
  });
  const freshValue = $derived(finiteMetric(ipo?.fresh_pct));
  const ofsValue = $derived(finiteMetric(ipo?.ofs_pct));
  const freshBarWidth = $derived(freshValue === null ? 0 : Math.min(100, Math.max(0, freshValue)));
  const ofsBarWidth = $derived(ofsValue === null ? 0 : Math.min(100, Math.max(0, ofsValue)));
  const momentum = $derived(ipo ? computeListingMomentum(ipo, marketRegime) : null);
  const peerCallouts = $derived(ipo ? computePeerValuation(ipo) : []);

  function toggleIpoBrief() {
    if (!ipo) return;
    if (speakingBrief) {
      stopSpeaking();
      speakingBrief = false;
      return;
    }
    const good = peerCallouts.filter((item) => item.label === 'Good').map((item) => item.title).join(', ') || 'No strong available valuation signal';
    const catchText = peerCallouts.filter((item) => item.label !== 'Good').map((item) => item.detail).join('. ');
    const verdict = momentum?.verdict || 'Unavailable';
    const script = `${ipo.name}. Good: ${good}. Catch: ${catchText || 'Data gaps need review'}. Verdict: ${verdict}. This is an educational rule-based scenario, not investment advice.`;
    speakingBrief = speakText(script, 'en-IN', () => { speakingBrief = false; });
  }

  function saveCard() {
    if (!ipo) return;
    const accent = ipo.badge_color === 'green' ? '#10b981' : ipo.badge_color === 'red' ? '#f43f5e' : '#f59e0b';
    downloadPngCard(
      ipo.name,
      ipo.is_sme ? 'SME' : 'MAINBOARD',
      ipo.verdict,
      ipo.score_out_of_5 || '',
      accent,
      [
        ['LOT COST', ipo.lot_cost || 'N/A'],
        ['GMP', ipo.gmp_text || 'N/A'],
        ['TOTAL SUB', ipo.sub_total || 'N/A'],
        ['QIB', formatMetric(ipo.sub_qib, 'x')],
        ['ODDS', ipo.retail_odds_label || 'N/A'],
        ['EV / PAN', formatCurrencyMetric(ipo.ev_per_pan)]
      ],
      updatedIst
    );
  }
</script>

{#if ipo}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div
    onclick={onClose}
    class="fixed inset-0 z-50 bg-slate-950/80 flex items-end sm:items-center justify-center sm:p-4"
  >
    <div
      onclick={(e) => e.stopPropagation()}
      class="sheet-rise glass-panel rounded-t-3xl sm:rounded-3xl max-w-2xl w-full max-h-[90vh] overflow-y-auto p-5 sm:p-6 shadow-2xl relative space-y-4"
    >
      <div class="w-10 h-1 rounded-full bg-slate-400/40 mx-auto sm:hidden"></div>
      <button
        type="button"
        onclick={onClose}
        class="absolute top-4 right-4 w-8 h-8 rounded-full bg-slate-200/80 dark:bg-white/10 flex items-center justify-center cursor-pointer"
      >
        <X class="w-4 h-4" />
      </button>

      <div>
        <div class="text-[10px] font-black uppercase tracking-wider text-emerald-400">
          {ipo.is_sme ? 'SME' : 'MAINBOARD'} · {ipo.issue_size || 'TBD'} · {ipo.max_day1_move || ''}
        </div>
        <h2 class="text-xl sm:text-2xl font-extrabold tracking-tight mt-0.5">{ipo.name}</h2>
        <p class="text-xs text-slate-500 mt-0.5">
          Price: {ipo.price_band || 'TBD'} · Lot: {ipo.lot_cost || 'Unavailable'} · Allotment: {ipo.allotment_date || 'TBD'} · Listing: {ipo.listing_date || 'TBD'}
        </p>
      </div>

      <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center bg-slate-100/70 dark:bg-black/30 rounded-2xl p-3 border border-slate-200/70 dark:border-white/[0.06] tabular-mono text-xs">
        <div><div class="text-[9px] text-slate-500 uppercase">Odds</div><strong>{ipo.retail_odds_label || 'N/A'}</strong></div>
        <div><div class="text-[9px] text-slate-500 uppercase">Net Gain</div><strong>{formatCurrencyMetric(ipo.net_gain_per_lot)}</strong></div>
        <div><div class="text-[9px] text-slate-500 uppercase">EV / PAN</div><strong class="text-emerald-400">{formatCurrencyMetric(ipo.ev_per_pan)}</strong></div>
        <div><div class="text-[9px] text-slate-500 uppercase">Break-Even</div><strong>{breakEven}</strong></div>
      </div>

      {#if lotCost !== null && lotCost > 0}
        <div class="bg-slate-100/70 dark:bg-white/[0.03] rounded-2xl p-4 border border-slate-200/70 dark:border-white/[0.07] space-y-2.5 text-xs">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="font-bold">What-If Listing Simulator <span class="text-[9px] text-slate-500">(illustrative scenarios)</span></span>
            <div class="flex gap-1 text-[10px]">
              <button type="button" onclick={() => (simPct = -5)} class="px-2 py-0.5 rounded bg-rose-500/15 text-rose-400 font-bold cursor-pointer">Bear -5%</button>
              <button type="button" onclick={() => (simPct = Math.round(finiteMetric(ipo?.gmp_pct) ?? 0))} class="px-2 py-0.5 rounded bg-amber-500/15 text-amber-400 font-bold cursor-pointer">GMP {formatMetric(ipo.gmp_pct, '%')}</button>
              <button type="button" onclick={() => (simPct = 40)} class="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-400 font-bold cursor-pointer">Bull +40%</button>
            </div>
          </div>
          <input type="range" min="-20" max="100" step="1" bind:value={simPct} class="w-full accent-emerald-500 cursor-pointer" />
          {#if finiteMetric(ipo.gmp_pct) === null}
            <p class="text-[10px] text-amber-700 dark:text-amber-300">GMP unavailable; the GMP preset starts at 0% as a user-editable scenario, not a live value.</p>
          {/if}
          <div class="flex justify-between tabular-mono text-[11px]">
            <span>Move: <strong>{simPct >= 0 ? '+' : ''}{simPct}%</strong></span>
            <span>After ₹{DP_CHARGES_RS} + {STCG_TAX_RATE * 100}% STCG: <strong class={netAfterTax !== null && netAfterTax >= 0 ? 'text-emerald-400' : 'text-rose-400'}>{netAfterTax === null ? 'Unavailable' : `${netAfterTax >= 0 ? '+' : ''}₹${netAfterTax.toLocaleString('en-IN')}`}</strong></span>
          </div>
        </div>
      {/if}

      <div class="bg-slate-100/70 dark:bg-white/[0.03] rounded-2xl p-3.5 border border-slate-200/70 dark:border-white/[0.07] text-xs space-y-1.5">
        <div class="flex items-center justify-between">
          <span class="text-[10px] font-bold uppercase text-slate-500">Quick Summary</span>
          <div class="flex gap-1 text-[10px]">
            <button type="button" onclick={() => (lang = 'en')} class="px-2 py-0.5 rounded font-bold cursor-pointer {lang === 'en' ? 'bg-emerald-500/20 text-emerald-400' : 'bg-white/10'}">EN</button>
            <button type="button" onclick={() => (lang = 'te')} class="px-2 py-0.5 rounded font-bold cursor-pointer {lang === 'te' ? 'bg-emerald-500/20 text-emerald-400' : 'bg-white/10'}">తెలుగు</button>
            <button type="button" onclick={() => (lang = 'hi')} class="px-2 py-0.5 rounded font-bold cursor-pointer {lang === 'hi' ? 'bg-emerald-500/20 text-emerald-400' : 'bg-white/10'}">हिन्दी</button>
          </div>
        </div>
        <p class="leading-relaxed">{localizedSummary}</p>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
        <section class="rounded-2xl p-3.5 bg-slate-100/70 dark:bg-black/30 border border-slate-200/70 dark:border-white/[0.06] space-y-2">
          <div class="flex items-center justify-between gap-2">
            <strong>RHP / Peer Valuation</strong>
            {#if canSpeak()}
              <button type="button" onclick={toggleIpoBrief} class="inline-flex items-center gap-1 px-2 py-1 rounded-lg border border-slate-300 dark:border-[#222222] font-bold cursor-pointer">
                {#if speakingBrief}<VolumeX class="w-3 h-3 text-rose-400" /> Stop{:else}<Volume2 class="w-3 h-3 text-emerald-400" /> 60s Brief{/if}
              </button>
            {/if}
          </div>
          {#each peerCallouts as callout}
            <div class="flex gap-2 rounded-xl p-2 border {callout.label === 'Good' ? 'border-emerald-500/25 bg-emerald-500/10' : callout.label === 'Catch' ? 'border-amber-500/25 bg-amber-500/10' : 'border-rose-500/25 bg-rose-500/10'}">
              <span class="font-black {callout.label === 'Good' ? 'text-emerald-700 dark:text-emerald-300' : callout.label === 'Catch' ? 'text-amber-700 dark:text-amber-300' : 'text-rose-700 dark:text-rose-300'}">{callout.label}</span>
              <div><strong>{callout.title}</strong><div class="text-slate-600 dark:text-slate-400">{callout.detail}</div></div>
            </div>
          {/each}
        </section>
        {#if momentum}
          <section class="rounded-2xl p-3.5 bg-slate-100/70 dark:bg-black/30 border border-slate-200/70 dark:border-white/[0.06] space-y-2">
            <div class="flex items-center justify-between gap-2">
              <strong>Listing-Day Momentum</strong>
              <select bind:value={marketRegime} aria-label="Market regime" class="px-2 py-1 rounded-lg bg-white dark:bg-[#121212] border border-slate-300 dark:border-[#222222] text-[10px]">
                <option>Strong</option>
                <option>Mixed</option>
                <option>Weak</option>
              </select>
            </div>
            <div class="font-black {momentum.verdict === 'Listing-Day Exit Lean' ? 'text-rose-700 dark:text-rose-300' : momentum.verdict === 'Hold / Accumulate Study' ? 'text-emerald-700 dark:text-emerald-300' : 'text-amber-700 dark:text-amber-300'}">
              {momentum.verdict} · {momentum.score} pts
            </div>
            {#each momentum.signals as signal}
              <div class="flex justify-between gap-2 text-[10px] border-t border-slate-200/70 dark:border-white/[0.06] pt-1">
                <span>{signal.label}</span><strong class="text-right">{signal.detail} · {signal.points >= 0 ? '+' : ''}{signal.points}</strong>
              </div>
            {/each}
            <p class="text-[9px] text-slate-500">{momentum.disclaimer}</p>
          </section>
        {/if}
      </div>

      <div class="bg-slate-100/70 dark:bg-black/30 rounded-2xl p-3.5 border border-slate-200/70 dark:border-white/[0.06] space-y-2 text-xs">
        <div class="flex justify-between font-bold tabular-mono">
          <span class="text-emerald-400">Fresh: {formatMetric(ipo.fresh_pct, '%')}</span>
          <span class="text-rose-400">OFS: {formatMetric(ipo.ofs_pct, '%')}</span>
        </div>
        <div class="h-2 rounded-full overflow-hidden flex bg-slate-300/30 dark:bg-white/10">
          <div class="bg-emerald-500 h-full" style="width:{freshBarWidth}%"></div>
          <div class="bg-rose-500 h-full" style="width:{ofsBarWidth}%"></div>
        </div>
        <div class="flex justify-between tabular-mono text-[11px] text-slate-600 dark:text-slate-400">
          <span>QIB: <strong class="text-slate-900 dark:text-slate-200">{formatMetric(ipo.sub_qib, 'x')}</strong></span>
          <span>NII: <strong class="text-slate-900 dark:text-slate-200">{formatMetric(ipo.sub_nii, 'x')}</strong></span>
          <span>Retail: <strong class="text-slate-900 dark:text-slate-200">{formatMetric(ipo.sub_retail, 'x')}</strong></span>
        </div>
      </div>

      {#if showDeepSubtrees && cognitiveMemo}
        <div class="bg-slate-100/70 dark:bg-indigo-500/[0.06] rounded-2xl p-3.5 border border-indigo-500/25 text-xs space-y-2.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="font-bold text-indigo-700 dark:text-indigo-300">AI Analyst Memo</div>
            <span class="px-2 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wide bg-indigo-500/15 text-indigo-800 dark:text-indigo-200 border border-indigo-400/30">
              {cognitiveMemo.decision_judge.conviction_pct}% · {cognitiveMemo.decision_judge.verdict.replace(/_/g, ' ')}
            </span>
          </div>
          <p class="leading-relaxed text-slate-800 dark:text-slate-200">{cognitiveMemo.decision_judge.reasoning_narrative}</p>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <div class="rounded-xl bg-emerald-500/[0.08] border border-emerald-500/20 p-2.5 space-y-1">
              <div class="text-[10px] font-black uppercase text-emerald-400">Bull Case</div>
              <ul class="list-disc pl-4 space-y-0.5 text-[11px]">
                {#each cognitiveMemo.bull_thesis as b}
                  <li>{b}</li>
                {/each}
              </ul>
            </div>
            <div class="rounded-xl bg-rose-500/[0.08] border border-rose-500/20 p-2.5 space-y-1">
              <div class="text-[10px] font-black uppercase text-rose-400">Bear Case</div>
              <ul class="list-disc pl-4 space-y-0.5 text-[11px]">
                {#each cognitiveMemo.bear_thesis as r}
                  <li>{r}</li>
                {/each}
              </ul>
            </div>
          </div>
          <div class="flex flex-wrap items-center gap-2 text-[11px]">
            <span class="px-2 py-1 rounded-lg bg-amber-500/15 text-amber-800 dark:text-amber-300 border border-amber-500/30">
              <strong>Flip Trigger:</strong> {cognitiveMemo.decision_judge.what_would_change_my_mind}
            </span>
          </div>
          <div class="flex flex-wrap items-center justify-between gap-2 text-[10px] text-slate-600 dark:text-slate-400">
            <span><strong>Learned:</strong> {cognitiveMemo.lessons_applied}</span>
            <button
              type="button"
              onclick={askEdgeBrain}
              class="px-2.5 py-1 rounded-lg bg-indigo-500/15 text-indigo-800 dark:text-indigo-200 border border-indigo-400/30 font-bold cursor-pointer"
            >
              {askEdgeState === 'copied' ? 'Copied /why Payload!' : 'Ask Edge Brain'}
            </button>
          </div>
        </div>
      {/if}

      {#if showDeepSubtrees && ipo.community_buzz}
        <div class="bg-slate-100/70 dark:bg-white/[0.03] rounded-2xl p-3.5 border border-slate-200/70 dark:border-white/[0.07] text-xs space-y-2">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="font-bold">Community &amp; Reviews</div>
            {#if ipo.community_buzz.consensus && ipo.community_buzz.consensus.total_mentions > 0}
              <span class="px-2 py-0.5 rounded-full text-[10px] font-black uppercase bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                {ipo.community_buzz.consensus.verdict} · {ipo.community_buzz.consensus.bullish_pct}% Bull / {ipo.community_buzz.consensus.bearish_pct}% Bear
              </span>
            {/if}
          </div>
          {#if ipo.community_buzz.consensus && ipo.community_buzz.consensus.total_mentions > 0}
            <div class="h-2 rounded-full overflow-hidden flex bg-slate-300/30 dark:bg-white/10">
              <div class="bg-emerald-500 h-full" style="width:{ipo.community_buzz.consensus.bullish_pct}%"></div>
              <div class="bg-amber-400 h-full" style="width:{ipo.community_buzz.consensus.neutral_pct}%"></div>
              <div class="bg-rose-500 h-full" style="width:{ipo.community_buzz.consensus.bearish_pct}%"></div>
            </div>
            <p class="text-[11px] text-slate-700 dark:text-slate-300">{ipo.community_buzz.consensus.summary}</p>
          {/if}
          {#if (ipo.community_buzz.bullish || []).length}
            <p><span class="text-emerald-400 font-bold">Bullish:</span> {ipo.community_buzz.bullish?.join(' · ')}</p>
          {/if}
          {#if (ipo.community_buzz.red_flags || []).length}
            <p><span class="text-rose-400 font-bold">Red Flags:</span> {ipo.community_buzz.red_flags?.join(' · ')}</p>
          {/if}
          {#if (ipo.community_buzz.sources || []).length}
            <div class="flex flex-wrap gap-1.5 pt-1">
              {#each ipo.community_buzz.sources || [] as src}
                <a
                  href={src.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  class="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-white/5 border border-white/10 hover:border-emerald-400 text-[10px] font-semibold"
                >
                  <span class="uppercase text-slate-400">{src.pillar || 'web'}</span>
                  <span class="truncate max-w-[160px]">{src.title}</span>
                  <ExternalLink class="w-2.5 h-2.5 shrink-0" />
                </a>
              {/each}
            </div>
          {/if}
          {#if !(ipo.community_buzz.bullish || []).length && !(ipo.community_buzz.red_flags || []).length && !(ipo.community_buzz.sources || []).length}
            <p class="text-slate-400">{ipo.community_buzz.summary || 'Brokerage reviews & Reddit chatter typically pick up 1–2 days before bidding opens.'}</p>
          {/if}
        </div>
      {/if}

      {#if ipo.lifecycle_stage === 'allotment_pending' || ipo.lifecycle_stage === 'allotment_out'}
        <div class="bg-slate-100/70 dark:bg-amber-500/[0.06] rounded-2xl p-3.5 border border-amber-500/25 text-xs space-y-2">
          <div class="flex items-center justify-between gap-2">
            <div class="font-bold text-amber-800 dark:text-amber-300">Allotment &amp; Listing-Day Exit Compass</div>
            {#if ipo.max_day1_move}
              <span class="px-2 py-0.5 rounded-full text-[10px] font-black bg-amber-500/20 text-amber-900 dark:text-amber-200 border border-amber-400/35">{ipo.max_day1_move}</span>
            {/if}
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-[11px] text-slate-800 dark:text-slate-200">
            <div>1. Allotment check: <strong>{ipo.allotment_date || 'TBD'}</strong></div>
            <div>2. Demat credit: <strong>1 trading day before {ipo.listing_date || 'listing'}</strong></div>
            <div>3. Watch <strong>9:45 AM pre-open</strong> vs. GMP ({ipo.gmp_text || 'N/A'})</div>
            <div>4. Review <strong>10:00 AM IST exit</strong> (book / trail)</div>
          </div>
          <label class="inline-flex items-center gap-2 text-[11px] text-emerald-700 dark:text-emerald-300 cursor-pointer pt-0.5">
            <input type="checkbox" bind:checked={tpinReady} class="accent-emerald-500" />
            <span>CDSL TPIN authorized before 9:00 AM IST</span>
          </label>
        </div>
      {/if}

      <div class="flex flex-wrap gap-2 pt-2 border-t border-slate-200/70 dark:border-white/[0.06] text-xs">
        <button type="button" onclick={() => downloadIpoIcs(ipo)} class="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-amber-500/15 text-amber-800 dark:text-amber-300 border border-amber-500/35 font-bold cursor-pointer">
          <Calendar class="w-3.5 h-3.5" /> Add to Calendar
        </button>
        <button type="button" onclick={copyFiveLine} class="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-teal-500/15 text-teal-800 dark:text-teal-300 border border-teal-500/35 font-bold cursor-pointer">
          <Copy class="w-3.5 h-3.5" /> {copied5 ? 'Copied!' : 'Copy 5-Line Summary'}
        </button>
        <button type="button" onclick={saveCard} class="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-violet-500/15 text-violet-800 dark:text-violet-300 border border-violet-500/35 font-bold cursor-pointer">
          <Download class="w-3.5 h-3.5" /> Save PNG Card
        </button>
        {#each REGISTRARS as r}
          <a href={r.url} target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-1 px-3 py-2 rounded-xl border font-bold {isRegistrarMatch(r.label) ? 'bg-amber-400 text-slate-950 border-amber-400' : 'bg-slate-100 dark:bg-white/5 border-slate-200 dark:border-white/10 hover:border-emerald-400'}">
            {r.label}{isRegistrarMatch(r.label) ? ' ★' : ''} <ExternalLink class="w-3 h-3" />
          </a>
        {/each}
      </div>
    </div>
  </div>
{/if}
