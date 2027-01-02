<script lang="ts">
  /** Filter and invoke route, theme, locale, IPO, and learning commands from the keyboard palette. */
  import { BookOpen, Calculator, Gamepad2, Moon, Search, Sparkles, Sun, X } from 'lucide-svelte';
  import type { IpoEntry } from '../types';
  import { LEARN_ITEMS } from '../../data/ipoLearnData';
  import { LANG_OPTIONS, t, type LangCode } from '../i18n';

  let {
    open,
    lang = 'en',
    dark,
    ipos,
    onClose,
    onSelectIpo,
    onOpenPlay,
    onOpenLearn,
    onOpenTools,
    onToggleTheme,
    onChangeLang
  }: {
    open: boolean;
    lang?: LangCode;
    dark: boolean;
    ipos: IpoEntry[];
    onClose: () => void;
    onSelectIpo: (ipo: IpoEntry) => void;
    onOpenPlay: () => void;
    onOpenLearn: (hash?: string) => void;
    onOpenTools: () => void;
    onToggleTheme: () => void;
    onChangeLang: (lang: LangCode) => void;
  } = $props();

  let query = $state('');
  let inputEl = $state<HTMLInputElement | null>(null);

  $effect(() => {
    if (open) {
      query = '';
      setTimeout(() => inputEl?.focus(), 20);
    }
  });

  type CmdItem = { id: string; group: string; label: string; sub: string; run: () => void };

  const allItems = $derived.by((): CmdItem[] => {
    const q = query.trim().toLowerCase();
    const items: CmdItem[] = [
      { id: 'route-play', group: 'Quick Jump', label: 'IPO Runner (/play)', sub: '3-lane endless runner awareness game', run: () => { onClose(); onOpenPlay(); } },
      { id: 'route-learn', group: 'Quick Jump', label: 'IPO Learn Hub (/learn)', sub: 'Visual guides & Pre-Open simulator', run: () => { onClose(); onOpenLearn(); } },
      { id: 'route-tools', group: 'Quick Jump', label: 'Retail Tools & Diary (/tools)', sub: 'Odds calculator, Reality Check, Wrapped', run: () => { onClose(); onOpenTools(); } },
      { id: 'action-theme', group: 'Quick Jump', label: dark ? 'Switch to Light Mode' : 'Switch to OLED Dark Mode', sub: 'Toggle appearance immediately', run: () => { onToggleTheme(); onClose(); } },
      ...LANG_OPTIONS.map((opt) => ({
        id: `action-lang-${opt.code}`,
        group: 'Language',
        label: opt.label,
        sub: lang === opt.code ? 'Currently active' : `Switch to ${opt.label}`,
        run: () => { onChangeLang(opt.code); onClose(); }
      }))
    ];

    for (const ipo of ipos.slice(0, 20)) {
      items.push({
        id: `ipo-${ipo.name}`,
        group: 'IPOs',
        label: ipo.name,
        sub: `${ipo.is_sme ? 'SME' : 'Mainboard'} · ${ipo.verdict} · GMP ${ipo.gmp_text || 'N/A'}`,
        run: () => { onClose(); onSelectIpo(ipo); }
      });
    }

    for (const term of LEARN_ITEMS) {
      items.push({
        id: `learn-${term.id}`,
        group: 'Learn Terms',
        label: term.title,
        sub: term.category,
        run: () => { onClose(); onOpenLearn(term.id); }
      });
    }

    if (!q) return items.slice(0, 12);
    return items.filter(
      (i) => i.label.toLowerCase().includes(q) || i.sub.toLowerCase().includes(q) || i.group.toLowerCase().includes(q)
    ).slice(0, 14);
  });
</script>

{#if open}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div onclick={onClose} class="fixed inset-0 z-[70] bg-black/80 flex items-start justify-center pt-[12vh] px-3">
    <div
      onclick={(e) => e.stopPropagation()}
      role="dialog"
      tabindex="-1"
      aria-modal="true"
      aria-label="Quick jump command palette"
      class="sheet-rise glass-panel rounded-2xl max-w-lg w-full overflow-hidden border border-slate-300 dark:border-[#222222] shadow-2xl"
    >
      <div class="flex items-center gap-2 px-3.5 py-3 border-b border-slate-200 dark:border-[#222222]">
        <Search class="w-4 h-4 text-emerald-500 shrink-0" />
        <input
          bind:this={inputEl}
          bind:value={query}
          placeholder={t(lang, 'cmd_placeholder')}
          class="flex-1 bg-transparent text-xs sm:text-sm outline-none text-slate-900 dark:text-slate-100 placeholder:text-slate-500"
        />
        <button type="button" onclick={onClose} aria-label="Close search" class="p-1 rounded-lg hover:bg-slate-200 dark:hover:bg-white/10 cursor-pointer">
          <X class="w-4 h-4" />
        </button>
      </div>

      <div class="max-h-[55vh] overflow-y-auto p-2 space-y-1">
        {#if allItems.length === 0}
          <div class="p-6 text-center text-xs text-slate-500">{t(lang, 'cmd_empty')}</div>
        {:else}
          {#each allItems as item (item.id)}
            <button
              type="button"
              onclick={item.run}
              class="w-full text-left px-3 py-2 rounded-xl hover:bg-emerald-500/15 transition flex items-center justify-between gap-2 cursor-pointer"
            >
              <div class="flex items-center gap-2.5 min-w-0">
                {#if item.id === 'route-play'}
                  <Gamepad2 class="w-4 h-4 text-emerald-500 shrink-0" />
                {:else if item.id === 'route-learn' || item.group === 'Learn Terms'}
                  <BookOpen class="w-4 h-4 text-sky-500 shrink-0" />
                {:else if item.id === 'route-tools'}
                  <Calculator class="w-4 h-4 text-amber-500 shrink-0" />
                {:else if item.id === 'action-theme'}
                  {#if dark}<Sun class="w-4 h-4 text-amber-400 shrink-0" />{:else}<Moon class="w-4 h-4 text-slate-600 shrink-0" />{/if}
                {:else}
                  <Sparkles class="w-4 h-4 text-emerald-500 shrink-0" />
                {/if}
                <div class="min-w-0">
                  <div class="text-xs font-bold truncate">{item.label}</div>
                  <div class="text-[10px] text-slate-500 dark:text-slate-400 truncate">{item.sub}</div>
                </div>
              </div>
              <span class="text-[9px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-100 dark:bg-white/[0.06] text-slate-500 dark:text-slate-400 shrink-0">
                {item.group}
              </span>
            </button>
          {/each}
        {/if}
      </div>

      <div class="px-3.5 py-2 border-t border-slate-200 dark:border-[#222222] text-[10px] text-slate-500 flex items-center justify-between">
        <span>Jump instantly with <kbd class="px-1 py-0.5 rounded bg-slate-200 dark:bg-white/10 font-mono">⌘K</kbd> / <kbd class="px-1 py-0.5 rounded bg-slate-200 dark:bg-white/10 font-mono">Ctrl+K</kbd></span>
        <span>ESC to close</span>
      </div>
    </div>
  </div>
{/if}
