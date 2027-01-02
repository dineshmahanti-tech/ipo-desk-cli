<script lang="ts">
  /** Present deterministic tools and the user's private, local IPO diary. */
  import { onMount } from 'svelte';
  import { ArrowLeft, Download, ExternalLink, Gamepad2, Plus, Share2, Trash2, Upload } from 'lucide-svelte';
  import type { IpoEntry, TrackRecordEntry } from '../types';
  import { REGISTRARS } from '../types';
  import { calcAllotmentOdds } from '../../utils/decisionEngine';
  import { loadDiary, sanitizeDiaryEntry, saveDiary, summarizeDiary, type DiaryEntry, type DiaryStatus } from '../../utils/ipoDiaryStore';
  import { computeCapitalAllocations, buildMandateTimeline, type IpoCategory } from '../../utils/capitalRotation';
  import { safeGetStorage, safeSetStorage } from '../../utils/storageGuard';
  import { shareOrDownloadWrapped } from '../../utils/wrappedCanvas';
  import { calcLuckStreak, calcOpportunityCost, groupBySector, summarizeDiaryBehaviorPatterns } from '../../utils/ipoAnalytics';
  import { computeBiasMirror } from '../../intelligence/humanMind';
  import { computeReadinessSummary } from '../../intelligence/readinessProfile';
  import { finiteMetric } from '../ipoMetrics';
  import { formatIstDate, formatIstTimestamp } from '../ipoDates';
  import { createTraceId, debugLog, safeErrorSummary } from '../../utils/debugLog';
  import { createDiarySyncPayload, encodeDiarySyncPayload, decodeDiarySyncPayload, previewDiaryMerge } from '../../utils/diarySync';
  import QRCode from 'qrcode';

  let {
    ipos = [],
    trackRecord = [],
    onExit,
    onOpenPlay
  }: {
    ipos: IpoEntry[];
    trackRecord: TrackRecordEntry[];
    onExit: () => void;
    onOpenPlay?: () => void;
  } = $props();

  let subTab = $state<'odds' | 'capital' | 'reality' | 'wait' | 'diary' | 'sync'>('odds');
  let rewindIdx = $state(0);
  let benchAnnualPct = $state(12);
  let benchmarkLotCost = $state(15000);
  let selectedSector = $state<string | null>(null);

  // Capital rotation
  let liquidCapital = $state(200000);
  let familyPans = $state(2);
  let category = $state<IpoCategory>('Retail');
  const allocations = $derived(computeCapitalAllocations(ipos, liquidCapital, familyPans, category));
  const totalBlocked = $derived(allocations.reduce((sum, row) => sum + row.blocked, 0));

  // Registrar PAN helper (browser-only PII; never transmitted)
  const PAN_KEY = 'weloveipo_pan_masked_v1';
  let panValue = $state(safeGetStorage(PAN_KEY) || '');
  let panMsg = $state('');
  function savePan() {
    const clean = panValue.trim().toUpperCase();
    if (!/^[A-Z]{5}[0-9]{4}[A-Z]$/.test(clean)) {
      panMsg = 'Enter a valid 10-character PAN format.';
      return;
    }
    safeSetStorage(PAN_KEY, clean);
    panMsg = 'Saved only in this browser.';
  }
  function wipePan() {
    safeSetStorage(PAN_KEY, '');
    panValue = '';
    panMsg = 'PAN wiped from browser memory.';
  }
  function copyPan() {
    if (!/^[A-Z]{5}[0-9]{4}[A-Z]$/.test(panValue.trim().toUpperCase())) return;
    navigator.clipboard?.writeText(panValue.trim().toUpperCase()).then(() => {
      panMsg = 'PAN copied locally to clipboard.';
    });
  }
  function maskedPan(value: string) {
    const clean = value.trim().toUpperCase();
    return /^[A-Z]{5}[0-9]{4}[A-Z]$/.test(clean) ? `${clean.slice(0, 5)}••••${clean.slice(-1)}` : 'No PAN saved';
  }

  // 1. Allotment Odds Calculator
  let pans = $state(2);
  let retailSub = $state(12);
  let lotSize = $state(15000);
  const calc = $derived(calcAllotmentOdds(pans, retailSub, lotSize));

  // 2. GMP vs Listing Reality Check + Post-Listing Rewind
  const normalizedRecords = $derived(
    trackRecord.flatMap((rec) => {
      const gmp = finiteMetric(rec.gmp_day3_pct);
      const actual = finiteMetric(rec.actual_listing_pct ?? rec.actual_gain_pct);
      const current = finiteMetric(rec.current_gain_pct) ?? actual;
      if (gmp === null || actual === null || current === null) return [];
      return [{ name: rec.name, gmp, actual, current, verdict: String(rec.previous_verdict || '') }];
    })
  );
  const opportunityRows = $derived(normalizedRecords.map((rec) => ({
    ...rec,
    opportunity: calcOpportunityCost(
      rewindIdx === 0 ? rec.actual : rec.current,
      benchmarkLotCost,
      benchAnnualPct,
      rewindIdx === 0 ? 10 : 60
    )
  })));
  const hypeTraps = $derived(normalizedRecords.filter((r) => (r.gmp >= 10 && r.actual <= r.gmp * 0.5) || r.actual <= 0));
  const quietWinners = $derived(normalizedRecords.filter((r) => r.actual >= 8 && r.actual >= r.gmp * 0.7));
  const pendingAllot = $derived(ipos.filter((i) => i.lifecycle_stage === 'allotment_pending' || i.lifecycle_stage === 'allotment_out'));
  const sectorTiles = $derived(groupBySector(ipos, normalizedRecords));

  // 3. My IPO Diary
  const STATUSES: DiaryStatus[] = ['Applied', 'Allotted', 'Not Allotted', 'Exited', 'Holding'];
  let entries = $state<DiaryEntry[]>(loadDiary());
  let newName = $state('');
  let newPans = $state(1);
  let newAmount = $state(15000);
  let newStatus = $state<DiaryStatus>('Applied');
  let newPnl = $state(0);
  let diaryMsg = $state('');
  let syncString = $state('');
  let syncImport = $state('');
  let qrDataUrl = $state('');
  let syncPreview = $state<{ newEntries: DiaryEntry[]; duplicateIds: number } | null>(null);
  let syncError = $state('');

  const summary = $derived(summarizeDiary(entries));
  const luck = $derived(calcLuckStreak(entries, retailSub));
  const biasMirror = $derived(computeBiasMirror(entries));
  const disciplineLabel = $derived(entries.length ? `${biasMirror.disciplineScore}/100` : 'Not enough diary data');
  const readiness = $derived(computeReadinessSummary(entries));
  const behaviorPatterns = $derived(summarizeDiaryBehaviorPatterns(entries, ipos, trackRecord));
  let showDiag = $state(false);

  function addDiaryEntry() {
    const clean = newName.trim();
    if (!clean) {
      debugLog.debug('form.validation_failed', { form: 'diary', reason: 'name_required' });
      return;
    }
    const item: DiaryEntry = {
      id: `${Date.now()}`,
      name: clean,
      pans: Math.max(1, Math.min(10, Math.round(newPans || 1))),
      amountBlocked: Math.max(0, Math.round(newAmount || 0)),
      status: newStatus,
      realizedPnl: Math.round(newPnl || 0),
      loggedAt: formatIstDate()
    };
    entries = [item, ...entries];
    saveDiary(entries);
    newName = '';
    newPnl = 0;
  }

  function updateStatus(id: string, status: DiaryStatus) {
    entries = entries.map((e) => (e.id === id ? { ...e, status } : e));
    saveDiary(entries);
  }

  function removeEntry(id: string) {
    entries = entries.filter((e) => e.id !== id);
    saveDiary(entries);
  }

  function clearDiary() {
    debugLog.info('diary.cleared', { previousEntryCount: entries.length });
    entries = [];
    saveDiary(entries);
    diaryMsg = 'Cleared diary.';
  }

  function exportDiary() {
    const traceId = createTraceId();
    debugLog.time('export.diary', { traceId });
    const blob = new Blob([JSON.stringify({ exported_at_ist: formatIstTimestamp(), entries }, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'weloveipo-diary-backup.json';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
    debugLog.timeEnd('export.diary', { entryCount: entries.length }, { traceId });
    debugLog.info('export.diary_created', { entryCount: entries.length }, { traceId });
  }

  async function generateDiarySync() {
    const payload = createDiarySyncPayload(entries, formatIstTimestamp());
    syncString = encodeDiarySyncPayload(payload);
    try {
      qrDataUrl = await QRCode.toDataURL(syncString, { width: 320, margin: 2, errorCorrectionLevel: 'M' });
      debugLog.info('diary.sync_qr_created', { entryCount: entries.length });
    } catch (error) {
      qrDataUrl = '';
      syncError = 'QR generation is unavailable in this browser.';
      debugLog.warn('diary.sync_qr_failed', { summary: safeErrorSummary(error) });
    }
  }

  function copyDiarySync() {
    if (!syncString) return;
    navigator.clipboard?.writeText(syncString).then(() => {
      syncError = 'Sync string copied.';
    });
  }

  function previewDiarySync() {
    const payload = decodeDiarySyncPayload(syncImport);
    if (!payload) {
      syncPreview = null;
      syncError = 'Invalid or unsupported sync string.';
      return;
    }
    syncPreview = previewDiaryMerge(entries, payload.entries);
    syncError = `${payload.entries.length} imported entry(s) · strict schema v1.`;
  }

  function mergeDiarySync() {
    if (!syncPreview) return;
    const mergedCount = syncPreview.newEntries.length;
    const existingIds = new Set(entries.map((entry) => entry.id));
    const merged = [...syncPreview.newEntries.filter((entry) => !existingIds.has(entry.id)), ...entries];
    entries = merged;
    saveDiary(entries);
    syncPreview = null;
    syncImport = '';
    syncError = `Merged ${mergedCount} new entry(s); existing entries were preserved.`;
  }

  function importDiary(ev: Event) {
    const input = ev.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    const traceId = createTraceId();
    debugLog.time('import.diary', { traceId });
    file.text().then((txt) => {
      try {
        const parsed = JSON.parse(txt) as { entries?: DiaryEntry[] };
        if (Array.isArray(parsed.entries)) {
          entries = parsed.entries.map(sanitizeDiaryEntry).filter((x): x is DiaryEntry => x !== null);
          saveDiary(entries);
          diaryMsg = `Restored ${entries.length} entry(s).`;
          debugLog.info('import.diary_completed', { entryCount: entries.length }, { traceId });
        } else {
          diaryMsg = 'Invalid backup file.';
          debugLog.warn('import.diary_schema_invalid', {}, { traceId });
        }
      } catch {
        diaryMsg = 'Invalid backup file.';
        debugLog.warn('import.diary_json_invalid', {}, { traceId });
      }
      input.value = '';
      debugLog.timeEnd('import.diary', {}, { traceId });
    }).catch((error: unknown) => {
      diaryMsg = 'Could not read backup file.';
      debugLog.warn('import.diary_read_failed', { summary: safeErrorSummary(error) }, { traceId });
      input.value = '';
      debugLog.timeEnd('import.diary', { outcome: 'read_failed' }, { traceId });
    });
  }

  onMount(() => {
    const prevTitle = document.title;
    document.title = 'IPO Tools — Odds Calculator, Reality Check & Diary | WeLoveIPO';
    return () => {
      document.title = prevTitle;
    };
  });
</script>

<div class="w-full max-w-4xl mx-auto px-1 sm:px-2 pb-24 lg:pb-10 space-y-4">
  <div class="flex flex-wrap items-center justify-between gap-2">
    <div>
      <button type="button" onclick={onExit} class="inline-flex items-center gap-1 text-xs font-bold text-slate-600 dark:text-slate-400 hover:text-emerald-500 cursor-pointer mb-1">
        <ArrowLeft class="w-3.5 h-3.5" /> Back to Live Desk
      </button>
      <h2 class="text-2xl sm:text-3xl font-black tracking-tight">Retail IPO Tools</h2>
      <p class="text-xs text-slate-600 dark:text-slate-400">Zero-login, 100% browser-side calculators, reality checks &amp; private diary.</p>
    </div>
  </div>

  <!-- Tool Sub-Tabs -->
  <div class="flex flex-wrap gap-1.5 text-xs font-bold">
    {#each [['odds', 'Odds Calculator'], ['capital', 'Capital Rotation'], ['reality', 'GMP Reality Check'], ['wait', 'Allotment Wait-Room'], ['diary', 'My IPO Diary'], ['sync', 'Device Sync']] as [id, lbl] (id)}
      <button
        type="button"
        onclick={() => (subTab = id as typeof subTab)}
        class="px-3.5 py-2 rounded-xl border transition cursor-pointer {subTab === id
          ? 'bg-emerald-500 text-slate-950 border-emerald-500'
          : 'glass-panel hover:border-emerald-400/50'}"
      >
        {lbl}
      </button>
    {/each}
  </div>

  {#if subTab === 'odds'}
    <section class="glass-panel rounded-2xl p-4 sm:p-6 space-y-4 text-xs">
      <div>
        <h3 class="text-base font-extrabold">Family PAN Allotment Odds &amp; Capital-Block</h3>
        <p class="text-slate-600 dark:text-slate-400 mt-0.5">Editable example inputs — use the selected IPO’s current retail subscription and lot cost for an estimate. Formula: 1 − (1 − 1 / sub)<sup>PANs</sup></p>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <label class="space-y-1.5">
          <div class="flex justify-between font-bold">
            <span>Family PANs</span>
            <span class="tabular-mono text-emerald-700 dark:text-emerald-400">{pans} PAN{pans > 1 ? 's' : ''}</span>
          </div>
          <input type="range" min="1" max="6" step="1" bind:value={pans} class="w-full accent-emerald-500 cursor-pointer" />
        </label>

        <label class="space-y-1.5">
          <div class="flex justify-between font-bold">
            <span>Retail Sub (x)</span>
            <span class="tabular-mono text-sky-700 dark:text-sky-400">{retailSub}x</span>
          </div>
          <input type="range" min="1" max="150" step="1" bind:value={retailSub} class="w-full accent-sky-500 cursor-pointer" />
        </label>

        <label class="space-y-1.5">
          <span class="font-bold block">Lot Cost (₹)</span>
          <input
            type="number"
            min="1000"
            step="500"
            bind:value={lotSize}
            class="w-full px-3 py-1.5 rounded-xl bg-slate-100 dark:bg-[#121212] border border-slate-300 dark:border-[#222222] tabular-mono font-bold"
          />
        </label>
      </div>

      <div class="grid grid-cols-3 gap-2 text-center tabular-mono">
        <div class="rounded-2xl p-3 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
          <div class="text-[9px] uppercase text-slate-600 dark:text-slate-400">≥ 1 Lot Odds</div>
          <div class="text-lg font-black text-emerald-700 dark:text-emerald-400">{calc.probabilityPct === null ? 'Unavailable' : `${calc.probabilityPct}%`}</div>
        </div>
        <div class="rounded-2xl p-3 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
          <div class="text-[9px] uppercase text-slate-600 dark:text-slate-400">Approx Chance</div>
          <div class="text-lg font-black">{calc.oneInN}</div>
        </div>
        <div class="rounded-2xl p-3 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
          <div class="text-[9px] uppercase text-slate-600 dark:text-slate-400">Cash Blocked</div>
          <div class="text-lg font-black text-amber-700 dark:text-amber-400">{calc.totalBlocked === null ? 'Unavailable' : `₹${calc.totalBlocked.toLocaleString('en-IN')}`}</div>
        </div>
      </div>

      <div class="rounded-xl p-3 bg-emerald-500/10 border border-emerald-500/25 text-emerald-800 dark:text-emerald-300 font-medium">
        {calc.realityHint}
      </div>
    </section>
  {:else if subTab === 'capital'}
    <section class="glass-panel rounded-2xl p-4 sm:p-6 space-y-4 text-xs">
      <div>
        <h3 class="text-base font-extrabold">Capital Rotation &amp; T+3 Timeline</h3>
        <p class="text-slate-600 dark:text-slate-400 mt-0.5">Deterministic lot split using live/cached issue data. Missing dates stay “Unavailable”.</p>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <label class="space-y-1">
          <span class="font-bold">Liquid capital (₹)</span>
          <input type="number" min="1000" step="1000" bind:value={liquidCapital} class="w-full px-3 py-2 rounded-xl bg-slate-100 dark:bg-[#121212] border border-slate-300 dark:border-[#222222] tabular-mono" />
        </label>
        <label class="space-y-1">
          <span class="font-bold">Family PANs (1–N)</span>
          <input type="number" min="1" max="20" bind:value={familyPans} class="w-full px-3 py-2 rounded-xl bg-slate-100 dark:bg-[#121212] border border-slate-300 dark:border-[#222222] tabular-mono" />
        </label>
        <label class="space-y-1">
          <span class="font-bold">Category preference</span>
          <select bind:value={category} class="w-full px-3 py-2 rounded-xl bg-slate-100 dark:bg-[#121212] border border-slate-300 dark:border-[#222222]">
            <option>Retail</option>
            <option>sNII</option>
            <option>bNII</option>
          </select>
        </label>
      </div>
      <div class="grid grid-cols-2 gap-2 text-center tabular-mono">
        <div class="rounded-xl p-3 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
          <div class="text-[9px] uppercase text-slate-500">Capital planned</div>
          <strong>₹{totalBlocked.toLocaleString('en-IN')}</strong>
        </div>
        <div class="rounded-xl p-3 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
          <div class="text-[9px] uppercase text-slate-500">Cash left</div>
          <strong>₹{Math.max(0, liquidCapital - totalBlocked).toLocaleString('en-IN')}</strong>
        </div>
      </div>
      {#if allocations.length > 0}
        <div class="space-y-2">
          {#each allocations as row (row.name)}
            <article class="rounded-2xl p-3 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222] space-y-2">
              <div class="flex items-start justify-between gap-2">
                <div><strong>{row.name}</strong><div class="text-[10px] text-slate-500">{row.category} · Lot ₹{row.lotCost?.toLocaleString('en-IN') || 'Unavailable'}</div></div>
                <div class="text-right tabular-mono"><strong>{row.lots} lot(s)</strong><div class="text-[10px] text-emerald-700 dark:text-emerald-400">₹{row.blocked.toLocaleString('en-IN')} blocked</div></div>
              </div>
              <div class="grid grid-cols-4 gap-1 text-[9px] text-center">
                {#each [['T+0 · Close', row.closeDate], ['T+1 · Allot', row.allotmentDate], ['T+2 · Refund', row.refundDate], ['T+3 · List', row.listingDate]] as [label, value]}
                  <div class="rounded-lg border border-slate-200 dark:border-[#222222] p-1.5">
                    <div class="font-black">{label}</div><div class="mt-0.5 tabular-mono">{value}</div>
                  </div>
                {/each}
              </div>
            </article>
          {/each}
        </div>
      {:else}
        <p class="rounded-xl p-3 text-amber-800 dark:text-amber-300 bg-amber-500/10 border border-amber-500/25">No open/upcoming IPO has enough explicit lot-cost data for a capital split.</p>
      {/if}
    </section>
  {:else if subTab === 'reality'}
    <section class="glass-panel rounded-2xl p-4 sm:p-6 space-y-4 text-xs">
      <h3 class="text-base font-extrabold">Reality Check: Day-3 GMP vs. Actual Listing</h3>

      {#if normalizedRecords.length > 0}
        <div class="rounded-xl p-3 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222] space-y-2">
          <div class="flex items-center justify-between text-[11px] font-bold">
            <span>What If You Just Held?</span>
            <span class="text-emerald-700 dark:text-emerald-400">{rewindIdx === 0 ? 'Listing Day' : 'Latest / Post-Listing'}</span>
          </div>
          <input type="range" min="0" max="1" step="1" bind:value={rewindIdx} aria-label="Post-listing horizon slider" class="w-full accent-emerald-500 cursor-pointer" />
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[10px]">
            {#each normalizedRecords as rec (rec.name)}
              <div class="rounded-lg bg-white dark:bg-black border border-slate-200 dark:border-[#222222] p-2">
                <div class="font-bold truncate">{rec.name}</div>
                <div class="tabular-mono font-black {(rewindIdx === 0 ? rec.actual : rec.current) >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-700 dark:text-rose-400'}">
                  {(rewindIdx === 0 ? rec.actual : rec.current) >= 0 ? '+' : ''}{rewindIdx === 0 ? rec.actual : rec.current}%
                </div>
              </div>
            {/each}
          </div>
        </div>

        <div class="w-full overflow-x-auto">
          <svg viewBox={`0 0 ${Math.max(320, normalizedRecords.length * 88)} 160`} class="w-full h-40">
            {#each normalizedRecords as rec, i (rec.name)}
              <g transform={`translate(${24 + i * 84}, 0)`}>
                <rect x="0" y={120 - Math.min(100, Math.max(4, Math.abs(rec.gmp) * 1.5))} width="22" height={Math.min(100, Math.max(4, Math.abs(rec.gmp) * 1.5))} rx="4" fill="#f59e0b" opacity="0.85" />
                <rect x="26" y={120 - Math.min(100, Math.max(4, Math.abs(rec.actual) * 1.5))} width="22" height={Math.min(100, Math.max(4, Math.abs(rec.actual) * 1.5))} rx="4" fill={rec.actual >= 0 ? '#10b981' : '#f43f5e'} />
                <text x="24" y="138" font-size="9" text-anchor="middle" fill="#94a3b8" font-weight="700">{rec.name.slice(0, 9)}</text>
                <text x="24" y="151" font-size="8" text-anchor="middle" fill="#cbd5e1">{rec.gmp}% → {rec.actual}%</text>
              </g>
            {/each}
          </svg>
        </div>
        <div class="flex gap-4 text-[10px] font-bold text-slate-600 dark:text-slate-400">
          <span><span class="inline-block w-2.5 h-2.5 rounded bg-amber-500 mr-1"></span>Day-3 GMP %</span>
          <span><span class="inline-block w-2.5 h-2.5 rounded bg-emerald-500 mr-1"></span>Actual Listing %</span>
        </div>

        <div class="rounded-xl p-3 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222] space-y-2">
          <div class="flex flex-wrap items-center justify-between gap-2 text-[11px] font-bold">
            <div>
              <span>IPO vs. Benchmark ({benchAnnualPct}% p.a. estimate)</span>
              <p class="font-medium text-slate-500">Illustrative base lot: ₹{benchmarkLotCost.toLocaleString('en-IN')} · Only complete live track-record entries are compared.</p>
            </div>
            <div class="flex flex-wrap gap-2">
              <label class="inline-flex items-center gap-1.5 text-[10px]">
                <span>Bench %</span>
                <input type="number" min="0" max="40" step="1" bind:value={benchAnnualPct} class="w-14 px-2 py-0.5 rounded bg-white dark:bg-black border border-slate-300 dark:border-[#222222] tabular-mono" />
              </label>
              <label class="inline-flex items-center gap-1.5 text-[10px]">
                <span>Base lot ₹</span>
                <input type="number" min="1000" step="500" bind:value={benchmarkLotCost} class="w-20 px-2 py-0.5 rounded bg-white dark:bg-black border border-slate-300 dark:border-[#222222] tabular-mono" />
              </label>
            </div>
          </div>
          <div class="flex flex-wrap gap-2 text-[10px]">
            {#each opportunityRows as row (row.name)}
              <div class="rounded-lg bg-white dark:bg-black border border-slate-200 dark:border-[#222222] px-2.5 py-1.5 tabular-mono">
                <strong>{row.name}:</strong>
                {#if row.opportunity.ipoRs !== null && row.opportunity.benchRs !== null}
                  IPO {row.opportunity.ipoRs >= 0 ? '+' : ''}₹{row.opportunity.ipoRs} vs Bench {row.opportunity.benchRs >= 0 ? '+' : ''}₹{row.opportunity.benchRs}
                {:else}
                  Comparison unavailable — check the estimate inputs.
                {/if}
              </div>
            {/each}
          </div>
        </div>

        {#if sectorTiles.length > 0}
          <div class="space-y-2">
            <div class="font-bold text-[11px] text-slate-600 dark:text-slate-400">Sector Heat Mini-Map (tap to filter)</div>
            <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">
              {#each sectorTiles as tile (tile.sector)}
                <button
                  type="button"
                  onclick={() => (selectedSector = selectedSector === tile.sector ? null : tile.sector)}
                  class="text-left rounded-xl p-2.5 border cursor-pointer {tile.avgGainPct >= 10
                    ? 'bg-emerald-500/10 border-emerald-500/40'
                    : tile.avgGainPct >= 0
                      ? 'bg-amber-500/10 border-amber-500/40'
                      : 'bg-rose-500/10 border-rose-500/40'} {selectedSector === tile.sector ? 'ring-2 ring-emerald-400' : ''}"
                >
                  <div class="font-black truncate">{tile.sector}</div>
                  <div class="text-[10px] tabular-mono text-slate-600 dark:text-slate-400">{tile.count} IPO · {tile.hitRatePct}% +ve</div>
                  <div class="tabular-mono font-black">{tile.avgGainPct >= 0 ? '+' : ''}{tile.avgGainPct}% avg</div>
                </button>
              {/each}
            </div>
          </div>
        {/if}

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div class="rounded-xl p-3 bg-rose-500/10 border border-rose-500/25 space-y-1.5">
            <div class="font-black text-rose-700 dark:text-rose-300">Hype Traps / Underperformers</div>
            {#if hypeTraps.length === 0}
              <p class="text-slate-600 dark:text-slate-400">No hype traps recorded in the current live batch yet.</p>
            {:else}
              {#each hypeTraps as r (r.name)}
                <div class="flex justify-between tabular-mono">
                  <span class="truncate">{r.name}</span>
                  <strong>{r.gmp}% → {r.actual}%</strong>
                </div>
              {/each}
            {/if}
          </div>
          <div class="rounded-xl p-3 bg-emerald-500/10 border border-emerald-500/25 space-y-1.5">
            <div class="font-black text-emerald-800 dark:text-emerald-300">Quiet &amp; Solid Winners</div>
            {#if quietWinners.length === 0}
              <p class="text-slate-600 dark:text-slate-400">Updates automatically as new IPOs list.</p>
            {:else}
              {#each quietWinners as r (r.name)}
                <div class="flex justify-between tabular-mono">
                  <span class="truncate">{r.name}</span>
                  <strong>{r.gmp}% → {r.actual}%</strong>
                </div>
              {/each}
            {/if}
          </div>
        </div>
      {:else}
        <p class="text-slate-600 dark:text-slate-400">Track record loads automatically from the live feed.</p>
      {/if}
    </section>
  {:else if subTab === 'wait'}
    <section class="glass-panel rounded-2xl p-4 sm:p-6 space-y-4 text-xs">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 class="text-base font-extrabold">Allotment Day Pulse — Calm Waiting Room</h3>
          <p class="text-slate-600 dark:text-slate-400 mt-0.5">Skip frantic F5 refreshing. Check official registrar links or play while you wait.</p>
        </div>

        <div class="rounded-2xl p-3 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222] space-y-2">
          <div class="flex items-center justify-between gap-2">
            <div>
              <h4 class="font-black">Registrar 1-Tap PAN Helper</h4>
              <p class="text-[10px] text-slate-500">Local browser memory only · never sent over the network</p>
            </div>
            <span class="text-[10px] tabular-mono text-slate-500">{maskedPan(panValue)}</span>
          </div>
          <div class="flex flex-wrap gap-2">
            <input
              type="text"
              maxlength="10"
              bind:value={panValue}
              placeholder="ABCDE1234F"
              class="flex-1 min-w-[140px] px-3 py-2 rounded-xl bg-white dark:bg-black border border-slate-300 dark:border-[#222222] uppercase tabular-mono"
            />
            <button type="button" onclick={savePan} class="px-3 py-2 rounded-xl bg-emerald-500 text-slate-950 font-black">Save Locally</button>
            <button type="button" onclick={copyPan} class="px-3 py-2 rounded-xl border border-slate-300 dark:border-[#222222] font-bold">Copy PAN</button>
            <button type="button" onclick={wipePan} class="px-3 py-2 rounded-xl text-rose-600 dark:text-rose-400 border border-rose-500/30 font-bold">Wipe PAN</button>
          </div>
          {#if panMsg}<p class="text-[10px] text-slate-600 dark:text-slate-400">{panMsg}</p>{/if}
        </div>
        {#if onOpenPlay}
          <button type="button" onclick={onOpenPlay} class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-500 text-slate-950 font-black cursor-pointer">
            <Gamepad2 class="w-4 h-4" /> Play While You Wait
          </button>
        {/if}
      </div>

      {#if pendingAllot.length > 0}
        <div class="space-y-2">
          {#each pendingAllot as ipo (ipo.name)}
            <div class="flex flex-wrap items-center justify-between gap-2 p-3 rounded-xl bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
              <div>
                <strong>{ipo.name}</strong>
                <div class="text-[10px] text-slate-600 dark:text-slate-400">{ipo.registrar || 'Registrar TBD'} · Allot {ipo.allotment_date || 'TBD'}</div>
              </div>
              {#if ipo.allotment_url}
                <a
                  href={ipo.allotment_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-emerald-500 text-slate-950 font-black"
                >
                  Official Status <ExternalLink class="w-3 h-3" />
                </a>
              {/if}
              <span class="px-2 py-0.5 rounded-full text-[10px] font-black border {ipo.allotment_status === 'Live' ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/35' : 'bg-amber-500/15 text-amber-800 dark:text-amber-300 border-amber-500/35'}">
                {ipo.allotment_status || 'Pending'}
              </span>
              {#if buildMandateTimeline(ipo)}
                <div class="w-full grid grid-cols-4 gap-1 text-[9px] text-center tabular-mono">
                  <div class="rounded-lg border border-slate-200 dark:border-[#222222] p-1.5"><strong>T+0 Close</strong><br />{buildMandateTimeline(ipo).close}</div>
                  <div class="rounded-lg border border-slate-200 dark:border-[#222222] p-1.5"><strong>T+1 Allot</strong><br />{buildMandateTimeline(ipo).allotment}</div>
                  <div class="rounded-lg border border-slate-200 dark:border-[#222222] p-1.5"><strong>T+2 Refund</strong><br />{buildMandateTimeline(ipo).refund}</div>
                  <div class="rounded-lg border border-slate-200 dark:border-[#222222] p-1.5"><strong>T+3 List</strong><br />{buildMandateTimeline(ipo).listing}</div>
                </div>
              {/if}
            </div>
          {/each}
        </div>
      {:else}
        <p class="text-slate-600 dark:text-slate-400">No allotments in queue right now.</p>
      {/if}

      <div class="flex flex-wrap gap-2">
        {#each REGISTRARS as r (r.label)}
          <a href={r.url} target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-1 px-3.5 py-2 rounded-xl bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222] font-bold hover:border-emerald-400">
            {r.label} <ExternalLink class="w-3 h-3" />
          </a>
        {/each}
      </div>
    </section>
  {:else if subTab === 'sync'}
    <section class="glass-panel rounded-2xl p-4 sm:p-6 space-y-4 text-xs">
      <div>
        <h3 class="text-base font-extrabold">Zero-Server Diary Sync</h3>
        <p class="text-slate-600 dark:text-slate-400 mt-0.5">Export a versioned sync payload or copy-paste it between devices. No server or account is used.</p>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div class="rounded-2xl p-3 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222] space-y-2">
          <strong>1. Export this device</strong>
          <button type="button" onclick={generateDiarySync} class="block px-3 py-2 rounded-xl bg-emerald-500 text-slate-950 font-black">Generate Sync String + QR</button>
          {#if syncString}
            <textarea readonly value={syncString} aria-label="Diary sync string" class="w-full min-h-24 px-3 py-2 rounded-xl bg-white dark:bg-black border border-slate-300 dark:border-[#222222] text-[9px] break-all"></textarea>
            <button type="button" onclick={copyDiarySync} class="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-[#222222] font-bold">Copy Sync String</button>
          {/if}
          {#if qrDataUrl}
            <img src={qrDataUrl} alt="Diary sync QR code" class="w-full max-w-[320px] mx-auto rounded-xl bg-white p-2" />
          {/if}
        </div>

        <div class="rounded-2xl p-3 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222] space-y-2">
          <strong>2. Import another device</strong>
          <textarea bind:value={syncImport} placeholder="Paste WLIPO1 sync string…" class="w-full min-h-24 px-3 py-2 rounded-xl bg-white dark:bg-black border border-slate-300 dark:border-[#222222] text-[9px] break-all"></textarea>
          <button type="button" onclick={previewDiarySync} class="px-3 py-2 rounded-xl border border-sky-500/40 text-sky-700 dark:text-sky-300 font-black">Preview Merge</button>
          {#if syncPreview}
            <div class="rounded-xl p-2.5 border border-emerald-500/25 bg-emerald-500/10">
              <strong>{syncPreview.newEntries.length} new entries found</strong>
              <div class="text-[10px] text-slate-600 dark:text-slate-400">{syncPreview.duplicateIds} duplicate(s) skipped. Existing diary entries are preserved.</div>
              <button type="button" onclick={mergeDiarySync} class="mt-2 px-3 py-1.5 rounded-lg bg-emerald-500 text-slate-950 font-black">Merge Safely</button>
            </div>
          {/if}
        </div>
      </div>
      {#if syncError}<p class="text-[10px] text-slate-600 dark:text-slate-400">{syncError}</p>{/if}
    </section>
  {:else if subTab === 'diary'}
    <section class="glass-panel rounded-2xl p-4 sm:p-6 space-y-4 text-xs">
      <div class="rounded-2xl p-3 bg-emerald-500/10 border border-emerald-500/25 space-y-1">
        <div class="flex items-center justify-between gap-2">
          <span class="text-[10px] font-black uppercase tracking-wider text-emerald-700 dark:text-emerald-300">Personal Bias Mirror</span>
          <span class="tabular-mono text-[10px] font-black text-slate-900 dark:text-slate-100">Discipline {disciplineLabel} · {biasMirror.dominantBias}</span>
        </div>
        <p class="text-[11px] text-slate-700 dark:text-slate-300">{biasMirror.insight}</p>
        <p class="text-[10px] text-slate-600 dark:text-slate-400"><strong>Habit:</strong> {biasMirror.suggestedHabit}</p>
        <p class="text-[9px] text-slate-500 dark:text-slate-400">{biasMirror.disclaimer}</p>
      </div>
      {#if behaviorPatterns.enoughData}
        <div class="grid grid-cols-2 sm:grid-cols-3 gap-2 text-[10px]">
          <div class="rounded-xl p-2.5 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
            <div class="text-slate-500">High-GMP applications</div>
            <strong>{behaviorPatterns.highGmpApplicationPct === null ? 'Unavailable' : `${behaviorPatterns.highGmpApplicationPct}%`}</strong>
          </div>
          <div class="rounded-xl p-2.5 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
            <div class="text-slate-500">High-QIB applications</div>
            <strong>{behaviorPatterns.highQibApplicationPct === null ? 'Unavailable' : `${behaviorPatterns.highQibApplicationPct}%`}</strong>
          </div>
          <div class="rounded-xl p-2.5 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
            <div class="text-slate-500">Mainboard / SME</div>
            <strong>{behaviorPatterns.mainboardPct ?? 'N/A'}% / {behaviorPatterns.smePct ?? 'N/A'}%</strong>
          </div>
          <div class="rounded-xl p-2.5 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
            <div class="text-slate-500">Allotment hit</div>
            <strong>{behaviorPatterns.allotmentHitRatePct}%</strong>
          </div>
          <div class="rounded-xl p-2.5 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
            <div class="text-slate-500">Avg applied listing</div>
            <strong>{behaviorPatterns.averageAppliedListingReturn === null ? 'Unavailable' : `${behaviorPatterns.averageAppliedListingReturn}%`}</strong>
          </div>
          <div class="rounded-xl p-2.5 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
            <div class="text-slate-500">Avg skipped listing</div>
            <strong>{behaviorPatterns.averageSkippedListingReturn === null ? 'Unavailable' : `${behaviorPatterns.averageSkippedListingReturn}%`}</strong>
          </div>
        </div>
      {:else}
        <p class="rounded-xl p-2.5 text-[10px] text-slate-600 dark:text-slate-400 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">{behaviorPatterns.summary}</p>
      {/if}
      <div class="rounded-2xl p-3 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222] space-y-2">
        <div class="flex items-center justify-between gap-2">
          <span class="text-[10px] font-black uppercase tracking-wider text-sky-700 dark:text-sky-400">Investor Readiness · {readiness.experienceLevel} ({readiness.level})</span>
          <span class="tabular-mono font-black text-xs">{readiness.score}/100</span>
        </div>
        <div class="h-1.5 rounded-full bg-slate-200 dark:bg-white/10 overflow-hidden">
          <div class="h-full rounded-full bg-sky-500 transition-all duration-300" style="width:{readiness.score}%"></div>
        </div>
        <div class="flex flex-wrap items-center justify-between gap-2 text-[10px] text-slate-600 dark:text-slate-400">
          <span>Learned {readiness.learnedCount}/{readiness.totalLearnTerms} terms · Next: <strong class="text-slate-900 dark:text-slate-100">{readiness.nextRecommendedTitle}</strong></span>
          <button type="button" onclick={() => (showDiag = !showDiag)} class="underline cursor-pointer">
            {showDiag ? 'Hide Diagnostics' : 'Self-Check Diagnostics'}
          </button>
        </div>
        {#if showDiag}
          <div class="pt-1.5 border-t border-slate-200 dark:border-[#222222] grid grid-cols-3 gap-2 text-[10px] tabular-mono">
            <div><span class="text-slate-500">Storage:</span> <strong>{readiness.storage.ok ? 'OK' : 'Blocked'}</strong></div>
            <div><span class="text-slate-500">Size:</span> <strong>{readiness.storage.usedKb} KB</strong></div>
            <div><span class="text-slate-500">Live IPOs:</span> <strong>{ipos.length}</strong></div>
          </div>
        {/if}
      </div>
      <div class="grid grid-cols-3 gap-2 text-center tabular-mono">
        <div class="rounded-xl p-2.5 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
          <div class="text-[9px] uppercase text-slate-600 dark:text-slate-400">Applied</div>
          <div class="text-base font-black">{summary.applied}</div>
        </div>
        <div class="rounded-xl p-2.5 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
          <div class="text-[9px] uppercase text-slate-600 dark:text-slate-400">Allotted</div>
          <div class="text-base font-black text-emerald-700 dark:text-emerald-400">{summary.allotted} ({summary.hitRatePct}%)</div>
        </div>
        <div class="rounded-xl p-2.5 bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
          <div class="text-[9px] uppercase text-slate-600 dark:text-slate-400">Net P&amp;L</div>
          <div class="text-base font-black {summary.netPnl >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-700 dark:text-rose-400'}">
            {summary.netPnl >= 0 ? '+' : ''}₹{summary.netPnl.toLocaleString('en-IN')}
          </div>
        </div>
      </div>

      <div class="rounded-xl p-3 bg-amber-500/10 border border-amber-500/25 flex flex-wrap items-center justify-between gap-2 text-[11px]">
        <div>
          <strong class="text-amber-800 dark:text-amber-300">{luck.badge}</strong>
          <span class="text-slate-700 dark:text-slate-300 ml-1.5">· Current miss streak: {luck.currentStreak} · Longest: {luck.longestStreak}</span>
          <div class="text-[10px] text-slate-600 dark:text-slate-400 mt-0.5">{luck.probNote}</div>
        </div>
      </div>

      <form onsubmit={(e) => { e.preventDefault(); addDiaryEntry(); }} class="grid grid-cols-2 sm:grid-cols-5 gap-2">
        <input
          bind:value={newName}
          list="live-ipo-names"
          placeholder="IPO name..."
          class="col-span-2 sm:col-span-2 px-3 py-2 rounded-xl bg-slate-100 dark:bg-[#121212] border border-slate-300 dark:border-[#222222]"
        />
        <datalist id="live-ipo-names">
          {#each ipos as i (i.name)}<option value={i.name}></option>{/each}
        </datalist>
        <input type="number" min="1" max="10" bind:value={newPans} aria-label="PANs applied" placeholder="PANs" class="px-2.5 py-2 rounded-xl bg-slate-100 dark:bg-[#121212] border border-slate-300 dark:border-[#222222]" />
        <input type="number" min="0" step="500" bind:value={newAmount} aria-label="Amount blocked" placeholder="₹ Blocked" class="px-2.5 py-2 rounded-xl bg-slate-100 dark:bg-[#121212] border border-slate-300 dark:border-[#222222]" />
        <button type="submit" class="inline-flex items-center justify-center gap-1 px-3 py-2 rounded-xl bg-emerald-500 text-slate-950 font-black cursor-pointer">
          <Plus class="w-3.5 h-3.5" /> Add
        </button>
      </form>

      <div class="flex flex-wrap items-center gap-2 text-[10px]">
        <button type="button" onclick={() => void shareOrDownloadWrapped(entries)} class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-500 text-slate-950 font-black cursor-pointer">
          <Share2 class="w-3 h-3" /> Generate My Wrapped
        </button>
        <button type="button" onclick={exportDiary} class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-100 dark:bg-[#121212] border border-slate-300 dark:border-[#222222] font-bold cursor-pointer">
          <Download class="w-3 h-3" /> Export JSON
        </button>
        <label class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-100 dark:bg-[#121212] border border-slate-300 dark:border-[#222222] font-bold cursor-pointer">
          <Upload class="w-3 h-3" /> Import JSON
          <input type="file" accept="application/json,.json" onchange={importDiary} class="hidden" />
        </label>
        {#if entries.length > 0}
          <button type="button" onclick={clearDiary} class="px-2.5 py-1.5 rounded-lg text-rose-600 dark:text-rose-400 font-bold cursor-pointer">Clear Data</button>
        {/if}
        {#if diaryMsg}<span class="text-emerald-600 dark:text-emerald-400 font-semibold">{diaryMsg}</span>{/if}
      </div>

      <div class="space-y-2">
        {#each entries as e (e.id)}
          <div class="flex flex-wrap items-center justify-between gap-2 p-3 rounded-xl bg-slate-100 dark:bg-[#121212] border border-slate-200 dark:border-[#222222]">
            <div class="min-w-0">
              <strong>{e.name}</strong>
              <div class="text-[10px] text-slate-600 dark:text-slate-400 tabular-mono">{e.pans} PAN · ₹{e.amountBlocked.toLocaleString('en-IN')} · {e.loggedAt}</div>
            </div>
            <div class="flex items-center gap-2">
              <select
                value={e.status}
                onchange={(ev) => updateStatus(e.id, (ev.currentTarget as HTMLSelectElement).value as DiaryStatus)}
                aria-label={`Status for ${e.name}`}
                class="px-2 py-1 rounded-lg bg-white dark:bg-black border border-slate-300 dark:border-[#222222] text-[10px] font-bold"
              >
                {#each STATUSES as s (s)}<option value={s}>{s}</option>{/each}
              </select>
              <button type="button" onclick={() => removeEntry(e.id)} aria-label="Remove entry" class="text-rose-500 cursor-pointer">
                <Trash2 class="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        {/each}
        {#if entries.length === 0}
          <p class="text-center text-slate-600 dark:text-slate-400 py-4">Stored strictly in your browser — log your first IPO above.</p>
        {/if}
      </div>
    </section>
  {/if}
</div>
