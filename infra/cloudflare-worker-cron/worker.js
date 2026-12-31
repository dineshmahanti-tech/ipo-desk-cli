/**
 * Cloudflare Worker Cron Trigger for ipo-desk-cli
 * Fires GitHub `workflow_dispatch` on a reliable schedule without GitHub's native cron throttling.
 *
 * Required Worker secret:
 *   wrangler secret put GH_PAT   (fine-grained PAT with Actions: Read & Write only)
 */

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(dispatchWorkflow(env, false));
  },

  async fetch(request, env) {
    // Optional manual trigger endpoint (protect with secret query/header if exposed)
    const url = new URL(request.url);
    if (request.method === "POST" && url.pathname === "/trigger") {
      const ok = await dispatchWorkflow(env, true);
      return new Response(JSON.stringify({ ok }), {
        status: ok ? 200 : 502,
        headers: { "Content-Type": "application/json" }
      });
    }
    return new Response("ipo-desk-cli cron worker alive", { status: 200 });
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
  console.log(`Dispatched ${workflow} on ${ref} (force_run=${forceRun})`);
  return true;
}
