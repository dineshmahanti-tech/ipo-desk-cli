<script lang="ts">
  /** Render an illustrative SVG lesson diagram from the selected learning item's visual type. */
  import type { LearnItem } from '../../data/ipoLearnData';
  let { visual }: { visual: LearnItem['visual'] } = $props();
</script>

<!-- Why: A fixed SVG viewBox keeps lesson coordinates proportional on narrow mobile screens. -->
<div class="relative w-full h-36 rounded-2xl bg-slate-100 dark:bg-[#060608] border border-slate-200 dark:border-[#1f1f23] flex items-center justify-center overflow-hidden p-2">
  <span class="absolute right-2 top-2 z-10 rounded bg-slate-200/90 px-1.5 py-0.5 text-[8px] font-bold text-slate-600 dark:bg-black/80 dark:text-slate-300">Illustrative</span>
  {#if visual === 'qib'}
    <svg viewBox="0 0 240 110" class="w-full h-full" aria-hidden="true">
      <text x="58" y="102" font-size="10" text-anchor="middle" fill="#64748b" font-weight="700">Day 1</text>
      <text x="120" y="102" font-size="10" text-anchor="middle" fill="#64748b" font-weight="700">Day 2</text>
      <text x="182" y="102" font-size="10" text-anchor="middle" fill="#10b981" font-weight="800">Day 3</text>
      <rect x="40" y="72" width="36" height="16" rx="4" fill="#64748b" opacity="0.45" />
      <rect x="102" y="54" width="36" height="34" rx="4" fill="#f59e0b" opacity="0.7" />
      <rect x="164" y="14" width="36" height="74" rx="4" fill="#10b981" class="svg-grow" />
      <text x="182" y="11" font-size="9" text-anchor="middle" fill="#10b981" font-weight="800">45x</text>
    </svg>
  {:else if visual === 'buckets'}
    <svg viewBox="0 0 240 110" class="w-full h-full" aria-hidden="true">
      <rect x="26" y="34" width="46" height="54" rx="6" fill="none" stroke="#10b981" stroke-width="2" />
      <rect x="28" y="42" width="42" height="44" rx="4" fill="#10b981" opacity="0.65" class="svg-pulse" />
      <text x="49" y="102" font-size="9.5" text-anchor="middle" fill="#10b981" font-weight="800">QIB</text>
      <rect x="97" y="34" width="46" height="54" rx="6" fill="none" stroke="#f59e0b" stroke-width="2" />
      <rect x="99" y="52" width="42" height="34" rx="4" fill="#f59e0b" opacity="0.65" />
      <text x="120" y="102" font-size="9.5" text-anchor="middle" fill="#f59e0b" font-weight="800">NII</text>
      <rect x="168" y="34" width="46" height="54" rx="6" fill="none" stroke="#f43f5e" stroke-width="2" />
      <rect x="170" y="36" width="42" height="50" rx="4" fill="#f43f5e" opacity="0.7" class="svg-pulse" />
      <text x="191" y="102" font-size="9.5" text-anchor="middle" fill="#f43f5e" font-weight="800">Retail</text>
    </svg>
  {:else if visual === 'fresh_ofs'}
    <svg viewBox="0 0 240 110" class="w-full h-full" aria-hidden="true">
      <circle cx="38" cy="55" r="20" fill="#10b981" opacity="0.18" stroke="#10b981" stroke-width="2" />
      <text x="38" y="59" font-size="11" text-anchor="middle" fill="#10b981" font-weight="900">Your ₹</text>
      <path d="M62 46 L142 28" stroke="#10b981" stroke-width="2.5" stroke-dasharray="6 4" class="svg-flow" />
      <rect x="148" y="14" width="76" height="30" rx="6" fill="#10b981" opacity="0.18" stroke="#10b981" stroke-width="1.8" />
      <text x="186" y="33" font-size="9.5" text-anchor="middle" fill="#10b981" font-weight="800">Factory/Growth</text>
      <path d="M62 64 L142 82" stroke="#f43f5e" stroke-width="2.5" stroke-dasharray="6 4" class="svg-flow" />
      <rect x="148" y="66" width="76" height="30" rx="6" fill="#f43f5e" opacity="0.18" stroke="#f43f5e" stroke-width="1.8" />
      <text x="186" y="85" font-size="9.5" text-anchor="middle" fill="#f43f5e" font-weight="800">Exit Promoters</text>
    </svg>
  {:else if visual === 'gmp_scale'}
    <svg viewBox="0 0 240 110" class="w-full h-full" aria-hidden="true">
      <line x1="120" y1="24" x2="120" y2="92" stroke="#64748b" stroke-width="3" />
      <rect x="92" y="90" width="56" height="6" rx="3" fill="#64748b" />
      <g class="svg-tilt">
        <line x1="48" y1="42" x2="192" y2="42" stroke="#94a3b8" stroke-width="3" />
        <circle cx="56" cy="56" r="16" fill="#f43f5e" opacity="0.22" stroke="#f43f5e" stroke-width="2" />
        <text x="56" y="60" font-size="9" text-anchor="middle" fill="#f43f5e" font-weight="800">GMP</text>
        <circle cx="184" cy="56" r="16" fill="#10b981" opacity="0.22" stroke="#10b981" stroke-width="2" />
        <text x="184" y="60" font-size="9" text-anchor="middle" fill="#10b981" font-weight="800">QIB</text>
      </g>
    </svg>
  {:else if visual === 'fundamentals'}
    <svg viewBox="0 0 240 110" class="w-full h-full" aria-hidden="true">
      <path d="M120 12 L172 28 L162 72 L120 98 L78 72 L68 28 Z" fill="#10b981" opacity="0.14" stroke="#10b981" stroke-width="2.4" />
      <text x="120" y="42" font-size="9" text-anchor="middle" fill="#10b981" font-weight="800">✓ Sales · ✓ Margin</text>
      <text x="120" y="58" font-size="9" text-anchor="middle" fill="#10b981" font-weight="800">✓ Low Debt · ✓ Cash</text>
      <text x="120" y="74" font-size="9" text-anchor="middle" fill="#10b981" font-weight="800">✓ Fair P/E</text>
    </svg>
  {:else if visual === 'pe_valuation'}
    <svg viewBox="0 0 240 110" class="w-full h-full" aria-hidden="true">
      <rect x="44" y="20" width="52" height="68" rx="6" fill="#f43f5e" opacity="0.25" stroke="#f43f5e" stroke-width="2" />
      <text x="70" y="58" font-size="13" text-anchor="middle" fill="#f43f5e" font-weight="900">80x</text>
      <text x="70" y="102" font-size="9.5" text-anchor="middle" fill="#f43f5e" font-weight="700">Pricey IPO</text>
      <rect x="144" y="54" width="52" height="34" rx="6" fill="#10b981" opacity="0.25" stroke="#10b981" stroke-width="2" />
      <text x="170" y="75" font-size="13" text-anchor="middle" fill="#10b981" font-weight="900">25x</text>
      <text x="170" y="102" font-size="9.5" text-anchor="middle" fill="#10b981" font-weight="700">Peer Avg</text>
    </svg>
  {:else if visual === 'anchor_lock'}
    <svg viewBox="0 0 240 110" class="w-full h-full" aria-hidden="true">
      <rect x="34" y="34" width="66" height="50" rx="8" fill="#10b981" opacity="0.16" stroke="#10b981" stroke-width="2" />
      <path d="M52 34 A15 15 0 0 1 82 34" fill="none" stroke="#10b981" stroke-width="2.5" />
      <text x="67" y="64" font-size="11" text-anchor="middle" fill="#10b981" font-weight="900">30 Days</text>
      <rect x="140" y="34" width="66" height="50" rx="8" fill="#f59e0b" opacity="0.16" stroke="#f59e0b" stroke-width="2" />
      <path d="M158 34 A15 15 0 0 1 188 34" fill="none" stroke="#f59e0b" stroke-width="2.5" />
      <text x="173" y="64" font-size="11" text-anchor="middle" fill="#f59e0b" font-weight="900">90 Days</text>
      <path d="M106 59 L134 59" stroke="#94a3b8" stroke-width="2" stroke-dasharray="4 3" class="svg-flow" />
    </svg>
  {:else if visual === 'odds'}
    <svg viewBox="0 0 240 110" class="w-full h-full" aria-hidden="true">
      {#each [0, 1, 2, 3, 4, 5, 6, 7, 8, 9] as idx (idx)}
        <circle
          cx={36 + (idx % 5) * 42}
          cy={36 + Math.floor(idx / 5) * 34}
          r="12"
          fill={idx === 2 ? '#10b981' : '#64748b'}
          opacity={idx === 2 ? '0.95' : '0.35'}
          class={idx === 2 ? 'svg-pulse' : ''}
        />
      {/each}
      <text x="120" y="102" font-size="9.5" text-anchor="middle" fill="#94a3b8" font-weight="700">10x Sub = 1 winner in 10 applicants</text>
    </svg>
  {:else if visual === 'listing_path'}
    <svg viewBox="0 0 240 110" class="w-full h-full" aria-hidden="true">
      <circle cx="34" cy="56" r="14" fill="#38bdf8" opacity="0.25" stroke="#38bdf8" stroke-width="2" />
      <text x="34" y="60" font-size="8.5" text-anchor="middle" fill="#38bdf8" font-weight="900">Day 1</text>
      <path d="M50 52 L144 26" stroke="#f59e0b" stroke-width="2.5" stroke-dasharray="6 4" class="svg-flow" />
      <text x="184" y="29" font-size="9.5" text-anchor="middle" fill="#f59e0b" font-weight="800">Book Profit</text>
      <path d="M50 60 L144 82" stroke="#10b981" stroke-width="2.5" stroke-dasharray="6 4" class="svg-flow" />
      <text x="184" y="85" font-size="9.5" text-anchor="middle" fill="#10b981" font-weight="800">Hold &amp; Grow</text>
    </svg>
  {:else}
    <svg viewBox="0 0 240 110" class="w-full h-full" aria-hidden="true">
      <rect x="34" y="18" width="172" height="74" rx="10" fill="#f43f5e" opacity="0.12" stroke="#f43f5e" stroke-width="2" />
      <text x="120" y="42" font-size="9.5" text-anchor="middle" fill="#f43f5e" font-weight="800">⚠ Sudden Pre-IPO Profit Jump</text>
      <text x="120" y="60" font-size="9.5" text-anchor="middle" fill="#f43f5e" font-weight="800">⚠ Related-Party Transactions</text>
      <text x="120" y="78" font-size="9.5" text-anchor="middle" fill="#f43f5e" font-weight="800">⚠ Debt-Only Use of Funds</text>
    </svg>
  {/if}
</div>

<style>
  @keyframes svgFlow { to { stroke-dashoffset: -20; } }
  @keyframes svgPulse { 0%, 100% { opacity: 0.45; } 50% { opacity: 1; } }
  @keyframes svgTilt { 0%, 100% { transform: rotate(-4deg); } 50% { transform: rotate(4deg); } }
  .svg-flow { animation: svgFlow 1.8s linear infinite; }
  .svg-pulse { animation: svgPulse 2s ease-in-out infinite; }
  .svg-tilt { transform-origin: 120px 42px; animation: svgTilt 3s ease-in-out infinite; }
  @media (prefers-reduced-motion: reduce) {
    .svg-flow, .svg-pulse, .svg-tilt { animation: none; }
  }
</style>
