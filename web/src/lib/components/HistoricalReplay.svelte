<script lang="ts">
  import type { TrackRecordEntry } from '../types';
  import { finiteMetric } from '../ipoMetrics';

  let { records = [] }: { records: TrackRecordEntry[] } = $props();
  let selectedIndex = $state(0);
  let choice = $state<'Apply' | 'Skip' | null>(null);
  let revealed = $state(false);

  const record = $derived(records[selectedIndex] || null);
  const gmp = $derived(record ? finiteMetric(record.gmp_day3_pct) : null);
  const listing = $derived(record ? finiteMetric(record.actual_listing_pct ?? record.actual_gain_pct) : null);
  const latest = $derived(record ? finiteMetric(record.current_gain_pct) : null);

  function selectRecord(index: number) {
    selectedIndex = index;
    choice = null;
    revealed = false;
  }

  function reveal() {
    revealed = choice !== null;
  }
</script>

<section class="glass-panel rounded-2xl p-4 sm:p-5 space-y-3">
  <div>
    <div class="text-[10px] font-black uppercase tracking-wider text-violet-700 dark:text-violet-400">Historical Time-Machine Replay</div>
    <h3 class="text-base font-extrabold">Replay a static historical snapshot</h3>
    <p class="text-[11px] text-slate-600 dark:text-slate-400">Static track-record facts only. No live API call is made inside this replay.</p>
  </div>

  {#if record}
    <label class="block space-y-1 text-xs">
      <span class="font-bold">Historical case</span>
      <select
        value={selectedIndex}
        onchange={(event) => selectRecord(Number((event.currentTarget as HTMLSelectElement).value))}
        class="w-full px-3 py-2 rounded-xl bg-slate-100 dark:bg-[#121212] border border-slate-300 dark:border-[#222222]"
      >
        {#each records as item, index (item.name)}
          <option value={index}>{item.name}</option>
        {/each}
      </select>
    </label>

    <div class="grid grid-cols-2 sm:grid-cols-5 gap-2 text-[10px]">
      <div class="rounded-xl p-2.5 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]"><span class="text-slate-500 block">Day-3 QIB</span><strong>Unavailable</strong></div>
      <div class="rounded-xl p-2.5 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]"><span class="text-slate-500 block">Day-3 NII</span><strong>Unavailable</strong></div>
      <div class="rounded-xl p-2.5 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]"><span class="text-slate-500 block">Day-3 Retail</span><strong>Unavailable</strong></div>
      <div class="rounded-xl p-2.5 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]"><span class="text-slate-500 block">Day-3 GMP</span><strong>{gmp === null ? 'Unavailable' : `${gmp >= 0 ? '+' : ''}${gmp}%`}</strong></div>
      <div class="rounded-xl p-2.5 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]"><span class="text-slate-500 block">Issue Size / OFS</span><strong>Unavailable</strong></div>
    </div>

    <div class="flex flex-wrap gap-2">
      <button type="button" onclick={() => { choice = 'Apply'; revealed = false; }} class="px-3.5 py-2 rounded-xl border font-black text-xs {choice === 'Apply' ? 'bg-emerald-500 text-slate-950 border-emerald-500' : 'glass-panel'}">Apply</button>
      <button type="button" onclick={() => { choice = 'Skip'; revealed = false; }} class="px-3.5 py-2 rounded-xl border font-black text-xs {choice === 'Skip' ? 'bg-amber-500 text-slate-950 border-amber-500' : 'glass-panel'}">Skip</button>
      <button type="button" onclick={reveal} disabled={!choice} class="px-3.5 py-2 rounded-xl bg-violet-600 text-white border border-violet-500 font-black text-xs disabled:opacity-40 disabled:cursor-not-allowed">Reveal outcome</button>
    </div>

    {#if revealed}
      <div class="rounded-2xl p-3 border border-violet-500/25 bg-violet-500/10 space-y-1 text-xs">
        <div><strong>Your choice:</strong> {choice}</div>
        <div><strong>Actual listing-day return:</strong> {listing === null ? 'Unavailable' : `${listing >= 0 ? '+' : ''}${listing}%`}</div>
        <div><strong>30-day outcome:</strong> {latest === null ? 'Unavailable' : `${latest >= 0 ? '+' : ''}${latest}% (latest tracked return)`}</div>
        <p class="text-[10px] text-slate-600 dark:text-slate-400">
          Lesson: compare the prior thesis with the actual result, but do not assume this case repeats.
        </p>
      </div>
    {/if}
  {:else}
    <p class="rounded-xl p-3 text-[11px] text-amber-800 dark:text-amber-300 bg-amber-500/10 border border-amber-500/25">No static historical records are available in the current track record.</p>
  {/if}
</section>
