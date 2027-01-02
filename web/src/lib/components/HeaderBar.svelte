<script lang="ts">
  /** Display freshness, locale, alert, search, and accessible theme controls for the app shell. */
  import { Bell, Moon, Search, Sun } from 'lucide-svelte';
  import { APP_TAGLINE } from '../config';
  import { LANG_OPTIONS, type LangCode } from '../i18n';

  let {
    dark,
    lang = 'en',
    ageLabel,
    cacheAgeLabel,
    ageLevel,
    updatedIst,
    freshness = 'live',
    degraded = false,
    onToggleTheme,
    onOpenAlerts,
    onOpenPalette,
    onChangeLang
  }: {
    dark: boolean;
    lang?: LangCode;
    ageLabel: string;
    cacheAgeLabel: string;
    ageLevel: 'fresh' | 'warn' | 'stale';
    updatedIst: string;
    freshness?: 'live' | 'cached' | 'offline';
    degraded?: boolean;
    onToggleTheme: () => void;
    onOpenAlerts: () => void;
    onOpenPalette?: () => void;
    onChangeLang?: (l: LangCode) => void;
  } = $props();

  const statusKind = $derived(
    degraded || freshness === 'offline'
      ? 'issue'
      : freshness === 'cached'
        ? 'warn'
        : ageLevel
  );
  const freshnessLabel = $derived(
    freshness === 'offline'
      ? 'Offline Snapshot'
      : freshness === 'cached' || ageLevel !== 'fresh'
        ? 'Cached'
        : 'Live'
  );
  const dotClass = $derived(
    statusKind === 'issue' || statusKind === 'stale'
      ? 'bg-rose-500'
      : statusKind === 'warn'
        ? 'bg-amber-400 animate-pulse'
        : 'bg-emerald-400 animate-pulse'
  );
  const pillColor = $derived(
    statusKind === 'issue' || statusKind === 'stale'
      ? 'text-rose-600 dark:text-rose-400'
      : statusKind === 'warn'
        ? 'text-amber-700 dark:text-amber-400'
        : 'text-emerald-700 dark:text-emerald-400'
  );
  const statusText = $derived(
    freshness === 'offline'
      ? `${freshnessLabel} · ${updatedIst || 'timestamp unavailable'}`
      : freshness === 'cached'
        ? `Cached · ${cacheAgeLabel}`
        : statusKind === 'issue'
          ? `Data issue · ${ageLabel}`
          : `${freshnessLabel} · ${ageLabel}`
  );
</script>

<header class="sticky top-2 z-30 glass-panel chrome-blur rounded-2xl px-3.5 py-2.5 sm:px-4 sm:py-3 mb-4">
  <div class="flex items-center justify-between gap-2.5 min-w-0">
    <div class="flex items-center gap-2 min-w-0">
      <div class="min-w-0">
        <div class="flex items-center gap-1.5 sm:gap-2">
          <h1 aria-label="We love IPO" class="inline-flex items-center gap-1 text-lg sm:text-xl font-extrabold tracking-tight whitespace-nowrap">
            <span aria-hidden="true">We</span>
            <svg
              class="heart-pulse-rg w-[20px] h-[20px] sm:w-[22px] sm:h-[22px] shrink-0"
              viewBox="0 0 24 24"
              fill="currentColor"
              aria-hidden="true"
            >
              <path
                d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"
              />
            </svg>
            <span aria-hidden="true">IPO</span>
          </h1>
          <span class="w-2 h-2 rounded-full shrink-0 {dotClass}" aria-label="Live feed status"></span>
          <span
            class="md:hidden tabular-mono text-[10px] font-bold {pillColor} truncate"
            title={updatedIst ? `IPO data timestamp: ${updatedIst}` : 'IPO data timestamp unavailable'}
            aria-label={`${freshnessLabel}; IPO data timestamp ${updatedIst || 'unavailable'}`}
          >
            {freshnessLabel}
          </span>
        </div>
        <p class="text-[10px] text-slate-600 dark:text-slate-300 truncate">{APP_TAGLINE}</p>
      </div>
    </div>

    <div class="flex items-center gap-1.5 shrink-0">
      <div
        class="hidden md:flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-100/80 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.07]"
        aria-label="Live feed freshness"
        title={updatedIst ? `IPO data timestamp: ${updatedIst}` : 'IPO data timestamp unavailable'}
      >
        <span class="w-2 h-2 rounded-full shrink-0 {dotClass}" aria-hidden="true"></span>
        <span class="tabular-mono text-[10px] font-bold {pillColor}">{statusText}</span>
      </div>

      {#if onChangeLang}
        <div
          class="hidden sm:flex items-center rounded-xl bg-slate-100/80 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.07] p-0.5 text-[10px] font-bold"
          role="group"
          aria-label="Language"
        >
          {#each LANG_OPTIONS as opt (opt.code)}
            <button
              type="button"
              onclick={() => onChangeLang?.(opt.code)}
              title={opt.label}
              class="px-1.5 py-1 rounded-lg cursor-pointer transition {lang === opt.code
                ? 'bg-emerald-500 text-slate-950'
                : 'text-slate-600 dark:text-slate-300 hover:text-emerald-500'}"
            >
              {opt.short}
            </button>
          {/each}
        </div>
      {/if}

      {#if onOpenPalette}
        <button
          type="button"
          onclick={onOpenPalette}
          aria-label="Quick search and jump"
          title="Quick Jump (Ctrl+K / ⌘K)"
          class="w-9 h-9 md:w-auto md:px-2.5 rounded-xl bg-slate-100/80 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.07] hover:border-emerald-400/50 flex items-center justify-center gap-1.5 pill-ease cursor-pointer"
        >
          <Search class="w-4 h-4" />
          <kbd class="hidden md:inline text-[9px] font-mono text-slate-500 dark:text-slate-400">⌘K</kbd>
        </button>
      {/if}

      <button
        type="button"
        onclick={onOpenAlerts}
        aria-label="Mobile Push Alerts"
        class="w-9 h-9 rounded-xl bg-slate-100/80 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.07] hover:border-emerald-400/50 flex items-center justify-center pill-ease cursor-pointer"
        title="Alerts"
      >
        <Bell class="w-4 h-4" />
      </button>

      <button
        type="button"
        onclick={onToggleTheme}
        aria-label="Toggle color theme"
        class="w-9 h-9 rounded-xl bg-slate-100/80 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.07] hover:border-emerald-400/50 flex items-center justify-center pill-ease cursor-pointer"
        title="Toggle Theme"
      >
        {#if dark}
          <Sun class="w-4 h-4 text-amber-300" />
        {:else}
          <Moon class="w-4 h-4 text-slate-700" />
        {/if}
      </button>
    </div>
  </div>
</header>
