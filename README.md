# AI-Ready BIM Family Library MCP v4 (Revit 2023–2027 Universal • 100% Free Open Access • Spatial AI)

**Live Public Dataset (2,589 `.rfa` + 2,589 PNG thumbs + SQLite)**: https://huggingface.co/datasets/timmomo/ai-ready-bim-library  
**Live Remote HTTP MCP (Zero-Install Cloudflare Edge)**: `https://ai-ready-bim-mcp.timmomo-bim.workers.dev/mcp`  
**Live Interactive Web Explorer (Free Hugging Face Static Space)**: https://huggingface.co/spaces/timmomo/ai-ready-bim-mcp  
**GitHub Repository**: https://github.com/timwong04022-droid/BIM_ITEM_MCP

A lightweight, **100% free, zero-leak AI-Ready Revit BIM Family Library & MCP v4** exposing **2,595 100%-copyright-clean entries** (**2,589 native Revit 2023–2027 universal `.rfa` binaries + 6 official referrals**) with **Spatial Placement Contracts**, **Auto Room Layout (`plan_room_layout`)**, **1-Transaction Batch Placement (`get_batch_revit_loader`)**, and **Multi-Region Code Filters (`GLOBAL`, `HK_UK_BS`, `US_ANSI`, `EU_ISO`, `CN_GB`)**.

> **100% Free Forever — Mandatory Attribution on Redistribution（完全免費・轉發請註明來源與原作者）**  
> Free for personal, educational, AI/LLM, and commercial BIM projects (zero paywall, zero DRM). When reposting, mirroring, or redistributing, you **MUST** credit `AI-Ready BIM Family Library by timmomo` (`https://huggingface.co/datasets/timmomo/ai-ready-bim-library`) AND preserve original creator attributions in [`ATTRIBUTION.md`](ATTRIBUTION.md).

Compatible with Claude Desktop, Cursor, Antigravity, and any Revit MCP (`revit-mcp`, `rvt-mcp`, `revit-model-mcp`, `revit-mcp-v2`, Revit 2027 native MCP).

---

## Clean Separation: Publishable vs Private

| Folder / Catalog | Scope | Contents | Size & Compatibility | Safety & License |
| :--- | :---: | :--- | :---: | :--- |
| **`publishable_library/`** + `data/catalog_public.sqlite` | **Public / Voluntary Donation** | **2,589 native `.rfa`** (300 original MIT Code-as-Families + 219 Poly Haven CC0 + 1,486 SH3D/KayKit/Kenney CC0 + 584 SH3D CC-BY 3.0) + **6 Official Referrals** | **~1.18 GB** total (avg 479 KB/file) • **Revit 2023–2027+ Universal** | **100% Copyright-Clean** (MIT + CC0-1.0 + CC-BY-3.0 open free w/ `ATTRIBUTION.md`) & **2,589/2,589 Binary Zero-Leak Verified** |

### Publishable Folder Layout (`publishable_library/`)
- `01_free_mit_and_cc0/` (**308 `.rfa`**): Free MIT & CC0 starter pack (zero attribution required)
- `02_free_ccby_attributed/` (**584 `.rfa`**): Permanently free open-access CC-BY 3.0 interior/entourage pack (zero paywall / zero DRM, paired with auto-generated `ATTRIBUTION.md`)
- `03_pro_mit_engineering/` (**232 `.rfa`**): 100% original MIT structural, MEP, valves, F&B, lab, gym, logistics & 5-region compliance families
- `04_pro_cc0_realistic_and_urban/` (**1,465 `.rfa`**): 100% CC0 Poly Haven photorealistic furniture/lighting/planting + BlendSwap-CC0 + Kenney/KayKit interior, building, city, factory, nature, vehicles & transit
- `05_pro_usace_public_domain/`: Optional drop-in slot for USACE UBOL US Gov Public Domain `.rfa`
- `06_free_official_referrals/`: Metadata-only official links to CIC HK & USACE (zero mirrored binaries)

---

## Why LLMs Love This MCP (Beyond Plain 3D Download Sites)

- **7 AI-First MCP Tools**:
  1. `list_categories` — Browse disciplines, regions, license groups & counts
  2. `search_families` — Multi-dimensional filter (`query`, `category`, `region`, `mount_zone`, `room_type`, `max_width_mm`, `max_depth_mm`, `license_group`, `tier`)
  3. `get_family_detail` — Full Placement Contract (`Origin: Bottom-Center, Facing +Y`, `mount_zone`, `mount_elevation_mm`, `clearance_front_mm`, `clearance_side_mm`, types & real mm dimensions)
  4. `match_room_kit` — 18 curated room kits (HK bedroom, office, kitchen, ADA/BFA washroom, hospital ward, hotel suite, plantroom, F&B, lab, gym, etc.)
  5. **`plan_room_layout`** — Pass `room_type`, `width_mm`, `depth_mm`, `region` → returns collision-free `(x_mm, y_mm, z_mm, rotation_deg)` coordinates, floor coverage %, and ready-to-run `batch_items[]`!
  6. **`get_batch_revit_loader`** — Generates a single-transaction IronPython/pyRevit loader script that downloads, loads, and places an entire room layout in Revit at once
  7. `get_revit_load_snippet` — Single-family Revit API / MCP snippet
- **3 MCP Prompts**: `furnish_room`, `regional_mep_compliance`, `audit_room_clearances`
- **3 MCP Resources**: `catalog://overview`, `catalog://kits`, `catalog://attribution`

---

## Multi-Region Standards Coverage (300 Original MIT Parametric Families, 573 Types)

- **`GLOBAL` (2,511 total)**: Universal metric doors, windows, furniture, casework, structural steel/concrete, industrial piping valves, HVAC, fire protection, ELV/CCTV, accessibility, solar PV, F&B, lab, gym, logistics, urban buildings, nature, and vehicles.
- **`HK_UK_BS` (34)**: BS 1363 13A single/twin sockets, FCU spur, 45A cooker/20A DP switch, 86mm switches, CLP/HEC meter kiosks, HK BD 1100mm barriers (150mm kerb), residential security gates, BFA 2008 tactile map stand / 3500mm disabled parking / twin handrails, DSD U-channels, WSD water tanks / meter cabinets / tank manhole, BD TRS, FSD BS 5041 hydrant boxes / exit signs / fire sand buckets, AC platforms, refuse bins, guard kiosks + 5 CIC HK official referrals.
- **`US_ANSI` (19)**: NEC 200A loadcenters, NEMA 5-15R / 14-50R EV outlets, NFPA 14 FDC & hose cabinets, UL 924 exit signs, 2010 ADA 60" toilet stalls & 96"+60" parking bays, IBC doors, 2'x4' LED troffers, ASHRAE diffusers, RTUs, water heaters, AWWA hydrants + 1 USACE referral.
- **`EU_ISO` (17)**: DIN 18101 doors, EN 14351 tilt-turn windows, EN 14055 concealed WC frames, EN 442 radiators, DIN 43870 consumer units, CEE 7/3 Schuko & IEC 60309 400V sockets, EN 1838 exit signs, Type-2 EV wallboxes, EN 14511 heat pumps, EN 1264 UFH manifolds, MVHR.
- **`CN_GB` (14)**: GB 50016 SG24A65 hydrant boxes & Class-C shaft doors, PZ30 boxes, GB 50311 FTTH boxes, GB 2099 sockets, GB 50096 security doors, squat toilets, gas combi boilers, GB 51251 smoke valves, GB 51309 evacuation signs, blind guide tiles, GB 55037 e-bike sheds, GB/T 20234 EV piles.

---

## Quick Commands

### 1. Rebuild Specs, Previews, Dual Catalogs & Folder Organization
```powershell
python code_as_families/build_80_specs.py
python scripts/render_mit_previews.py
python scripts/organize_publishable_vs_private.py
python scripts/upgrade_catalog_golden.py
python scripts/verify_zero_leak.py
python tests/test_e2e.py
```

### 2. Universal Revit 2023–2027+ Batch Rebuild (Hands-Free CLI via pyRevit)
```powershell
pyrevit run scripts/revit2023_batch_cli.py --revit=2023 --purge
```

### 3. Verify Binary Zero-Leak & Upload to Hugging Face Hub
```powershell
# Audit all 2,589 .rfa binaries without uploading (dry-run)
python scripts/upload_to_hf.py --dir publishable_library --repo <you>/ai-ready-bim-library --tier free --dry-run

# Upload ALL 2,589 clean Revit 2023-2027 .rfa + catalog_public.sqlite + thumbs (Voluntary Donation mode)
$env:HF_TOKEN = "hf_xxxxxxxx"
python scripts/upload_to_hf.py --dir publishable_library --repo <you>/ai-ready-bim-library --tier free --also-upload-catalog
```

### 4. 10-Second Zero-Install Remote MCP Connection (Live on Cloudflare Edge!)
Paste ONE URL into Claude Desktop / Cursor / Antigravity / VS Code — **zero install, 24/7 online, 100% free**:
```json
{
  "mcpServers": {
    "ai-ready-bim-families": {
      "url": "https://ai-ready-bim-mcp.timmomo-bim.workers.dev/mcp"
    }
  }
}
```
- **Live Remote HTTP MCP**: `https://ai-ready-bim-mcp.timmomo-bim.workers.dev/mcp`
- **Live Interactive Explorer**: https://huggingface.co/spaces/timmomo/ai-ready-bim-mcp
- **Live Dataset (2,589 `.rfa` + 2,589 PNG thumbs + SQLite)**: https://huggingface.co/datasets/timmomo/ai-ready-bim-library
