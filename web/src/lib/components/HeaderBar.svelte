<script lang="ts">
  import { Bell, Moon, RefreshCw, Search, Sun } from 'lucide-svelte';

  let {
    dark,
    refreshing = false,
    ageLabel,
    ageLevel,
    updatedIst,
    onRefresh,
    onToggleTheme,
    onOpenCmd,
    onOpenAlerts,
    onOpenHealth
  }: {
    dark: boolean;
    refreshing?: boolean;
    ageLabel: string;
    ageLevel: 'fresh' | 'warn' | 'stale';
    updatedIst: string;
    onRefresh: () => void;
    onToggleTheme: () => void;
    onOpenCmd: () => void;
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
          <h1 class="text-base sm:text-lg font-extrabold tracking-tight truncate">IPO Desk</h1>
          <span class="text-[9px] font-black uppercase px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/25">V5</span>
          <span class="w-2 h-2 rounded-full shrink-0 {dotClass}"></span>
          <button type="button" onclick={onOpenHealth} class="md:hidden tabular-mono text-[10px] font-bold {pillColor} cursor-pointer truncate">{ageLabel}</button>
        </div>
        <p class="text-[10px] text-slate-600 dark:text-slate-300 truncate">Mainboard &amp; SME Decision OS · IST</p>
      </div>
    </div>

    <div class="flex items-center gap-1.5 shrink-0">
      <button
        type="button"
        onclick={onOpenHealth}
        class="hidden md:flex flex-col items-end px-3 py-1.5 rounded-xl bg-slate-100/80 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.07] hover:border-emerald-400/50 pill-ease cursor-pointer"
      >
        <span class="tabular-mono text-[10px] font-bold {pillColor}">{ageLabel}</span>
        <span class="text-[10px] text-slate-600 dark:text-slate-300">{updatedIst || 'Syncing...'}</span>
      </button>

      <button
        type="button"
        onclick={onRefresh}
        aria-label="Refresh live IPO data"
        title="Refresh Live Data"
        class="w-9 h-9 rounded-xl bg-slate-100/80 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.07] hover:border-emerald-400/50 flex items-center justify-center pill-ease cursor-pointer"
      >
        <RefreshCw class="w-3.5 h-3.5 {refreshing ? 'animate-spin text-emerald-400' : ''}" />
      </button>

      <button
        type="button"
        onclick={onOpenCmd}
        class="h-9 px-2.5 rounded-xl bg-slate-100/80 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.07] hover:border-emerald-400/50 flex items-center gap-1.5 text-xs font-bold pill-ease cursor-pointer"
        title="Command Palette (Ctrl+K)"
      >
        <Search class="w-3.5 h-3.5" />
        <span class="hidden sm:inline">⌘K</span>
      </button>

      <button
        type="button"
        onclick={onOpenAlerts}
        class="w-9 h-9 rounded-xl bg-slate-100/80 dark:bg-white/[0.04] border border-slate-200 dark:border-white/[0.07] hover:border-emerald-400/50 flex items-center justify-center pill-ease cursor-pointer"
        title="Alerts"
      >
        <Bell class="w-4 h-4" />
      </button>

      <button
        type="button"
        onclick={onToggleTheme}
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
