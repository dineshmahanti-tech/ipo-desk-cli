export const DEFAULT_LOG_CAPACITY = 50;

export interface RuntimeMetadata {
  appName: string;
  appVersion: string;
  buildCommit: string;
  buildTimestamp: string;
}

export interface LogEvent {
  timestamp: string;
  level: 'debug' | 'info' | 'warn' | 'error';
  event: string;
  traceId: string;
  payload: Record<string, unknown>;
}

interface LogContext {
  traceId?: string;
}

declare global {
  interface ImportMetaEnv {
    readonly WLI_APP_NAME: string;
    readonly WLI_APP_VERSION: string;
    readonly WLI_BUILD_COMMIT: string;
    readonly WLI_BUILD_TIMESTAMP: string;
  }
}

export const runtimeMetadata: RuntimeMetadata = Object.freeze({
  appName: import.meta.env.WLI_APP_NAME,
  appVersion: import.meta.env.WLI_APP_VERSION,
  buildCommit: import.meta.env.WLI_BUILD_COMMIT,
  buildTimestamp: import.meta.env.WLI_BUILD_TIMESTAMP
});

const sensitiveKey = /pan|e-?mail|phone|mobile|authorization|bearer|token|api[_-]?key|secret|password|credential|prompt|raw[_-]?(?:input|dump|user)|user[_-]?(?:dump|content|message)/i;
// Why: diagnostics keep useful event context while removing common identity and credential formats.
const panPattern = /\b[A-Z]{5}\d{4}[A-Z]\b/gi;
const emailPattern = /\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi;
const phonePattern = /(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)/g;
const bearerPattern = /\bBearer\s+[A-Z0-9._~+/-]+=*/gi;
const apiKeyPattern = /\b(?:sk|pk|ghp|gho|github_pat|AIza|AKIA)[-_A-Z0-9]{12,}\b/gi;
const logBuffer: LogEvent[] = [];
const timers = new Map<string, { startedAt: number; traceId: string }>();

function redactString(value: string): string {
  return value
    .replace(panPattern, '[REDACTED]')
    .replace(emailPattern, '[REDACTED]')
    .replace(phonePattern, '[REDACTED]')
    .replace(bearerPattern, '[REDACTED]')
    .replace(apiKeyPattern, '[REDACTED]');
}

function redactValue(value: unknown, depth = 0): unknown {
  if (typeof value === 'string') return redactString(value);
  if (value === null || typeof value === 'number' || typeof value === 'boolean') return value;
  if (depth >= 5) return '[TRUNCATED]';
  if (value instanceof Error) {
    return { name: redactString(value.name), message: redactString(value.message) };
  }
  if (Array.isArray(value)) return value.map((item) => redactValue(item, depth + 1));
  if (typeof value === 'object') {
    return Object.fromEntries(Object.entries(value).map(([key, item]) => [
      redactString(key),
      sensitiveKey.test(key) ? '[REDACTED]' : redactValue(item, depth + 1)
    ]));
  }
  return String(value);
}

export function createTraceId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
}

export function isDebugEnabled(): boolean {
  if (import.meta.env.DEV) return true;
  if (typeof window === 'undefined') return false;
  if (new URLSearchParams(window.location.search).get('debug') === '1') return true;
  try {
    return window.localStorage.getItem('wli_debug') === '1';
  } catch {
    return false;
  }
}

function writeLog(level: LogEvent['level'], event: string, payload: Record<string, unknown> = {}, context: LogContext = {}): void {
  if ((level === 'debug' || level === 'info') && !isDebugEnabled()) return;
  const safePayload = redactValue(payload) as Record<string, unknown>;
  const entry: LogEvent = {
    timestamp: new Date().toISOString(),
    level,
    event: redactString(event),
    traceId: context.traceId || createTraceId(),
    payload: safePayload
  };
  logBuffer.push(entry);
  if (logBuffer.length > DEFAULT_LOG_CAPACITY) logBuffer.splice(0, logBuffer.length - DEFAULT_LOG_CAPACITY);

  const output = { ...entry, metadata: runtimeMetadata };
  if (level === 'debug') console.debug('[WeLoveIPO]', output);
  else if (level === 'info') console.info('[WeLoveIPO]', output);
  else if (level === 'warn') console.warn('[WeLoveIPO]', output);
  else console.error('[WeLoveIPO]', output);
}

export const debugLog = Object.freeze({
  debug: (event: string, payload?: Record<string, unknown>, context?: LogContext) => writeLog('debug', event, payload, context),
  info: (event: string, payload?: Record<string, unknown>, context?: LogContext) => writeLog('info', event, payload, context),
  warn: (event: string, payload?: Record<string, unknown>, context?: LogContext) => writeLog('warn', event, payload, context),
  error: (event: string, payload?: Record<string, unknown>, context?: LogContext) => writeLog('error', event, payload, context),
  time: (label: string, context: LogContext = {}) => {
    const traceId = context.traceId || createTraceId();
    timers.set(label, { startedAt: performance.now(), traceId });
    return traceId;
  },
  timeEnd: (label: string, payload: Record<string, unknown> = {}) => {
    const timer = timers.get(label);
    if (!timer) return null;
    timers.delete(label);
    const durationMs = Math.max(0, performance.now() - timer.startedAt);
    writeLog('info', `${label}.duration`, { ...payload, durationMs }, { traceId: timer.traceId });
    return durationMs;
  }
});

export function getLogEvents(): LogEvent[] {
  return logBuffer.map((entry) => redactValue(entry) as LogEvent);
}

export function createRedactedDiagnostics(extra: Record<string, unknown> = {}): string {
  return JSON.stringify(redactValue({
    metadata: runtimeMetadata,
    capturedAt: new Date().toISOString(),
    events: getLogEvents(),
    ...extra
  }), null, 2);
}

export async function copyRedactedDiagnostics(extra: Record<string, unknown> = {}): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(createRedactedDiagnostics(extra));
    return true;
  } catch (error) {
    debugLog.warn('diagnostics.copy_failed', { error });
    return false;
  }
}

export function safeErrorSummary(error: unknown): string {
  const message = error instanceof Error ? error.message : String(error);
  const safeMessage = redactString(message).replace(/\s+/g, ' ').trim();
  return safeMessage.slice(0, 180) || 'An unexpected route error occurred.';
}
