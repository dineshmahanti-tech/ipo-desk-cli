<script lang="ts">
  import { Bell, Moon, Sun } from 'lucide-svelte';
  import { APP_TAGLINE } from '../config';

  let {
    dark,
    ageLabel,
    ageLevel,
    updatedIst,
    degraded = false,
    onToggleTheme,
    onOpenAlerts
  }: {
    dark: boolean;
    ageLabel: string;
    ageLevel: 'fresh' | 'warn' | 'stale';
    updatedIst: string;
    degraded?: boolean;
    onToggleTheme: () => void;
    onOpenAlerts: () => void;
  } = $props();

  const statusKind = $derived(degraded ? 'issue' : ageLevel);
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
    statusKind === 'issue'
      ? 'Data issue'
      : statusKind === 'stale' || statusKind === 'warn'
        ? 'Delayed'
        : updatedIst
          ? `Updated ${updatedIst}`
          : ageLabel
  );
</script>

<header class="sticky top-2 z-30 glass-panel chrome-blur rounded-2xl px-3.5 py-2.5 sm:px-4 sm:py-3 mb-4">
  <div class="flex items-center justify-between gap-2.5 min-w-0">
    <div class="flex items-center gap-2 min-w-0">
      <div class="min-w-0">
        <div class="flex items-center gap-1.5 sm:gap-2">
          <h1 aria-label="I love IPO" class="inline-flex items-center gap-1 text-lg sm:text-xl font-extrabold tracking-tight whitespace-nowrap">
            <span aria-hidden="true">I</span>
            <svg
              class="w-[22px] h-[22px] sm:w-6 sm:h-6 shrink-0"
              viewBox="0 0 24 24"
              aria-hidden="true"
            >
              <path
                class="heart-pulse-rg"
                d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"
              />
              <text
                x="12"
                y="14.4"
                text-anchor="middle"
                font-size="10.5"
                font-weight="900"
                font-family="system-ui, -apple-system, sans-serif"
                fill="#000000"
              >₹</text>
            </svg>
            <span aria-hidden="true">IPO</span>
          </h1>
          <span class="w-2 h-2 rounded-full shrink-0 {dotClass}" aria-label="Live feed status"></span>
          <span class="md:hidden tabular-mono text-[10px] font-bold {pillColor} truncate">
            {statusKind === 'issue' ? 'Data issue' : statusKind === 'stale' || statusKind === 'warn' ? 'Delayed' : ageLabel}
          </span>
        </div>
        <p class="text-[10px] text-slate-600 dark:text-slate-300 truncate">{APP_TAGLINE}</p>
      </div>
    </div>

    <div class="flex items-center gap-1.5 shrink-0">
      <div
        class="hidden md:flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-100/80 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.07]"
        aria-label="Live feed freshness"
      >
        <span class="w-2 h-2 rounded-full shrink-0 {dotClass}" aria-hidden="true"></span>
        <span class="tabular-mono text-[10px] font-bold {pillColor}">{statusText}</span>
      </div>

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
