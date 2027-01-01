/**
 * Cloudflare Worker Cron Trigger, Authenticated Live Refresh & Bot Webhook for ILoveIPO (ipo-desk-cli)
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

const DEFAULT_ORIGIN = "https://iloveipo.pages.dev";
const LIVE_DATA_URL = "https://raw.githubusercontent.com/dineshmahanti-tech/ipo-desk-cli/main/docs/data.json";

const ALLOWED_ORIGINS = new Set([
  DEFAULT_ORIGIN,
  "https://dineshmahanti-tech.github.io",
  "http://localhost:5173",
  "http://127.0.0.1:5173"
]);

const REFRESH_COOLDOWN_MS = 2 * 60 * 1000;
let lastRefreshDispatchMs = 0;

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

function jsonResponse(body, status = 200, request = null, extraHeaders = {}) {
  const cors = request ? corsHeadersFor(request) : { "Access-Control-Allow-Origin": DEFAULT_ORIGIN };
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...cors, ...extraHeaders }
  });
}

async function fetchWithTimeout(url, options = {}, timeoutMs = 8000) {
  return fetch(url, { ...options, signal: AbortSignal.timeout(timeoutMs) });
}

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

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(dispatchWorkflow(env, false));
  },

  async fetch(request, env) {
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
    return new Response("ILoveIPO cron & bot worker alive", { status: 200 });
  }
};

function getAdaptivePollMinutes(date = new Date()) {
  const istMs = date.getTime() + 5.5 * 3600 * 1000;
  const ist = new Date(istMs);
  const day = ist.getUTCDay();
  if (day === 0 || day === 6) return null;
  const mins = ist.getUTCHours() * 60 + ist.getUTCMinutes();
  if ((mins >= 9 * 60 + 30 && mins <= 10 * 60 + 15) || (mins >= 14 * 60 + 30 && mins <= 17 * 60 + 5)) {
    return 10;
  }
  if (mins >= 8 * 60 + 30 && mins <= 17 * 60 + 50) return 30;
  if (mins >= 18 * 60 && mins <= 22 * 60 + 30) return 15;
  return null;
}

async function dispatchWorkflow(env, forceRun) {
  const owner = env.GH_OWNER || "dineshmahanti-tech";
  const repo = env.GH_REPO || "ipo-desk-cli";
  const workflow = env.GH_WORKFLOW || "update-ipo.yml";
  const ref = env.GH_REF || "main";
  const token = env.GITHUB_TOKEN || env.GH_PAT;

  if (!token) {
    console.error("Missing GITHUB_TOKEN / GH_PAT secret");
    return false;
  }

  const endpoint = `https://api.github.com/repos/${owner}/${repo}/actions/workflows/${workflow}/dispatches`;
  try {
    const resp = await fetchWithTimeout(endpoint, {
      method: "POST",
      headers: {
        "Accept": "application/vnd.github+json",
        "Authorization": `Bearer ${token}`,
        "User-Agent": "iloveipo-cloudflare-cron/2.0",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        ref,
        inputs: { force_run: Boolean(forceRun) }
      })
    }, 8000);

    if (!resp.ok) {
      const body = await resp.text();
      console.error(`GitHub dispatch failed: ${resp.status} ${body}`);
      return false;
    }
    return true;
  } catch (err) {
    console.error("GitHub dispatch error:", err);
    return false;
  }
}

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
  const update = await request.json().catch(() => ({}));
  const msg = update?.message;
  const chatId = msg?.chat?.id;
  const text = String(msg?.text || "").trim().toLowerCase();
  if (!chatId || !text) return new Response("ok");

  const dataUrl = `${LIVE_DATA_URL}?v=${Date.now()}`;
  const data = await fetchWithTimeout(dataUrl, { cf: { cacheTtl: 0 } }, 6000)
    .then((r) => (r.ok ? r.json() : null))
    .catch(() => null);
  const ipos = Array.isArray(data?.ipos) ? data.ipos : [];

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

  await fetchWithTimeout(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat_id: chatId, text: `${reply}\n\nUpdated: ${data?.last_updated_ist || "Unknown"}` })
  }, 6000).catch((err) => console.error("Telegram sendMessage failed:", err));
  return new Response("ok");
}

async function handleAskCopilot(request, env) {
  if (!env.AI) {
    return jsonResponse({ error: "Workers AI binding `AI` not configured" }, 503, request);
  }
  const body = await request.json().catch(() => ({}));
  const question = String(body?.question || "").trim().slice(0, 300);
  if (!question) {
    return jsonResponse({ error: "Missing question" }, 400, request);
  }
  const dataUrl = `${LIVE_DATA_URL}?v=${Date.now()}`;
  const data = await fetchWithTimeout(dataUrl, { cf: { cacheTtl: 0 } }, 6000)
    .then((r) => (r.ok ? r.json() : null))
    .catch(() => null);
  const compact = (data?.ipos || []).slice(0, 6).map((i) => ({
    name: i.name, board: i.is_sme ? "SME" : "Mainboard", verdict: i.verdict,
    score: i.score_out_of_5, lot: i.lot_cost, gmp: i.gmp_text, qib: i.sub_qib, ev: i.ev_per_pan
  }));
  const out = await env.AI.run("@cf/meta/llama-3.1-8b-instruct", {
    messages: [
      { role: "system", content: "Concise Indian IPO copilot. Use ONLY provided JSON facts. Not SEBI advice." },
      { role: "user", content: `IPOs: ${JSON.stringify(compact)}\n\nQuestion: ${question}` }
    ]
  });
  return jsonResponse({ answer: out?.response || "No response", updated_ist: data?.last_updated_ist || "" }, 200, request);
}

async function handleWhyDebate(request, env) {
  const body = await request.json().catch(() => ({}));
  const targetName = String(body?.name || "").trim().toLowerCase();
  const dataUrl = `${LIVE_DATA_URL}?v=${Date.now()}`;
  const data = await fetchWithTimeout(dataUrl, { cf: { cacheTtl: 0 } }, 6000)
    .then((r) => (r.ok ? r.json() : null))
    .catch(() => null);
  const ipos = Array.isArray(data?.ipos) ? data.ipos : [];
  const ipo = ipos.find((i) => String(i.name || "").toLowerCase().includes(targetName)) || ipos[0];
  if (!ipo) {
    return jsonResponse({ error: "No matching IPO found" }, 404, request);
  }
  const memo = ipo.cognitive_analysis || {
    bull_thesis: [ipo.plain_reason || "Review RHP details before bidding."],
    bear_thesis: ipo.red_flags && ipo.red_flags.length ? ipo.red_flags.slice(0, 3) : ["Monitor final-day QIB demand."],
    decision_judge: {
      verdict: String(ipo.verdict || "").toUpperCase().includes("STRONG") ? "STRONG_APPLY"
        : String(ipo.verdict || "").toUpperCase().includes("SKIP") ? "SKIP" : "WAIT_FOR_DATA",
      conviction_pct: 60,
      reasoning_narrative: ipo.plain_reason || "",
      what_would_change_my_mind: "Material shift in QIB demand or GMP spread.",
      missing_evidence: []
    },
    lessons_applied: "Grounded in live deterministic ILoveIPO metrics.",
    provider_used: "deterministic",
    generated_at_ist: data?.last_updated_ist || ""
  };
  return jsonResponse({ name: ipo.name, cognitive_analysis: memo }, 200, request);
}

const E164_RE = /^\+[1-9]\d{7,14}$/;

const WELCOME_MSG =
  "Welcome to I❤️IPO Alerts! 🎉\n\n" +
  "You're subscribed. Here's what we'll send you:\n" +
  "• New Mainboard & SME IPO opens\n" +
  "• Day-3 closing alerts (2:30–4:00 PM IST)\n" +
  "• QIB & GMP surge alerts\n" +
  "• Allotment Live & Listing-day CDSL TPIN reminders\n\n" +
  "Live desk: https://iloveipo.pages.dev\n" +
  "Reply STOP anytime on WhatsApp to unsubscribe.";

const GOODBYE_MSG =
  "You've been unsubscribed from I❤️IPO WhatsApp Alerts — sorry to see you go! 👋\n\n" +
  "Your number has been removed from our alert list and you won't receive further messages.\n" +
  "You can re-subscribe anytime at https://iloveipo.pages.dev.";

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

async function handleWhatsappSubscribe(request, env, subscribe) {
  if (!env.SUBSCRIBERS) {
    return jsonResponse(
      { ok: false, error: "WhatsApp subscription storage is not configured yet." },
      503,
      request
    );
  }
  const body = await request.json().catch(() => ({}));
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
      JSON.stringify({ active: true, subscribed_at: new Date().toISOString() })
    );
    // Send welcome confirmation once (skip if already subscribed to avoid repeat spam)
    const confirmation_sent = existing ? false : await sendWhatsappText(env, phone, WELCOME_MSG);
    return jsonResponse(
      { ok: true, status: existing ? "already_subscribed" : "subscribed", confirmation_sent },
      200,
      request
    );
  }
  await env.SUBSCRIBERS.delete(key);
  // Send farewell confirmation only if they were actually subscribed
  const confirmation_sent = existing ? await sendWhatsappText(env, phone, GOODBYE_MSG) : false;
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

async function handleDataBridge(request, fileName, env) {
  if (!ALLOWED_DATA_FILES.has(fileName)) {
    return jsonResponse({ ok: false, error: "File not allowed" }, 404, request);
  }
  // Future private-repo mode: serve directly from KV (`data:<fileName>`) when populated
  if (env.SUBSCRIBERS) {
    const kvVal = await env.SUBSCRIBERS.get(`data:${fileName}`);
    if (kvVal) {
      return new Response(kvVal, {
        status: 200,
        headers: { "Content-Type": "application/json", ...corsHeadersFor(request), "Cache-Control": "no-store" }
      });
    }
  }
  const upstream = `https://raw.githubusercontent.com/dineshmahanti-tech/ipo-desk-cli/main/docs/${fileName}?v=${Date.now()}`;
  try {
    const resp = await fetchWithTimeout(upstream, { cf: { cacheTtl: 0 } }, 6000);
    if (!resp.ok) return jsonResponse({ ok: false, error: "Upstream unavailable" }, 502, request);
    const body = await resp.text();
    return new Response(body, {
      status: 200,
      headers: { "Content-Type": "application/json", ...corsHeadersFor(request), "Cache-Control": "no-store" }
    });
  } catch {
    return jsonResponse({ ok: false, error: "Upstream timeout" }, 502, request);
  }
}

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
  const body = await request.json().catch(() => ({}));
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
  return jsonResponse({ ok: true, sent, failed }, 200, request);
}
