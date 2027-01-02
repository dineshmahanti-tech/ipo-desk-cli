/** Route eligible factual questions through the verified edge bridge with deterministic local fallback. */
import { getAskWorkerUrl } from '../lib/config';
import { formatAgeIst } from '../lib/api';
import type { IpoEntry } from '../lib/types';
import { answerLocally, type LocalAskContext } from './localAskEngine';
import type { ReasoningEffort } from './ipoBrain';
import { createTraceId, debugLog } from '../utils/debugLog';

export type LlmReasoningEffort = 'low' | 'medium' | 'high';

export interface BridgeOptions extends LocalAskContext {
  reasoningEffort?: ReasoningEffort;
  allowEdge?: boolean;
  onToken?: (partial: string) => void;
}

export interface BridgeReply {
  answer: string;
  source: string;
  updatedIst: string;
  followUps: string[];
  mode: 'edge' | 'local';
  reasoningEffort: ReasoningEffort;
  fallbackReason?: 'unconfigured' | 'cooldown' | 'offline' | 'timeout' | 'rate_limited' | 'unverified' | 'local_only';
}

interface EdgeAnswer {
  answer?: string;
  updated_ist?: string;
  provider?: string;
  verified?: boolean;
  evidence_fields?: string[];
  fallback_reason?: string;
}

const REQUEST_TIMEOUT_MS = 7500;
const RATE_LIMIT_COOLDOWN_MS = 4500;
const MAX_QUESTION_CHARS = 280;
const RESPONSE_CACHE_VERSION = 'ask-v2';
const RESPONSE_CACHE_LIMIT = 24;

let lastAskAt = 0;
const responseCache = new Map<string, BridgeReply>();

/** Normalize prompt whitespace and bound its size before local or edge processing. */
export function trimPromptInput(raw: string): string {
  return raw.trim().replace(/\s+/g, ' ').slice(0, MAX_QUESTION_CHARS);
}

/** Check whether the configured request cooldown is still active. */
export function isBridgeCooldownActive(nowMs = Date.now()): boolean {
  return nowMs - lastAskAt < RATE_LIMIT_COOLDOWN_MS;
}

function toProviderEffort(effort: ReasoningEffort): LlmReasoningEffort {
  if (effort === 'fast') return 'low';
  if (effort === 'deep') return 'high';
  return 'medium';
}

function cachedReply(question: string, effort: ReasoningEffort, context: BridgeOptions): BridgeReply | undefined {
  const age = formatAgeIst(context.snapshotUpdatedIst, context.nowMs);
  const key = [
    RESPONSE_CACHE_VERSION,
    effort,
    context.snapshotUpdatedIst || 'timestamp-unavailable',
    age.label,
    context.snapshotStatus || 'status-unavailable',
    question.toLowerCase()
  ].join('|');
  return responseCache.get(key);
}

function storeReply(question: string, effort: ReasoningEffort, context: BridgeOptions, reply: BridgeReply): void {
  const age = formatAgeIst(context.snapshotUpdatedIst, context.nowMs);
  const key = [
    RESPONSE_CACHE_VERSION,
    effort,
    context.snapshotUpdatedIst || 'timestamp-unavailable',
    age.label,
    context.snapshotStatus || 'status-unavailable',
    question.toLowerCase()
  ].join('|');
  responseCache.set(key, reply);
  if (responseCache.size > RESPONSE_CACHE_LIMIT) {
    const oldest = responseCache.keys().next().value;
    if (oldest) responseCache.delete(oldest);
  }
}

async function readEventStream(response: Response, onToken?: (partial: string) => void): Promise<EdgeAnswer> {
  if (!response.body) throw new Error('Streaming response body unavailable');
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let answer = '';
  let metadata: EdgeAnswer = {};
  let streamVerified = false;

  const consumeEvent = (event: string) => {
    const data = event.split(/\r?\n/).filter((line) => line.startsWith('data:')).map((line) => line.slice(5).trim()).join('\n');
    if (!data || data === '[DONE]') return;
    const payload: unknown = JSON.parse(data);
    if (!payload || typeof payload !== 'object' || Array.isArray(payload)) throw new Error('Invalid streamed response event');
    const item = payload as EdgeAnswer & { token?: unknown; done?: unknown };
    if (item.verified === true) streamVerified = true;
    if (typeof item.token === 'string') {
      if (!streamVerified) throw new Error('Unverified streamed response');
      answer += item.token;
      onToken?.(answer);
    }
    if (item.done === true || item.verified !== undefined) metadata = { ...metadata, ...item };
  };

  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    const events = buffer.split(/\r?\n\r?\n/);
    buffer = events.pop() || '';
    for (const event of events) consumeEvent(event);
    if (done) break;
  }
  if (buffer.trim()) consumeEvent(buffer);
  return { ...metadata, answer: metadata.answer || answer };
}

function fallbackReply(
  local: ReturnType<typeof answerLocally>,
  context: BridgeOptions,
  fallbackReason: BridgeReply['fallbackReason']
): BridgeReply {
  return {
    answer: local.answer,
    source: local.source,
    updatedIst: local.source === 'Source: Live Feed' || local.source === 'Source: DRHP X-Ray'
      ? context.snapshotUpdatedIst || ''
      : '',
    followUps: local.followUps,
    mode: 'local',
    reasoningEffort: local.reasoningEffort,
    fallbackReason
  };
}

/** Answer locally first, optionally request verified edge evidence, and expose explicit fallback causes. */
export async function askWithEdgeBridge(
  rawQuestion: string,
  ipos: IpoEntry[],
  options: BridgeOptions = {}
): Promise<BridgeReply> {
  const traceId = createTraceId();
  const question = trimPromptInput(rawQuestion);
  const localContext: LocalAskContext = {
    snapshotUpdatedIst: options.snapshotUpdatedIst,
    snapshotStatus: options.snapshotStatus,
    nowMs: options.nowMs,
    reasoningEffort: options.reasoningEffort
  };
  const local = answerLocally(question, ipos, localContext);
  const effort = options.reasoningEffort || local.reasoningEffort;
  debugLog.debug('intelligence.local_answer', {
    intent: local.intent,
    reasoningEffort: effort,
    fieldsUsed: local.fieldsUsed.length,
    fieldsMissing: local.fieldsMissing,
    freshness: options.snapshotStatus || 'Unavailable'
  }, { traceId });
  if (!question) return fallbackReply(local, options, 'unconfigured');
  if (!options.allowEdge || local.intent !== 'fact') {
    debugLog.debug('llm.edge_skipped', { reason: 'local_only', intent: local.intent }, { traceId });
    return fallbackReply(local, options, 'local_only');
  }

  const cached = cachedReply(question, effort, options);
  if (cached) {
    debugLog.debug('llm.response_cache_hit', { reasoningEffort: effort }, { traceId });
    options.onToken?.(cached.answer);
    return cached;
  }
  if (isBridgeCooldownActive()) {
    debugLog.debug('llm.edge_skipped', { reason: 'cooldown' }, { traceId });
    return fallbackReply(local, options, 'cooldown');
  }

  const workerUrl = getAskWorkerUrl();
  if (!workerUrl) {
    debugLog.debug('llm.edge_skipped', { reason: 'unconfigured' }, { traceId });
    return fallbackReply(local, options, 'unconfigured');
  }

  lastAskAt = Date.now();
  debugLog.time('llm.edge_request', { traceId });
  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
  const timer = controller ? setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS) : null;
  let fallbackReason: BridgeReply['fallbackReason'] = 'offline';

  try {
    const response = await fetch(`${workerUrl}/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        question,
        reasoning_effort: toProviderEffort(effort),
        stream: true
      }),
      signal: controller?.signal
    });
    if (response.status === 429) {
      fallbackReason = 'rate_limited';
    } else if (response.ok) {
      const contentType = response.headers.get('Content-Type') || '';
      const data = contentType.includes('text/event-stream')
        ? await readEventStream(response, options.onToken)
        : await response.json() as EdgeAnswer;
      if (data.verified === true && typeof data.answer === 'string' && data.answer.trim() && data.provider === 'deterministic') {
        fallbackReason = data.fallback_reason === 'no_provider_configured' ? 'unconfigured' : 'offline';
      } else if (
        data.verified === true &&
        typeof data.answer === 'string' &&
        data.answer.trim() &&
        typeof data.updated_ist === 'string' &&
        data.updated_ist.trim() &&
        Array.isArray(data.evidence_fields) &&
        data.evidence_fields.some((field) => typeof field === 'string')
      ) {
        const timestamp = data.updated_ist;
        const evidence = Array.isArray(data.evidence_fields)
          ? data.evidence_fields.filter((field): field is string => typeof field === 'string')
          : [];
        const citation = `Source: live feed${evidence.length ? ` · ${evidence.join(', ')}` : ''} · ${timestamp ? `updated ${timestamp}` : 'timestamp Unavailable'}`;
        const reply: BridgeReply = {
          answer: `${data.answer.trim()} ${citation} Educational framework only — not SEBI investment advice.`,
          source: 'Verified live AI answer',
          updatedIst: timestamp,
          followUps: local.followUps.slice(0, 2),
          mode: 'edge',
          reasoningEffort: effort
        };
        storeReply(question, effort, options, reply);
        options.onToken?.(reply.answer);
        debugLog.timeEnd('llm.edge_request', { outcome: 'verified' }, { traceId });
        debugLog.debug('llm.edge_verified', { reasoningEffort: effort, evidenceCount: evidence.length }, { traceId });
        return reply;
      } else {
        fallbackReason = 'unverified';
      }
    } else if (response.status >= 500) {
      fallbackReason = 'offline';
    } else {
      fallbackReason = 'unverified';
    }
  } catch (error) {
    fallbackReason = error instanceof Error && error.name === 'AbortError' ? 'timeout' : 'offline';
    debugLog.debug(fallbackReason === 'timeout' ? 'llm.edge_timeout' : 'llm.edge_request_failed', { reason: fallbackReason }, { traceId });
  } finally {
    if (timer) clearTimeout(timer);
  }

  const fallback = fallbackReply(local, options, fallbackReason);
  debugLog.timeEnd('llm.edge_request', { outcome: fallbackReason }, { traceId });
  debugLog.debug('llm.local_fallback', { reason: fallbackReason, reasoningEffort: effort }, { traceId });
  options.onToken?.(fallback.answer);
  return fallback;
}
