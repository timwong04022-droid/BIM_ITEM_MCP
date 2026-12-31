# -*- coding: utf-8 -*-
"""
Clean 3D Isometric Thumbnail & Visual Showcase Generator for Code-as-Families (MIT) RFAs.

Renders accurate, shaded 3D isometric previews directly from each family's parametric
geometry recipe and exact mm dimensions (using Pillow only — zero external 3D deps!),
saving metadata-free PNG thumbnails to:
  - public_assets/thumbs/<GEN-ID>.png   (256x256, zero tEXt/eXIf chunks!)
  - optional contact sheet PNG (for user visual inspection of all 100+ MIT families!)
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = PROJECT_ROOT / "code_as_families" / "specs" / "starter_families.json"
THUMBS_DIR = PROJECT_ROOT / "public_assets" / "thumbs"

# Discipline accent palette (base RGB) for crisp visual distinction
DISCIPLINE_PALETTE = {
    "Doors":                ((186, 134, 88),  (138, 94, 58),  (162, 114, 72)),   # warm timber/bronze
    "Windows":              ((142, 194, 232), (92, 142, 182), (118, 168, 208)),  # architectural glass blue
    "Furniture":            ((198, 160, 118), (146, 112, 78), (174, 138, 98)),   # oak/walnut
    "Casework":             ((214, 186, 148), (164, 136, 102),(190, 162, 126)),  # warm millwork
    "Plumbing Fixtures":    ((228, 236, 244), (174, 188, 202),(204, 214, 226)),  # ceramic white-blue
    "Electrical Equipment": ((124, 164, 198), (78, 114, 146), (102, 140, 174)),  # industrial slate-blue
    "Electrical Fixtures":  ((232, 224, 206), (180, 170, 152),(208, 198, 180)),  # faceplate ivory
    "Lighting Fixtures":    ((246, 214, 122), (196, 160, 74), (224, 190, 98)),   # warm LED gold
    "Mechanical Equipment": ((148, 176, 168), (98, 126, 118), (124, 152, 144)),  # HVAC sage-steel
    "Air Terminals":        ((186, 204, 214), (132, 152, 164),(160, 178, 190)),  # aluminum louver
    "Sprinklers":           ((216, 102, 92),  (164, 64, 56),  (192, 84, 74)),    # fire red
    "Fire Alarm Devices":   ((222, 92, 84),   (168, 56, 50),  (196, 74, 66)),    # fire alarm red
    "Security Devices":     ((130, 146, 172), (86, 100, 126), (108, 122, 148)),  # ELV dark slate
    "Communication Devices":((136, 156, 186), (90, 110, 138), (114, 134, 162)),
    "Data Devices":         ((118, 172, 198), (76, 124, 148), (98, 148, 174)),
    "Specialty Equipment":  ((166, 148, 188), (116, 100, 138),(142, 124, 164)),  # specialty violet-steel
    "Structural Columns":   ((168, 174, 180), (118, 124, 132),(144, 150, 158)),  # concrete/steel grey
    "Structural Framing":   ((146, 162, 182), (98, 114, 134), (122, 138, 158)),  # steel beam slate
    "Structural Foundations":((158, 162, 166),(110, 114, 120),(134, 138, 144)),
    "Pipe Accessories":     ((126, 176, 198), (82, 128, 148), (104, 152, 174)),  # piping valve teal-blue
    "Duct Accessories":     ((164, 184, 196), (114, 134, 146),(140, 160, 172)),
    "Cable Trays":          ((174, 164, 148), (124, 114, 98), (150, 140, 124)),
    "Site":                 ((132, 178, 138), (88, 132, 94),  (110, 156, 116)),  # landscape green-steel
    "Parking":              ((142, 168, 204), (92, 118, 154), (118, 144, 180)),  # parking slate-blue
    "Railings":             ((156, 186, 208), (108, 136, 158),(132, 162, 184)),
    "Generic Models":       ((160, 174, 192), (112, 126, 144),(136, 150, 168)),
}

Box = Tuple[float, float, float, float, float, float, str]  # (x0,y0,z0,x1,y1,z1, role)


def _boxes_for_recipe(recipe: str, t0: dict) -> List[Box]:
    """Mirror revit_generate_families.py recipes in mm coordinates for exact visual fidelity."""
    w = float(t0.get("width_mm", 1000))
    d = float(t0.get("depth_mm", 600))
    h = float(t0.get("height_mm", 1000))
    boxes: List[Box] = []

    def add(x0, y0, z0, x1, y1, z1, role="main"):
        boxes.append((min(x0, x1), min(y0, y1), min(z0, z1), max(x0, x1), max(y0, y1), max(z0, z1), role))

    if recipe == "table_4legs":
        top_t = float(t0.get("top_mm", 35))
        leg = max(35.0, min(w, d) * 0.06)
        ins = min(35.0, min(w, d) * 0.08)
        add(-w / 2, -d / 2, h - top_t, w / 2, d / 2, h, "main")
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx = sx * (w / 2 - ins - leg / 2)
                cy = sy * (d / 2 - ins - leg / 2)
                add(cx - leg / 2, cy - leg / 2, 0, cx + leg / 2, cy + leg / 2, h - top_t, "dark")

    elif recipe == "bed_frame":
        head_h = float(t0.get("head_mm", 950))
        hb_t = 90.0
        add(-w / 2, -d / 2, 100, w / 2, d / 2, h, "main")
        add(-w / 2, -d / 2, 0, w / 2, -d / 2 + hb_t, head_h, "dark")
        # Pillow accent
        add(-w * 0.38, -d / 2 + hb_t + 40, h, w * 0.38, -d / 2 + hb_t + 360, h + 120, "accent")

    elif recipe == "wc_block":
        tank_h = float(t0.get("tank_h_mm", 780))
        tank_d = 180.0
        add(-w / 2, -d / 2, 360, w / 2, -d / 2 + tank_d, tank_h, "main")
        add(-w * 0.45, -d / 2 + 40, 0, w * 0.45, d / 2, h, "accent")

    elif recipe == "cabinet_box":
        plinth = float(t0.get("plinth_mm", 80))
        if 0 < plinth < h * 0.45:
            add(-w / 2 + 20, -d / 2 + 30, 0, w / 2 - 20, d / 2 - 30, plinth, "dark")
            add(-w / 2, -d / 2, plinth, w / 2, d / 2, h, "main")
        else:
            add(-w / 2, -d / 2, 0, w / 2, d / 2, h, "main")
        # Subtle top counter / door reveal line
        add(-w / 2 - 8, -d / 2 - 8, h - min(35.0, h * 0.05), w / 2 + 8, d / 2 + 8, h, "accent")

    elif recipe in ("bollard_cyl", "cyl_col"):
        # Octagonal prism approximation for cylinder
        r = w / 2
        add(-r * 0.85, -r * 0.85, 0, r * 0.85, r * 0.85, h, "main")
        add(-r, -r * 0.42, 0, r, r * 0.42, h, "main")
        add(-r * 0.42, -r, 0, r * 0.42, r, h, "main")

    elif recipe == "h_steel_col":
        tf = max(18.0, min(w, d) * 0.12)
        tw = max(14.0, min(w, d) * 0.09)
        add(-w / 2, -d / 2, 0, w / 2, -d / 2 + tf, h, "main")
        add(-w / 2, d / 2 - tf, 0, w / 2, d / 2, h, "main")
        add(-tw / 2, -d / 2 + tf, 0, tw / 2, d / 2 - tf, h, "dark")

    elif recipe == "pad_footing":
        add(-w / 2, -d / 2, 0, w / 2, d / 2, h, "main")
        add(-w * 0.18, -d * 0.18, h, w * 0.18, d * 0.18, h + h * 0.45, "dark")

    elif recipe == "chair_simple":
        seat_h = float(t0.get("seat_mm", 450))
        st = 50.0
        leg = 42.0
        add(-w / 2, -d / 2, seat_h - st, w / 2, d / 2, seat_h, "main")
        add(-w / 2, -d / 2, seat_h, w / 2, -d / 2 + 55, h, "accent")
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx = sx * (w / 2 - leg / 2 - 20)
                cy = sy * (d / 2 - leg / 2 - 20)
                add(cx - leg / 2, cy - leg / 2, 0, cx + leg / 2, cy + leg / 2, seat_h - st, "dark")

    elif recipe == "sofa_unit":
        seat_h = float(t0.get("seat_mm", 430))
        arm = 120.0
        back = 140.0
        add(-w / 2 + arm, -d / 2 + back, 60, w / 2 - arm, d / 2, seat_h, "accent")
        add(-w / 2, -d / 2, 60, w / 2, -d / 2 + back, h, "main")
        add(-w / 2, -d / 2 + back, 60, -w / 2 + arm, d / 2, seat_h + 220, "dark")
        add(w / 2 - arm, -d / 2 + back, 60, w / 2, d / 2, seat_h + 220, "dark")

    elif recipe == "l_desk":
        top_t = float(t0.get("top_mm", 35))
        wing = min(650.0, d * 0.45)
        add(-w / 2, -d / 2, h - top_t, w / 2, -d / 2 + wing, h, "main")
        add(-w / 2, -d / 2 + wing, h - top_t, -w / 2 + wing, d / 2, h, "main")
        add(w / 2 - 45, -d / 2, 0, w / 2, -d / 2 + wing, h - top_t, "dark")
        add(-w / 2, d / 2 - 45, 0, -w / 2 + wing, d / 2, h - top_t, "dark")
        add(-w / 2, -d / 2, 0, -w / 2 + 45, -d / 2 + wing, h - top_t, "dark")

    elif recipe == "bookshelf":
        side = 28.0
        add(-w / 2, -d / 2, 0, -w / 2 + side, d / 2, h, "dark")
        add(w / 2 - side, -d / 2, 0, w / 2, d / 2, h, "dark")
        for i in range(6):
            z = (h - side) * (i / 5.0)
            add(-w / 2 + side, -d / 2, z, w / 2 - side, d / 2, z + side, "main")

    elif recipe == "bathtub":
        rim = 85.0
        add(-w / 2, -d / 2, 0, w / 2, d / 2, 120, "dark")
        add(-w / 2, -d / 2, 120, w / 2, -d / 2 + rim, h, "main")
        add(-w / 2, d / 2 - rim, 120, w / 2, d / 2, h, "main")
        add(-w / 2, -d / 2 + rim, 120, -w / 2 + rim, d / 2 - rim, h, "main")
        add(w / 2 - rim, -d / 2 + rim, 120, w / 2, d / 2 - rim, h, "main")

    elif recipe == "urinal":
        add(-w / 2, -d / 2, 0, w / 2, -d / 2 + 85, h, "main")
        add(-w / 2, -d / 2 + 85, 0, w / 2, d / 2, 180, "accent")

    elif recipe == "planter_box":
        wall = 65.0
        add(-w / 2, -d / 2, 0, w / 2, d / 2, 80, "dark")
        add(-w / 2, -d / 2, 80, w / 2, -d / 2 + wall, h, "main")
        add(-w / 2, d / 2 - wall, 80, w / 2, d / 2, h, "main")
        add(-w / 2, -d / 2 + wall, 80, -w / 2 + wall, d / 2 - wall, h, "main")
        add(w / 2 - wall, -d / 2 + wall, 80, w / 2, d / 2 - wall, h, "main")

    elif recipe == "air_diffuser":
        fl = max(25.0, h * 0.22)
        add(-w / 2, -d / 2, 0, w / 2, d / 2, fl, "main")
        add(-w * 0.35, -d * 0.35, fl, w * 0.35, d * 0.35, h, "dark")

    elif recipe == "sprinkler_head":
        add(-w * 0.45, -w * 0.45, h - 14, w * 0.45, w * 0.45, h, "dark")
        add(-w * 0.22, -w * 0.22, 18, w * 0.22, w * 0.22, h - 14, "main")
        add(-w * 0.38, -w * 0.38, 0, w * 0.38, w * 0.38, 12, "accent")

    elif recipe == "cctv_dome":
        bh = max(15.0, h * 0.35)
        add(-w / 2, -w / 2, 0, w / 2, w / 2, bh, "dark")
        add(-w * 0.36, -w * 0.36, bh, w * 0.36, w * 0.36, h, "main")

    elif recipe == "lift_shaft_car":
        wt = 80.0
        add(-w / 2, -d / 2, 0, w / 2, d / 2, 130, "dark")
        add(-w / 2, -d / 2, h - 130, w / 2, d / 2, h, "dark")
        add(-w / 2, -d / 2, 130, w / 2, -d / 2 + wt, h - 130, "main")
        add(-w / 2, -d / 2 + wt, 130, -w / 2 + wt, d / 2, h - 130, "main")
        add(w / 2 - wt, -d / 2 + wt, 130, w / 2, d / 2, h - 130, "main")

    elif recipe == "escalator_block":
        land = min(d * 0.22, 2000.0)
        add(-w / 2, -d / 2, 0, w / 2, -d / 2 + land, 1000, "dark")
        steps = 8
        run_len = d - 2.0 * land
        for i in range(steps):
            y0 = -d / 2 + land + run_len * (i / steps)
            y1 = -d / 2 + land + run_len * ((i + 1) / steps)
            z0 = h * (i / steps)
            add(-w / 2, y0, max(0.0, z0 - 800), w / 2, y1, z0 + 1000, "main")
        add(-w / 2, d / 2 - land, h - 800, w / 2, d / 2, h + 1000, "dark")

    elif recipe == "bike_rack":
        tube = 55.0
        add(-w / 2, -tube / 2, 0, -w / 2 + tube, tube / 2, h, "main")
        add(w / 2 - tube, -tube / 2, 0, w / 2, tube / 2, h, "main")
        add(-w / 2, -tube / 2, h - tube, w / 2, tube / 2, h, "accent")

    elif recipe == "recycle_bins":
        gap = 35.0
        bw = (w - 2 * gap) / 3.0
        for i, role in enumerate(("main", "accent", "dark")):
            x0 = -w / 2 + i * (bw + gap)
            add(x0, -d / 2, 0, x0 + bw, d / 2, h, role)

    elif recipe in ("door_single", "door_double"):
        fr = float(t0.get("frame_mm", 55))
        fd = max(d, 100.0)
        # Outer frame
        add(-w / 2, -fd / 2, 0, -w / 2 + fr, fd / 2, h, "dark")
        add(w / 2 - fr, -fd / 2, 0, w / 2, fd / 2, h, "dark")
        add(-w / 2, -fd / 2, h - fr, w / 2, fd / 2, h, "dark")
        if recipe == "door_single":
            add(-w / 2 + fr, -d / 2, 0, w / 2 - fr, d / 2, h - fr, "main")
        else:
            gap = 12.0
            add(-w / 2 + fr, -d / 2, 0, -gap / 2, d / 2, h - fr, "main")
            add(gap / 2, -d / 2, 0, w / 2 - fr, d / 2, h - fr, "main")

    elif recipe in ("window_frame", "window_mullion", "louvre_blades"):
        fr = float(t0.get("frame_mm", 55))
        add(-w / 2, -d / 2, 0, w / 2, d / 2, fr, "dark")
        add(-w / 2, -d / 2, h - fr, w / 2, d / 2, h, "dark")
        add(-w / 2, -d / 2, fr, -w / 2 + fr, d / 2, h - fr, "dark")
        add(w / 2 - fr, -d / 2, fr, w / 2, d / 2, h - fr, "dark")
        if recipe == "window_frame":
            add(-w / 2 + fr, -d * 0.15, fr, w / 2 - fr, d * 0.15, h - fr, "accent")
        elif recipe == "window_mullion":
            add(-w / 2 + fr, -d * 0.12, fr, w / 2 - fr, d * 0.12, h - fr, "accent")
            add(-fr / 2, -d / 2, fr, fr / 2, d / 2, h - fr, "dark")
        elif recipe == "louvre_blades":
            step = max(80.0, h / 8.0)
            z = fr + step * 0.5
            while z < h - fr - 30:
                add(-w / 2 + fr, -d * 0.4, z, w / 2 - fr, d * 0.4, z + 22, "main")
                z += step

    elif recipe == "socket_plate":
        # Faceplate + raised switches/sockets
        add(-w / 2, -d / 2, 0, w / 2, d * 0.1, h, "main")
        add(-w * 0.34, d * 0.1, h * 0.25, -w * 0.06, d / 2, h * 0.75, "dark")
        add(w * 0.06, d * 0.1, h * 0.25, w * 0.34, d / 2, h * 0.75, "dark")

    elif recipe == "grab_rail":
        r = 35.0
        add(-w / 2, -d / 2, h / 2 - r, -w / 2 + r, d / 2, h / 2 + r, "dark")
        add(w / 2 - r, -d / 2, h / 2 - r, w / 2, d / 2, h / 2 + r, "dark")
        add(-w / 2, d / 2 - r, h / 2 - r, w / 2, d / 2, h / 2 + r, "main")

    elif recipe == "solar_pv":
        # Tilted stepped PV frame + panel array
        add(-w / 2, -d / 2, 0, w / 2, -d / 2 + 60, h * 0.35, "dark")
        add(-w / 2, d / 2 - 60, 0, w / 2, d / 2, h, "dark")
        steps = 4
        for i in range(steps):
            y0 = -d / 2 + d * (i / steps)
            y1 = -d / 2 + d * ((i + 1) / steps)
            z0 = h * (0.35 + 0.65 * (i / steps))
            add(-w / 2, y0, z0, w / 2, y1, z0 + 45, "main")

    elif recipe == "water_tank_sectional":
        # Base skid + modular bolted panel tank + top hatch
        add(-w / 2, -d / 2, 0, w / 2, d / 2, 180, "dark")
        add(-w / 2, -d / 2, 180, w / 2, d / 2, h - 80, "main")
        add(-w * 0.18, -d * 0.18, h - 80, w * 0.18, d * 0.18, h + 60, "accent")

    elif recipe == "chiller_unit":
        # Base rail + cylindrical evaporator barrel + compressor + control box
        add(-w / 2, -d / 2, 0, w / 2, d / 2, 160, "dark")
        add(-w * 0.45, -d * 0.42, 160, w * 0.45, d * 0.1, h * 0.72, "main")
        add(-w * 0.45, d * 0.12, 160, w * 0.1, d * 0.46, h * 0.62, "accent")
        add(w * 0.18, d * 0.12, 160, w * 0.48, d * 0.48, h, "dark")

    elif recipe == "glass_balustrade":
        post = 50.0
        add(-w / 2, -d / 2, 0, -w / 2 + post, d / 2, h, "dark")
        add(w / 2 - post, -d / 2, 0, w / 2, d / 2, h, "dark")
        add(-w / 2, -d / 2, h - 45, w / 2, d / 2, h, "dark")
        add(-w / 2 + post, -12, 60, w / 2 - post, 12, h - 45, "accent")

    elif recipe == "pergola_canopy":
        post = max(100.0, min(w, d) * 0.05)
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx = sx * (w / 2 - post / 2)
                cy = sy * (d / 2 - post / 2)
                add(cx - post / 2, cy - post / 2, 0, cx + post / 2, cy + post / 2, h - 140, "dark")
        for i in range(6):
            y = -d / 2 + d * (i / 5.0)
            add(-w / 2, y - 35, h - 140, w / 2, y + 35, h, "main")

    elif recipe == "cylinder_bank":
        # Fire suppression gas cylinders
        n = 4
        cw = w / (n + 0.5)
        for i in range(n):
            cx = -w / 2 + (i + 0.75) * cw
            add(cx - cw * 0.35, -d * 0.35, 0, cx + cw * 0.35, d * 0.35, h * 0.88, "main")
            add(cx - cw * 0.14, -d * 0.14, h * 0.88, cx + cw * 0.14, d * 0.14, h, "dark")
        add(-w / 2, -d * 0.45, h * 0.92, w / 2, d * 0.45, h * 0.98, "dark")

    elif recipe == "metal_gate":
        fr = 50.0
        gd = max(d, 50.0)
        add(-w / 2, -gd / 2, 0, -w / 2 + fr, gd / 2, h, "dark")
        add(w / 2 - fr, -gd / 2, 0, w / 2, gd / 2, h, "dark")
        add(-w / 2, -gd / 2, 0, w / 2, gd / 2, 130, "dark")
        add(-w / 2, -gd / 2, h - fr, w / 2, gd / 2, h, "dark")
        add(-w / 2, -gd / 2, h * 0.48, w / 2, gd / 2, h * 0.48 + 38, "dark")
        for i in range(1, 8):
            bx = -w / 2 + w * (i / 8.0)
            add(bx - 12, -gd * 0.35, 130, bx + 12, gd * 0.35, h - fr, "main")

    elif recipe == "metal_barrier":
        kerb = min(150.0, h * 0.16)
        post = 50.0
        add(-w / 2, -d / 2, 0, w / 2, d / 2, kerb, "dark")
        add(-w / 2, -d / 2, kerb, -w / 2 + post, d / 2, h, "dark")
        add(w / 2 - post, -d / 2, kerb, w / 2, d / 2, h, "dark")
        add(-w / 2, -d / 2, h - 45, w / 2, d / 2, h, "accent")
        for i in range(1, 8):
            bx = -w / 2 + w * (i / 8.0)
            add(bx - 12, -d * 0.3, kerb, bx + 12, d * 0.3, h - 45, "main")

    elif recipe == "tactile_map_stand":
        leg = 65.0
        add(-w * 0.35, -d * 0.2, 0, -w * 0.35 + leg, d * 0.2, h * 0.78, "dark")
        add(w * 0.35 - leg, -d * 0.2, 0, w * 0.35, d * 0.2, h * 0.78, "dark")
        add(-w * 0.42, -d * 0.3, 0, w * 0.42, d * 0.3, 45, "dark")
        add(-w / 2, -d / 2, h * 0.78, w / 2, d / 2, h, "main")

    elif recipe == "u_channel":
        wt = max(25.0, w * 0.16)
        add(-w / 2, -d / 2, 0, w / 2, d / 2, wt, "dark")
        add(-w / 2, -d / 2, wt, -w / 2 + wt, d / 2, h, "main")
        add(w / 2 - wt, -d / 2, wt, w / 2, d / 2, h, "main")
        for i in range(6):
            y0 = -d / 2 + d * (i / 6.0) + 18
            y1 = -d / 2 + d * ((i + 0.55) / 6.0)
            add(-w / 2 + wt, y0, h - 24, w / 2 - wt, y1, h, "accent")

    elif recipe == "parking_bay":
        st = 140.0
        ph = max(h, 50.0)
        add(-w / 2, -d / 2, 0, -w / 2 + st, d / 2, ph, "accent")
        add(w / 2 - st, -d / 2, 0, w / 2, d / 2, ph, "accent")
        add(-w / 2, -d / 2, 0, w / 2, -d / 2 + st, ph, "accent")
        add(-w * 0.28, -d * 0.36, 0, w * 0.28, -d * 0.36 + 180, 140, "dark")

    elif recipe == "guard_kiosk":
        ch = 1000.0
        col = 110.0
        add(-w / 2, -d / 2, 0, w / 2, d / 2, ch, "main")
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx = sx * (w / 2 - col / 2)
                cy = sy * (d / 2 - col / 2)
                add(cx - col / 2, cy - col / 2, ch, cx + col / 2, cy + col / 2, h - 220, "dark")
        add(-w / 2 - 150, -d / 2 - 150, h - 220, w / 2 + 150, d / 2 + 150, h, "accent")

    elif recipe == "radiator_panel":
        pt = d * 0.28
        add(-w / 2, -d / 2, 0, w / 2, -d / 2 + pt, h, "main")
        add(-w / 2, d / 2 - pt, 0, w / 2, d / 2, h, "main")
        add(-w / 2 + 20, -d / 2 + pt, 20, w / 2 - 20, d / 2 - pt, h - 20, "dark")

    elif recipe == "squat_toilet":
        rim = 80.0
        add(-w / 2, -d / 2, 0, w / 2, d / 2, 55, "dark")
        add(-w / 2, -d / 2, 55, w / 2, -d / 2 + 125, h, "accent")
        add(-w / 2, -d / 2 + 125, 55, -w / 2 + rim, d / 2, 95, "main")
        add(w / 2 - rim, -d / 2 + 125, 55, w / 2, d / 2, 95, "main")

    elif recipe == "steel_beam_h":
        tf = max(16.0, h * 0.12)
        tw = max(14.0, d * 0.12)
        add(-w / 2, -d / 2, 0, w / 2, d / 2, tf, "main")
        add(-w / 2, -d / 2, h - tf, w / 2, d / 2, h, "main")
        add(-w / 2, -tw / 2, tf, w / 2, tw / 2, h - tf, "dark")

    elif recipe == "valve_flanged":
        fl = max(25.0, w * 0.15)
        add(-w / 2, -d / 2, 0, -w / 2 + fl, d / 2, d, "dark")
        add(w / 2 - fl, -d / 2, 0, w / 2, d / 2, d, "dark")
        add(-w / 2 + fl, -d * 0.35, d * 0.15, w / 2 - fl, d * 0.35, d * 0.85, "main")
        add(-w * 0.12, -d * 0.12, d * 0.85, w * 0.12, d * 0.12, h - 35, "dark")
        add(-w * 0.36, -d * 0.36, h - 35, w * 0.36, d * 0.36, h, "accent")

    elif recipe == "hood_canopy":
        add(-w / 2, -d / 2, 0, w / 2, d / 2, h * 0.65, "main")
        add(-w * 0.35, -d * 0.35, h * 0.65, w * 0.35, d * 0.35, h, "dark")

    elif recipe == "pallet_rack":
        up = 90.0
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx = sx * (w / 2 - up / 2)
                cy = sy * (d / 2 - up / 2)
                add(cx - up / 2, cy - up / 2, 0, cx + up / 2, cy + up / 2, h, "dark")
        for frac in (0.30, 0.62, 0.94):
            z = h * frac
            add(-w / 2, -d / 2, z, w / 2, -d / 2 + 70, z + 110, "accent")
            add(-w / 2, d / 2 - 70, z, w / 2, d / 2, z + 110, "accent")

    elif recipe == "treadmill":
        add(-w / 2, -d / 2, 0, w / 2, d / 2, 180, "dark")
        add(-w / 2, d / 2 - 140, 180, -w / 2 + 80, d / 2, h - 200, "main")
        add(w / 2 - 80, d / 2 - 140, 180, w / 2, d / 2, h - 200, "main")
        add(-w / 2, d / 2 - 300, h - 200, w / 2, d / 2, h, "accent")

    elif recipe == "fume_hood":
        ch = 850.0
        add(-w / 2, -d / 2, 0, w / 2, d / 2, ch, "dark")
        add(-w / 2, -d / 2, ch, w / 2, -d / 2 + 120, h - 260, "main")
        add(-w / 2, -d / 2, ch, -w / 2 + 95, d / 2, h - 260, "main")
        add(w / 2 - 95, -d / 2, ch, w / 2, d / 2, h - 260, "main")
        add(-w / 2, -d / 2, h - 260, w / 2, d / 2, h, "accent")

    else:
        # Clean MEP enclosure / structural block with subtle top detail
        add(-w / 2, -d / 2, 0, w / 2, d / 2, h, "main")
        if h > 200:
            add(-w * 0.42, d / 2 - 4, h * 0.15, w * 0.42, d / 2 + 6, h * 0.85, "accent")

    return boxes


def _shade(rgb: Tuple[int, int, int], factor: float) -> Tuple[int, int, int]:
    return tuple(max(0, min(255, int(c * factor))) for c in rgb)


def render_family_thumb(spec: dict, size: int = 256) -> Image.Image:
    t0 = spec.get("types", [{}])[0]
    recipe = spec.get("geometry_recipe", "mep_enclosure")
    cat = spec.get("category", "Generic Models")
    boxes = _boxes_for_recipe(recipe, t0)

    # Isometric projection (azimuth 35 deg, elevation 28 deg -> viewing front-right +X, +Y, +Z)
    cos30 = math.cos(math.radians(30))
    sin30 = math.sin(math.radians(30))

    def proj(x: float, y: float, z: float) -> Tuple[float, float]:
        # +X goes right-down, +Y goes left-down, +Z goes up
        u = (x - y) * cos30
        v = -(x + y) * sin30 * 0.85 + z
        return (u, v)

    # Compute projected bounding box across all vertices
    all_u, all_v = [], []
    for x0, y0, z0, x1, y1, z1, _ in boxes:
        for x in (x0, x1):
            for y in (y0, y1):
                for z in (z0, z1):
                    u, v = proj(x, y, z)
                    all_u.append(u)
                    all_v.append(v)

    min_u, max_u = min(all_u), max(all_u)
    min_v, max_v = min(all_v), max(all_v)
    span_u = max(max_u - min_u, 1e-3)
    span_v = max(max_v - min_v, 1e-3)

    margin = size * 0.16
    usable_w = size - 2 * margin
    usable_h = size - 2 * margin - size * 0.06
    scale = min(usable_w / span_u, usable_h / span_v)
    cx = size / 2.0 - ((min_u + max_u) / 2.0) * scale
    cy = size * 0.50 + ((min_v + max_v) / 2.0) * scale

    def to_px(x: float, y: float, z: float) -> Tuple[float, float]:
        u, v = proj(x, y, z)
        return (cx + u * scale, cy - v * scale)

    # Supersample 2x for crisp anti-aliased edges
    ss = 2
    img = Image.new("RGB", (size * ss, size * ss), (248, 250, 252))
    draw = ImageDraw.Draw(img)

    # Subtle isometric ground grid diamond
    all_xs = [v for b in boxes for v in (b[0], b[3])]
    all_ys = [v for b in boxes for v in (b[1], b[4])]
    gx0, gx1 = min(all_xs), max(all_xs)
    gy0, gy1 = min(all_ys), max(all_ys)
    pad = max(gx1 - gx0, gy1 - gy0) * 0.22
    gpts = [
        tuple(c * ss for c in to_px(gx0 - pad, gy0 - pad, 0)),
        tuple(c * ss for c in to_px(gx1 + pad, gy0 - pad, 0)),
        tuple(c * ss for c in to_px(gx1 + pad, gy1 + pad, 0)),
        tuple(c * ss for c in to_px(gx0 - pad, gy1 + pad, 0)),
    ]
    draw.polygon(gpts, fill=(236, 241, 247), outline=(214, 222, 232))

    pal_main, pal_dark, pal_acc = DISCIPLINE_PALETTE.get(cat, DISCIPLINE_PALETTE["Generic Models"])
    role_map = {"main": pal_main, "dark": pal_dark, "accent": pal_acc}

    # Sort boxes back-to-front using center depth (x + y + z*0.15)
    # Wait: camera looks from (+X, +Y, +Z) toward (-X, -Y, -Z), so smaller (x+y) is farther!
    sorted_boxes = sorted(boxes, key=lambda b: ((b[0] + b[3]) * 0.5 + (b[1] + b[4]) * 0.5, (b[2] + b[5]) * 0.5))

    edge_col = (54, 65, 82)
    for x0, y0, z0, x1, y1, z1, role in sorted_boxes:
        base = role_map.get(role, pal_main)
        c_top = _shade(base, 1.10)
        c_front_y = _shade(base, 0.94)  # +Y face
        c_right_x = _shade(base, 0.78)  # +X face

        def p2(x, y, z):
            px, py = to_px(x, y, z)
            return (px * ss, py * ss)

        # +Y visible face (front-left)
        fy = [p2(x0, y1, z0), p2(x1, y1, z0), p2(x1, y1, z1), p2(x0, y1, z1)]
        draw.polygon(fy, fill=c_front_y, outline=edge_col)
        # +X visible face (front-right)
        fx = [p2(x1, y0, z0), p2(x1, y1, z0), p2(x1, y1, z1), p2(x1, y0, z1)]
        draw.polygon(fx, fill=c_right_x, outline=edge_col)
        # +Z visible face (top)
        fz = [p2(x0, y0, z1), p2(x1, y0, z1), p2(x1, y1, z1), p2(x0, y1, z1)]
        draw.polygon(fz, fill=c_top, outline=edge_col)

    out = img.resize((size, size), Image.Resampling.LANCZOS)
    return out


def build_contact_sheet(specs: List[dict], thumbs_dir: Path, out_png: Path, cols: int = 10) -> None:
    tile_w, tile_h = 220, 250
    rows = math.ceil(len(specs) / cols)
    header_h = 74
    sheet = Image.new("RGB", (cols * tile_w + 24, header_h + rows * tile_h + 24), (15, 23, 42))
    draw = ImageDraw.Draw(sheet)

    try:
        font_title = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 26)
        font_sub = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 14)
        font_id = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 12)
        font_lbl = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 11)
    except Exception:
        font_title = font_sub = font_id = font_lbl = ImageFont.load_default()

    draw.text((20, 14), f"AI-Ready Code-as-Families (MIT Original) — {len(specs)} Parametric Revit Families", fill=(241, 245, 249), font=font_title)
    draw.text((20, 48), "100% Original MIT License | Zero-Leak Binary Verified | Standardized Bottom-Center (0,0,0), Facing +Y, Metric mm", fill=(148, 163, 184), font=font_sub)

    for idx, sp in enumerate(specs):
        r, c = divmod(idx, cols)
        x = 12 + c * tile_w
        y = header_h + 8 + r * tile_h
        # Card background
        draw.rounded_rectangle([x + 4, y + 4, x + tile_w - 4, y + tile_h - 4], radius=8, fill=(30, 41, 59), outline=(51, 65, 85))
        tpath = thumbs_dir / f"{sp['id']}.png"
        if tpath.exists():
            im = Image.open(tpath).convert("RGB").resize((188, 168), Image.Resampling.LANCZOS)
            sheet.paste(im, (x + 16, y + 12))

        tier = sp.get("tier", "pro")
        badge_col = (22, 163, 74) if tier == "free" else (202, 138, 4)
        draw.rounded_rectangle([x + 150, y + 16, x + 200, y + 32], radius=4, fill=badge_col)
        draw.text((x + 158, y + 17), tier.upper(), fill=(255, 255, 255), font=font_lbl)

        reg = sp.get("region", "GLOBAL")
        if reg != "GLOBAL":
            draw.rounded_rectangle([x + 20, y + 16, x + 82, y + 32], radius=4, fill=(37, 99, 235))
            draw.text((x + 25, y + 17), reg[:8], fill=(255, 255, 255), font=font_lbl)

        draw.text((x + 14, y + 186), sp["id"], fill=(96, 165, 250), font=font_id)
        name = sp["display_name"].replace("AI-Ready ", "")
        if len(name) > 28:
            name = name[:27] + "…"
        draw.text((x + 14, y + 203), name, fill=(241, 245, 249), font=font_lbl)
        t0 = sp.get("types", [{}])[0]
        dim_txt = f"{t0.get('width_mm', '?')}×{t0.get('depth_mm', '?')}×{t0.get('height_mm', '?')}mm ({len(sp.get('types', []))}T)"
        draw.text((x + 14, y + 220), f"{sp['category'][:14]} | {dim_txt}", fill=(148, 163, 184), font=font_lbl)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png, format="PNG", optimize=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sheet", type=str, default="", help="Optional output PNG contact sheet path")
    parser.add_argument("--cols", type=int, default=10)
    args = parser.parse_args()

    data = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    specs = data.get("families", [])
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)

    for sp in specs:
        img = render_family_thumb(sp, size=256)
        # Save clean PNG with ZERO metadata chunks (pnginfo=None)
        img.save(THUMBS_DIR / f"{sp['id']}.png", format="PNG", optimize=True)

    if args.sheet:
        build_contact_sheet(specs, THUMBS_DIR, Path(args.sheet), cols=args.cols)

    print(json.dumps({"rendered_thumbs": len(specs), "thumbs_dir": str(THUMBS_DIR), "sheet": args.sheet}, ensure_ascii=False))


if __name__ == "__main__":
    main()
