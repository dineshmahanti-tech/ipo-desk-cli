<script lang="ts">
  import { X } from 'lucide-svelte';
  import type { IpoEntry } from '../types';
  import { evaluateQuickCheck, type QuickCapital, type QuickGoal, type QuickRisk } from '../../utils/decisionEngine';
  import { detectFomoHype } from '../../utils/drhpBouncer';

  let { ipo, onClose }: { ipo: IpoEntry | null; onClose: () => void } = $props();

  let goal = $state<QuickGoal>('listing');
  let risk = $state<QuickRisk>('balanced');
  let capital = $state<QuickCapital>('single');
  let coolSec = $state(0);
  let coolDismissed = $state(false);

  const fomo = $derived(ipo ? detectFomoHype(ipo) : { hyped: false, reason: '' });
  $effect(() => {
    if (ipo && fomo.hyped && !coolDismissed) {
      coolSec = 10;
      const iv = setInterval(() => {
        coolSec = Math.max(0, coolSec - 1);
        if (coolSec === 0) clearInterval(iv);
      }, 1000);
      return () => clearInterval(iv);
    }
    coolSec = 0;
  });

  const result = $derived(ipo ? evaluateQuickCheck(ipo, { goal, risk, capital }) : null);
  const badgeCls = $derived(
    result?.tone === 'green'
      ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/35'
      : result?.tone === 'red'
        ? 'bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/35'
        : 'bg-amber-500/15 text-amber-800 dark:text-amber-300 border-amber-500/35'
  );
</script>

{#if ipo && result}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div onclick={onClose} class="fixed inset-0 z-50 bg-black/80 flex items-end sm:items-center justify-center sm:p-4">
    <div onclick={(e) => e.stopPropagation()} class="sheet-rise glass-panel rounded-t-3xl sm:rounded-3xl max-w-md w-full p-5 space-y-4 text-xs relative">
      <button type="button" onclick={onClose} aria-label="Close Quick Check" class="absolute top-4 right-4 cursor-pointer"><X class="w-4 h-4" /></button>

      <div>
        <div class="text-[10px] font-black uppercase tracking-wider text-emerald-700 dark:text-emerald-400">3-Tap Quick Check</div>
        <h3 class="text-lg font-extrabold tracking-tight mt-0.5">{ipo.name}</h3>
      </div>

      <div class="space-y-3">
        <div class="space-y-1">
          <div class="font-bold text-slate-600 dark:text-slate-400">1. Your Goal</div>
          <div class="grid grid-cols-2 gap-1.5">
            <button type="button" onclick={() => (goal = 'listing')} class="py-2 rounded-xl font-bold border cursor-pointer {goal === 'listing' ? 'bg-emerald-500 text-slate-950 border-emerald-500' : 'bg-slate-100 dark:bg-[#121212] border-slate-200 dark:border-[#222222]'}">Listing Gain</button>
            <button type="button" onclick={() => (goal = 'hold')} class="py-2 rounded-xl font-bold border cursor-pointer {goal === 'hold' ? 'bg-emerald-500 text-slate-950 border-emerald-500' : 'bg-slate-100 dark:bg-[#121212] border-slate-200 dark:border-[#222222]'}">Long-Term Hold</button>
          </div>
        </div>

        <div class="space-y-1">
          <div class="font-bold text-slate-600 dark:text-slate-400">2. Risk Appetite</div>
          <div class="grid grid-cols-3 gap-1.5">
            {#each [['safe', 'Safe'], ['balanced', 'Balanced'], ['aggressive', 'Aggressive']] as [id, lbl] (id)}
              <button type="button" onclick={() => (risk = id as QuickRisk)} class="py-2 rounded-xl font-bold border cursor-pointer {risk === id ? 'bg-emerald-500 text-slate-950 border-emerald-500' : 'bg-slate-100 dark:bg-[#121212] border-slate-200 dark:border-[#222222]'}">{lbl}</button>
            {/each}
          </div>
        </div>

        <div class="space-y-1">
          <div class="font-bold text-slate-600 dark:text-slate-400">3. Capital Ready</div>
          <div class="grid grid-cols-2 gap-1.5">
            <button type="button" onclick={() => (capital = 'single')} class="py-2 rounded-xl font-bold border cursor-pointer {capital === 'single' ? 'bg-emerald-500 text-slate-950 border-emerald-500' : 'bg-slate-100 dark:bg-[#121212] border-slate-200 dark:border-[#222222]'}">1 Lot</button>
            <button type="button" onclick={() => (capital = 'family')} class="py-2 rounded-xl font-bold border cursor-pointer {capital === 'family' ? 'bg-emerald-500 text-slate-950 border-emerald-500' : 'bg-slate-100 dark:bg-[#121212] border-slate-200 dark:border-[#222222]'}">Family PANs</button>
          </div>
        </div>
      </div>

      {#if fomo.hyped && coolSec > 0 && !coolDismissed}
        <div class="rounded-2xl border border-amber-500/40 bg-amber-500/10 p-4 text-center space-y-2.5">
          <div class="mx-auto w-14 h-14 rounded-full border-4 border-amber-400 flex items-center justify-center tabular-mono text-lg font-black text-amber-700 dark:text-amber-300 motion-safe:animate-pulse">
            {coolSec}s
          </div>
          <div class="font-black text-amber-800 dark:text-amber-300">FOMO Cooling-Off Check</div>
          <p class="text-[11px] text-slate-700 dark:text-slate-300 leading-relaxed">{fomo.reason}</p>
          <button
            type="button"
            onclick={() => (coolDismissed = true)}
            class="px-3 py-1 rounded-lg bg-slate-200 dark:bg-white/10 text-[10px] font-bold cursor-pointer"
          >
            Skip timer &amp; view verdict
          </button>
        </div>
      {:else}
        <div class="rounded-2xl border p-3.5 space-y-2 {badgeCls}">
          <div class="font-black text-sm">{result.badge}</div>
          <p class="leading-relaxed font-medium text-slate-900 dark:text-slate-100">{result.headline}</p>
          <ul class="list-disc pl-4 space-y-0.5 text-[11px] text-slate-700 dark:text-slate-300">
            {#each result.bullets as b (b)}<li>{b}</li>{/each}
          </ul>
        </div>
      {/if}

      <p class="text-[10px] text-center text-slate-600 dark:text-slate-400">Educational framework only — not SEBI investment advice.</p>
    </div>
  </div>
{/if}
