"""Standalone IFC4 model generator for Meridian Data Center — Data Hall 1 (hall_seed000_d000).

Rebuilds the entire data hall from the 7-sheet Issued-for-Construction drawing set
(MDC-2026-014, Rev 2, 2026-07-27) and routes all three MEP services clash-free:
  - CT-1:  Telecom cable tray (683 x 127 mm), overhead tier z = [2640, 2767] mm
  - BW-1:  Power busway (128 x 147 mm), under-floor plenum tier z = [-450, -303] mm
  - CHW-1: Chilled-water pipe (DN100 bare OD 114.3 mm; ASTM C585 jacket OD 168.3 mm),
           overhead tier z = [2885.85, 3054.15] mm

Usage:
    python3 solution.py [output_ifc_path]

Defaults to output/model.ifc relative to this script's directory.
Deterministic, headless, zero network, no PNG reads at runtime.
Uses only stdlib + numpy + ifcopenshell==0.8.4.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.style
import ifcopenshell.api.unit

# ---------------------------------------------------------------------------
# 1. DRAWING-DERIVED CONSTANTS (ALL DIMENSIONS IN MILLIMETRES)
# ---------------------------------------------------------------------------
HALL_LENGTH_X = 27000.0
HALL_WIDTH_Y = 21000.0
SOFFIT_Z = 3600.0
SLAB_TOP_Z = -900.0
ACCESS_FLOOR_THK = 35.0
ACCESS_FLOOR_UNDER_CLEAR = 20.0  # A-301 Detail 2: 20 mm clear under panel
PLENUM_TOP_Z = -(ACCESS_FLOOR_THK + ACCESS_FLOOR_UNDER_CLEAR)  # -55.0 mm
MIN_HEADROOM_Z = 2600.0  # A-301 / A-602: ANSI/TIA-942

# Sprinkler elevations (A-301 Section 1 & Detail 3, A-602 Detail 4)
CEILING_DEFLECTOR_Z = SOFFIT_Z - 25.4  # 3574.6 mm (A-602 rounds to +3575)
SPRINKLER_STANDOFF = 460.0             # clear below every deflector
OVERHEAD_MAX_Z = CEILING_DEFLECTOR_Z - SPRINKLER_STANDOFF  # 3114.6 mm
IN_AISLE_DEFLECTOR_Z = 1890.0          # A-301 Detail 3

# Structural columns: 600 x 600 mm, full height z = [0, 3600] (A-101 Grid A/B/C x 1/2)
COLUMN_SIZE = 600.0
COLUMN_CENTRES: List[Tuple[str, float, float]] = [
    ("COL-A1", 8400.0, 8400.0),
    ("COL-B1", 16800.0, 8400.0),
    ("COL-C1", 25200.0, 8400.0),
    ("COL-A2", 8400.0, 16800.0),
    ("COL-B2", 16800.0, 16800.0),
    ("COL-C2", 25200.0, 16800.0),
]

# Cabinet row definitions (A-101, A-601)
ROW_X_START = 1800.0      # tile column D = 3 * 600
CA_EAST_X = 11400.0       # common east edge of cross aisle (A-101 Plan Note 5)
RACK_DEPTH_Y = 1200.0
RACK_HEIGHT_Z = 2000.0
C1_WIDTH_X = 600.0
N1_WIDTH_X = 800.0
CU_WIDTH_X = 600.0

ROW_SPECS = [
    # (row_id, y_south, facing, bay_sequence_tokens)
    ("A", 2400.0, "SOUTH", "4C1 · CU · 3C1 · N1 · 3C1 · CU · CA · 6C1 · SP · CU · 5C1"),
    ("B", 5400.0, "NORTH", "4C1 · CU · 5C1 · 2N1 · CU · CA · 7C1 · SP · CU · 5C1"),
    ("C", 7800.0, "SOUTH", "3C1 · CU · 6C1 · 2-600 · CU · CA · N1 · 4C1 · CU · SP · C1 · 2-600 · 3C1"),
    ("D", 10800.0, "NORTH", "4C1 · CU · 3C1 · 2N1 · 2C1 · CU · CA · 7C1 · SP · CU · 5C1"),
    ("E", 13200.0, "SOUTH", "4C1 · CU · 5C1 · N1 · C1 · CU · CA · 6C1 · SP · CU · 5C1"),
    ("F", 16200.0, "NORTH", "4C1 · CU · 5C1 · 2-600 · CU · CA · 2N1 · 5C1 · SP · -600 · CU · 4C1"),
]

# Perimeter CRAHs (A-601 CRAH Schedule: tiles B01, P01, AC01, AQ01)
PERIMETER_CRAH_W = 1200.0
PERIMETER_CRAH_D = 900.0
PERIMETER_CRAH_H = 2000.0
PERIMETER_CRAHS: List[Tuple[str, float, float]] = [
    ("CRAH-01", 600.0, 0.0),
    ("CRAH-02", 9000.0, 0.0),
    ("CRAH-03", 16800.0, 0.0),
    ("CRAH-04", 25200.0, 0.0),
]

# PDUs (A-601 PDU Schedule, A-101 Plan Note 8: front flush with row front, x_start = row_end_x + 1800)
PDU_W = 762.0
PDU_D = 813.0
PDU_H = 1959.0
PDU_DEDICATED_CLEAR_H = 1800.0  # NEC 110.26(E) / E-101 Note 7
PDU_SPECS = [
    # (tag, serves_row, x_west, y_south, facing)
    ("PDU-01", "A", 21000.0, 2400.0, "SOUTH"),
    ("PDU-02", "B", 21600.0, 5787.0, "NORTH"),
    ("PDU-03", "C", 21200.0, 7800.0, "SOUTH"),
    ("PDU-04", "D", 21600.0, 11187.0, "NORTH"),
    ("PDU-05", "E", 21000.0, 13200.0, "SOUTH"),
    ("PDU-06", "F", 22000.0, 16587.0, "NORTH"),
]

# Cold-Aisle Containment (A-602 Schedule, A-301 Detail 3)
CAC_ROOF_W = 1400.0        # 1200 aisle + 100 overhang each side
CAC_ROOF_THK = 55.5
CAC_ROOF_BOTTOM_Z = 2000.0
CAC_DOOR_THK = 60.0
CAC_DOOR_W = 1200.0
CAC_DOOR_H = 2055.5

CONTAINMENT_ZONES = [
    # (tag, aisle_y_south, x_west_end, x_ca_west, x_ca_east, x_east_end)
    ("CAC-BC", 6600.0, 1800.0, 10000.0, 11400.0, 19400.0),
    ("CAC-DE", 12000.0, 1800.0, 10000.0, 11400.0, 19200.0),
]

# Sprinkler heads (F-101: 63 ceiling + 16 in-aisle = 79 heads)
def _build_ceiling_sprinklers() -> List[Tuple[str, float, float, float]]:
    heads: List[Tuple[str, float, float, float]] = []
    idx = 1
    for j in range(7):
        y = 1500.0 + j * 3000.0
        for i in range(9):
            x = 1500.0 + i * 3000.0
            # Relocate heads adjacent to structural column keep-outs per F-101 Detail 2
            hx, hy = x, y
            if (x, y) == (16500.0, 16500.0):
                hx, hy = 16400.0, 16400.0
            elif (x, y) == (25500.0, 16500.0):
                hx, hy = 25600.0, 16400.0
            heads.append((f"SPK-C{idx:02d}", hx, hy, CEILING_DEFLECTOR_Z))
            idx += 1
    return heads

IN_AISLE_X_POSITIONS = [2300.0, 4760.0, 7240.0, 9700.0, 11900.0, 14370.0, 16840.0, 19300.0]

# Service entry location (M-101 & E-101: west wall, y = 9900 mm)
SERVICE_ENTRY_XY = (0.0, 9900.0)

# Pathway dimensions (A-602 Pathway Section Schedule & M-101 Note 4)
CT_W = 683.0
CT_H = 127.0
CT_Z_BOTTOM = 2640.0
CT_Z_TOP = CT_Z_BOTTOM + CT_H            # 2767.0 mm
CT_Z_CENTER = (CT_Z_BOTTOM + CT_Z_TOP) / 2.0

BW_W = 128.0
BW_H = 147.0
BW_Z_BOTTOM = -450.0
BW_Z_TOP = BW_Z_BOTTOM + BW_H            # -303.0 mm
BW_Z_CENTER = (BW_Z_BOTTOM + BW_Z_TOP) / 2.0

CHW_BARE_OD = 114.3                      # DN100 (NPS 4)
CHW_INSUL_OD = 168.3                     # ASTM C585 jacket OD (conservatively > 114.3 + 2*25.4 = 165.1)
CHW_INSUL_RADIUS = CHW_INSUL_OD / 2.0    # 84.15 mm
CHW_Z_CENTER = 2970.0
CHW_Z_BOTTOM = CHW_Z_CENTER - CHW_INSUL_RADIUS  # 2885.85 mm
CHW_Z_TOP = CHW_Z_CENTER + CHW_INSUL_RADIUS     # 3054.15 mm

# ---------------------------------------------------------------------------
# 2. BAY SEQUENCE PARSER
# ---------------------------------------------------------------------------
def parse_bay_sequence(seq_str: str) -> List[Tuple[str, float]]:
    tokens = [t.strip() for t in seq_str.split("·")]
    bays: List[Tuple[str, float]] = []
    for t in tokens:
        if t == "2-600":
            bays.extend([("OMIT", 600.0), ("OMIT", 600.0)])
        elif t == "-600":
            bays.append(("OMIT", 600.0))
        elif t == "-800":
            bays.append(("OMIT", 800.0))
        elif t == "CU":
            bays.append(("CU", CU_WIDTH_X))
        elif t == "CA":
            bays.append(("CA", 0.0))  # computed from CA_EAST_X
        elif t == "SP":
            bays.append(("SP", 600.0))
        elif t.endswith("C1"):
            n = int(t[:-2]) if t[:-2] else 1
            bays.extend([("C1", C1_WIDTH_X)] * n)
        elif t.endswith("N1"):
            n = int(t[:-2]) if t[:-2] else 1
            bays.extend([("N1", N1_WIDTH_X)] * n)
        else:
            raise ValueError(f"Unknown bay token: {t!r}")
    return bays


def build_hall_layout():
    racks = []
    inrow_crahs = []
    row_extents: Dict[str, Tuple[float, float, float, float, str]] = {}

    for row_id, y0, facing, seq in ROW_SPECS:
        bays = parse_bay_sequence(seq)
        x = ROW_X_START
        rack_idx = 1
        crah_idx = 1
        for kind, w in bays:
            if kind == "CA":
                x = CA_EAST_X
                continue
            if kind in ("C1", "N1"):
                racks.append({
                    "tag": f"RACK-{row_id}{rack_idx:02d}",
                    "row": row_id,
                    "type": kind,
                    "x0": x,
                    "x1": x + w,
                    "y0": y0,
                    "y1": y0 + RACK_DEPTH_Y,
                    "w": w,
                    "d": RACK_DEPTH_Y,
                    "h": RACK_HEIGHT_Z,
                    "facing": facing,
                    "ru": 42,
                    "kw": 8.0,
                    "load_kg": 1363.0,
                })
                rack_idx += 1
            elif kind == "CU":
                inrow_crahs.append({
                    "tag": f"CRAH-{row_id}{crah_idx:02d}",
                    "row": row_id,
                    "placement": "IN_ROW",
                    "x0": x,
                    "x1": x + w,
                    "y0": y0,
                    "y1": y0 + RACK_DEPTH_Y,
                    "w": w,
                    "d": RACK_DEPTH_Y,
                    "h": RACK_HEIGHT_Z,
                    "facing": facing,
                    "capacity_kw": 50.0,
                    "airflow_m3h": 9000.0,
                    "service": "CHILLED WATER, DN50",
                })
                crah_idx += 1
            x += w
        row_extents[row_id] = (ROW_X_START, x, y0, y0 + RACK_DEPTH_Y, facing)

    return racks, inrow_crahs, row_extents


# ---------------------------------------------------------------------------
# 3. ROUTE GEOMETRY GENERATOR (FLUSH FACE-TO-FACE, ZERO OVERLAP, 1 COMPONENT)
# ---------------------------------------------------------------------------
def build_routes(row_extents: Dict[str, Tuple[float, float, float, float, str]]):
    """Build straight axis-aligned segments for CT-1, BW-1, and CHW-1.

    Every segment is stored as:
      {name, service, x0, x1, y0, y1, z0, z1, axis, tier, shape}
    Spine and branches meet flush face-to-face (0.0 mm overlap, 0.0 mm gap).
    """
    segments = []
    spine_x = 1000.0

    # --- CT-1: Telecom Cable Tray (683 x 127), OVERHEAD z = [2640, 2767] ---
    ct_hw = CT_W / 2.0  # 341.5 mm
    ct_spine_x0 = spine_x - ct_hw  # 658.5
    ct_spine_x1 = spine_x + ct_hw  # 1341.5
    ct_row_y = {
        "A": 3000.0,
        "B": 6000.0,
        "C": 7740.0,   # y=[7398.5, 8081.5], clear of columns at y=8100 by 18.5 mm
        "D": 11400.0,
        "E": 13800.0,
        "F": 16140.0,  # y=[15798.5, 16481.5], clear of columns at y=16500 by 18.5 mm
    }
    ct_spine_y0 = ct_row_y["A"] - ct_hw
    ct_spine_y1 = ct_row_y["F"] + ct_hw

    segments.append({
        "name": "CT-1-ENTRY", "service": "CT-1", "shape": "RECT", "tier": "OVERHEAD",
        "axis": "X", "x0": 0.0, "x1": ct_spine_x0,
        "y0": SERVICE_ENTRY_XY[1] - ct_hw, "y1": SERVICE_ENTRY_XY[1] + ct_hw,
        "z0": CT_Z_BOTTOM, "z1": CT_Z_TOP, "row": "ENTRY",
    })
    segments.append({
        "name": "CT-1-SPINE", "service": "CT-1", "shape": "RECT", "tier": "OVERHEAD",
        "axis": "Y", "x0": ct_spine_x0, "x1": ct_spine_x1,
        "y0": ct_spine_y0, "y1": ct_spine_y1,
        "z0": CT_Z_BOTTOM, "z1": CT_Z_TOP, "row": "SPINE",
    })
    for row_id, cy in ct_row_y.items():
        rx1 = row_extents[row_id][1]
        segments.append({
            "name": f"CT-1-ROW-{row_id}", "service": "CT-1", "shape": "RECT", "tier": "OVERHEAD",
            "axis": "X", "x0": ct_spine_x1, "x1": rx1,
            "y0": cy - ct_hw, "y1": cy + ct_hw,
            "z0": CT_Z_BOTTOM, "z1": CT_Z_TOP, "row": row_id,
        })

    # --- BW-1: Power Busway (128 x 147), UNDER-FLOOR z = [-450, -303] ---
    bw_hw = BW_W / 2.0  # 64.0 mm
    bw_spine_x0 = spine_x - bw_hw  # 936.0
    bw_spine_x1 = spine_x + bw_hw  # 1064.0
    bw_row_y = {
        "A": 3000.0,
        "B": 6000.0,
        "C": 7950.0,   # y=[7886, 8014], clear of projected columns at y=8100 by 86 mm
        "D": 11400.0,
        "E": 13800.0,
        "F": 16350.0,  # y=[16286, 16414], clear of projected columns at y=16500 by 86 mm
    }
    bw_spine_y0 = bw_row_y["A"] - bw_hw
    bw_spine_y1 = bw_row_y["F"] + bw_hw

    segments.append({
        "name": "BW-1-ENTRY", "service": "BW-1", "shape": "RECT", "tier": "UNDERFLOOR",
        "axis": "X", "x0": 0.0, "x1": bw_spine_x0,
        "y0": SERVICE_ENTRY_XY[1] - bw_hw, "y1": SERVICE_ENTRY_XY[1] + bw_hw,
        "z0": BW_Z_BOTTOM, "z1": BW_Z_TOP, "row": "ENTRY",
    })
    segments.append({
        "name": "BW-1-SPINE", "service": "BW-1", "shape": "RECT", "tier": "UNDERFLOOR",
        "axis": "Y", "x0": bw_spine_x0, "x1": bw_spine_x1,
        "y0": bw_spine_y0, "y1": bw_spine_y1,
        "z0": BW_Z_BOTTOM, "z1": BW_Z_TOP, "row": "SPINE",
    })
    for row_id, cy in bw_row_y.items():
        rx1 = row_extents[row_id][1]
        segments.append({
            "name": f"BW-1-ROW-{row_id}", "service": "BW-1", "shape": "RECT", "tier": "UNDERFLOOR",
            "axis": "X", "x0": bw_spine_x1, "x1": rx1,
            "y0": cy - bw_hw, "y1": cy + bw_hw,
            "z0": BW_Z_BOTTOM, "z1": BW_Z_TOP, "row": row_id,
        })

    # --- CHW-1: Chilled-Water Pipe (DN100, OD 168.3 jacket), OVERHEAD z = [2885.85, 3054.15] ---
    r_chw = CHW_INSUL_RADIUS  # 84.15 mm
    chw_spine_x0 = spine_x - r_chw  # 915.85
    chw_spine_x1 = spine_x + r_chw  # 1084.15
    chw_row_y = {
        "PERIM": 1000.0,  # serves CRAH-01..04 (y_center=450 -> dist 550 mm << 2500 mm)
        "A": 3000.0,
        "B": 6000.0,
        "C": 7950.0,      # y=[7865.85, 8034.15], clear of columns at y=8100 by 65.85 mm
        "D": 11400.0,
        "E": 13800.0,
        "F": 16350.0,     # y=[16265.85, 16434.15], clear of columns at y=16500 by 65.85 mm
    }
    chw_spine_y0 = chw_row_y["PERIM"] - r_chw
    chw_spine_y1 = chw_row_y["F"] + r_chw

    segments.append({
        "name": "CHW-1-ENTRY", "service": "CHW-1", "shape": "CIRC", "tier": "OVERHEAD",
        "axis": "X", "x0": 0.0, "x1": chw_spine_x0,
        "y0": SERVICE_ENTRY_XY[1] - r_chw, "y1": SERVICE_ENTRY_XY[1] + r_chw,
        "z0": CHW_Z_BOTTOM, "z1": CHW_Z_TOP, "row": "ENTRY",
    })
    segments.append({
        "name": "CHW-1-SPINE", "service": "CHW-1", "shape": "CIRC", "tier": "OVERHEAD",
        "axis": "Y", "x0": chw_spine_x0, "x1": chw_spine_x1,
        "y0": chw_spine_y0, "y1": chw_spine_y1,
        "z0": CHW_Z_BOTTOM, "z1": CHW_Z_TOP, "row": "SPINE",
    })
    for row_id, cy in chw_row_y.items():
        rx1 = 25800.0 if row_id == "PERIM" else row_extents[row_id][1]
        segments.append({
            "name": f"CHW-1-ROW-{row_id}", "service": "CHW-1", "shape": "CIRC", "tier": "OVERHEAD",
            "axis": "X", "x0": chw_spine_x1, "x1": rx1,
            "y0": cy - r_chw, "y1": cy + r_chw,
            "z0": CHW_Z_BOTTOM, "z1": CHW_Z_TOP, "row": row_id,
        })

    return segments


# ---------------------------------------------------------------------------
# 4. IFC4 GEOMETRY HELPERS (MM PROJECT UNITS; PLACEMENT MATRIX IN METRES!)
# ---------------------------------------------------------------------------
def _placement_matrix_m(cx_mm: float, cy_mm: float, z_mm: float, rot_z_rad: float = 0.0) -> np.ndarray:
    """Return 4x4 placement matrix with translations in METRES."""
    c, s = math.cos(rot_z_rad), math.sin(rot_z_rad)
    m = np.eye(4, dtype=float)
    m[0, 0], m[0, 1] = c, -s
    m[1, 0], m[1, 1] = s, c
    m[0, 3] = cx_mm / 1000.0
    m[1, 3] = cy_mm / 1000.0
    m[2, 3] = z_mm / 1000.0
    return m


def _extrude_rect_centred(model, body_ctx, w_mm: float, d_mm: float, h_mm: float):
    """Extrude a 2D rectangle (centred at origin) along +Z by h_mm."""
    pos = model.create_entity(
        "IfcAxis2Placement2D",
        Location=model.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0)),
    )
    prof = model.create_entity(
        "IfcRectangleProfileDef",
        ProfileType="AREA",
        Position=pos,
        XDim=float(w_mm),
        YDim=float(d_mm),
    )
    dir_z = model.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0))
    solid = model.create_entity(
        "IfcExtrudedAreaSolid",
        SweptArea=prof,
        Position=model.create_entity(
            "IfcAxis2Placement3D",
            Location=model.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0)),
        ),
        ExtrudedDirection=dir_z,
        Depth=float(h_mm),
    )
    return model.create_entity(
        "IfcProductDefinitionShape",
        Representations=[
            model.create_entity(
                "IfcShapeRepresentation",
                ContextOfItems=body_ctx,
                RepresentationIdentifier="Body",
                RepresentationType="SweptSolid",
                Items=[solid],
            )
        ],
    )


def _extrude_circle_centred(model, body_ctx, radius_mm: float, length_mm: float):
    """Extrude a 2D circle (centred at origin) along +Z by length_mm."""
    pos = model.create_entity(
        "IfcAxis2Placement2D",
        Location=model.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0)),
    )
    prof = model.create_entity(
        "IfcCircleProfileDef",
        ProfileType="AREA",
        Position=pos,
        Radius=float(radius_mm),
    )
    dir_z = model.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0))
    solid = model.create_entity(
        "IfcExtrudedAreaSolid",
        SweptArea=prof,
        Position=model.create_entity(
            "IfcAxis2Placement3D",
            Location=model.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0)),
        ),
        ExtrudedDirection=dir_z,
        Depth=float(length_mm),
    )
    return model.create_entity(
        "IfcProductDefinitionShape",
        Representations=[
            model.create_entity(
                "IfcShapeRepresentation",
                ContextOfItems=body_ctx,
                RepresentationIdentifier="Body",
                RepresentationType="SweptSolid",
                Items=[solid],
            )
        ],
    )


def _segment_matrix_and_dims(seg: dict) -> Tuple[np.ndarray, float, float, float]:
    """Compute local placement matrix (in metres) and extrusion dims (XDim, YDim, Depth)
    so the local +Z axis aligns with the segment run axis."""
    x0, x1 = seg["x0"], seg["x1"]
    y0, y1 = seg["y0"], seg["y1"]
    z0, z1 = seg["z0"], seg["z1"]
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    cy = (y0 + y1) / 2.0
    cz = (z0 + z1) / 2.0
    cx = (x0 + x1) / 2.0

    m = np.eye(4, dtype=float)
    if seg["axis"] == "X":
        # Local +Z -> World +X, Local +X -> World -Z, Local +Y -> World +Y
        m[:3, 0] = [0.0, 0.0, -1.0]
        m[:3, 1] = [0.0, 1.0, 0.0]
        m[:3, 2] = [1.0, 0.0, 0.0]
        m[:3, 3] = [x0 / 1000.0, cy / 1000.0, cz / 1000.0]
        return m, dz, dy, dx
    elif seg["axis"] == "Y":
        # Local +Z -> World +Y, Local +X -> World +X, Local +Y -> World -Z
        m[:3, 0] = [1.0, 0.0, 0.0]
        m[:3, 1] = [0.0, 0.0, -1.0]
        m[:3, 2] = [0.0, 1.0, 0.0]
        m[:3, 3] = [cx / 1000.0, y0 / 1000.0, cz / 1000.0]
        return m, dx, dz, dy
    else:  # "Z"
        m[:3, 3] = [cx / 1000.0, cy / 1000.0, z0 / 1000.0]
        return m, dx, dy, dz


def _add_pset(model, product, name: str, props: Dict):
    pset = ifcopenshell.api.pset.add_pset(model, product=product, name=name)
    ifcopenshell.api.pset.edit_pset(model, pset=pset, properties=props)


# ---------------------------------------------------------------------------
# 5. MAIN MODEL BUILDER
# ---------------------------------------------------------------------------
def build_model(out_path: str) -> dict:
    racks, inrow_crahs, row_extents = build_hall_layout()
    segments = build_routes(row_extents)
    ceiling_sprinklers = _build_ceiling_sprinklers()

    model = ifcopenshell.api.project.create_file(version="IFC4")
    project = ifcopenshell.api.root.create_entity(model, ifc_class="IfcProject", name="Meridian Data Center — Data Hall 1")
    project.Description = "hall_seed000_d000 coordinated MEP model (MDC-2026-014 Rev 2, 2026-07-27)"
    ifcopenshell.api.unit.assign_unit(model, length={"is_metric": True, "raw": "MILLIMETERS"})

    ctx3d = ifcopenshell.api.context.add_context(model, context_type="Model")
    body_ctx = ifcopenshell.api.context.add_context(
        model,
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=ctx3d,
    )

    site = ifcopenshell.api.root.create_entity(model, ifc_class="IfcSite", name="Meridian Data Center Site")
    building = ifcopenshell.api.root.create_entity(model, ifc_class="IfcBuilding", name="Phase 1 Building")
    storey = ifcopenshell.api.root.create_entity(model, ifc_class="IfcBuildingStorey", name="Data Hall 1")
    storey.Elevation = 0.0

    ifcopenshell.api.aggregate.assign_object(model, products=[site], relating_object=project)
    ifcopenshell.api.aggregate.assign_object(model, products=[building], relating_object=site)
    ifcopenshell.api.aggregate.assign_object(model, products=[storey], relating_object=building)

    # Give spatial containers explicit origin placements
    for sp in (site, building, storey):
        ifcopenshell.api.geometry.edit_object_placement(model, product=sp, matrix=np.eye(4))

    # --- Access Floor Slab (z = [-35, 0]) ---
    slab = ifcopenshell.api.root.create_entity(
        model, ifc_class="IfcSlab", name="ACCESS-FLOOR", predefined_type="FLOOR"
    )
    slab.ObjectType = "AccessFloor"
    slab.Representation = _extrude_rect_centred(model, body_ctx, HALL_LENGTH_X, HALL_WIDTH_Y, ACCESS_FLOOR_THK)
    ifcopenshell.api.geometry.edit_object_placement(
        model, product=slab, matrix=_placement_matrix_m(HALL_LENGTH_X / 2.0, HALL_WIDTH_Y / 2.0, -ACCESS_FLOOR_THK)
    )
    ifcopenshell.api.spatial.assign_container(model, products=[slab], relating_structure=storey)
    _add_pset(model, slab, "Pset_DCM_AccessFloor", {
        "PanelThickness_mm": ACCESS_FLOOR_THK,
        "PlenumDepth_mm": 865.0,
        "UnderPanelClearance_mm": ACCESS_FLOOR_UNDER_CLEAR,
        "TileGrid_mm": 600.0,
        "TopOfSlabElevation_mm": SLAB_TOP_Z,
    })

    # --- Structural Columns (6) ---
    col_products = []
    for tag, cx, cy in COLUMN_CENTRES:
        col = ifcopenshell.api.root.create_entity(
            model, ifc_class="IfcColumn", name=tag, predefined_type="COLUMN"
        )
        col.ObjectType = "StructuralColumn"
        col.Representation = _extrude_rect_centred(model, body_ctx, COLUMN_SIZE, COLUMN_SIZE, SOFFIT_Z)
        ifcopenshell.api.geometry.edit_object_placement(
            model, product=col, matrix=_placement_matrix_m(cx, cy, 0.0)
        )
        col_products.append(col)
        _add_pset(model, col, "Pset_DCM_Column", {
            "Tag": tag,
            "Width_mm": COLUMN_SIZE,
            "Depth_mm": COLUMN_SIZE,
            "Height_mm": SOFFIT_Z,
        })
    ifcopenshell.api.spatial.assign_container(model, products=col_products, relating_structure=storey)

    # --- Racks (128: 119 C1 + 9 N1) ---
    rack_products = []
    for r in racks:
        elem = ifcopenshell.api.root.create_entity(
            model, ifc_class="IfcFurniture", name=r["tag"], predefined_type="USERDEFINED"
        )
        elem.ObjectType = "Rack"
        cx = (r["x0"] + r["x1"]) / 2.0
        cy = (r["y0"] + r["y1"]) / 2.0
        rot = 0.0 if r["facing"] == "NORTH" else math.pi
        elem.Representation = _extrude_rect_centred(model, body_ctx, r["w"], r["d"], r["h"])
        ifcopenshell.api.geometry.edit_object_placement(
            model, product=elem, matrix=_placement_matrix_m(cx, cy, 0.0, rot)
        )
        rack_products.append(elem)
        _add_pset(model, elem, "Pset_DCM_Rack", {
            "Tag": r["tag"],
            "Row": r["row"],
            "CabinetType": r["type"],
            "Width_mm": r["w"],
            "Depth_mm": r["d"],
            "Height_mm": r["h"],
            "RU": r["ru"],
            "FrontFaces": r["facing"],
            "Power_kW": r["kw"],
            "Load_kg": r["load_kg"],
        })
    ifcopenshell.api.spatial.assign_container(model, products=rack_products, relating_structure=storey)

    # --- CRAHs (4 perimeter + 18 in-row = 22) ---
    crah_products = []
    for tag, x0, y0 in PERIMETER_CRAHS:
        elem = ifcopenshell.api.root.create_entity(
            model, ifc_class="IfcUnitaryEquipment", name=tag, predefined_type="AIRCONDITIONINGUNIT"
        )
        elem.ObjectType = "CRAH"
        cx = x0 + PERIMETER_CRAH_W / 2.0
        cy = y0 + PERIMETER_CRAH_D / 2.0
        elem.Representation = _extrude_rect_centred(model, body_ctx, PERIMETER_CRAH_W, PERIMETER_CRAH_D, PERIMETER_CRAH_H)
        ifcopenshell.api.geometry.edit_object_placement(
            model, product=elem, matrix=_placement_matrix_m(cx, cy, 0.0, 0.0)
        )
        crah_products.append(elem)
        _add_pset(model, elem, "Pset_DCM_CRAH", {
            "Tag": tag,
            "Placement": "PERIMETER",
            "Width_mm": PERIMETER_CRAH_W,
            "Depth_mm": PERIMETER_CRAH_D,
            "Height_mm": PERIMETER_CRAH_H,
            "FrontFaces": "NORTH",
            "Capacity_kW": 100.0,
            "Airflow_m3h": 20000.0,
            "Service": "CHILLED WATER, DN100",
        })

    for c in inrow_crahs:
        elem = ifcopenshell.api.root.create_entity(
            model, ifc_class="IfcUnitaryEquipment", name=c["tag"], predefined_type="AIRCONDITIONINGUNIT"
        )
        elem.ObjectType = "CRAH"
        cx = (c["x0"] + c["x1"]) / 2.0
        cy = (c["y0"] + c["y1"]) / 2.0
        rot = 0.0 if c["facing"] == "NORTH" else math.pi
        elem.Representation = _extrude_rect_centred(model, body_ctx, c["w"], c["d"], c["h"])
        ifcopenshell.api.geometry.edit_object_placement(
            model, product=elem, matrix=_placement_matrix_m(cx, cy, 0.0, rot)
        )
        crah_products.append(elem)
        _add_pset(model, elem, "Pset_DCM_CRAH", {
            "Tag": c["tag"],
            "Row": c["row"],
            "Placement": "IN_ROW",
            "Width_mm": c["w"],
            "Depth_mm": c["d"],
            "Height_mm": c["h"],
            "FrontFaces": c["facing"],
            "Capacity_kW": c["capacity_kw"],
            "Airflow_m3h": c["airflow_m3h"],
            "Service": c["service"],
        })
    ifcopenshell.api.spatial.assign_container(model, products=crah_products, relating_structure=storey)

    # --- PDUs (6) ---
    pdu_products = []
    for tag, serves_row, x0, y0, facing in PDU_SPECS:
        elem = ifcopenshell.api.root.create_entity(
            model, ifc_class="IfcElectricDistributionBoard", name=tag, predefined_type="DISTRIBUTIONBOARD"
        )
        elem.ObjectType = "PDU"
        cx = x0 + PDU_W / 2.0
        cy = y0 + PDU_D / 2.0
        rot = 0.0 if facing == "NORTH" else math.pi
        elem.Representation = _extrude_rect_centred(model, body_ctx, PDU_W, PDU_D, PDU_H)
        ifcopenshell.api.geometry.edit_object_placement(
            model, product=elem, matrix=_placement_matrix_m(cx, cy, 0.0, rot)
        )
        pdu_products.append(elem)
        _add_pset(model, elem, "Pset_DCM_PDU", {
            "Tag": tag,
            "ServesRow": serves_row,
            "Width_mm": PDU_W,
            "Depth_mm": PDU_D,
            "Height_mm": PDU_H,
            "Rating_kVA": 225.0,
            "FrontFaces": facing,
            "WorkingSpace_mm": 900.0,
            "DedicatedSpaceAbove_mm": PDU_DEDICATED_CLEAR_H,
        })
    ifcopenshell.api.spatial.assign_container(model, products=pdu_products, relating_structure=storey)

    # --- Cold-Aisle Containment (4 roof panels + 8 end doors) ---
    cac_products = []
    for tag, aisle_y0, x_w, x_cw, x_ce, x_e in CONTAINMENT_ZONES:
        cy = aisle_y0 + CAC_DOOR_W / 2.0
        for side, sx0, sx1 in (("WEST", x_w, x_cw), ("EAST", x_ce, x_e)):
            roof = ifcopenshell.api.root.create_entity(
                model, ifc_class="IfcCovering", name=f"{tag}-ROOF-{side}", predefined_type="CEILING"
            )
            roof.ObjectType = "ContainmentRoof"
            roof.Representation = _extrude_rect_centred(model, body_ctx, sx1 - sx0, CAC_ROOF_W, CAC_ROOF_THK)
            ifcopenshell.api.geometry.edit_object_placement(
                model, product=roof, matrix=_placement_matrix_m((sx0 + sx1) / 2.0, cy, CAC_ROOF_BOTTOM_Z)
            )
            cac_products.append(roof)
            _add_pset(model, roof, "Pset_DCM_Containment", {
                "Tag": f"{tag}-ROOF-{side}",
                "Zone": tag,
                "Width_mm": CAC_ROOF_W,
                "Thickness_mm": CAC_ROOF_THK,
                "Underside_mm": CAC_ROOF_BOTTOM_Z,
            })

        door_positions = [
            ("W1", x_w - CAC_DOOR_THK / 2.0),
            ("W2", x_cw + CAC_DOOR_THK / 2.0),
            ("E1", x_ce - CAC_DOOR_THK / 2.0),
            ("E2", x_e + CAC_DOOR_THK / 2.0),
        ]
        for did, dx in door_positions:
            door = ifcopenshell.api.root.create_entity(
                model, ifc_class="IfcDoor", name=f"{tag}-DOOR-{did}", predefined_type="DOOR"
            )
            door.ObjectType = "ContainmentDoor"
            door.Representation = _extrude_rect_centred(model, body_ctx, CAC_DOOR_THK, CAC_DOOR_W, CAC_DOOR_H)
            ifcopenshell.api.geometry.edit_object_placement(
                model, product=door, matrix=_placement_matrix_m(dx, cy, 0.0)
            )
            cac_products.append(door)
            _add_pset(model, door, "Pset_DCM_Containment", {
                "Tag": f"{tag}-DOOR-{did}",
                "Zone": tag,
                "Thickness_mm": CAC_DOOR_THK,
                "Width_mm": CAC_DOOR_W,
                "Height_mm": CAC_DOOR_H,
            })
    ifcopenshell.api.spatial.assign_container(model, products=cac_products, relating_structure=storey)

    # --- Sprinkler Heads (63 ceiling + 16 in-aisle = 79) ---
    spk_products = []
    for tag, hx, hy, hz in ceiling_sprinklers:
        elem = ifcopenshell.api.root.create_entity(
            model, ifc_class="IfcFireSuppressionTerminal", name=tag, predefined_type="SPRINKLER"
        )
        elem.ObjectType = "CeilingSprinkler"
        elem.Representation = _extrude_circle_centred(model, body_ctx, 15.0, 25.4)
        ifcopenshell.api.geometry.edit_object_placement(
            model, product=elem, matrix=_placement_matrix_m(hx, hy, hz)
        )
        spk_products.append(elem)
        _add_pset(model, elem, "Pset_DCM_Sprinkler", {
            "Tag": tag,
            "Type": "PENDENT_CEILING",
            "DeflectorElevation_mm": hz,
            "StandoffClear_mm": SPRINKLER_STANDOFF,
        })

    in_aisle_idx = 1
    for tag, aisle_y0, *_ in CONTAINMENT_ZONES:
        hy = aisle_y0 + CAC_DOOR_W / 2.0
        for hx in IN_AISLE_X_POSITIONS:
            stag = f"SPK-A{in_aisle_idx:02d}"
            elem = ifcopenshell.api.root.create_entity(
                model, ifc_class="IfcFireSuppressionTerminal", name=stag, predefined_type="SPRINKLER"
            )
            elem.ObjectType = "InAisleSprinkler"
            elem.Representation = _extrude_circle_centred(model, body_ctx, 15.0, 110.0)
            ifcopenshell.api.geometry.edit_object_placement(
                model, product=elem, matrix=_placement_matrix_m(hx, hy, IN_AISLE_DEFLECTOR_Z)
            )
            spk_products.append(elem)
            _add_pset(model, elem, "Pset_DCM_Sprinkler", {
                "Tag": stag,
                "Type": "IN_AISLE",
                "Zone": tag,
                "DeflectorElevation_mm": IN_AISLE_DEFLECTOR_Z,
                "StandoffClear_mm": SPRINKLER_STANDOFF,
            })
            in_aisle_idx += 1
    ifcopenshell.api.spatial.assign_container(model, products=spk_products, relating_structure=storey)

    # --- MEP Service Segments (CT-1, BW-1, CHW-1) ---
    mep_products = []
    for seg in segments:
        mat, dim_x, dim_y, length = _segment_matrix_and_dims(seg)
        if seg["service"] == "CT-1":
            elem = ifcopenshell.api.root.create_entity(
                model, ifc_class="IfcCableCarrierSegment", name=seg["name"], predefined_type="CABLETRAYSEGMENT"
            )
            elem.ObjectType = "CableTray"
            elem.Representation = _extrude_rect_centred(model, body_ctx, dim_x, dim_y, length)
            ifcopenshell.api.geometry.edit_object_placement(model, product=elem, matrix=mat)
            _add_pset(model, elem, "Pset_DCM_CableTray", {
                "ServiceTag": "CT-1",
                "Width_mm": CT_W,
                "Height_mm": CT_H,
                "Tier": seg["tier"],
                "ElevationBottom_mm": seg["z0"],
                "ElevationTop_mm": seg["z1"],
                "ElevationCenter_mm": (seg["z0"] + seg["z1"]) / 2.0,
                "Length_mm": length,
                "ServesRow": seg["row"],
            })
        elif seg["service"] == "BW-1":
            elem = ifcopenshell.api.root.create_entity(
                model, ifc_class="IfcCableCarrierSegment", name=seg["name"], predefined_type="USERDEFINED"
            )
            elem.ObjectType = "Busway"
            elem.Representation = _extrude_rect_centred(model, body_ctx, dim_x, dim_y, length)
            ifcopenshell.api.geometry.edit_object_placement(model, product=elem, matrix=mat)
            _add_pset(model, elem, "Pset_DCM_Busway", {
                "ServiceTag": "BW-1",
                "Width_mm": BW_W,
                "Height_mm": BW_H,
                "Tier": seg["tier"],
                "ElevationBottom_mm": seg["z0"],
                "ElevationTop_mm": seg["z1"],
                "ElevationCenter_mm": (seg["z0"] + seg["z1"]) / 2.0,
                "Length_mm": length,
                "ServesRow": seg["row"],
                "MaxSupportSpacing_mm": 1500.0,
            })
        else:  # CHW-1
            elem = ifcopenshell.api.root.create_entity(
                model, ifc_class="IfcPipeSegment", name=seg["name"], predefined_type="RIGIDSEGMENT"
            )
            elem.ObjectType = "ChilledWaterPipe"
            elem.Representation = _extrude_circle_centred(model, body_ctx, CHW_INSUL_RADIUS, length)
            ifcopenshell.api.geometry.edit_object_placement(model, product=elem, matrix=mat)
            _add_pset(model, elem, "Pset_DCM_Pipe", {
                "ServiceTag": "CHW-1",
                "NominalSize": "DN100",
                "BareOuterDiameter_mm": CHW_BARE_OD,
                "InsulationThickness_mm": (CHW_INSUL_OD - CHW_BARE_OD) / 2.0,
                "InsulatedOuterDiameter_mm": CHW_INSUL_OD,
                "Tier": seg["tier"],
                "ElevationBottom_mm": seg["z0"],
                "ElevationTop_mm": seg["z1"],
                "ElevationCenter_mm": (seg["z0"] + seg["z1"]) / 2.0,
                "Length_mm": length,
                "ServesRow": seg["row"],
            })
        mep_products.append(elem)
    ifcopenshell.api.spatial.assign_container(model, products=mep_products, relating_structure=storey)

    # Ensure output directory exists and write IFC4
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    model.write(out_path)

    return {
        "out_path": out_path,
        "counts": {
            "racks": len(racks),
            "c1_racks": sum(1 for r in racks if r["type"] == "C1"),
            "n1_racks": sum(1 for r in racks if r["type"] == "N1"),
            "columns": len(COLUMN_CENTRES),
            "perimeter_crahs": len(PERIMETER_CRAHS),
            "inrow_crahs": len(inrow_crahs),
            "pdus": len(PDU_SPECS),
            "containment_elements": len(cac_products),
            "ceiling_sprinklers": len(ceiling_sprinklers),
            "in_aisle_sprinklers": len(spk_products) - len(ceiling_sprinklers),
            "mep_segments": len(segments),
        },
        "segments": segments,
        "row_extents": row_extents,
    }


if __name__ == "__main__":
    default_out = str(Path(__file__).resolve().parent / "model.ifc")
    target = sys.argv[1] if len(sys.argv) > 1 else default_out
    summary = build_model(target)
    print(f"Wrote IFC4 model to {summary['out_path']}")
    print("Element counts:", json.dumps(summary["counts"], indent=2))
