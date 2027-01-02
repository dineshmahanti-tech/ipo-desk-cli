<script lang="ts">
  /** Present localized IPO lessons, accessible speech readout, and linked learning activities. */
  import { onMount } from 'svelte';
  import { ArrowLeft, ChevronDown, Search, Volume2, VolumeX } from 'lucide-svelte';
  import { LEARN_CATEGORIES, LEARN_ITEMS, type LearnCategory } from '../../data/ipoLearnData';
  import { speechLocale, t, type LangCode } from '../i18n';
  import { canSpeak, speakText, stopSpeaking } from '../../utils/speech';
  import { recordLearnTermViewed } from '../../intelligence/readinessProfile';
  import ipoHeuristics from '../ipoPolicy';
  import LearnVisuals from './LearnVisuals.svelte';
  import PreOpenSimulator from './PreOpenSimulator.svelte';
  import HistoricalReplay from './HistoricalReplay.svelte';
  import type { TrackRecordEntry } from '../types';

  let {
    lang = 'en',
    trackRecord = [],
    onExit,
    onOpenPlay
  }: {
    lang?: LangCode;
    trackRecord?: TrackRecordEntry[];
    onExit: () => void;
    onOpenPlay: () => void;
  } = $props();
  let speakingId = $state<string | null>(null);

  function toggleSpeak(id: string, title: string, meaning: string, example: string) {
    if (speakingId === id) {
      stopSpeaking();
      speakingId = null;
      return;
    }
    const ok = speakText(`${title}. ${meaning} Example: ${example}`, speechLocale(lang), () => {
      if (speakingId === id) speakingId = null;
    });
    speakingId = ok ? id : null;
  }

  let category = $state<LearnCategory>('All');
  let query = $state('');
  let openId = $state<string | null>('qib');

  const CHECKS = [
    { key: 'qib', label: `Strong QIB (${ipoHeuristics.quick_check.qib_strong}x+)` },
    { key: 'fresh', label: 'Fresh Issue Majority' },
    { key: 'pe', label: 'Fair P/E vs Peers' },
    { key: 'cash', label: 'Growing Profit / Cash Flow' },
    { key: 'debt', label: 'Low Debt' }
  ];
  let checked = $state<Record<string, boolean>>({ qib: true, fresh: true, pe: false, cash: true, debt: true });

  const score = $derived(CHECKS.filter((c) => checked[c.key]).length);
  const verdict = $derived(
    score >= 4
      ? { label: 'Strong IPO Profile', cls: 'text-emerald-700 dark:text-emerald-400', bar: 'bg-emerald-500' }
      : score >= 2
        ? { label: 'Mixed / Study DRHP', cls: 'text-amber-700 dark:text-amber-400', bar: 'bg-amber-500' }
        : { label: 'High Risk / Avoid', cls: 'text-rose-700 dark:text-rose-400', bar: 'bg-rose-500' }
  );

  const filtered = $derived(
    LEARN_ITEMS.filter((it) => category === 'All' || it.category === category).filter((it) => {
      const q = query.trim().toLowerCase();
      if (!q) return true;
      return (
        it.title.toLowerCase().includes(q) ||
        it.simpleMeaning.toLowerCase().includes(q) ||
        it.example.toLowerCase().includes(q) ||
        it.category.toLowerCase().includes(q)
      );
    })
  );

  onMount(() => {
    const prevTitle = document.title;
    document.title = 'IPO Learn Hub — Visual Guide to Indian IPOs | WeLoveIPO';
    const hash = window.location.hash.replace('#', '');
    if (hash) {
      const match = LEARN_ITEMS.find((i) => i.id === hash || (i.aliases || []).includes(hash));
      if (match) {
        openId = match.id;
        setTimeout(() => {
          document.getElementById(`learn-${match.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }, 120);
      }
    }
    return () => {
      document.title = prevTitle;
    };
  });
</script>

<div class="w-full max-w-4xl mx-auto px-1 sm:px-2 pb-24 lg:pb-10 space-y-5">
  <p class="rounded-xl border border-sky-500/25 bg-sky-500/10 px-3 py-2 text-[11px] font-semibold text-sky-800 dark:text-sky-200">
    Learning examples and visuals are illustrative, not live IPO data or investment advice.
  </p>
  <!-- Header bar -->
  <div class="flex flex-wrap items-center justify-between gap-2">
    <div>
      <button type="button" onclick={onExit} class="inline-flex items-center gap-1 text-xs font-bold text-slate-600 dark:text-slate-400 hover:text-emerald-500 cursor-pointer mb-1">
        <ArrowLeft class="w-3.5 h-3.5" /> Back to Live Desk
      </button>
      <h2 class="text-2xl sm:text-3xl font-black tracking-tight">IPO Learn Hub</h2>
      <p class="text-xs text-slate-600 dark:text-slate-400">Every essential Indian IPO term, explained with simple visuals.</p>
    </div>
    <button
      type="button"
      onclick={onOpenPlay}
      class="px-3.5 py-2 rounded-xl bg-emerald-500 text-slate-950 font-black text-xs cursor-pointer hover:bg-emerald-400 transition"
    >
      Practice in IPO Runner →
    </button>
  </div>

  <!-- 30-Second Interactive Good IPO Quick Check -->
  <section class="glass-panel rounded-2xl p-4 sm:p-5 space-y-3">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div>
        <div class="text-[10px] font-black uppercase tracking-wider text-emerald-700 dark:text-emerald-400">30-Second Interactive Check</div>
        <h3 class="text-sm sm:text-base font-extrabold">Good IPO Quick Check</h3>
      </div>
      <div class="text-right">
        <div class="text-xs sm:text-sm font-black {verdict.cls}">{verdict.label}</div>
        <div class="tabular-mono text-[10px] text-slate-600 dark:text-slate-400">{score} / 5 checks passed</div>
      </div>
    </div>

    <div class="h-2 rounded-full bg-slate-200 dark:bg-white/10 overflow-hidden">
      <div class="h-full rounded-full transition-all duration-300 {verdict.bar}" style="width:{(score / 5) * 100}%"></div>
    </div>

    <div class="flex flex-wrap gap-2 text-xs">
      {#each CHECKS as c (c.key)}
        <button
          type="button"
          onclick={() => (checked = { ...checked, [c.key]: !checked[c.key] })}
          class="px-3 py-1.5 rounded-xl font-bold border transition cursor-pointer {checked[c.key]
            ? 'bg-emerald-500/15 text-emerald-800 dark:text-emerald-300 border-emerald-500/40'
            : 'bg-slate-100 dark:bg-white/[0.04] text-slate-600 dark:text-slate-400 border-slate-200 dark:border-[#222222]'}"
        >
          {checked[c.key] ? '✓ ' : ''}{c.label}
        </button>
      {/each}
    </div>
    <p class="text-[10px] text-slate-600 dark:text-slate-400">For learning and awareness only — not SEBI investment advice.</p>
  </section>

  <PreOpenSimulator />

  <HistoricalReplay records={trackRecord} />

  <!-- Search + Category Filter Pills -->
  <div class="space-y-2.5">
    <div class="relative">
      <Search class="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
      <input
        bind:value={query}
        aria-label="Search IPO terms"
        placeholder="Search QIB, OFS, GMP, P/E, allotment..."
        class="w-full glass-panel rounded-xl pl-9 pr-3.5 py-2.5 text-xs outline-none focus:border-emerald-400/60"
      />
    </div>
    <div class="flex flex-wrap gap-1.5 text-[11px] font-bold">
      {#each LEARN_CATEGORIES as cat (cat)}
        <button
          type="button"
          onclick={() => (category = cat)}
          class="px-3 py-1.5 rounded-xl border transition cursor-pointer {category === cat
            ? 'bg-emerald-500 text-slate-950 border-emerald-500'
            : 'glass-panel hover:border-emerald-400/50'}"
        >
          {cat}
        </button>
      {/each}
    </div>
  </div>

  <!-- Visual Learning Cards -->
  <div class="space-y-3">
    {#each filtered as item (item.id)}
      <article id={`learn-${item.id}`} class="glass-panel rounded-2xl overflow-hidden">
        <button
          type="button"
          onclick={() => {
            const next = openId === item.id ? null : item.id;
            openId = next;
            if (next) recordLearnTermViewed(next);
          }}
          class="w-full flex items-center justify-between gap-3 p-4 text-left cursor-pointer"
        >
          <div class="min-w-0">
            <span class="text-[9px] font-black uppercase tracking-wider text-emerald-700 dark:text-emerald-400">{item.category}</span>
            <h3 class="text-sm sm:text-base font-extrabold tracking-tight">{item.title}</h3>
            <p class="text-xs text-slate-600 dark:text-slate-400 mt-0.5 line-clamp-1">{item.simpleMeaning}</p>
          </div>
          <ChevronDown class="w-4 h-4 shrink-0 text-slate-400 transition-transform {openId === item.id ? 'rotate-180' : ''}" />
        </button>

        {#if openId === item.id}
          <div class="px-4 pb-4 space-y-3 border-t border-slate-200 dark:border-[#1f1f23] pt-3">
            <LearnVisuals visual={item.visual} />
            <div class="flex items-start justify-between gap-2">
              <p class="text-xs sm:text-sm leading-relaxed flex-1">{item.simpleMeaning}</p>
              {#if canSpeak()}
                <button
                  type="button"
                  onclick={() => toggleSpeak(item.id, item.title, item.simpleMeaning, item.example)}
                  class="shrink-0 inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-[#121212] border border-slate-300 dark:border-[#222222] text-[10px] font-bold cursor-pointer hover:border-emerald-400"
                >
                  {#if speakingId === item.id}<VolumeX class="w-3 h-3 text-rose-500" /> {t(lang, 'stop_audio')}{:else}<Volume2 class="w-3 h-3 text-emerald-500" /> {t(lang, 'listen')}{/if}
                </button>
              {/if}
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 text-[11px]">
              <div class="rounded-xl p-2.5 bg-emerald-500/10 border border-emerald-500/25">
                <div class="font-black text-emerald-800 dark:text-emerald-300">🟢 Strong / Good</div>
                <div class="mt-0.5 text-slate-700 dark:text-slate-300">{item.good}</div>
              </div>
              <div class="rounded-xl p-2.5 bg-amber-500/10 border border-amber-500/25">
                <div class="font-black text-amber-800 dark:text-amber-300">🟡 Watch / Neutral</div>
                <div class="mt-0.5 text-slate-700 dark:text-slate-300">{item.watch}</div>
              </div>
              <div class="rounded-xl p-2.5 bg-rose-500/10 border border-rose-500/25">
                <div class="font-black text-rose-800 dark:text-rose-300">🔴 Weak / Risky</div>
                <div class="mt-0.5 text-slate-700 dark:text-slate-300">{item.risky}</div>
              </div>
            </div>

            <div class="rounded-xl p-3 bg-slate-100 dark:bg-[#111114] border border-slate-200 dark:border-[#222222] text-xs">
              <strong class="text-emerald-700 dark:text-emerald-400">Real-Life Example:</strong>
              <span class="ml-1 text-slate-700 dark:text-slate-300">{item.example}</span>
            </div>
          </div>
        {/if}
      </article>
    {/each}
    {#if filtered.length === 0}
      <div class="glass-panel rounded-2xl p-6 text-center text-xs text-slate-600 dark:text-slate-400">
        No matching IPO terms found. Try clearing your search.
      </div>
    {/if}
  </div>
</div>
