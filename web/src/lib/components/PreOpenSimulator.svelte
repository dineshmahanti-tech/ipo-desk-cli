<script lang="ts">
  /** Provide a manually controlled pre-open price-discovery learning simulation. */
  import { onDestroy } from 'svelte';
  import { Play, RotateCcw } from 'lucide-svelte';

  const FRAMES = [
    { time: '9:45 AM IST', pct: 55, bid: 155, ask: 120, note: 'Wild opening hype orders spike — no real price yet.' },
    { time: '9:48 AM IST', pct: 12, bid: 112, ask: 118, note: 'Early sellers enter and cool off inflated bids.' },
    { time: '9:52 AM IST', pct: -4, bid: 96, ask: 102, note: 'Panic shakeout pushes indicative price briefly red.' },
    { time: '9:56 AM IST', pct: 18, bid: 118, ask: 119, note: 'Buyers & sellers converge near real demand.' },
    { time: '10:00 AM IST', pct: 21, bid: 121, ask: 121, note: 'Equilibrium price locked! Normal trading begins.' }
  ];

  let idx = $state(0);
  let playing = $state(false);
  let timer: ReturnType<typeof setInterval> | null = null;
  const frame = $derived(FRAMES[idx]);

  function stop() {
    if (timer) clearInterval(timer);
    timer = null;
    playing = false;
  }

  function startDemo() {
    stop();
    const reduced = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    idx = 0;
    // Why: Respect the user's motion preference while leaving manual frame navigation available.
    if (reduced) return;
    playing = true;
    timer = setInterval(() => {
      if (idx < FRAMES.length - 1) idx += 1;
      else stop();
    }, 3200);
  }

  function nextFrame() {
    stop();
    idx = (idx + 1) % FRAMES.length;
  }

  onDestroy(stop);
</script>

<section class="glass-panel rounded-2xl p-4 sm:p-5 space-y-3 text-xs">
  <div class="flex flex-wrap items-center justify-between gap-2">
    <div>
      <div class="text-[10px] font-black uppercase tracking-wider text-sky-700 dark:text-sky-400">Interactive Mini-Demo</div>
      <h3 class="text-sm sm:text-base font-extrabold">Pre-Open Auction Simulator (9:45–10:00 AM IST)</h3>
      <p class="text-[10px] font-semibold text-amber-700 dark:text-amber-300">Illustrative simulation only — these are not live quotes or IPO orders.</p>
    </div>
    <div class="flex gap-1.5">
      <button type="button" onclick={startDemo} class="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-emerald-500 text-slate-950 font-black cursor-pointer">
        <Play class="w-3 h-3" /> {playing ? 'Running…' : 'Simulate'}
      </button>
      <button type="button" onclick={nextFrame} class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-slate-100 dark:bg-[#121212] border border-slate-300 dark:border-[#222222] font-bold cursor-pointer">
        <RotateCcw class="w-3 h-3" /> Next
      </button>
    </div>
  </div>

  <div class="rounded-2xl p-4 bg-slate-100 dark:bg-[#060608] border border-slate-200 dark:border-[#222222] space-y-2.5">
    <div class="flex items-center justify-between tabular-mono">
      <span class="font-bold text-slate-600 dark:text-slate-400">{frame.time}</span>
      <span class="text-lg font-black {frame.pct >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-700 dark:text-rose-400'}">
        {frame.pct >= 0 ? '+' : ''}{frame.pct}%
      </span>
    </div>
    <div class="h-2.5 rounded-full bg-slate-200 dark:bg-white/10 overflow-hidden">
      <div
        class="h-full transition-all duration-500 {frame.pct >= 0 ? 'bg-emerald-500' : 'bg-rose-500'}"
        style="width:{Math.min(100, Math.max(8, 50 + frame.pct * 0.8))}%"
      ></div>
    </div>
    <div class="flex justify-between tabular-mono text-[10px] text-slate-600 dark:text-slate-400">
      <span>Simulated Bid: ₹{frame.bid}</span>
      <span>Simulated Ask: ₹{frame.ask}</span>
    </div>
    <p class="text-[11px] font-medium text-slate-800 dark:text-slate-200">{frame.note}</p>
  </div>

  <p class="text-[11px] font-bold text-amber-800 dark:text-amber-300 bg-amber-500/10 border border-amber-500/25 rounded-xl p-2.5">
    Rule: Avoid blind Market Orders before 10:00 AM — wait for equilibrium price discovery.
  </p>
</section>
