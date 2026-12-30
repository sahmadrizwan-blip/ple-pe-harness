#!/usr/bin/env python3
"""First-principles hydraulic, geometric, and storage verification for
Desert Sage Ranch Phase 3 (Job No. 2201-03) — Emergency Spillway Check (Comment G-4).

No intermediate rounding is performed; full IEEE-754 double precision is retained
throughout all calculations. Display formatting rounds only at output presentation.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

# ---------------------------------------------------------------------------
# PHYSICAL CONSTANTS (U.S. customary units)
# ---------------------------------------------------------------------------
G = 32.174  # gravitational acceleration, ft/s^2 (note: HGL workbook uses 32.2 ft/s^2)
G_HGL = 32.2  # ft/s^2 as cited in DSR_Ph3_StormDrain_HGL.xlsx, Junction Losses tab
SQFT_PER_ACRE = 43560.0  # ft^2 / ac
CFS_HR_TO_ACFT = 3600.0 / SQFT_PER_ACRE  # ac-ft per (cfs*hr)

# ---------------------------------------------------------------------------
# RECORDED INPUTS (with exact source citations)
# ---------------------------------------------------------------------------
# Sheet C-6 / C-9, DSR_Ph3_Improvement_Plans_C1-C9.pdf (rev. blank, 08/21/2026)
ELEV_BASIN_BOTTOM_FT = 2851.00       # NAVD 88, Sheet C-6 & C-9
ELEV_100YR_WSEL_FT = 2857.91         # NAVD 88, Sheet C-6, C-9, MDS App. D-2
ELEV_SPILLWAY_CREST_FT = 2858.50     # NAVD 88, Sheet C-6, C-9, MDS App. D-2
ELEV_TOP_OF_BERM_FT = 2859.20        # NAVD 88, Sheet C-6, C-9, MDS App. D-2
ELEV_APRON_TOE_GRADE_FT = 2853.00    # NAVD 88, Sheet C-9 Detail — Emergency Spillway

WEIR_LENGTH_L_FT = 20.0              # ft along berm (perpendicular to flow), Sheet C-9
WEIR_BREADTH_B_FT = 6.0              # ft in direction of flow, Sheet C-9
APRON_LENGTH_FLOW_FT = 15.0          # ft in direction of flow, Sheet C-9
APRON_WIDTH_FT = 20.0                # ft perpendicular to flow, Sheet C-9
RIPRAP_D50_IN = 12.0                 # inches, grouted rip-rap, Sheet C-9
RIPRAP_D50_FT = RIPRAP_D50_IN / 12.0 # ft
EXT_BERM_SLOPE_H_PER_V = 3.0         # 3H:1V exterior berm slope, Sheet C-6
INT_BERM_SLOPE_H_PER_V = 4.0         # 4H:1V interior side slope, Sheet C-6 & C-9
MIN_FREEBOARD_CCRFCD_FT = 1.00       # ft, Sheet C-9 Basin Notes & Ph2 Comment G-3

# Stated text claims on Sheet C-9 (for conflict audit)
C9_DETAIL_STATED_CREST_ABOVE_WSEL_FT = 0.71  # Sheet C-9 p. 17, Emergency Spillway detail
C9_NOTES_STATED_CREST_ABOVE_WSEL_FT = 0.60   # Sheet C-9 p. 18, Basin Notes
C9_NOTES_STATED_CREST_BELOW_BERM_FT = 0.70   # Sheet C-9 p. 18, Basin Notes
C9_NOTES_STATED_FREEBOARD_FT = 1.29          # Sheet C-9 p. 18, Basin Notes

# Storage Summary Table, Sheet C-9 p. 16 (elevation ft, area sf, reported inc ac-ft, reported cum ac-ft)
STORAGE_TABLE_C9 = [
    (2851.00, 29450.0, None, 0.00),
    (2852.00, 32380.0, 0.71, 0.71),
    (2853.00, 35420.0, 0.78, 1.49),
    (2854.00, 38600.0, 0.85, 2.34),
    (2855.00, 41910.0, 0.92, 3.26),
    (2856.00, 45340.0, 1.00, 4.26),
    (2857.00, 48900.0, 1.08, 5.34),
    (2857.91, 52250.0, 1.06, 6.40),
    (2858.50, 54480.0, 0.72, 7.12),
    (2859.20, 57180.0, 0.90, 8.02),
]

# Hydrologic / detention records
MDS_PH3_AREA_AC = 40.0               # DSR_Master_Drainage_Study.pdf Table 4-1 (Rev. 1, 02/2022)
MDS_PH3_IMPERV_PCT = 42.0            # %
MDS_PH3_ALLOC_ACFT = 6.40            # ac-ft, Table 4-1 & FCD Acceptance Letter 02/28/2022
MDS_PH3_SUM_Q100_CFS = 96.8          # cfs, App. C-2 (100-yr, 6-hr)
MDS_PH3_ROUTED_INFLOW_CFS = 88.4     # cfs, App. C-2 & D-1 (100-yr, 6-hr)
MDS_PH3_OUTFLOW_AT_WSEL_CFS = 27.9   # cfs at 2,857.91 ft, App. D-1 & D-2
MDS_PH3_OUTFLOW_AT_CREST_CFS = 41.5  # cfs at 2,858.50 ft, App. D-2
MDS_SHARED_OUTFALL_CAP_CFS = 78.0    # cfs, full 140-ac site, MDS Section 5 & FCD letter
MDS_RAIN_100_6HR_IN = 2.38           # in., MDS App. A
MDS_RAIN_100_24HR_IN = 3.18          # in., MDS App. A

# Preliminary Detention Calc, DSR_Ph3_Detention_Calc_prelim.xlsx (09/25/2026)
PRELIM_ONSITE_AREA_AC = 40.0         # ac, Inputs R29
PRELIM_OFFSITE_AREA_AC = 26.5        # ac from north, Detention Sizing R7
PRELIM_COMPOSITE_AREA_AC = PRELIM_ONSITE_AREA_AC + PRELIM_OFFSITE_AREA_AC
PRELIM_IMPERV_PCT = 65.0             # %, Inputs R30
PRELIM_RAIN_100_6HR_IN = 2.42        # in., Inputs R25
PRELIM_RAIN_100_24HR_IN = 3.18       # in., Inputs R26
PRELIM_INFLOW_PEAK_CFS = 32.1        # cfs, 100-yr 24-hr composite, Detention Sizing R9
PRELIM_RELEASE_CFS = 6.0             # cfs, Detention Sizing R15
PRELIM_REQ_STORAGE_ACFT = 8.1        # ac-ft, Detention Sizing R41
PRELIM_INFLOW_VOL_ACFT = 12.5        # ac-ft, Detention Sizing R11

# Line B / S-14 / S-15 values, DSR_Ph3_StormDrain_HGL.xlsx (07/2026)
S14_RIM_FT = 2872.10
S14_INV_OUT_FT = 2856.36
S14_HGL_FT = 2858.13
S15_TOP_BERM_FT = 2859.20
S15_INV_FT = 2852.50
S15_SENSITIVITY_TW_FT = 2858.50


def run_analysis() -> dict:
    # 1. Exact elevation differences
    crest_above_wsel = ELEV_SPILLWAY_CREST_FT - ELEV_100YR_WSEL_FT
    berm_above_crest = ELEV_TOP_OF_BERM_FT - ELEV_SPILLWAY_CREST_FT
    berm_above_wsel = ELEV_TOP_OF_BERM_FT - ELEV_100YR_WSEL_FT
    basin_depth_to_wsel = ELEV_100YR_WSEL_FT - ELEV_BASIN_BOTTOM_FT
    basin_depth_to_berm = ELEV_TOP_OF_BERM_FT - ELEV_BASIN_BOTTOM_FT
    drop_crest_to_toe = ELEV_SPILLWAY_CREST_FT - ELEV_APRON_TOE_GRADE_FT
    drop_berm_to_toe = ELEV_TOP_OF_BERM_FT - ELEV_APRON_TOE_GRADE_FT

    elev_checks = {
        "crest_above_wsel_exact_ft": crest_above_wsel,
        "c9_detail_stated_ft": C9_DETAIL_STATED_CREST_ABOVE_WSEL_FT,
        "c9_detail_error_ft": C9_DETAIL_STATED_CREST_ABOVE_WSEL_FT - crest_above_wsel,
        "c9_notes_stated_ft": C9_NOTES_STATED_CREST_ABOVE_WSEL_FT,
        "c9_notes_error_ft": C9_NOTES_STATED_CREST_ABOVE_WSEL_FT - crest_above_wsel,
        "berm_above_crest_exact_ft": berm_above_crest,
        "berm_above_wsel_exact_ft": berm_above_wsel,
        "basin_depth_to_wsel_ft": basin_depth_to_wsel,
        "basin_depth_to_berm_ft": basin_depth_to_berm,
        "drop_crest_to_toe_ft": drop_crest_to_toe,
        "drop_berm_to_toe_ft": drop_berm_to_toe,
        "horiz_run_ext_slope_from_crest_ft": drop_crest_to_toe * EXT_BERM_SLOPE_H_PER_V,
        "horiz_run_ext_slope_from_berm_ft": drop_berm_to_toe * EXT_BERM_SLOPE_H_PER_V,
        "apron_length_minus_crest_slope_run_ft": APRON_LENGTH_FLOW_FT - (drop_crest_to_toe * EXT_BERM_SLOPE_H_PER_V),
    }

    # 2. Average-end-area verification of Sheet C-9 Storage Summary Table
    storage_rows = []
    cum_exact = 0.0
    for idx, (elev, area, rep_inc, rep_cum) in enumerate(STORAGE_TABLE_C9):
        if idx == 0:
            storage_rows.append({
                "elev_ft": elev,
                "area_sf": area,
                "inc_exact_acft": 0.0,
                "inc_reported_acft": None,
                "cum_exact_acft": 0.0,
                "cum_reported_acft": rep_cum,
                "cum_diff_acft": 0.0,
            })
        else:
            prev_elev, prev_area, _, _ = STORAGE_TABLE_C9[idx - 1]
            dh = elev - prev_elev
            inc_exact = 0.5 * (prev_area + area) * dh / SQFT_PER_ACRE
            cum_exact += inc_exact
            storage_rows.append({
                "elev_ft": elev,
                "area_sf": area,
                "dh_ft": dh,
                "inc_exact_acft": inc_exact,
                "inc_reported_acft": rep_inc,
                "inc_diff_acft": inc_exact - rep_inc,
                "cum_exact_acft": cum_exact,
                "cum_reported_acft": rep_cum,
                "cum_diff_acft": cum_exact - rep_cum,
            })

    # 3. Broad-crested weir capacity checks: Q = Cw * L * H^(3/2)
    cw_cases = {
        "Cw_2.60_rough_ACB_conservative": 2.60,
        "Cw_2.70_broad_crested_typical": 2.70,
        "Cw_2.80_broad_crested_mid": 2.80,
        "Cw_3.00_standard_broad_crested": 3.00,
        "Cw_3.087_theoretical_ideal": 3.087,
    }

    h_max_zero_fb = berm_above_crest  # 0.70 ft (WSEL right at top of berm 2,859.20 ft)
    weir_at_h_max = {}
    for label, cw in cw_cases.items():
        q_cap = cw * WEIR_LENGTH_L_FT * (h_max_zero_fb ** 1.5)
        unit_q = q_cap / WEIR_LENGTH_L_FT
        # Critical depth on broad-crested weir: yc = (q^2 / g)^(1/3)
        yc = (unit_q ** 2 / G) ** (1.0 / 3.0)
        vc = unit_q / yc
        ec = yc + (vc ** 2) / (2.0 * G)
        fr_crest = vc / math.sqrt(G * yc)
        # Frictionless upper-bound toe velocity from weir crest energy to apron toe (2,853.00 ft)
        delta_e_toe = (ELEV_SPILLWAY_CREST_FT + ec) - ELEV_APRON_TOE_GRADE_FT
        v_toe_ideal = math.sqrt(2.0 * G * delta_e_toe)
        y_toe_ideal = unit_q / v_toe_ideal
        fr_toe_ideal = v_toe_ideal / math.sqrt(G * y_toe_ideal)
        # Isbash / riprap stability check for D50 (simplified: V_allow ~ C_isbash * sqrt(2*g*(SG-1)*D50))
        # Using SG = 2.65, loose riprap Isbash low-turbulence C=1.20, high-turbulence C=0.86
        sg = 2.65
        v_isbash_high = 0.86 * math.sqrt(2.0 * G * (sg - 1.0) * RIPRAP_D50_FT)
        v_isbash_low = 1.20 * math.sqrt(2.0 * G * (sg - 1.0) * RIPRAP_D50_FT)
        weir_at_h_max[label] = {
            "Cw": cw,
            "H_ft": h_max_zero_fb,
            "Q_cfs": q_cap,
            "pct_of_MDS_88_4_cfs": 100.0 * q_cap / MDS_PH3_ROUTED_INFLOW_CFS,
            "deficit_vs_MDS_88_4_cfs": MDS_PH3_ROUTED_INFLOW_CFS - q_cap,
            "pct_of_prelim_32_1_cfs": 100.0 * q_cap / PRELIM_INFLOW_PEAK_CFS,
            "unit_q_cfs_per_ft": unit_q,
            "yc_ft": yc,
            "Vc_fps": vc,
            "Ec_ft": ec,
            "Fr_crest": fr_crest,
            "head_to_breadth_ratio_H_over_B": h_max_zero_fb / WEIR_BREADTH_B_FT,
            "V_toe_frictionless_fps": v_toe_ideal,
            "y_toe_frictionless_ft": y_toe_ideal,
            "Fr_toe_frictionless": fr_toe_ideal,
            "V_isbash_high_turb_loose_D50_12in_fps": v_isbash_high,
            "V_isbash_low_turb_loose_D50_12in_fps": v_isbash_low,
            "note_riprap": "Grouted rip-rap resists higher velocity than loose rip-rap, but ungrouted/cracked toe stability requires thickness, cutoff wall, and filter details not shown on C-9.",
        }

    # Required crest length L and required head H for key reference flows
    ref_flows = {
        "MDS_App_D2_outflow_at_WSEL_2857_91": MDS_PH3_OUTFLOW_AT_WSEL_CFS,
        "PRELIM_0925_composite_inflow_100yr24hr": PRELIM_INFLOW_PEAK_CFS,
        "MDS_App_D2_outflow_at_crest_2858_50": MDS_PH3_OUTFLOW_AT_CREST_CFS,
        "MDS_shared_outfall_cap_140ac": MDS_SHARED_OUTFALL_CAP_CFS,
        "MDS_Ph3_routed_peak_inflow_100yr6hr": MDS_PH3_ROUTED_INFLOW_CFS,
        "MDS_Ph3_sum_subbasin_Q100": MDS_PH3_SUM_Q100_CFS,
    }
    sizing_checks = {}
    for flow_name, q_cfs in ref_flows.items():
        per_cw = {}
        for cw in (2.60, 3.00, 3.087):
            h_req_L20 = (q_cfs / (cw * WEIR_LENGTH_L_FT)) ** (2.0 / 3.0)
            wsel_L20 = ELEV_SPILLWAY_CREST_FT + h_req_L20
            freeboard_L20 = ELEV_TOP_OF_BERM_FT - wsel_L20
            l_req_h070 = q_cfs / (cw * (0.70 ** 1.5))
            l_req_h050 = q_cfs / (cw * (0.50 ** 1.5))
            per_cw[f"Cw_{cw:.3f}"] = {
                "H_req_at_L20_ft": h_req_L20,
                "WSEL_at_L20_ft": wsel_L20,
                "freeboard_below_berm_ft": freeboard_L20,
                "overtops_berm": freeboard_L20 < 0.0,
                "L_req_at_H070_zero_fb_ft": l_req_h070,
                "L_req_at_H050_ft": l_req_h050,
            }
        sizing_checks[flow_name] = {"Q_cfs": q_cfs, "cases": per_cw}

    # 4. Storage comparisons vs accepted MDS & prelim detention calc
    c9_vol_at_wsel = storage_rows[7]["cum_exact_acft"]
    c9_vol_at_crest = storage_rows[8]["cum_exact_acft"]
    c9_vol_at_berm = storage_rows[9]["cum_exact_acft"]
    storage_comparison = {
        "MDS_alloc_acft": MDS_PH3_ALLOC_ACFT,
        "C9_exact_at_2857_91_acft": c9_vol_at_wsel,
        "C9_exact_at_2858_50_crest_acft": c9_vol_at_crest,
        "C9_exact_at_2859_20_berm_acft": c9_vol_at_berm,
        "prelim_req_storage_acft": PRELIM_REQ_STORAGE_ACFT,
        "prelim_minus_MDS_alloc_acft": PRELIM_REQ_STORAGE_ACFT - MDS_PH3_ALLOC_ACFT,
        "prelim_minus_MDS_pct": 100.0 * (PRELIM_REQ_STORAGE_ACFT - MDS_PH3_ALLOC_ACFT) / MDS_PH3_ALLOC_ACFT,
        "prelim_minus_crest_vol_acft": PRELIM_REQ_STORAGE_ACFT - c9_vol_at_crest,
        "prelim_minus_berm_vol_acft": PRELIM_REQ_STORAGE_ACFT - c9_vol_at_berm,
        "imperv_diff_pct_pts": PRELIM_IMPERV_PCT - MDS_PH3_IMPERV_PCT,
        "imperv_rel_increase_pct": 100.0 * (PRELIM_IMPERV_PCT - MDS_PH3_IMPERV_PCT) / MDS_PH3_IMPERV_PCT,
        "area_diff_ac": PRELIM_COMPOSITE_AREA_AC - MDS_PH3_AREA_AC,
        "area_rel_increase_pct": 100.0 * (PRELIM_COMPOSITE_AREA_AC - MDS_PH3_AREA_AC) / MDS_PH3_AREA_AC,
        "rain_100_6hr_diff_in": PRELIM_RAIN_100_6HR_IN - MDS_RAIN_100_6HR_IN,
        "rain_100_6hr_rel_pct": 100.0 * (PRELIM_RAIN_100_6HR_IN - MDS_RAIN_100_6HR_IN) / MDS_RAIN_100_6HR_IN,
    }

    # 5. Tailwater premise check at S-15 / S-14
    tailwater_check = {
        "S15_design_tw_ft": ELEV_100YR_WSEL_FT,
        "S15_HGL_sensitivity_assumed_tw_ft": S15_SENSITIVITY_TW_FT,
        "S15_top_of_berm_tw_ft": S15_TOP_BERM_FT,
        "additional_tw_above_sensitivity_ft": S15_TOP_BERM_FT - S15_SENSITIVITY_TW_FT,
        "additional_tw_above_design_wsel_ft": S15_TOP_BERM_FT - ELEV_100YR_WSEL_FT,
        "S14_HGL_minus_design_tw_ft": S14_HGL_FT - ELEV_100YR_WSEL_FT,
        "S14_HGL_below_crest_ft": S14_HGL_FT - ELEV_SPILLWAY_CREST_FT,
        "S14_HGL_below_berm_ft": S14_HGL_FT - S15_TOP_BERM_FT,
        "S14_rim_minus_berm_ft": S14_RIM_FT - S15_TOP_BERM_FT,
    }

    results = {
        "elevation_checks": elev_checks,
        "storage_table_verification": storage_rows,
        "weir_capacity_at_H_0_70_ft": weir_at_h_max,
        "weir_sizing_checks": sizing_checks,
        "storage_comparison": storage_comparison,
        "tailwater_check": tailwater_check,
    }
    return results


def main() -> None:
    res = run_analysis()
    out_path = Path("/tmp/spillway_results.json")
    out_path.write_text(json.dumps(res, indent=2))

    ec = res["elevation_checks"]
    print("=== ELEVATION & GEOMETRY CHECKS ===")
    print(f"Spillway crest - 100-yr WSEL (exact): {ec['crest_above_wsel_exact_ft']:.6f} ft (2,858.50 - 2,857.91)")
    print(f"  vs. C-9 Detail claim: {ec['c9_detail_stated_ft']:.2f} ft (error = {ec['c9_detail_error_ft']:+.6f} ft)")
    print(f"  vs. C-9 Basin Notes claim: {ec['c9_notes_stated_ft']:.2f} ft (error = {ec['c9_notes_error_ft']:+.6f} ft)")
    print(f"Top of berm - Spillway crest (exact): {ec['berm_above_crest_exact_ft']:.6f} ft (2,859.20 - 2,858.50)")
    print(f"Top of berm - 100-yr WSEL (exact):    {ec['berm_above_wsel_exact_ft']:.6f} ft (2,859.20 - 2,857.91)")
    print(f"Drop crest to apron toe grade:        {ec['drop_crest_to_toe_ft']:.6f} ft (2,858.50 - 2,853.00)")
    print(f"Drop top of berm to apron toe grade:  {ec['drop_berm_to_toe_ft']:.6f} ft (2,859.20 - 2,853.00)")
    print(f"3H:1V horizontal run from crest:      {ec['horiz_run_ext_slope_from_crest_ft']:.6f} ft (vs. 15.00 ft apron)")
    print(f"3H:1V horizontal run from berm top:   {ec['horiz_run_ext_slope_from_berm_ft']:.6f} ft")

    print("\n=== STORAGE TABLE VERIFICATION (AVERAGE-END-AREA) ===")
    for row in res["storage_table_verification"]:
        if row["inc_reported_acft"] is None:
            print(f"  {row['elev_ft']:8.2f} ft | {row['area_sf']:8.0f} sf | inc =    ---   | cum_exact = {row['cum_exact_acft']:.6f} | rep = {row['cum_reported_acft']:.2f}")
        else:
            print(f"  {row['elev_ft']:8.2f} ft | {row['area_sf']:8.0f} sf | inc_exact = {row['inc_exact_acft']:.6f} (rep {row['inc_reported_acft']:.2f}, diff {row['inc_diff_acft']:+.6f}) | cum_exact = {row['cum_exact_acft']:.6f} (rep {row['cum_reported_acft']:.2f}, diff {row['cum_diff_acft']:+.6f})")

    print("\n=== BROAD-CRESTED WEIR AT H = 0.70 ft (TOP OF BERM, 0.00 ft FREEBOARD) ===")
    for k, v in res["weir_capacity_at_H_0_70_ft"].items():
        print(f"  {k}: Q = {v['Q_cfs']:.4f} cfs ({v['pct_of_MDS_88_4_cfs']:.2f}% of 88.4 cfs), yc = {v['yc_ft']:.4f} ft, Vc = {v['Vc_fps']:.4f} fps, V_toe_ideal = {v['V_toe_frictionless_fps']:.4f} fps, H/B = {v['head_to_breadth_ratio_H_over_B']:.4f}")

    print("\n=== WEIR SIZING FOR REFERENCE FLOWS ===")
    for fn, blk in res["weir_sizing_checks"].items():
        c26 = blk["cases"]["Cw_2.600"]
        c30 = blk["cases"]["Cw_3.000"]
        print(f"  {fn} ({blk['Q_cfs']:.1f} cfs):")
        print(f"    Cw=2.60: H_req(L=20)={c26['H_req_at_L20_ft']:.4f} ft (WSEL={c26['WSEL_at_L20_ft']:.4f} ft, fb={c26['freeboard_below_berm_ft']:+.4f} ft), L_req(H=0.70)={c26['L_req_at_H070_zero_fb_ft']:.2f} ft, L_req(H=0.50)={c26['L_req_at_H050_ft']:.2f} ft")
        print(f"    Cw=3.00: H_req(L=20)={c30['H_req_at_L20_ft']:.4f} ft (WSEL={c30['WSEL_at_L20_ft']:.4f} ft, fb={c30['freeboard_below_berm_ft']:+.4f} ft), L_req(H=0.70)={c30['L_req_at_H070_zero_fb_ft']:.2f} ft, L_req(H=0.50)={c30['L_req_at_H050_ft']:.2f} ft")

    sc = res["storage_comparison"]
    print("\n=== STORAGE COMPARISON ===")
    print(f"  MDS accepted allocation: {sc['MDS_alloc_acft']:.2f} ac-ft")
    print(f"  C-9 exact at 2,857.91:   {sc['C9_exact_at_2857_91_acft']:.6f} ac-ft")
    print(f"  C-9 exact at 2,858.50:   {sc['C9_exact_at_2858_50_crest_acft']:.6f} ac-ft")
    print(f"  C-9 exact at 2,859.20:   {sc['C9_exact_at_2859_20_berm_acft']:.6f} ac-ft")
    print(f"  Prelim 09/25/2026 req:   {sc['prelim_req_storage_acft']:.2f} ac-ft (exceeds MDS by {sc['prelim_minus_MDS_alloc_acft']:+.2f} ac-ft / {sc['prelim_minus_MDS_pct']:+.2f}%)")
    print(f"  Prelim minus crest vol:  {sc['prelim_minus_crest_vol_acft']:+.6f} ac-ft")
    print(f"  Prelim minus berm vol:   {sc['prelim_minus_berm_vol_acft']:+.6f} ac-ft")
    print(f"\nSaved full JSON results to {out_path}")


if __name__ == "__main__":
    main()
