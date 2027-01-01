export type DiaryStatus = 'Applied' | 'Allotted' | 'Not Allotted' | 'Exited' | 'Holding';

export interface DiaryEntry {
  id: string;
  name: string;
  pans: number;
  amountBlocked: number;
  status: DiaryStatus;
  realizedPnl: number;
  loggedAt: string;
}

const KEY = 'weloveipo_diary_v1';

export function loadDiary(): DiaryEntry[] {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) || '[]');
    return Array.isArray(raw) ? raw.filter((x) => x && typeof x.name === 'string') : [];
  } catch {
    return [];
  }
}

export function saveDiary(entries: DiaryEntry[]): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(entries));
  } catch {
    // ignore quota errors
  }
}

export function summarizeDiary(entries: DiaryEntry[]): {
  applied: number;
  allotted: number;
  hitRatePct: number;
  netPnl: number;
} {
  const applied = entries.length;
  const allotted = entries.filter((e) => ['Allotted', 'Exited', 'Holding'].includes(e.status)).length;
  const hitRatePct = applied > 0 ? Math.round((allotted / applied) * 100) : 0;
  const netPnl = entries.reduce((sum, e) => sum + Number(e.realizedPnl || 0), 0);
  return { applied, allotted, hitRatePct, netPnl };
}
