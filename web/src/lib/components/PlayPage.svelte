<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { ArrowLeft, ArrowRight, ArrowUp, Pause, Play, RotateCcw, Share2, Shield } from 'lucide-svelte';
  import {
    ALL_DEFS,
    MAX_TRUST,
    STARTING_CAPITAL,
    loadRunnerStats,
    saveRunnerStats,
    type RunnerStats
  } from '../../game/ipoRunnerConfig';
  import { IpoRunnerEngine, type HudSnapshot, type RunSummary } from '../../game/ipoRunnerEngine';

  let { onExit }: { onExit: () => void } = $props();

  let canvasEl: HTMLCanvasElement | undefined = $state();
  let engine: IpoRunnerEngine | null = null;
  let started = $state(false);
  let summary = $state<RunSummary | null>(null);
  let stats = $state<RunnerStats>(loadRunnerStats());
  let selectedTermId = $state<string | null>(null);
  let copied = $state(false);
  let touchStartX = 0;
  let touchStartY = 0;

  let hud = $state<HudSnapshot>({
    capital: STARTING_CAPITAL,
    peakCapital: STARTING_CAPITAL,
    trust: MAX_TRUST,
    streak: 0,
    phase: 'BULL',
    milestone: 1,
    distance: 0,
    paused: false,
    hasShield: false,
    gmpBoostSec: 0,
    drhpLensSec: 0,
    toast: '',
    activeGate: null
  });

  const phaseCls = $derived(
    hud.phase === 'BEAR'
      ? 'bg-rose-500/20 text-rose-400 border-rose-500/40'
      : hud.phase === 'LISTING DAY'
        ? 'bg-sky-500/20 text-sky-400 border-sky-500/40'
        : hud.phase === 'CHOP'
          ? 'bg-amber-500/20 text-amber-400 border-amber-500/40'
          : 'bg-emerald-500/20 text-emerald-400 border-emerald-500/40'
  );

  function startRun() {
    summary = null;
    selectedTermId = null;
    started = true;
    engine?.start();
  }

  function handleEnd(s: RunSummary) {
    summary = s;
    const mergedGlossary = Array.from(new Set([...stats.unlockedGlossaryIds, ...s.encounteredIds]));
    const next: RunnerStats = {
      bestCapital: Math.max(stats.bestCapital, s.peakCapital),
      bestRank: s.peakCapital >= stats.bestCapital ? s.rank : stats.bestRank,
      highestMilestone: Math.max(stats.highestMilestone, s.highestMilestone),
      unlockedGlossaryIds: mergedGlossary
    };
    stats = next;
    saveRunnerStats(next);
  }

  function shareScore() {
    if (!summary) return;
    const text = `I reached ₹${summary.peakCapital.toLocaleString('en-IN')} (${summary.rank}) on WeLoveIPO's IPO Runner without falling for Hype traps! Try it: https://weloveipo.pages.dev/play`;
    navigator.clipboard?.writeText(text).then(() => {
      copied = true;
      setTimeout(() => (copied = false), 1800);
    });
  }

  function onTouchStart(e: TouchEvent) {
    touchStartX = e.touches[0].clientX;
    touchStartY = e.touches[0].clientY;
  }

  function onTouchEnd(e: TouchEvent) {
    const dx = e.changedTouches[0].clientX - touchStartX;
    const dy = e.changedTouches[0].clientY - touchStartY;
    if (Math.abs(dy) > 36 && dy < 0 && Math.abs(dy) > Math.abs(dx)) {
      engine?.jump();
    } else if (Math.abs(dx) > 32) {
      if (dx < 0) engine?.moveLeft();
      else engine?.moveRight();
    }
  }

  function onKey(e: KeyboardEvent) {
    if (e.key === 'ArrowLeft' || e.key === 'a' || e.key === 'A') {
      e.preventDefault();
      engine?.moveLeft();
    } else if (e.key === 'ArrowRight' || e.key === 'd' || e.key === 'D') {
      e.preventDefault();
      engine?.moveRight();
    } else if (e.key === 'ArrowUp' || e.key === ' ') {
      e.preventDefault();
      engine?.jump();
    } else if (e.key === 'p' || e.key === 'P') {
      engine?.togglePause();
    }
  }

  onMount(() => {
    const prevTitle = document.title;
    document.title = 'IPO Runner — Learn Indian IPO Investing | WeLoveIPO';
    if (canvasEl) {
      engine = new IpoRunnerEngine(canvasEl, (h) => (hud = h), handleEnd);
    }
    const onResize = () => engine?.resize();
    window.addEventListener('resize', onResize);
    window.addEventListener('keydown', onKey);
    return () => {
      document.title = prevTitle;
      window.removeEventListener('resize', onResize);
      window.removeEventListener('keydown', onKey);
      engine?.stop();
    };
  });

  onDestroy(() => {
    engine?.stop();
  });
</script>

<div class="w-full max-w-md mx-auto bg-black text-slate-100 rounded-3xl border border-[#222222] overflow-hidden shadow-2xl">
  <!-- Single-row mobile-first HUD -->
  <div class="flex items-center justify-between gap-2 px-3 py-2.5 bg-[#0b0b0b] border-b border-[#222222] text-xs">
    <button type="button" onclick={onExit} class="px-2 py-1 rounded-lg border border-[#222222] hover:border-emerald-500 text-[11px] font-bold cursor-pointer">
      ← Desk
    </button>
    <div class="tabular-mono font-black text-emerald-400">₹{hud.capital.toLocaleString('en-IN')}</div>
    <div class="flex items-center gap-0.5" aria-label="Company trust shields">
      {#each [0, 1, 2] as idx (idx)}
        <Shield class="w-3.5 h-3.5 {idx < hud.trust ? 'fill-emerald-400 text-emerald-400' : 'text-slate-700'}" />
      {/each}
    </div>
    {#if hud.streak >= 2}
      <span class="tabular-mono text-[10px] font-black text-amber-400">x{hud.streak}</span>
    {/if}
    <span class="px-1.5 py-0.5 rounded text-[9px] font-black border {phaseCls}">{hud.phase}</span>
    {#if started && !summary}
      <button type="button" onclick={() => engine?.togglePause()} aria-label="Pause or resume" class="p-1 rounded-lg border border-[#222222] cursor-pointer">
        {#if hud.paused}
          <Play class="w-3.5 h-3.5" />
        {:else}
          <Pause class="w-3.5 h-3.5" />
        {/if}
      </button>
    {/if}
  </div>

  <!-- Power-up & micro-toast strip -->
  <div role="application" aria-label="IPO Runner game canvas" class="relative w-full h-[460px] sm:h-[520px] bg-black select-none touch-none" ontouchstart={onTouchStart} ontouchend={onTouchEnd}>
    <canvas bind:this={canvasEl} class="w-full h-full block"></canvas>

    {#if hud.toast && started && !summary}
      <div class="pointer-events-none absolute top-3 left-1/2 -translate-x-1/2 px-3 py-1 rounded-full bg-black/80 border border-[#222222] text-[10px] font-black tracking-wider text-emerald-300">
        {hud.toast}
      </div>
    {/if}

    {#if hud.gmpBoostSec > 0 || hud.drhpLensSec > 0 || hud.hasShield}
      <div class="pointer-events-none absolute top-11 left-2 flex gap-1 text-[9px] font-black">
        {#if hud.hasShield}<span class="px-2 py-0.5 rounded bg-sky-500/20 text-sky-300 border border-sky-500/40">SHIELD</span>{/if}
        {#if hud.gmpBoostSec > 0}<span class="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/40">2X {hud.gmpBoostSec}s</span>{/if}
        {#if hud.drhpLensSec > 0}<span class="px-2 py-0.5 rounded bg-purple-500/20 text-purple-300 border border-purple-500/40">DRHP {hud.drhpLensSec}s</span>{/if}
      </div>
    {/if}

    <!-- Start overlay -->
    {#if !started && !summary}
      <div class="absolute inset-0 bg-black/85 flex flex-col items-center justify-center p-6 text-center space-y-4">
        <div class="text-[10px] font-black uppercase tracking-widest text-emerald-400">WeLoveIPO Awareness Game</div>
        <h2 class="text-3xl font-black tracking-tight">IPO Runner</h2>
        <p class="text-xs text-slate-300 max-w-xs leading-relaxed">
          Start with <strong>₹15,000</strong> (1 retail lot). Collect smart-money &amp; trust signals, dodge hype-only GMP traps, and learn how compounding works.
        </p>
        {#if stats.bestCapital > 0}
          <div class="text-[11px] text-amber-300 font-bold tabular-mono">
            Best: ₹{stats.bestCapital.toLocaleString('en-IN')} · {stats.bestRank} · {stats.unlockedGlossaryIds.length} terms unlocked
          </div>
        {/if}
        <button type="button" onclick={startRun} class="px-6 py-3 rounded-2xl bg-emerald-500 text-slate-950 font-black text-sm cursor-pointer hover:bg-emerald-400 transition">
          Start Run
        </button>
        <p class="text-[10px] text-slate-400">Swipe / Arrow keys · Swipe Up / Space to Skip traps</p>
      </div>
    {/if}

    <!-- Milestone 2-lane decision gate -->
    {#if hud.activeGate && !summary}
      <div class="absolute inset-0 bg-black/80 flex flex-col items-center justify-center p-5 text-center space-y-4">
        <div class="text-[10px] font-black uppercase tracking-wider text-amber-400">Milestone {hud.activeGate.id}</div>
        <h3 class="text-xl font-black">{hud.activeGate.title}</h3>
        <div class="grid grid-cols-2 gap-3 w-full">
          <button
            type="button"
            onclick={() => engine?.resolveGate('left')}
            class="p-3.5 rounded-2xl bg-[#0b0b0b] border border-emerald-500/50 hover:bg-emerald-500/15 space-y-1 cursor-pointer"
          >
            <div class="text-xs font-black text-emerald-400">{hud.activeGate.leftLabel}</div>
            <div class="text-[10px] text-slate-300">{hud.activeGate.leftSub}</div>
          </button>
          <button
            type="button"
            onclick={() => engine?.resolveGate('right')}
            class="p-3.5 rounded-2xl bg-[#0b0b0b] border border-amber-500/50 hover:bg-amber-500/15 space-y-1 cursor-pointer"
          >
            <div class="text-xs font-black text-amber-400">{hud.activeGate.rightLabel}</div>
            <div class="text-[10px] text-slate-300">{hud.activeGate.rightSub}</div>
          </button>
        </div>
      </div>
    {/if}

    <!-- Reality Check end-of-run summary -->
    {#if summary}
      <div class="absolute inset-0 bg-black/95 overflow-y-auto p-5 space-y-3 text-left">
        <div class="text-center space-y-1">
          <div class="text-[10px] font-black uppercase tracking-widest text-rose-400">Reality Check</div>
          <h3 class="text-2xl font-black">{summary.rank}</h3>
        </div>
        <div class="grid grid-cols-3 gap-2 text-center bg-[#0b0b0b] border border-[#222222] rounded-2xl p-3 tabular-mono text-xs">
          <div><div class="text-[9px] text-slate-400">Final</div><div class="font-black">₹{summary.finalCapital.toLocaleString('en-IN')}</div></div>
          <div><div class="text-[9px] text-slate-400">Peak</div><div class="font-black text-emerald-400">₹{summary.peakCapital.toLocaleString('en-IN')}</div></div>
          <div><div class="text-[9px] text-slate-400">Stage</div><div class="font-black text-amber-400">M{summary.highestMilestone}</div></div>
        </div>
        <div class="rounded-2xl bg-rose-500/10 border border-rose-500/30 p-3 text-xs space-y-1">
          <div class="font-black text-rose-300">What Ended Your Run: {summary.fatalCause}</div>
          <p class="text-[11px] text-slate-200 leading-relaxed">{summary.fatalLesson}</p>
        </div>
        {#if summary.encounteredIds.length > 0}
          <div class="space-y-1.5">
            <div class="text-[10px] font-black uppercase text-slate-400">Terms Learned ({summary.encounteredIds.length})</div>
            <div class="flex flex-wrap gap-1.5">
              {#each summary.encounteredIds as tid (tid)}
                {#if ALL_DEFS[tid]}
                  <button
                    type="button"
                    onclick={() => (selectedTermId = selectedTermId === tid ? null : tid)}
                    class="px-2 py-1 rounded-lg bg-[#121212] border border-[#222222] text-[10px] font-bold cursor-pointer hover:border-emerald-500"
                  >
                    {ALL_DEFS[tid].icon} {ALL_DEFS[tid].short}
                  </button>
                {/if}
              {/each}
            </div>
            {#if selectedTermId && ALL_DEFS[selectedTermId]}
              <p class="text-[11px] text-emerald-300 bg-[#0b0b0b] border border-[#222222] rounded-xl p-2.5">
                <strong>{ALL_DEFS[selectedTermId].label}:</strong> {ALL_DEFS[selectedTermId].lesson}
              </p>
            {/if}
          </div>
        {/if}
        <div class="grid grid-cols-2 gap-2 pt-2">
          <button type="button" onclick={startRun} class="inline-flex items-center justify-center gap-1.5 py-2.5 rounded-xl bg-emerald-500 text-slate-950 font-black text-xs cursor-pointer">
            <RotateCcw class="w-3.5 h-3.5" /> Play Again
          </button>
          <button type="button" onclick={shareScore} class="inline-flex items-center justify-center gap-1.5 py-2.5 rounded-xl bg-[#121212] border border-[#222222] text-slate-100 font-bold text-xs cursor-pointer">
            <Share2 class="w-3.5 h-3.5" /> {copied ? 'Copied!' : 'Share Score'}
          </button>
        </div>
      </div>
    {/if}
  </div>

  <!-- One-thumb mobile controls -->
  <div class="grid grid-cols-3 gap-2 p-2.5 bg-[#0b0b0b] border-t border-[#222222]">
    <button type="button" onclick={() => engine?.moveLeft()} aria-label="Move left" class="py-3 rounded-xl bg-[#121212] border border-[#222222] active:border-emerald-500 flex items-center justify-center cursor-pointer">
      <ArrowLeft class="w-5 h-5" />
    </button>
    <button type="button" onclick={() => engine?.jump()} aria-label="Jump or skip" class="py-3 rounded-xl bg-[#121212] border border-[#222222] active:border-sky-400 flex items-center justify-center gap-1 text-xs font-black cursor-pointer">
      <ArrowUp class="w-4 h-4" /> SKIP
    </button>
    <button type="button" onclick={() => engine?.moveRight()} aria-label="Move right" class="py-3 rounded-xl bg-[#121212] border border-[#222222] active:border-emerald-500 flex items-center justify-center cursor-pointer">
      <ArrowRight class="w-5 h-5" />
    </button>
  </div>
</div>
