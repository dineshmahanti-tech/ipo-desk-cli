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
    return new Response("ipo-desk-cli cron & bot worker alive", { status: 200 });
  }
};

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
