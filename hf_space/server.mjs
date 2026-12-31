/**
 * AI-Ready BIM Family MCP v4 — Pure Hugging Face Spaces Remote MCP + Voluntary Donation / Optional Polar.sh Server.
 * Zero credit card required! Runs on Hugging Face Spaces Free Tier (port 7860) OR locally.
 *
 * Dual Mode via 1 Environment Variable:
 *   - DONATION_MODE=true  -> Voluntary Donation / Open Access Mode! ALL 100% copyright-clean families
 *                            download freely with zero paywall; friendly Polar.sh / Pay-What-You-Want
 *                            donation CTA supports server & library expansion.
 *   - DONATION_MODE=false -> Freemium Mode! Free Public HF tier (MIT Starter + CC-BY 3.0 with full
 *                            creator attribution, zero DRM) + Pro Vault (100% pure MIT + CC0) gated by
 *                            Polar.sh License Key (HTTP 402) + anti-scraper daily cap (HTTP 429).
 */
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { DatabaseSync } from "node:sqlite";
import { handleMcpJsonRpc, handleToolCall } from "../cloudflare_worker/src/mcp_core.mjs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(__dirname, "..");
const DB_PATH = process.env.BIM_CATALOG_DB || path.join(PROJECT_ROOT, "data", "catalog.sqlite");
const THUMBS_DIR = path.join(PROJECT_ROOT, "public_assets", "thumbs");

const PORT = Number(process.env.PORT || 7860);
const HF_PUBLIC_REPO = (process.env.HF_PUBLIC_REPO || "").trim();
const HF_PRIVATE_REPO = (process.env.HF_PRIVATE_REPO || "").trim();
const HF_TOKEN = (process.env.HF_TOKEN || "").trim();
const POLAR_ORG_ID = (process.env.POLAR_ORGANIZATION_ID || "").trim();
const DONATION_URL = (process.env.DONATION_URL || process.env.POLAR_CHECKOUT_URL || "").trim();
const POLAR_CHECKOUT_URL = DONATION_URL || (HF_PUBLIC_REPO ? `https://huggingface.co/datasets/${HF_PUBLIC_REPO}` : "https://huggingface.co");
const DONATION_MODE = String(process.env.DONATION_MODE || "false").toLowerCase() === "true";
const DAILY_PRO_LIMIT = Math.max(Number(process.env.DAILY_PRO_LIMIT || 50), 1);
const TEST_PRO_KEYS = new Set(
  (process.env.TEST_PRO_KEYS || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean)
);

const sqlite = new DatabaseSync(DB_PATH, { readOnly: true });
const dbAdapter = {
  async queryAll(sql, params = []) {
    return sqlite.prepare(sql).all(...params);
  },
  async queryOne(sql, params = []) {
    return sqlite.prepare(sql).get(...params) || null;
  },
};

const licenseCache = new Map();
const dailyQuota = new Map();

export async function validatePolarLicenseKey(key) {
  if (!key) return { valid: false, reason: "missing_key" };
  if (TEST_PRO_KEYS.has(key)) return { valid: true, source: "dev_test_key" };

  const now = Date.now();
  const cached = licenseCache.get(key);
  if (cached && cached.exp > now) {
    return { valid: cached.valid, source: "cache" };
  }
  if (!POLAR_ORG_ID) {
    return { valid: false, reason: "polar_not_configured" };
  }
  try {
    const resp = await fetch("https://api.polar.sh/v1/customer-portal/license-keys/validate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key, organization_id: POLAR_ORG_ID }),
    });
    const ok = resp.ok;
    const data = ok ? await resp.json() : null;
    const valid = Boolean(ok && data && data.status === "granted");
    licenseCache.set(key, { valid, exp: now + 3600_000 });
    return { valid, source: "polar_api" };
  } catch {
    return { valid: false, reason: "polar_network_error" };
  }
}

function checkAndIncrementDailyQuota(key) {
  const day = new Date().toISOString().slice(0, 10);
  const bucket = `${key}:${day}`;
  const used = dailyQuota.get(bucket) || 0;
  if (used >= DAILY_PRO_LIMIT) {
    return { allowed: false, used, limit: DAILY_PRO_LIMIT };
  }
  dailyQuota.set(bucket, used + 1);
  return { allowed: true, used: used + 1, limit: DAILY_PRO_LIMIT };
}

function extractBearerKey(req, url) {
  const auth = req.headers["authorization"] || "";
  if (auth.toLowerCase().startsWith("bearer ")) return auth.slice(7).trim();
  return (url.searchParams.get("license_key") || "").trim();
}

function findLocalRfa(fid) {
  for (const cand of [
    path.join(PROJECT_ROOT, "code_as_families", "generated_rfa_r2023", `${fid}.rfa`),
    path.join(PROJECT_ROOT, "external_sources", "polyhaven_cc0", "generated_rfa_r2023", `${fid}.rfa`),
    path.join(PROJECT_ROOT, "external_sources", "open_3d_packs", "generated_rfa_r2023", `${fid}.rfa`),
    path.join(PROJECT_ROOT, "code_as_families", "generated_rfa", `${fid}.rfa`),
    path.join(PROJECT_ROOT, "external_sources", "polyhaven_cc0", "generated_rfa", `${fid}.rfa`),
    path.join(PROJECT_ROOT, "external_sources", "open_3d_packs", "generated_rfa", `${fid}.rfa`),
  ]) {
    if (fs.existsSync(cand)) return cand;
  }
  return null;
}

function renderHtml(origin, stats) {
  const mcpUrl = `${origin}/mcp`;
  const ctaTitle = DONATION_MODE
    ? (DONATION_URL ? "Support Open AI-Ready BIM (Voluntary Donation)" : "100% Open-Access AI-Ready BIM Library")
    : "Unlock Full Pro Engineering & CC0 Vault";
  const ctaDesc = DONATION_MODE
    ? (DONATION_URL
        ? "100% open access — all 2,589 Revit 2023–2027 MIT, CC0 & CC-BY BIM families are free to pull via MCP. Voluntary donations fund server hosting and new regional codes!"
        : "100% open access — all 2,589 native Revit 2023–2027 universal .rfa families (MIT + CC0 + CC-BY 3.0) are freely downloadable via MCP or Hugging Face Datasets.")
    : "Free public tier includes MIT starters + CC-BY 3.0 architectural library (with full attribution, zero DRM). Support via Polar.sh to unlock the full MIT Engineering & CC0 Pro Vault.";
  const ctaBtn = DONATION_MODE
    ? (DONATION_URL ? "Donate / Support Project" : "Browse Raw .rfa Dataset on HF")
    : "Unlock Pro Access via Polar.sh";

  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>AI-Ready BIM Family Library MCP v4</title>
<style>
  :root { --bg:#0d1117; --card:#161b22; --line:#30363d; --text:#e6edf3; --muted:#8b949e; --accent:#58a6ff; --green:#3fb950; --gold:#d29922; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); }
  .wrap { max-width:1160px; margin:0 auto; padding:28px 20px 60px; }
  h1 { margin:0 0 6px; font-size:28px; }
  .sub { color:var(--muted); margin:0 0 18px; }
  .grid2 { display:grid; grid-template-columns:2fr 1fr; gap:14px; margin-bottom:20px; }
  @media(max-width:760px){ .grid2 { grid-template-columns:1fr; } }
  .box { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:16px; }
  pre { margin:10px 0 0; padding:12px; background:#090d13; border-radius:8px; overflow:auto; color:#7ee787; font-size:12px; }
  .cta { display:inline-block; margin-top:10px; padding:10px 16px; border-radius:8px; background:var(--gold); color:#0d1117; font-weight:700; text-decoration:none; }
  .row { display:flex; gap:10px; flex-wrap:wrap; margin-bottom:14px; }
  input, select, button { background:#090d13; color:var(--text); border:1px solid var(--line); border-radius:8px; padding:10px 12px; font-size:14px; }
  input { flex:1; min-width:220px; }
  button { background:var(--accent); color:#0d1117; font-weight:600; border:none; cursor:pointer; }
  .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(250px,1fr)); gap:14px; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px; display:flex; flex-direction:column; gap:6px; }
  .thumb { width:100%; height:130px; object-fit:contain; background:#f8fafc; border-radius:6px; }
  .badge { display:inline-block; font-size:11px; padding:2px 7px; border-radius:999px; background:#21262d; color:#c9d1d9; margin-right:4px; }
  .b-free { background:#122b18; color:var(--green); }
  .b-pro { background:#2e2208; color:var(--gold); }
  .b-ref { background:#13233a; color:var(--accent); }
  .id { font-family:monospace; font-size:12px; color:var(--accent); }
  .title { font-weight:600; font-size:14px; }
  .meta { font-size:12px; color:var(--muted); }
  a.lnk { color:var(--accent); text-decoration:none; }
</style>
</head>
<body>
<div class="wrap">
  <h1>AI-Ready BIM Family Library MCP v4</h1>
  <p class="sub">${stats.total.toLocaleString()} Native Revit Families &bull; 7 LLM Spatial Tools (incl. <code>plan_room_layout</code> &amp; <code>get_batch_revit_loader</code>) &bull; 5 Regional Codes &bull; <a class="lnk" href="/attribution">Open Attribution Registry</a></p>
  <div class="grid2">
    <div class="box">
      <strong>Connect Claude / Cursor / Antigravity / Revit MCP in 10 Seconds:</strong>
      <pre>{
  "mcpServers": {
    "ai-ready-bim-families": {
      "url": "${mcpUrl}"${DONATION_MODE ? "" : ',\n      "headers": { "Authorization": "Bearer YOUR_OPTIONAL_PRO_KEY" }'}
    }
  }
}</pre>
    </div>
    <div class="box">
      <strong>${ctaTitle}</strong>
      <p class="meta">${ctaDesc}</p>
      <a class="cta" href="${POLAR_CHECKOUT_URL}" target="_blank" rel="noopener">${ctaBtn}</a>
    </div>
  </div>
  <div class="row">
    <input id="q" placeholder="Search EN/ZH (e.g. sofa, 鐵閘, BS1363, NEMA, DIN18101, SG24A65, basin, treadmill)..." />
    <select id="tier"><option value="">All Tiers</option><option value="free">Free / Open Public</option><option value="pro">Pro / CC0 + MIT</option></select>
    <select id="region">
      <option value="">All Regions</option>
      <option value="GLOBAL">GLOBAL (Universal Metric)</option>
      <option value="HK_UK_BS">HK / UK (BD/BFA/FSD/BS1363)</option>
      <option value="US_ANSI">US / Canada (NEC/ADA/NFPA)</option>
      <option value="EU_ISO">EU (DIN/EN/Schuko)</option>
      <option value="CN_GB">CN (GB 50016/PZ30)</option>
    </select>
    <select id="mount">
      <option value="">All Mount Zones</option>
      <option value="floor">Floor</option>
      <option value="wall_opening">Wall Opening</option>
      <option value="wall_surface">Wall Surface</option>
      <option value="ceiling">Ceiling</option>
      <option value="outdoor">Outdoor</option>
    </select>
    <button onclick="doSearch()">Search</button>
  </div>
  <div id="stat" class="meta" style="margin-bottom:10px;"></div>
  <div id="grid" class="grid"></div>
</div>
<script>
async function doSearch() {
  const params = new URLSearchParams({ limit: '24' });
  const q = document.getElementById('q').value;
  const tier = document.getElementById('tier').value;
  const region = document.getElementById('region').value;
  const mount = document.getElementById('mount').value;
  if (q) params.set('q', q);
  if (tier) params.set('tier', tier);
  if (region) params.set('region', region);
  if (mount) params.set('mount_zone', mount);
  const res = await fetch('/api/search?' + params.toString());
  const data = await res.json();
  document.getElementById('stat').textContent = 'Found ' + data.total_matches + ' families (showing ' + data.returned + ')';
  document.getElementById('grid').innerHTML = (data.items || []).map(it => {
    const cls = it.distribution_mode === 'official_referral' ? 'b-ref' : (it.tier === 'free' ? 'b-free' : 'b-pro');
    const lbl = it.distribution_mode === 'official_referral' ? 'Official Link' : (it.tier === 'free' ? 'FREE' : 'PRO');
    return \`<div class="card">
      \${it.thumbnail_url ? '<img class="thumb" loading="lazy" src="' + it.thumbnail_url + '" />' : '<div class="thumb" style="display:flex;align-items:center;justify-content:center;color:#555;font-size:12px;">AI-Ready Parametric</div>'}
      <div class="id">\${it.id} <span class="badge \${cls}">\${lbl}</span></div>
      <div class="title">\${it.display_name}</div>
      <div><span class="badge">\${it.category}</span><span class="badge">\${it.region || 'GLOBAL'}</span><span class="badge">\${it.mount_zone || 'floor'}</span></div>
      <div class="meta">Z=\${it.mount_elevation_mm || 0}mm &bull; Clr=\${it.clearance_front_mm || 600}mm &bull; \${it.license || 'MIT'}</div>
    </div>\`;
  }).join('');
}
document.getElementById('q').addEventListener('keydown', e => { if (e.key === 'Enter') doSearch(); });
doSearch();
</script>
</body>
</html>`;
}

export function createServer(port = PORT) {
  const server = http.createServer(async (req, res) => {
    const hostHeader = req.headers.host || `127.0.0.1:${port}`;
    const proto = req.headers["x-forwarded-proto"] || "http";
    const origin = `${proto}://${hostHeader}`;
    const url = new URL(req.url || "/", origin);

    res.setHeader("Access-Control-Allow-Origin", "*");
    res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
    res.setHeader("Access-Control-Allow-Headers", "Content-Type, Authorization, Mcp-Session-Id");
    if (req.method === "OPTIONS") {
      res.writeHead(204);
      res.end();
      return;
    }

    const opts = {
      baseUrl: origin,
      r2PublicBase: origin,
      checkoutUrl: POLAR_CHECKOUT_URL,
      hfPublicRepo: HF_PUBLIC_REPO,
      donationMode: DONATION_MODE,
    };

    // 1. Streamable HTTP MCP endpoint
    if (url.pathname === "/mcp" && req.method === "POST") {
      const chunks = [];
      for await (const ch of req) chunks.push(ch);
      try {
        const body = JSON.parse(Buffer.concat(chunks).toString("utf-8"));
        const reply = await handleMcpJsonRpc(dbAdapter, body, opts);
        if (reply === null) {
          res.writeHead(202);
          res.end();
          return;
        }
        res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
        res.end(JSON.stringify(reply));
      } catch (e) {
        res.writeHead(400, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ jsonrpc: "2.0", id: null, error: { code: -32700, message: String(e) } }));
      }
      return;
    }

    // 2. Download endpoint: Official Referral / Free Public / Voluntary Donation OR Polar.sh Pro Vault
    if (url.pathname.startsWith("/download/") && url.pathname.endsWith(".rfa") && req.method === "GET") {
      const fid = url.pathname.slice("/download/".length, -".rfa".length).toUpperCase();
      const fam = await dbAdapter.queryOne(
        "SELECT id, rfa_object_key, distribution_mode, tier, license, attribution, external_url FROM families WHERE id = ?",
        [fid]
      );
      if (!fam) {
        res.writeHead(404, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ error: "family_not_found", family_id: fid }));
        return;
      }

      if (fam.distribution_mode === "official_referral") {
        res.writeHead(200, { "Content-Type": "application/json" });
        res.end(JSON.stringify({
          family_id: fam.id,
          distribution_mode: "official_referral",
          license: fam.license,
          official_download_url: fam.external_url,
          note: "Download directly from the official portal under its terms (not mirrored by this server).",
        }));
        return;
      }

      // Free tier OR CC-BY (NEVER behind paywall/DRM!) OR Voluntary Donation Mode -> Open Download!
      const isOpenAccess = fam.tier === "free" || String(fam.license || "").toUpperCase().startsWith("CC-BY") || DONATION_MODE;
      if (isOpenAccess) {
        if (HF_PUBLIC_REPO && (fam.tier === "free" || String(fam.license || "").toUpperCase().startsWith("CC-BY") || (DONATION_MODE && !HF_PRIVATE_REPO))) {
          res.writeHead(302, { Location: `https://huggingface.co/datasets/${HF_PUBLIC_REPO}/resolve/main/${fam.rfa_object_key}` });
          res.end();
          return;
        }
        if (DONATION_MODE && HF_PRIVATE_REPO && HF_TOKEN && fam.tier !== "free") {
          const upstream = await fetch(`https://huggingface.co/datasets/${HF_PRIVATE_REPO}/resolve/main/${fam.rfa_object_key}`, {
            headers: { Authorization: `Bearer ${HF_TOKEN}` },
            redirect: "follow",
          });
          if (upstream.ok) {
            const buf = Buffer.from(await upstream.arrayBuffer());
            res.writeHead(200, {
              "Content-Type": "application/octet-stream",
              "Content-Disposition": `attachment; filename="${fid}.rfa"`,
              "X-Support-URL": POLAR_CHECKOUT_URL,
            });
            res.end(buf);
            return;
          }
        }
        const localFile = findLocalRfa(fid);
        if (localFile) {
          res.writeHead(200, {
            "Content-Type": "application/octet-stream",
            "Content-Disposition": `attachment; filename="${fid}.rfa"`,
            "X-License": fam.license || "MIT",
          });
          fs.createReadStream(localFile).pipe(res);
          return;
        }
        res.writeHead(404, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ error: "rfa_not_uploaded_yet", family_id: fid, expected_key: fam.rfa_object_key }));
        return;
      }

      // Pro Vault (100% pure MIT + CC0) when DONATION_MODE=false -> Polar.sh License Key + Anti-Scraper Quota
      const key = extractBearerKey(req, url);
      const check = await validatePolarLicenseKey(key);
      if (!check.valid) {
        res.writeHead(402, { "Content-Type": "application/json" });
        res.end(JSON.stringify({
          error: "payment_required",
          family_id: fid,
          tier: "pro",
          reason: check.reason || "invalid_license_key",
          unlock_url: POLAR_CHECKOUT_URL,
          hint: "Pass your Polar.sh License Key via header 'Authorization: Bearer <KEY>' to unlock Pro Vault downloads.",
        }));
        return;
      }

      const quota = checkAndIncrementDailyQuota(key);
      if (!quota.allowed) {
        res.writeHead(429, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ error: "daily_download_limit_reached", ...quota }));
        return;
      }

      if (HF_PRIVATE_REPO && HF_TOKEN) {
        const upstream = await fetch(`https://huggingface.co/datasets/${HF_PRIVATE_REPO}/resolve/main/${fam.rfa_object_key}`, {
          headers: { Authorization: `Bearer ${HF_TOKEN}` },
          redirect: "follow",
        });
        if (!upstream.ok) {
          res.writeHead(404, { "Content-Type": "application/json" });
          res.end(JSON.stringify({ error: "pro_rfa_missing_in_private_hf", family_id: fid, status: upstream.status }));
          return;
        }
        const buf = Buffer.from(await upstream.arrayBuffer());
        res.writeHead(200, {
          "Content-Type": "application/octet-stream",
          "Content-Disposition": `attachment; filename="${fid}.rfa"`,
          "X-Quota-Used": `${quota.used}/${quota.limit}`,
        });
        res.end(buf);
        return;
      }

      const localFile = findLocalRfa(fid);
      if (localFile) {
        res.writeHead(200, {
          "Content-Type": "application/octet-stream",
          "Content-Disposition": `attachment; filename="${fid}.rfa"`,
          "X-Quota-Used": `${quota.used}/${quota.limit}`,
        });
        fs.createReadStream(localFile).pipe(res);
        return;
      }

      res.writeHead(404, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ error: "pro_vault_not_configured", family_id: fid }));
      return;
    }

    // 3. Public REST search API
    if (url.pathname === "/api/search" && req.method === "GET") {
      const data = await handleToolCall(
        dbAdapter,
        "search_families",
        {
          query: url.searchParams.get("q") || undefined,
          category: url.searchParams.get("category") || undefined,
          tier: url.searchParams.get("tier") || undefined,
          region: url.searchParams.get("region") || undefined,
          mount_zone: url.searchParams.get("mount_zone") || undefined,
          room_type: url.searchParams.get("room_type") || undefined,
          distribution_mode: url.searchParams.get("mode") || undefined,
          limit: url.searchParams.get("limit") ? Number(url.searchParams.get("limit")) : 12,
          offset: url.searchParams.get("offset") ? Number(url.searchParams.get("offset")) : 0,
        },
        opts
      );
      res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
      res.end(JSON.stringify(data));
      return;
    }

    // 4. Open License Attribution Registry Endpoint (/attribution)
    if (url.pathname === "/attribution" && req.method === "GET") {
      const rows = await dbAdapter.queryAll(
        "SELECT license, attribution, COUNT(*) AS count FROM families GROUP BY license, attribution ORDER BY count DESC"
      );
      res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
      res.end(JSON.stringify({
        policy: "100% Copyright-Clean: MIT Original + CC0 1.0 Public Domain + CC-BY 3.0 (Free Open Access with Attribution, zero DRM/NC/LAL/unlicensed files).",
        credits: rows,
      }, null, 2));
      return;
    }

    // 5. Clean PNG thumbnails
    if (url.pathname.startsWith("/thumbs/") && req.method === "GET") {
      const fname = path.basename(url.pathname);
      const localThumb = path.join(THUMBS_DIR, fname);
      if (fs.existsSync(localThumb)) {
        res.writeHead(200, { "Content-Type": "image/png", "Cache-Control": "public, max-age=86400" });
        fs.createReadStream(localThumb).pipe(res);
        return;
      }
      if (HF_PUBLIC_REPO) {
        res.writeHead(302, { Location: `https://huggingface.co/datasets/${HF_PUBLIC_REPO}/resolve/main/thumbs/${fname}` });
        res.end();
        return;
      }
    }

    // 6. Health check
    if (url.pathname === "/health") {
      const row = await dbAdapter.queryOne("SELECT COUNT(*) AS cnt FROM families");
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ ok: true, families: Number(row?.cnt || 0), donation_mode: DONATION_MODE, polar_enabled: Boolean(POLAR_ORG_ID) }));
      return;
    }

    // 7. Landing page UI
    if (url.pathname === "/" || url.pathname === "/index.html") {
      const row = await dbAdapter.queryOne("SELECT COUNT(*) AS cnt FROM families");
      res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
      res.end(renderHtml(origin, { total: Number(row?.cnt || 0) }));
      return;
    }

    res.writeHead(404);
    res.end("Not Found");
  });
  return server;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const srv = createServer(PORT);
  srv.listen(PORT, "0.0.0.0", () => {
    process.stderr.write(`AI-Ready BIM Family MCP v4 listening on http://0.0.0.0:${PORT}/mcp (DONATION_MODE=${DONATION_MODE})\n`);
  });
}
