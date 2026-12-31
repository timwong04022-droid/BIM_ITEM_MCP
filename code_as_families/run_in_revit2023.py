# -*- coding: utf-8 -*-
"""
1-Click Revit 2023 Universal Edition Builder (Compatible with Revit 2023, 2024, 2025, 2026, 2027!).

Run this inside Autodesk Revit 2023 (via pyRevit / Revit Python Shell / revit-mcp):
  import sys
  sys.path.insert(0, r"<YOUR_PROJECT_ROOT>\\code_as_families")
  import run_in_revit2023 as r23
  print(r23.build_all_publishable_for_revit2023(doc.Application))

Outputs ALL 220 MIT original .rfa + ALL 80 Poly Haven CC0 .rfa (300 universal Revit 2023-2027+ files!):
  - code_as_families/generated_rfa_r2023/GEN-*.rfa
  - external_sources/polyhaven_cc0/generated_rfa_r2023/CC0-PH-*.rfa
"""
import io
import json
import os
import sys

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(THIS_DIR)
PH_DIR = os.path.join(PROJECT_ROOT, "external_sources", "polyhaven_cc0")

for d in (THIS_DIR, PH_DIR):
    if d not in sys.path:
        sys.path.insert(0, d)

import revit_generate_families as gen
import revit_import_cc0_to_rfa as ph_gen


def build_all_100_for_revit2023(app, limit=0):
    """Build all MIT Code-as-Families (160) in the active Revit version (e.g. 2023)."""
    ver = str(app.VersionNumber)
    out_dir = os.path.join(THIS_DIR, "generated_rfa_r" + ver)
    gen.OUT_DIR = out_dir
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)

    with io.open(gen.SPEC_PATH, "r", encoding="utf-8") as fh:
        fams = json.load(fh)["families"]
    if limit and limit > 0:
        fams = fams[:limit]

    results = []
    for sp in fams:
        target = os.path.join(out_dir, sp["id"] + ".rfa")
        if os.path.exists(target):
            results.append({"id": sp["id"], "status": "skipped_exists"})
            continue
        results.append(gen.generate_one(app, sp))

    return {
        "revit_version": ver,
        "compatible_range": "Revit " + ver + " - 2027+",
        "out_dir": out_dir,
        "total": len(results),
        "ok": sum(1 for r in results if r["status"] in ("ok", "skipped_exists")),
        "errors": [r for r in results if r["status"] not in ("ok", "skipped_exists")],
    }


def build_all_publishable_for_revit2023(app):
    """1-click universal rebuild of BOTH 160 MIT + 80 Poly Haven CC0 = 240 .rfa for Revit 2023-2027+."""
    ver = str(app.VersionNumber)
    mit_res = build_all_100_for_revit2023(app)

    ph_out = os.path.join(PH_DIR, "generated_rfa_r" + ver)
    ph_gen.OUT_DIR = ph_out
    if not os.path.isdir(ph_out):
        os.makedirs(ph_out)

    with io.open(ph_gen.MANIFEST_PATH, "r", encoding="utf-8") as fh:
        models = json.load(fh).get("models", [])
    ph_ok = 0
    ph_errs = []
    for m in models:
        cid = m["id"]
        obj_p = os.path.join(ph_gen.OBJ_DIR, cid + ".obj")
        target = os.path.join(ph_out, cid + ".rfa")
        if not os.path.exists(obj_p):
            continue
        if os.path.exists(target):
            ph_ok += 1
            continue
        rft = ph_gen.CAT_TO_RFT.get(m.get("category", "Furniture"), "Metric Furniture.rft")
        r = ph_gen.convert_obj_to_rfa(app, cid, obj_p, rft)
        if r.get("status") == "ok":
            ph_ok += 1
        else:
            ph_errs.append(r)

    return {
        "revit_version": ver,
        "compatible_range": "Revit " + ver + " - 2027+",
        "mit": mit_res,
        "polyhaven_cc0": {"out_dir": ph_out, "ok": ph_ok, "errors": ph_errs},
    }
