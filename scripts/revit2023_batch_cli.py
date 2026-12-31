# -*- coding: utf-8 -*-
"""
Hands-Free Revit 2023 Universal Edition CLI Batch Builder (for `pyrevit run --revit=2023`).

Builds ALL 2,589 copyright-clean .rfa families in Autodesk Revit 2023 so EVERY single family
is natively compatible across Revit 2023, 2024, 2025, 2026, and 2027!
  1. 300 MIT Code-as-Families  -> code_as_families/generated_rfa_r2023/
  2. 219 Poly Haven CC0        -> external_sources/polyhaven_cc0/generated_rfa_r2023/
  3. 2,070 SH3D/KayKit/Kenney  -> external_sources/open_3d_packs/generated_rfa_r2023/

Zero-popup guarantees:
  - Lighting Fixtures use Metric Generic Model.rft + OST_LightingFixtures category (no enclosed light source!)
  - uiapp.DialogBoxShowing auto-confirms any unexpected non-fatal Revit dialog
  - Every file saved Compact=True via neutral C:\\pub\\ (0 leaks!)
  - Resumable: skips already-built .rfa (>50 KB) and writes live checkpoints every 5 items
  - Stop anytime by creating audit/STOP_REVIT2023_BUILDER
"""
import io
import json
import os
import sys
import time
import System

try:

    PROJECT_ROOT = os.environ.get("BIM_PROJECT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

except NameError:

    PROJECT_ROOT = os.environ.get("BIM_PROJECT_ROOT") or os.getcwd()
SCRIPTS_DIR = os.path.join(PROJECT_ROOT, "scripts")
CAF_DIR = os.path.join(PROJECT_ROOT, "code_as_families")
PH_DIR = os.path.join(PROJECT_ROOT, "external_sources", "polyhaven_cc0")
O3D_DIR = os.path.join(PROJECT_ROOT, "external_sources", "open_3d_packs")
O3D_OBJ_DIR = os.path.join(O3D_DIR, "converted_obj")

for d in (SCRIPTS_DIR, CAF_DIR, PH_DIR):
    if d not in sys.path:
        sys.path.insert(0, d)

import revit_generate_families as gen_mit
import revit_import_cc0_to_rfa as gen_ph
import revit_idling_builder as rib

PROGRESS_PATH = os.path.join(PROJECT_ROOT, "audit", "revit2023_progress.json")
STOP_FLAG_PATH = os.path.join(PROJECT_ROOT, "audit", "STOP_REVIT2023_BUILDER")


def _count_rfas(d):
    return len([f for f in os.listdir(d) if f.endswith(".rfa")]) if os.path.isdir(d) else 0


def _write_progress(status, ver, t0, mit_dir, ph_dir, o3d_dir, counts, errors, last_id=""):
    mit_on = _count_rfas(mit_dir)
    ph_on = _count_rfas(ph_dir)
    o3d_on = _count_rfas(o3d_dir)
    payload = {
        "status": status,
        "revit_version": ver,
        "compatible_range": "Revit " + ver + " - 2027+",
        "elapsed_sec": round(time.time() - t0, 1),
        "total_r2023_rfas_on_disk": mit_on + ph_on + o3d_on,
        "mit_on_disk": mit_on,
        "mit_target": counts["mit_total"],
        "ph_on_disk": ph_on,
        "ph_target": counts["ph_total"],
        "o3d_on_disk": o3d_on,
        "o3d_target": counts["o3d_total"],
        "done_this_run": counts["done"],
        "last_id": last_id,
        "error_count": len(errors),
        "recent_errors": errors[-10:],
    }
    try:
        with io.open(PROGRESS_PATH, "w", encoding="utf-8") as fh:
            fh.write(unicode(json.dumps(payload, ensure_ascii=False, indent=2)))
    except Exception:
        pass


def main():
    try:
        from pyrevit import HOST_APP
        uiapp = HOST_APP.uiapp
        app = HOST_APP.app
    except Exception:
        uiapp = __revit__
        app = uiapp.Application

    ver = str(app.VersionNumber)
    suffix = "_r" + ver
    mit_out = os.path.join(CAF_DIR, "generated_rfa" + suffix)
    ph_out = os.path.join(PH_DIR, "generated_rfa" + suffix)
    o3d_out = os.path.join(O3D_DIR, "generated_rfa" + suffix)

    gen_mit.OUT_DIR = mit_out
    gen_ph.OUT_DIR = ph_out
    for d in (mit_out, ph_out, o3d_out):
        if not os.path.isdir(d):
            os.makedirs(d)

    from Autodesk.Revit.UI.Events import DialogBoxShowingEventArgs

    def _auto_ok(sender, args):
        try:
            args.OverrideResult(1)
        except Exception:
            pass

    dlg_handler = System.EventHandler[DialogBoxShowingEventArgs](_auto_ok)
    uiapp.DialogBoxShowing += dlg_handler

    t0 = time.time()
    errors = []
    counts = {"mit_total": 0, "ph_total": 0, "o3d_total": 0, "done": 0}

    try:
        # 1. Load queues
        with io.open(gen_mit.SPEC_PATH, "r", encoding="utf-8") as fh:
            mit_specs = json.load(fh).get("families", [])
        counts["mit_total"] = len(mit_specs)

        with io.open(gen_ph.MANIFEST_PATH, "r", encoding="utf-8") as fh:
            ph_models = json.load(fh).get("models", [])
        ph_models = [m for m in ph_models if os.path.exists(os.path.join(gen_ph.OBJ_DIR, m["id"] + ".obj"))]
        counts["ph_total"] = len(ph_models)

        o3d_items = []
        tsv_path = os.path.join(PROJECT_ROOT, "audit", "o3d_revit_queue.tsv")
        if os.path.exists(tsv_path):
            with io.open(tsv_path, "r", encoding="utf-8") as fh:
                for line in fh:
                    parts = line.rstrip("\r\n").split("\t")
                    if len(parts) < 4:
                        continue
                    cid, cat, lic, attr = parts[0], parts[1], parts[2], parts[3]
                    if os.path.exists(os.path.join(O3D_OBJ_DIR, cid + ".obj")):
                        o3d_items.append({"id": cid, "category": cat, "license": lic, "attribution": attr})
        counts["o3d_total"] = len(o3d_items)

        dims_map = {}
        if os.path.exists(gen_ph.DIMS_PATH):
            try:
                with io.open(gen_ph.DIMS_PATH, "r", encoding="utf-8") as fh:
                    dims_map = json.load(fh)
            except Exception:
                dims_map = {}

        _write_progress("RUNNING", ver, t0, mit_out, ph_out, o3d_out, counts, errors, "INIT")

        # Phase 1: 300 MIT Parametric Code-as-Families
        for sp in mit_specs:
            if os.path.exists(STOP_FLAG_PATH):
                _write_progress("PAUSED", ver, t0, mit_out, ph_out, o3d_out, counts, errors, sp["id"])
                return
            cid = sp["id"]
            fp = os.path.join(mit_out, cid + ".rfa")
            if os.path.exists(fp) and os.path.getsize(fp) > 50000:
                continue
            res = gen_mit.generate_one(app, sp)
            if res.get("status") == "ok":
                counts["done"] += 1
            else:
                errors.append(res)
            if (counts["done"] + len(errors)) % 5 == 0:
                _write_progress("RUNNING", ver, t0, mit_out, ph_out, o3d_out, counts, errors, cid)

        # Phase 2: 219 Poly Haven CC0
        for m in ph_models:
            if os.path.exists(STOP_FLAG_PATH):
                _write_progress("PAUSED", ver, t0, mit_out, ph_out, o3d_out, counts, errors, m["id"])
                return
            cid = m["id"]
            fp = os.path.join(ph_out, cid + ".rfa")
            if os.path.exists(fp) and os.path.getsize(fp) > 50000:
                continue
            cat_name = m.get("category", "Furniture")
            obj_p = os.path.join(gen_ph.OBJ_DIR, cid + ".obj")
            rft = gen_ph.CAT_TO_RFT.get(cat_name, "Metric Furniture.rft")
            res = gen_ph.convert_obj_to_rfa(app, cid, obj_p, rft, category_name=cat_name)
            if res.get("status") == "ok":
                counts["done"] += 1
                dims_map[cid] = res["dims_mm"]
            else:
                errors.append(res)
            if (counts["done"] + len(errors)) % 5 == 0:
                try:
                    with io.open(gen_ph.DIMS_PATH, "w", encoding="utf-8") as fh:
                        fh.write(unicode(json.dumps(dims_map, ensure_ascii=False, indent=2)))
                except Exception:
                    pass
                _write_progress("RUNNING", ver, t0, mit_out, ph_out, o3d_out, counts, errors, cid)

        # Save final dims_map
        try:
            with io.open(gen_ph.DIMS_PATH, "w", encoding="utf-8") as fh:
                fh.write(unicode(json.dumps(dims_map, ensure_ascii=False, indent=2)))
        except Exception:
            pass

        # Phase 3: 2,070 SH3D / KayKit / Kenney CC0 & CC-BY
        for it in o3d_items:
            if os.path.exists(STOP_FLAG_PATH):
                _write_progress("PAUSED", ver, t0, mit_out, ph_out, o3d_out, counts, errors, it["id"])
                return
            cid = it["id"]
            fp = os.path.join(o3d_out, cid + ".rfa")
            if os.path.exists(fp) and os.path.getsize(fp) > 50000:
                continue
            obj_p = os.path.join(O3D_OBJ_DIR, cid + ".obj")
            res = rib._convert_o3d_obj_to_rfa(app, it, obj_p, o3d_out)
            if res.get("status") == "ok":
                counts["done"] += 1
            else:
                errors.append(res)
            if (counts["done"] + len(errors)) % 10 == 0:
                _write_progress("RUNNING", ver, t0, mit_out, ph_out, o3d_out, counts, errors, cid)

        _write_progress("COMPLETED", ver, t0, mit_out, ph_out, o3d_out, counts, errors, "ALL_DONE")
    except Exception as ex:
        errors.append({"id": "MAIN_FATAL", "error": str(ex)[:300]})
        _write_progress("ERROR", ver, t0, mit_out, ph_out, o3d_out, counts, errors, "FATAL")
    finally:
        try:
            uiapp.DialogBoxShowing -= dlg_handler
        except Exception:
            pass


if __name__ == "__main__":
    main()
