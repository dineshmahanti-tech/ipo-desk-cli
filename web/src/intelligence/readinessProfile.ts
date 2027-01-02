/** Keep the investor readiness profile local while joining learning, game, and diary signals. */
import { LEARN_ITEMS } from '../data/ipoLearnData';
import { STORAGE_KEY as RUNNER_STORAGE_KEY } from '../game/ipoRunnerConfig';
import { getStorageHealth, safeGetStorage, safeSetStorage } from '../utils/storageGuard';
import { debugLog } from '../utils/debugLog';
import type { DiaryEntry } from '../utils/ipoDiaryStore';

const PROFILE_KEY = 'weloveipo_readiness_v1';
const PROFILE_SCHEMA_VERSION = 2;
const VALID_TERM_IDS = new Set(LEARN_ITEMS.map((item) => item.id));

export interface ReadinessProfile {
  schemaVersion: number;
  learnedIds: string[];
  quickChecksRun: number;
  lastUpdatedAt: number;
}

export interface ReadinessSummary {
  score: number; // 0-100
  level: 'Beginner' | 'Aware Applicant' | 'Disciplined Investor' | 'IPO Analyst';
  experienceLevel: 'Beginner' | 'Intermediate' | 'Pro';
  learnedCount: number;
  totalLearnTerms: number;
  diaryCount: number;
  nextRecommendedId: string;
  nextRecommendedTitle: string;
  storage: { ok: boolean; usedKb: number; keyCount: number };
}

function loadProfile(): ReadinessProfile {
  const raw = safeGetStorage(PROFILE_KEY);
  if (!raw) return { schemaVersion: PROFILE_SCHEMA_VERSION, learnedIds: [], quickChecksRun: 0, lastUpdatedAt: Date.now() };
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error('Invalid readiness profile');
    const source = parsed as Partial<ReadinessProfile>;
    const learnedIds = Array.isArray(source.learnedIds)
      ? [...new Set(source.learnedIds.filter((x): x is string => typeof x === 'string' && VALID_TERM_IDS.has(x)))].slice(0, 50)
      : [];
    const quickChecksRun = typeof source.quickChecksRun === 'number' && Number.isFinite(source.quickChecksRun)
      ? Math.max(0, Math.min(9999, Math.round(source.quickChecksRun)))
      : 0;
    const lastUpdatedAt = typeof source.lastUpdatedAt === 'number' && Number.isFinite(source.lastUpdatedAt) && source.lastUpdatedAt > 0
      ? source.lastUpdatedAt
      : Date.now();
    const repaired = {
      schemaVersion: PROFILE_SCHEMA_VERSION,
      learnedIds,
      quickChecksRun,
      lastUpdatedAt
    };
    const expectedKeys = ['schemaVersion', 'learnedIds', 'quickChecksRun', 'lastUpdatedAt'];
    const keysMatch = Object.keys(source).length === expectedKeys.length &&
      expectedKeys.every((key) => Object.prototype.hasOwnProperty.call(source, key));
    if (
      !keysMatch ||
      source.schemaVersion !== PROFILE_SCHEMA_VERSION ||
      JSON.stringify(source.learnedIds) !== JSON.stringify(learnedIds) ||
      source.quickChecksRun !== quickChecksRun ||
      source.lastUpdatedAt !== lastUpdatedAt
    ) {
      // Why: Normalize older profile shapes on read so every later writer can rely on the current schema.
      safeSetStorage(PROFILE_KEY, JSON.stringify(repaired));
      debugLog.info('storage.readiness_profile_repaired', {
        schemaChanged: source.schemaVersion !== PROFILE_SCHEMA_VERSION,
        fieldsRepaired: !keysMatch || JSON.stringify(source.learnedIds) !== JSON.stringify(learnedIds)
          || source.quickChecksRun !== quickChecksRun || source.lastUpdatedAt !== lastUpdatedAt
      });
    }
    return repaired;
  } catch {
    const repaired = { schemaVersion: PROFILE_SCHEMA_VERSION, learnedIds: [], quickChecksRun: 0, lastUpdatedAt: Date.now() };
    safeSetStorage(PROFILE_KEY, JSON.stringify(repaired));
    debugLog.warn('storage.readiness_profile_invalid', { store: 'readiness_profile' });
    return repaired;
  }
}

/** Record a valid learning term once in the local readiness profile. */
export function recordLearnTermViewed(termId: string): void {
  if (!VALID_TERM_IDS.has(termId)) return;
  const p = loadProfile();
  if (!p.learnedIds.includes(termId)) {
    p.learnedIds = [...p.learnedIds, termId].slice(0, 50);
    p.lastUpdatedAt = Date.now();
    safeSetStorage(PROFILE_KEY, JSON.stringify(p));
  }
}

/** Increment the local readiness count when the user opens a quick check. */
export function recordQuickCheckOpened(): void {
  const p = loadProfile();
  p.quickChecksRun += 1;
  p.lastUpdatedAt = Date.now();
  safeSetStorage(PROFILE_KEY, JSON.stringify(p));
}

/** Combine local learning, game, and diary signals into a bounded readiness summary. */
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
      const parsed: unknown = JSON.parse(runnerRaw);
      const r = parsed && typeof parsed === 'object' && !Array.isArray(parsed)
        ? parsed as { unlockedGlossaryIds?: unknown }
        : {};
      if (Array.isArray(r.unlockedGlossaryIds)) {
        for (const id of r.unlockedGlossaryIds) {
          if (typeof id === 'string' && VALID_TERM_IDS.has(id)) learnedSet.add(id);
        }
      }
    } catch {
      debugLog.debug('storage.runner_profile_invalid', { store: 'runner_progress' });
    }
  }

  const learnedCount = Math.min(totalLearnTerms, learnedSet.size);
  const learnPts = totalLearnTerms > 0 ? (learnedCount / totalLearnTerms) * 55 : 0;
  const diaryPts = Math.min(30, diaryEntries.length * 6);
  const checkPts = Math.min(15, profile.quickChecksRun * 3);
  const score = Math.max(0, Math.min(100, Math.round(learnPts + diaryPts + checkPts)));

  const level: ReadinessSummary['level'] =
    score >= 80 ? 'IPO Analyst' : score >= 55 ? 'Disciplined Investor' : score >= 30 ? 'Aware Applicant' : 'Beginner';
  const experienceLevel: ReadinessSummary['experienceLevel'] =
    score >= 70 ? 'Pro' : score >= 35 ? 'Intermediate' : 'Beginner';

  const nextTerm = LEARN_ITEMS.find((it) => !learnedSet.has(it.id)) || LEARN_ITEMS[0];

  return {
    score,
    level,
    experienceLevel,
    learnedCount,
    totalLearnTerms,
    diaryCount: diaryEntries.length,
    nextRecommendedId: nextTerm?.id || 'qib',
    nextRecommendedTitle: nextTerm?.title || 'QIB Demand',
    storage: getStorageHealth()
  };
}
