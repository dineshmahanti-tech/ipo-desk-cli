<script lang="ts">
  import { tick } from 'svelte';
  import { Check, ExternalLink, RotateCcw, ShieldCheck, X } from 'lucide-svelte';
  import { runtimeMetadata } from '../../utils/debugLog';

  export type TrustTab = 'disclaimer' | 'methodology' | 'privacy' | 'sources';

  interface Props {
    open: boolean;
    tab: TrustTab;
    onSelect: (tab: TrustTab) => void;
    onClose: () => void;
    updatedIst?: string;
  }

  let { open, tab, onSelect, onClose, updatedIst = '' }: Props = $props();

  let panel = $state<HTMLElement | null>(null);
  let confirmReset = $state(false);
  let lastFocused: HTMLElement | null = null;

  $effect(() => {
    if (!open) return;
    lastFocused = document.activeElement as HTMLElement | null;
    panel?.focus();
    return () => {
      lastFocused?.focus?.();
    };
  });

  const tabs: { id: TrustTab; label: string }[] = [
    { id: 'disclaimer', label: 'Disclaimer' },
    { id: 'methodology', label: 'Methodology' },
    { id: 'privacy', label: 'Privacy' },
    { id: 'sources', label: 'Sources' }
  ];

  const footerLinks: { id: TrustTab; label: string }[] = [
    { id: 'disclaimer', label: 'Disclaimer' },
    { id: 'methodology', label: 'Methodology' },
    { id: 'privacy', label: 'Privacy' },
    { id: 'sources', label: 'Sources' }
  ];

  const sourceGroups: Array<{ title: string; items: Array<{ label: string; url: string; note?: string }> }> = [
    {
      title: 'Subscription status',
      items: [
        { label: 'Chittorgarh — live subscription status (BSE/NSE)', url: 'https://www.chittorgarh.com/report/ipo-subscription-status-live-bidding-data-bse-nse/21/' },
        { label: 'Chittorgarh — live subscription status', url: 'https://www.chittorgarh.com/report/ipo-subscription-status-live/21/' },
        { label: 'InvestorGain — IPO subscription live', url: 'https://www.investorgain.com/report/ipo-subscription-live/333/' },
        { label: 'IPOJI — subscription status', url: 'https://ipoji.com/ipo-subscription-status' },
        { label: 'IPO Central — subscription status', url: 'https://www.ipocentral.in/ipo-subscription-status/' }
      ]
    },
    {
      title: 'Grey market premium (GMP)',
      items: [
        { label: 'InvestorGain — live IPO GMP', url: 'https://www.investorgain.com/report/live-ipo-gmp/331/' },
        { label: 'iPoWatch — IPO grey market premium', url: 'https://ipowatch.in/ipo-grey-market-premium-latest-ipo-gmp/' },
        { label: 'IPOJI — IPO GMP', url: 'https://ipoji.com/ipo-gmp' }
      ]
    },
    {
      title: 'Calendar and upcoming IPOs',
      items: [
        { label: 'Chittorgarh — IPO calendar (Mainboard/SME)', url: 'https://www.chittorgarh.com/report/ipo-in-india-list-main-board-sme/82/' },
        { label: 'InvestorGain — live IPO GMP and calendar', url: 'https://www.investorgain.com/report/live-ipo-gmp/331/' },
        { label: 'iPoWatch — upcoming IPO list', url: 'https://ipowatch.in/upcoming-ipo-list/' },
        { label: 'IPO Central — upcoming IPOs', url: 'https://www.ipocentral.in/upcoming-ipos/' }
      ]
    },
    {
      title: 'Market and price reference',
      items: [
        { label: 'Yahoo Finance chart API — NIFTY 50 (5-day)', url: 'https://query1.finance.yahoo.com/v8/finance/chart/%5ENSEI?range=5d&interval=1d', note: 'Used for market-regime context.' },
        { label: 'Yahoo Finance chart API — equity price (5-day)', url: 'https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=5d&interval=1d', note: 'Used for closing/CMP reference where enabled.' }
      ]
    },
    {
      title: 'Reviews and public consensus',
      items: [
        { label: 'Google News RSS search feeds', url: 'https://news.google.com/rss/search', note: 'Brokerage, YouTube, and Reddit-style search queries used for public consensus.' },
        { label: 'Reddit search API', url: 'https://www.reddit.com/r/IPO/search.json', note: 'Public subreddit discussion used for consensus input.' }
      ]
    },
    {
      title: 'Allotment and registrar portals',
      items: [
        { label: 'KFin Technologies — allotment status', url: 'https://kosmic.kfintech.com/ipostatus/' },
        { label: 'MFU — initial offer status', url: 'https://in.mpms.mufg.com/Initial_Offer/public-issues.html' },
        { label: 'BigShare — allotment status', url: 'https://www.bigshareonline.com/ipo_allotment.html' },
        { label: 'Skyline — allotment status', url: 'https://www.skylinerta.com/ipo.php' },
        { label: 'Maashitla — allotment status', url: 'https://maashitla.com/allotment-status/public-issues' }
      ]
    }
  ];

  const methodologyPoints = [
    {
      title: 'How the score works',
      body: 'The 0–5 score is the sum of five capped factor scores: GMP buffer, QIB demand, NII demand, retail demand, and sentiment/capital quality. Verdict bands come from rules.yaml (for example, mainboard STRONG APPLY generally needs QIB ≥ 10x and GMP ≥ 15%; SME uses higher 20x/40% thresholds). Small-cap, 100% OFS, and thin-liquidity conditions can downgrade the call.'
    },
    {
      title: 'EV and odds',
      body: 'Retail allotment probability is estimated as min(1, retail lots offered / retail applications) when both are known; otherwise it falls back to 1 / retail subscription multiple (capped at 1, or 100% at ≤1x). Net gain per lot is (GMP × shares) − ₹40 statutory/DP charges when GMP is nonzero. EV per PAN = allotment probability × net gain per lot. This is a transparent retail model, not a guarantee.'
    },
    {
      title: 'Honesty policy',
      body: 'Missing or unconfirmed fields are labeled Unavailable or TBA. We never invent a price, date, GMP, subscription value, or probability. If a source is partial or stale, the UI says so instead of filling the gap.'
    },
    {
      title: 'Known limitations',
      body: 'Thin liquidity, last-day QIB spikes, and sudden market swings can diverge sharply from GMP or historical hit rates. SME stocks often have wider circuits and lower liquidity. Treat every signal as educational, not as a live trading recommendation.'
    }
  ];

  const disclaimerPoints = [
    {
      title: 'Not investment advice',
      body: 'Strictly for educational, historical, and research purposes. WeLoveIPO is not registered with SEBI as an Investment Adviser (IA) or Research Analyst (RA). It provides no buy/sell/hold calls and no guaranteed returns.'
    },
    {
      title: 'Unofficial GMP warning',
      body: 'Grey Market Premium (GMP) is unregulated, unofficial, volatile, and purely indicative. It is never a guaranteed listing price.'
    },
    {
      title: 'Verify officially',
      body: 'Always cross-check RHP/DRHP filings, issue dates, price bands, and allotment status directly on SEBI, NSE, BSE, or the official Registrar.'
    },
    {
      title: 'Educational data framing',
      body: 'Historical and replay metrics are for pattern learning only, not live trading recommendations. This is intended to respect the SEBI educational-vs-advisory boundary.'
    }
  ];

  const privacyPoints = [
    {
      title: 'Zero account / zero login',
      body: 'Core app: no name, email, phone, or PAN is collected or stored on any server for browsing, watchlists, comparisons, or the diary. The only exception is the optional WhatsApp alert opt-in, which explicitly submits a mobile number; you can unsubscribe by replying STOP.'
    },
    {
      title: 'localStorage only',
      body: 'Saved watchlist, comparisons, preferences, theme, and diary entries live strictly inside your browser. Nothing is uploaded to a personal-data store.'
    },
    {
      title: 'Zero tracking / zero ads',
      body: 'There are no third-party ad pixels or cross-site trackers. The app does not build a cross-site profile of you.'
    },
    {
      title: 'One-click control',
      body: 'Use Reset Local Data below to clear app storage instantly. This removes watchlist, compare, diary, theme, and other local app keys.'
    },
    {
      title: 'DPDP note',
      body: 'Because the site is static and the core app processes no personal data on backend servers, it is built privacy-first ahead of India’s DPDP framework. Optional WhatsApp alerts remain a separate, explicit opt-in.'
    }
  ];

  async function onTabKeydown(event: KeyboardEvent, index: number) {
    if (!['ArrowRight', 'ArrowLeft', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    let next = index;
    if (event.key === 'ArrowRight') next = (index + 1) % tabs.length;
    if (event.key === 'ArrowLeft') next = (index - 1 + tabs.length) % tabs.length;
    if (event.key === 'Home') next = 0;
    if (event.key === 'End') next = tabs.length - 1;
    onSelect(tabs[next].id);
    await tick();
    document.getElementById(`trust-tab-${tabs[next].id}`)?.focus();
  }

  function onDialogKeydown(event: KeyboardEvent) {
    if (event.key !== 'Tab' || !panel) return;
    const focusable = panel.querySelectorAll<HTMLElement>(
      'a[href], button:not([disabled]), textarea, input, select, [tabindex]:not([tabindex="-1"])'
    );
    if (!focusable.length) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  function resetLocalData() {
    window.localStorage.clear();
    window.location.reload();
  }
</script>

<footer class="mt-8">
  <div class="overflow-hidden rounded-2xl border border-slate-200 bg-white/70 dark:border-white/[0.08] dark:bg-white/[0.02]">
    <div class="flex flex-col gap-3 px-3.5 py-3 sm:flex-row sm:items-center sm:justify-between sm:px-4">
      <p class="text-[11px] leading-relaxed text-slate-600 dark:text-slate-400">
        <span class="font-semibold text-slate-800 dark:text-slate-200">Educational &amp; research tool only.</span>
        Not SEBI-registered advice • GMP is unofficial &amp; indicative.
      </p>
      <nav aria-label="Trust and legal links" class="flex flex-wrap items-center gap-1.5">
        {#each footerLinks as link (link.id)}
          <button
            type="button"
            onclick={() => onSelect(link.id)}
            class="inline-flex min-h-[36px] items-center rounded-lg border border-slate-200 bg-white/80 px-3 text-[11px] font-semibold text-slate-700 transition hover:border-emerald-400/60 hover:text-emerald-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500/60 dark:border-white/10 dark:bg-white/[0.04] dark:text-slate-300 dark:hover:text-emerald-300"
          >
            {link.label}
          </button>
        {/each}
      </nav>
    </div>
    <div class="border-t border-slate-200/80 px-3.5 py-2 text-[10px] text-slate-500 dark:border-white/[0.06] dark:text-slate-500 sm:px-4">
      Local-only storage • Zero tracking • No login{#if runtimeMetadata.appVersion} • v{runtimeMetadata.appVersion}{/if}{#if updatedIst} • Updated {updatedIst}{/if}
    </div>
  </div>
</footer>

<svelte:window onkeydown={(event) => { if (open && event.key === 'Escape') onClose(); }} />

{#if open}
  <div class="fixed inset-0 z-[80] flex items-end justify-center bg-slate-950/70 p-0 sm:items-center sm:p-4">
    <div
      bind:this={panel}
      role="dialog"
      aria-modal="true"
      aria-labelledby="trust-dialog-title"
      tabindex="-1"
      class="sheet-rise flex max-h-[92vh] w-full flex-col overflow-hidden rounded-t-3xl border border-slate-200 bg-white text-slate-900 shadow-2xl sm:rounded-3xl dark:border-white/10 dark:bg-black dark:text-slate-100"
      onkeydown={onDialogKeydown}
    >
      <div class="flex items-start justify-between gap-3 border-b border-slate-200 px-4 py-3 dark:border-white/10 sm:px-5">
        <div>
          <div class="text-[10px] font-black uppercase tracking-wider text-emerald-600 dark:text-emerald-400">Trust &amp; transparency</div>
          <h2 id="trust-dialog-title" class="mt-0.5 text-lg font-extrabold tracking-tight">WeLoveIPO, explained honestly</h2>
        </div>
        <button
          type="button"
          onclick={onClose}
          aria-label="Close trust and transparency dialog"
          class="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-slate-200 text-slate-600 transition hover:border-emerald-400/60 hover:text-emerald-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500/60 dark:border-white/10 dark:text-slate-300 dark:hover:text-emerald-300"
        >
          <X class="h-4 w-4" />
        </button>
      </div>

      <div class="flex gap-1 overflow-x-auto border-b border-slate-200 bg-slate-50/80 px-2.5 py-2 dark:border-white/10 dark:bg-white/[0.03]" role="tablist" aria-label="Trust sections">
        {#each tabs as item, index (item.id)}
          <button
            id={`trust-tab-${item.id}`}
            type="button"
            role="tab"
            aria-selected={tab === item.id}
            aria-controls={`trust-panel-${item.id}`}
            tabindex={tab === item.id ? 0 : -1}
            onclick={() => onSelect(item.id)}
            onkeydown={(event) => onTabKeydown(event, index)}
            class="min-h-[36px] shrink-0 rounded-lg px-3 text-[11px] font-bold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500/60 {tab === item.id
              ? 'bg-emerald-500 text-slate-950'
              : 'text-slate-600 hover:bg-white hover:text-emerald-700 dark:text-slate-300 dark:hover:bg-white/[0.06] dark:hover:text-emerald-300'}"
          >
            {item.label}
          </button>
        {/each}
      </div>

      <div class="overflow-y-auto px-4 py-4 sm:px-5 sm:py-5">
        {#each tabs as item (item.id)}
          <div
            id={`trust-panel-${item.id}`}
            role="tabpanel"
            aria-labelledby={`trust-tab-${item.id}`}
            tabindex="0"
            hidden={tab !== item.id}
            class="space-y-3 text-xs leading-relaxed text-slate-700 dark:text-slate-300"
          >
            {#if item.id === 'disclaimer'}
              <div class="flex items-start gap-2.5 rounded-2xl border border-amber-500/30 bg-amber-500/10 p-3.5">
                <ShieldCheck class="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-300" />
                <div>
                  <div class="font-black text-amber-900 dark:text-amber-200">Educational tool, not investment advice</div>
                  <p class="mt-1 text-slate-700 dark:text-slate-300">WeLoveIPO is not SEBI-registered as an Investment Adviser or Research Analyst. It provides educational research only — no buy/sell/hold calls, no guaranteed returns, and no personalized recommendations.</p>
                </div>
              </div>
              {#each disclaimerPoints as point (point.title)}
                <div class="rounded-2xl border border-slate-200 bg-white p-3.5 dark:border-white/10 dark:bg-white/[0.03]">
                  <div class="font-black text-slate-900 dark:text-slate-100">{point.title}</div>
                  <p class="mt-1">{point.body}</p>
                </div>
              {/each}
            {:else if item.id === 'methodology'}
              <div>
                <div class="font-black text-slate-900 dark:text-slate-100">How WeLoveIPO actually works</div>
                <p class="mt-1">Scores are deterministic and transparent. AI can explain data, but it never mutates the numeric IPO fields.</p>
              </div>
              {#each methodologyPoints as point (point.title)}
                <div class="rounded-2xl border border-slate-200 bg-white p-3.5 dark:border-white/10 dark:bg-white/[0.03]">
                  <div class="font-black text-slate-900 dark:text-slate-100">{point.title}</div>
                  <p class="mt-1">{point.body}</p>
                </div>
              {/each}
              <div class="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-3.5">
                <div class="font-black text-emerald-900 dark:text-emerald-200">Read the thresholds, not just the badge</div>
                <p class="mt-1">The verdict is a rule-based summary of live feed signals. It is not a probability of listing success and not a substitute for reading the RHP/DRHP.</p>
              </div>
            {:else if item.id === 'privacy'}
              <div class="flex items-start gap-2.5 rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-3.5">
                <Check class="mt-0.5 h-4 w-4 shrink-0 text-emerald-700 dark:text-emerald-300" />
                <div>
                  <div class="font-black text-emerald-900 dark:text-emerald-200">Your data stays on your device</div>
                  <p class="mt-1">Core app use is account-free and local-only. The optional WhatsApp alert flow is the one explicit opt-in exception.</p>
                </div>
              </div>
              {#each privacyPoints as point (point.title)}
                <div class="rounded-2xl border border-slate-200 bg-white p-3.5 dark:border-white/10 dark:bg-white/[0.03]">
                  <div class="font-black text-slate-900 dark:text-slate-100">{point.title}</div>
                  <p class="mt-1">{point.body}</p>
                </div>
              {/each}
              <div class="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-3.5">
                {#if confirmReset}
                  <div class="font-black text-rose-900 dark:text-rose-200">Reset all local data?</div>
                  <p class="mt-1">This clears watchlist, compare, diary, theme, and other app keys in this browser. It cannot be undone.</p>
                  <div class="mt-2.5 flex flex-wrap gap-2">
                    <button
                      type="button"
                      onclick={resetLocalData}
                      class="inline-flex min-h-[36px] items-center rounded-lg bg-rose-600 px-3 text-[11px] font-black text-white hover:bg-rose-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-500/60"
                    >
                      Clear local data
                    </button>
                    <button
                      type="button"
                      onclick={() => (confirmReset = false)}
                      class="inline-flex min-h-[36px] items-center rounded-lg border border-slate-300 px-3 text-[11px] font-bold text-slate-700 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-400/60 dark:border-white/15 dark:text-slate-200 dark:hover:bg-white/10"
                    >
                      Cancel
                    </button>
                  </div>
                {:else}
                  <div class="font-black text-rose-900 dark:text-rose-200">One-click control</div>
                  <p class="mt-1">Clear every local app key in this browser instantly. Nothing is sent to a server.</p>
                  <button
                    type="button"
                    onclick={() => (confirmReset = true)}
                    class="mt-2.5 inline-flex min-h-[36px] items-center gap-1.5 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 text-[11px] font-bold text-rose-800 hover:bg-rose-500/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-500/60 dark:text-rose-200"
                  >
                    <RotateCcw class="h-3.5 w-3.5" /> Reset Local Data
                  </button>
                {/if}
              </div>
            {:else}
              <div>
                <div class="font-black text-slate-900 dark:text-slate-100">Actual feeds, freshness, and reporting</div>
                <p class="mt-1">These are the upstream inputs used by the ingestion pipeline. The header shows the latest successful snapshot; data may lag by up to one scheduled refresh cycle.</p>
              </div>
              {#each sourceGroups as group (group.title)}
                <div class="rounded-2xl border border-slate-200 bg-white p-3.5 dark:border-white/10 dark:bg-white/[0.03]">
                  <div class="font-black text-slate-900 dark:text-slate-100">{group.title}</div>
                  <ul class="mt-2 space-y-1.5">
                    {#each group.items as item (item.label + item.url)}
                      <li>
                        <a href={item.url} target="_blank" rel="noopener noreferrer" class="font-semibold text-emerald-700 underline-offset-2 hover:underline dark:text-emerald-300">
                          {item.label}
                        </a>
                        <ExternalLink class="ml-1 inline h-3 w-3 -translate-y-[1px]" />
                        {#if item.note}<span class="mt-0.5 block text-[10px] text-slate-500 dark:text-slate-400">{item.note}</span>{/if}
                      </li>
                    {/each}
                  </ul>
                </div>
              {/each}
              <div class="rounded-2xl border border-slate-200 bg-white p-3.5 dark:border-white/10 dark:bg-white/[0.03]">
                <div class="font-black text-slate-900 dark:text-slate-100">Refresh schedule</div>
                <ul class="mt-1 list-disc space-y-1 pl-4">
                  <li>Cloudflare worker cron: every 5 minutes from 08:30–17:25 IST, every 15 minutes from 17:30–22:15 IST, and every 45 minutes overnight (exact gate inside the worker).</li>
                  <li>GitHub Actions: hourly safety net from 08:37–16:37 IST, plus manual dispatch.</li>
                  <li>The dashboard header shows the latest successful fetch; a stale or partial feed is labeled as such.</li>
                </ul>
              </div>
              <div class="rounded-2xl border border-slate-200 bg-white p-3.5 dark:border-white/10 dark:bg-white/[0.03]">
                <div class="font-black text-slate-900 dark:text-slate-100">Report an issue</div>
                <p class="mt-1">Spot a wrong source, stale field, or data-quality problem? Open a GitHub issue with the IPO name, field, and values you saw.</p>
                <a
                  href="https://github.com/dineshmahanti-tech/ipo-desk-cli/issues"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="mt-2 inline-flex min-h-[36px] items-center gap-1.5 rounded-lg border border-slate-300 px-3 text-[11px] font-bold text-slate-700 hover:border-emerald-400/60 hover:text-emerald-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500/60 dark:border-white/15 dark:text-slate-200 dark:hover:text-emerald-300"
                >
                  GitHub issue tracker <ExternalLink class="h-3.5 w-3.5" />
                </a>
              </div>
            {/if}
          </div>
        {/each}
      </div>
    </div>
  </div>
{/if}
