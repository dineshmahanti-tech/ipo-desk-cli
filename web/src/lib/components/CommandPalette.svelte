<script lang="ts">
  import { Search } from 'lucide-svelte';

  export interface CmdAction {
    label: string;
    meta: string;
    run: () => void;
  }

  let {
    open,
    actions,
    onClose
  }: {
    open: boolean;
    actions: CmdAction[];
    onClose: () => void;
  } = $props();

  let query = $state('');
  let inputEl: HTMLInputElement | undefined = $state();

  const matches = $derived.by(() => {
    const q = query.trim().toLowerCase();
    return actions
      .filter((a) => !q || a.label.toLowerCase().includes(q) || a.meta.toLowerCase().includes(q))
      .slice(0, 10);
  });

  $effect(() => {
    if (open) {
      query = '';
      setTimeout(() => inputEl?.focus(), 20);
    }
  });
</script>

{#if open}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div
    onclick={onClose}
    class="fixed inset-0 z-50 bg-slate-950/75 backdrop-blur-md flex items-start justify-center pt-[12vh] px-4"
  >
    <div
      onclick={(e) => e.stopPropagation()}
      class="sheet-rise glass-panel rounded-2xl max-w-lg w-full overflow-hidden shadow-2xl"
    >
      <div class="flex items-center gap-2.5 px-4 py-3 border-b border-slate-200 dark:border-white/[0.08]">
        <Search class="w-4 h-4 text-slate-400 shrink-0" />
        <input
          bind:this={inputEl}
          bind:value={query}
          placeholder="Search IPOs, tabs, or actions..."
          class="w-full bg-transparent text-sm outline-none placeholder:text-slate-400"
        />
        <kbd class="text-[10px] px-1.5 py-0.5 rounded bg-slate-200 dark:bg-white/10 font-mono text-slate-500">ESC</kbd>
      </div>
      <div class="max-h-72 overflow-y-auto p-2 space-y-1 text-xs">
        {#if matches.length === 0}
          <div class="text-center text-slate-500 py-5">No matching commands.</div>
        {:else}
          {#each matches as m}
            <button
              type="button"
              onclick={() => { onClose(); m.run(); }}
              class="w-full flex items-center justify-between gap-2 px-3 py-2 rounded-xl hover:bg-emerald-500/15 text-left transition cursor-pointer"
            >
              <span class="font-bold truncate">{m.label}</span>
              <span class="text-[10px] text-slate-500 shrink-0">{m.meta}</span>
            </button>
          {/each}
        {/if}
      </div>
    </div>
  </div>
{/if}
