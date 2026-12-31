# -*- coding: utf-8 -*-
"""
Weekly Cloud & Local Health, GitHub Stars, HF Stats & Poly Haven CC0 New-Asset Monitor.

Runs zero-dependency in GitHub Actions (Monday 07:00 Asia/Hong_Kong, even when PC is off!)
OR locally via Antigravity Scheduled Automation.

Checks:
  1. Live Cloudflare HTTPS MCP v4 (/health, POST /mcp tools/list, plan_room_layout)
  2. Live Hugging Face Static Space, Dataset & sample .rfa download (HTTP 200 + OLE2 check)
  3. GitHub repository metrics (stars, forks, watchers, open issues) for timwong04022-droid/BIM_ITEM_MCP
  4. Hugging Face Dataset metrics (downloads, likes) for timmomo/ai-ready-bim-library
  5. Poly Haven CC0 API scan for newly published CC0 BIM models not yet in our library
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MCP_BASE = "https://ai-ready-bim-mcp.timmomo-bim.workers.dev"
GH_REPO = "timwong04022-droid/BIM_ITEM_MCP"
HF_DATASET = "timmomo/ai-ready-bim-library"
HF_SPACE_URL = "https://huggingface.co/spaces/timmomo/ai-ready-bim-mcp"

BIM_CATS = {"furniture", "lighting", "indoor", "electronics", "appliances", "industrial", "street", "nature", "architecture", "plants"}
EXCLUDED_KEYWORDS = ("food", "fruit", "weapon", "sword", "gun", "skull", "toy", "rock", "boulder", "cliff", "mushroom", "bottle", "cup", "mug", "plate", "cutlery", "wine", "wrench", "tape", "mask", "flashlight", "torch", "multimeter", "microscope", "pliers", "hammer", "screwdriver")


def _http_get(url: str, headers: dict | None = None, timeout: int = 25, max_bytes: int | None = None):
    hdrs = {"User-Agent": "ai-ready-bim-mcp-monitor/4.0"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(max_bytes) if max_bytes else r.read()
        return r.status, data


def _http_post_json(url: str, payload: dict, timeout: int = 25):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"User-Agent": "ai-ready-bim-mcp-monitor/4.0", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, json.loads(r.read().decode("utf-8"))


def check_live_endpoints() -> list[dict]:
    results = []
    # 1. Cloudflare /health
    try:
        st, raw = _http_get(f"{MCP_BASE}/health")
        d = json.loads(raw.decode("utf-8"))
        ok = st == 200 and d.get("ok") is True and int(d.get("families", 0)) >= 2500
        results.append({"name": "Cloudflare HTTPS /health", "ok": ok, "detail": f"HTTP {st}, families={d.get('families')}"})
    except Exception as e:
        results.append({"name": "Cloudflare HTTPS /health", "ok": False, "detail": str(e)[:120]})

    # 2. Cloudflare POST /mcp (tools/list + plan_room_layout)
    try:
        st1, d1 = _http_post_json(f"{MCP_BASE}/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
        tools = [t["name"] for t in d1.get("result", {}).get("tools", [])]
        st2, d2 = _http_post_json(
            f"{MCP_BASE}/mcp",
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "plan_room_layout", "arguments": {"room_type": "bedroom", "width_mm": 3600, "depth_mm": 4000, "region": "HK_UK_BS"}}},
        )
        plan = json.loads(d2["result"]["content"][0]["text"])
        ok = st1 == 200 and st2 == 200 and len(tools) == 7 and len(plan.get("placements", [])) >= 6
        results.append({"name": "Cloudflare HTTPS POST /mcp", "ok": ok, "detail": f"tools={len(tools)}, HK bedroom placements={len(plan.get('placements', []))}"})
    except Exception as e:
        results.append({"name": "Cloudflare HTTPS POST /mcp", "ok": False, "detail": str(e)[:120]})

    # 3. HF Space Explorer
    try:
        st, _ = _http_get(HF_SPACE_URL, max_bytes=256)
        results.append({"name": "Hugging Face Static Space", "ok": st == 200, "detail": f"HTTP {st}"})
    except Exception as e:
        results.append({"name": "Hugging Face Static Space", "ok": False, "detail": str(e)[:120]})

    # 4. Sample .rfa binary via Cloudflare -> HF CDN redirect
    try:
        st, head = _http_get(f"{MCP_BASE}/download/GEN-DOR-0001.rfa", max_bytes=16)
        ole = head.startswith(b"\xd0\xcf\x11\xe0")
        results.append({"name": "Live .rfa Download (CF -> HF CDN)", "ok": st == 200 and ole, "detail": f"HTTP {st}, OLE2={ole}"})
    except Exception as e:
        results.append({"name": "Live .rfa Download (CF -> HF CDN)", "ok": False, "detail": str(e)[:120]})

    return results


def fetch_github_stats() -> dict:
    gh_tok = os.environ.get("GITHUB_TOKEN", "").strip()
    hdrs = {"Accept": "application/vnd.github+json"}
    if gh_tok:
        hdrs["Authorization"] = f"Bearer {gh_tok}"
    try:
        _, raw = _http_get(f"https://api.github.com/repos/{GH_REPO}", headers=hdrs)
        d = json.loads(raw.decode("utf-8"))
        return {
            "ok": True,
            "stars": d.get("stargazers_count", 0),
            "forks": d.get("forks_count", 0),
            "watchers": d.get("subscribers_count", 0),
            "open_issues": d.get("open_issues_count", 0),
            "updated_at": d.get("pushed_at", ""),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)[:140]}


def fetch_hf_stats() -> dict:
    try:
        _, raw = _http_get(f"https://huggingface.co/api/datasets/{HF_DATASET}")
        d = json.loads(raw.decode("utf-8"))
        return {
            "ok": True,
            "downloads": d.get("downloads", 0),
            "downloads_all_time": d.get("downloadsAllTime", d.get("downloads", 0)),
            "likes": d.get("likes", 0),
            "last_modified": d.get("lastModified", ""),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)[:140]}


def scan_new_polyhaven_cc0() -> dict:
    # Load already-indexed Poly Haven slugs from local manifest if present, else from HF catalog_public.min.json
    existing_slugs: set[str] = set()
    local_manifest = PROJECT_ROOT / "external_sources" / "polyhaven_cc0" / "polyhaven_cc0_models.json"
    if local_manifest.exists():
        try:
            for m in json.loads(local_manifest.read_text(encoding="utf-8")).get("models", []):
                if m.get("polyhaven_slug"):
                    existing_slugs.add(str(m["polyhaven_slug"]).lower())
        except Exception:
            pass
    if not existing_slugs:
        try:
            _, raw = _http_get(f"https://huggingface.co/datasets/{HF_DATASET}/resolve/main/catalog_public.min.json")
            for it in json.loads(raw.decode("utf-8")):
                if str(it.get("id", "")).startswith("CC0-PH-"):
                    existing_slugs.add(str(it.get("name", "")).lower().replace("ai_ph_", ""))
        except Exception:
            pass

    try:
        _, raw = _http_get("https://api.polyhaven.com/assets?t=models")
        all_models = json.loads(raw.decode("utf-8"))
    except Exception as e:
        return {"ok": False, "error": str(e)[:140], "candidates": []}

    candidates = []
    for slug, meta in all_models.items():
        sl = slug.lower()
        if sl in existing_slugs:
            continue
        cats = {c.lower() for c in (meta.get("categories") or [])}
        if not (cats & BIM_CATS):
            continue
        name = str(meta.get("name", slug))
        check_txt = f"{sl} {name.lower()}"
        if any(bad in check_txt for bad in EXCLUDED_KEYWORDS):
            continue
        candidates.append({
            "slug": slug,
            "name": name,
            "categories": sorted(cats),
            "date_published": meta.get("date_published", 0),
        })

    candidates.sort(key=lambda x: x.get("date_published", 0), reverse=True)
    return {
        "ok": True,
        "total_api_models": len(all_models),
        "already_in_library": len(existing_slugs),
        "new_bim_candidates_count": len(candidates),
        "top_15_newest": candidates[:15],
    }


def render_markdown(now_hkt: str, checks: list[dict], gh: dict, hf: dict, ph: dict) -> str:
    all_ok = all(c["ok"] for c in checks)
    status_badge = "ALL HEALTHY" if all_ok else "ACTION REQUIRED"
    lines = [
        f"# Weekly BIM MCP Monitor Report ({now_hkt} HKT) — {status_badge}",
        "",
        "## 1. Community & Reach Metrics",
    ]
    if gh.get("ok"):
        lines.append(
            f"- **GitHub (`{GH_REPO}`)**: **{gh['stars']} Stars** | **{gh['forks']} Forks** | {gh['watchers']} Watchers | {gh['open_issues']} Open Issues"
        )
    else:
        lines.append(f"- **GitHub**: Error ({gh.get('error')})")

    if hf.get("ok"):
        lines.append(
            f"- **Hugging Face Dataset (`{HF_DATASET}`)**: **{hf['downloads']} downloads (30d)** | **{hf['likes']} Likes**"
        )
    else:
        lines.append(f"- **Hugging Face Dataset**: Error ({hf.get('error')})")

    lines += ["", "## 2. Live Production Endpoint Checks", "", "| Check | Status | Details |", "| :--- | :---: | :--- |"]
    for c in checks:
        lines.append(f"| {c['name']} | {'PASS' if c['ok'] else 'FAIL'} | {c['detail']} |")

    lines += ["", "## 3. Poly Haven CC0 New BIM Asset Radar"]
    if ph.get("ok"):
        lines.append(
            f"- Total Poly Haven 3D models: **{ph['total_api_models']}** | Already tracked: **{ph['already_in_library']}** | New BIM-relevant CC0 candidates: **{ph['new_bim_candidates_count']}**"
        )
        if ph["top_15_newest"]:
            lines += ["", "| Newest Slug | Name | Categories |", "| :--- | :--- | :--- |"]
            for it in ph["top_15_newest"]:
                lines.append(f"| `{it['slug']}` | {it['name']} | {', '.join(it['categories'])} |")
    else:
        lines.append(f"- Poly Haven API check error: {ph.get('error')}")

    lines += [
        "",
        "---",
        "_Automated by `scripts/weekly_monitor.py` (Cloud GitHub Actions Monday 07:00 HKT + Local Antigravity Optimizer Monday 10:00 HKT)._",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-md", type=Path, default=None)
    parser.add_argument("--out-json", type=Path, default=None)
    parser.add_argument("--fail-on-unhealthy", action="store_true")
    args = parser.parse_args()

    hkt = datetime.timezone(datetime.timedelta(hours=8))
    now_hkt = datetime.datetime.now(hkt).strftime("%Y-%m-%d %H:%M")

    checks = check_live_endpoints()
    gh = fetch_github_stats()
    hf = fetch_hf_stats()
    ph = scan_new_polyhaven_cc0()

    md = render_markdown(now_hkt, checks, gh, hf, ph)
    print(md)

    if args.out_md:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        args.out_md.write_text(md, encoding="utf-8")
    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(
            json.dumps({"timestamp_hkt": now_hkt, "checks": checks, "github": gh, "huggingface": hf, "polyhaven": ph}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    if args.fail_on_unhealthy and not all(c["ok"] for c in checks):
        sys.exit(1)


if __name__ == "__main__":
    main()
