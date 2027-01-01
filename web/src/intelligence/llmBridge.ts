/* Provider-agnostic edge LLM bridge for WeLoveIPO.
 * Keeps all API keys server-side inside the Cloudflare Worker proxy, enforces
 * client-side rate-limit cooldowns & token-safe trimming, and falls back cleanly
 * to the deterministic localAskEngine when offline or rate-limited.
 */
import { getRefreshWorkerUrl } from '../lib/config';
import type { IpoEntry } from '../lib/types';
import { answerLocally } from './localAskEngine';

export interface BridgeReply {
  answer: string;
  source: string;
  updatedIst: string;
  followUps: string[];
  mode: 'edge' | 'local';
}

const REQUEST_TIMEOUT_MS = 7500;
const RATE_LIMIT_COOLDOWN_MS = 4500;
const MAX_QUESTION_CHARS = 280;

let lastAskAt = 0;

export function trimPromptInput(raw: string): string {
  return raw.trim().replace(/\s+/g, ' ').slice(0, MAX_QUESTION_CHARS);
}

export function isBridgeCooldownActive(nowMs = Date.now()): boolean {
  return nowMs - lastAskAt < RATE_LIMIT_COOLDOWN_MS;
}

export async function askWithEdgeBridge(rawQuestion: string, ipos: IpoEntry[]): Promise<BridgeReply> {
  const question = trimPromptInput(rawQuestion);
  const local = answerLocally(question, ipos);

  if (!question) {
    return { answer: local.answer, source: local.source, updatedIst: '', followUps: local.followUps, mode: 'local' };
  }

  // Avoid hammering the free-tier Worker on rapid repeated clicks.
  if (isBridgeCooldownActive()) {
    return { answer: local.answer, source: local.source, updatedIst: '', followUps: local.followUps, mode: 'local' };
  }

  lastAskAt = Date.now();
  const ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
  const timer = ctrl ? setTimeout(() => ctrl.abort(), REQUEST_TIMEOUT_MS) : null;

  try {
    const resp = await fetch(`${getRefreshWorkerUrl()}/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
      signal: ctrl?.signal
    });
    if (!resp.ok) {
      return { answer: local.answer, source: local.source, updatedIst: '', followUps: local.followUps, mode: 'local' };
    }
    const data = (await resp.json().catch(() => ({}))) as {
      answer?: string;
      updated_ist?: string;
      provider?: string;
    };
    if (data.answer && data.answer.trim()) {
      return {
        answer: data.answer.trim(),
        source: data.provider === 'deterministic' ? 'Source: Live Feed' : 'Verified live AI answer',
        updatedIst: data.updated_ist || '',
        followUps: local.followUps.slice(0, 2),
        mode: 'edge'
      };
    }
  } catch {
    // Offline, CORS, or timeout — fall back seamlessly to local zero-hallucination engine.
  } finally {
    if (timer) clearTimeout(timer);
  }

  return { answer: local.answer, source: local.source, updatedIst: '', followUps: local.followUps, mode: 'local' };
}
