# WeLoveIPO — Complete Feature Inventory

A master reference mapping every implemented feature to its route, source files, and browser `localStorage` keys.

## Routes & Ownership
| Route | Component | Loading | Purpose |
|---|---|---|---|
| `/` | `web/src/App.svelte` | Eager | Live/closed IPO terminal, KPI strip, tabs, Ask AI copilot |
| `/play` | `web/src/lib/components/PlayPage.svelte` | Lazy chunk | Full-viewport `IPO Runner` 3-lane arcade awareness game |
| `/learn` | `web/src/lib/components/LearnPage.svelte` | Lazy chunk | Visual guides, Pre-Open simulator, Quick Check |
| `/tools` | `web/src/lib/components/ToolsPage.svelte` | Lazy chunk | Odds calculator, Reality Check, Wait-Room, My Diary |

## Feature Matrix
| Feature | Route | Key Files | `localStorage` Keys |
|---|---|---|---|
| Live IPO Cards, Race Bar, Slot Fit, Divergence | `/` | `web/src/lib/components/IpoCard.svelte` | `tracked_ipos`, `compare_ipos` |
| DRHP Bouncer (`30s X-Ray`) & Anchor Lock-In Chip | `/` | `web/src/utils/drhpBouncer.ts`, `IpoCard.svelte` | — |
| Quick Check (3-Tap) + FOMO 10s Timer + Red-Flag Bingo | `/` | `web/src/lib/components/QuickCheckModal.svelte`, `web/src/utils/decisionEngine.ts`, `web/src/utils/ipoAnalytics.ts` | — |
| Shareable 1-Tap PNG Report Card | `/` | `web/src/utils/reportCardCanvas.ts` | — |
| Smart Reminder `.ics` Calendar Export | `/` | `web/src/utils/icsExport.ts` | — |
| IPO Detail Drawer & AI Analyst Memo | `/` | `web/src/lib/components/IpoDrawer.svelte` | — |
| Ask AI Grounded Copilot | `/` | `web/src/lib/components/AskCopilot.svelte`, `infra/cloudflare-worker-cron/worker.js` | — |
| Velocity Chart (lazy ECharts) | `/` | `web/src/lib/components/VelocityChart.svelte` | — |
| Mobile Push Alerts (WhatsApp Opt-In + ntfy) | `/` | `web/src/App.svelte`, `web/src/lib/config.ts` | — |
| IPO Runner Game (3 modes, Level 1–4, SFX, Fakeouts) | `/play` | `web/src/game/ipoRunnerConfig.ts`, `ipoRunnerIcons.ts`, `ipoRunnerAudio.ts`, `ipoRunnerEngine.ts`, `PlayPage.svelte` | `weloveipo_runner_v2` |
| 10 Animated Inline SVG Visual Guides + Quick Check | `/learn` | `web/src/data/ipoLearnData.ts`, `web/src/lib/components/LearnVisuals.svelte`, `LearnPage.svelte` | — |
| Pre-Open Auction Simulator (`9:45–10:00 AM IST`) | `/learn` | `web/src/lib/components/PreOpenSimulator.svelte` | — |
| Family PAN Allotment Odds Calculator | `/tools` | `web/src/utils/decisionEngine.ts`, `ToolsPage.svelte` | — |
| GMP vs. Listing Reality Check, Rewind, Opportunity Cost, Sector Map | `/tools` | `web/src/utils/ipoAnalytics.ts`, `ToolsPage.svelte` | — |
| Allotment Day Pulse (Calm Waiting Room) | `/tools` | `web/src/lib/components/ToolsPage.svelte` | — |
| My IPO Diary, Streak/Luck Meter, Export/Import JSON | `/tools` | `web/src/utils/ipoDiaryStore.ts`, `ipoAnalytics.ts`, `ToolsPage.svelte` | `weloveipo_diary_v1` |
| IPO Wrapped PNG Card Generator | `/tools` | `web/src/utils/wrappedCanvas.ts` | reads `weloveipo_diary_v1` |
| OLED Dark / Light Theme Persistence | Global | `web/src/app.css`, `web/public/theme-init.js` | `weloveipo_theme` |
| Multi-Language i18n (`EN` / `తెలుగు` / `हिन्दी`) | Global | `web/src/lib/i18n.ts`, `HeaderBar.svelte` | `weloveipo_lang` |
| Command Palette (`Cmd/Ctrl + K`) | Global | `web/src/lib/components/CommandPalette.svelte` | — |
| 1-Tap Audio Readout (`speechSynthesis`) | `/`, `/learn` | `web/src/utils/speech.ts`, `IpoCard.svelte`, `LearnPage.svelte` | — |
| Self-Healing Core & Storage Guard | Global | `web/src/utils/storageGuard.ts`, `web/src/lib/api.ts`, `scripts/guard_checks.py` | `weloveipo_last_good_data` |
| Deterministic Own Intelligence Brain | `/` | `web/src/intelligence/ipoBrain.ts`, `IpoCard.svelte` | — |
| Human Mind Bias Engine & Personal Bias Mirror | `/`, `/tools` | `web/src/intelligence/humanMind.ts`, `QuickCheckModal.svelte`, `ToolsPage.svelte` | reads `weloveipo_diary_v1` |
| Local Zero-Hallucination RAG Q&A Engine | `/` | `web/src/intelligence/localAskEngine.ts`, `AskCopilot.svelte` | — |
| Edge LLM Bridge & Deep Research Prompt Exporter | `/` | `web/src/intelligence/llmBridge.ts`, `web/src/utils/llmContext.ts` | — |
| Investor Readiness Profile & Self-Check Diagnostics | `/learn`, `/tools` | `web/src/intelligence/readinessProfile.ts`, `LearnPage.svelte`, `ToolsPage.svelte` | `weloveipo_readiness_v1` |
| Standalone Internal Status Page | separate | `status-site/index.html`, `docs/status.html` | — |
