<script lang="ts">
  import { onMount } from 'svelte';
  import { X } from 'lucide-svelte';
  import type { FeedFreshness } from '../types';
  import { copyRedactedDiagnostics, getLogEvents, runtimeMetadata, type LogEvent } from '../../utils/debugLog';
  import { resetBrokenSnapshotsOnly } from '../../utils/storageGuard';

  let { feedFreshness }: { feedFreshness: Record<string, FeedFreshness> } = $props();
  let open = $state(false);
  let width = $state(typeof window === 'undefined' ? 0 : window.innerWidth);
  let height = $state(typeof window === 'undefined' ? 0 : window.innerHeight);
  let nowMs = $state(Date.now());
  let online = $state(typeof navigator === 'undefined' ? false : navigator.onLine);
  let storage = $state<Array<{ key: string; bytes: number }>>([]);
  let storageUnavailable = $state(false);
  let events = $state<LogEvent[]>([]);
  let levelFilter = $state<'all' | LogEvent['level']>('all');
  let cacheMessage = $state('');
  let copyMessage = $state('');

  const dataFeed = $derived(feedFreshness['data.json']);
  const feedTier = $derived(
    dataFeed?.status === 'live' ? 'live'
      : dataFeed?.status === 'cached' ? 'cache'
        : dataFeed?.fetchedAt ? 'snapshot' : 'empty'
  );
  const feedAge = $derived(
    dataFeed?.fetchedAt
      ? `${Math.max(0, Math.floor((nowMs - dataFeed.fetchedAt) / 60000))}m`
      : 'unavailable'
  );
  const fits390 = $derived(width === 390 && document.documentElement.scrollWidth <= 390);
  const filteredEvents = $derived(levelFilter === 'all' ? events : events.filter((event) => event.level === levelFilter));

  function refreshDiagnostics() {
    width = window.innerWidth;
    height = window.innerHeight;
    nowMs = Date.now();
    online = navigator.onLine;
    events = getLogEvents();
    storageUnavailable = false;
    try {
      const keys: Array<{ key: string; bytes: number }> = [];
      for (let index = 0; index < localStorage.length; index++) {
        const key = localStorage.key(index);
        if (key === null) continue;
        const value = localStorage.getItem(key) || '';
        keys.push({
          key,
          // Why: localStorage exposes strings, so report their exact UTF-8 payload size without reading or displaying values.
          bytes: new TextEncoder().encode(key).byteLength + new TextEncoder().encode(value).byteLength
        });
      }
      storage = keys.sort((a, b) => a.key.localeCompare(b.key));
    } catch {
      storage = [];
      storageUnavailable = true;
    }
  }

  async function copyDiagnostics() {
    const copied = await copyRedactedDiagnostics({
      viewport: { width, height, fits390 },
      online,
      feed: { tier: feedTier, age: feedAge, status: dataFeed?.status || 'offline' },
      storage: storage.map(({ key, bytes }) => ({ key, bytes }))
    });
    copyMessage = copied ? 'Redacted diagnostics copied.' : 'Clipboard unavailable.';
  }

  function resetBrokenCache() {
    const result = resetBrokenSnapshotsOnly();
    cacheMessage = result.error || (result.removed.length
      ? `Removed ${result.removed.length} broken feed snapshot(s).`
      : 'No broken feed snapshots found.');
    refreshDiagnostics();
  }

  onMount(() => {
    refreshDiagnostics();
    const timer = window.setInterval(refreshDiagnostics, 1500);
    window.addEventListener('resize', refreshDiagnostics);
    window.addEventListener('online', refreshDiagnostics);
    window.addEventListener('offline', refreshDiagnostics);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('resize', refreshDiagnostics);
      window.removeEventListener('online', refreshDiagnostics);
      window.removeEventListener('offline', refreshDiagnostics);
    };
  });
</script>

<button
  type="button"
  onclick={() => (open = !open)}
  class="fixed bottom-4 right-4 z-[70] rounded-full border border-emerald-400/40 bg-black px-4 py-2 text-xs font-bold text-emerald-300 shadow-lg"
  aria-expanded={open}
>
  Diagnostics
</button>

{#if open}
  <aside class="fixed inset-y-0 right-0 z-[80] w-full max-w-lg overflow-y-auto border-l border-white/10 bg-black p-4 text-slate-100 shadow-2xl sm:p-5" aria-label="Diagnostics">
    <header class="flex items-center justify-between gap-3">
      <div>
        <h2 class="text-base font-extrabold">Runtime diagnostics</h2>
        <p class="text-[11px] text-slate-400">{runtimeMetadata.appName} {runtimeMetadata.appVersion}</p>
      </div>
      <button type="button" onclick={() => (open = false)} aria-label="Close diagnostics" class="rounded-lg p-2 hover:bg-white/10"><X class="h-4 w-4" /></button>
    </header>

    <dl class="mt-4 grid grid-cols-2 gap-2 text-xs">
      <div class="rounded-xl border border-white/10 p-3"><dt class="text-slate-400">Commit</dt><dd class="mt-1 break-all">{runtimeMetadata.buildCommit}</dd></div>
      <div class="rounded-xl border border-white/10 p-3"><dt class="text-slate-400">Built</dt><dd class="mt-1 break-all">{runtimeMetadata.buildTimestamp}</dd></div>
      <div class="rounded-xl border border-white/10 p-3"><dt class="text-slate-400">Viewport</dt><dd class="mt-1">{width} × {height}</dd></div>
      <div class="rounded-xl border border-white/10 p-3"><dt class="text-slate-400">390px fit</dt><dd class="mt-1">{width === 390 ? (fits390 ? 'Pass' : 'Overflow') : 'Set viewport to 390px'}</dd></div>
      <div class="rounded-xl border border-white/10 p-3"><dt class="text-slate-400">Network</dt><dd class="mt-1">{online ? 'Online' : 'Offline'}</dd></div>
      <div class="rounded-xl border border-white/10 p-3"><dt class="text-slate-400">Feed</dt><dd class="mt-1">{feedTier} · {feedAge}</dd></div>
    </dl>

    <section class="mt-5">
      <div class="flex items-center justify-between gap-2">
        <h3 class="text-sm font-bold">Browser storage</h3>
        <button type="button" onclick={resetBrokenCache} class="rounded-lg border border-amber-400/30 px-2.5 py-1.5 text-[11px] text-amber-200">Reset Broken Cache Only</button>
      </div>
      {#if cacheMessage}<p class="mt-2 text-[11px] text-slate-400" role="status">{cacheMessage}</p>{/if}
      {#if storageUnavailable}
        <p class="mt-2 text-xs text-rose-300">Browser storage is unavailable.</p>
      {:else}
        <ul class="mt-2 max-h-36 space-y-1 overflow-y-auto rounded-xl border border-white/10 p-2 text-[11px]">
          {#each storage as item (item.key)}
            <li class="flex justify-between gap-3"><span class="break-all">{item.key}</span><span class="shrink-0 text-slate-400">{item.bytes} B</span></li>
          {:else}
            <li class="text-slate-400">No stored keys.</li>
          {/each}
        </ul>
      {/if}
    </section>

    <section class="mt-5">
      <div class="flex items-center justify-between gap-2">
        <h3 class="text-sm font-bold">Recent events</h3>
        <select bind:value={levelFilter} aria-label="Filter event level" class="rounded-lg border border-white/10 bg-black px-2 py-1 text-xs">
          <option value="all">All levels</option>
          <option value="debug">Debug</option>
          <option value="info">Info</option>
          <option value="warn">Warn</option>
          <option value="error">Error</option>
        </select>
      </div>
      <ol class="mt-2 max-h-56 space-y-2 overflow-y-auto rounded-xl border border-white/10 p-2 text-[11px]">
        {#each filteredEvents.slice().reverse() as event, index (`${event.timestamp}-${index}`)}
          <li class="border-b border-white/5 pb-2 last:border-0">
            <div class="flex justify-between gap-2"><span class="font-bold uppercase">{event.level} · {event.event}</span><time>{event.timestamp}</time></div>
            <p class="mt-1 break-words text-slate-400">{JSON.stringify(event.payload)}</p>
          </li>
        {:else}
          <li class="text-slate-400">No events recorded.</li>
        {/each}
      </ol>
      <button type="button" onclick={copyDiagnostics} class="mt-3 w-full rounded-xl bg-emerald-500 px-3 py-2 text-xs font-bold text-black">Copy Redacted Diagnostics</button>
      {#if copyMessage}<p class="mt-2 text-center text-[11px] text-slate-400" role="status">{copyMessage}</p>{/if}
    </section>
  </aside>
{/if}
