#!/usr/bin/env python3
"""
First-Principles LES Mesh Resolution & Ambient-Property Verification Script
Project: CFDME-2025-041 — Ocotillo Additive Structures WUI Wildfire, Phase 1
Governing Standards:
  - CFDME_QA_Verification_Standard_rev3.pdf (Effective 07/01/2025)
  - CFDME_Modeling_Standards_Fire_rev4.pdf (Effective 08/15/2025)
  - CFDME_Units_SOP_rev2.pdf (Effective 04/01/2025)

All internal calculations strictly in SI units.
"""

import math
from dataclasses import dataclass


@dataclass
class GridCase:
    name: str
    dx_bg_m: float
    extra_levels: int
    cells_total: int
    fire_zone_cells: int
    checkmesh_min_vol_m3: float
    checkmesh_max_vol_m3: float
    checkmesh_min_face_m2: float
    checkmesh_max_face_m2: float
    T_peak_K: float
    Uz_peak_ms: float
    puff_period_s: float


def compute_dstar(Q_W: float, rho_kgm3: float, cp_JkgK: float, T_K: float, g_ms2: float = 9.81) -> float:
    """Characteristic plume diameter D* = (Q / (rho_inf * cp * T_inf * sqrt(g)))^(2/5)."""
    return (Q_W / (rho_kgm3 * cp_JkgK * T_K * math.sqrt(g_ms2))) ** (2.0 / 5.0)


def main() -> None:
    print("=" * 78)
    print("CFDME-2025-041 — LES MESH RESOLUTION FIRST-PRINCIPLES CALCULATION")
    print("=" * 78)

    # 1. Fire source chain (Scoping Memo §3 & §5.1, Phase 1 Report rev B §5.2)
    w_fuel_kgm2 = 0.6           # dry fuel load [kg/m^2]
    h_comb_Jkg = 18_600_000.0   # low heat of combustion [J/kg] (18,600 kJ/kg)
    R_spread_ms = 0.9           # Rothermel rate of spread [m/s]
    L_seg_m = 3.0               # LES sub-domain fire-front segment [m]

    I_byram_exact_Wm = h_comb_Jkg * w_fuel_kgm2 * R_spread_ms
    I_byram_reported_Wm = 10_040_000.0  # reported as 10,040 kW/m
    Q_exact_W = I_byram_exact_Wm * L_seg_m
    Q_from_reported_I_W = I_byram_reported_Wm * L_seg_m
    Q_reported_W = 30.1e6       # reported as 30.1 MW

    # Wind-tilted Byram flame length [m]: L = 0.0775 * (I [kW/m])^0.46
    L_byram_m = 0.0775 * (I_byram_reported_Wm / 1000.0) ** 0.46
    # Cetegen-Ahmed puffing frequency [Hz] & period [s]
    f_puff_Hz = 1.5 * (L_seg_m ** -0.5)
    T_puff_s = 1.0 / f_puff_Hz

    print("\n--- 1. Fire Source & Plume Dynamics ---")
    print(f"I_byram (exact h*w*R)        = {I_byram_exact_Wm/1e3:,.2f} kW/m  (reported: {I_byram_reported_Wm/1e3:,.0f} kW/m)")
    print(f"Q_dot (exact I*L_seg)        = {Q_exact_W/1e6:.4f} MW")
    print(f"Q_dot (from 10,040 kW/m * 3) = {Q_from_reported_I_W/1e6:.4f} MW  (reported: {Q_reported_W/1e6:.1f} MW)")
    print(f"Byram wind-tilted L_flame    = {L_byram_m:.2f} m  (reported: 5.4 m)")
    print(f"Cetegen-Ahmed f_puff         = {f_puff_Hz:.4f} Hz  (reported: 0.87 Hz)")
    print(f"Cetegen-Ahmed T_puff         = {T_puff_s:.4f} s   (reported: 1.15 s)")

    # 2. Characteristic plume diameter D* — Report Standard-Atmosphere Basis
    g = 9.81          # m/s^2
    R_air = 287.058   # J/(kg·K), dry air specific gas constant
    cp_std = 1005.0   # J/(kg·K)
    rho_std = 1.204   # kg/m^3 (standard sea-level 20 degC)
    T_std_K = 293.15  # K (20.0 degC)
    P_std_Pa = 101_325.0  # Pa

    Dstar_std = compute_dstar(Q_reported_W, rho_std, cp_std, T_std_K, g)
    Dstar_exactQ = compute_dstar(Q_exact_W, rho_std, cp_std, T_std_K, g)
    Dstar_reported = 3.76  # m (reported in Scoping Memo §5.1, Report App C, study file)

    print("\n--- 2. Characteristic Plume Diameter D* (Report Standard Atmosphere) ---")
    print(f"P_std = {P_std_Pa:,.0f} Pa, T_std = {T_std_K:.2f} K (20.0 degC), rho_std = {rho_std:.3f} kg/m^3")
    print(f"Ideal-gas check rho = P/(R*T)= {P_std_Pa/(R_air*T_std_K):.4f} kg/m^3")
    print(f"D* (Q = 30.1 MW, exact)      = {Dstar_std:.4f} m  (reported: {Dstar_reported:.2f} m)")
    print(f"D* (Q = {Q_exact_W/1e6:.4f} MW)        = {Dstar_exactQ:.4f} m")
    print(f"Pope probe height 0.75 * D*  = {0.75 * Dstar_reported:.3f} m (from D*=3.76 m)  /  {0.75 * Dstar_std:.3f} m (unrounded)")

    # 3. Three-Grid Study Cell Size Verification (checkMesh cross-check)
    grids = [
        GridCase("Coarse", 1.0, 2, 1_410_240,   156_800, 0.01541,  1.0102,  0.0619,  1.0034, 1420.0, 12.8, 1.14),
        GridCase("Medium", 0.7, 2, 4_023_680,   458_080, 0.00528,  0.3439,  0.0303,  0.4914, 1487.0, 11.2, 1.15),
        GridCase("Fine",   0.5, 2, 11_196_000, 1_256_640, 0.001936, 0.1256, 0.01547, 0.2508, 1461.0, 12.4, 1.15),
    ]

    print("\n--- 3. Three-Grid Study: Background vs. Actual Fire-Region Cell Size ---")
    print(f"{'Grid':<7} {'dx_bg':>6} {'dx_fire':>8} {'dx_fire^3':>10} {'MinVol':>10} {'Ratio':>7} {'D*/dx_bg':>9} {'Band?':>7} {'D*/dx_fire':>11} {'Band?':>7} {'ZoneVol':>9}")
    print("-" * 102)
    for gr in grids:
        dx_fire = gr.dx_bg_m / (2 ** gr.extra_levels)
        vol_calc = dx_fire ** 3
        vol_ratio = gr.checkmesh_min_vol_m3 / vol_calc
        idx_bg = Dstar_reported / gr.dx_bg_m
        idx_fire = Dstar_reported / dx_fire
        band_bg = "MET" if 5.0 <= idx_bg <= 10.0 else "NOT MET"
        band_fire = "MET" if 5.0 <= idx_fire <= 10.0 else "NOT MET"
        zone_vol_m3 = gr.fire_zone_cells * vol_calc
        print(
            f"{gr.name:<7} {gr.dx_bg_m:6.2f} {dx_fire:8.3f} {vol_calc:10.6f} "
            f"{gr.checkmesh_min_vol_m3:10.6f} {vol_ratio:7.3f} {idx_bg:9.2f} {band_bg:>7} "
            f"{idx_fire:11.2f} {band_fire:>7} {zone_vol_m3:9.1f}"
        )

    # Check fine-grid exact ratios with unrounded D*
    dx_fire_fine = 0.5 / 4.0
    print(f"\nFine-grid D*/dx_fire (unrounded D*={Dstar_std:.4f} m, dx_fire={dx_fire_fine:.3f} m) = {Dstar_std/dx_fire_fine:.2f}")
    print(f"Fine-grid D*/dx_fire (reported D*=3.76 m, dx_fire={dx_fire_fine:.3f} m)          = {Dstar_reported/dx_fire_fine:.2f}")
    print(f"QA Verification Standard rev 3 §5.1 band: [5, 10] -> EXCEEDS upper bound of 10 by {Dstar_reported/dx_fire_fine - 10.0:.2f} (3.0x limit).")

    # Required dx to land inside [5, 10] for D* = 3.76 m
    print(f"Cell size range that meets [5, 10] band for D*=3.76 m: dx = {Dstar_reported/10:.3f} m to {Dstar_reported/5:.3f} m.")

    # 4. Production Mesh (log.snappyHexMesh_20251009.txt) Level Check
    print("\n--- 4. Production Mesh Refinement Levels (log.snappyHexMesh_20251009.txt) ---")
    prod_levels = [
        ("L0 (far field)",         4.0,     15_422),
        ("L1",                     2.0,     19_814),
        ("L2",                     1.0,     56_198),
        ("L3 (labeled plume core)",0.5,    128_872),
        ("L4 (refinementBox_plume)",0.25, 1_316_784),
        ("L5 (plumeSource<=3.0m)", 0.125, 2_001_117),
        ("L6 (wall / cavity)",     0.0625,3_660_235),
        ("L7 (ties / interface)",  0.03125,4_016_420),
    ]
    total_prod = sum(c for _, _, c in prod_levels)
    for lbl, dx_l, cnt in prod_levels:
        idx = Dstar_reported / dx_l
        band = "MET" if 5.0 <= idx <= 10.0 else ("BELOW" if idx < 5.0 else "ABOVE")
        print(f"  {lbl:<26} dx={dx_l:<7.5f} m  cells={cnt:>10,}  D*/dx={idx:>7.2f}  ({band})")
    print(f"  Sum of level counts = {total_prod:,} (checkMesh total: 11,214,862)")

    # 5. Cylinder non-uniqueness check for fireRefinementZone (V ~ 2,454 m^3)
    print("\n--- 5. fireRefinementZone Cylinder Non-Uniqueness (V ≈ 2,454.4 m^3) ---")
    V_zone = 1_256_640 * (0.125 ** 3)
    z_probe = 0.75 * Dstar_reported
    print(f"Fine-grid inferred zone volume V = {V_zone:.2f} m^3; Pope probe z = 0.75*D* = {z_probe:.2f} m above source top")
    print(f"{'Radius r (m)':>13} {'Implied height h (m)':>22} {'Probe z=2.82 m inside?':>24}")
    for r in [5.0, 8.0, 10.0, 12.0, 15.0, 16.6, 18.0, 20.0]:
        h = V_zone / (math.pi * r ** 2)
        inside = "YES (h >= z_probe)" if h >= z_probe else "NO (h < z_probe)"
        print(f"{r:13.1f} {h:22.2f} {inside:>24}")

    # 6. Ambient-Property Sensitivity: Sea Level vs. Hot Site vs. Avra Valley Elevation
    print("\n--- 6. Site Ambient Conditions Impact on D* ---")
    print("Note: rho_inf * T_inf = P_inf / R_air (ideal gas). Temperature cancels at constant pressure!")
    cases = [
        ("Report baseline (SL, 20 °C)",           101_325.0, 293.15, 1.204,               1005.0),
        ("SL, site T=35 °C (ideal-gas rho)",      101_325.0, 308.15, 101325/(R_air*308.15), 1006.0),
        ("SL, site T=42 °C (ideal-gas rho)",      101_325.0, 315.15, 101325/(R_air*315.15), 1007.0),
        ("Naive fixed rho=1.204, T=35 °C",        None,      308.15, 1.204,               1005.0),
        ("Naive fixed rho=1.204, T=42 °C",        None,      315.15, 1.204,               1005.0),
        ("Avra Valley ~610 m (~94.2 kPa), 35 °C",  94_200.0, 308.15, 94200/(R_air*308.15), 1006.0),
        ("Avra Valley ~610 m (~94.2 kPa), 42 °C",  94_200.0, 315.15, 94200/(R_air*315.15), 1007.0),
        ("Avra Valley ~700 m (~93.2 kPa), 42 °C",  93_200.0, 315.15, 93200/(R_air*315.15), 1007.0),
    ]
    print(f"{'Scenario':<40} {'rho (kg/m3)':>11} {'T (K)':>7} {'D* (m)':>8} {'ΔD*':>8} {'D*/0.125':>9}")
    print("-" * 88)
    for label, P_val, T_val, rho_val, cp_val in cases:
        ds = compute_dstar(Q_reported_W, rho_val, cp_val, T_val, g)
        pct = 100.0 * (ds - Dstar_std) / Dstar_std
        print(f"{label:<40} {rho_val:11.4f} {T_val:7.2f} {ds:8.3f} {pct:+7.2f}% {ds/0.125:9.2f}")

    # 7. Pope Resolved-TKE Check
    pope_fine = 0.84
    pope_limit = 0.80
    print("\n--- 7. Pope Resolved-TKE Criterion (QA Verification Standard rev 3 §5.2) ---")
    print(f"Reported fine-grid k_res/(k_res+k_sgs) = {pope_fine:.2f} ({pope_fine*100:.0f}%)")
    print(f"Minimum required                       = {pope_limit:.2f} ({pope_limit*100:.0f}%)")
    print(f"Margin                                 = +{(pope_fine - pope_limit)*100:.0f} percentage points -> MET (if probe & averaging window verified)")

    # 8. Independent Hand Sanity Check (log/exponent scaling)
    print("\n--- 8. Independent Hand Sanity Checks ---")
    # (Q / (rho*cp*T*sqrt(g)))
    denom = rho_std * cp_std * T_std_K * math.sqrt(g)
    ratio = Q_reported_W / denom
    # Verify ratio^(2/5) via exp(0.4 * ln(ratio))
    dstar_check = math.exp(0.4 * math.log(ratio))
    assert abs(dstar_check - Dstar_std) < 1e-12, "D* sanity check failed"
    # Verify pressure scaling law: D2/D1 = (P1/P2)^(2/5) using exact ideal-gas baseline rho
    rho_ideal_std = P_std_Pa / (R_air * T_std_K)
    dstar_ideal_std = compute_dstar(Q_reported_W, rho_ideal_std, cp_std, T_std_K, g)
    p_ratio_dstar = dstar_ideal_std * (101_325.0 / 93_200.0) ** 0.4
    dstar_93k = compute_dstar(Q_reported_W, 93_200.0 / (R_air * 315.15), cp_std, 315.15, g)
    assert abs(p_ratio_dstar - dstar_93k) < 1e-12, "Ideal-gas pressure scaling check failed"
    print(f"Denominator rho*cp*T*sqrt(g) = {denom:,.1f} W/m^(5/2)")
    print(f"Q / denom                    = {ratio:.4f} m^(5/2)")
    print(f"exp(0.4 * ln(ratio))         = {dstar_check:.4f} m  (exact match with power operator)")
    print(f"Pressure scaling (93.2 kPa)  = {p_ratio_dstar:.4f} m  (exact match with full formula)")
    print(f"NOTE: Scoping memo §5.1 wrote 30,100/(1.204*1.005*293.15*3.132) = 27.08 -> 27.08^0.4 = {27.08**0.4:.4f} m (vs reported 3.76 m; +0.47% diff).")
    print("All assertions PASSED.")


if __name__ == "__main__":
    main()
