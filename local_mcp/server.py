# -*- coding: utf-8 -*-
"""
Zero-Dependency Python 3 Local MCP Stdio Server (stdlib sqlite3 + json only).
Run with:
  python local_mcp/server.py
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("BIM_CATALOG_DB", str(PROJECT_ROOT / "data" / "catalog.sqlite")))

PROTOCOL_VERSION = "2025-03-26"
SERVER_INFO = {"name": "open-bim-family-mcp", "version": "1.0.0"}

TOOLS = [
    {
        "name": "list_categories",
        "description": "Overview of the sanitized BIM Family catalog: total count, Revit categories, domains, host types, Revit versions, and preset room kits.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "search_families",
        "description": "Bilingual (EN/ZH) FTS5 search + structured filters (category, domain, host_type, max_revit_version, min/max width & height in mm).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "category": {"type": "string"},
                "domain": {"type": "string"},
                "host_type": {"type": "string"},
                "tier": {"type": "string", "enum": ["free", "pro"]},
                "distribution_mode": {"type": "string", "enum": ["direct_download", "pro_vault", "official_referral"]},
                "region": {"type": "string", "enum": ["GLOBAL", "HK_UK_BS", "US_ANSI", "EU_ISO", "CN_GB"]},
                "max_revit_version": {"type": "integer"},
                "min_width_mm": {"type": "number"},
                "max_width_mm": {"type": "number"},
                "min_height_mm": {"type": "number"},
                "max_height_mm": {"type": "number"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 25, "default": 10},
                "offset": {"type": "integer", "minimum": 0, "default": 0},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_family_detail",
        "description": "Full AI-Ready specs for a family by public ID (Placement Contract, all Types & dimensions, editable parameters, thumbnail & download key).",
        "inputSchema": {
            "type": "object",
            "properties": {"family_id": {"type": "string"}},
            "required": ["family_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "match_room_kit",
        "description": "Batch-match a preset room kit or custom_items[] list in one tool call.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "kit_id": {"type": "string"},
                "custom_items": {"type": "array", "items": {"type": "object"}},
                "max_revit_version": {"type": "integer"},
                "candidates_per_slot": {"type": "integer", "minimum": 1, "maximum": 5, "default": 2},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_revit_load_snippet",
        "description": "Generate ready-to-run Revit API load & placement snippet (ironpython / csharp / byol_json) tailored to the family's host_type.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "family_id": {"type": "string"},
                "type_name": {"type": "string"},
                "target": {"type": "string", "enum": ["ironpython", "csharp", "byol_json"], "default": "ironpython"},
            },
            "required": ["family_id"],
            "additionalProperties": False,
        },
    },
]


def _fts_query(raw: str | None) -> str:
    if not raw or not raw.strip():
        return ""
    s = raw.strip()
    if re.search(r"\s+OR\s+", s):
        parts = []
        for g in re.split(r"\s+OR\s+", s):
            toks = re.findall(r"[^\W_]+", g, re.UNICODE)
            if len(toks) == 1:
                parts.append(f'"{toks[0]}"*')
            elif len(toks) > 1:
                parts.append("(" + " AND ".join(f'"{t}"*' for t in toks) + ")")
        return " OR ".join(parts)
    toks = re.findall(r"[^\W_]+", s, re.UNICODE)
    return " AND ".join(f'"{t}"*' for t in toks)


def _dims(row: sqlite3.Row) -> dict | None:
    d = {}
    for k, lo, hi in (("width_mm", "width_min_mm", "width_max_mm"), ("height_mm", "height_min_mm", "height_max_mm"), ("depth_mm", "depth_min_mm", "depth_max_mm")):
        if row[lo] is not None:
            d[k] = row[lo] if row[lo] == row[hi] else [row[lo], row[hi]]
    return d or None


SIMP_TO_TRAD = str.maketrans(
    "门卫厕无碍楼墙梁钢铁铝预制组装灯电气柜台栏围单双开卷闸阳晒表场车设备构注释标志阶厨厅净宽长层间体风机线",
    "門衛廁無礙樓牆樑鋼鐵鋁預製組裝燈電氣櫃檯欄圍單雙開捲閘陽曬錶場車設備構註釋標誌階廚廳淨寬長層間體風機線",
)


def _split_cjk(raw: str) -> list[str]:
    norm = raw.translate(SIMP_TO_TRAD).strip()
    out = []
    for t in norm.split():
        if t.upper() == "OR":
            continue
        if re.fullmatch(r"[\u4e00-\u9fff]{3,}", t):
            out.extend(t[i : i + 2] for i in range(0, len(t), 2))
        else:
            out.append(t)
    return out


def _search(conn: sqlite3.Connection, args: dict) -> dict:
    limit = min(max(int(args.get("limit", 10)), 1), 25)
    offset = max(int(args.get("offset", 0)), 0)
    where, params = [], []
    norm_q = str(args.get("query") or "").translate(SIMP_TO_TRAD).strip()
    fts_q = _fts_query(norm_q)
    use_fts = bool(fts_q)
    if use_fts:
        where.append("families_fts MATCH ?")
        params.append(fts_q)
    if args.get("category"):
        where.append("LOWER(f.category) LIKE ?")
        params.append(f"%{str(args['category']).strip().lower()}%")
    if args.get("domain"):
        where.append("(LOWER(f.domain_en) LIKE ? OR f.domain_zh LIKE ?)")
        d = str(args["domain"]).strip()
        params.extend([f"%{d.lower()}%", f"%{d.translate(SIMP_TO_TRAD)}%"])
    if args.get("host_type"):
        where.append("LOWER(f.host_type) LIKE ?")
        params.append(f"%{str(args['host_type']).strip().lower()}%")
    if args.get("tier"):
        where.append("f.tier = ?")
        params.append(str(args["tier"]).strip().lower())
    if args.get("distribution_mode"):
        where.append("f.distribution_mode = ?")
        params.append(str(args["distribution_mode"]).strip().lower())
    if args.get("region"):
        where.append("UPPER(COALESCE(f.region, 'GLOBAL')) = ?")
        params.append(str(args["region"]).strip().upper())
    if args.get("max_revit_version") is not None:
        where.append("(f.revit_version IS NOT NULL AND f.revit_version <= ?)")
        params.append(int(args["max_revit_version"]))
    if args.get("min_width_mm") is not None:
        where.append("(f.width_max_mm IS NOT NULL AND f.width_max_mm >= ?)")
        params.append(float(args["min_width_mm"]))
    if args.get("max_width_mm") is not None:
        where.append("(f.width_min_mm IS NOT NULL AND f.width_min_mm <= ?)")
        params.append(float(args["max_width_mm"]))
    if args.get("min_height_mm") is not None:
        where.append("(f.height_max_mm IS NOT NULL AND f.height_max_mm >= ?)")
        params.append(float(args["min_height_mm"]))
    if args.get("max_height_mm") is not None:
        where.append("(f.height_min_mm IS NOT NULL AND f.height_min_mm <= ?)")
        params.append(float(args["max_height_mm"]))

    from_c = "FROM families_fts JOIN families f ON f.id = families_fts.id" if use_fts else "FROM families f"
    where_c = ("WHERE " + " AND ".join(where)) if where else ""
    order_c = "ORDER BY bm25(families_fts), f.id" if use_fts else "ORDER BY f.category, f.id"
    total = conn.execute(f"SELECT COUNT(*) {from_c} {where_c}", params).fetchone()[0]
    rows = conn.execute(
        f"SELECT f.* {from_c} {where_c} {order_c} LIMIT ? OFFSET ?", [*params, limit, offset]
    ).fetchall()

    mode = "fts5_bm25" if use_fts else "structured"
    if use_fts and not rows and norm_q:
        seg_terms = _split_cjk(norm_q)
        has_or = bool(re.search(r"\s+OR\s+", norm_q))

        def _try_fb(terms: list[str], joiner: str, mname: str):
            if not terms:
                return None
            fb_where = where[1:]
            fb_params = params[1:]
            conds = ["(f.public_name LIKE ? OR f.display_name LIKE ? OR f.keywords_en LIKE ? OR f.keywords_zh LIKE ? OR f.sub_domain LIKE ?)" for _ in terms]
            fb_where.insert(0, "(" + f" {joiner} ".join(conds) + ")")
            like_p = []
            for t in terms:
                like_p.extend([f"%{t}%"] * 5)
            all_p = like_p + fb_params
            w_sql = "WHERE " + " AND ".join(fb_where)
            cnt = conn.execute(f"SELECT COUNT(*) FROM families f {w_sql}", all_p).fetchone()[0]
            if cnt == 0:
                return None
            rws = conn.execute(f"SELECT f.* FROM families f {w_sql} ORDER BY f.category, f.id LIMIT ? OFFSET ?", [*all_p, limit, offset]).fetchall()
            return cnt, rws, mname

        res_fb = _try_fb(seg_terms, "OR" if has_or else "AND", "cjk_compound_and")
        if not res_fb and not has_or and len(seg_terms) > 1:
            res_fb = _try_fb(seg_terms, "OR", "cjk_compound_or")
        if res_fb:
            total, rows, mode = res_fb

    return {
        "total_matches": total,
        "returned": len(rows),
        "limit": limit,
        "offset": offset,
        "search_mode": mode,
        "items": [
            {
                "id": r["id"],
                "public_name": r["public_name"],
                "display_name": r["display_name"],
                "category": r["category"],
                "domain": r["domain_en"],
                "host_type": r["host_type"],
                "revit_version": r["revit_version"],
                "type_count": r["type_count"],
                "file_size_kb": r["file_size_kb"],
                "dims_mm": _dims(r),
                "region": r["region"] if "region" in r.keys() else "GLOBAL",
                "standards": r["standards"] if "standards" in r.keys() else "ISO Metric",
                "tier": r["tier"] if "tier" in r.keys() else "pro",
                "thumbnail_url": r["thumb_rel_path"] if r["has_thumbnail"] else None,
            }
            for r in rows
        ],
    }


def _call_tool(conn: sqlite3.Connection, name: str, args: dict) -> dict:
    if name == "list_categories":
        return {
            "catalog": "Open BIM Family Catalog (Zero-Leak Sanitized)",
            "total_families": conn.execute("SELECT COUNT(*) FROM families").fetchone()[0],
            "categories": [dict(r) for r in conn.execute("SELECT category, COUNT(*) AS count FROM families GROUP BY category ORDER BY count DESC")],
            "domains": [dict(r) for r in conn.execute("SELECT domain_en, domain_zh, COUNT(*) AS count FROM families GROUP BY domain_en, domain_zh ORDER BY count DESC")],
            "host_types": [dict(r) for r in conn.execute("SELECT host_type, COUNT(*) AS count FROM families GROUP BY host_type ORDER BY count DESC")],
            "revit_versions": [dict(r) for r in conn.execute("SELECT COALESCE(CAST(revit_version AS TEXT),'unknown') AS revit_version, COUNT(*) AS count FROM families GROUP BY revit_version ORDER BY revit_version")],
            "preset_room_kits": [dict(r) for r in conn.execute("SELECT kit_id, name, name_zh FROM room_kits ORDER BY kit_id")],
        }
    if name == "search_families":
        return _search(conn, args)
    if name == "get_family_detail":
        fid = str(args.get("family_id", "")).strip().upper()
        fam = conn.execute("SELECT * FROM families WHERE id = ?", (fid,)).fetchone()
        if not fam:
            return {"error": "family_not_found", "family_id": fid}
        types = conn.execute("SELECT type_name, params_json FROM family_types WHERE family_id = ? ORDER BY id LIMIT 40", (fid,)).fetchall()
        return {
            "id": fam["id"],
            "public_name": fam["public_name"],
            "display_name": fam["display_name"],
            "category": fam["category"],
            "domain": {"en": fam["domain_en"], "zh": fam["domain_zh"], "sub_domain": fam["sub_domain"]},
            "revit_min_version": fam["revit_version"],
            "file_size_kb": fam["file_size_kb"],
            "dims_mm": _dims(fam),
            "placement_contract": {
                "host_type": fam["host_type"],
                "always_vertical": None if fam["always_vertical"] is None else bool(fam["always_vertical"]),
                "cuts_with_voids": None if fam["cuts_with_voids"] is None else bool(fam["cuts_with_voids"]),
                "work_plane_based": None if fam["work_plane_based"] is None else bool(fam["work_plane_based"]),
                "guidance": fam["placement_guidance"],
            },
            "editable_parameters": json.loads(fam["parameters_json"] or "[]"),
            "type_count": fam["type_count"],
            "types": [{"name": t["type_name"], "params": json.loads(t["params_json"] or "{}")} for t in types],
            "assets": {
                "thumbnail_url": fam["thumb_rel_path"] if fam["has_thumbnail"] else None,
                "rfa_object_key": fam["rfa_object_key"],
                "sha256_prefix": fam["sha256_prefix"],
            },
        }
    if name == "match_room_kit":
        cands = min(max(int(args.get("candidates_per_slot", 2)), 1), 5)
        max_ver = args.get("max_revit_version")
        if args.get("custom_items"):
            kit_meta = {"kit_id": "CUSTOM-BOM", "name": "Custom Batch BOM Match"}
            slots = args["custom_items"][:15]
        elif args.get("kit_id"):
            kr = conn.execute("SELECT * FROM room_kits WHERE kit_id = ?", (str(args["kit_id"]).strip().upper(),)).fetchone()
            if not kr:
                return {"error": "kit_not_found", "available_kits": [dict(r) for r in conn.execute("SELECT kit_id, name, name_zh FROM room_kits")]}
            kit_meta = {"kit_id": kr["kit_id"], "name": kr["name"], "name_zh": kr["name_zh"], "description": kr["description"]}
            slots = json.loads(kr["slots_json"])
        else:
            return {"available_kits": [dict(r) for r in conn.execute("SELECT kit_id, name, name_zh, description FROM room_kits ORDER BY kit_id")]}
        out_slots = []
        for sl in slots:
            sa = {"query": sl.get("query"), "category": sl.get("category_hint") or sl.get("category"), "max_revit_version": max_ver, "limit": cands}
            res = _search(conn, sa)
            if res["returned"] == 0 and sa.get("category"):
                sa["category"] = None
                res = _search(conn, sa)
            out_slots.append({"role": sl.get("role", "Item"), "qty": sl.get("qty", 1), "matches": res["items"]})
        return {"kit": kit_meta, "max_revit_version": max_ver, "slots": out_slots}
    if name == "get_revit_load_snippet":
        det = _call_tool(conn, "get_family_detail", {"family_id": args.get("family_id", "")})
        if "error" in det:
            return det
        chosen = args.get("type_name") or (det["types"][0]["name"] if det["types"] else "Standard")
        return {
            "family_id": det["id"],
            "type_name": chosen,
            "target": args.get("target", "ironpython"),
            "placement_contract": det["placement_contract"],
            "rfa_object_key": det["assets"]["rfa_object_key"],
        }
    raise ValueError(f"Unknown tool: {name}")


def main() -> None:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    for line in sys.stdin:
        s = line.strip()
        if not s:
            continue
        msg = json.loads(s)
        mid = msg.get("id")
        method = msg.get("method")
        params = msg.get("params") or {}
        if method in ("notifications/initialized", "notifications/cancelled"):
            continue
        try:
            if method == "initialize":
                res = {"protocolVersion": PROTOCOL_VERSION, "capabilities": {"tools": {"listChanged": False}}, "serverInfo": SERVER_INFO}
            elif method == "ping":
                res = {}
            elif method == "tools/list":
                res = {"tools": TOOLS}
            elif method == "tools/call":
                data = _call_tool(conn, params.get("name", ""), params.get("arguments") or {})
                res = {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}], "isError": bool(data.get("error"))}
            else:
                sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}) + "\n")
                sys.stdout.flush()
                continue
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": res}, ensure_ascii=False) + "\n")
            sys.stdout.flush()
        except Exception as ex:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "error": {"code": -32000, "message": str(ex)}}) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
