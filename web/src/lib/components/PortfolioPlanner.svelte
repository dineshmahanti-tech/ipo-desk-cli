<script lang="ts">
  /** Manage a locally stored portfolio plan and safe JSON backup/restore actions. */
  import { AlertTriangle, Download, Plus, Trash2, Upload, Users } from 'lucide-svelte';
  import { parseNum } from '../api';
  import type { IpoEntry } from '../types';
  import { safeGetStorage, safeSetStorage } from '../../utils/storageGuard';
  import { finiteMetric } from '../ipoMetrics';
  import { formatIstTimestamp } from '../ipoDates';
  import { createTraceId, debugLog, safeErrorSummary } from '../../utils/debugLog';

  let { ipos }: { ipos: IpoEntry[] } = $props();

  interface PortfolioApp {
    id: string;
    name: string;
    lots: number;
    amount: number;
    refundDate: string;
    status: string;
  }

  function finiteNumber(value: string | null, fallback: number): number {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : fallback;
  }

  function sanitizeApp(raw: unknown): PortfolioApp | null {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null;
    const value = raw as Record<string, unknown>;
    if (typeof value.name !== 'string' || !value.name.trim()) return null;
    const lots = finiteNumber(typeof value.lots === 'number' ? String(value.lots) : null, 1);
    const amount = finiteNumber(typeof value.amount === 'number' ? String(value.amount) : null, 0);
    return {
      id: typeof value.id === 'string' && value.id ? value.id.slice(0, 80) : `${Date.now()}`,
      name: value.name.trim().slice(0, 80),
      lots: Math.max(1, Math.min(20, Math.round(lots))),
      amount: Math.max(0, Math.round(amount)),
      refundDate: typeof value.refundDate === 'string' ? value.refundDate.slice(0, 24) : 'TBD',
      status: typeof value.status === 'string' ? value.status.slice(0, 24) : 'Applied'
    };
  }

  function getIpoLotCost(ipo: IpoEntry): number | null {
    return finiteMetric(ipo.lot_cost_num) ?? finiteMetric(parseNum(ipo.lot_cost));
  }

  let budget = $state(Math.max(15000, finiteNumber(safeGetStorage('weloveipo_budget'), 30000)));
  let pans = $state(Math.max(1, Math.min(5, Math.round(finiteNumber(safeGetStorage('weloveipo_pans'), 2)))));
  let apps = $state<PortfolioApp[]>([]);
  let importMsg = $state('');

  $effect(() => {
    try {
      const saved = JSON.parse(safeGetStorage('weloveipo_apps') || '[]');
      if (Array.isArray(saved)) {
        apps = saved.map(sanitizeApp).filter((app): app is PortfolioApp => app !== null);
      } else {
        apps = [];
        debugLog.warn('storage.portfolio_schema_invalid', { store: 'portfolio' });
      }
    } catch {
      apps = [];
      debugLog.warn('storage.portfolio_json_invalid', { store: 'portfolio' });
    }
  });

  function saveBudget() {
    safeSetStorage('weloveipo_budget', String(budget));
    safeSetStorage('weloveipo_pans', String(pans));
  }

  function addApp(ipo: IpoEntry) {
    const lotCost = getIpoLotCost(ipo);
    if (lotCost === null || lotCost <= 0) {
      debugLog.debug('form.validation_failed', { form: 'portfolio', reason: 'lot_cost_unavailable' });
      importMsg = 'Cannot log application because the lot cost is unavailable.';
      return;
    }
    const entry = {
      id: `${Date.now()}`,
      name: ipo.name,
      lots: 1,
      amount: Math.round(lotCost),
      refundDate: ipo.allotment_date || 'TBD',
      status: 'Applied'
    };
    apps = [entry, ...apps];
    safeSetStorage('weloveipo_apps', JSON.stringify(apps));
    importMsg = '';
  }

  function removeApp(id: string) {
    apps = apps.filter((a) => a.id !== id);
    safeSetStorage('weloveipo_apps', JSON.stringify(apps));
  }

  function exportJson() {
    const traceId = createTraceId();
    debugLog.time('export.portfolio', { traceId });
    const blob = new Blob([JSON.stringify({ exported_at_ist: formatIstTimestamp(), budget, pans, apps }, null, 2)], {
      type: 'application/json'
    });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'weloveipo-portfolio-backup.json';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
    debugLog.timeEnd('export.portfolio', { applicationCount: apps.length }, { traceId });
    debugLog.info('export.portfolio_created', { applicationCount: apps.length }, { traceId });
  }

  function importJson(ev: Event) {
    const input = ev.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    const traceId = createTraceId();
    debugLog.time('import.portfolio', { traceId });
    file.text().then((txt) => {
      try {
        const parsed = JSON.parse(txt) as { budget?: number; pans?: number; apps?: typeof apps };
        if (typeof parsed.budget === 'number' && Number.isFinite(parsed.budget) && parsed.budget >= 15000) {
          budget = Math.round(parsed.budget);
        }
        if (typeof parsed.pans === 'number' && Number.isFinite(parsed.pans) && parsed.pans >= 1 && parsed.pans <= 5) {
          pans = Math.round(parsed.pans);
        }
        if (Array.isArray(parsed.apps)) {
          apps = parsed.apps.map(sanitizeApp).filter((app): app is PortfolioApp => app !== null);
          safeSetStorage('weloveipo_apps', JSON.stringify(apps));
        }
        saveBudget();
        importMsg = `Restored ${apps.length} application(s).`;
        debugLog.info('import.portfolio_completed', { applicationCount: apps.length }, { traceId });
      } catch {
        importMsg = 'Invalid backup JSON file.';
        debugLog.warn('import.portfolio_invalid', {}, { traceId });
      }
      input.value = '';
      debugLog.timeEnd('import.portfolio', {}, { traceId });
    }).catch((error: unknown) => {
      importMsg = 'Could not read backup file.';
      debugLog.warn('import.portfolio_read_failed', { summary: safeErrorSummary(error) }, { traceId });
      input.value = '';
      debugLog.timeEnd('import.portfolio', { outcome: 'read_failed' }, { traceId });
    });
  }

  const activeIpos = $derived(
    ipos.filter((i) => ['open', 'closing_today', 'allotment_pending', 'allotment_out'].includes(i.lifecycle_stage || ''))
  );
  const lockedCash = $derived(apps.filter((a) => a.status === 'Applied').reduce((acc, a) => acc + (a.amount || 0), 0));
  const freeCash = $derived(Math.max(0, budget - lockedCash));

  const collisionWarning = $derived.by(() => {
    const open = ipos.filter((i) => ['open', 'closing_today'].includes(i.lifecycle_stage || ''));
    const pending = ipos.filter((i) => i.lifecycle_stage === 'allotment_pending');
    if (open.length > 0 && pending.length > 0) {
      return `${pending.length} pending allotment(s) may overlap with ${open.length} open IPO(s) — keep extra UPI buffer until refunds unlock.`;
    }
    if (open.length > 1) {
      const lotCosts = open.map(getIpoLotCost);
      const validLotCosts = lotCosts.filter((cost): cost is number => cost !== null && cost > 0);
      if (validLotCosts.length !== open.length) {
        return 'Cannot estimate combined application cost because one or more lot costs are unavailable.';
      }
      const totalNeeded = validLotCosts.reduce((sum, cost) => sum + cost, 0);
      if (totalNeeded > budget) {
        return `Applying to all ${open.length} open IPOs needs ₹${totalNeeded.toLocaleString('en-IN')}, exceeding your ₹${budget.toLocaleString('en-IN')} pool.`;
      }
    }
    return '';
  });

  function familyOddsPct(singleProb: number | undefined): string {
    const probability = finiteMetric(singleProb);
    if (probability === null || probability <= 0 || probability > 1) return 'N/A';
    const p = probability;
    const fam = 1 - Math.pow(1 - p, pans);
    return `${Math.round(fam * 100)}%`;
  }
</script>

<div class="space-y-4">
  <div class="glass-panel rounded-2xl p-4 sm:p-5 space-y-3">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2">
        <Users class="w-4 h-4 text-emerald-400" />
        <h2 class="text-sm sm:text-base font-extrabold tracking-tight">Family / Multi-PAN Slot &amp; UPI Radar</h2>
      </div>
      <span class="text-[10px] font-bold text-slate-600 dark:text-slate-400">Stored privately in your browser only</span>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
      <label class="space-y-1">
        <div class="flex justify-between">
          <span class="text-slate-700 dark:text-slate-300 font-semibold">Available Pool (₹)</span>
          <span class="tabular-mono font-black text-emerald-600 dark:text-emerald-400">₹{budget.toLocaleString('en-IN')}</span>
        </div>
        <input
          type="range"
          min="15000"
          max="250000"
          step="5000"
          bind:value={budget}
          onchange={saveBudget}
          class="w-full accent-emerald-500 cursor-pointer"
        />
      </label>

      <label class="space-y-1">
        <div class="flex justify-between">
          <span class="text-slate-700 dark:text-slate-300 font-semibold">Family PAN Accounts</span>
          <span class="tabular-mono font-black text-sky-600 dark:text-sky-400">{pans} PAN{pans > 1 ? 's' : ''}</span>
        </div>
        <input
          type="range"
          min="1"
          max="5"
          step="1"
          bind:value={pans}
          onchange={saveBudget}
          class="w-full accent-sky-500 cursor-pointer"
        />
      </label>
    </div>

    <div class="grid grid-cols-3 gap-2 text-center text-xs tabular-mono">
      <div class="rounded-xl bg-slate-100 dark:bg-black/25 border border-slate-200 dark:border-white/[0.06] p-2.5">
        <div class="text-[9px] uppercase text-slate-600 dark:text-slate-400">Locked UPI</div>
        <div class="font-black text-amber-600 dark:text-amber-400">₹{lockedCash.toLocaleString('en-IN')}</div>
      </div>
      <div class="rounded-xl bg-slate-100 dark:bg-black/25 border border-slate-200 dark:border-white/[0.06] p-2.5">
        <div class="text-[9px] uppercase text-slate-600 dark:text-slate-400">Free Buffer</div>
        <div class="font-black text-emerald-600 dark:text-emerald-400">₹{freeCash.toLocaleString('en-IN')}</div>
      </div>
      <div class="rounded-xl bg-slate-100 dark:bg-black/25 border border-slate-200 dark:border-white/[0.06] p-2.5">
        <div class="text-[9px] uppercase text-slate-600 dark:text-slate-400">Applications</div>
        <div class="font-black">{apps.length}</div>
      </div>
    </div>

    <div class="flex flex-wrap items-center gap-2 text-[10px]">
      <button
        type="button"
        onclick={exportJson}
        class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-100 dark:bg-white/10 border border-slate-300 dark:border-white/15 font-bold cursor-pointer"
      >
        <Download class="w-3 h-3" /> Backup JSON
      </button>
      <label class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-100 dark:bg-white/10 border border-slate-300 dark:border-white/15 font-bold cursor-pointer">
        <Upload class="w-3 h-3" /> Import JSON
        <input type="file" accept="application/json,.json" onchange={importJson} class="hidden" />
      </label>
      {#if importMsg}
        <span class="text-emerald-600 dark:text-emerald-400 font-semibold">{importMsg}</span>
      {/if}
    </div>

    {#if collisionWarning}
      <div class="rounded-xl px-3 py-2 bg-amber-500/10 border border-amber-500/30 text-amber-800 dark:text-amber-300 text-[11px] flex items-center gap-2">
        <AlertTriangle class="w-4 h-4 shrink-0" />
        <span>{collisionWarning}</span>
      </div>
    {/if}

    {#if activeIpos.length > 0}
      <div class="space-y-1.5 text-xs">
        <div class="text-[10px] font-bold uppercase tracking-wider text-slate-400">Family Allotment Odds ({pans} PAN{pans > 1 ? 's' : ''})</div>
        {#each activeIpos as ipo (ipo.name)}
          <div class="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-100 dark:bg-white/[0.03] border border-slate-200 dark:border-white/[0.06] px-3 py-2">
            <div class="min-w-0">
              <strong class="truncate">{ipo.name}</strong>
              <span class="text-slate-600 dark:text-slate-400 ml-1.5">{ipo.lot_cost || (getIpoLotCost(ipo) === null ? 'Unavailable' : `₹${getIpoLotCost(ipo)?.toLocaleString('en-IN')}`)}</span>
            </div>
            <div class="flex items-center gap-2">
              <span class="tabular-mono text-[11px] text-emerald-600 dark:text-emerald-400 font-bold">≥1 Lot: {familyOddsPct(ipo.retail_odds_prob)}</span>
              <button
                type="button"
                onclick={() => addApp(ipo)}
                class="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-emerald-500/15 text-emerald-800 dark:text-emerald-300 border border-emerald-500/30 text-[10px] font-bold cursor-pointer"
              >
                <Plus class="w-3 h-3" /> Log
              </button>
            </div>
          </div>
        {/each}
      </div>
    {/if}
  </div>

  {#if apps.length > 0}
    <div class="glass-panel rounded-2xl p-4 sm:p-5 space-y-2.5 text-xs">
      <div class="flex items-center justify-between">
        <h3 class="font-extrabold">Logged Applications</h3>
        <button
          type="button"
          onclick={exportJson}
          class="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white/10 border border-white/15 text-[10px] font-bold cursor-pointer"
        >
          <Download class="w-3 h-3" /> Backup JSON
        </button>
      </div>
      {#each apps as a (a.id)}
        <div class="flex items-center justify-between gap-2 rounded-xl bg-slate-100 dark:bg-white/[0.03] border border-slate-200 dark:border-white/[0.06] px-3 py-2">
          <div>
            <strong>{a.name}</strong>
            <div class="text-[10px] text-slate-600 dark:text-slate-400 tabular-mono">₹{a.amount.toLocaleString('en-IN')} · Allot {a.refundDate}</div>
          </div>
          <button type="button" onclick={() => removeApp(a.id)} aria-label="Remove application" class="text-rose-400 cursor-pointer">
            <Trash2 class="w-3.5 h-3.5" />
          </button>
        </div>
      {/each}
    </div>
  {/if}
</div>
