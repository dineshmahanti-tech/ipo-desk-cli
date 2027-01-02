<script lang="ts">
  /** Root dashboard shell for live IPO state, lazy routes, and user-controlled preferences. */
  import { onMount } from 'svelte';
  import { Activity, BookOpen, Calculator, Calendar, Copy, ExternalLink, Flame, Gamepad2, Info, X } from 'lucide-svelte';
  import { formatAgeIst, formatAgeMs, isEveningAllotmentIst, loadDeskBundle, validateSchemaVersion } from './lib/api';
  import { NTFY_TOPIC, NTFY_URL, getRefreshWorkerUrl } from './lib/config';
  import { finiteMetric, formatCurrencyMetric } from './lib/ipoMetrics';
  import { loadSavedLang, saveLang, t, type LangCode } from './lib/i18n';
  import { readStringArray, safeGetStorage, safeSetStorage, sanitizeAllStorage } from './utils/storageGuard';
  import { debugLog, safeErrorSummary } from './utils/debugLog';
  import type { AnalyticsPayload, DashboardPayload, DeskBundle, HealthPayload, HistorySnapshot, IpoEntry, MetaPayload, TrackRecordEntry } from './lib/types';
  import { REGISTRARS } from './lib/types';
  import HeaderBar from './lib/components/HeaderBar.svelte';
  import IpoCard from './lib/components/IpoCard.svelte';
  import IpoDrawer from './lib/components/IpoDrawer.svelte';
  import QuickCheckModal from './lib/components/QuickCheckModal.svelte';
  import VelocityChart from './lib/components/VelocityChart.svelte';
  import PortfolioPlanner from './lib/components/PortfolioPlanner.svelte';
  import AskCopilot from './lib/components/AskCopilot.svelte';
  import CommandPalette from './lib/components/CommandPalette.svelte';
  import RouteErrorBoundary from './lib/components/RouteErrorBoundary.svelte';

  type Tab = 'live' | 'upcoming' | 'allot' | 'track' | 'compare' | 'apps';

  const KPI_TIPS: Record<string, string> = {
    open: 'Number of Mainboard & SME IPOs currently accepting bids today.',
    closing: 'IPOs whose final bidding window closes today (~5:00 PM IST).',
    allot: 'Closed IPOs awaiting registrar allotment results or refund updates.',
    hit: 'Share of past tracked IPOs where our verdict matched the actual listing outcome.',
    gmpErr: 'Average gap between pre-listing grey market premium (GMP) and actual listing gain.',
    mood: 'Overall primary-market sentiment based on recent listings, QIB demand, and GMP stability.'
  };

  let dark = $state(true);
  let lang = $state<LangCode>(loadSavedLang());
  let paletteOpen = $state(false);
  let fatalError = $state<string | null>(null);
  let loading = $state(true);
  let errorMsg = $state('');
  let tab = $state<Tab>('live');
  let boardFilter = $state<'all' | 'mainboard' | 'sme'>('all');
  let search = $state('');

  let data = $state<DashboardPayload | null>(null);
  let meta = $state<MetaPayload | null>(null);
  let history = $state<HistorySnapshot[]>([]);
  let analytics = $state<AnalyticsPayload | null>(null);
  let health = $state<HealthPayload | null>(null);
  let trackRecord = $state<TrackRecordEntry[]>([]);
  let freshness = $state<DeskBundle['freshness']>({ status: 'offline', fetchedAt: null, source: null });
  let refreshWarn = $state('');
  let nowMs = $state(Date.now());
  let activeTip = $state<string | null>(null);
  let copiedTopic = $state(false);
  let waCode = $state('+91');
  let waPhone = $state('');
  let waBusy = $state(false);
  let waStatus = $state<{ ok: boolean; text: string } | null>(null);

  let selectedIpo = $state<IpoEntry | null>(null);
  let quickCheckIpo = $state<IpoEntry | null>(null);
  let alertsOpen = $state(false);
  let infoModal = $state<'methodology' | 'privacy' | null>(null);
  let showPlay = $state(typeof window !== 'undefined' && window.location.pathname === '/play');
  let showLearn = $state(typeof window !== 'undefined' && window.location.pathname === '/learn');
  let showTools = $state(typeof window !== 'undefined' && window.location.pathname === '/tools');
  let PlayPageComp = $state<typeof import('./lib/components/PlayPage.svelte').default | null>(null);
  let LearnPageComp = $state<typeof import('./lib/components/LearnPage.svelte').default | null>(null);
  let ToolsPageComp = $state<typeof import('./lib/components/ToolsPage.svelte').default | null>(null);
  let DiagnosticsDrawerComp = $state<typeof import('./lib/components/DiagnosticsDrawer.svelte').default | null>(null);
  let showDiagnostics = $state(false);
  let feedFreshness = $state<DeskBundle['feedFreshness']>({});
  let routeLoadError = $state<{ route: 'Play' | 'Learn' | 'Tools'; summary: string } | null>(null);

  function recordRouteLoadFailure(route: 'Play' | 'Learn' | 'Tools', error: unknown) {
    const summary = safeErrorSummary(error);
    routeLoadError = { route, summary };
    debugLog.error('route.chunk_load_failed', { route, summary });
  }

  async function ensurePlayPage() {
    try {
      if (!PlayPageComp) PlayPageComp = (await import('./lib/components/PlayPage.svelte')).default;
      if (routeLoadError?.route === 'Play') routeLoadError = null;
    } catch (error) {
      recordRouteLoadFailure('Play', error);
    }
  }

  async function ensureLearnPage() {
    try {
      if (!LearnPageComp) LearnPageComp = (await import('./lib/components/LearnPage.svelte')).default;
      if (routeLoadError?.route === 'Learn') routeLoadError = null;
    } catch (error) {
      recordRouteLoadFailure('Learn', error);
    }
  }

  async function ensureToolsPage() {
    try {
      if (!ToolsPageComp) ToolsPageComp = (await import('./lib/components/ToolsPage.svelte')).default;
      if (routeLoadError?.route === 'Tools') routeLoadError = null;
    } catch (error) {
      recordRouteLoadFailure('Tools', error);
    }
  }

  function withViewTransition(fn: () => void) {
    const doc = document as Document & { startViewTransition?: (cb: () => void) => void };
    if (typeof doc.startViewTransition === 'function' && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      try {
        doc.startViewTransition(fn);
        return;
      } catch {
        // Fallback to direct state swap.
      }
    }
    fn();
  }

  function changeLang(next: LangCode) {
    lang = next;
    saveLang(next);
    debugLog.info('language.changed', { language: next });
  }

  async function openPlay() {
    debugLog.info('route.navigation', { route: 'Play', from: window.location.pathname });
    withViewTransition(() => {
      showLearn = false;
      showTools = false;
      showPlay = true;
    });
    if (typeof window !== 'undefined' && window.location.pathname !== '/play') {
      window.history.pushState({}, '', '/play');
    }
    await ensurePlayPage();
  }

  function closePlay() {
    debugLog.info('route.navigation', { route: 'Home', from: 'Play' });
    withViewTransition(() => { showPlay = false; });
    if (typeof window !== 'undefined' && window.location.pathname === '/play') {
      window.history.pushState({}, '', '/');
    }
  }

  async function openLearn(hash = '') {
    debugLog.info('route.navigation', { route: 'Learn', from: window.location.pathname });
    withViewTransition(() => {
      showPlay = false;
      showTools = false;
      showLearn = true;
    });
    const targetUrl = hash ? `/learn#${hash}` : '/learn';
    if (typeof window !== 'undefined') {
      window.history.pushState({}, '', targetUrl);
    }
    await ensureLearnPage();
  }

  function closeLearn() {
    debugLog.info('route.navigation', { route: 'Home', from: 'Learn' });
    withViewTransition(() => { showLearn = false; });
    if (typeof window !== 'undefined' && window.location.pathname === '/learn') {
      window.history.pushState({}, '', '/');
    }
  }

  async function openTools() {
    debugLog.info('route.navigation', { route: 'Tools', from: window.location.pathname });
    withViewTransition(() => {
      showPlay = false;
      showLearn = false;
      showTools = true;
    });
    if (typeof window !== 'undefined' && window.location.pathname !== '/tools') {
      window.history.pushState({}, '', '/tools');
    }
    await ensureToolsPage();
  }

  function closeTools() {
    debugLog.info('route.navigation', { route: 'Home', from: 'Tools' });
    withViewTransition(() => { showTools = false; });
    if (typeof window !== 'undefined' && window.location.pathname === '/tools') {
      window.history.pushState({}, '', '/');
    }
  }

  let tracked = $state<string[]>([]);
  let compared = $state<string[]>([]);
  let lastBundleKey = '';

  const ageInfo = $derived(formatAgeIst(data?.last_updated_ist, nowMs));
  const cacheAgeLabel = $derived(formatAgeMs(freshness.fetchedAt, nowMs));
  const reasoningSnapshotStatus = $derived(
    data?.fetch_status === 'failed'
      ? 'offline'
      : data?.fetch_status === 'partial'
        ? 'partial'
        : freshness.status
  );
  const schemaWarn = $derived(data ? validateSchemaVersion(data) : null);
  const eveningBoost = $derived(isEveningAllotmentIst());

  const openIpos = $derived(
    (data?.ipos || [])
      .filter((i) => ['open', 'closing_today'].includes(i.lifecycle_stage || ''))
      .filter((i) => boardFilter === 'all' || (boardFilter === 'sme' ? i.is_sme : !i.is_sme))
      .filter((i) => !search.trim() || i.name.toLowerCase().includes(search.toLowerCase()))
  );

  const closedIpos = $derived(
    (data?.ipos || [])
      .filter((i) => ['allotment_pending', 'allotment_out'].includes(i.lifecycle_stage || ''))
      .filter((i) => boardFilter === 'all' || (boardFilter === 'sme' ? i.is_sme : !i.is_sme))
      .filter((i) => !search.trim() || i.name.toLowerCase().includes(search.toLowerCase()))
  );

  const upcomingIpos = $derived((data?.ipos || []).filter((i) => i.lifecycle_stage === 'upcoming'));
  const comparedItems = $derived(compared.map((n) => (data?.ipos || []).find((i) => i.name === n)).filter(Boolean) as IpoEntry[]);
  const bestCompareEv = $derived.by(() => {
    const values = comparedItems.map((item) => finiteMetric(item.ev_per_pan)).filter((value): value is number => value !== null);
    return values.length ? Math.max(...values) : null;
  });
  const comparisonRows: [string, (i: IpoEntry) => string][] = [
    ['Board', (i) => (i.is_sme ? 'SME' : 'Mainboard')],
    ['Verdict', (i) => i.verdict],
    ['Score', (i) => i.score_out_of_5 || 'Unavailable'],
    ['Lot Cost', (i) => i.lot_cost || 'N/A'],
    ['GMP', (i) => i.gmp_text || 'Unavailable'],
    ['Total Sub', (i) => i.sub_total || 'Unavailable'],
    ['EV / PAN', (i) => formatCurrencyMetric(i.ev_per_pan)]
  ];

  const kpiCards = $derived([
    { id: 'open', label: 'Open Now', value: String(data?.summary?.open_count ?? '—'), cls: '', align: 'left' },
    { id: 'closing', label: 'Closing Today', value: String(data?.summary?.closing_today_count ?? '—'), cls: 'text-amber-700 dark:text-amber-400', align: 'right' },
    { id: 'allot', label: 'Allotment Queue', value: String(data?.summary?.allotment_count ?? '—'), cls: 'text-sky-700 dark:text-sky-400', align: 'left' },
    {
      id: 'hit',
      label: 'Model Hit Rate',
      value: typeof (analytics?.hit_rate_pct ?? data?.summary?.track_record?.hit_rate_pct) === 'number'
        ? `${analytics?.hit_rate_pct ?? data?.summary?.track_record?.hit_rate_pct}%`
        : 'Unavailable',
      cls: 'text-emerald-700 dark:text-emerald-400',
      align: 'right'
    },
    {
      id: 'gmpErr',
      label: 'GMP Error',
      value: typeof analytics?.avg_gmp_error_pct === 'number' ? `±${analytics.avg_gmp_error_pct}%` : 'N/A',
      cls: 'text-amber-700 dark:text-amber-400',
      align: 'left'
    },
    { id: 'mood', label: 'Market Mood', value: data?.market_mood || 'Unavailable', cls: 'text-xs truncate', align: 'right' }
  ]);

  function toggleTheme() {
    dark = !dark;
    document.documentElement.classList.toggle('dark', dark);
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    safeSetStorage('weloveipo_theme', dark ? 'dark' : 'light');
    debugLog.info('theme.changed', { mode: dark ? 'dark' : 'light' });
  }

  function toggleTrack(name: string) {
    tracked = tracked.includes(name) ? tracked.filter((n) => n !== name) : [...tracked, name];
    safeSetStorage('tracked_ipos', JSON.stringify(tracked));
  }

  function toggleCompare(name: string) {
    if (compared.includes(name)) {
      compared = compared.filter((n) => n !== name);
    } else if (compared.length < 3) {
      compared = [...compared, name];
    }
    safeSetStorage('compare_ipos', JSON.stringify(compared));
  }

  function gainBarWidth(actualGain: string | undefined): number {
    const n = parseFloat(String(actualGain || '0').replace(/[^0-9.-]/g, '')) || 0;
    return Math.min(100, Math.max(6, Math.abs(n)));
  }

  function copyNtfyTopic() {
    navigator.clipboard?.writeText(NTFY_TOPIC).then(() => {
      copiedTopic = true;
      setTimeout(() => (copiedTopic = false), 1800);
    });
  }

  async function submitWhatsapp() {
    const digits = waPhone.replace(/\D/g, '');
    if (digits.length < 7 || digits.length > 14) {
      debugLog.debug('form.validation_failed', { form: 'whatsapp_alerts', reason: 'phone_length' });
      waStatus = { ok: false, text: 'Please enter a valid mobile number.' };
      return;
    }
    const phone = `${waCode}${digits}`;
    waBusy = true;
    waStatus = null;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      const resp = await fetch(`${getRefreshWorkerUrl()}/subscribe-whatsapp`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ phone }),
        signal: controller.signal
      });
      const res = (await resp.json().catch(() => ({}))) as {
        ok?: boolean;
        status?: string;
        confirmation_sent?: boolean;
        error?: string;
      };
      if (resp.ok && res.ok) {
        debugLog.info('form.whatsapp_subscription_updated', { status: res.status || 'accepted' });
        waStatus = {
          ok: true,
          text: res.confirmation_sent
            ? 'Subscribed! Check your WhatsApp for a welcome message.'
            : res.status === 'already_subscribed'
              ? 'You are already subscribed to WhatsApp alerts.'
              : 'Subscribed! You will receive Day-3 & allotment WhatsApp alerts.'
        };
      } else {
        debugLog.warn('form.whatsapp_subscription_rejected', { status: resp.status });
        waStatus = { ok: false, text: res.error || 'Could not update subscription right now.' };
      }
    } catch (error) {
      debugLog.warn('form.whatsapp_subscription_failed', {
        reason: error instanceof Error && error.name === 'AbortError' ? 'timeout' : 'network'
      });
      waStatus = { ok: false, text: 'Network error — please try again shortly.' };
    } finally {
      clearTimeout(timeout);
      waBusy = false;
    }
  }

  async function refresh() {
    if (!data) loading = true;
    errorMsg = '';
    try {
      const b = await loadDeskBundle();
      const feedStates = Object.entries(b.feedFreshness).map(([name, feed]) => `${name}:${feed.status}`).join('|');
      const nextKey = [
        b.data.last_updated_ist || '',
        b.data.generated_at_ist || '',
        b.data.status || '',
        b.data.fetch_status || '',
        b.data.ipos.length,
        b.meta?.last_run_ist || '',
        b.health?.updated_at_ist || '',
        b.history.length,
        feedStates
      ].join('|');
      nowMs = Date.now();
      freshness = b.freshness;
      feedFreshness = b.feedFreshness;
      const fallbackFeeds = Object.entries(b.feedFreshness)
        .filter(([, feed]) => feed.status !== 'live')
        .map(([name]) => name.replace('.json', ''));
      const freshnessMessage = b.freshness.status === 'offline'
        ? 'Offline snapshot — showing the last verified IPO data.'
        : b.freshness.status === 'cached'
          ? 'Cached feed — showing the last verified response.'
          : '';
      refreshWarn = fallbackFeeds.length
        ? `${freshnessMessage || 'Some feeds are using saved data.'} Cached or unavailable: ${fallbackFeeds.join(', ')}.`
        : freshnessMessage;
      // Skip full-tree re-render when polled JSON is identical to what is already mounted.
      if (nextKey !== lastBundleKey) {
        lastBundleKey = nextKey;
        data = b.data;
        meta = b.meta;
        history = b.history;
        analytics = b.analytics;
        health = b.health;
        trackRecord = b.trackRecord || [];
        if (selectedIpo) {
          const fresh = b.data.ipos.find((x) => x.name === selectedIpo?.name);
          if (fresh) selectedIpo = fresh;
        }
      }
    } catch (e) {
      debugLog.warn('feed.refresh_failed', { summary: safeErrorSummary(e) });
      if (data) {
        refreshWarn = 'Data refreshing — showing last verified snapshot.';
        freshness = { ...freshness, status: 'offline' };
      } else {
        errorMsg = e instanceof Error ? e.message : 'Unable to reach live IPO feed right now.';
      }
    } finally {
      loading = false;
    }
  }

  onMount(() => {
    sanitizeAllStorage();
    const savedTheme = safeGetStorage('weloveipo_theme');
    dark = savedTheme !== 'light';
    document.documentElement.classList.toggle('dark', dark);
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    tracked = readStringArray('tracked_ipos', 40);
    compared = readStringArray('compare_ipos', 3);
    showDiagnostics = new URLSearchParams(window.location.search).get('debug') === '1'
      || safeGetStorage('wli_debug') === '1';
    if (showDiagnostics) {
      import('./lib/components/DiagnosticsDrawer.svelte')
        .then((module) => (DiagnosticsDrawerComp = module.default))
        .catch((error: unknown) => {
          debugLog.error('diagnostics.chunk_load_failed', { summary: safeErrorSummary(error) });
        });
    }

    const onRuntimeErr = (ev: ErrorEvent) => {
      if (ev.message && !ev.message.includes('ResizeObserver')) {
        debugLog.error('runtime.error', { summary: safeErrorSummary(ev.message) });
        fatalError = 'An unexpected interface error occurred. Your saved data is safe.';
      }
    };
    const onUnhandledRej = () => {
      debugLog.error('runtime.unhandled_rejection');
      refreshWarn = 'A background request failed — showing last verified data.';
    };
    window.addEventListener('error', onRuntimeErr);
    window.addEventListener('unhandledrejection', onUnhandledRej);

    refresh();
    const timer = setInterval(refresh, 300000);
    const clock = setInterval(() => (nowMs = Date.now()), 60000);

    const onVis = () => {
      if (document.visibilityState === 'visible') {
        nowMs = Date.now();
        refresh();
      }
    };
    const onOnline = () => refresh();
    const onKey = (e: KeyboardEvent) => {
      // Why: Keep palette and dismissal shortcuts consistent without hijacking ordinary typing.
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        paletteOpen = !paletteOpen;
        return;
      }
      if (e.key === 'Escape') {
        activeTip = null;
        selectedIpo = null;
        quickCheckIpo = null;
        paletteOpen = false;
        alertsOpen = false;
        infoModal = null;
      }
    };
    const onDocClick = (e: MouseEvent) => {
      const target = e.target as HTMLElement | null;
      if (!target?.closest('[data-kpi-card]')) {
        activeTip = null;
      }
    };
    if (showPlay) void ensurePlayPage();
    if (showLearn) void ensureLearnPage();
    if (showTools) void ensureToolsPage();
    const onPopState = () => {
      const isPlay = window.location.pathname === '/play';
      const isLearn = window.location.pathname === '/learn';
      const isTools = window.location.pathname === '/tools';
      showPlay = isPlay;
      showLearn = isLearn;
      showTools = isTools;
      const route = isPlay ? 'Play' : isLearn ? 'Learn' : isTools ? 'Tools' : 'Home';
      debugLog.info('route.history_navigation', { route });
      if (isPlay) void ensurePlayPage();
      if (isLearn) void ensureLearnPage();
      if (isTools) void ensureToolsPage();
    };
    window.addEventListener('popstate', onPopState);
    document.addEventListener('visibilitychange', onVis);
    document.addEventListener('click', onDocClick);
    window.addEventListener('online', onOnline);
    window.addEventListener('keydown', onKey);
    return () => {
      clearInterval(timer);
      clearInterval(clock);
      window.removeEventListener('popstate', onPopState);
      document.removeEventListener('visibilitychange', onVis);
      document.removeEventListener('click', onDocClick);
      window.removeEventListener('online', onOnline);
      window.removeEventListener('keydown', onKey);
      window.removeEventListener('error', onRuntimeErr);
      window.removeEventListener('unhandledrejection', onUnhandledRej);
    };
  });
</script>

{#if fatalError}
  <div class="min-h-screen bg-black text-slate-100 flex items-center justify-center p-4">
    <div class="max-w-sm w-full rounded-3xl bg-[#0b0b0b] border border-[#222222] p-6 text-center space-y-3">
      <div class="text-xs font-black uppercase tracking-wider text-rose-400">Self-Healing Recovery</div>
      <h1 class="text-lg font-extrabold">WeLoveIPO hit a snag</h1>
      <p class="text-xs text-slate-400 leading-relaxed">{fatalError}</p>
      <div class="flex items-center justify-center gap-2 pt-2">
        <button
          type="button"
          onclick={() => { fatalError = null; refresh(); }}
          class="px-4 py-2 rounded-xl bg-emerald-500 text-slate-950 text-xs font-black cursor-pointer"
        >
          Retry
        </button>
        <button
          type="button"
          onclick={() => { sanitizeAllStorage(); window.location.reload(); }}
          class="px-4 py-2 rounded-xl bg-white/10 text-slate-200 text-xs font-bold cursor-pointer"
        >
          Repair &amp; Reload
        </button>
      </div>
    </div>
  </div>
{/if}

<a
  href="#main-content"
  class="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[100] focus:px-3 focus:py-2 focus:rounded-lg focus:bg-emerald-500 focus:text-slate-950 focus:font-bold focus:text-xs"
>
  Skip to content
</a>

<div class="w-full max-w-6xl mx-auto px-3 sm:px-4 py-3 sm:py-5 pb-24 lg:pb-10 min-w-0">
  <HeaderBar
    {dark}
    {lang}
    ageLabel={ageInfo.label}
    {cacheAgeLabel}
    ageLevel={ageInfo.level}
    updatedIst={data?.last_updated_ist || ''}
    freshness={freshness.status}
    degraded={Boolean(health && (health.degraded_count ?? 0) > 0)}
    onToggleTheme={toggleTheme}
    onOpenAlerts={() => (alertsOpen = true)}
    onOpenPalette={() => (paletteOpen = true)}
    onChangeLang={changeLang}
  />

  {#if refreshWarn}
    <div class="glass-panel rounded-xl px-3.5 py-2 mb-3 text-xs text-amber-300 border border-amber-500/30 bg-amber-500/10 flex items-center justify-between gap-2">
      <span>{refreshWarn}</span>
      <button type="button" onclick={refresh} class="underline font-bold cursor-pointer">Retry</button>
    </div>
  {/if}

  {#if schemaWarn}
    <div class="glass-panel rounded-xl px-3.5 py-2 mb-3 text-xs text-amber-300 border border-amber-500/30 bg-amber-500/10">
      ⚠️ {schemaWarn}
    </div>
  {/if}

  {#if health && (health.degraded_count ?? 0) > 0}
    <div class="glass-panel rounded-xl px-3.5 py-2 mb-3 text-xs text-amber-300 border border-amber-500/30 bg-amber-500/10">
      One or more live sources used a fallback ({(health.sources || []).filter((s) => s.stale_source || s.fallback_used).map((s) => s.source).join(', ')}). Showing last verified data.
    </div>
  {/if}

  <!-- KPI Strip with accessible hover/focus/tap tooltips (reserved min-height prevents CLS) -->
  <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 mb-4 text-xs min-h-[168px] sm:min-h-[110px] lg:min-h-[56px]">
    {#each kpiCards as k (k.id)}
      <button
        type="button"
        data-kpi-card={k.id}
        aria-describedby={`kpi-tip-${k.id}`}
        onclick={() => (activeTip = activeTip === k.id ? null : k.id)}
        onmouseenter={() => (activeTip = k.id)}
        onmouseleave={() => { if (activeTip === k.id) activeTip = null; }}
        onfocus={() => (activeTip = k.id)}
        onblur={() => { if (activeTip === k.id) activeTip = null; }}
        class="group relative text-left glass-panel rounded-xl p-2.5 cursor-help focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 pill-ease"
      >
        <div class="flex items-center justify-between gap-1">
          <span class="text-[10px] text-slate-600 dark:text-slate-300 truncate">{k.label}</span>
          <Info class="w-3 h-3 text-slate-400/80 shrink-0" />
        </div>
        <div class="tabular-mono text-sm font-black mt-0.5 {k.cls}">{k.value}</div>
        {#if activeTip === k.id}
          <div
            id={`kpi-tip-${k.id}`}
            role="tooltip"
            class="absolute z-40 top-full mt-1.5 {k.align === 'right' ? 'right-0' : 'left-0'} lg:left-1/2 lg:-translate-x-1/2 w-[min(220px,calc(100vw-2rem))] rounded-xl px-3 py-2 text-[11px] font-medium leading-snug bg-slate-900 text-slate-100 dark:bg-slate-100 dark:text-slate-900 shadow-xl border border-slate-700/60 dark:border-slate-300 pointer-events-none"
          >
            {KPI_TIPS[k.id]}
          </div>
        {/if}
      </button>
    {/each}
  </div>

  <!-- Desktop Nav -->
  <nav aria-label="Primary navigation" class="hidden lg:flex items-center gap-1.5 mb-4 text-xs font-bold">
    {#each [
      ['live', t(lang, 'nav_live')],
      ['upcoming', t(lang, 'nav_upcoming')],
      ['allot', t(lang, 'nav_allot')],
      ['track', t(lang, 'nav_track')],
      ['compare', `${t(lang, 'nav_compare')} (${compared.length})`],
      ['apps', t(lang, 'nav_saved')]
    ] as [id, label]}
      <button
        type="button"
        onclick={() => { closePlay(); closeLearn(); closeTools(); tab = id as Tab; }}
        class="px-3.5 py-2 rounded-xl pill-ease cursor-pointer {!showPlay && !showLearn && !showTools && tab === id ? 'bg-emerald-500 text-slate-950' : 'glass-panel hover:border-emerald-400/50'}"
      >
        {label}
      </button>
    {/each}
    <button
      type="button"
      onclick={openTools}
      class="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl pill-ease cursor-pointer {showTools ? 'bg-emerald-500 text-slate-950' : 'glass-panel hover:border-emerald-400/50'}"
    >
      <Calculator class="w-3.5 h-3.5" /> {t(lang, 'nav_tools')}
    </button>
    <button
      type="button"
      onclick={() => openLearn()}
      class="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl pill-ease cursor-pointer {showLearn ? 'bg-emerald-500 text-slate-950' : 'glass-panel hover:border-emerald-400/50'}"
    >
      <BookOpen class="w-3.5 h-3.5" /> {t(lang, 'nav_learn')}
    </button>
    <button
      type="button"
      onclick={openPlay}
      class="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl pill-ease cursor-pointer {showPlay ? 'bg-emerald-500 text-slate-950' : 'glass-panel hover:border-emerald-400/50'}"
    >
      <Gamepad2 class="w-3.5 h-3.5" /> {t(lang, 'nav_play')}
    </button>
  </nav>

  <main id="main-content">
  {#if showPlay}
    <RouteErrorBoundary route="Play" loadError={routeLoadError?.route === 'Play' ? routeLoadError.summary : null}>
      {#if PlayPageComp}
        <PlayPageComp onExit={closePlay} onOpenLearn={openLearn} />
      {:else if routeLoadError?.route !== 'Play'}
        <div class="glass-panel rounded-2xl p-8 text-center text-xs text-slate-400 animate-pulse">Loading IPO Runner…</div>
      {/if}
    </RouteErrorBoundary>
  {:else if showLearn}
    <RouteErrorBoundary route="Learn" loadError={routeLoadError?.route === 'Learn' ? routeLoadError.summary : null}>
      {#if LearnPageComp}
        <LearnPageComp {lang} {trackRecord} onExit={closeLearn} onOpenPlay={openPlay} />
      {:else if routeLoadError?.route !== 'Learn'}
        <div class="glass-panel rounded-2xl p-8 text-center text-xs text-slate-400 animate-pulse">Loading IPO Learn Hub…</div>
      {/if}
    </RouteErrorBoundary>
  {:else if showTools}
    <RouteErrorBoundary route="Tools" loadError={routeLoadError?.route === 'Tools' ? routeLoadError.summary : null}>
      {#if ToolsPageComp}
        <ToolsPageComp ipos={data?.ipos || []} {trackRecord} onExit={closeTools} onOpenPlay={openPlay} />
      {:else if routeLoadError?.route !== 'Tools'}
        <div class="glass-panel rounded-2xl p-8 text-center text-xs text-slate-400 animate-pulse">Loading IPO Tools…</div>
      {/if}
    </RouteErrorBoundary>

    {#if showDiagnostics && DiagnosticsDrawerComp}
      <DiagnosticsDrawerComp {feedFreshness} />
    {/if}
  {:else if loading && !data}
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {#each [1, 2, 3] as _}
        <div class="glass-panel rounded-2xl h-48 animate-pulse"></div>
      {/each}
    </div>
  {:else if errorMsg && !data}
    <div class="glass-panel rounded-2xl p-6 text-center text-rose-400 text-sm space-y-2">
      <div>{errorMsg}</div>
      <button type="button" onclick={refresh} class="px-3.5 py-1.5 rounded-xl bg-emerald-500 text-slate-950 text-xs font-bold cursor-pointer">Try Again</button>
    </div>
  {:else if tab === 'live'}
    <div class="tab-panel space-y-4">
      <div class="flex flex-wrap items-center gap-2 text-xs">
        <input
          bind:value={search}
          aria-label="Filter IPOs by name"
          placeholder="Filter IPOs..."
          class="flex-1 min-w-[160px] glass-panel rounded-xl px-3.5 py-2 outline-none focus:border-emerald-400/60"
        />
        {#each [['all', 'All'], ['mainboard', 'Mainboard'], ['sme', 'SME']] as [b, lbl]}
          <button
            type="button"
            onclick={() => (boardFilter = b as typeof boardFilter)}
            class="px-3 py-2 rounded-xl font-bold pill-ease cursor-pointer {boardFilter === b ? 'bg-emerald-500 text-slate-950' : 'glass-panel'}"
          >
            {lbl}
          </button>
        {/each}
      </div>

      {#if openIpos.length > 0}
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {#each openIpos as ipo (ipo.name)}
            <IpoCard
              {ipo}
              {lang}
              snapshotUpdatedIst={data?.last_updated_ist || ''}
              snapshotStatus={reasoningSnapshotStatus}
              snapshotNowMs={nowMs}
              isTracked={tracked.includes(ipo.name)}
              isCompared={compared.includes(ipo.name)}
              onOpen={(x) => (selectedIpo = x)}
              onToggleTrack={toggleTrack}
              onToggleCompare={toggleCompare}
              onQuickCheck={(x) => (quickCheckIpo = x)}
              onOpenLearn={openLearn}
            />
          {/each}
        </div>
      {:else}
        <div class="glass-panel rounded-xl px-3.5 py-2.5 text-xs text-slate-600 dark:text-slate-300 text-center">
          No {boardFilter === 'all' ? '' : boardFilter === 'sme' ? 'SME ' : 'Mainboard '}IPOs open right now — showing <strong class="text-slate-900 dark:text-slate-100">{closedIpos.length}</strong> awaiting allotment below.
        </div>
      {/if}

      {#if closedIpos.length > 0}
        <div class="space-y-3">
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-extrabold tracking-tight">Recently Closed · Awaiting Allotment</h2>
            <span class="text-[11px] font-bold px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-800 dark:text-amber-300 border border-amber-500/35">{closedIpos.length} closed</span>
          </div>
          <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {#each closedIpos as ipo (ipo.name)}
              <IpoCard
                {ipo}
                {lang}
                snapshotUpdatedIst={data?.last_updated_ist || ''}
                snapshotStatus={reasoningSnapshotStatus}
                snapshotNowMs={nowMs}
                isClosed={true}
                isTracked={tracked.includes(ipo.name)}
                isCompared={compared.includes(ipo.name)}
                onOpen={(x) => (selectedIpo = x)}
                onToggleTrack={toggleTrack}
                onToggleCompare={toggleCompare}
                onQuickCheck={(x) => (quickCheckIpo = x)}
                onOpenLearn={openLearn}
              />
            {/each}
          </div>
        </div>
      {/if}

      <VelocityChart {history} ipos={data?.ipos || []} {dark} />
    </div>
  {:else if tab === 'upcoming'}
    <div class="tab-panel glass-panel rounded-2xl p-5">
      <h2 class="text-base font-extrabold mb-3">Upcoming IPO Pipeline</h2>
      {#if upcomingIpos.length === 0}
        <p class="text-xs text-slate-400">No upcoming IPOs discovered yet — checks automatically on every sync.</p>
      {:else}
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {#each upcomingIpos as ipo (ipo.name)}
            <IpoCard
              {ipo}
              snapshotUpdatedIst={data?.last_updated_ist || ''}
              snapshotStatus={reasoningSnapshotStatus}
              snapshotNowMs={nowMs}
              onOpen={(x) => (selectedIpo = x)}
              onToggleTrack={toggleTrack}
              onToggleCompare={toggleCompare}
            />
          {/each}
        </div>
      {/if}
    </div>
  {:else if tab === 'allot'}
    <div class="tab-panel glass-panel rounded-2xl p-5 space-y-3">
      <div class="flex items-center justify-between flex-wrap gap-2">
        <h2 class="text-base font-extrabold">AllotHub — Direct Registrar Directories</h2>
        {#if eveningBoost}
          <span class="text-[10px] font-black uppercase px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30">Evening Window (≥ 6 PM IST)</span>
        {/if}
      </div>
      {#if closedIpos.length > 0}
        <div class="space-y-2 text-xs">
          {#each closedIpos as ipo (ipo.name)}
        <div class="rounded-xl p-3 border {eveningBoost ? 'border-amber-400/50 bg-amber-500/10' : 'border-slate-200 dark:border-white/10 bg-slate-100/70 dark:bg-white/[0.03]'} flex flex-wrap items-center justify-between gap-2">
              <div><strong>{ipo.name}</strong> · <span class="text-slate-600 dark:text-slate-400">{ipo.registrar || 'Registrar TBD'} · Allot {ipo.allotment_date || 'TBD'}</span></div>
              <button type="button" onclick={() => (selectedIpo = ipo)} class="px-2.5 py-1 rounded-lg bg-amber-400 text-slate-950 font-bold cursor-pointer">Open Links</button>
            </div>
          {/each}
        </div>
      {/if}
      <div class="flex flex-wrap gap-2 text-xs">
        {#each REGISTRARS as r (r.label)}
          <a href={r.url} target="_blank" rel="noopener noreferrer" class="px-3.5 py-2 rounded-xl bg-slate-100 dark:bg-white/5 border border-slate-200 dark:border-white/10 font-bold hover:border-emerald-400">
            {r.label} ↗
          </a>
        {/each}
      </div>
    </div>
  {:else if tab === 'track'}
    <div class="tab-panel space-y-4">
      {#if analytics?.calibration_note}
        <div class="glass-panel rounded-2xl p-4 text-xs text-emerald-300 border-l-4 border-l-emerald-500">
          {analytics.calibration_note}
        </div>
      {/if}
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {#each data?.recent_listings || [] as r (r.name)}
          <div class="glass-panel rounded-2xl p-4 text-xs space-y-2">
            <div class="font-extrabold">{r.name}</div>
            <div class="text-slate-400">{r.date || ''} · Call: <strong class="text-slate-200">{r.previous_verdict || ''}</strong></div>
            <div class="tabular-mono">Issue {r.issue_price} → List {r.listing_price}</div>
            <div class="h-1.5 rounded-full bg-white/10 overflow-hidden">
              <div
                class="h-full rounded-full {r.good ? 'bg-emerald-500' : 'bg-rose-500'}"
                style="width:{gainBarWidth(r.actual_gain)}%"
              ></div>
            </div>
            <div class="tabular-mono font-bold {r.good ? 'text-emerald-400' : 'text-rose-400'}">{r.actual_gain || ''}</div>
          </div>
        {/each}
      </div>
    </div>
  {:else if tab === 'compare'}
    <div class="tab-panel glass-panel rounded-2xl p-5 overflow-x-auto text-xs space-y-4">
      {#if comparedItems.length < 2}
        <p class="text-slate-400 text-center py-6">Click "+ Compare" on at least 2 IPO cards to enter Battle Arena.</p>
      {:else}
        {#if bestCompareEv !== null && bestCompareEv > 0}
          <div class="rounded-2xl p-3 bg-emerald-500/10 border border-emerald-500/30 flex flex-wrap items-center justify-between gap-2">
            <span class="font-extrabold text-emerald-300">🏆 Best EV Winner: {comparedItems.find((x) => finiteMetric(x.ev_per_pan) === bestCompareEv)?.name}</span>
            <span class="tabular-mono font-black text-emerald-400">EV ₹{bestCompareEv.toLocaleString('en-IN')} / PAN</span>
          </div>
        {/if}
        <table class="w-full border-collapse">
          <thead>
            <tr class="border-b border-white/10">
              <th class="text-left p-2 text-slate-400">Metric</th>
              {#each comparedItems as i (i.name)}
                <th class="text-left p-2 font-black {finiteMetric(i.ev_per_pan) === bestCompareEv && bestCompareEv !== null && bestCompareEv > 0 ? 'text-emerald-400' : ''}">
                  {i.name} {finiteMetric(i.ev_per_pan) === bestCompareEv && bestCompareEv !== null && bestCompareEv > 0 ? '★ Best' : ''}
                </th>
              {/each}
            </tr>
          </thead>
          <tbody>
            {#each comparisonRows as [lbl, fn] (lbl)}
              <tr class="border-b border-white/[0.06]">
                <td class="p-2 text-slate-400 font-semibold">{lbl}</td>
                {#each comparedItems as i (i.name)}
                  <td class="p-2 tabular-mono">{fn(i)}</td>
                {/each}
              </tr>
            {/each}
          </tbody>
        </table>
      {/if}
    </div>
  {:else if tab === 'apps'}
    <div class="tab-panel space-y-4">
      <PortfolioPlanner ipos={data?.ipos || []} />
      <div class="glass-panel rounded-2xl p-5 text-xs space-y-2">
        <h2 class="text-base font-extrabold">Starred IPOs</h2>
        {#if tracked.length === 0}
          <p class="text-slate-400">Star any IPO card to keep an eye on it here.</p>
        {:else}
          {#each tracked as nm (nm)}
            <div class="flex items-center justify-between px-3 py-2 rounded-xl bg-white/[0.03] border border-white/[0.06]">
              <span class="font-bold">{nm}</span>
              <button type="button" onclick={() => toggleTrack(nm)} class="text-rose-400 cursor-pointer">Remove</button>
            </div>
          {/each}
        {/if}
      </div>
    </div>
  {/if}
  </main>

  <footer class="mt-8 pt-4 border-t border-slate-200 dark:border-white/[0.06] text-[11px] text-slate-600 dark:text-slate-400 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
    <p><strong>Disclaimer:</strong> Educational &amp; research tool only — not SEBI-registered investment advice. GMP is unofficial and indicative.</p>
    <div class="flex flex-wrap items-center gap-3 shrink-0 font-semibold">
      <button type="button" onclick={() => (infoModal = 'methodology')} class="hover:text-emerald-600 dark:hover:text-emerald-400 underline cursor-pointer">Methodology</button>
      <button type="button" onclick={() => (infoModal = 'privacy')} class="hover:text-emerald-600 dark:hover:text-emerald-400 underline cursor-pointer">Privacy</button>
    </div>
  </footer>
</div>

<!-- Mobile Bottom Navigation -->
<nav aria-label="Mobile navigation" class="lg:hidden fixed bottom-0 inset-x-0 z-30 glass-panel chrome-blur border-t border-slate-200 dark:border-white/[0.08] flex items-center justify-around py-2 text-[10px] font-bold">
  <button type="button" onclick={() => { closePlay(); closeLearn(); closeTools(); tab = 'live'; }} class="flex flex-col items-center gap-0.5 {!showPlay && !showLearn && !showTools && tab === 'live' ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-600 dark:text-slate-400'}"><Flame class="w-4 h-4" />Live</button>
  <button type="button" onclick={() => { closePlay(); closeLearn(); closeTools(); tab = 'upcoming'; }} class="flex flex-col items-center gap-0.5 {!showPlay && !showLearn && !showTools && tab === 'upcoming' ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-600 dark:text-slate-400'}"><Calendar class="w-4 h-4" />Soon</button>
  <button type="button" onclick={() => { closePlay(); closeLearn(); closeTools(); tab = 'allot'; }} class="flex flex-col items-center gap-0.5 {!showPlay && !showLearn && !showTools && tab === 'allot' ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-600 dark:text-slate-400'}"><Activity class="w-4 h-4" />Allot</button>
  <button type="button" onclick={openTools} class="flex flex-col items-center gap-0.5 {showTools ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-600 dark:text-slate-400'}"><Calculator class="w-4 h-4" />Tools</button>
  <button type="button" onclick={() => openLearn()} class="flex flex-col items-center gap-0.5 {showLearn ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-600 dark:text-slate-400'}"><BookOpen class="w-4 h-4" />Learn</button>
  <button type="button" onclick={openPlay} class="flex flex-col items-center gap-0.5 {showPlay ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-600 dark:text-slate-400'}"><Gamepad2 class="w-4 h-4" />Play</button>
</nav>

<IpoDrawer ipo={selectedIpo} updatedIst={data?.last_updated_ist || ''} onClose={() => (selectedIpo = null)} />
<QuickCheckModal
  ipo={quickCheckIpo}
  allIpos={data?.ipos || []}
  snapshotUpdatedIst={data?.last_updated_ist || ''}
  snapshotStatus={reasoningSnapshotStatus}
  snapshotNowMs={nowMs}
  {lang}
  onClose={() => (quickCheckIpo = null)}
/>
<AskCopilot
  ipos={data?.ipos || []}
  snapshotUpdatedIst={data?.last_updated_ist || ''}
  snapshotStatus={reasoningSnapshotStatus}
  snapshotNowMs={nowMs}
  {lang}
/>
<CommandPalette
  open={paletteOpen}
  {lang}
  {dark}
  ipos={data?.ipos || []}
  onClose={() => (paletteOpen = false)}
  onSelectIpo={(x) => (selectedIpo = x)}
  onOpenPlay={openPlay}
  onOpenLearn={openLearn}
  onOpenTools={openTools}
  onToggleTheme={toggleTheme}
  onChangeLang={changeLang}
/>

{#if alertsOpen}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div onclick={() => (alertsOpen = false)} class="fixed inset-0 z-50 bg-slate-950/80 flex items-center justify-center p-4">
    <div onclick={(e) => e.stopPropagation()} class="sheet-rise glass-panel rounded-3xl max-w-md w-full p-5 space-y-3 text-xs relative">
      <button type="button" onclick={() => (alertsOpen = false)} aria-label="Close alerts dialog" class="absolute top-4 right-4 cursor-pointer"><X class="w-4 h-4" /></button>
      <h3 class="text-base font-extrabold">Mobile Push Alerts</h3>
      <p class="text-slate-700 dark:text-slate-300">Get instant pings for <strong>Day-3 spikes, closing reminders, allotment &amp; listing-day alerts</strong>.</p>
      <div class="p-3.5 rounded-2xl bg-emerald-500/10 border border-emerald-500/25 space-y-2.5">
        <div class="font-bold text-emerald-700 dark:text-emerald-300">WhatsApp Alerts (Opt-In)</div>
        <div class="flex gap-1.5">
          <select
            bind:value={waCode}
            aria-label="Country code"
            class="px-2 py-2 rounded-xl bg-white dark:bg-black/30 border border-slate-300 dark:border-white/15 font-mono text-xs cursor-pointer"
          >
            <option value="+91">+91</option>
            <option value="+1">+1</option>
            <option value="+44">+44</option>
            <option value="+971">+971</option>
            <option value="+65">+65</option>
          </select>
          <input
            type="tel"
            bind:value={waPhone}
            aria-label="WhatsApp mobile number"
            placeholder="9876543210"
            class="flex-1 min-w-0 px-3 py-2 rounded-xl bg-white dark:bg-black/30 border border-slate-300 dark:border-white/15 font-mono text-xs outline-none focus:border-emerald-400"
          />
        </div>
        <div class="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            disabled={waBusy}
            onclick={submitWhatsapp}
            class="px-3.5 py-2 rounded-xl bg-emerald-500 text-slate-950 font-bold cursor-pointer disabled:opacity-50"
          >
            {waBusy ? 'Saving...' : 'Subscribe'}
          </button>
          <span class="text-[10px] text-slate-400">Reply <strong>STOP</strong> on WhatsApp anytime to unsubscribe.</span>
        </div>
        {#if waStatus}
          <p class="text-[11px] {waStatus.ok ? 'text-emerald-700 dark:text-emerald-300' : 'text-rose-700 dark:text-rose-300'}">{waStatus.text}</p>
        {/if}
      </div>

      <div class="p-3.5 rounded-2xl bg-slate-100 dark:bg-white/[0.04] border border-slate-200 dark:border-white/10 space-y-2.5">
        <div class="font-bold text-slate-900 dark:text-slate-200">2-Step Free Push (ntfy App)</div>
        <p>1. Install the free <strong>ntfy</strong> app on Android or iOS.</p>
        <p>2. Subscribe to topic <code class="px-1.5 py-0.5 rounded bg-slate-200 dark:bg-black/30 font-mono text-emerald-700 dark:text-emerald-300">{NTFY_TOPIC}</code>:</p>
        <div class="flex flex-wrap gap-2 pt-1">
          <button
            type="button"
            onclick={copyNtfyTopic}
            class="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white dark:bg-white/10 hover:bg-slate-200 dark:hover:bg-white/20 border border-slate-300 dark:border-white/15 font-bold cursor-pointer"
          >
            <Copy class="w-3.5 h-3.5" /> {copiedTopic ? 'Copied!' : 'Copy Topic'}
          </button>
          <a
            href={NTFY_URL}
            target="_blank"
            rel="noopener noreferrer"
            class="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-emerald-500 text-slate-950 font-bold"
          >
            Open in ntfy <ExternalLink class="w-3.5 h-3.5" />
          </a>
        </div>
      </div>
    </div>
  </div>
{/if}

{#if infoModal === 'methodology'}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div onclick={() => (infoModal = null)} class="fixed inset-0 z-50 bg-slate-950/80 flex items-center justify-center p-4">
    <div onclick={(e) => e.stopPropagation()} class="sheet-rise glass-panel rounded-3xl max-w-lg w-full max-h-[85vh] overflow-y-auto p-5 sm:p-6 space-y-3.5 text-xs relative">
      <button type="button" onclick={() => (infoModal = null)} aria-label="Close methodology dialog" class="absolute top-4 right-4 cursor-pointer"><X class="w-4 h-4" /></button>
      <div>
        <span class="text-[10px] font-black uppercase tracking-wider text-emerald-400">How WeLoveIPO Works</span>
        <h3 class="text-lg font-extrabold tracking-tight mt-0.5">Methodology</h3>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
        <div class="p-3 rounded-2xl bg-emerald-500/10 border border-emerald-500/20 space-y-1">
          <div class="font-bold text-emerald-800 dark:text-emerald-300">1. Multi-Source Live Feeds</div>
          <p class="text-slate-700 dark:text-slate-300 leading-relaxed">Subscriptions, grey market quotes, and IPO calendars are cross-checked across multiple public trackers in IST (Asia/Kolkata) every 10 minutes during market hours.</p>
        </div>
        <div class="p-3 rounded-2xl bg-sky-500/10 border border-sky-500/20 space-y-1">
          <div class="font-bold text-sky-800 dark:text-sky-300">2. Immutable Math First</div>
          <p class="text-slate-700 dark:text-slate-300 leading-relaxed">Lot cost, break-even price, allotment odds, net gain after DP/STCG charges, and EV/PAN are calculated deterministically — AI never alters any number.</p>
        </div>
        <div class="p-3 rounded-2xl bg-indigo-500/10 border border-indigo-500/20 space-y-1">
          <div class="font-bold text-indigo-800 dark:text-indigo-300">3. Bull / Bear / Judge Check</div>
          <p class="text-slate-700 dark:text-slate-300 leading-relaxed">Every active IPO gets balanced upside and risk points with contradiction alerts (e.g., high GMP vs. weak QIB) and stage-aware EN/TE/HI summaries.</p>
        </div>
        <div class="p-3 rounded-2xl bg-amber-500/10 border border-amber-500/20 space-y-1">
          <div class="font-bold text-amber-800 dark:text-amber-300">4. Public Review Consensus</div>
          <p class="text-slate-700 dark:text-slate-300 leading-relaxed">We blend brokerage notes, YouTube IPO reviews, and Reddit retail chatter into a weighted Bullish / Neutral / Bearish split.</p>
        </div>
      </div>
      <div class="p-3 rounded-2xl bg-slate-100 dark:bg-white/[0.04] border border-slate-200 dark:border-white/10 text-[11px] text-slate-700 dark:text-slate-300 leading-relaxed">
        <strong>Important:</strong> GMP is unofficial and indicative only. WeLoveIPO is an educational research tool — not SEBI-registered investment advice.
      </div>
    </div>
  </div>
{/if}

{#if infoModal === 'privacy'}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div onclick={() => (infoModal = null)} class="fixed inset-0 z-50 bg-slate-950/80 flex items-center justify-center p-4">
    <div onclick={(e) => e.stopPropagation()} class="sheet-rise glass-panel rounded-3xl max-w-lg w-full max-h-[85vh] overflow-y-auto p-5 sm:p-6 space-y-3.5 text-xs relative">
      <button type="button" onclick={() => (infoModal = null)} aria-label="Close privacy dialog" class="absolute top-4 right-4 cursor-pointer"><X class="w-4 h-4" /></button>
      <div>
        <span class="text-[10px] font-black uppercase tracking-wider text-emerald-400">Your Data Stays Yours</span>
        <h3 class="text-lg font-extrabold tracking-tight mt-0.5">Privacy &amp; Safety</h3>
      </div>
      <div class="space-y-2.5">
        <div class="p-3 rounded-2xl bg-slate-100 dark:bg-white/[0.04] border border-slate-200 dark:border-white/10 space-y-1">
          <div class="font-bold text-slate-900 dark:text-slate-100">No Account, No Ads, No Tracking</div>
          <p class="text-slate-700 dark:text-slate-300 leading-relaxed">You never need to sign up or log in. Saved IPOs, comparisons, and dark/light theme preferences stay exclusively in your own browser storage.</p>
        </div>
        <div class="p-3 rounded-2xl bg-slate-100 dark:bg-white/[0.04] border border-slate-200 dark:border-white/10 space-y-1">
          <div class="font-bold text-slate-900 dark:text-slate-100">No PAN or Demat Credentials</div>
          <p class="text-slate-700 dark:text-slate-300 leading-relaxed">WeLoveIPO never asks for your PAN card, Demat login, bank details, or UPI PIN. Allotment links open official registrar portals directly.</p>
        </div>
        <div class="p-3 rounded-2xl bg-emerald-500/10 border border-emerald-500/20 space-y-1">
          <div class="font-bold text-emerald-700 dark:text-emerald-300">WhatsApp Opt-In Privacy</div>
          <p class="text-slate-700 dark:text-slate-300 leading-relaxed">If you subscribe to WhatsApp alerts, your number is stored solely in encrypted private storage for sending IPO alerts. For your security, unsubscribing works exclusively by replying <strong>STOP</strong> from your own WhatsApp.</p>
        </div>
      </div>
    </div>
  </div>
{/if}
