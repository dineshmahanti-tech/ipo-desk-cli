<script lang="ts">
  import { MessageSquare, Send, Sparkles, X } from 'lucide-svelte';
  import { getRefreshWorkerUrl } from '../config';
  import { LEARN_ITEMS } from '../../data/ipoLearnData';
  import { t, type LangCode } from '../i18n';
  import type { IpoEntry } from '../types';

  let { ipos = [], lang = 'en' }: { ipos?: IpoEntry[]; lang?: LangCode } = $props();

  let open = $state(false);
  let question = $state('');
  let busy = $state(false);
  let answer = $state('');
  let updatedIst = $state('');
  let answerSource = $state('');

  const PRESETS = [
    'Which IPO has the best EV/PAN right now?',
    'Summarize active risks in 3 lines.',
    'Compare QIB vs GMP demand today.'
  ];

  function localFallbackAnswer(q: string): string {
    const ql = q.toLowerCase();
    const active = ipos.filter((i) => ['open', 'closing_today'].includes(i.lifecycle_stage || ''));
    const pool = active.length > 0 ? active : ipos;

    if (ql.includes('ev') || ql.includes('best') || ql.includes('top')) {
      const sorted = [...pool].sort((a, b) => Number(b.ev_per_pan || 0) - Number(a.ev_per_pan || 0));
      const top = sorted[0];
      if (top) {
        return `Top EV/PAN in the current snapshot: ${top.name} (EV ₹${Number(top.ev_per_pan || 0).toLocaleString('en-IN')}, QIB ${top.sub_qib ?? 0}x, GMP ${top.gmp_text || 'N/A'}, verdict: ${top.verdict}). Educational only — not SEBI advice.`;
      }
    }

    if (ql.includes('risk') || ql.includes('trap') || ql.includes('ofs')) {
      const risky = pool.filter((i) => Number(i.gmp_pct || 0) >= 15 && Number(i.sub_qib || 0) < 2);
      if (risky.length > 0) {
        return `Watch-list hype risk (high GMP, low QIB): ${risky.map((r) => `${r.name} (GMP ${r.gmp_pct}%, QIB ${r.sub_qib ?? 0}x)`).join(', ')}. Check DRHP promoter exit/OFS & Day-3 QIB before applying.`;
      }
      return 'No extreme GMP-vs-QIB divergence flagged in the current snapshot. Still check Fresh vs. OFS, P/E vs. peers, and Day-3 QIB after 2:00 PM IST.';
    }

    if (ql.includes('qib') && ql.includes('gmp') && pool.length > 0) {
      const lines = pool.slice(0, 3).map((i) => `${i.name}: QIB ${i.sub_qib ?? 0}x vs GMP ${i.gmp_text || 'N/A'}`);
      return `Live QIB vs. GMP snapshot — ${lines.join(' | ')}. Strong QIB backing matters more than unofficial GMP hype.`;
    }

    const learnMatch = LEARN_ITEMS.find(
      (it) =>
        ql.includes(it.id.replace('-', ' ')) ||
        it.title.toLowerCase().split(' ').some((w) => w.length > 2 && ql.includes(w)) ||
        (it.aliases || []).some((a) => ql.includes(a.toLowerCase()))
    );
    if (learnMatch) {
      return `${learnMatch.title}: ${learnMatch.simpleMeaning} Example: ${learnMatch.example}`;
    }

    return 'Try asking about "best EV/PAN", "active risks", "QIB vs GMP", or any IPO term (OFS, GMP, Anchor, P/E, Allotment). Educational only — not SEBI advice.';
  }

  async function ask(q?: string) {
    const text = (q ?? question).trim();
    if (!text) return;
    question = text;
    busy = true;
    answer = '';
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
        answerSource = data.provider === 'deterministic' ? t(lang, 'ask_local_badge') : t(lang, 'ask_live_badge');
      } else {
        answer = localFallbackAnswer(text);
        updatedIst = '';
        answerSource = t(lang, 'ask_local_badge');
      }
    } catch {
      answer = localFallbackAnswer(text);
      updatedIst = '';
      answerSource = t(lang, 'ask_local_badge');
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
        <div class="p-3.5 rounded-2xl bg-emerald-500/10 border border-emerald-500/25 space-y-1 leading-relaxed text-slate-900 dark:text-slate-100">
          <p>{answer}</p>
          {#if updatedIst || answerSource}
            <div class="text-[10px] text-slate-600 dark:text-slate-400">
              {#if answerSource}{answerSource}{/if}{#if updatedIst && answerSource} · {/if}{#if updatedIst}Snapshot: {updatedIst}{/if}
            </div>
          {/if}
        </div>
      {/if}
    </div>
  </div>
{/if}
