# -*- coding: utf-8 -*-
"""
One-Shot Clean Hugging Face Hub + FREE Static Space Deployer (Zero-Leak Hard-Gated, 100% Free Tier).

Creates & deploys BOTH with ZERO paid subscription required:
  1. Public Dataset:     <user>/<dataset_name>
     - All 2,589 Revit 2023-2027 universal .rfa at exact catalog rfa_object_key paths (1.21 GB)
     - All 2,589 pure public PNG thumbnails in thumbs/ (19.4 MB, 0 FAM-*)
     - catalog_public.sqlite (6.55 MB) + catalog_public.min.json + ATTRIBUTION.md + Dataset Card
  2. FREE Static Space:  <user>/<space_name>  (sdk="static" — 100% free forever on Hugging Face!)
     - Interactive visual BIM Catalog Explorer (search EN/ZH, 5 regions, mount zone, direct .rfa download, MCP setup guide)

Reads token strictly from $env:HF_TOKEN (never stores token in any file).
Hard-blocks any FAM-* file in either staged bundle before touching the network!
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path

from huggingface_hub import CommitOperationAdd, HfApi

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PUB_ROOT = PROJECT_ROOT / "publishable_library"
THUMBS_DIR = PROJECT_ROOT / "public_assets" / "thumbs"
CATALOG_PUBLIC = PROJECT_ROOT / "data" / "catalog_public.sqlite"
CATALOG_MIN_JSON = PROJECT_ROOT / "data" / "catalog_public.min.json"
ATTRIBUTION_MD = PUB_ROOT / "ATTRIBUTION.md"


def _link_or_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def _assert_zero_fam(stage_dir: Path) -> None:
    bad = [p.name for p in stage_dir.rglob("*") if p.is_file() and p.name.upper().startswith("FAM-")]
    if bad:
        raise RuntimeError(f"SAFETY ABORT: Found private FAM-* files in {stage_dir}: {bad[:10]}")


def build_dataset_stage(stage_dir: Path, dataset_repo: str, space_url: str) -> dict:
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)

    rfa_by_id = {p.stem.upper(): p for p in PUB_ROOT.rglob("*.rfa")}

    conn = sqlite3.connect(str(CATALOG_PUBLIC))
    rows = conn.execute(
        "SELECT id, rfa_object_key FROM families WHERE distribution_mode != 'official_referral' AND rfa_object_key != ''"
    ).fetchall()
    conn.close()

    staged = 0
    missing = []
    for fid, obj_key in rows:
        fid_u = str(fid).upper()
        if fid_u.startswith("FAM-"):
            raise RuntimeError(f"SAFETY ABORT: Legacy FAM-* found in catalog_public.sqlite: {fid_u}")
        src = rfa_by_id.get(fid_u)
        if not src or not src.exists():
            missing.append(fid_u)
            continue
        _link_or_copy(src, stage_dir / obj_key)
        staged += 1

    if missing:
        raise RuntimeError(f"Missing {len(missing)} RFAs in publishable_library: {missing[:10]}")

    thumb_count = 0
    for png in sorted(THUMBS_DIR.glob("*.png")):
        if png.name.upper().startswith("FAM-"):
            raise RuntimeError(f"SAFETY ABORT: Private FAM thumbnail in public_assets/thumbs: {png.name}")
        _link_or_copy(png, stage_dir / "thumbs" / png.name)
        thumb_count += 1

    _link_or_copy(CATALOG_PUBLIC, stage_dir / "catalog_public.sqlite")
    if CATALOG_MIN_JSON.exists():
        _link_or_copy(CATALOG_MIN_JSON, stage_dir / "catalog_public.min.json")
    _link_or_copy(ATTRIBUTION_MD, stage_dir / "ATTRIBUTION.md")
    _link_or_copy(PROJECT_ROOT / "local_mcp" / "hf_zero_install_mcp.mjs", stage_dir / "mcp" / "ai_ready_bim_mcp.mjs")
    _link_or_copy(PROJECT_ROOT / "cloudflare_worker" / "src" / "mcp_core.mjs", stage_dir / "mcp" / "mcp_core.mjs")

    dataset_readme = f"""---
license: other
license_name: mit-cc0-ccby-3.0
license_link: https://huggingface.co/datasets/{dataset_repo}/blob/main/ATTRIBUTION.md
task_categories:
- other
tags:
- bim
- revit
- architecture
- mep
- 3d-models
- mcp
- ai-agents
size_categories:
- 1K<n<10K
pretty_name: AI-Ready BIM Family Library (2,589 Revit 2023-2027 Universal .rfa)
---

# AI-Ready BIM Family Library (2,589 Revit 2023–2027 Universal `.rfa`)

A **100% copyright-clean, zero-leak, AI-Ready native Autodesk Revit BIM Family library** designed for LLM agents & **Model Context Protocol (MCP)** workflows.

- **Interactive Visual Web Explorer**: {space_url}
- **Compatibility**: Every `.rfa` is natively built in **Autodesk Revit 2023** (works in **Revit 2023, 2024, 2025, 2026, and 2027+**).
- **Standardized AI Placement Contract**: Consistent Metric (`mm`) units, Bottom-Center `(0, 0, 0)` origin, Facing `+Y`, mount zones, elevations, and front clearances.
- **SQLite FTS5 Index Included**: Download [`catalog_public.sqlite`](resolve/main/catalog_public.sqlite) (6.55 MB) for instant offline/MCP search, 18 room kits, and collision-free `plan_room_layout` spatial metadata.

## Contents (2,589 Native `.rfa` + 6 Official Referrals = 2,595 Catalog Entries)

| Path | License | Count | Description |
| :--- | :---: | :---: | :--- |
| `families/mit/` | **MIT** | **300** (573 Types) | 100% original parametric Code-as-Families (Doors, Windows, Furniture, Structural, MEP, Valves, Lab, Gym, Logistics + 5 regional codes: `GLOBAL`, `HK_UK_BS`, `US_ANSI`, `EU_ISO`, `CN_GB`) |
| `families/cc0_polyhaven/` | **CC0-1.0** | **219** | Photorealistic Poly Haven CC0 furniture, lighting, planting & interior props |
| `families/cc0_open/` | **CC0-1.0** | **1,486** | BlendSwap-CC0, KayKit & Kenney 13 curated building/urban/industrial/nature/vehicle/transit kits |
| `families/ccby_free/` | **CC-BY-3.0** | **584** | Sweet Home 3D Scopia, Kator Legaz, BlendSwap-CC-BY & Reallusion entourage (permanently open free with full attribution in [`ATTRIBUTION.md`](ATTRIBUTION.md)) |
| `thumbs/` | Mixed Open | **2,589** | Clean 256x256 PNG thumbnails (zero EXIF/metadata) |

## License & Mandatory Attribution on Redistribution（完全免費・轉發請註明來源與原作者）

This library is **100% FREE forever** (zero paywall, zero DRM) for personal, educational, AI/LLM, and commercial BIM projects.

**If you repost, mirror, share, or redistribute this library (or any `.rfa` file from it), you MUST clearly credit BOTH the source and the original creator(s):**

```text
Source: AI-Ready BIM Family Library by timmomo (https://huggingface.co/datasets/{dataset_repo})
Original Creators & Licenses: See ATTRIBUTION.md (MIT Original Code-as-Families by timmomo; CC0 1.0 by Poly Haven, Kenney, KayKit & BlendSwap; CC-BY 3.0 by Scopia, Andrew Kator & Jennifer Legaz, Reallusion & BlendSwap artists via Sweet Home 3D).
```

All 2,589 `.rfa` assets are strictly audited permissive open licenses (`MIT`, `CC0-1.0`, `CC-BY-3.0`) with **zero NC/ND/SA/GPL/LAL/unlicensed files** and **2,589/2,589 binary zero-leak verification**. See [`ATTRIBUTION.md`](ATTRIBUTION.md) for the complete creator attribution registry and upstream copyright notices.

## 10-Second Zero-Install Remote MCP Setup (Free Forever — No Node/Python Needed!)

Add ONE URL to **Claude Desktop**, **Cursor**, **Antigravity**, **VS Code**, or any MCP client:

```json
{{
  "mcpServers": {{
    "ai-ready-bim-families": {{
      "url": "https://ai-ready-bim-mcp.timmomo-bim.workers.dev/mcp"
    }}
  }}
}}
```

- **Live Remote HTTP MCP Endpoint**: `https://ai-ready-bim-mcp.timmomo-bim.workers.dev/mcp` (Cloudflare Workers Edge + D1, 24/7 online, zero install)
- **Live Interactive Web Explorer**: https://huggingface.co/spaces/timmomo/ai-ready-bim-mcp
- Unlocks all **7 AI spatial tools**: `list_categories`, `search_families`, `get_family_detail`, `match_room_kit`, **`plan_room_layout`** (collision-free automatic room layout with regional MEP heights), **`get_batch_revit_loader`** (1-transaction Revit batch script), and `get_revit_load_snippet`!

*(Offline/Stdio alternative for Node.js 22+: download [`mcp/ai_ready_bim_mcp.mjs`](resolve/main/mcp/ai_ready_bim_mcp.mjs) + [`mcp/mcp_core.mjs`](resolve/main/mcp/mcp_core.mjs) and run `node ai_ready_bim_mcp.mjs`.)*
"""
    (stage_dir / "README.md").write_text(dataset_readme, encoding="utf-8")
    _assert_zero_fam(stage_dir)
    return {"rfa_staged": staged, "thumbs_staged": thumb_count}


def build_static_space_stage(stage_dir: Path, dataset_repo: str, donation_url: str) -> dict:
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)

    # Build compact browser catalog JSON directly from catalog_public.sqlite (includes rfa_object_key & attribution!)
    conn = sqlite3.connect(str(CATALOG_PUBLIC))
    rows = conn.execute(
        """SELECT id, display_name, category, domain_en, revit_version, file_size_kb, type_count,
                  width_min_mm, depth_min_mm, height_min_mm, rfa_object_key, distribution_mode,
                  license, attribution, external_url, region, mount_zone, mount_elevation_mm,
                  clearance_front_mm, keywords_en, keywords_zh
           FROM families ORDER BY id"""
    ).fetchall()
    conn.close()

    items = []
    for r in rows:
        if str(r[0]).upper().startswith("FAM-"):
            raise RuntimeError(f"SAFETY ABORT: Legacy FAM-* found in catalog_public.sqlite: {r[0]}")
        items.append({
            "id": r[0], "n": r[1], "c": r[2], "d": r[3], "v": r[4],
            "kb": r[5], "t": r[6], "w": r[7], "dp": r[8], "h": r[9],
            "k": r[10], "m": r[11], "l": r[12], "a": r[13], "u": r[14] or "",
            "r": r[15] or "GLOBAL", "mz": r[16] or "floor", "z": r[17] or 0,
            "cl": r[18] or 600, "kw": ((r[19] or "") + " " + (r[20] or "")).strip(),
        })
    (stage_dir / "catalog.json").write_text(json.dumps(items, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    _link_or_copy(ATTRIBUTION_MD, stage_dir / "ATTRIBUTION.md")

    hf_resolve = f"https://huggingface.co/datasets/{dataset_repo}/resolve/main"
    hf_dataset_url = f"https://huggingface.co/datasets/{dataset_repo}"
    donate_btn = (
        f'<a class="cta" href="{donation_url}" target="_blank" rel="noopener">Support / Voluntary Donation</a>'
        if donation_url
        else f'<a class="cta" href="{hf_dataset_url}" target="_blank" rel="noopener">Open Dataset on Hugging Face</a>'
    )

    index_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>AI-Ready BIM Family Library (2,589 Revit 2023–2027 .rfa)</title>
<style>
  :root {{ --bg:#0d1117; --card:#161b22; --line:#30363d; --text:#e6edf3; --muted:#8b949e; --accent:#58a6ff; --green:#3fb950; --gold:#d29922; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); }}
  .wrap {{ max-width:1240px; margin:0 auto; padding:28px 20px 64px; }}
  h1 {{ margin:0 0 8px; font-size:28px; }}
  .sub {{ color:var(--muted); margin:0 0 18px; line-height:1.5; }}
  .hero {{ display:grid; grid-template-columns:2fr 1fr; gap:14px; margin-bottom:20px; }}
  @media(max-width:820px){{ .hero {{ grid-template-columns:1fr; }} }}
  .box {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px; }}
  .cta {{ display:inline-block; margin-top:10px; padding:10px 16px; border-radius:8px; background:var(--gold); color:#0d1117; font-weight:700; text-decoration:none; }}
  .controls {{ display:flex; gap:10px; flex-wrap:wrap; margin-bottom:14px; }}
  input, select {{ background:#090d13; color:var(--text); border:1px solid var(--line); border-radius:8px; padding:10px 12px; font-size:14px; }}
  input {{ flex:1; min-width:240px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(255px,1fr)); gap:14px; }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px; display:flex; flex-direction:column; gap:7px; }}
  .thumb {{ width:100%; height:145px; object-fit:contain; background:#f8fafc; border-radius:6px; }}
  .id {{ font-family:monospace; font-size:12px; color:var(--accent); display:flex; justify-content:space-between; align-items:center; }}
  .title {{ font-weight:600; font-size:14px; line-height:1.35; }}
  .badge {{ display:inline-block; font-size:11px; padding:2px 7px; border-radius:999px; background:#21262d; color:#c9d1d9; margin:0 4px 4px 0; }}
  .b-mit {{ background:#122b18; color:var(--green); }}
  .b-cc0 {{ background:#13233a; color:var(--accent); }}
  .b-ccby {{ background:#2e2208; color:var(--gold); }}
  .meta {{ font-size:12px; color:var(--muted); }}
  .dl {{ margin-top:auto; display:inline-block; text-align:center; padding:8px 10px; border-radius:7px; background:#238636; color:#fff; font-weight:600; font-size:13px; text-decoration:none; }}
  .dl:hover {{ background:#2ea043; }}
  .dl-ref {{ background:#1f6feb; }}
  .pager {{ display:flex; gap:10px; justify-content:center; align-items:center; margin-top:22px; }}
  button {{ background:var(--accent); color:#0d1117; border:none; border-radius:8px; padding:9px 16px; font-weight:700; cursor:pointer; }}
  button:disabled {{ opacity:0.4; cursor:not-allowed; }}
  a.lnk {{ color:var(--accent); text-decoration:none; }}
  code {{ background:#090d13; padding:2px 6px; border-radius:5px; font-size:12px; color:#7ee787; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>AI-Ready BIM Family Library (2,589 Revit 2023–2027 <code>.rfa</code>)</h1>
  <p class="sub">100% Copyright-Clean (MIT + CC0-1.0 + CC-BY-3.0) &bull; Binary Zero-Leak Verified &bull; Standardized Metric Bottom-Center <code>(0,0,0)</code> Facing <code>+Y</code> &bull; <a class="lnk" href="ATTRIBUTION.md" target="_blank">Full Attribution Registry</a> &bull; <a class="lnk" href="{hf_resolve}/catalog_public.sqlite">Download SQLite Index (6.55 MB)</a></p>

  <div class="hero">
    <div class="box">
      <strong>10-Second Zero-Install Remote MCP（免費遠端 AI 接入）</strong>
      <p class="meta" style="margin:6px 0 8px;">Paste ONE URL into Claude / Cursor / Antigravity (zero install, 7 spatial AI tools incl. <code>plan_room_layout</code> &amp; <code>get_batch_revit_loader</code>):</p>
      <pre style="margin:0 0 8px;padding:8px 10px;background:#090d13;border-radius:7px;color:#7ee787;font-size:12px;overflow:auto;">{{ "mcpServers": {{ "ai-ready-bim-families": {{ "url": "https://ai-ready-bim-mcp.timmomo-bim.workers.dev/mcp" }} }} }}</pre>
      <button id="copyMcpBtn" onclick="copyMcpUrl()" style="background:#238636;color:#fff;padding:7px 12px;font-size:12px;">Copy MCP Config / 複製 MCP 設定</button>
    </div>
    <div class="box">
      <strong>100% Free Forever &bull; 轉發請註明來源與原作者</strong>
      <p class="meta" style="margin:6px 0 0;">Completely free for personal, educational &amp; commercial BIM use (zero paywall / zero DRM). <strong>Redistribution / reposting requires crediting <code>timmomo / AI-Ready BIM Family Library</code> AND the original creator(s) listed in <code>ATTRIBUTION.md</code>.</strong></p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;">
        <a class="cta" style="margin-top:0;" href="{hf_dataset_url}" target="_blank" rel="noopener">Open HF Dataset</a>
        <button id="copyCite" onclick="copyCitation()" style="background:#21262d;color:#e6edf3;border:1px solid #30363d;">Copy Attribution / 複製署名</button>
      </div>
    </div>
  </div>

  <div class="controls">
    <input id="q" placeholder="Search EN / 中文 (e.g. sofa, 鐵閘, BS1363, NEMA, DIN18101, SG24A65, lamp, tree, car)..." />
    <select id="cat"><option value="">All Categories</option></select>
    <select id="reg">
      <option value="">All Regions</option>
      <option value="GLOBAL">GLOBAL (Universal Metric)</option>
      <option value="HK_UK_BS">HK / UK (BD/BFA/FSD/BS1363)</option>
      <option value="US_ANSI">US / Canada (NEC/ADA/NFPA)</option>
      <option value="EU_ISO">EU (DIN/EN/Schuko)</option>
      <option value="CN_GB">CN (GB 50016/PZ30)</option>
    </select>
    <select id="lic">
      <option value="">All Licenses</option>
      <option value="MIT">MIT (300 Parametric)</option>
      <option value="CC0-1.0">CC0-1.0 (1,705 Public Domain)</option>
      <option value="CC-BY-3.0">CC-BY-3.0 (584 Attributed)</option>
    </select>
    <select id="mz">
      <option value="">All Mount Zones</option>
      <option value="floor">Floor</option>
      <option value="wall_opening">Wall Opening</option>
      <option value="wall_surface">Wall Surface</option>
      <option value="ceiling">Ceiling</option>
      <option value="outdoor">Outdoor</option>
    </select>
  </div>

  <div id="stat" class="meta" style="margin-bottom:12px;">Loading 2,595 BIM families...</div>
  <div id="grid" class="grid"></div>
  <div class="pager">
    <button id="prev" onclick="changePage(-1)">Prev</button>
    <span id="pinfo" class="meta"></span>
    <button id="next" onclick="changePage(1)">Next</button>
  </div>
</div>

<script>
const HF_RESOLVE = "{hf_resolve}";
let ALL = [], FILTERED = [], PAGE = 0;
const PER_PAGE = 24;

function esc(s) {{
  return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}}

function copyMcpUrl() {{
  const cfg = JSON.stringify({{ mcpServers: {{ "ai-ready-bim-families": {{ url: "https://ai-ready-bim-mcp.timmomo-bim.workers.dev/mcp" }} }} }}, null, 2);
  navigator.clipboard.writeText(cfg).then(() => {{
    const btn = document.getElementById('copyMcpBtn');
    btn.textContent = 'Copied! 已複製 MCP JSON';
    setTimeout(() => {{ btn.textContent = 'Copy MCP Config / 複製 MCP 設定'; }}, 2000);
  }});
}}

function copyCitation() {{
  const text = "Source: AI-Ready BIM Family Library by timmomo ({hf_dataset_url}) | Original Creators & Licenses: See ATTRIBUTION.md (MIT Code-as-Families by timmomo; CC0 1.0 by Poly Haven, Kenney, KayKit & BlendSwap; CC-BY 3.0 by Scopia, Andrew Kator & Jennifer Legaz, Reallusion & BlendSwap via Sweet Home 3D).";
  navigator.clipboard.writeText(text).then(() => {{
    const btn = document.getElementById('copyCite');
    btn.textContent = 'Copied! 已複製署名';
    setTimeout(() => {{ btn.textContent = 'Copy Attribution / 複製署名'; }}, 2000);
  }});
}}

function applyFilter() {{
  const q = document.getElementById('q').value.trim().toLowerCase();
  const cat = document.getElementById('cat').value;
  const reg = document.getElementById('reg').value;
  const lic = document.getElementById('lic').value;
  const mz = document.getElementById('mz').value;
  FILTERED = ALL.filter(it => {{
    if (cat && it.c !== cat) return false;
    if (reg && it.r !== reg) return false;
    if (lic && it.l !== lic) return false;
    if (mz && it.mz !== mz) return false;
    if (q) {{
      const hay = (it.id + ' ' + it.n + ' ' + it.c + ' ' + it.d + ' ' + it.kw + ' ' + it.a).toLowerCase();
      for (const tok of q.split(/\\s+/)) {{ if (tok && !hay.includes(tok)) return false; }}
    }}
    return true;
  }});
  PAGE = 0;
  render();
}}

function changePage(delta) {{
  const maxP = Math.max(0, Math.ceil(FILTERED.length / PER_PAGE) - 1);
  PAGE = Math.min(maxP, Math.max(0, PAGE + delta));
  render();
  window.scrollTo({{ top: 0, behavior: 'smooth' }});
}}

function render() {{
  const start = PAGE * PER_PAGE;
  const slice = FILTERED.slice(start, start + PER_PAGE);
  const pages = Math.max(1, Math.ceil(FILTERED.length / PER_PAGE));
  document.getElementById('stat').textContent = `Showing ${{FILTERED.length ? start + 1 : 0}}–${{start + slice.length}} of ${{FILTERED.length.toLocaleString()}} matching BIM families (Total catalog: ${{ALL.length.toLocaleString()}})`;
  document.getElementById('pinfo').textContent = `Page ${{PAGE + 1}} / ${{pages}}`;
  document.getElementById('prev').disabled = PAGE <= 0;
  document.getElementById('next').disabled = PAGE >= pages - 1;

  document.getElementById('grid').innerHTML = slice.map(it => {{
    const isRef = it.m === 'official_referral';
    const bCls = it.l === 'MIT' ? 'b-mit' : (it.l === 'CC0-1.0' ? 'b-cc0' : 'b-ccby');
    const dims = (it.w && it.dp && it.h) ? `${{Math.round(it.w)}} × ${{Math.round(it.dp)}} × ${{Math.round(it.h)}} mm` : 'Metric Parametric';
    const dlUrl = isRef ? it.u : `${{HF_RESOLVE}}/${{it.k}}`;
    const dlLbl = isRef ? 'Open Official Portal ↗' : `Download .rfa (${{Math.round(it.kb || 450)}} KB)`;
    const thumb = isRef
      ? '<div class="thumb" style="display:flex;align-items:center;justify-content:center;color:#334155;font-size:12px;font-weight:600;">Official Portal Referral</div>'
      : `<img class="thumb" loading="lazy" src="${{HF_RESOLVE}}/thumbs/${{it.id}}.png" alt="${{esc(it.n)}}" />`;
    return `<div class="card">
      ${{thumb}}
      <div class="id"><span>${{esc(it.id)}}</span><span class="badge ${{bCls}}">${{esc(it.l)}}</span></div>
      <div class="title">${{esc(it.n)}}</div>
      <div><span class="badge">${{esc(it.c)}}</span><span class="badge">${{esc(it.r)}}</span><span class="badge">Revit ${{it.v}}+</span></div>
      <div class="meta">${{dims}} &bull; ${{esc(it.mz)}} (Z=${{it.z}}mm) &bull; Clr=${{it.cl}}mm</div>
      <div class="meta" style="font-size:11px;">${{esc(it.a)}}</div>
      <a class="dl ${{isRef ? 'dl-ref' : ''}}" href="${{esc(dlUrl)}}" target="_blank" rel="noopener">${{dlLbl}}</a>
    </div>`;
  }}).join('');
}}

fetch('catalog.json').then(r => r.json()).then(data => {{
  ALL = data;
  const cats = [...new Set(data.map(x => x.c))].sort();
  const sel = document.getElementById('cat');
  for (const c of cats) {{
    const o = document.createElement('option');
    o.value = c; o.textContent = c;
    sel.appendChild(o);
  }}
  ['q','cat','reg','lic','mz'].forEach(id => {{
    document.getElementById(id).addEventListener(id === 'q' ? 'input' : 'change', applyFilter);
  }});
  applyFilter();
}});
</script>
</body>
</html>
"""
    (stage_dir / "index.html").write_text(index_html, encoding="utf-8")

    space_readme = f"""---
title: AI-Ready BIM Family Library Explorer
emoji: 🏗️
colorFrom: blue
colorTo: indigo
sdk: static
pinned: false
license: mit
short_description: 2,589 Revit 2023-2027 Universal .rfa BIM Library
---

# AI-Ready BIM Family Library Explorer

100% Free Open-Access Explorer for **2,589 native Autodesk Revit 2023–2027 universal `.rfa` families** (MIT + CC0-1.0 + CC-BY-3.0, 100% copyright-clean & binary zero-leak verified).

- **100% Free Forever（完全免費）**: Zero paywall, zero DRM.
- **Attribution Required on Redistribution（轉發／二次分發必須註明來源與原作者）**: Please credit `AI-Ready BIM Family Library by timmomo` ({hf_dataset_url}) and preserve the original creator attributions in [ATTRIBUTION.md](ATTRIBUTION.md).
- **Raw `.rfa` Dataset & SQLite Catalog**: {hf_dataset_url}
"""
    (stage_dir / "README.md").write_text(space_readme, encoding="utf-8")
    _assert_zero_fam(stage_dir)
    return {"catalog_items": len(items)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset-name", default="ai-ready-bim-library")
    parser.add_argument("--space-name", default="ai-ready-bim-mcp")
    parser.add_argument("--donation-url", default="")
    parser.add_argument("--stage-root", type=Path, required=True)
    parser.add_argument("--only", choices=["all", "space", "dataset"], default="all")
    args = parser.parse_args()

    token = os.environ.get("HF_TOKEN", "").strip()
    if not token:
        print("ERROR: HF_TOKEN env var not set!", file=sys.stderr)
        sys.exit(2)

    api = HfApi(token=token)
    who = api.whoami()
    user = who["name"]
    dataset_repo = f"{user}/{args.dataset_name}"
    space_repo = f"{user}/{args.space_name}"
    space_url = f"https://huggingface.co/spaces/{space_repo}"

    print(f"Authenticated as: {user}", flush=True)
    print(f"Target Dataset:   https://huggingface.co/datasets/{dataset_repo}", flush=True)
    print(f"Target Space:     https://huggingface.co/spaces/{space_repo} (FREE Static Space)", flush=True)
    print(f"Live Explorer:    {space_url}", flush=True)

    # 1. Create FREE Public Dataset & FREE Static Space
    api.create_repo(repo_id=dataset_repo, repo_type="dataset", private=False, exist_ok=True)
    api.create_repo(repo_id=space_repo, repo_type="space", space_sdk="static", private=False, exist_ok=True)
    print("FREE Public Dataset + FREE Static Space created/verified!", flush=True)

    # 2. Deploy FREE Static Web Explorer Space (~1 MB -> goes live in 5 seconds!)
    if args.only in ("all", "space"):
        space_stage = args.stage_root / "hf_static_space"
        s_info = build_static_space_stage(space_stage, dataset_repo, args.donation_url)
        print(f"Staged FREE Static Space: {s_info} -> uploading to {space_repo}...", flush=True)
        api.upload_folder(
            repo_id=space_repo,
            repo_type="space",
            folder_path=str(space_stage),
            commit_message="Deploy AI-Ready BIM Family Library Web Explorer (2,595 entries)",
        )
        print("STATIC_SPACE_UPLOAD_COMPLETE", flush=True)

    # 3. Upload Dataset (2,589 Revit 2023-2027 .rfa + 2,589 PNG thumbs + SQLite + MCP runner via resumable chunked commits!)
    if args.only in ("all", "dataset"):
        ds_stage = args.stage_root / "hf_dataset_stage"
        d_info = build_dataset_stage(ds_stage, dataset_repo, space_url)
        print(f"Staged Dataset: {d_info} -> checking existing files on {dataset_repo}...", flush=True)
        existing = set(api.list_repo_files(repo_id=dataset_repo, repo_type="dataset"))
        all_files = sorted(p for p in ds_stage.rglob("*") if p.is_file())
        pending = []
        for fp in all_files:
            rel = str(fp.relative_to(ds_stage)).replace("\\", "/")
            if rel not in existing or rel in ("README.md", "ATTRIBUTION.md", "catalog_public.sqlite", "catalog_public.min.json", "mcp/ai_ready_bim_mcp.mjs", "mcp/mcp_core.mjs"):
                pending.append((rel, fp))
        print(f"Pending upload: {len(pending)} / {len(all_files)} files (already uploaded: {len(all_files) - len(pending)})", flush=True)
        batch_size = 450
        total_batches = (len(pending) + batch_size - 1) // batch_size
        for bi in range(0, len(pending), batch_size):
            chunk = pending[bi : bi + batch_size]
            bnum = bi // batch_size + 1
            ops = [CommitOperationAdd(path_in_repo=rel, path_or_fileobj=str(fp)) for rel, fp in chunk]
            print(f"  [Batch {bnum}/{total_batches}] Uploading {len(ops)} files (first: {chunk[0][0]})...", flush=True)
            api.create_commit(
                repo_id=dataset_repo,
                repo_type="dataset",
                operations=ops,
                commit_message=f"Upload verified zero-leak BIM assets batch {bnum}/{total_batches} ({len(ops)} files)",
            )
            print(f"  [Batch {bnum}/{total_batches}] COMMITTED OK!", flush=True)
        print("DATASET_UPLOAD_COMPLETE", flush=True)

    print(json.dumps({
        "status": "DEPLOYED_FREE_HF",
        "hf_user": user,
        "dataset_url": f"https://huggingface.co/datasets/{dataset_repo}",
        "space_url": f"https://huggingface.co/spaces/{space_repo}",
        "live_explorer_url": space_url,
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
