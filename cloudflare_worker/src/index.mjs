/**
 * AI-Ready BIM Family Library MCP v4 — Cloudflare Workers Free Tier + D1 + Hugging Face Datasets CDN.
 *
 * 100% Free Forever (Zero Credit Card, Zero R2 Required, Zero Paywall):
 *   - POST /mcp              -> Streamable HTTP MCP v4 JSON-RPC 2.0 (7 AI tools incl. plan_room_layout & get_batch_revit_loader, 3 Prompts, 3 Resources)
 *   - GET  /mcp              -> Human-readable MCP connection instructions JSON
 *   - GET  /api/search       -> Public REST search API (EN/ZH FTS5 + 5 Regions + Mount Zone + Category)
 *   - GET  /api/family/:id   -> Detailed family JSON + Spatial Placement Contract
 *   - GET  /attribution      -> Open License & Original Creator Attribution Registry JSON
 *   - GET  /thumbs/:file     -> 302 redirect to clean PNG thumbnail on Hugging Face Datasets CDN
 *   - GET  /download/:id.rfa -> 302 redirect to Revit 2023-2027 universal .rfa on Hugging Face Datasets CDN (or official referral JSON)
 *   - GET  /health           -> Health check JSON
 *   - GET  /                 -> Built-in interactive Web Explorer & 1-Click MCP Copy UI
 */
import { handleMcpJsonRpc, handleToolCall } from "./mcp_core.mjs";

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization, Mcp-Session-Id",
};

function makeD1Adapter(d1) {
  return {
    async queryAll(sql, params = []) {
      const res = await d1.prepare(sql).bind(...params).all();
      return res.results || [];
    },
    async queryOne(sql, params = []) {
      return await d1.prepare(sql).bind(...params).first();
    },
  };
}

function jsonResp(obj, status = 200) {
  return new Response(JSON.stringify(obj, null, 2), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", ...CORS_HEADERS },
  });
}

function renderLandingHtml(origin, totalFamilies, hfRepo, hfSpaceUrl) {
  const mcpUrl = `${origin}/mcp`;
  const hfDatasetUrl = `https://huggingface.co/datasets/${hfRepo}`;
  const mcpSnippet = JSON.stringify(
    { mcpServers: { "ai-ready-bim-families": { url: mcpUrl } } },
    null,
    2
  );
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>AI-Ready BIM Family Library MCP v4 (Free Remote MCP)</title>
<style>
  :root { --bg:#0d1117; --card:#161b22; --line:#30363d; --text:#e6edf3; --muted:#8b949e; --accent:#58a6ff; --green:#3fb950; --gold:#d29922; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); }
  .wrap { max-width:1200px; margin:0 auto; padding:28px 20px 64px; }
  h1 { margin:0 0 8px; font-size:28px; }
  .sub { color:var(--muted); margin:0 0 18px; line-height:1.5; }
  .hero { display:grid; grid-template-columns:1.6fr 1fr; gap:14px; margin-bottom:20px; }
  @media(max-width:820px){ .hero { grid-template-columns:1fr; } }
  .box { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px; }
  pre { margin:10px 0 0; padding:12px; background:#090d13; border-radius:8px; overflow:auto; color:#7ee787; font-size:12.5px; }
  .row { display:flex; gap:10px; flex-wrap:wrap; margin-bottom:14px; }
  input, select, button { background:#090d13; color:var(--text); border:1px solid var(--line); border-radius:8px; padding:10px 12px; font-size:14px; }
  input { flex:1; min-width:220px; }
  button { background:var(--accent); color:#0d1117; font-weight:700; border:none; cursor:pointer; }
  .btn-sec { background:#21262d; color:var(--text); border:1px solid var(--line); font-weight:600; }
  .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(255px,1fr)); gap:14px; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px; display:flex; flex-direction:column; gap:7px; }
  .thumb { width:100%; height:140px; object-fit:contain; background:#f8fafc; border-radius:6px; }
  .badge { display:inline-block; font-size:11px; padding:2px 7px; border-radius:999px; background:#21262d; color:#c9d1d9; margin:0 4px 4px 0; }
  .b-mit { background:#122b18; color:var(--green); }
  .b-cc0 { background:#13233a; color:var(--accent); }
  .b-ccby { background:#2e2208; color:var(--gold); }
  .id { font-family:monospace; font-size:12px; color:var(--accent); display:flex; justify-content:space-between; }
  .title { font-weight:600; font-size:14px; }
  .meta { font-size:12px; color:var(--muted); }
  .dl { margin-top:auto; display:inline-block; text-align:center; padding:8px 10px; border-radius:7px; background:#238636; color:#fff; font-weight:600; font-size:13px; text-decoration:none; }
  a.lnk { color:var(--accent); text-decoration:none; }
</style>
</head>
<body>
<div class="wrap">
  <h1>AI-Ready BIM Family Library MCP v4</h1>
  <p class="sub">${totalFamilies.toLocaleString()} Revit 2023–2027 Universal Families &bull; 7 AI Spatial Tools (<code>plan_room_layout</code>, <code>get_batch_revit_loader</code>) &bull; 5 Regional Codes &bull; <a class="lnk" href="/attribution">Attribution JSON</a> &bull; <a class="lnk" href="${hfDatasetUrl}" target="_blank">HF Dataset</a> &bull; <a class="lnk" href="${hfSpaceUrl}" target="_blank">HF Explorer</a></p>
  <div class="hero">
    <div class="box">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
        <strong>Connect Claude / Cursor / Antigravity in 10 Seconds (Zero Install):</strong>
        <button id="copyMcp" class="btn-sec" style="padding:6px 10px;font-size:12px;" onclick="copyMcp()">Copy MCP JSON</button>
      </div>
      <pre id="mcpJson">${mcpSnippet}</pre>
    </div>
    <div class="box">
      <strong>100% Free Forever &bull; 轉發請註明來源與原作者</strong>
      <p class="meta" style="margin:8px 0 12px;">Zero paywall, zero DRM, zero install. Every family is verified MIT / CC0-1.0 / CC-BY-3.0 and binary zero-leak audited. When reposting or redistributing, please credit <code>timmomo / AI-Ready BIM Family Library</code> and the original creator(s) listed in <code>ATTRIBUTION.md</code>.</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button id="copyCite" class="btn-sec" onclick="copyCitation()">Copy Attribution / 複製署名</button>
        <a class="dl" style="margin-top:0;background:#1f6feb;" href="${hfDatasetUrl}/blob/main/ATTRIBUTION.md" target="_blank">ATTRIBUTION.md</a>
      </div>
    </div>
  </div>
  <div class="row">
    <input id="q" placeholder="Search EN/ZH (e.g. sofa, 鐵閘, BS1363, NEMA, DIN18101, SG24A65, lamp, tree)..." />
    <select id="reg">
      <option value="">All Regions</option>
      <option value="GLOBAL">GLOBAL (Universal Metric)</option>
      <option value="HK_UK_BS">HK / UK (BD/BFA/FSD/BS1363)</option>
      <option value="US_ANSI">US / Canada (NEC/ADA/NFPA)</option>
      <option value="EU_ISO">EU (DIN/EN/Schuko)</option>
      <option value="CN_GB">CN (GB 50016/PZ30)</option>
    </select>
    <select id="mz">
      <option value="">All Mount Zones</option>
      <option value="floor">Floor</option>
      <option value="wall_opening">Wall Opening</option>
      <option value="wall_surface">Wall Surface</option>
      <option value="ceiling">Ceiling</option>
      <option value="outdoor">Outdoor</option>
    </select>
    <button onclick="doSearch()">Search</button>
  </div>
  <div id="stat" class="meta" style="margin-bottom:12px;"></div>
  <div id="grid" class="grid"></div>
</div>
<script>
function copyMcp() {
  navigator.clipboard.writeText(document.getElementById('mcpJson').textContent).then(() => {
    const b = document.getElementById('copyMcp'); b.textContent = 'Copied!';
    setTimeout(() => { b.textContent = 'Copy MCP JSON'; }, 1800);
  });
}
function copyCitation() {
  const txt = "Source: AI-Ready BIM Family Library by timmomo (${hfDatasetUrl}) | Original Creators & Licenses: See ATTRIBUTION.md (MIT Code-as-Families by timmomo; CC0 1.0 by Poly Haven, Kenney, KayKit & BlendSwap; CC-BY 3.0 by Scopia, Andrew Kator & Jennifer Legaz, Reallusion & BlendSwap via Sweet Home 3D).";
  navigator.clipboard.writeText(txt).then(() => {
    const b = document.getElementById('copyCite'); b.textContent = 'Copied! 已複製署名';
    setTimeout(() => { b.textContent = 'Copy Attribution / 複製署名'; }, 2000);
  });
}
async function doSearch() {
  const params = new URLSearchParams({ limit: '24' });
  const q = document.getElementById('q').value.trim();
  const reg = document.getElementById('reg').value;
  const mz = document.getElementById('mz').value;
  if (q) params.set('q', q);
  if (reg) params.set('region', reg);
  if (mz) params.set('mount_zone', mz);
  const res = await fetch('/api/search?' + params.toString());
  const data = await res.json();
  document.getElementById('stat').textContent = 'Found ' + data.total_matches.toLocaleString() + ' families (showing ' + data.returned + ')';
  document.getElementById('grid').innerHTML = (data.items || []).map(it => {
    const isRef = it.distribution_mode === 'official_referral';
    const bCls = it.license === 'MIT' ? 'b-mit' : (String(it.license||'').startsWith('CC0') ? 'b-cc0' : 'b-ccby');
    const dlUrl = isRef ? (it.official_download_url || '#') : ('/download/' + it.id + '.rfa');
    const dlLbl = isRef ? 'Official Portal ↗' : ('Download .rfa (' + Math.round(it.file_size_kb || 450) + ' KB)');
    return \`<div class="card">
      \${it.thumbnail_url ? '<img class="thumb" loading="lazy" src="' + it.thumbnail_url + '" />' : '<div class="thumb" style="display:flex;align-items:center;justify-content:center;color:#555;font-size:12px;">Official Portal Referral</div>'}
      <div class="id"><span>\${it.id}</span><span class="badge \${bCls}">\${it.license || 'MIT'}</span></div>
      <div class="title">\${it.display_name}</div>
      <div><span class="badge">\${it.category}</span><span class="badge">\${it.region || 'GLOBAL'}</span><span class="badge">\${it.mount_zone || 'floor'}</span></div>
      <div class="meta">Z=\${it.mount_elevation_mm || 0}mm &bull; Clr=\${it.clearance_front_mm || 600}mm &bull; Revit \${it.revit_version || 2023}+</div>
      <a class="dl" href="\${dlUrl}" target="_blank" rel="noopener">\${dlLbl}</a>
    </div>\`;
  }).join('');
}
document.getElementById('q').addEventListener('keydown', e => { if (e.key === 'Enter') doSearch(); });
doSearch();
</script>
</body>
</html>`;
}

export default {
  async fetch(request, env) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }

    const url = new URL(request.url);
    const db = makeD1Adapter(env.DB);
    const hfRepo = (env.HF_PUBLIC_REPO || "timmomo/ai-ready-bim-library").trim();
    const hfSpaceUrl = (env.HF_SPACE_URL || "https://huggingface.co/spaces/timmomo/ai-ready-bim-mcp").trim();
    const hfResolve = `https://huggingface.co/datasets/${hfRepo}/resolve/main`;

    const opts = {
      baseUrl: url.origin,
      r2PublicBase: url.origin,
      hfPublicRepo: hfRepo,
      donationMode: true,
      checkoutUrl: `https://huggingface.co/datasets/${hfRepo}`,
    };

    // 1. Optional Bearer Auth guard (unset by default -> 100% open public access)
    if (env.MCP_API_KEY && url.pathname === "/mcp") {
      const auth = request.headers.get("Authorization") || "";
      if (auth !== `Bearer ${env.MCP_API_KEY}`) {
        return jsonResp({ error: "unauthorized" }, 401);
      }
    }

    // 2. MCP Streamable HTTP endpoint (POST /mcp) + helpful GET /mcp info
    if (url.pathname === "/mcp" && request.method === "GET") {
      return jsonResp({
        name: "ai-ready-bim-family-mcp",
        version: "4.0.0",
        transport: "Streamable HTTP (POST JSON-RPC 2.0 to this URL)",
        license_policy: "100% Free Forever — Redistribution requires crediting timmomo / AI-Ready BIM Family Library and original creator(s) in ATTRIBUTION.md",
        dataset_url: `https://huggingface.co/datasets/${hfRepo}`,
        connect_example: { mcpServers: { "ai-ready-bim-families": { url: `${url.origin}/mcp` } } },
      });
    }

    if (url.pathname === "/mcp" && request.method === "POST") {
      let body;
      try {
        body = await request.json();
      } catch {
        return jsonResp({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "Parse error" } }, 400);
      }

      if (Array.isArray(body)) {
        const results = [];
        for (const msg of body) {
          const r = await handleMcpJsonRpc(db, msg, opts);
          if (r !== null) results.push(r);
        }
        return jsonResp(results);
      }

      const reply = await handleMcpJsonRpc(db, body, opts);
      if (reply === null) {
        return new Response(null, { status: 202, headers: CORS_HEADERS });
      }
      return jsonResp(reply);
    }

    // 3. Public REST search API
    if (url.pathname === "/api/search" && request.method === "GET") {
      const data = await handleToolCall(
        db,
        "search_families",
        {
          query: url.searchParams.get("q") || undefined,
          category: url.searchParams.get("category") || undefined,
          domain: url.searchParams.get("domain") || undefined,
          region: url.searchParams.get("region") || undefined,
          mount_zone: url.searchParams.get("mount_zone") || undefined,
          room_type: url.searchParams.get("room_type") || undefined,
          host_type: url.searchParams.get("host_type") || undefined,
          max_revit_version: url.searchParams.get("max_ver") ? Number(url.searchParams.get("max_ver")) : undefined,
          limit: url.searchParams.get("limit") ? Number(url.searchParams.get("limit")) : 12,
          offset: url.searchParams.get("offset") ? Number(url.searchParams.get("offset")) : 0,
        },
        opts
      );
      return jsonResp(data);
    }

    // 4. Family Detail REST API
    if (url.pathname.startsWith("/api/family/") && request.method === "GET") {
      const fid = url.pathname.replace("/api/family/", "").trim();
      const data = await handleToolCall(db, "get_family_detail", { family_id: fid }, opts);
      return jsonResp(data, data.error ? 404 : 200);
    }

    // 5. Open License & Creator Attribution Registry (/attribution)
    if (url.pathname === "/attribution" && request.method === "GET") {
      const rows = await db.queryAll(
        "SELECT license, attribution, COUNT(*) AS count FROM families GROUP BY license, attribution ORDER BY count DESC"
      );
      return jsonResp({
        policy: "100% Free Forever (Zero Paywall / Zero DRM). Redistribution requires crediting timmomo / AI-Ready BIM Family Library AND the original creator(s) listed below.",
        source_url: `https://huggingface.co/datasets/${hfRepo}`,
        full_attribution_md: `https://huggingface.co/datasets/${hfRepo}/blob/main/ATTRIBUTION.md`,
        credits: rows,
      });
    }

    // 6. Clean PNG Thumbnail delivery -> 302 redirect to Hugging Face Datasets CDN (0 R2 cost!)
    if (url.pathname.startsWith("/thumbs/") && request.method === "GET") {
      const fname = url.pathname.slice("/thumbs/".length).replace(/[^A-Za-z0-9_.-]/g, "");
      if (!fname || fname.toUpperCase().startsWith("FAM-")) {
        return new Response("Not Found", { status: 404, headers: CORS_HEADERS });
      }
      return new Response(null, {
        status: 302,
        headers: {
          Location: `${hfResolve}/thumbs/${fname}`,
          "Cache-Control": "public, max-age=86400",
          ...CORS_HEADERS,
        },
      });
    }

    // 7. Native Revit 2023-2027 .rfa download -> 302 redirect to Hugging Face Datasets CDN (100% Free Open Access!)
    if (url.pathname.startsWith("/download/") && url.pathname.endsWith(".rfa") && request.method === "GET") {
      const fid = url.pathname.slice("/download/".length, -".rfa".length).toUpperCase();
      if (fid.startsWith("FAM-")) return jsonResp({ error: "family_not_found" }, 404);
      const fam = await db.queryOne(
        "SELECT id, rfa_object_key, distribution_mode, license, attribution, external_url FROM families WHERE id = ?",
        [fid]
      );
      if (!fam) return jsonResp({ error: "family_not_found", family_id: fid }, 404);

      if (fam.distribution_mode === "official_referral") {
        return jsonResp({
          family_id: fam.id,
          distribution_mode: "official_referral",
          license: fam.license,
          attribution: fam.attribution,
          official_download_url: fam.external_url,
          note: "Download directly from the official portal under its terms (not mirrored by this server).",
        });
      }

      return new Response(null, {
        status: 302,
        headers: {
          Location: `${hfResolve}/${fam.rfa_object_key}`,
          "X-License": fam.license || "MIT",
          "X-Attribution": `AI-Ready BIM Family Library by timmomo | ${fam.attribution || ""}`,
          "Cache-Control": "public, max-age=86400",
          ...CORS_HEADERS,
        },
      });
    }

    // 8. Health check
    if (url.pathname === "/health") {
      const row = await db.queryOne("SELECT COUNT(*) AS cnt FROM families");
      return jsonResp({
        ok: true,
        families: Number(row?.cnt || 0),
        mode: "free_open_access_attribution_required",
        hf_dataset: hfRepo,
      });
    }

    // 9. Landing page + interactive catalog browser
    if (url.pathname === "/" || url.pathname === "/index.html") {
      const row = await db.queryOne("SELECT COUNT(*) AS cnt FROM families");
      return new Response(renderLandingHtml(url.origin, Number(row?.cnt || 0), hfRepo, hfSpaceUrl), {
        headers: { "Content-Type": "text/html; charset=utf-8", ...CORS_HEADERS },
      });
    }

    return new Response("Not Found", { status: 404, headers: CORS_HEADERS });
  },
};
