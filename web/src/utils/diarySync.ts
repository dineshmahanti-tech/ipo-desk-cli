import type { DiaryEntry } from './ipoDiaryStore';
import { sanitizeDiaryEntry } from './ipoDiaryStore';

export interface DiarySyncPayload {
  schema: 'weloveipo-diary-sync';
  version: 1;
  exportedAtIst: string;
  entries: DiaryEntry[];
}

export function createDiarySyncPayload(entries: DiaryEntry[], exportedAtIst: string): DiarySyncPayload {
  return {
    schema: 'weloveipo-diary-sync',
    version: 1,
    exportedAtIst,
    entries: entries.map(sanitizeDiaryEntry).filter((entry): entry is DiaryEntry => entry !== null)
  };
}

export function encodeDiarySyncPayload(payload: DiarySyncPayload): string {
  const utf8 = encodeURIComponent(JSON.stringify(payload)).replace(/%([0-9A-F]{2})/g, (_, hex: string) =>
    String.fromCharCode(parseInt(hex, 16))
  );
  return `WLIPO1:${btoa(utf8)}`;
}

export function decodeDiarySyncPayload(raw: string): DiarySyncPayload | null {
  const text = raw.trim();
  if (!text.startsWith('WLIPO1:')) return null;
  try {
    const base64 = text.slice('WLIPO1:'.length);
    const binary = atob(base64);
    const percent = Array.from(binary).map((char) => `%${char.charCodeAt(0).toString(16).padStart(2, '0')}`).join('');
    const parsed = JSON.parse(decodeURIComponent(percent)) as unknown;
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return null;
    const value = parsed as Record<string, unknown>;
    if (value.schema !== 'weloveipo-diary-sync' || value.version !== 1 || !Array.isArray(value.entries)) return null;
    const entries = value.entries.map(sanitizeDiaryEntry).filter((entry): entry is DiaryEntry => entry !== null);
    return {
      schema: 'weloveipo-diary-sync',
      version: 1,
      exportedAtIst: typeof value.exportedAtIst === 'string' ? value.exportedAtIst.slice(0, 32) : 'Unavailable',
      entries
    };
  } catch {
    return null;
  }
}

export function previewDiaryMerge(existing: DiaryEntry[], incoming: DiaryEntry[]): { newEntries: DiaryEntry[]; duplicateIds: number } {
  const existingIds = new Set(existing.map((entry) => entry.id));
  const seenIncoming = new Set<string>();
  const newEntries: DiaryEntry[] = [];
  let duplicateIds = 0;
  for (const entry of incoming) {
    if (existingIds.has(entry.id) || seenIncoming.has(entry.id)) {
      duplicateIds += 1;
      continue;
    }
    seenIncoming.add(entry.id);
    newEntries.push(entry);
  }
  return { newEntries, duplicateIds };
}
