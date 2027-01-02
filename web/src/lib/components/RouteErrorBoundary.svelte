<script lang="ts">
  import type { Snippet } from 'svelte';
  import { copyRedactedDiagnostics, debugLog, safeErrorSummary } from '../../utils/debugLog';

  let {
    route,
    children
  }: {
    route: string;
    children: Snippet;
  } = $props();

  function reportError(error: unknown) {
    debugLog.error('route.error_boundary', { route, summary: safeErrorSummary(error) });
  }
</script>

<svelte:boundary onerror={reportError}>
  {@render children()}
  {#snippet failed(error)}
    <section class="min-h-[50vh] bg-black text-slate-100 flex items-center justify-center p-4" aria-live="assertive">
      <div class="max-w-sm w-full rounded-3xl border border-[#222222] bg-[#0b0b0b] p-6 text-center space-y-3">
        <div class="text-xs font-black uppercase tracking-wider text-rose-400">Route recovery</div>
        <h2 class="text-lg font-extrabold">{route} could not load</h2>
        <p class="text-xs text-slate-400 leading-relaxed">{safeErrorSummary(error)}</p>
        <div class="flex flex-wrap items-center justify-center gap-2 pt-2">
          <button
            type="button"
            onclick={() => window.location.reload()}
            class="px-4 py-2 rounded-xl bg-emerald-500 text-slate-950 text-xs font-black cursor-pointer"
          >
            Reload Route
          </button>
          <button
            type="button"
            onclick={async () => {
              const copied = await copyRedactedDiagnostics({
                route,
                error: safeErrorSummary(error),
                viewport: { width: window.innerWidth, height: window.innerHeight },
                online: navigator.onLine
              });
              if (!copied) debugLog.warn('route.diagnostics_copy_unavailable', { route });
            }}
            class="px-4 py-2 rounded-xl border border-white/15 text-xs font-bold cursor-pointer"
          >
            Copy Redacted Diagnostics
          </button>
        </div>
      </div>
    </section>
  {/snippet}
</svelte:boundary>
