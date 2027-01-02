<script lang="ts">
  /** Load and render the live IPO history chart with filters and explicit unavailable states. */
  import { onDestroy, onMount } from 'svelte';
  import type { ECharts } from 'echarts/core';
  import type { LineSeriesOption } from 'echarts/charts';
  import type { HistorySnapshot, IpoEntry } from '../types';

  let {
    history,
    ipos,
    dark = true
  }: {
    history: HistorySnapshot[];
    ipos: IpoEntry[];
    dark?: boolean;
  } = $props();

  let metric = $state<'qib' | 'gmp_pct'>('qib');
  let useLog = $state(false);
  let showPast = $state(false);
  let boardFilter = $state<'all' | 'mainboard' | 'sme'>('all');
  let chartEl: HTMLDivElement | undefined = $state();
  let echartsMod: typeof import('echarts/core') | null = null;
  let chart: ECharts | null = null;
  let loadingChart = $state(true);
  let chartError = $state('');

  const COLORS = ['#10b981', '#38bdf8', '#f59e0b', '#ec4899', '#8b5cf6'];

  function shortLabel(ts: string): string {
    const m = String(ts || '').match(/(\d{1,2}:\d{2}\s*[AP]M)/i);
    return m ? m[1] : ts;
  }

  async function ensureEcharts() {
    if (!echartsMod) {
      const [core, charts, components, renderers] = await Promise.all([
        import('echarts/core'),
        import('echarts/charts'),
        import('echarts/components'),
        import('echarts/renderers')
      ]);
      core.use([
        charts.LineChart,
        components.GridComponent,
        components.TooltipComponent,
        components.LegendComponent,
        renderers.CanvasRenderer
      ]);
      echartsMod = core;
    }
    loadingChart = false;
    return echartsMod;
  }

  async function render() {
    if (!chartEl) return;
    let echarts: typeof import('echarts/core');
    try {
      echarts = await ensureEcharts();
      chartError = '';
    } catch {
      loadingChart = false;
      chartError = 'Chart temporarily unavailable — live IPO metrics above remain up to date.';
      return;
    }
    if (!chartEl) return;
    if (!chart) {
      chart = echarts.init(chartEl);
    }

    const activeMap = new Map<string, IpoEntry>();
    for (const i of ipos) {
      if (['open', 'closing_today', 'allotment_pending', 'allotment_out'].includes(i.lifecycle_stage || '')) {
        activeMap.set(i.name, i);
      }
    }

    const recent = history.slice(-20);
    const labels = recent.map((s) => shortLabel(s.timestamp_ist));
    const names = new Set<string>();
    for (const h of recent) {
      for (const item of h.ipos || []) {
        if (!showPast && !activeMap.has(item.name)) continue;
        const meta = activeMap.get(item.name) || ipos.find((x) => x.name === item.name);
        if (boardFilter === 'mainboard' && meta?.is_sme) continue;
        if (boardFilter === 'sme' && !meta?.is_sme) continue;
        names.add(item.name);
      }
    }

    const series: LineSeriesOption[] = Array.from(names).map((name, idx) => {
      const col = COLORS[idx % COLORS.length];
      return {
        name,
        type: 'line',
        smooth: true,
        symbolSize: 6,
        lineStyle: { width: 2.2, color: col },
        itemStyle: { color: col },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: `${col}40` },
            { offset: 1, color: `${col}00` }
          ])
        },
        data: recent.map((h) => {
          const found = (h.ipos || []).find((i) => i.name === name);
          if (!found) return null;
          const v = metric === 'qib' ? found.qib : found.gmp_pct;
          return useLog ? (v > 0 ? v : null) : v;
        })
      };
    });

    chart.setOption(
      {
        backgroundColor: 'transparent',
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'line', lineStyle: { color: 'rgba(148,163,184,0.5)', type: 'dashed' } },
          backgroundColor: dark ? 'rgba(15,23,42,0.95)' : 'rgba(255,255,255,0.98)',
          borderColor: dark ? 'rgba(255,255,255,0.1)' : 'rgba(15,23,42,0.1)',
          textStyle: { color: dark ? '#e2e8f0' : '#0f172a', fontSize: 12 }
        },
        legend: {
          top: 0,
          textStyle: { color: dark ? '#94a3b8' : '#475569', fontSize: 11 }
        },
        grid: { left: 46, right: 16, top: 38, bottom: 28 },
        xAxis: {
          type: 'category',
          data: labels,
          axisLabel: { color: '#64748b', fontSize: 10 },
          axisLine: { lineStyle: { color: 'rgba(148,163,184,0.2)' } }
        },
        yAxis: {
          type: useLog ? 'log' : 'value',
          axisLabel: { color: '#64748b', fontSize: 10 },
          splitLine: { lineStyle: { color: 'rgba(148,163,184,0.08)' } }
        },
        series
      },
      true
    );
  }

  $effect(() => {
    void history;
    void ipos;
    void metric;
    void useLog;
    void showPast;
    void boardFilter;
    void dark;
    const raf = requestAnimationFrame(() => void render());
    return () => cancelAnimationFrame(raf);
  });

  const handleResize = () => chart?.resize();
  onMount(() => {
    window.addEventListener('resize', handleResize);
  });
  onDestroy(() => {
    window.removeEventListener('resize', handleResize);
    chart?.dispose();
  });
</script>

<div class="glass-panel cv-auto rounded-2xl p-4 sm:p-5">
  <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-3">
    <div>
      <h2 class="text-sm sm:text-base font-extrabold tracking-tight">Velocity Chart</h2>
      <p class="text-[11px] text-slate-600 dark:text-slate-400">Default: Open &amp; Awaiting-Listing IPOs only. Toggle Log when SME outliers spike.</p>
    </div>

    <div class="flex flex-wrap items-center gap-1.5 text-[11px]">
      <label class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.08] cursor-pointer">
        <input type="checkbox" bind:checked={showPast} class="accent-emerald-500" />
        <span>Past</span>
      </label>
      <label class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.08] cursor-pointer">
        <input type="checkbox" bind:checked={useLog} class="accent-emerald-500" />
        <span>Log</span>
      </label>
      <select
        bind:value={boardFilter}
        aria-label="Chart board filter"
        class="px-2 py-1 rounded-lg bg-slate-100 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.08] font-bold cursor-pointer"
      >
        <option value="all">All</option>
        <option value="mainboard">Mainboard</option>
        <option value="sme">SME</option>
      </select>
      <button
        type="button"
        onclick={() => (metric = 'qib')}
        class="px-2.5 py-1 rounded-lg font-bold cursor-pointer {metric === 'qib' ? 'bg-emerald-500 text-slate-950' : 'bg-slate-100 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.08]'}"
      >
        QIB (x)
      </button>
      <button
        type="button"
        onclick={() => (metric = 'gmp_pct')}
        class="px-2.5 py-1 rounded-lg font-bold cursor-pointer {metric === 'gmp_pct' ? 'bg-emerald-500 text-slate-950' : 'bg-slate-100 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.08]'}"
      >
        GMP (%)
      </button>
    </div>
  </div>

  <div class="relative w-full h-72">
    {#if chartError}
      <div class="absolute inset-0 rounded-xl bg-slate-100 dark:bg-white/[0.03] flex items-center justify-center text-xs text-slate-600 dark:text-slate-400 px-4 text-center">
        {chartError}
      </div>
    {:else if loadingChart}
      <div class="absolute inset-0 rounded-xl bg-slate-100 dark:bg-white/[0.03] animate-pulse flex items-center justify-center text-xs text-slate-600 dark:text-slate-400">
        Loading chart...
      </div>
    {/if}
    <div bind:this={chartEl} class="w-full h-72"></div>
  </div>
</div>
