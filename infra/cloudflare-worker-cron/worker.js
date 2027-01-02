/**
 * Cloudflare Worker Cron Trigger, Authenticated Live Refresh & Bot Webhook for WeLoveIPO (ipo-desk-cli)
 * - Scheduled: fires GitHub `workflow_dispatch` on odd minutes (no native cron throttling).
 * - POST /trigger-refresh: public rate-limited refresh (2-min cooldown, strict Origin CORS).
 * - POST /trigger: authenticated manual workflow dispatch (requires Bearer TRIGGER_SECRET).
 * - POST /telegram: optional webhook handling /live, /gmp, /allot using live Pages JSON.
 * - POST /ask: Workers AI copilot over live JSON (strict Origin CORS).
 * - POST /why: cognitive Bull/Bear/Judge memo lookup (strict Origin CORS).
 * - GET /status: health + adaptive polling cadence in minutes.
 *
 * Worker secrets:
 *   wrangler secret put GITHUB_TOKEN            (or GH_PAT; fine-grained PAT: Actions Read & Write)
 *   wrangler secret put TRIGGER_SECRET          (random token guarding POST /trigger)
 *   wrangler secret put TELEGRAM_BOT_TOKEN      (optional)
 *   wrangler secret put TELEGRAM_WEBHOOK_SECRET (optional; verifies Telegram header)
 *   wrangler secret put WHATSAPP_CLOUD_TOKEN    (optional; Meta WhatsApp Cloud API)
 *   wrangler secret put WHATSAPP_PHONE_NUMBER_ID (optional; Meta WhatsApp Business phone ID)
 *
 * Optional KV binding for website WhatsApp opt-in:
 *   SUBSCRIBERS (never stores phone numbers in GitHub or public JSON)
 */

import publicUrls from "../../config/public_urls.json";

const DEFAULT_ORIGIN = publicUrls.app_origin;
const LIVE_GITHUB_DOCS_BASE =
  `https://raw.githubusercontent.com/${publicUrls.github_owner}/${publicUrls.github_repo}/${publicUrls.github_ref}/docs`;
const LIVE_DATA_URL = `${LIVE_GITHUB_DOCS_BASE}/data.json`;

const ALLOWED_ORIGINS = new Set([
  DEFAULT_ORIGIN,
  `https://${publicUrls.github_owner}.github.io`,
  "http://localhost:5173",
  "http://127.0.0.1:5173"
]);

const REFRESH_COOLDOWN_MS = 2 * 60 * 1000;
// Why: The public refresh route must not create overlapping workflow dispatches.
let lastRefreshDispatchMs = 0;
const LOG_STATUSES = new Set(["START", "OK", "SKIP", "FAIL"]);

/** Return strict-origin CORS headers for the current request. */
function corsHeadersFor(request) {
  const origin = request.headers.get("Origin") || "";
  const allowed = ALLOWED_ORIGINS.has(origin) ? origin : DEFAULT_ORIGIN;
  return {
    "Access-Control-Allow-Origin": allowed,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization",
    "Vary": "Origin"
  };
}

/** Serialize a JSON response with the request's allowed CORS origin. */
function jsonResponse(body, status = 200, request = null, extraHeaders = {}) {
  const cors = request ? corsHeadersFor(request) : { "Access-Control-Allow-Origin": DEFAULT_ORIGIN };
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...cors, ...extraHeaders }
  });
}

/** Return a JSON or SSE response while preserving the verified payload contract. */
function askResponse(payload, request, stream) {
  if (!stream) return jsonResponse(payload, 200, request);
  const cors = corsHeadersFor(request);
  const answerChars = Array.from(String(payload.answer || ""));
  const chunks = [];
  for (let i = 0; i < answerChars.length; i += 32) {
    chunks.push(answerChars.slice(i, i + 32).join(""));
  }
  const encoder = new TextEncoder();
  const body = new ReadableStream({
    start(controller) {
      controller.enqueue(encoder.encode(`data: ${JSON.stringify({ verified: payload.verified === true, streaming: true })}\n\n`));
      for (const token of chunks) {
        controller.enqueue(encoder.encode(`data: ${JSON.stringify({ token })}\n\n`));
      }
      controller.enqueue(encoder.encode(`data: ${JSON.stringify({ ...payload, done: true })}\n\n`));
      controller.close();
    }
  });
  return new Response(body, {
    headers: {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-store",
      ...cors
    }
  });
}

/** Bound upstream requests so Worker invocations cannot wait indefinitely. */
async function fetchWithTimeout(url, options = {}, timeoutMs = 8000) {
  return fetch(url, { ...options, signal: AbortSignal.timeout(timeoutMs) });
}

/** Compare authentication tokens without returning early on the first differing character. */
function timingSafeEqual(a, b) {
  const sa = String(a || "");
  const sb = String(b || "");
  if (sa.length !== sb.length || sa.length === 0) return false;
  let diff = 0;
  for (let i = 0; i < sa.length; i++) {
    diff |= sa.charCodeAt(i) ^ sb.charCodeAt(i);
  }
  return diff === 0;
}

/** Read current IST hour, minute, and weekday parts for schedule decisions. */
function getIstClockParts(date) {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Kolkata",
    hour: "2-digit",
    minute: "2-digit",
    weekday: "short",
    hourCycle: "h23"
  }).formatToParts(date);
  return Object.fromEntries(parts.map(({ type, value }) => [type, value]));
}

/** Format timestamps using the repository's explicit Asia/Kolkata provenance contract. */
function formatIstTimestamp(date) {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23"
  }).formatToParts(date);
  const value = (type) => parts.find((part) => part.type === type)?.value || "";
  return `${value("year")}-${value("month")}-${value("day")}T${value("hour")}:${value("minute")}:${value("second")}+05:30`;
}

/** Emit timestamped, structured operational events without request bodies or credentials. */
function logStep(status, step, startedAt = null, fields = {}) {
  if (!LOG_STATUSES.has(status)) throw new Error(`Unsupported log status: ${status}`);
  const event = {
    timestamp_ist: formatIstTimestamp(new Date()),
    status: `[${status}]`,
    step,
    ...(startedAt === null ? {} : { duration_ms: Math.round(performance.now() - startedAt) }),
    ...fields
  };
  console.log(JSON.stringify(event));
}

export default {
  /** Gate scheduled dispatches using dynamic IST time parts and configured cadence. */
  async scheduled(event, env, ctx) {
    // Enforce 45-min cadence overnight and on Sundays; no guessed annual holiday dates.
    const { hour, minute, weekday } = getIstClockParts(new Date());
    const istMins = Number(hour) * 60 + Number(minute);
    const isSunday = weekday === "Sun";
    const isOvernight = istMins >= 22 * 60 + 30 || istMins < 8 * 60 + 30;
    if ((isOvernight || isSunday) && istMins % 45 !== 0) {
      logStep("SKIP", "worker.scheduled_dispatch", null, { reason: "reduced_cadence_window" });
      return;
    }
    logStep("START", "worker.scheduled_dispatch", null, { force_run: false });
    ctx.waitUntil(dispatchWorkflow(env, false));
  },

  /** Log request lifecycle metadata and preserve the original response/error contract. */
  async fetch(request, env) {
    const url = new URL(request.url);
    const startedAt = performance.now();
    const fields = { method: request.method, path: url.pathname };
    logStep("START", "worker.request", null, fields);
    try {
      const response = await handleRequest(request, env);
      const status = response.status >= 500 ? "FAIL" : response.status === 429 ? "SKIP" : "OK";
      logStep(status, "worker.request", startedAt, { ...fields, response_status: response.status });
      return response;
    } catch (error) {
      logStep("FAIL", "worker.request", startedAt, {
        ...fields,
        error_type: error instanceof Error ? error.name : "UnknownError"
      });
      throw error;
    }
  }
};

/** Route a request to its handler without logging query strings or request payloads. */
async function handleRequest(request, env) {
  const url = new URL(request.url);
  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: corsHeadersFor(request) });
  }
  if (request.method === "POST" && url.pathname === "/trigger-refresh") {
    const now = Date.now();
    const elapsed = now - lastRefreshDispatchMs;
    if (lastRefreshDispatchMs > 0 && elapsed < REFRESH_COOLDOWN_MS) {
      const retryAfter = Math.ceil((REFRESH_COOLDOWN_MS - elapsed) / 1000);
      return jsonResponse(
        { ok: false, status: "cooldown", retry_after_s: retryAfter },
        429,
        request,
        { "Retry-After": String(retryAfter) }
      );
    }
    const ok = await dispatchWorkflow(env, true);
    if (ok) {
      lastRefreshDispatchMs = now;
      return jsonResponse({ ok: true, status: "dispatched", cooldown_s: 120 }, 202, request);
    }
    return jsonResponse({ ok: false, status: "dispatch_failed" }, 502, request);
  }
  if (request.method === "POST" && url.pathname === "/trigger") {
    if (!env.TRIGGER_SECRET) {
      return jsonResponse({ error: "TRIGGER_SECRET not configured" }, 503, request);
    }
    const auth = request.headers.get("Authorization") || "";
    const token = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
    if (!timingSafeEqual(token, env.TRIGGER_SECRET)) {
      return jsonResponse({ error: "Unauthorized" }, 401, request);
    }
    const ok = await dispatchWorkflow(env, true);
    return jsonResponse({ ok }, ok ? 200 : 502, request);
  }
  if (request.method === "POST" && url.pathname === "/telegram") {
    return handleTelegramWebhook(request, env);
  }
  if (request.method === "POST" && url.pathname === "/ask") {
    return handleAskCopilot(request, env);
  }
  if (request.method === "POST" && url.pathname === "/why") {
    return handleWhyDebate(request, env);
  }
  if (request.method === "POST" && url.pathname === "/subscribe-whatsapp") {
    return handleWhatsappSubscribe(request, env, true);
  }
  if (request.method === "POST" && url.pathname === "/unsubscribe-whatsapp") {
    return jsonResponse(
      { ok: false, error: "For your privacy, unsubscribe by replying STOP on WhatsApp." },
      403,
      request
    );
  }
  if (request.method === "POST" && url.pathname === "/notify-whatsapp") {
    return handleWhatsappBroadcast(request, env);
  }
  if (request.method === "GET" && url.pathname.startsWith("/data/")) {
    return handleDataBridge(request, url.pathname.slice(6), env);
  }
  if (request.method === "GET" && url.pathname === "/status") {
    return jsonResponse({ ok: true, adaptive_poll_minutes: getAdaptivePollMinutes() }, 200, request);
  }
  return new Response("WeLoveIPO cron & bot worker alive", { status: 200 });
}

/** Select adaptive polling cadence from the current IST trading window. */
function getAdaptivePollMinutes(date = new Date()) {
  const { hour, minute } = getIstClockParts(date);
  const mins = Number(hour) * 60 + Number(minute);
  if ((mins >= 9 * 60 + 30 && mins <= 10 * 60 + 15) || (mins >= 14 * 60 + 30 && mins <= 17 * 60 + 5)) {
    return 10;
  }
  if (mins >= 8 * 60 + 30 && mins <= 17 * 60 + 50) return 30;
  if (mins >= 18 * 60 && mins <= 22 * 60 + 30) return 15;
  return null;
}

/** Dispatch the configured repository workflow without exposing the access token. */
async function dispatchWorkflow(env, forceRun) {
  const startedAt = performance.now();
  logStep("START", "workflow.dispatch", null, { force_run: Boolean(forceRun) });
  const owner = env.GH_OWNER || publicUrls.github_owner;
  const repo = env.GH_REPO || publicUrls.github_repo;
  const workflow = env.GH_WORKFLOW || publicUrls.github_workflow;
  const ref = env.GH_REF || publicUrls.github_ref;
  const token = env.GITHUB_TOKEN || env.GH_PAT;

  if (!token) {
    logStep("FAIL", "workflow.dispatch", startedAt, { reason: "authentication_unavailable" });
    return false;
  }

  const endpoint = `https://api.github.com/repos/${owner}/${repo}/actions/workflows/${workflow}/dispatches`;
  try {
    const resp = await fetchWithTimeout(endpoint, {
      method: "POST",
      headers: {
        "Accept": "application/vnd.github+json",
        "Authorization": `Bearer ${token}`,
        "User-Agent": "weloveipo-cloudflare-cron",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        ref,
        inputs: { force_run: Boolean(forceRun) }
      })
    }, 8000);

    if (!resp.ok) {
      logStep("FAIL", "workflow.dispatch", startedAt, { response_status: resp.status });
      return false;
    }
    logStep("OK", "workflow.dispatch", startedAt);
    return true;
  } catch (err) {
    logStep("FAIL", "workflow.dispatch", startedAt, {
      error_type: err instanceof Error ? err.name : "UnknownError"
    });
    return false;
  }
}

/** Validate a Telegram command and reply using the current verified IPO snapshot. */
async function handleTelegramWebhook(request, env) {
  if (!env.TELEGRAM_BOT_TOKEN) {
    return new Response("TELEGRAM_BOT_TOKEN not configured", { status: 503 });
  }
  if (env.TELEGRAM_WEBHOOK_SECRET) {
    const hdr = request.headers.get("X-Telegram-Bot-Api-Secret-Token") || "";
    if (!timingSafeEqual(hdr, env.TELEGRAM_WEBHOOK_SECRET)) {
      return new Response("Unauthorized", { status: 401 });
    }
  }
  const update = await request.json().catch((error) => {
    logStep("FAIL", "telegram.payload_parse", null, {
      error_type: error instanceof Error ? error.name : "UnknownError"
    });
    return {};
  });
  const msg = update?.message;
  const chatId = msg?.chat?.id;
  const text = String(msg?.text || "").trim().toLowerCase();
  if (!chatId || !text) return new Response("ok");

  const dataUrl = `${LIVE_DATA_URL}?v=${Date.now()}`;
  const data = await fetchWithTimeout(dataUrl, { cf: { cacheTtl: 0 } }, 6000)
    .then((r) => (r.ok ? r.json() : null))
    .catch(() => null);
  const ipos = Array.isArray(data?.ipos) ? data.ipos : [];
  logStep(data ? "OK" : "FAIL", "telegram.feed_read", null, { ipo_count: ipos.length });

  let reply = "Commands: /live, /gmp, /allot";
  if (text.startsWith("/live")) {
    reply = ipos.length
      ? ipos.slice(0, 6).map((i) => `• ${i.name} [${i.is_sme ? "SME" : "MB"}] ${i.verdict} (${i.score_out_of_5 || ""}) | Sub ${i.sub_total}`).join("\n")
      : "No active IPOs right now.";
  } else if (text.startsWith("/gmp")) {
    reply = ipos.length
      ? ipos.slice(0, 6).map((i) => `• ${i.name}: ${i.gmp_text || "N/A"}`).join("\n")
      : "No active IPO GMP quotes.";
  } else if (text.startsWith("/allot")) {
    reply = ipos.length
      ? ipos.slice(0, 6).map((i) => `• ${i.name}: ${i.allotment_status || "Pending"} (${i.allotment_date || "TBD"})`).join("\n")
      : "No pending allotments.";
  }

  const sendStartedAt = performance.now();
  await fetchWithTimeout(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat_id: chatId, text: `${reply}\n\nUpdated: ${data?.last_updated_ist || "Unknown"}` })
  }, 6000).then((response) => {
    logStep(response.ok ? "OK" : "FAIL", "telegram.reply", sendStartedAt, { response_status: response.status });
  }).catch((err) => {
    logStep("FAIL", "telegram.reply", sendStartedAt, {
      error_type: err instanceof Error ? err.name : "UnknownError"
    });
  });
  return new Response("ok");
}

/** Reduce an IPO feed to bounded numeric facts for evidence-checked answers. */
function buildAskFactPackets(ipos) {
  const numberOrNull = (value) => {
    if (value === null || value === undefined || String(value).trim() === "") return null;
    const parsed = Number(String(value).replace(/,/g, ""));
    return Number.isFinite(parsed) ? parsed : null;
  };
  return (Array.isArray(ipos) ? ipos : []).slice(0, 6).map((i) => ({
    name: String(i?.name || ""),
    lifecycle_stage: String(i?.lifecycle_stage || "Unavailable"),
    board: typeof i?.is_sme === "boolean" ? (i.is_sme ? "SME" : "Mainboard") : "Unavailable",
    verdict: String(i?.verdict || ""),
    score: String(i?.score_out_of_5 || ""),
    lot_cost_num: numberOrNull(i?.lot_cost_num),
    gmp_pct: numberOrNull(i?.gmp_pct),
    gmp_text: String(i?.gmp_text || "N/A"),
    qib: numberOrNull(i?.sub_qib),
    nii: numberOrNull(i?.sub_nii),
    retail: numberOrNull(i?.sub_retail),
    total_sub: String(i?.sub_total || "Unavailable"),
    fresh_pct: numberOrNull(i?.fresh_pct),
    ofs_pct: numberOrNull(i?.ofs_pct),
    pe_ratio: numberOrNull(i?.pe_ratio ?? i?.pe),
    ev_per_pan: numberOrNull(i?.ev_per_pan),
    allotment_date: String(i?.allotment_date || "TBD"),
    listing_date: String(i?.listing_date || "TBD"),
    consensus: String(i?.community_buzz?.consensus?.verdict || "Unavailable")
  }));
}

/** Reject generated numbers that are not supported by the supplied live fact packet. */
function verifyNumbersAgainstFacts(text, factPackets, tolerance = 0.25) {
  const factNums = new Set();
  const plainNums = new Set();
  for (const fp of factPackets) {
    for (const k of ["lot_cost_num", "gmp_pct", "qib", "nii", "retail", "fresh_pct", "ofs_pct", "pe_ratio", "ev_per_pan"]) {
      const v = fp[k] === null || fp[k] === undefined ? NaN : Number(fp[k]);
      if (Number.isFinite(v)) {
        factNums.add(v);
        plainNums.add(v);
      }
    }
    const subNum = parseFloat(String(fp.total_sub || "").replace(/[^0-9.-]/g, ""));
    if (Number.isFinite(subNum)) {
      factNums.add(subNum);
      plainNums.add(subNum);
    }
    for (const dk of ["allotment_date", "listing_date"]) {
      const hits = String(fp[dk] || "").match(/\d+(?:\.\d+)?/g) || [];
      for (const h of hits) plainNums.add(Number(h));
    }
  }
  // Why: Clock-like tokens are not financial claims; all remaining numbers must match supplied facts.
  const cleaned = String(text || "").replace(/\b\d{1,2}:\d{2}\b/g, "");
  const bad = [];
  const re = /(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(%|x)?/gi;
  let m;
  while ((m = re.exec(cleaned)) !== null) {
    const val = parseFloat(m[1].replace(/,/g, ""));
    const unit = (m[2] || "").toLowerCase();
    const pool = unit === "%" || unit === "x" ? factNums : plainNums;
    let ok = false;
    for (const ref of pool) {
      if (Math.abs(val - ref) <= tolerance) {
        ok = true;
        break;
      }
    }
    if (!ok) bad.push(m[0].trim());
  }
  return bad;
}

/** Build a deterministic, clearly educational answer when no model output is usable. */
function buildDeterministicAskAnswer(question, factPackets) {
  if (!factPackets.length) {
    return "Not available in the current live snapshot. (Educational framework only — not SEBI investment advice.)";
  }
  const q = String(question || "").toLowerCase();
  if (q.includes("ev") || q.includes("best") || q.includes("top")) {
    const sorted = factPackets
      .filter((packet) => packet.ev_per_pan !== null)
      .sort((a, b) => b.ev_per_pan - a.ev_per_pan);
    const top = sorted[0];
    if (!top) return "EV/PAN is Unavailable in the current snapshot. (Educational framework only — not SEBI investment advice.)";
    const display = (value, suffix = "") => value === null ? "Unavailable" : `${value}${suffix}`;
    return `${top.name} (${top.board}) has the highest reported EV/PAN at ₹${top.ev_per_pan.toLocaleString("en-IN")}; QIB ${display(top.qib, "x")}, GMP ${top.gmp_text}. Verify issue-specific risks. (Educational framework only — not SEBI investment advice.)`;
  }
  if (q.includes("risk") || q.includes("skip") || q.includes("bear")) {
    const display = (value, suffix = "") => value === null ? "Unavailable" : `${value}${suffix}`;
    return factPackets
      .slice(0, 3)
      .map((f) => `${f.name}: QIB ${display(f.qib, "x")}, GMP ${display(f.gmp_pct, "%")}, OFS ${display(f.ofs_pct, "%")} (${f.verdict || "Unavailable"})`)
      .join(" | ") + ". (Educational framework only — not SEBI investment advice.)";
  }
  const display = (value, suffix = "") => value === null ? "Unavailable" : `${value}${suffix}`;
  return factPackets
    .slice(0, 3)
    .map((f) => `${f.name} [${f.board}]: ${f.verdict || "Unavailable"}, QIB ${display(f.qib, "x")}, GMP ${f.gmp_text}, EV/PAN ${f.ev_per_pan === null ? "Unavailable" : `₹${f.ev_per_pan.toLocaleString("en-IN")}`}`)
    .join(" · ") + ". (Educational framework only — not SEBI investment advice.)";
}

/** Answer a constrained question from live IPO facts with provider fallback telemetry. */
async function handleAskCopilot(request, env) {
  const startedAt = performance.now();
  logStep("START", "copilot.answer", null);
  const body = await request.json().catch((error) => {
    logStep("FAIL", "copilot.payload_parse", null, {
      error_type: error instanceof Error ? error.name : "UnknownError"
    });
    return {};
  });
  const question = String(body?.question || "").trim().slice(0, 300);
  const reasoningEffort = ["low", "medium", "high"].includes(body?.reasoning_effort)
    ? body.reasoning_effort
    : "medium";
  const stream = body?.stream === true;
  if (!question) {
    return jsonResponse({ error: "Missing question" }, 400, request);
  }
  const dataUrl = `${LIVE_DATA_URL}?v=${Date.now()}`;
  const data = await fetchWithTimeout(dataUrl, { cf: { cacheTtl: 0 } }, 6000)
    .then((r) => (r.ok ? r.json() : null))
    .catch((error) => {
      logStep("FAIL", "copilot.feed_read", null, {
        error_type: error instanceof Error ? error.name : "UnknownError"
      });
      return null;
    });
  if (!data || !Array.isArray(data.ipos)) {
    logStep("FAIL", "copilot.answer", startedAt, { reason: "feed_unavailable" });
    return jsonResponse({ error: "Live IPO snapshot unavailable" }, 502, request);
  }
  const factPackets = buildAskFactPackets(data?.ipos || []);
  const updatedIst = String(data?.last_updated_ist || "");
  const evidenceFields = [];
  const lowerQuestion = question.toLowerCase();
  if (lowerQuestion.includes("qib")) evidenceFields.push("sub_qib");
  if (lowerQuestion.includes("nii")) evidenceFields.push("sub_nii");
  if (lowerQuestion.includes("retail")) evidenceFields.push("sub_retail");
  if (lowerQuestion.includes("gmp")) evidenceFields.push("gmp_pct");
  if (lowerQuestion.includes("fresh")) evidenceFields.push("fresh_pct");
  if (lowerQuestion.includes("ofs")) evidenceFields.push("ofs_pct");
  if (/\b(ev|ev\/pan|enterprise value)\b/.test(lowerQuestion)) evidenceFields.push("ev_per_pan");
  if (/\b(p\/e|pe|valuation)\b/.test(lowerQuestion)) evidenceFields.push("pe_ratio");
  if (!evidenceFields.length) evidenceFields.push("IPO snapshot");
  const sysPrompt = `Concise Indian IPO copilot (<=3 sentences). Use ONLY exact numbers from the provided Fact Packet JSON. Mark missing values Unavailable; never invent metrics. Use ${reasoningEffort} reasoning effort. Educational framework only — not SEBI investment advice.`;
  const userPrompt = `FactPacket: ${JSON.stringify(factPackets)}\n\nQuestion: ${question}`;

  const providers = [];
  if (env.AI && env.WORKERS_AI_MODEL) {
    providers.push({
      name: `workers-ai:${env.WORKERS_AI_MODEL}`,
      run: async () => {
        const out = await env.AI.run(env.WORKERS_AI_MODEL, {
          messages: [
            { role: "system", content: sysPrompt },
            { role: "user", content: userPrompt }
          ],
          reasoning_effort: reasoningEffort
        });
        return String(out?.response || "").trim();
      }
    });
  }
  if (env.GEMINI_API_KEY && env.GEMINI_MODEL) {
    const model = env.GEMINI_MODEL;
    providers.push({
      name: `gemini:${model}`,
      run: async () => {
        const url = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${env.GEMINI_API_KEY}`;
        const r = await fetchWithTimeout(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            contents: [{ role: "user", parts: [{ text: `${sysPrompt}\n\n${userPrompt}` }] }],
            generationConfig: { thinkingConfig: { thinkingLevel: reasoningEffort.toUpperCase() } }
          })
        }, 10000);
        if (!r.ok) throw new Error(`gemini_${r.status}`);
        const j = await r.json();
        return String(j?.candidates?.[0]?.content?.parts?.[0]?.text || "").trim();
      }
    });
  }
  if (env.GROQ_API_KEY && env.GROQ_MODEL) {
    providers.push({
      name: `groq:${env.GROQ_MODEL}`,
      run: async () => {
        const r = await fetchWithTimeout("https://api.groq.com/openai/v1/chat/completions", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "Authorization": `Bearer ${env.GROQ_API_KEY}`
          },
          body: JSON.stringify({
            model: env.GROQ_MODEL,
            messages: [
              { role: "system", content: sysPrompt },
              { role: "user", content: userPrompt }
            ],
            max_tokens: 220,
            reasoning_effort: reasoningEffort
          })
        }, 10000);
        if (!r.ok) throw new Error(`groq_${r.status}`);
        const j = await r.json();
        return String(j?.choices?.[0]?.message?.content || "").trim();
      }
    });
  }

  let fallbackReason = providers.length ? "all_providers_failed" : "no_provider_configured";
  let lastBadTokens = [];
  logStep(providers.length ? "START" : "SKIP", "copilot.providers", null, {
    provider_count: providers.length,
    reasoning_effort: reasoningEffort,
    fact_packet_count: factPackets.length
  });
  for (const p of providers) {
    const providerStartedAt = performance.now();
    const provider = p.name.split(":")[0];
    logStep("START", "copilot.provider", null, { provider });
    try {
      const candidate = await p.run();
      if (!candidate) {
        logStep("SKIP", "copilot.provider", providerStartedAt, { provider, reason: "empty_response" });
        continue;
      }
      const bad = verifyNumbersAgainstFacts(candidate, factPackets);
      if (bad.length === 0) {
        logStep("OK", "copilot.provider", providerStartedAt, { provider, verified: true });
        logStep("OK", "copilot.answer", startedAt, { provider, fallback: false });
        return askResponse({
          answer: candidate,
          updated_ist: updatedIst,
          provider: p.name,
          verified: true,
          evidence_fields: evidenceFields,
          unverified_tokens: []
        }, request, stream);
      }
      lastBadTokens = bad.slice(0, 6);
      fallbackReason = "numeric_verification_failed";
      logStep("FAIL", "copilot.provider", providerStartedAt, {
        provider,
        reason: "numeric_verification_failed",
        rejected_number_count: bad.length
      });
    } catch (error) {
      logStep("FAIL", "copilot.provider", providerStartedAt, {
        provider,
        error_type: error instanceof Error ? error.name : "UnknownError"
      });
    }
  }

  const deterministic = buildDeterministicAskAnswer(question, factPackets);
  logStep("OK", "copilot.answer", startedAt, {
    provider: "deterministic",
    fallback: true,
    reason: fallbackReason
  });
  return askResponse({
    answer: deterministic,
    updated_ist: updatedIst,
    provider: "deterministic",
    verified: true,
    evidence_fields: evidenceFields,
    fallback_reason: fallbackReason,
    unverified_tokens: lastBadTokens
  }, request, stream);
}

/** Resolve one IPO's precomputed cognitive analysis from the live feed. */
/** Validate a cognitive request and return its bounded IPO analysis. */
async function handleWhyDebate(request, env) {
  const startedAt = performance.now();
  logStep("START", "why.lookup", null);
  const body = await request.json().catch((error) => {
    logStep("FAIL", "why.payload_parse", null, {
      error_type: error instanceof Error ? error.name : "UnknownError"
    });
    return {};
  });
  const targetName = String(body?.name || "").trim().toLowerCase();
  if (!targetName) {
    logStep("FAIL", "why.lookup", startedAt, { reason: "name_missing" });
    return jsonResponse({ error: "IPO name is required" }, 400, request);
  }
  const dataUrl = `${LIVE_DATA_URL}?v=${Date.now()}`;
  const data = await fetchWithTimeout(dataUrl, { cf: { cacheTtl: 0 } }, 6000)
    .then((r) => (r.ok ? r.json() : null))
    .catch((error) => {
      logStep("FAIL", "why.feed_read", null, {
        error_type: error instanceof Error ? error.name : "UnknownError"
      });
      return null;
    });
  const ipos = Array.isArray(data?.ipos) ? data.ipos : [];
  const ipo = ipos.find((i) => String(i.name || "").trim().toLowerCase() === targetName);
  if (!ipo) {
    logStep("SKIP", "why.lookup", startedAt, { reason: "ipo_unavailable", ipo_count: ipos.length });
    return jsonResponse({ error: "No matching IPO found" }, 404, request);
  }
  if (!ipo.cognitive_analysis) {
    logStep("SKIP", "why.lookup", startedAt, { reason: "analysis_unavailable" });
    return jsonResponse({ error: "Cognitive analysis is unavailable for this IPO." }, 503, request);
  }
  logStep("OK", "why.lookup", startedAt, { ipo_count: ipos.length });
  return jsonResponse({ name: ipo.name, cognitive_analysis: ipo.cognitive_analysis }, 200, request);
}

// Why: E.164 validation is performed before using a phone number as a KV key or provider recipient.
const E164_RE = /^\+[1-9]\d{7,14}$/;

const WELCOME_MSG =
  "Welcome to We❤️IPO Alerts! 🎉\n\n" +
  "You're subscribed. Here's what we'll send you:\n" +
  "• New Mainboard & SME IPO opens\n" +
  "• Day-3 closing alerts (2:30–4:00 PM IST)\n" +
  "• QIB & GMP surge alerts\n" +
  "• Allotment Live & Listing-day CDSL TPIN reminders\n\n" +
  `Live desk: ${publicUrls.app_origin}\n` +
  "Reply STOP anytime on WhatsApp to unsubscribe.";

const GOODBYE_MSG =
  "You've been unsubscribed from We❤️IPO WhatsApp Alerts — sorry to see you go! 👋\n\n" +
  "Your number has been removed from our alert list and you won't receive further messages.\n" +
  `You can re-subscribe anytime at ${publicUrls.app_origin}.`;

/** Send one provider message while leaving recipient details out of diagnostics. */
async function sendWhatsappText(env, e164Phone, text) {
  if (!env.WHATSAPP_CLOUD_TOKEN || !env.WHATSAPP_PHONE_NUMBER_ID) {
    return false;
  }
  const to = String(e164Phone || "").replace(/^\+/, "");
  const endpoint = `https://graph.facebook.com/v21.0/${env.WHATSAPP_PHONE_NUMBER_ID}/messages`;
  try {
    const resp = await fetchWithTimeout(endpoint, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${env.WHATSAPP_CLOUD_TOKEN}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        messaging_product: "whatsapp",
        to,
        type: "text",
        text: { body: text }
      })
    }, 8000);
    return resp.ok;
  } catch {
    return false;
  }
}

/** Store a validated opt-in/out action and report only aggregate delivery status. */
async function handleWhatsappSubscribe(request, env, subscribe) {
  if (!env.SUBSCRIBERS) {
    return jsonResponse(
      { ok: false, error: "WhatsApp subscription storage is not configured yet." },
      503,
      request
    );
  }
  const body = await request.json().catch((error) => {
    logStep("FAIL", "whatsapp.subscription_payload_parse", null, {
      error_type: error instanceof Error ? error.name : "UnknownError"
    });
    return {};
  });
  const phone = String(body?.phone || "").replace(/[\s\-()]/g, "");
  if (!E164_RE.test(phone)) {
    return jsonResponse(
      { ok: false, error: "Enter a valid mobile number with country code (e.g., +919876543210)." },
      400,
      request
    );
  }
  const key = `wa:${phone}`;
  const existing = await env.SUBSCRIBERS.get(key);
  if (subscribe) {
    await env.SUBSCRIBERS.put(
      key,
      JSON.stringify({ active: true, subscribed_at_ist: formatIstTimestamp(new Date()) })
    );
    // Send welcome confirmation once (skip if already subscribed to avoid repeat spam)
    const confirmation_sent = existing ? false : await sendWhatsappText(env, phone, WELCOME_MSG);
    logStep("OK", "whatsapp.subscription", null, {
      action: existing ? "already_subscribed" : "subscribed",
      confirmation_sent
    });
    return jsonResponse(
      { ok: true, status: existing ? "already_subscribed" : "subscribed", confirmation_sent },
      200,
      request
    );
  }
  await env.SUBSCRIBERS.delete(key);
  // Send farewell confirmation only if they were actually subscribed
  const confirmation_sent = existing ? await sendWhatsappText(env, phone, GOODBYE_MSG) : false;
  logStep("OK", "whatsapp.subscription", null, { action: "unsubscribed", confirmation_sent });
  return jsonResponse({ ok: true, status: "unsubscribed", confirmation_sent }, 200, request);
}

const ALLOWED_DATA_FILES = new Set([
  "data.json",
  "meta.json",
  "history.json",
  "track_record.json",
  "analytics.json",
  "health.json",
  "briefing.json"
]);

/** Serve an allowlisted feed snapshot from KV or the verified public GitHub mirror. */
async function handleDataBridge(request, fileName, env) {
  const startedAt = performance.now();
  if (!ALLOWED_DATA_FILES.has(fileName)) {
    logStep("FAIL", "data_bridge.read", startedAt, { reason: "file_not_allowed" });
    return jsonResponse({ ok: false, error: "File not allowed" }, 404, request);
  }
  // Future private-repo mode: serve directly from KV (`data:<fileName>`) when populated
  if (env.SUBSCRIBERS) {
    const kvVal = await env.SUBSCRIBERS.get(`data:${fileName}`);
    if (kvVal) {
      logStep("OK", "data_bridge.read", startedAt, { file: fileName, tier: "cache", byte_count: new TextEncoder().encode(kvVal).length });
      return new Response(kvVal, {
        status: 200,
        headers: { "Content-Type": "application/json", ...corsHeadersFor(request), "Cache-Control": "no-store" }
      });
    }
  }
  const upstream = `${LIVE_GITHUB_DOCS_BASE}/${fileName}?v=${Date.now()}`;
  try {
    const resp = await fetchWithTimeout(upstream, { cf: { cacheTtl: 0 } }, 6000);
    if (!resp.ok) {
      logStep("FAIL", "data_bridge.read", startedAt, { file: fileName, response_status: resp.status });
      return jsonResponse({ ok: false, error: "Upstream unavailable" }, 502, request);
    }
    const body = await resp.text();
    logStep("OK", "data_bridge.read", startedAt, {
      file: fileName,
      tier: "live",
      byte_count: new TextEncoder().encode(body).length
    });
    return new Response(body, {
      status: 200,
      headers: { "Content-Type": "application/json", ...corsHeadersFor(request), "Cache-Control": "no-store" }
    });
  } catch (error) {
    logStep("FAIL", "data_bridge.read", startedAt, {
      file: fileName,
      error_type: error instanceof Error ? error.name : "UnknownError"
    });
    return jsonResponse({ ok: false, error: "Upstream timeout" }, 502, request);
  }
}

/** Broadcast one authenticated message and report dynamic recipient outcome counts. */
async function handleWhatsappBroadcast(request, env) {
  if (!env.TRIGGER_SECRET) {
    return jsonResponse({ ok: false, error: "TRIGGER_SECRET not configured" }, 503, request);
  }
  const auth = request.headers.get("Authorization") || "";
  const token = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
  if (!timingSafeEqual(token, env.TRIGGER_SECRET)) {
    return jsonResponse({ ok: false, error: "Unauthorized" }, 401, request);
  }
  if (!env.SUBSCRIBERS || !env.WHATSAPP_CLOUD_TOKEN || !env.WHATSAPP_PHONE_NUMBER_ID) {
    return jsonResponse({ ok: false, error: "Meta WhatsApp Cloud API or KV not configured" }, 503, request);
  }
  const body = await request.json().catch((error) => {
    logStep("FAIL", "whatsapp.broadcast_payload_parse", null, {
      error_type: error instanceof Error ? error.name : "UnknownError"
    });
    return {};
  });
  const text = String(body?.message || "").trim().slice(0, 1000);
  if (!text) {
    return jsonResponse({ ok: false, error: "Missing message" }, 400, request);
  }
  const listed = await env.SUBSCRIBERS.list({ prefix: "wa:" });
  let sent = 0;
  let failed = 0;
  for (const item of listed.keys || []) {
    const ok = await sendWhatsappText(env, item.name.slice(3), text);
    if (ok) sent++;
    else failed++;
  }
  logStep(failed ? "FAIL" : "OK", "whatsapp.broadcast", null, {
    recipient_count: (listed.keys || []).length,
    sent_count: sent,
    failed_count: failed
  });
  return jsonResponse({ ok: true, sent, failed }, 200, request);
}
