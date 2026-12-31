# -*- coding: utf-8 -*-
"""
Hands-Free Revit 2025 Idling Universal Builder Queue (IronPython 2.7 for Revit API).

Builds ALL 4 copyright-clean pools in priority order without hitting 60s MCP timeouts:
  1. Pending MIT Code-as-Families (GEN-*, up to 300)
  2. Pending Poly Haven CC0 (CC0-PH-*, up to 220)
  3. Pending Sweet Home 3D CC0/CC-BY & Kenney/KayKit Interior (open_3d_bim_manifest.json)
  4. Pending Kenney 13 Arch/Urban/Industrial/Nature/Car CC0 (kenney_arch_cc0_manifest.json)

Every .rfa is saved via neutral C:\\pub\\ (Compact=True, 0 leaks!), stamped with exact
AI_License & AI_Source creator attribution, and auto-checkpointed to disk so restarts
seamlessly resume from the next pending item.
"""
import io
import json
import os
import shutil
import sys
import time
import System
from System.Collections.Generic import List as NetList
from Autodesk.Revit import DB

try:

    PROJECT_ROOT = os.environ.get("BIM_PROJECT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

except NameError:

    PROJECT_ROOT = os.environ.get("BIM_PROJECT_ROOT") or os.getcwd()
CAF_DIR = os.path.join(PROJECT_ROOT, "code_as_families")
PH_DIR = os.path.join(PROJECT_ROOT, "external_sources", "polyhaven_cc0")
O3D_DIR = os.path.join(PROJECT_ROOT, "external_sources", "open_3d_packs")
O3D_OBJ_DIR = os.path.join(O3D_DIR, "converted_obj")
O3D_RFA_DIR = os.path.join(O3D_DIR, "generated_rfa")
PROGRESS_PATH = os.path.join(PROJECT_ROOT, "audit", "revit_builder_progress.json")
STOP_FLAG_PATH = os.path.join(PROJECT_ROOT, "audit", "STOP_REVIT_BUILDER")

for d in (CAF_DIR, PH_DIR):
    if d not in sys.path:
        sys.path.insert(0, d)

import revit_generate_families as gen_mit
import revit_import_cc0_to_rfa as gen_ph

_STATE = {
    "running": False,
    "handler": None,
    "dlg_handler": None,
    "uiapp": None,
    "mit_queue": [],
    "ph_queue": [],
    "o3d_queue": [],
    "dims_map": {},
    "mit_done": 0,
    "ph_done": 0,
    "o3d_done": 0,
    "errors": [],
    "started_at": 0.0,
}

# Category -> clean English Metric .rft template (avoid wall-hosted Door/Window .rft and enclosed light source popup!)
O3D_CAT_TO_RFT = {
    "Furniture": "Metric Furniture.rft",
    "Lighting Fixtures": "Metric Generic Model.rft",
    "Planting": "Metric Planting.rft",
    "Plumbing Fixtures": "Metric Plumbing Fixture.rft",
    "Casework": "Metric Casework.rft",
    "Electrical Equipment": "Metric Electrical Equipment.rft",
    "Mechanical Equipment": "Metric Mechanical Equipment.rft",
    "Parking": "Metric Parking.rft",
    "Site": "Metric Site.rft",
    "Entourage": "Metric Entourage.rft",
}

O3D_CAT_TO_BIC = {
    "Lighting Fixtures": DB.BuiltInCategory.OST_LightingFixtures,
    "Specialty Equipment": DB.BuiltInCategory.OST_SpecialityEquipment,
    "Doors": DB.BuiltInCategory.OST_Doors,
    "Windows": DB.BuiltInCategory.OST_Windows,
}


def _on_dialog_showing(sender, args):
    """Auto-confirm non-fatal Revit warning popups (e.g. Light Source inside solid) during hands-free batch."""
    try:
        if _STATE.get("running"):
            args.OverrideResult(1)  # OK / Yes
    except Exception:
        pass


def _convert_o3d_obj_to_rfa(app, item, obj_path, out_dir):
    """Convert any normalized meter-scale open 3D .obj into a clean native Revit .rfa with exact license/attribution."""
    fid = item["id"]
    ver = str(app.VersionNumber)
    prog_data = os.environ.get("PROGRAMDATA", "")
    base_tpl = os.path.join(prog_data, "Autodesk", "RVT " + ver, "Family Templates", "English")
    rft_name = O3D_CAT_TO_RFT.get(item.get("category", "Furniture"), "Metric Generic Model.rft")
    rft_path = os.path.join(base_tpl, rft_name)
    if not os.path.exists(rft_path):
        rft_path = os.path.join(base_tpl, "Metric Generic Model.rft")

    verts_ft, tris, dims_m = gen_ph._parse_obj(obj_path, max_tris=3600)
    if not tris:
        return {"id": fid, "status": "error", "error": "Empty OBJ mesh"}

    neutral_dir = gen_ph.NEUTRAL_SAVE_DIR
    if not os.path.isdir(neutral_dir):
        os.makedirs(neutral_dir)
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)

    neutral_path = os.path.join(neutral_dir, fid + ".rfa")
    final_path = os.path.join(out_dir, fid + ".rfa")

    fdoc = app.NewFamilyDocument(rft_path)
    try:
        tx = DB.Transaction(fdoc, "Import " + fid)
        fho = tx.GetFailureHandlingOptions()
        fho.SetFailuresPreprocessor(gen_ph._SwallowWarnings())
        tx.SetFailureHandlingOptions(fho)
        tx.Start()

        cat_name = item.get("category", "Furniture")
        if cat_name in O3D_CAT_TO_BIC:
            try:
                fdoc.OwnerFamily.FamilyCategory = fdoc.Settings.Categories.get_Item(O3D_CAT_TO_BIC[cat_name])
            except Exception:
                pass
        try:
            p_ls = fdoc.OwnerFamily.get_Parameter(DB.BuiltInParameter.FAMILY_ENABLE_LIGHT_SOURCE)
            if p_ls is not None and not p_ls.IsReadOnly:
                p_ls.Set(0)
        except Exception:
            pass

        builder = DB.TessellatedShapeBuilder()
        builder.OpenConnectedFaceSet(False)
        for a, b, c in tris:
            if a == b or b == c or a == c:
                continue
            p0, p1, p2 = verts_ft[a], verts_ft[b], verts_ft[c]
            if p0.DistanceTo(p1) < 1e-4 or p1.DistanceTo(p2) < 1e-4 or p2.DistanceTo(p0) < 1e-4:
                continue
            pts_net = NetList[DB.XYZ]()
            pts_net.Add(p0)
            pts_net.Add(p1)
            pts_net.Add(p2)
            face = DB.TessellatedFace(pts_net, DB.ElementId.InvalidElementId)
            if builder.DoesFaceHaveEnoughLoopsAndVertices(face):
                builder.AddFace(face)
        builder.CloseConnectedFaceSet()
        builder.Target = DB.TessellatedShapeBuilderTarget.Mesh
        builder.Fallback = DB.TessellatedShapeBuilderFallback.Salvage
        builder.Build()
        res = builder.GetBuildResult()

        ds = DB.DirectShape.CreateElement(fdoc, fdoc.OwnerFamily.FamilyCategory.Id)
        ds.SetShape(res.GetGeometricalObjects())

        fm = fdoc.FamilyManager
        try:
            p_lic = gen_ph._add_text_param(fm, "AI_License")
            p_src = gen_ph._add_text_param(fm, "AI_Source")
            p_ori = gen_ph._add_text_param(fm, "AI_Origin_Facing")
            ft = fm.NewType("Standard")
            fm.CurrentType = ft
            fm.Set(p_lic, str(item.get("license", "CC0-1.0")))
            fm.Set(p_src, unicode(item.get("attribution", "Open 3D BIM Asset"))[:200])
            fm.Set(p_ori, "Bottom-Center, Facing +Y")
        except Exception:
            pass

        tx.Commit()
        so = DB.SaveAsOptions()
        so.OverwriteExistingFile = True
        so.Compact = True
        so.MaximumBackups = 1
        fdoc.SaveAs(neutral_path, so)
    except Exception as ex:
        return {"id": fid, "status": "error", "error": str(ex)[:200]}
    finally:
        try:
            fdoc.Close(False)
        except Exception:
            pass

    if os.path.exists(final_path):
        os.remove(final_path)
    shutil.move(neutral_path, final_path)
    return {"id": fid, "status": "ok", "kb": round(os.path.getsize(final_path) / 1024.0, 1)}


def _count_rfas(d):
    return len([f for f in os.listdir(d) if f.endswith(".rfa")]) if os.path.isdir(d) else 0


def _write_progress(status_label):
    mit_on = _count_rfas(gen_mit.OUT_DIR)
    ph_on = _count_rfas(gen_ph.OUT_DIR)
    o3d_on = _count_rfas(O3D_RFA_DIR)
    payload = {
        "status": status_label,
        "elapsed_sec": round(time.time() - _STATE["started_at"], 1),
        "total_publishable_rfas_on_disk": mit_on + ph_on + o3d_on,
        "mit_on_disk": mit_on,
        "mit_remaining": len(_STATE["mit_queue"]),
        "ph_on_disk": ph_on,
        "ph_remaining": len(_STATE["ph_queue"]),
        "o3d_on_disk": o3d_on,
        "o3d_remaining": len(_STATE["o3d_queue"]),
        "done_this_job": _STATE["mit_done"] + _STATE["ph_done"] + _STATE["o3d_done"],
        "error_count": len(_STATE["errors"]),
        "recent_errors": _STATE["errors"][-8:],
    }
    try:
        with io.open(PROGRESS_PATH, "w", encoding="utf-8") as fh:
            fh.write(unicode(json.dumps(payload, ensure_ascii=False, indent=2)))
    except Exception:
        pass


def _save_dims():
    try:
        with io.open(gen_ph.DIMS_PATH, "w", encoding="utf-8") as fh:
            fh.write(unicode(json.dumps(_STATE["dims_map"], ensure_ascii=False, indent=2)))
    except Exception:
        pass


def _on_idling(sender, args):
    if not _STATE["running"]:
        return
    if os.path.exists(STOP_FLAG_PATH):
        stop_queue()
        return
    try:
        app = sender.Application
        for _ in range(2):
            if _STATE["mit_queue"]:
                sp = _STATE["mit_queue"].pop(0)
                res = gen_mit.generate_one(app, sp)
                if res.get("status") == "ok":
                    _STATE["mit_done"] += 1
                else:
                    _STATE["errors"].append(res)
            elif _STATE["ph_queue"]:
                m = _STATE["ph_queue"].pop(0)
                cid = m["id"]
                cat_name = m.get("category", "Furniture")
                obj_p = os.path.join(gen_ph.OBJ_DIR, cid + ".obj")
                rft = gen_ph.CAT_TO_RFT.get(cat_name, "Metric Furniture.rft")
                res = gen_ph.convert_obj_to_rfa(app, cid, obj_p, rft, category_name=cat_name)
                if res.get("status") == "ok":
                    _STATE["ph_done"] += 1
                    _STATE["dims_map"][cid] = res["dims_mm"]
                    if _STATE["ph_done"] % 5 == 0:
                        _save_dims()
                else:
                    _STATE["errors"].append(res)
            elif _STATE["o3d_queue"]:
                it = _STATE["o3d_queue"].pop(0)
                cid = it["id"]
                obj_p = os.path.join(O3D_OBJ_DIR, cid + ".obj")
                res = _convert_o3d_obj_to_rfa(app, it, obj_p, O3D_RFA_DIR)
                if res.get("status") == "ok":
                    _STATE["o3d_done"] += 1
                else:
                    _STATE["errors"].append(res)
            else:
                break

        if not _STATE["mit_queue"] and not _STATE["ph_queue"] and not _STATE["o3d_queue"]:
            _STATE["running"] = False
            try:
                _STATE["uiapp"].Idling -= _STATE["handler"]
            except Exception:
                pass
            try:
                if _STATE.get("dlg_handler") is not None:
                    _STATE["uiapp"].DialogBoxShowing -= _STATE["dlg_handler"]
            except Exception:
                pass
            _save_dims()
            _write_progress("COMPLETED")
        else:
            _write_progress("RUNNING")
            try:
                args.SetRaiseWithoutDelay()
            except Exception:
                pass
    except Exception as ex:
        _STATE["errors"].append({"id": "IDLING_LOOP", "error": str(ex)[:200]})
        _write_progress("ERROR_CONTINUE")


def stop_queue():
    """Cleanly stop any active Idling & DialogBoxShowing hooks so user has full undisturbed Revit control."""
    _STATE["running"] = False
    if _STATE.get("uiapp") is not None:
        if _STATE.get("handler") is not None:
            try:
                _STATE["uiapp"].Idling -= _STATE["handler"]
            except Exception:
                pass
        if _STATE.get("dlg_handler") is not None:
            try:
                _STATE["uiapp"].DialogBoxShowing -= _STATE["dlg_handler"]
            except Exception:
                pass
    _STATE["handler"] = None
    _STATE["dlg_handler"] = None
    _save_dims()
    _write_progress("PAUSED")
    return {"status": "PAUSED"}


def start_queue(uiapp, include_o3d=True, out_suffix=""):
    reload(gen_mit)
    reload(gen_ph)

    stop_queue()
    if os.path.exists(STOP_FLAG_PATH):
        try:
            os.remove(STOP_FLAG_PATH)
        except Exception:
            pass

    if out_suffix:
        gen_mit.OUT_DIR = os.path.join(CAF_DIR, "generated_rfa" + out_suffix)
        gen_ph.OUT_DIR = os.path.join(PH_DIR, "generated_rfa" + out_suffix)
        global O3D_RFA_DIR
        O3D_RFA_DIR = os.path.join(O3D_DIR, "generated_rfa" + out_suffix)
        for d in (gen_mit.OUT_DIR, gen_ph.OUT_DIR, O3D_RFA_DIR):
            if not os.path.isdir(d):
                os.makedirs(d)

    # 1. Pending MIT
    with io.open(gen_mit.SPEC_PATH, "r", encoding="utf-8") as fh:
        mit_specs = json.load(fh).get("families", [])
    mit_q = [sp for sp in mit_specs if not (os.path.exists(os.path.join(gen_mit.OUT_DIR, sp["id"] + ".rfa")) and os.path.getsize(os.path.join(gen_mit.OUT_DIR, sp["id"] + ".rfa")) > 50000)]

    # 2. Pending Poly Haven CC0
    dims_map = {}
    if os.path.exists(gen_ph.DIMS_PATH):
        try:
            with io.open(gen_ph.DIMS_PATH, "r", encoding="utf-8") as fh:
                dims_map = json.load(fh)
        except Exception:
            dims_map = {}
    with io.open(gen_ph.MANIFEST_PATH, "r", encoding="utf-8") as fh:
        ph_models = json.load(fh).get("models", [])
    ph_q = []
    for m in ph_models:
        cid = m["id"]
        obj_p = os.path.join(gen_ph.OBJ_DIR, cid + ".obj")
        rfa_p = os.path.join(gen_ph.OUT_DIR, cid + ".rfa")
        if os.path.exists(obj_p) and not (os.path.exists(rfa_p) and os.path.getsize(rfa_p) > 50000):
            ph_q.append(m)

    # 3. Pending Open 3D Packs (fast TSV queue so IronPython 2.7 loads 2,000+ rows in <0.05s!)
    o3d_q = []
    if include_o3d:
        tsv_path = os.path.join(PROJECT_ROOT, "audit", "o3d_revit_queue.tsv")
        if os.path.exists(tsv_path):
            with io.open(tsv_path, "r", encoding="utf-8") as fh:
                for line in fh:
                    parts = line.rstrip("\r\n").split("\t")
                    if len(parts) < 4:
                        continue
                    cid, cat, lic, attr = parts[0], parts[1], parts[2], parts[3]
                    obj_p = os.path.join(O3D_OBJ_DIR, cid + ".obj")
                    rfa_p = os.path.join(O3D_RFA_DIR, cid + ".rfa")
                    if os.path.exists(obj_p) and not (os.path.exists(rfa_p) and os.path.getsize(rfa_p) > 50000):
                        o3d_q.append({"id": cid, "category": cat, "license": lic, "attribution": attr})

    _STATE["mit_queue"] = mit_q
    _STATE["ph_queue"] = ph_q
    _STATE["o3d_queue"] = o3d_q
    _STATE["dims_map"] = dims_map
    _STATE["mit_done"] = 0
    _STATE["ph_done"] = 0
    _STATE["o3d_done"] = 0
    _STATE["errors"] = []
    _STATE["started_at"] = time.time()
    _STATE["uiapp"] = uiapp

    if not mit_q and not ph_q and not o3d_q:
        _STATE["running"] = False
        _write_progress("COMPLETED")
        return {"status": "ALREADY_COMPLETE", "mit_queued": 0, "ph_queued": 0, "o3d_queued": 0}

    from Autodesk.Revit.UI.Events import IdlingEventArgs, DialogBoxShowingEventArgs
    handler = System.EventHandler[IdlingEventArgs](_on_idling)
    dlg_handler = System.EventHandler[DialogBoxShowingEventArgs](_on_dialog_showing)
    _STATE["handler"] = handler
    _STATE["dlg_handler"] = dlg_handler
    _STATE["running"] = True
    uiapp.DialogBoxShowing += dlg_handler
    uiapp.Idling += handler
    _write_progress("QUEUED")
    return {"status": "QUEUED", "mit_queued": len(mit_q), "ph_queued": len(ph_q), "o3d_queued": len(o3d_q)}
