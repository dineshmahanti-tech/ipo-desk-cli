<script lang="ts">
  import { Bell, Moon, RefreshCw, Sun } from 'lucide-svelte';

  let {
    dark,
    refreshing = false,
    refreshTooltip = 'Reload latest snapshot',
    refreshStatusText = '',
    ageLabel,
    ageLevel,
    updatedIst,
    onRefresh,
    onToggleTheme,
    onOpenAlerts,
    onOpenHealth
  }: {
    dark: boolean;
    refreshing?: boolean;
    refreshTooltip?: string;
    refreshStatusText?: string;
    ageLabel: string;
    ageLevel: 'fresh' | 'warn' | 'stale';
    updatedIst: string;
    onRefresh: () => void;
    onToggleTheme: () => void;
    onOpenAlerts: () => void;
    onOpenHealth: () => void;
  } = $props();

  const dotClass = $derived(
    ageLevel === 'stale' ? 'bg-rose-500' : ageLevel === 'warn' ? 'bg-amber-400 animate-pulse' : 'bg-emerald-400 animate-pulse'
  );
  const pillColor = $derived(
    ageLevel === 'stale' ? 'text-rose-400' : ageLevel === 'warn' ? 'text-amber-400' : 'text-emerald-400'
  );
</script>

<header class="sticky top-2 z-30 glass-panel rounded-2xl px-3.5 py-2.5 sm:px-4 sm:py-3 mb-4">
  <div class="flex items-center justify-between gap-2.5 min-w-0">
    <div class="flex items-center gap-2.5 min-w-0">
      <div class="w-8 h-8 rounded-xl bg-gradient-to-br from-emerald-400 to-teal-600 flex items-center justify-center text-slate-950 font-black text-sm shrink-0 shadow-sm">
        ₹
      </div>
      <div class="min-w-0">
        <div class="flex items-center gap-1.5 sm:gap-2">
          <h1 class="inline-flex items-center gap-1 text-base sm:text-lg font-extrabold tracking-tight whitespace-nowrap">
            <span>I</span>
            <svg
              class="w-4 h-4 sm:w-[18px] sm:h-[18px] text-rose-500 shrink-0"
              viewBox="0 0 24 24"
              fill="currentColor"
              aria-hidden="true"
            >
              <path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z" />
            </svg>
            <span>IPO</span>
          </h1>
          <span class="w-2 h-2 rounded-full shrink-0 {dotClass}" aria-label="Live feed status"></span>
          <button type="button" onclick={onOpenHealth} class="md:hidden tabular-mono text-[10px] font-bold {pillColor} cursor-pointer truncate">
            {refreshStatusText || ageLabel}
          </button>
        </div>
        <p class="text-[10px] text-slate-600 dark:text-slate-300 truncate">Bid smarter. Skip the hype.</p>
      </div>
    </div>

    <div class="flex items-center gap-1.5 shrink-0">
      <button
        type="button"
        onclick={onOpenHealth}
        class="hidden md:flex flex-col items-end px-3 py-1.5 rounded-xl bg-slate-100/80 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.07] hover:border-emerald-400/50 pill-ease cursor-pointer"
      >
        <span class="tabular-mono text-[10px] font-bold {pillColor}">{refreshStatusText || ageLabel}</span>
        <span class="text-[10px] text-slate-600 dark:text-slate-300">{updatedIst || 'Syncing...'}</span>
      </button>

      <button
        type="button"
        onclick={onRefresh}
        aria-label={refreshTooltip}
        title={refreshTooltip}
        class="w-9 h-9 rounded-xl bg-slate-100/80 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.07] hover:border-emerald-400/50 flex items-center justify-center pill-ease cursor-pointer"
      >
        <RefreshCw class="w-3.5 h-3.5 {refreshing ? 'animate-spin text-emerald-400' : ''}" />
      </button>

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
