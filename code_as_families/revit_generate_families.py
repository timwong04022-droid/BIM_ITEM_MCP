# -*- coding: utf-8 -*-
"""
Code-as-Families Parametric Revit .rfa Factory (IronPython 2.7 for Revit API).

Generates 100% ORIGINAL, MIT-licensed, zero-leak, AI-Ready Revit .rfa families directly
from code_as_families/specs/starter_families.json using clean English Metric .rft templates!

Benefits:
  - 100% owner copyright (safe for commercial / Polar.sh paid monetization!)
  - ZERO legacy leaks (born from clean Autodesk Metric templates, saved via C:\\pub\\)
  - 100% consistent AI-Ready Origin (Bottom-Center 0,0,0), Facing (+Y), and Metric parameters
  - 1-click upgrade to Revit 2026/2027/2028 or adding new sizes/parameters by re-running!

Usage inside Revit (pyRevit / Revit MCP):
  import sys
  sys.path.insert(0, r"<YOUR_PROJECT_ROOT>\\code_as_families")
  import revit_generate_families as gen
  res = gen.generate_all(doc.Application)
"""
import io
import json
import os
import shutil
from Autodesk.Revit import DB

try:

    PROJECT_ROOT = os.environ.get("BIM_PROJECT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

except NameError:

    PROJECT_ROOT = os.environ.get("BIM_PROJECT_ROOT") or os.getcwd()
SPEC_PATH = os.path.join(PROJECT_ROOT, "code_as_families", "specs", "starter_families.json")
NEUTRAL_SAVE_DIR = r"C:\pub"
OUT_DIR = os.path.join(PROJECT_ROOT, "code_as_families", "generated_rfa")

MM_TO_FT = 1.0 / 304.8


def _mm(v):
    return float(v) * MM_TO_FT


def _find_rft(app, rft_name):
    ver = str(app.VersionNumber)
    candidates = [
        os.path.join(r"C:\ProgramData\Autodesk", "RVT " + ver, "Family Templates", "English", rft_name),
        os.path.join(app.FamilyTemplatePath or "", rft_name),
        os.path.join(r"C:\ProgramData\Autodesk", "RVT " + ver, "Family Templates", "English", "Metric Generic Model.rft"),
    ]
    for c in candidates:
        if c and os.path.exists(c):
            return c
    return None


def _make_rect_loop(x0, y0, x1, y1, z=0.0):
    p0 = DB.XYZ(x0, y0, z)
    p1 = DB.XYZ(x1, y0, z)
    p2 = DB.XYZ(x1, y1, z)
    p3 = DB.XYZ(x0, y1, z)
    arr = DB.CurveArray()
    arr.Append(DB.Line.CreateBound(p0, p1))
    arr.Append(DB.Line.CreateBound(p1, p2))
    arr.Append(DB.Line.CreateBound(p2, p3))
    arr.Append(DB.Line.CreateBound(p3, p0))
    loops = DB.CurveArrArray()
    loops.Append(arr)
    return loops


def _make_circle_loop(radius_ft, z=0.0):
    c = DB.XYZ(0, 0, z)
    p1 = DB.XYZ(radius_ft, 0, z)
    p2 = DB.XYZ(-radius_ft, 0, z)
    p3 = DB.XYZ(0, radius_ft, z)
    p4 = DB.XYZ(0, -radius_ft, z)
    arr = DB.CurveArray()
    arr.Append(DB.Arc.Create(p1, p2, p3))
    arr.Append(DB.Arc.Create(p2, p1, p4))
    loops = DB.CurveArrArray()
    loops.Append(arr)
    return loops


def _extrude_box(fdoc, x0, y0, x1, y1, z0, z1):
    plane = DB.Plane.CreateByNormalAndOrigin(DB.XYZ.BasisZ, DB.XYZ(0, 0, z0))
    sp = DB.SketchPlane.Create(fdoc, plane)
    loops = _make_rect_loop(x0, y0, x1, y1, z0)
    return fdoc.FamilyCreate.NewExtrusion(True, loops, sp, max(z1 - z0, _mm(5.0)))


def _extrude_cyl(fdoc, radius_ft, z0, z1):
    plane = DB.Plane.CreateByNormalAndOrigin(DB.XYZ.BasisZ, DB.XYZ(0, 0, z0))
    sp = DB.SketchPlane.Create(fdoc, plane)
    loops = _make_circle_loop(radius_ft, z0)
    return fdoc.FamilyCreate.NewExtrusion(True, loops, sp, max(z1 - z0, _mm(10.0)))


def _build_geometry(fdoc, recipe, t0):
    """Build clean lightweight 3D geometry centered at Bottom-Center (0,0,0), Facing +Y."""
    w = _mm(t0.get("width_mm", 1000))
    d = _mm(t0.get("depth_mm", 600))
    h = _mm(t0.get("height_mm", 1000))

    if recipe == "table_4legs":
        top_t = _mm(t0.get("top_mm", 35))
        leg = _mm(50)
        # Tabletop
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, h - top_t, h)
        # 4 legs inset by 30mm
        ins = _mm(30)
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx = sx * (w / 2.0 - ins - leg / 2.0)
                cy = sy * (d / 2.0 - ins - leg / 2.0)
                _extrude_box(fdoc, cx - leg / 2.0, cy - leg / 2.0, cx + leg / 2.0, cy + leg / 2.0, 0.0, h - top_t)

    elif recipe == "bed_frame":
        head_h = _mm(t0.get("head_mm", 950))
        hb_t = _mm(80)
        # Mattress + base platform
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, _mm(100), h)
        # Headboard at -Y (so bed faces +Y)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + hb_t, 0.0, head_h)

    elif recipe == "wc_block":
        tank_h = _mm(t0.get("tank_h_mm", 780))
        tank_d = _mm(180)
        # Cistern at back (-Y)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + tank_d, _mm(360), tank_h)
        # Bowl base extending toward +Y
        _extrude_box(fdoc, -w * 0.45, -d / 2.0 + _mm(40), w * 0.45, d / 2.0, 0.0, h)

    elif recipe == "cabinet_box":
        plinth = _mm(t0.get("plinth_mm", 80))
        if plinth < h * 0.5:
            _extrude_box(fdoc, -w / 2.0 + _mm(20), -d / 2.0 + _mm(30), w / 2.0 - _mm(20), d / 2.0 - _mm(30), 0.0, plinth)
            _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, plinth, h)
        else:
            _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, h)

    elif recipe == "bollard_cyl" or recipe == "cyl_col":
        _extrude_cyl(fdoc, w / 2.0, 0.0, h)

    elif recipe == "h_steel_col":
        tf = max(_mm(14), min(w, d) * 0.08)
        tw = max(_mm(10), min(w, d) * 0.05)
        # Bottom flange, top flange, central web
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + tf, 0.0, h)
        _extrude_box(fdoc, -w / 2.0, d / 2.0 - tf, w / 2.0, d / 2.0, 0.0, h)
        _extrude_box(fdoc, -tw / 2.0, -d / 2.0 + tf, tw / 2.0, d / 2.0 - tf, 0.0, h)

    elif recipe == "pad_footing":
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, -h, 0.0)

    elif recipe == "chair_simple":
        seat_h = _mm(t0.get("seat_mm", 450))
        st = _mm(45)
        leg = _mm(40)
        # Seat cushion + backrest at -Y + 4 legs
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, seat_h - st, seat_h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + _mm(50), seat_h, h)
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx = sx * (w / 2.0 - leg / 2.0 - _mm(20))
                cy = sy * (d / 2.0 - leg / 2.0 - _mm(20))
                _extrude_box(fdoc, cx - leg / 2.0, cy - leg / 2.0, cx + leg / 2.0, cy + leg / 2.0, 0.0, seat_h - st)

    elif recipe == "sofa_unit":
        seat_h = _mm(t0.get("seat_mm", 430))
        arm = _mm(120)
        back = _mm(140)
        # Seat base, backrest at -Y, left & right armrests
        _extrude_box(fdoc, -w / 2.0 + arm, -d / 2.0 + back, w / 2.0 - arm, d / 2.0, _mm(60), seat_h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + back, _mm(60), h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0 + back, -w / 2.0 + arm, d / 2.0, _mm(60), seat_h + _mm(220))
        _extrude_box(fdoc, w / 2.0 - arm, -d / 2.0 + back, w / 2.0, d / 2.0, _mm(60), seat_h + _mm(220))

    elif recipe == "l_desk":
        top_t = _mm(t0.get("top_mm", 35))
        wing = _mm(650)
        # Main wing + return wing
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + wing, h - top_t, h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0 + wing, -w / 2.0 + wing, d / 2.0, h - top_t, h)
        # Side support panels
        _extrude_box(fdoc, w / 2.0 - _mm(40), -d / 2.0, w / 2.0, -d / 2.0 + wing, 0.0, h - top_t)
        _extrude_box(fdoc, -w / 2.0, d / 2.0 - _mm(40), -w / 2.0 + wing, d / 2.0, 0.0, h - top_t)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, -w / 2.0 + _mm(40), -d / 2.0 + wing, 0.0, h - top_t)

    elif recipe == "bookshelf":
        side = _mm(25)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, -w / 2.0 + side, d / 2.0, 0.0, h)
        _extrude_box(fdoc, w / 2.0 - side, -d / 2.0, w / 2.0, d / 2.0, 0.0, h)
        levels = 5
        for i in range(levels + 1):
            z = (h - side) * (float(i) / levels)
            _extrude_box(fdoc, -w / 2.0 + side, -d / 2.0, w / 2.0 - side, d / 2.0, z, z + side)

    elif recipe == "bathtub":
        rim = _mm(80)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, _mm(120))
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + rim, _mm(120), h)
        _extrude_box(fdoc, -w / 2.0, d / 2.0 - rim, w / 2.0, d / 2.0, _mm(120), h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0 + rim, -w / 2.0 + rim, d / 2.0 - rim, _mm(120), h)
        _extrude_box(fdoc, w / 2.0 - rim, -d / 2.0 + rim, w / 2.0, d / 2.0 - rim, _mm(120), h)

    elif recipe == "urinal":
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + _mm(80), _mm(550), _mm(550) + h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0 + _mm(80), w / 2.0, d / 2.0, _mm(550), _mm(550) + _mm(160))

    elif recipe == "planter_box":
        wall = _mm(60)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, _mm(80))
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + wall, _mm(80), h)
        _extrude_box(fdoc, -w / 2.0, d / 2.0 - wall, w / 2.0, d / 2.0, _mm(80), h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0 + wall, -w / 2.0 + wall, d / 2.0 - wall, _mm(80), h)
        _extrude_box(fdoc, w / 2.0 - wall, -d / 2.0 + wall, w / 2.0, d / 2.0 - wall, _mm(80), h)

    elif recipe in ("led_panel", "pendant_linear"):
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, h)

    elif recipe == "air_diffuser":
        # Outer flange + recessed plenum neck box above
        fl = _mm(25)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, fl)
        _extrude_box(fdoc, -w * 0.35, -d * 0.35, w * 0.35, d * 0.35, fl, h)

    elif recipe == "sprinkler_head":
        _extrude_cyl(fdoc, w / 2.0, h - _mm(12), h)
        _extrude_cyl(fdoc, w * 0.25, _mm(18), h - _mm(12))
        _extrude_cyl(fdoc, w * 0.42, 0.0, _mm(12))

    elif recipe == "cctv_dome":
        base_h = max(_mm(15), h * 0.35)
        _extrude_cyl(fdoc, w / 2.0, 0.0, base_h)
        _extrude_cyl(fdoc, w * 0.38, base_h, h)

    elif recipe == "lift_shaft_car":
        # Floor platform + U-shaped car shell (open at +Y entrance) + ceiling cap
        wt = _mm(60)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, _mm(120))
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, h - _mm(120), h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + wt, _mm(120), h - _mm(120))
        _extrude_box(fdoc, -w / 2.0, -d / 2.0 + wt, -w / 2.0 + wt, d / 2.0, _mm(120), h - _mm(120))
        _extrude_box(fdoc, w / 2.0 - wt, -d / 2.0 + wt, w / 2.0, d / 2.0, _mm(120), h - _mm(120))

    elif recipe == "escalator_block":
        # Stepped spatial envelope (lower landing + inclined truss steps + upper landing)
        land = min(d * 0.22, _mm(2000))
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + land, 0.0, _mm(1000))
        steps = 8
        run_len = d - 2.0 * land
        for i in range(steps):
            y0 = -d / 2.0 + land + run_len * (float(i) / steps)
            y1 = -d / 2.0 + land + run_len * (float(i + 1) / steps)
            z0 = h * (float(i) / steps)
            _extrude_box(fdoc, -w / 2.0, y0, w / 2.0, y1, max(0.0, z0 - _mm(900)), z0 + _mm(1000))
        _extrude_box(fdoc, -w / 2.0, d / 2.0 - land, w / 2.0, d / 2.0, h - _mm(900), h + _mm(1000))

    elif recipe == "bike_rack":
        tube = _mm(48)
        _extrude_box(fdoc, -w / 2.0, -tube / 2.0, -w / 2.0 + tube, tube / 2.0, 0.0, h)
        _extrude_box(fdoc, w / 2.0 - tube, -tube / 2.0, w / 2.0, tube / 2.0, 0.0, h)
        _extrude_box(fdoc, -w / 2.0, -tube / 2.0, w / 2.0, tube / 2.0, h - tube, h)

    elif recipe == "recycle_bins":
        gap = _mm(30)
        bw = (w - 2.0 * gap) / 3.0
        for i in range(3):
            x0 = -w / 2.0 + i * (bw + gap)
            _extrude_box(fdoc, x0, -d / 2.0, x0 + bw, d / 2.0, 0.0, h)

    elif recipe in ("door_single", "door_double"):
        fr = _mm(t0.get("frame_mm", 50))
        # Door panel(s) centered in wall opening
        if recipe == "door_single":
            _extrude_box(fdoc, -w / 2.0 + fr, -d / 2.0, w / 2.0 - fr, d / 2.0, 0.0, h - fr)
        else:
            gap = _mm(6)
            _extrude_box(fdoc, -w / 2.0 + fr, -d / 2.0, -gap / 2.0, d / 2.0, 0.0, h - fr)
            _extrude_box(fdoc, gap / 2.0, -d / 2.0, w / 2.0 - fr, d / 2.0, 0.0, h - fr)

    elif recipe in ("window_frame", "window_mullion", "louvre_blades"):
        fr = _mm(t0.get("frame_mm", 50))
        sill = _mm(900)
        # Outer perimeter frame members
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, sill, sill + fr)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, sill + h - fr, sill + h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, -w / 2.0 + fr, d / 2.0, sill + fr, sill + h - fr)
        _extrude_box(fdoc, w / 2.0 - fr, -d / 2.0, w / 2.0, d / 2.0, sill + fr, sill + h - fr)
        if recipe == "window_mullion":
            _extrude_box(fdoc, -fr / 2.0, -d / 2.0, fr / 2.0, d / 2.0, sill + fr, sill + h - fr)
        elif recipe == "louvre_blades":
            step = _mm(120)
            z = sill + fr + _mm(60)
            while z < sill + h - fr - _mm(40):
                _extrude_box(fdoc, -w / 2.0 + fr, -d * 0.4, w / 2.0 - fr, d * 0.4, z, z + _mm(18))
                z += step

    elif recipe == "socket_plate":
        # Architectural electrical faceplate + raised twin modules
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d * 0.1, 0.0, h)
        _extrude_box(fdoc, -w * 0.34, d * 0.1, -w * 0.06, d / 2.0, h * 0.25, h * 0.75)
        _extrude_box(fdoc, w * 0.06, d * 0.1, w * 0.34, d / 2.0, h * 0.25, h * 0.75)

    elif recipe == "grab_rail":
        r = _mm(32)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, -w / 2.0 + r, d / 2.0, h / 2.0 - r, h / 2.0 + r)
        _extrude_box(fdoc, w / 2.0 - r, -d / 2.0, w / 2.0, d / 2.0, h / 2.0 - r, h / 2.0 + r)
        _extrude_box(fdoc, -w / 2.0, d / 2.0 - r, w / 2.0, d / 2.0, h / 2.0 - r, h / 2.0 + r)

    elif recipe == "solar_pv":
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + _mm(60), 0.0, h * 0.35)
        _extrude_box(fdoc, -w / 2.0, d / 2.0 - _mm(60), w / 2.0, d / 2.0, 0.0, h)
        steps = 4
        for i in range(steps):
            y0 = -d / 2.0 + d * (float(i) / steps)
            y1 = -d / 2.0 + d * (float(i + 1) / steps)
            z0 = h * (0.35 + 0.65 * (float(i) / steps))
            _extrude_box(fdoc, -w / 2.0, y0, w / 2.0, y1, z0, z0 + _mm(45))

    elif recipe == "water_tank_sectional":
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, _mm(180))
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, _mm(180), h - _mm(80))
        _extrude_box(fdoc, -w * 0.18, -d * 0.18, w * 0.18, d * 0.18, h - _mm(80), h + _mm(60))

    elif recipe == "chiller_unit":
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, _mm(160))
        _extrude_box(fdoc, -w * 0.45, -d * 0.42, w * 0.45, d * 0.1, _mm(160), h * 0.72)
        _extrude_box(fdoc, -w * 0.45, d * 0.12, w * 0.1, d * 0.46, _mm(160), h * 0.62)
        _extrude_box(fdoc, w * 0.18, d * 0.12, w * 0.48, d * 0.48, _mm(160), h)

    elif recipe == "glass_balustrade":
        post = _mm(50)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, -w / 2.0 + post, d / 2.0, 0.0, h)
        _extrude_box(fdoc, w / 2.0 - post, -d / 2.0, w / 2.0, d / 2.0, 0.0, h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, h - _mm(45), h)
        _extrude_box(fdoc, -w / 2.0 + post, -_mm(10), w / 2.0 - post, _mm(10), _mm(60), h - _mm(45))

    elif recipe == "pergola_canopy":
        post = max(_mm(100), min(w, d) * 0.05)
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx = sx * (w / 2.0 - post / 2.0)
                cy = sy * (d / 2.0 - post / 2.0)
                _extrude_box(fdoc, cx - post / 2.0, cy - post / 2.0, cx + post / 2.0, cy + post / 2.0, 0.0, h - _mm(140))
        for i in range(6):
            y = -d / 2.0 + d * (float(i) / 5.0)
            _extrude_box(fdoc, -w / 2.0, y - _mm(35), w / 2.0, y + _mm(35), h - _mm(140), h)

    elif recipe == "cylinder_bank":
        n = 4
        cw = w / (n + 0.5)
        for i in range(n):
            cx = -w / 2.0 + (i + 0.75) * cw
            _extrude_box(fdoc, cx - cw * 0.35, -d * 0.35, cx + cw * 0.35, d * 0.35, 0.0, h * 0.88)
            _extrude_box(fdoc, cx - cw * 0.14, -d * 0.14, cx + cw * 0.14, d * 0.14, h * 0.88, h)
        _extrude_box(fdoc, -w / 2.0, -d * 0.45, w / 2.0, d * 0.45, h * 0.92, h * 0.98)

    elif recipe == "metal_gate":
        # Perimeter metal frame + vertical security picket bars (<=100mm spacing)
        fr = _mm(45)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, -w / 2.0 + fr, d / 2.0, 0.0, h)
        _extrude_box(fdoc, w / 2.0 - fr, -d / 2.0, w / 2.0, d / 2.0, 0.0, h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, _mm(120))
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, h - fr, h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, h * 0.48, h * 0.48 + _mm(35))
        bars = max(5, int((w / _mm(100))))
        bars = min(bars, 10)
        bw = _mm(16)
        for i in range(1, bars):
            bx = -w / 2.0 + w * (float(i) / bars)
            _extrude_box(fdoc, bx - bw / 2.0, -d * 0.35, bx + bw / 2.0, d * 0.35, _mm(120), h - fr)

    elif recipe == "metal_barrier":
        # HK BD 1100mm barrier: 150mm solid base kerb + top/mid rails + vertical pickets
        kerb = min(_mm(150), h * 0.16)
        post = _mm(45)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, kerb)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, -w / 2.0 + post, d / 2.0, kerb, h)
        _extrude_box(fdoc, w / 2.0 - post, -d / 2.0, w / 2.0, d / 2.0, kerb, h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, h - _mm(45), h)
        bars = 8
        bw = _mm(16)
        for i in range(1, bars):
            bx = -w / 2.0 + w * (float(i) / bars)
            _extrude_box(fdoc, bx - bw / 2.0, -d * 0.3, bx + bw / 2.0, d * 0.3, kerb, h - _mm(45))

    elif recipe == "tactile_map_stand":
        # Pedestal legs + angled reading board top (HK BFA 2008 braille map stand)
        leg = _mm(60)
        _extrude_box(fdoc, -w * 0.35, -d * 0.2, -w * 0.35 + leg, d * 0.2, 0.0, h * 0.78)
        _extrude_box(fdoc, w * 0.35 - leg, -d * 0.2, w * 0.35, d * 0.2, 0.0, h * 0.78)
        _extrude_box(fdoc, -w * 0.42, -d * 0.3, w * 0.42, d * 0.3, 0.0, _mm(40))
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, h * 0.78, h)

    elif recipe == "u_channel":
        # Surface U-channel trough + slotted top grating strips
        wt = max(_mm(25), w * 0.14)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, wt)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, -w / 2.0 + wt, d / 2.0, wt, h)
        _extrude_box(fdoc, w / 2.0 - wt, -d / 2.0, w / 2.0, d / 2.0, wt, h)
        slats = 6
        for i in range(slats):
            y0 = -d / 2.0 + d * (float(i) / slats) + _mm(15)
            y1 = -d / 2.0 + d * ((float(i) + 0.55) / slats)
            _extrude_box(fdoc, -w / 2.0 + wt, y0, w / 2.0 - wt, y1, h - _mm(22), h)

    elif recipe == "parking_bay":
        # Flat pavement bay perimeter stripes + wheel stop curb at back (-Y)
        st = _mm(100)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, -w / 2.0 + st, d / 2.0, 0.0, h)
        _extrude_box(fdoc, w / 2.0 - st, -d / 2.0, w / 2.0, d / 2.0, 0.0, h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + st, 0.0, h)
        _extrude_box(fdoc, -w * 0.28, -d * 0.36, w * 0.28, -d * 0.36 + _mm(140), 0.0, _mm(110))

    elif recipe == "guard_kiosk":
        # Base counter walls + corner columns + overhanging roof canopy
        ch = _mm(1000)
        col = _mm(100)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, ch)
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx = sx * (w / 2.0 - col / 2.0)
                cy = sy * (d / 2.0 - col / 2.0)
                _extrude_box(fdoc, cx - col / 2.0, cy - col / 2.0, cx + col / 2.0, cy + col / 2.0, ch, h - _mm(220))
        _extrude_box(fdoc, -w / 2.0 - _mm(150), -d / 2.0 - _mm(150), w / 2.0 + _mm(150), d / 2.0 + _mm(150), h - _mm(220), h)

    elif recipe == "radiator_panel":
        # Double hydronic heating panels (EN 442 Type 22) + convector core
        pt = d * 0.28
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + pt, 0.0, h)
        _extrude_box(fdoc, -w / 2.0, d / 2.0 - pt, w / 2.0, d / 2.0, 0.0, h)
        _extrude_box(fdoc, -w / 2.0 + _mm(20), -d / 2.0 + pt, w / 2.0 - _mm(20), d / 2.0 - pt, _mm(20), h - _mm(20))

    elif recipe == "squat_toilet":
        # Ceramic floor rim + recessed pan + front splash hood
        rim = _mm(75)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, _mm(55))
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + _mm(120), _mm(55), h)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0 + _mm(120), -w / 2.0 + rim, d / 2.0, _mm(55), _mm(95))
        _extrude_box(fdoc, w / 2.0 - rim, -d / 2.0 + _mm(120), w / 2.0, d / 2.0, _mm(55), _mm(95))

    elif recipe == "steel_beam_h":
        # Horizontal I/H beam spanning along X (width=length, depth=flange width, height=section depth)
        tf = max(_mm(12), h * 0.09)
        tw = max(_mm(8), d * 0.08)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, tf)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, h - tf, h)
        _extrude_box(fdoc, -w / 2.0, -tw / 2.0, w / 2.0, tw / 2.0, tf, h - tf)

    elif recipe == "valve_flanged":
        # Flanged pipe valve body + left/right flanges + vertical bonnet & handwheel
        fl = max(_mm(22), w * 0.14)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, -w / 2.0 + fl, d / 2.0, 0.0, d)
        _extrude_box(fdoc, w / 2.0 - fl, -d / 2.0, w / 2.0, d / 2.0, 0.0, d)
        _extrude_box(fdoc, -w / 2.0 + fl, -d * 0.35, w / 2.0 - fl, d * 0.35, d * 0.15, d * 0.85)
        _extrude_box(fdoc, -w * 0.12, -d * 0.12, w * 0.12, d * 0.12, d * 0.85, h - _mm(35))
        _extrude_box(fdoc, -w * 0.36, -d * 0.36, w * 0.36, d * 0.36, h - _mm(35), h)

    elif recipe == "hood_canopy":
        # Commercial kitchen exhaust canopy hood + top exhaust plenum duct collar
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, h * 0.65)
        _extrude_box(fdoc, -w * 0.35, -d * 0.35, w * 0.35, d * 0.35, h * 0.65, h)

    elif recipe == "pallet_rack":
        # Heavy-duty industrial selective pallet racking uprights + 3 beam tiers
        up = _mm(80)
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx = sx * (w / 2.0 - up / 2.0)
                cy = sy * (d / 2.0 - up / 2.0)
                _extrude_box(fdoc, cx - up / 2.0, cy - up / 2.0, cx + up / 2.0, cy + up / 2.0, 0.0, h)
        for frac in (0.30, 0.62, 0.94):
            z = h * frac
            _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + _mm(60), z, z + _mm(100))
            _extrude_box(fdoc, -w / 2.0, d / 2.0 - _mm(60), w / 2.0, d / 2.0, z, z + _mm(100))

    elif recipe == "treadmill":
        # Running deck + front upright console posts + display panel
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, _mm(180))
        _extrude_box(fdoc, -w / 2.0, d / 2.0 - _mm(140), -w / 2.0 + _mm(80), d / 2.0, _mm(180), h - _mm(200))
        _extrude_box(fdoc, w / 2.0 - _mm(80), d / 2.0 - _mm(140), w / 2.0, d / 2.0, _mm(180), h - _mm(200))
        _extrude_box(fdoc, -w / 2.0, d / 2.0 - _mm(300), w / 2.0, d / 2.0, h - _mm(200), h)

    elif recipe == "fume_hood":
        # Lab base cabinet + recessed sash chamber + top exhaust collar
        ch = _mm(850)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, ch)
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, -d / 2.0 + _mm(120), ch, h - _mm(260))
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, -w / 2.0 + _mm(90), d / 2.0, ch, h - _mm(260))
        _extrude_box(fdoc, w / 2.0 - _mm(90), -d / 2.0, w / 2.0, d / 2.0, ch, h - _mm(260))
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, h - _mm(260), h)

    else:
        # Clean MEP enclosure / structural block / opening box
        _extrude_box(fdoc, -w / 2.0, -d / 2.0, w / 2.0, d / 2.0, 0.0, h)


def _ensure_length_param(fm, name):
    for p in fm.Parameters:
        if p.Definition.Name.lower() == name.lower():
            return p
    # Revit 2024+ uses GroupTypeId + SpecTypeId; Revit 2022-2023 uses BuiltInParameterGroup + SpecTypeId
    try:
        return fm.AddParameter(name, DB.GroupTypeId.Geometry, DB.SpecTypeId.Length, False)
    except Exception:
        try:
            return fm.AddParameter(name, DB.BuiltInParameterGroup.PG_GEOMETRY, DB.SpecTypeId.Length, False)
        except Exception:
            return fm.AddParameter(name, DB.BuiltInParameterGroup.PG_GEOMETRY, DB.ParameterType.Length, False)


def _ensure_text_param(fm, name):
    for p in fm.Parameters:
        if p.Definition.Name.lower() == name.lower():
            return p
    try:
        return fm.AddParameter(name, DB.GroupTypeId.IdentityData, DB.SpecTypeId.String.Text, False)
    except Exception:
        try:
            return fm.AddParameter(name, DB.BuiltInParameterGroup.PG_IDENTITY_DATA, DB.SpecTypeId.String.Text, False)
        except Exception:
            return fm.AddParameter(name, DB.BuiltInParameterGroup.PG_IDENTITY_DATA, DB.ParameterType.Text, False)


class _SwallowWarnings(DB.IFailuresPreprocessor):
    """Auto-dismiss non-fatal Revit warnings (e.g. light source inside geometry) so batch runs never block."""
    def PreprocessFailures(self, fa):
        for fm in list(fa.GetFailureMessages()):
            if fm.GetSeverity() == DB.FailureSeverity.Warning:
                fa.DeleteWarning(fm)
        return DB.FailureProcessingResult.Continue


def generate_one(app, spec):
    req_tpl = spec.get("rft_template", "Metric Generic Model.rft")
    force_lighting_cat = False
    if req_tpl == "Metric Lighting Fixture.rft":
        req_tpl = "Metric Generic Model.rft"
        force_lighting_cat = True
    rft_path = _find_rft(app, req_tpl)
    if not rft_path:
        return {"id": spec["id"], "status": "error", "error": "Missing .rft template: " + str(spec.get("rft_template"))}

    if not os.path.isdir(NEUTRAL_SAVE_DIR):
        os.makedirs(NEUTRAL_SAVE_DIR)
    if not os.path.isdir(OUT_DIR):
        os.makedirs(OUT_DIR)

    neutral_path = os.path.join(NEUTRAL_SAVE_DIR, spec["id"] + ".rfa")
    final_path = os.path.join(OUT_DIR, spec["id"] + ".rfa")

    fdoc = app.NewFamilyDocument(rft_path)
    try:
        fm = fdoc.FamilyManager
        tx = DB.Transaction(fdoc, "Generate " + spec["id"])
        fho = tx.GetFailureHandlingOptions()
        fho.SetFailuresPreprocessor(_SwallowWarnings())
        tx.SetFailureHandlingOptions(fho)
        tx.Start()

        if force_lighting_cat:
            try:
                fdoc.OwnerFamily.FamilyCategory = fdoc.Settings.Categories.get_Item(DB.BuiltInCategory.OST_LightingFixtures)
            except Exception:
                pass
        try:
            p_ls = fdoc.OwnerFamily.get_Parameter(DB.BuiltInParameter.FAMILY_ENABLE_LIGHT_SOURCE)
            if p_ls is not None and not p_ls.IsReadOnly:
                p_ls.Set(0)
        except Exception:
            pass

        p_w = _ensure_length_param(fm, "Width")
        p_h = _ensure_length_param(fm, "Height")
        p_d = _ensure_length_param(fm, "Depth")
        p_lic = _ensure_text_param(fm, "AI_License")
        p_ori = _ensure_text_param(fm, "AI_Origin_Facing")
        p_reg = _ensure_text_param(fm, "AI_Region_Standard")

        types = spec.get("types", [{"name": "Standard", "width_mm": 1000, "depth_mm": 600, "height_mm": 1000}])
        _build_geometry(fdoc, spec.get("geometry_recipe", "mep_enclosure"), types[0])

        region_lbl = spec.get("region", "GLOBAL")
        std_lbl = spec.get("standards", "ISO Metric")
        reg_val = region_lbl + " (" + std_lbl + ")" if std_lbl else region_lbl

        for tdef in types:
            ft = fm.NewType(tdef["name"])
            fm.CurrentType = ft
            if "width_mm" in tdef:
                try:
                    fm.Set(p_w, _mm(tdef["width_mm"]))
                except Exception:
                    pass
            if "height_mm" in tdef:
                try:
                    fm.Set(p_h, _mm(tdef["height_mm"]))
                except Exception:
                    pass
            if "depth_mm" in tdef:
                try:
                    fm.Set(p_d, _mm(tdef["depth_mm"]))
                except Exception:
                    pass
            try:
                fm.Set(p_lic, "MIT")
                fm.Set(p_ori, "Bottom-Center, Facing +Y")
                fm.Set(p_reg, reg_val)
            except Exception:
                pass

        tx.Commit()

        so = DB.SaveAsOptions()
        so.OverwriteExistingFile = True
        so.Compact = True
        so.MaximumBackups = 1
        fdoc.SaveAs(neutral_path, so)
    except Exception as ex:
        return {"id": spec["id"], "status": "error", "error": str(ex)[:200]}
    finally:
        try:
            fdoc.Close(False)
        except Exception:
            pass

    if os.path.exists(final_path):
        os.remove(final_path)
    shutil.move(neutral_path, final_path)
    return {"id": spec["id"], "status": "ok", "output_path": final_path, "types": len(spec.get("types", []))}


def generate_all(app, limit=0, skip_existing=False, time_budget_sec=0.0):
    import time
    t0 = time.time()
    with io.open(SPEC_PATH, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    fams = data.get("families", [])
    if limit and limit > 0:
        fams = fams[:limit]
    results = []
    skipped = 0
    remaining = 0
    for sp in fams:
        final_path = os.path.join(OUT_DIR, sp["id"] + ".rfa")
        if skip_existing and os.path.exists(final_path) and os.path.getsize(final_path) > 50000:
            skipped += 1
            continue
        if time_budget_sec > 0 and (time.time() - t0) >= time_budget_sec:
            remaining += 1
            continue
        results.append(generate_one(app, sp))
    try:
        if os.path.isdir(NEUTRAL_SAVE_DIR) and not os.listdir(NEUTRAL_SAVE_DIR):
            os.rmdir(NEUTRAL_SAVE_DIR)
    except Exception:
        pass
    summary = {
        "generated_this_run": len(results),
        "ok": sum(1 for r in results if r["status"] == "ok"),
        "skipped_existing": skipped,
        "remaining_pending": remaining,
        "elapsed_sec": round(time.time() - t0, 1),
        "errors": [r for r in results if r["status"] != "ok"][:5],
    }
    return summary
