<script lang="ts">
  import { MessageSquare, Send, Sparkles, X } from 'lucide-svelte';
  import { getRefreshWorkerUrl } from '../config';
  import { t, type LangCode } from '../i18n';
  import type { IpoEntry } from '../types';
  import { answerLocally } from '../../intelligence/localAskEngine';

  let { ipos = [], lang = 'en' }: { ipos?: IpoEntry[]; lang?: LangCode } = $props();

  let open = $state(false);
  let question = $state('');
  let busy = $state(false);
  let answer = $state('');
  let updatedIst = $state('');
  let answerSource = $state('');
  let followUps = $state<string[]>([]);

  const PRESETS = [
    'Which IPO has the best EV/PAN right now?',
    'Summarize active risks in 3 lines.',
    'Compare QIB vs GMP demand today.'
  ];

  function applyLocal(text: string) {
    const local = answerLocally(text, ipos);
    answer = local.answer;
    updatedIst = '';
    answerSource = local.source;
    followUps = local.followUps;
  }

  async function ask(q?: string) {
    const text = (q ?? question).trim();
    if (!text) return;
    question = text;
    busy = true;
    answer = '';
    followUps = [];
    try {
      const ctrl = new AbortController();
      const timeout = setTimeout(() => ctrl.abort(), 7000);
      const resp = await fetch(`${getRefreshWorkerUrl()}/ask`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: text }),
        signal: ctrl.signal
      });
      clearTimeout(timeout);
      const data = (await resp.json().catch(() => ({}))) as {
        answer?: string;
        updated_ist?: string;
        provider?: string;
      };
      if (resp.ok && data.answer) {
        answer = data.answer;
        updatedIst = data.updated_ist || '';
        answerSource = data.provider === 'deterministic' ? 'Source: Live Feed' : t(lang, 'ask_live_badge');
        followUps = ['Summarize active risks', 'Explain OFS vs Fresh Issue'];
      } else {
        applyLocal(text);
      }
    } catch {
      applyLocal(text);
    } finally {
      busy = false;
    }
  }
</script>

<button
  type="button"
  onclick={() => (open = true)}
  aria-label="Ask WeLoveIPO Copilot"
  class="fixed bottom-16 lg:bottom-5 right-4 z-30 inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-full bg-gradient-to-r from-emerald-500 to-teal-500 text-slate-950 font-extrabold text-xs shadow-lg hover:scale-[1.03] pill-ease cursor-pointer"
>
  <Sparkles class="w-4 h-4" />
  <span>Ask AI</span>
</button>

{#if open}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div onclick={() => (open = false)} class="fixed inset-0 z-50 bg-black/80 flex items-end sm:items-center justify-center sm:p-4">
    <div onclick={(e) => e.stopPropagation()} class="sheet-rise glass-panel rounded-t-3xl sm:rounded-3xl max-w-md w-full p-5 space-y-3 text-xs relative">
      <button type="button" onclick={() => (open = false)} aria-label="Close copilot" class="absolute top-4 right-4 cursor-pointer">
        <X class="w-4 h-4" />
      </button>
      <div class="flex items-center gap-2">
        <MessageSquare class="w-4 h-4 text-emerald-400" />
        <h3 class="text-base font-extrabold">{t(lang, 'ask_title')}</h3>
      </div>
      <p class="text-[11px] text-slate-700 dark:text-slate-300">Answers stay grounded in live IPO metrics with instant offline fallback. Educational only — not SEBI advice.</p>

      <div class="flex flex-wrap gap-1.5">
        {#each PRESETS as p (p)}
          <button
            type="button"
            onclick={() => ask(p)}
            class="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-white/[0.06] hover:bg-emerald-500/20 border border-slate-300 dark:border-white/10 text-[10px] font-semibold cursor-pointer"
          >
            {p}
          </button>
        {/each}
      </div>

      <form
        onsubmit={(e) => { e.preventDefault(); ask(); }}
        class="flex gap-1.5"
      >
        <input
          bind:value={question}
          placeholder={t(lang, 'ask_placeholder')}
          aria-label="Ask a question about live IPOs"
          class="flex-1 min-w-0 px-3 py-2 rounded-xl bg-slate-100 dark:bg-black/30 border border-slate-300 dark:border-white/15 outline-none focus:border-emerald-400 text-xs"
        />
        <button
          type="submit"
          disabled={busy}
          aria-label="Send question"
          class="px-3 py-2 rounded-xl bg-emerald-500 text-slate-950 font-bold cursor-pointer disabled:opacity-50"
        >
          <Send class="w-3.5 h-3.5" />
        </button>
      </form>

      {#if busy}
        <div class="p-3 rounded-xl bg-slate-100 dark:bg-white/[0.04] text-slate-700 dark:text-slate-300 animate-pulse">Thinking against live Fact Packet...</div>
      {:else if answer}
        <div class="p-3.5 rounded-2xl bg-emerald-500/10 border border-emerald-500/25 space-y-2 leading-relaxed text-slate-900 dark:text-slate-100">
          <p>{answer}</p>
          {#if updatedIst || answerSource}
            <div class="inline-flex items-center gap-1.5 text-[10px] font-bold text-emerald-800 dark:text-emerald-300 bg-emerald-500/10 px-2 py-0.5 rounded-md border border-emerald-500/20">
              {#if answerSource}{answerSource}{/if}{#if updatedIst && answerSource} · {/if}{#if updatedIst}{updatedIst}{/if}
            </div>
          {/if}
          {#if followUps.length > 0}
            <div class="flex flex-wrap gap-1 pt-1">
              {#each followUps as f (f)}
                <button
                  type="button"
                  onclick={() => ask(f)}
                  class="px-2 py-0.5 rounded-md bg-white/80 dark:bg-black/40 border border-slate-300 dark:border-white/10 text-[9.5px] font-semibold cursor-pointer hover:border-emerald-400"
                >
                  {f}
                </button>
              {/each}
            </div>
          {/if}
        </div>
      {/if}
    </div>
  </div>
{/if}
