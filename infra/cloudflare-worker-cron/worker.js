/**
 * Cloudflare Worker Cron Trigger & Optional Telegram Bot Webhook for ipo-desk-cli
 * - Scheduled: fires GitHub `workflow_dispatch` on odd minutes (no native cron throttling).
 * - POST /trigger: manual workflow dispatch.
 * - POST /telegram: optional webhook handling /live, /gmp, /allot using live Pages JSON.
 *
 * Required Worker secret for cron:
 *   wrangler secret put GH_PAT   (fine-grained PAT with Actions: Read & Write only)
 * Optional Worker secret for Telegram bot:
 *   wrangler secret put TELEGRAM_BOT_TOKEN
 */

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(dispatchWorkflow(env, false));
  },

  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "POST" && url.pathname === "/trigger") {
      const ok = await dispatchWorkflow(env, true);
      return new Response(JSON.stringify({ ok }), {
        status: ok ? 200 : 502,
        headers: { "Content-Type": "application/json" }
      });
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
    if (request.method === "GET" && url.pathname === "/status") {
      return new Response(JSON.stringify({ ok: true, adaptive_poll_minutes: getAdaptivePollMinutes() }), {
        status: 200,
        headers: { "Content-Type": "application/json" }
      });
    }
    return new Response("ipo-desk-cli cron & bot worker alive", { status: 200 });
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
  if (mins >= 8 * 60 + 45 && mins <= 17 * 60 + 45) return 30;
  if (mins >= 18 * 60 && mins <= 22 * 60) return 15;
  return null;
}

async function dispatchWorkflow(env, forceRun) {
  const owner = env.GH_OWNER || "dineshmahanti-tech";
  const repo = env.GH_REPO || "ipo-desk-cli";
  const workflow = env.GH_WORKFLOW || "update-ipo.yml";
  const ref = env.GH_REF || "main";

  if (!env.GH_PAT) {
    console.error("Missing GH_PAT secret");
    return false;
  }

  const endpoint = `https://api.github.com/repos/${owner}/${repo}/actions/workflows/${workflow}/dispatches`;
  const resp = await fetch(endpoint, {
    method: "POST",
    headers: {
      "Accept": "application/vnd.github+json",
      "Authorization": `Bearer ${env.GH_PAT}`,
      "User-Agent": "ipo-desk-cloudflare-cron/1.0",
      "X-GitHub-Api-Version": "2022-11-28",
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      ref,
      inputs: { force_run: Boolean(forceRun) }
    })
  });

  if (!resp.ok) {
    const body = await resp.text();
    console.error(`GitHub dispatch failed: ${resp.status} ${body}`);
    return false;
  }
  return true;
}

async function handleTelegramWebhook(request, env) {
  if (!env.TELEGRAM_BOT_TOKEN) {
    return new Response("TELEGRAM_BOT_TOKEN not configured", { status: 503 });
  }
  const update = await request.json().catch(() => ({}));
  const msg = update?.message;
  const chatId = msg?.chat?.id;
  const text = String(msg?.text || "").trim().toLowerCase();
  if (!chatId || !text) return new Response("ok");

  const dataUrl = `https://dineshmahanti-tech.github.io/ipo-desk-cli/data.json?v=${Date.now()}`;
  const data = await fetch(dataUrl, { cf: { cacheTtl: 0 } }).then((r) => r.json()).catch(() => null);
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

  await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat_id: chatId, text: `${reply}\n\nUpdated: ${data?.last_updated_ist || "Unknown"}` })
  });
  return new Response("ok");
}

async function handleAskCopilot(request, env) {
  if (!env.AI) {
    return new Response(JSON.stringify({ error: "Workers AI binding `AI` not configured" }), {
      status: 503,
      headers: { "Content-Type": "application/json" }
    });
  }
  const body = await request.json().catch(() => ({}));
  const question = String(body?.question || "").trim().slice(0, 300);
  if (!question) {
    return new Response(JSON.stringify({ error: "Missing question" }), {
      status: 400,
      headers: { "Content-Type": "application/json" }
    });
  }
  const dataUrl = `https://dineshmahanti-tech.github.io/ipo-desk-cli/data.json?v=${Date.now()}`;
  const data = await fetch(dataUrl, { cf: { cacheTtl: 0 } }).then((r) => r.json()).catch(() => null);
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
  return new Response(JSON.stringify({ answer: out?.response || "No response", updated_ist: data?.last_updated_ist || "" }), {
    status: 200,
    headers: { "Content-Type": "application/json" }
  });
}

async function handleWhyDebate(request, env) {
  const body = await request.json().catch(() => ({}));
  const targetName = String(body?.name || "").trim().toLowerCase();
  const dataUrl = `https://dineshmahanti-tech.github.io/ipo-desk-cli/data.json?v=${Date.now()}`;
  const data = await fetch(dataUrl, { cf: { cacheTtl: 0 } }).then((r) => r.json()).catch(() => null);
  const ipos = Array.isArray(data?.ipos) ? data.ipos : [];
  const ipo = ipos.find((i) => String(i.name || "").toLowerCase().includes(targetName)) || ipos[0];
  if (!ipo) {
    return new Response(JSON.stringify({ error: "No matching IPO found" }), {
      status: 404,
      headers: { "Content-Type": "application/json" }
    });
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
    lessons_applied: "Grounded in live deterministic IPO Desk metrics.",
    provider_used: "deterministic",
    generated_at_ist: data?.last_updated_ist || ""
  };
  return new Response(JSON.stringify({ name: ipo.name, cognitive_analysis: memo }), {
    status: 200,
    headers: { "Content-Type": "application/json", "Access-Control-Allow-Origin": "*" }
  });
}
