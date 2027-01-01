/* Telemetry-free cross-module Investor Readiness Profile (100% localStorage).
 * Connects /learn terms viewed, /play game progress, and /tools diary outcomes
 * to personalize educational suggestions without any tracking or server calls.
 */
import { LEARN_ITEMS } from '../data/ipoLearnData';
import { STORAGE_KEY as RUNNER_STORAGE_KEY } from '../game/ipoRunnerConfig';
import { getStorageHealth, safeGetStorage, safeSetStorage } from '../utils/storageGuard';
import type { DiaryEntry } from '../utils/ipoDiaryStore';

const PROFILE_KEY = 'weloveipo_readiness_v1';

export interface ReadinessProfile {
  learnedIds: string[];
  quickChecksRun: number;
  lastUpdatedAt: number;
}

export interface ReadinessSummary {
  score: number; // 0-100
  level: 'Beginner' | 'Aware Applicant' | 'Disciplined Investor' | 'IPO Analyst';
  learnedCount: number;
  totalLearnTerms: number;
  diaryCount: number;
  nextRecommendedId: string;
  nextRecommendedTitle: string;
  storage: { ok: boolean; usedKb: number; keyCount: number };
}

function loadProfile(): ReadinessProfile {
  const raw = safeGetStorage(PROFILE_KEY);
  if (!raw) return { learnedIds: [], quickChecksRun: 0, lastUpdatedAt: Date.now() };
  try {
    const parsed = JSON.parse(raw) as Partial<ReadinessProfile>;
    const learnedIds = Array.isArray(parsed.learnedIds)
      ? parsed.learnedIds.filter((x): x is string => typeof x === 'string' && x.length <= 64).slice(0, 50)
      : [];
    const quickChecksRun = typeof parsed.quickChecksRun === 'number' && Number.isFinite(parsed.quickChecksRun)
      ? Math.max(0, Math.min(9999, Math.round(parsed.quickChecksRun)))
      : 0;
    return { learnedIds, quickChecksRun, lastUpdatedAt: Number(parsed.lastUpdatedAt || Date.now()) };
  } catch {
    return { learnedIds: [], quickChecksRun: 0, lastUpdatedAt: Date.now() };
  }
}

export function recordLearnTermViewed(termId: string): void {
  if (!termId) return;
  const p = loadProfile();
  if (!p.learnedIds.includes(termId)) {
    p.learnedIds = [...p.learnedIds, termId].slice(0, 50);
    p.lastUpdatedAt = Date.now();
    safeSetStorage(PROFILE_KEY, JSON.stringify(p));
  }
}

export function recordQuickCheckOpened(): void {
  const p = loadProfile();
  p.quickChecksRun += 1;
  p.lastUpdatedAt = Date.now();
  safeSetStorage(PROFILE_KEY, JSON.stringify(p));
}

export function computeReadinessSummary(diaryEntries: DiaryEntry[]): ReadinessSummary {
  const profile = loadProfile();
  const totalLearnTerms = LEARN_ITEMS.length;
  const learnedSet = new Set(profile.learnedIds);

  // Pull glossary terms unlocked in /play IPO Runner if present.
  const runnerRaw =
    safeGetStorage(RUNNER_STORAGE_KEY) ||
    safeGetStorage('weloveipo_runner_v1') ||
    safeGetStorage('ipo_runner_save');
  if (runnerRaw) {
    try {
      const r = JSON.parse(runnerRaw) as { unlockedGlossaryIds?: string[] };
      if (Array.isArray(r.unlockedGlossaryIds)) {
        for (const id of r.unlockedGlossaryIds) {
          if (typeof id === 'string') learnedSet.add(id);
        }
      }
    } catch {
      // Ignore malformed runner save.
    }
  }

  const learnedCount = Math.min(totalLearnTerms, learnedSet.size);
  const learnPts = totalLearnTerms > 0 ? (learnedCount / totalLearnTerms) * 55 : 0;
  const diaryPts = Math.min(30, diaryEntries.length * 6);
  const checkPts = Math.min(15, profile.quickChecksRun * 3);
  const score = Math.max(0, Math.min(100, Math.round(learnPts + diaryPts + checkPts)));

  const level: ReadinessSummary['level'] =
    score >= 80 ? 'IPO Analyst' : score >= 55 ? 'Disciplined Investor' : score >= 30 ? 'Aware Applicant' : 'Beginner';

  const nextTerm = LEARN_ITEMS.find((it) => !learnedSet.has(it.id)) || LEARN_ITEMS[0];

  return {
    score,
    level,
    learnedCount,
    totalLearnTerms,
    diaryCount: diaryEntries.length,
    nextRecommendedId: nextTerm?.id || 'qib',
    nextRecommendedTitle: nextTerm?.title || 'QIB Demand',
    storage: getStorageHealth()
  };
}
