<script lang="ts">
  /** Present IPO Runner controls, accessible keyboard/touch input, and the game canvas lifecycle. */
  import { onDestroy, onMount } from 'svelte';
  import { ArrowLeft, ArrowRight, ArrowUp, Pause, Play, RotateCcw, Settings2, Share2, Shield, Volume2, VolumeX } from 'lucide-svelte';
  import {
    ALL_DEFS,
    MODE_CONFIGS,
    STARTING_CAPITAL,
    loadRunnerStats,
    saveRunnerStats,
    type DifficultyMode,
    type RunnerStats
  } from '../../game/ipoRunnerConfig';
  import { IpoRunnerEngine, type HudSnapshot, type RunSummary } from '../../game/ipoRunnerEngine';
  import { runnerAudio } from '../../game/ipoRunnerAudio';
  import { APP_ORIGIN } from '../config';
  import { createTraceId, debugLog } from '../../utils/debugLog';

  let { onExit, onOpenLearn }: { onExit: () => void; onOpenLearn?: (hash?: string) => void } = $props();

  let canvasEl: HTMLCanvasElement | undefined = $state();
  let engine: IpoRunnerEngine | null = null;
  let started = $state(false);
  let selectedMode = $state<DifficultyMode>('intermediate');
  let summary = $state<RunSummary | null>(null);
  let stats = $state<RunnerStats>(loadRunnerStats());
  let selectedTermId = $state<string | null>(null);
  let showGlossary = $state(false);
  let copied = $state(false);
  let touchStartX = 0;
  let touchStartY = 0;

  let hud = $state<HudSnapshot>({
    mode: 'intermediate',
    level: 1,
    levelName: 'Day 1 Basics',
    levelBanner: '',
    capital: STARTING_CAPITAL,
    peakCapital: STARTING_CAPITAL,
    trust: 3,
    maxTrust: 3,
    streak: 0,
    streakMult: 1,
    phase: 'BULL',
    milestone: 1,
    distance: 0,
    paused: false,
    hasShield: false,
    gmpBoostSec: 0,
    drhpLensSec: 0,
    toast: '',
    activeGate: null,
    nextGateCapital: 25000,
    nextGateProgress: 0,
    fever: false
  });

  const MODES: DifficultyMode[] = ['beginner', 'intermediate', 'pro'];
  const phaseCls = $derived(
    hud.phase === 'BEAR'
      ? 'bg-rose-500/20 text-rose-400 border-rose-500/40'
      : hud.phase === 'LISTING DAY'
        ? 'bg-sky-500/20 text-sky-400 border-sky-500/40'
        : hud.phase === 'CHOP'
          ? 'bg-amber-500/20 text-amber-400 border-amber-500/40'
          : 'bg-emerald-500/20 text-emerald-400 border-emerald-500/40'
  );

  function startRun(mode: DifficultyMode = selectedMode) {
    debugLog.info('game.start_requested', { mode });
    selectedMode = mode;
    summary = null;
    selectedTermId = null;
    started = true;
    engine?.start(mode);
  }

  function switchMode() {
    debugLog.info('game.returned_to_mode_select', { mode: selectedMode });
    summary = null;
    started = false;
    engine?.stop();
  }

  function toggleControls() {
    const next = { ...stats, showControls: !stats.showControls };
    stats = next;
    saveRunnerStats(next);
    debugLog.info('game.controls_toggled', { visible: next.showControls });
  }

  function toggleSound() {
    const next = { ...stats, soundOn: !stats.soundOn };
    stats = next;
    runnerAudio.enabled = next.soundOn;
    saveRunnerStats(next);
    debugLog.info('game.sound_toggled', { enabled: next.soundOn });
  }

  function handleEnd(s: RunSummary) {
    summary = s;
    const prevBest = stats.bestByMode[s.mode] || 0;
    const next: RunnerStats = {
      bestByMode: { ...stats.bestByMode, [s.mode]: Math.max(prevBest, s.peakCapital) },
      bestRankByMode: {
        ...stats.bestRankByMode,
        [s.mode]: s.peakCapital >= prevBest ? s.rank : stats.bestRankByMode[s.mode]
      },
      unlockedGlossaryIds: Array.from(new Set([...stats.unlockedGlossaryIds, ...s.encounteredIds])),
      showControls: stats.showControls,
      soundOn: stats.soundOn
    };
    stats = next;
    saveRunnerStats(next);
  }

  function shareScore() {
    if (!summary) return;
    const traceId = createTraceId();
    debugLog.time('game.score_share', { traceId });
    const modeName = MODE_CONFIGS[summary.mode].name;
    const text = `I reached ₹${summary.peakCapital.toLocaleString('en-IN')} (${summary.rank} · ${modeName}) on WeLoveIPO's IPO Runner without falling for Hype traps! Try it: ${APP_ORIGIN}/play`;
    const write = navigator.clipboard?.writeText(text);
    if (!write) {
      debugLog.timeEnd('game.score_share', { outcome: 'clipboard_unavailable' }, { traceId });
      debugLog.warn('game.score_share_unavailable', {}, { traceId });
      return;
    }
    void write.then(() => {
      copied = true;
      setTimeout(() => (copied = false), 1800);
      debugLog.timeEnd('game.score_share', { outcome: 'copied' }, { traceId });
      debugLog.info('game.score_shared', {}, { traceId });
    }).catch(() => {
      debugLog.timeEnd('game.score_share', { outcome: 'copy_failed' }, { traceId });
      debugLog.warn('game.score_share_failed', {}, { traceId });
    });
  }

  function onTouchStart(e: TouchEvent) {
    touchStartX = e.touches[0].clientX;
    touchStartY = e.touches[0].clientY;
  }

  function onTouchEnd(e: TouchEvent) {
    // Why: Compare touch deltas in viewport coordinates so diagonal gestures do not trigger two controls.
    const dx = e.changedTouches[0].clientX - touchStartX;
    const dy = e.changedTouches[0].clientY - touchStartY;
    if (Math.abs(dy) > 32 && dy < 0 && Math.abs(dy) > Math.abs(dx)) {
      engine?.jump();
    } else if (Math.abs(dx) > 26) {
      if (dx < 0) engine?.moveLeft();
      else engine?.moveRight();
    }
  }

  function onKey(e: KeyboardEvent) {
    // Why: Prevent arrow/space scrolling only while the game owns these movement keys.
    if (e.key === 'ArrowLeft' || e.key === 'a' || e.key === 'A') {
      e.preventDefault();
      engine?.moveLeft();
    } else if (e.key === 'ArrowRight' || e.key === 'd' || e.key === 'D') {
      e.preventDefault();
      engine?.moveRight();
    } else if (e.key === 'ArrowUp' || e.key === 'w' || e.key === 'W' || e.key === ' ') {
      e.preventDefault();
      engine?.jump();
    } else if (e.key === 'p' || e.key === 'P' || e.key === 'Escape') {
      engine?.togglePause();
    }
  }

  onMount(() => {
    const prevTitle = document.title;
    document.title = 'IPO Runner — Learn Indian IPO Investing | WeLoveIPO';
    runnerAudio.enabled = stats.soundOn;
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

<div class="fixed inset-0 z-50 h-[100dvh] w-screen bg-black text-slate-100 flex flex-col overflow-hidden">
  <!-- Single-row full-width arcade HUD -->
  <div class="shrink-0 flex items-center justify-between gap-2 px-3 sm:px-6 py-2.5 bg-[#08080a] border-b border-[#222222] text-xs">
    <div class="flex items-center gap-2">
      <button type="button" onclick={onExit} class="px-2.5 py-1 rounded-lg border border-[#222222] hover:border-emerald-500 text-[11px] font-bold cursor-pointer">
        ← Desk
      </button>
      <span class="hidden sm:inline-block px-2 py-0.5 rounded bg-white/5 border border-[#222222] text-[10px] font-black text-slate-300">
        LVL {hud.level} · {hud.levelName}
      </span>
    </div>
    <div class="flex items-center gap-3">
      <div class="tabular-mono font-black text-sm text-emerald-400">₹{hud.capital.toLocaleString('en-IN')}</div>
      <div class="flex items-center gap-0.5" aria-label="Company trust shields">
        {#each Array.from({ length: hud.maxTrust }, (_, i) => i) as idx (idx)}
          <Shield class="w-3.5 h-3.5 {idx < hud.trust ? 'fill-emerald-400 text-emerald-400' : 'text-slate-700'}" />
        {/each}
      </div>
      {#if hud.streakMult > 1}
        <span class="tabular-mono text-[10px] font-black text-amber-400">x{hud.streakMult}</span>
      {/if}
      <span class="px-1.5 py-0.5 rounded text-[9px] font-black border {phaseCls}">{hud.phase}</span>
    </div>
    <div class="flex items-center gap-1">
      <button type="button" onclick={toggleSound} aria-label="Toggle sound" title="Toggle sound" class="p-1.5 rounded-lg border border-[#222222] cursor-pointer text-slate-400 hover:text-slate-100">
        {#if stats.soundOn}
          <Volume2 class="w-3.5 h-3.5" />
        {:else}
          <VolumeX class="w-3.5 h-3.5" />
        {/if}
      </button>
      <button type="button" onclick={toggleControls} aria-label="Toggle thumb controls" title="Toggle thumb buttons" class="p-1.5 rounded-lg border border-[#222222] cursor-pointer text-slate-400 hover:text-slate-100">
        <Settings2 class="w-3.5 h-3.5" />
      </button>
      {#if started && !summary}
        <button type="button" onclick={() => engine?.togglePause()} aria-label="Pause or resume" class="p-1.5 rounded-lg border border-[#222222] cursor-pointer">
          {#if hud.paused}
            <Play class="w-3.5 h-3.5" />
          {:else}
            <Pause class="w-3.5 h-3.5" />
          {/if}
        </button>
      {/if}
    </div>
  </div>

  <!-- Full-viewport adaptive Canvas & overlays -->
  <div
    role="application"
    aria-label="IPO Runner game canvas"
    class="relative flex-1 min-h-0 w-full bg-black select-none touch-none"
    ontouchstart={onTouchStart}
    ontouchend={onTouchEnd}
  >
    <!-- Hairline progress bar toward next Milestone Gate -->
    {#if started && !summary}
      <div class="absolute top-0 inset-x-0 h-[3px] bg-white/10 z-10 pointer-events-none">
        <div
          class="h-full transition-all duration-150 {hud.fever ? 'bg-amber-400' : 'bg-emerald-400'}"
          style="width:{Math.round(hud.nextGateProgress * 100)}%"
        ></div>
      </div>
    {/if}
    <canvas bind:this={canvasEl} class="w-full h-full block"></canvas>

    {#if hud.levelBanner && started && !summary}
      <div class="pointer-events-none absolute top-10 left-1/2 -translate-x-1/2 px-4 py-1.5 rounded-full bg-black/90 border border-emerald-400/60 text-xs font-black tracking-wide text-emerald-300 whitespace-nowrap shadow-xl">
        {hud.levelBanner}
      </div>
    {/if}

    {#if hud.toast && started && !summary}
      <div class="pointer-events-none absolute top-3 left-1/2 -translate-x-1/2 px-3 py-1 rounded-full bg-black/85 border border-[#222222] text-[10px] font-black tracking-wider text-emerald-300">
        {hud.toast}
      </div>
    {/if}

    {#if hud.gmpBoostSec > 0 || hud.drhpLensSec > 0 || hud.hasShield || hud.fever}
      <div class="pointer-events-none absolute top-11 left-2 flex gap-1 text-[9px] font-black">
        {#if hud.fever}<span class="px-2 py-0.5 rounded bg-amber-500/25 text-amber-300 border border-amber-400/50">FEVER x{hud.streakMult}</span>{/if}
        {#if hud.hasShield}<span class="px-2 py-0.5 rounded bg-sky-500/20 text-sky-300 border border-sky-500/40">SHIELD</span>{/if}
        {#if hud.gmpBoostSec > 0}<span class="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/40">2X {hud.gmpBoostSec}s</span>{/if}
        {#if hud.drhpLensSec > 0}<span class="px-2 py-0.5 rounded bg-purple-500/20 text-purple-300 border border-purple-500/40">DRHP {hud.drhpLensSec}s</span>{/if}
      </div>
    {/if}

    <!-- 3-Mode Selector Start Screen (centered responsive cards on mobile & laptop) -->
    {#if !started && !summary}
      <div class="absolute inset-0 bg-black/90 flex flex-col items-center justify-center p-4 sm:p-8 text-center space-y-5 overflow-y-auto">
        <div>
          <div class="text-[10px] font-black uppercase tracking-widest text-emerald-400">WeLoveIPO Arcade</div>
          <h2 class="text-3xl sm:text-5xl font-black tracking-tight mt-1">IPO Runner</h2>
          <p class="text-xs sm:text-sm text-slate-400 mt-1.5 max-w-md mx-auto">
            Illustrative game scenarios — not live IPO metrics. Starts calm with 1 item per wave — master QIB, DRHP, OFS, Listing Day &amp; compounding.
          </p>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-3 w-full max-w-3xl">
          {#each MODES as m (m)}
            <button
              type="button"
              onclick={() => (selectedMode = m)}
              class="w-full text-left rounded-2xl p-3 border transition cursor-pointer {selectedMode === m
                ? 'bg-[#121212] border-emerald-400'
                : 'bg-[#0b0b0b] border-[#222222] hover:border-slate-500'}"
            >
              <div class="flex items-center justify-between gap-2">
                <span class="text-xs font-black tracking-wide" style="color:{MODE_CONFIGS[m].accent}">{MODE_CONFIGS[m].name} · {MODE_CONFIGS[m].subtitle}</span>
                <span class="tabular-mono text-[10px] text-slate-400">{MODE_CONFIGS[m].trustShields} Shields · up to {MODE_CONFIGS[m].maxStreakMult}x</span>
              </div>
              <div class="flex items-center justify-between gap-2 mt-1 text-[10px] text-slate-400">
                <span>
                  {m === 'beginner'
                    ? '2-word hints + 30s trap radar'
                    : m === 'intermediate'
                      ? 'Balanced Bull/Chop/Bear phases'
                      : 'No hints + Fakeout GMP traps'}
                </span>
                {#if stats.bestByMode[m] > 0}
                  <span class="tabular-mono text-amber-300 font-bold">Best ₹{stats.bestByMode[m].toLocaleString('en-IN')}</span>
                {/if}
              </div>
            </button>
          {/each}
        </div>

        <button
          type="button"
          onclick={() => startRun(selectedMode)}
          class="w-full max-w-xs py-3.5 rounded-2xl bg-emerald-500 text-slate-950 font-black text-sm cursor-pointer hover:bg-emerald-400 transition shadow-lg"
        >
          PLAY {MODE_CONFIGS[selectedMode].name}
        </button>
        <div class="flex items-center justify-center gap-3 text-[10px] text-slate-400">
          <span>Swipe / Arrows · Space to Skip</span>
          {#if stats.unlockedGlossaryIds.length > 0}
            <button
              type="button"
              onclick={() => (showGlossary = !showGlossary)}
              class="text-emerald-400 font-bold underline cursor-pointer"
            >
              Glossary ({stats.unlockedGlossaryIds.length})
            </button>
          {/if}
        </div>
        {#if showGlossary}
          <div class="w-full text-left bg-[#0b0b0b] border border-[#222222] rounded-2xl p-3 space-y-1.5 max-h-36 overflow-y-auto">
            {#each stats.unlockedGlossaryIds as gid (gid)}
              {#if ALL_DEFS[gid]}
                <div class="text-[10px] leading-snug">
                  <strong class="text-emerald-300">{ALL_DEFS[gid].label}:</strong>
                  <span class="text-slate-300">{ALL_DEFS[gid].lesson}</span>
                </div>
              {/if}
            {/each}
          </div>
        {/if}
      </div>
    {/if}

    <!-- Pause Overlay -->
    {#if hud.paused && started && !summary}
      <div class="absolute inset-0 bg-black/80 flex flex-col items-center justify-center gap-3 p-6 text-center">
        <h3 class="text-xl font-black">Paused</h3>
        <button type="button" onclick={() => engine?.togglePause()} class="px-6 py-2.5 rounded-xl bg-emerald-500 text-slate-950 font-black text-xs cursor-pointer">
          Resume
        </button>
        <button type="button" onclick={switchMode} class="px-6 py-2 rounded-xl bg-[#121212] border border-[#222222] text-xs font-bold cursor-pointer">
          Switch Mode
        </button>
      </div>
    {/if}

    <!-- Milestone 2-lane decision gate -->
    {#if hud.activeGate && !summary}
      <div class="absolute inset-0 bg-black/85 flex flex-col items-center justify-center p-5 text-center space-y-4">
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
        <div class="text-center space-y-0.5">
          <div class="text-[10px] font-black uppercase tracking-widest text-rose-400">
            Reality Check · {MODE_CONFIGS[summary.mode].name}
          </div>
          <h3 class="text-2xl font-black">{summary.rank}</h3>
          <div class="text-[10px] text-amber-300 tabular-mono font-bold">
            Mode Best: ₹{(stats.bestByMode[summary.mode] || summary.peakCapital).toLocaleString('en-IN')}
          </div>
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
            <div class="text-[10px] font-black uppercase text-slate-400">
              Glossary Unlocked ({stats.unlockedGlossaryIds.length} total)
            </div>
            <div class="flex flex-wrap gap-1.5">
              {#each summary.encounteredIds as tid (tid)}
                {#if ALL_DEFS[tid]}
                  <button
                    type="button"
                    onclick={() => (selectedTermId = selectedTermId === tid ? null : tid)}
                    class="px-2 py-1 rounded-lg bg-[#121212] border border-[#222222] text-[10px] font-bold cursor-pointer hover:border-emerald-500"
                  >
                    {ALL_DEFS[tid].short}
                  </button>
                {/if}
              {/each}
            </div>
            {#if selectedTermId && ALL_DEFS[selectedTermId]}
              <div class="text-[11px] text-emerald-300 bg-[#0b0b0b] border border-[#222222] rounded-xl p-2.5 flex flex-wrap items-center justify-between gap-2">
                <span><strong>{ALL_DEFS[selectedTermId].label}:</strong> {ALL_DEFS[selectedTermId].lesson}</span>
                {#if onOpenLearn}
                  <button
                    type="button"
                    onclick={() => onOpenLearn(selectedTermId || '')}
                    class="text-[10px] font-black text-emerald-400 underline cursor-pointer shrink-0"
                  >
                    Visual Guide →
                  </button>
                {/if}
              </div>
            {/if}
          </div>
        {/if}

        <div class="grid grid-cols-3 gap-2 pt-2">
          <button type="button" onclick={() => startRun(summary?.mode)} class="inline-flex items-center justify-center gap-1 py-2.5 rounded-xl bg-emerald-500 text-slate-950 font-black text-[11px] cursor-pointer">
            <RotateCcw class="w-3.5 h-3.5" /> Again
          </button>
          <button type="button" onclick={switchMode} class="py-2.5 rounded-xl bg-[#121212] border border-[#222222] text-slate-100 font-bold text-[11px] cursor-pointer">
            Modes
          </button>
          <button type="button" onclick={shareScore} class="inline-flex items-center justify-center gap-1 py-2.5 rounded-xl bg-[#121212] border border-[#222222] text-slate-100 font-bold text-[11px] cursor-pointer">
            <Share2 class="w-3.5 h-3.5" /> {copied ? 'Copied!' : 'Share'}
          </button>
        </div>
      </div>
    {/if}
  </div>

  <!-- Optional toggleable one-thumb mobile controls (compact on desktop) -->
  {#if stats.showControls}
    <div class="shrink-0 grid grid-cols-3 gap-2 p-2.5 sm:px-6 bg-[#08080a] border-t border-[#222222] max-w-xl w-full mx-auto">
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
  {/if}
</div>
