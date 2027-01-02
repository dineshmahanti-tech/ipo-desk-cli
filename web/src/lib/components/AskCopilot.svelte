<script lang="ts">
  /** Keep user questions local by default and surface only redacted reasoning/fallback telemetry. */
  import { MessageSquare, Send, Sparkles, X } from 'lucide-svelte';
  import { t, type LangCode } from '../i18n';
  import type { IpoEntry } from '../types';
  import { askWithEdgeBridge } from '../../intelligence/llmBridge';
  import type { ReasoningEffort } from '../../intelligence/ipoBrain';
  import { createTraceId, debugLog, safeErrorSummary } from '../../utils/debugLog';

  let {
    ipos = [],
    snapshotUpdatedIst = '',
    snapshotStatus = 'offline',
    snapshotNowMs = Date.now(),
    lang = 'en'
  }: {
    ipos?: IpoEntry[];
    snapshotUpdatedIst?: string;
    snapshotStatus?: string;
    snapshotNowMs?: number;
    lang?: LangCode;
  } = $props();

  let open = $state(false);
  let question = $state('');
  let busy = $state(false);
  let answer = $state('');
  let updatedIst = $state('');
  let answerSource = $state('');
  let askError = $state('');
  let followUps = $state<string[]>([]);
  let selectedEffort = $state<'auto' | ReasoningEffort>('auto');
  let allowOnline = $state(false);

  const PRESETS = [
    'Which IPO has the best EV/PAN right now?',
    'Summarize active risks in 3 lines.',
    'Compare QIB vs GMP demand today.'
  ];

  async function ask(q?: string) {
    const text = (q ?? question).trim();
    if (!text) {
      debugLog.debug('form.validation_failed', { form: 'ask', reason: 'question_required' });
      return;
    }
    const traceId = createTraceId();
    debugLog.time('ask.request', { traceId });
    debugLog.debug('ask.started', {
      reasoningEffort: selectedEffort,
      edgeAllowed: allowOnline
    }, { traceId });
    question = text;
    busy = true;
    answer = '';
    updatedIst = '';
    answerSource = '';
    askError = '';
    followUps = [];
    try {
      const reply = await askWithEdgeBridge(text, ipos, {
        snapshotUpdatedIst,
        snapshotStatus,
        nowMs: snapshotNowMs,
        allowEdge: allowOnline,
        ...(selectedEffort === 'auto' ? {} : { reasoningEffort: selectedEffort }),
        onToken: (partial) => { answer = partial; }
      });
      answer = reply.answer;
      updatedIst = reply.updatedIst;
      answerSource = reply.mode === 'edge' && reply.source === 'Verified live AI answer'
        ? t(lang, 'ask_live_badge')
        : reply.source;
      followUps = reply.followUps;
      debugLog.info('ask.completed', {
        mode: reply.mode,
        reasoningEffort: reply.reasoningEffort,
        fallbackReason: reply.fallbackReason || null
      }, { traceId });
    } catch (error) {
      debugLog.error('ask.failed', { summary: safeErrorSummary(error) }, { traceId });
      askError = 'This lookup could not be completed. Please try again.';
    } finally {
      busy = false;
      debugLog.timeEnd('ask.request', { outcome: askError ? 'failed' : 'completed' }, { traceId });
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
      <p class="text-[11px] text-slate-700 dark:text-slate-300">Answers use the loaded feed and local learning data. Educational framework only — not SEBI investment advice.</p>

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
      <label class="flex items-center justify-between gap-2 text-[10px] text-slate-600 dark:text-slate-400">
        <span>Reasoning effort</span>
        <select bind:value={selectedEffort} class="max-w-36 px-2 py-1 rounded-lg bg-white dark:bg-black border border-slate-300 dark:border-white/15 text-slate-900 dark:text-slate-100">
          <option value="auto">Auto by question</option>
          <option value="fast">Fast</option>
          <option value="balanced">Balanced</option>
          <option value="deep">Deep</option>
        </select>
      </label>
      <label class="flex items-start gap-2 text-[10px] text-slate-600 dark:text-slate-400">
        <input type="checkbox" bind:checked={allowOnline} class="mt-0.5 accent-emerald-500" />
        <span>Optional online AI for factual lookups; your Diary and readiness profile stay on this device.</span>
      </label>

      {#if busy}
        <div class="p-3 rounded-xl bg-slate-100 dark:bg-white/[0.04] text-slate-700 dark:text-slate-300 animate-pulse">
          {#if answer}{answer}{:else}Checking the current snapshot…{/if}
        </div>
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
      {#if askError}
        <p role="alert" class="text-[11px] text-rose-700 dark:text-rose-300">{askError}</p>
      {/if}
    </div>
  </div>
{/if}
