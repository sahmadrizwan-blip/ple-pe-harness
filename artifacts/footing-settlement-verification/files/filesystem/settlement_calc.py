"""First-principles geotechnical settlement verification for Block C spread footings.

Package A — Birchwood Village Expansion Program, Verification Register Item 051.
Author: Rahul Nimkar, Geotechnical Reviewer, Thelbridge Project Management Services.
All inputs are traced verbatim to project primary records:
  - Kelbrook Geotechnical Investigation Report KGI-2024-0417 Rev.2 (02/14/2025)
  - Vantree Materials Testing ASTM D2435 Report VMT-2025-0109-CON (01/09/2025)
  - Vantree Geotechnical Index Test Data VMT-2024-0917-PkgA-INDEX (01/09/2025)
  - Calloway Braddock Calculation CB-GEO-007 Rev.0 (09/30/2025)
  - Specification Section 31 20 00 Rev.3 (03/06/2026), Article 3.6
  - Settlement Monitoring Records SM-BLKC-2026-Rev14.xlsx (through 06/26/2026)
"""

import json
import math
from dataclasses import dataclass, asdict
from typing import Dict, List


# ---------------------------------------------------------------------------
# 1. Primary-record input parameters
# ---------------------------------------------------------------------------
GAMMA_W = 62.4  # pcf, unit weight of water

# Stratigraphy (KGI-2024-0417 Rev.2, Table 6-1; VMT-2024-0917-PkgA-INDEX SUMMARY)
EL_GRADE = 750.0          # ft, existing/design grade at Block C (B-09: 749.9 ft)
EL_WT = 742.0             # ft, design water table in upper SP-SM sand
EL_CLAY_TOP = 738.0       # ft, top of Stratum 2 CL clay aquitard
EL_CLAY_BOT = 720.0       # ft, base of Stratum 2 CL clay aquitard (top of SW-GW)
EL_CLAY_MID = 0.5 * (EL_CLAY_TOP + EL_CLAY_BOT)  # 729.0 ft
H_CLAY_FT = EL_CLAY_TOP - EL_CLAY_BOT            # 18.0 ft
H_CLAY_IN = H_CLAY_FT * 12.0                     # 216.0 in

GAMMA_SAND = 118.0        # pcf, Stratum 1 SP-SM total unit weight (design)
GAMMA_CLAY = 120.0        # pcf, Stratum 2 CL total unit weight (design, D7263)
GAMMA_CLAY_LAB_B06 = 118.3  # pcf, B-06 U3 initial total unit weight (D2435 sheet)
GAMMA_CLAY_LAB_B08 = 118.5  # pcf, B-08 U2 initial total unit weight (D2435 sheet)
GAMMA_AQUIFER = 130.0     # pcf, Stratum 3 SW-GW total unit weight (design)

# Consolidation parameters (VMT-2025-0109-CON, 01/09/2025; GIR Table 5-1)
C_C = 0.28                # compression index (log10 base; B-06: 0.280, B-08: 0.281)
C_R = 0.045               # recompression index (log10 base; B-06: 0.045, B-08: 0.044)
E_0 = 0.92                # initial void ratio (both specimens)
SIGMA_0_PRIME_REC = 1850.0  # psf, recorded in-situ effective stress at mid-clay (El. 729.0)
SIGMA_P_PRIME = 1900.0      # psf, Casagrande preconsolidation pressure (both specimens)
DELTA_SIGMA = 900.0         # psf, CB-GEO-007 mid-layer stress increase at El. 729.0

# Coefficient of consolidation (virgin range, Taylor sqrt(t) method)
CV_B06_CM2_S = 4.5e-4       # cm^2/s, B-06 U3 virgin average
CV_B08_CM2_S = 4.3e-4       # cm^2/s, B-08 U2 virgin average
CV_AVG_CM2_S = 4.4e-4       # cm^2/s, design average (Summary tab)
# Unit conversion: 1 cm^2/s = (1/30.48)^2 ft^2/s * 86400 s/day
CM2_S_TO_FT2_DAY = (1.0 / 30.48) ** 2 * 86400.0
CV_AVG_FT2_DAY = CV_AVG_CM2_S * CM2_S_TO_FT2_DAY
H_DR_FT = H_CLAY_FT / 2.0   # 9.0 ft, double drainage (SP-SM above, SW-GW below)

# Immediate settlement reported in CB-GEO-007 Sheet 3
S_I_MAX_FC6_IN = 0.900898292307692  # in, Schmertmann calculation for F-C6
S_I_MIN_FC12_IN = 0.70              # in, Schmertmann summary for F-C12
S_I_DIFF_CB_IN = 0.20               # in, F-C6 - F-C12 (diagonal)

# Project settlement tolerances (Spec 31 20 00 Rev.3, Article 3.6.A; DBM Rev.2 §7.3)
TOL_TOTAL_IN = 1.0          # in, maximum total settlement
TOL_DIFF_IN = 0.5           # in, maximum differential settlement (over 30 ft per Spec 31 20 00)

# Monitoring data (SM-BLKC-2026-Rev14.xlsx, Sheet 'Readings', Round 1 to Round 15)
MONITORING_DATES = [
    "12/12/2025", "12/26/2025", "01/09/2026", "01/23/2026", "02/06/2026",
    "02/20/2026", "03/06/2026", "03/20/2026", "04/03/2026", "04/17/2026",
    "05/01/2026", "05/15/2026", "05/29/2026", "06/12/2026", "06/26/2026",
]
DAYS_ELAPSED = [i * 14 for i in range(15)]  # nominal 14-day intervals (0 to 196 days)
MP7_IN = [
    0.00, -0.03, -0.06, -0.09, -0.13,
    -0.16, -0.20, -0.24, -0.28, -0.32,
    -0.37, -0.42, -0.48, -0.54, -0.61,
]
LATEST_READINGS_0626_IN = {
    "MP-1": -0.42, "MP-2": -0.51, "MP-3": -0.38, "MP-4": -0.55,
    "MP-5": -0.47, "MP-6": -0.58, "MP-7": -0.61, "MP-8": -0.54,
    "MP-9": -0.44, "MP-10": -0.36, "MP-11": -0.49, "MP-12": -0.31,
}

# CB-GEO-007 Footing Schedule (Mark, Column, DL, LL, D+L, B_ft, q_net_reported)
FOOTINGS = [
    ("F-C1",  "C1 (corner, N-W)", 210, 62,  272,  8.5, 3590),
    ("F-C2",  "C2 (edge, N)",     268, 84,  352,  9.5, 3720),
    ("F-C3",  "C3 (edge, N)",     262, 82,  344,  9.5, 3635),
    ("F-C4",  "C4 (corner, N-E)", 205, 60,  265,  8.5, 3495),
    ("F-C5",  "C5 (edge, W)",     315, 108, 423, 10.5, 3650),
    ("F-C6",  "C6 (interior)",    322, 110, 432, 10.5, 3730),
    ("F-C7",  "C7 (interior)",    308, 104, 412, 10.5, 3555),
    ("F-C8",  "C8 (edge, E)",     300, 100, 400, 10.5, 3450),
    ("F-C9",  "C9 (corner, S-W)", 264, 82,  346,  9.5, 3660),
    ("F-C10", "C10 (edge, S)",    258, 80,  338,  9.5, 3570),
    ("F-C11", "C11 (edge, S)",    208, 60,  268,  8.5, 3540),
    ("F-C12", "C12 (corner, S-E)",206, 58,  264,  8.5, 3480),
]

# GIR Table 8-1 published sensitivity values for independent cross-check
GIR_TABLE_8_1 = [
    (100.0,  0.7),
    (300.0,  2.1),
    (600.0,  3.8),
    (1000.0, 5.9),
    (1200.0, 6.8),
]


# ---------------------------------------------------------------------------
# 2. Engineering calculation functions
# ---------------------------------------------------------------------------
def sigma_0_prime_profile(gamma_sand=GAMMA_SAND, gamma_clay=GAMMA_CLAY, gamma_w=GAMMA_W):
    """Compute effective vertical stress at El. 729.0 from stratigraphy & WT El. 742.0."""
    h_dry_sand = EL_GRADE - EL_WT            # 8.0 ft (750 -> 742)
    h_sat_sand = EL_WT - EL_CLAY_TOP         # 4.0 ft (742 -> 738)
    h_clay_above_mid = EL_CLAY_TOP - EL_CLAY_MID  # 9.0 ft (738 -> 729)
    total_stress = h_dry_sand * gamma_sand + h_sat_sand * gamma_sand + h_clay_above_mid * gamma_clay
    pore_pressure = (EL_WT - EL_CLAY_MID) * gamma_w  # 13.0 ft * 62.4 = 811.2 psf
    eff_stress = total_stress - pore_pressure
    return {
        "h_dry_sand_ft": h_dry_sand,
        "h_sat_sand_ft": h_sat_sand,
        "h_clay_above_mid_ft": h_clay_above_mid,
        "total_stress_psf": total_stress,
        "pore_pressure_psf": pore_pressure,
        "effective_stress_psf": eff_stress,
    }


def consolidation_nc_in(delta_sigma, sigma_0=SIGMA_0_PRIME_REC, cc=C_C, e0=E_0, h_in=H_CLAY_IN):
    """Single-branch normally consolidated 1-D consolidation settlement (inches)."""
    return (cc * h_in / (1.0 + e0)) * math.log10((sigma_0 + delta_sigma) / sigma_0)


def consolidation_bilinear_in(
    delta_sigma,
    sigma_0=SIGMA_0_PRIME_REC,
    sigma_p=SIGMA_P_PRIME,
    cc=C_C,
    cr=C_R,
    e0=E_0,
    h_in=H_CLAY_IN,
):
    """Two-branch (recompression + virgin compression) 1-D consolidation settlement (inches)."""
    sigma_f = sigma_0 + delta_sigma
    if sigma_f <= sigma_p:
        s_recomp = (cr * h_in / (1.0 + e0)) * math.log10(sigma_f / sigma_0)
        s_virgin = 0.0
    else:
        s_recomp = (cr * h_in / (1.0 + e0)) * math.log10(sigma_p / sigma_0)
        s_virgin = (cc * h_in / (1.0 + e0)) * math.log10(sigma_f / sigma_p)
    return s_recomp, s_virgin, s_recomp + s_virgin


def consolidation_sublayers_in(delta_sigma_func, n_layers=18):
    """Sublayer integration across El. 738.0 to El. 720.0 (checks midpoint approximation)."""
    dz = H_CLAY_FT / n_layers
    s_nc_total = 0.0
    s_bi_total = 0.0
    for i in range(n_layers):
        el_mid = EL_CLAY_TOP - (i + 0.5) * dz
        h_sand = EL_GRADE - EL_CLAY_TOP
        h_clay = EL_CLAY_TOP - el_mid
        sig_v = h_sand * GAMMA_SAND + h_clay * GAMMA_CLAY
        u = (EL_WT - el_mid) * GAMMA_W
        sig0 = sig_v - u
        ds = delta_sigma_func(el_mid)
        s_nc_total += consolidation_nc_in(ds, sigma_0=sig0, h_in=dz * 12.0)
        _, _, sb = consolidation_bilinear_in(ds, sigma_0=sig0, h_in=dz * 12.0)
        s_bi_total += sb
    return s_nc_total, s_bi_total


def time_for_degree_of_consolidation(u_frac, cv_ft2_day=CV_AVG_FT2_DAY, h_dr_ft=H_DR_FT):
    """Terzaghi 1-D consolidation time (years) using standard Tv approximation."""
    if u_frac <= 0.60:
        tv = (math.pi / 4.0) * u_frac ** 2
    else:
        tv = -0.9332 * math.log10(1.0 - u_frac) - 0.0851
    t_days = tv * (h_dr_ft ** 2) / cv_ft2_day
    return tv, t_days, t_days / 365.25


def boussinesq_corner_influence(B_ft, L_ft, z_ft):
    """Newmark (1935) / Boussinesq influence factor I_sigma under corner of rectangle B x L at depth z."""
    m = B_ft / z_ft
    n = L_ft / z_ft
    m2 = m * m
    n2 = n * n
    s = math.sqrt(m2 + n2 + 1.0)
    term1 = (2.0 * m * n * s) / (m2 + n2 + 1.0 + m2 * n2) * ((m2 + n2 + 2.0) / (m2 + n2 + 1.0))
    denom = m2 + n2 + 1.0 - m2 * n2
    if denom > 0:
        term2 = math.atan((2.0 * m * n * s) / denom)
    else:
        term2 = math.pi + math.atan((2.0 * m * n * s) / denom)
    return (term1 + term2) / (4.0 * math.pi)


def boussinesq_center_stress(q_psf, B_ft, L_ft, z_ft):
    """Stress increase directly beneath the center of a uniformly loaded rectangle B x L."""
    return 4.0 * q_psf * boussinesq_corner_influence(B_ft / 2.0, L_ft / 2.0, z_ft)


def stress_2to1_center(q_psf, B_ft, L_ft, z_ft):
    """2:1 approximate stress distribution beneath isolated footing B x L at depth z."""
    return q_psf * (B_ft * L_ft) / ((B_ft + z_ft) * (L_ft + z_ft))


def main():
    # 1. Effective stress check at mid-clay (El. 729.0)
    s0_check = sigma_0_prime_profile()
    # 2. Check CB-GEO-007 footing bearing pressure arithmetic (q_gross = P/A vs q_net_reported)
    footing_checks = []
    for mark, col, dl, ll, dl_ll, b_ft, q_net_rep in FOOTINGS:
        area = b_ft * b_ft
        q_gross_psf = dl_ll * 1000.0 / area
        diff = q_net_rep - q_gross_psf
        # 2:1 check at mid-clay (El. 729.0) for BOTH S-201 El. 746.0 (z=17 ft) and CB-GEO-007 El. 740.5 (z=11.5 ft)
        ds_2to1_cb = stress_2to1_center(q_net_rep, b_ft, b_ft, 740.5 - 729.0)
        ds_bouss_cb = boussinesq_center_stress(q_net_rep, b_ft, b_ft, 740.5 - 729.0)
        ds_2to1_s201 = stress_2to1_center(q_net_rep, b_ft, b_ft, 746.0 - 729.0)
        footing_checks.append({
            "mark": mark, "B_ft": b_ft, "P_kips": dl_ll,
            "q_gross_psf": round(q_gross_psf, 1),
            "q_net_reported_psf": q_net_rep,
            "q_diff_psf": round(diff, 1),
            "ds_2to1_cb_psf": round(ds_2to1_cb, 1),
            "ds_bouss_cb_psf": round(ds_bouss_cb, 1),
            "ds_2to1_s201_psf": round(ds_2to1_s201, 1),
        })

    # 3. Primary Consolidation Settlement at Δσ = 900 psf
    sc_nc = consolidation_nc_in(DELTA_SIGMA)
    s_recomp, s_virgin, sc_bi = consolidation_bilinear_in(DELTA_SIGMA)
    sc_nc_exact_s0 = consolidation_nc_in(DELTA_SIGMA, sigma_0=s0_check["effective_stress_psf"])
    _, _, sc_bi_exact_s0 = consolidation_bilinear_in(DELTA_SIGMA, sigma_0=s0_check["effective_stress_psf"])

    # Constant Δσ = 900 psf sublayer check (verifies midpoint integration vs 18 sublayers)
    sc_nc_18, sc_bi_18 = consolidation_sublayers_in(lambda el: DELTA_SIGMA, n_layers=18)

    # 4. Cross-check against GIR Table 8-1
    gir_crosscheck = []
    for q_psf, sc_pub in GIR_TABLE_8_1:
        sc_calc = consolidation_nc_in(q_psf)
        gir_crosscheck.append({
            "q_psf": q_psf,
            "gir_table_8_1_in": sc_pub,
            "computed_nc_in": round(sc_calc, 3),
            "diff_in": round(sc_calc - sc_pub, 3),
        })

    # 5. Total Settlement (Immediate + Primary Consolidation)
    s_total_nc_in = S_I_MAX_FC6_IN + sc_nc
    s_total_bi_in = S_I_MAX_FC6_IN + sc_bi
    # Using rounded 0.90 in immediate settlement from CB-GEO-007 Sheet 3 summary
    s_total_nc_round_in = 0.90 + sc_nc
    s_total_bi_round_in = 0.90 + sc_bi

    # 6. Time-rate of consolidation (double drainage, Hdr = 9.0 ft)
    tv_50, t50_days, t50_yr = time_for_degree_of_consolidation(0.50)
    tv_90, t90_days, t90_yr = time_for_degree_of_consolidation(0.90)
    tv_95, t95_days, t95_yr = time_for_degree_of_consolidation(0.95)
    # Time-rate check using B-06 cv (4.5e-4) and B-08 cv (4.3e-4)
    _, _, t90_yr_b06 = time_for_degree_of_consolidation(0.90, CV_B06_CM2_S * CM2_S_TO_FT2_DAY)
    _, _, t90_yr_b08 = time_for_degree_of_consolidation(0.90, CV_B08_CM2_S * CM2_S_TO_FT2_DAY)

    # Also check how much primary consolidation occurs in ~196 days (0.54 yr) vs observed 0.61 in
    t_obs_days = 196.0
    tv_obs = CV_AVG_FT2_DAY * t_obs_days / (H_DR_FT ** 2)
    u_obs_approx = math.sqrt(4.0 * tv_obs / math.pi)
    sc_at_196d_nc = u_obs_approx * sc_nc
    sc_at_196d_bi = u_obs_approx * sc_bi

    # 7. Monitoring rate analysis (MP-7)
    increments = [round(MP7_IN[i] - MP7_IN[i - 1], 4) for i in range(1, len(MP7_IN))]
    rates_in_day = [round(inc / 14.0, 6) for inc in increments]
    first3_total = MP7_IN[3] - MP7_IN[0]
    last3_total = MP7_IN[14] - MP7_IN[11]
    rate_ratio = abs(last3_total) / abs(first3_total)
    max_pt = min(LATEST_READINGS_0626_IN, key=LATEST_READINGS_0626_IN.get)
    min_pt = max(LATEST_READINGS_0626_IN, key=LATEST_READINGS_0626_IN.get)
    diff_max_min = abs(LATEST_READINGS_0626_IN[max_pt] - LATEST_READINGS_0626_IN[min_pt])

    # 8. Adjacent footing differential settlements from monitoring (06/26/2026)
    # Grid from Monitoring Points sheet:
    # Row 1: MP-1(A/1) MP-2(B/1) MP-3(C/1) MP-4(D/1)
    # Row 2: MP-5(A/2) MP-6(B/2) MP-7(C/2) MP-8(D/2)
    # Row 3: MP-9(A/3) MP-10(B/3) MP-11(C/3) MP-12(D/3)
    adj_pairs = [
        ("MP-7", "MP-3"), ("MP-7", "MP-6"), ("MP-7", "MP-8"), ("MP-7", "MP-11"),
        ("MP-4", "MP-3"), ("MP-4", "MP-8"), ("MP-6", "MP-2"), ("MP-6", "MP-10"),
        ("MP-11", "MP-10"), ("MP-11", "MP-12"), ("MP-7", "MP-12"),
    ]
    adj_diffs = {}
    for a, b in adj_pairs:
        adj_diffs[f"{a} - {b}"] = round(abs(LATEST_READINGS_0626_IN[a] - LATEST_READINGS_0626_IN[b]), 3)

    # 9. Print formatted engineering summary
    print("=" * 72)
    print("BLOCK C SPREAD FOOTING SETTLEMENT VERIFICATION — ITEM 051")
    print("=" * 72)
    print("\n[1] IN-SITU EFFECTIVE STRESS AT MID-CLAY (El. 729.0 ft)")
    print(f"    Total stress σ_v0   = 8.0×{GAMMA_SAND:.0f} + 4.0×{GAMMA_SAND:.0f} + 9.0×{GAMMA_CLAY:.0f} = {s0_check['total_stress_psf']:,.1f} psf")
    print(f"    Pore pressure u0    = 13.0×{GAMMA_W:.1f} = {s0_check['pore_pressure_psf']:,.1f} psf")
    print(f"    Effective σ'_0      = {s0_check['effective_stress_psf']:,.1f} psf (vs. 1,850 psf recorded in VMT-2025-0109-CON / GIR)")
    print(f"    Preconsolidation σ'p= {SIGMA_P_PRIME:,.1f} psf  =>  OCR = {SIGMA_P_PRIME/SIGMA_0_PRIME_REC:.4f} (using recorded 1,850 psf)")

    print("\n[2] PRIMARY CONSOLIDATION SETTLEMENT OF 18-ft CL CLAY (Δσ = 900 psf)")
    print(f"    H = {H_CLAY_FT:.1f} ft ({H_CLAY_IN:.0f} in), Cc = {C_C}, Cr = {C_R}, e0 = {E_0}")
    print(f"    Final stress σ'_f   = {SIGMA_0_PRIME_REC + DELTA_SIGMA:,.1f} psf > σ'_p = {SIGMA_P_PRIME:,.1f} psf (VIRGIN COMPRESSION)")
    print(f"    Case A — Bilinear (Cr/Cc, σ'0=1,850, σ'p=1,900):")
    print(f"      S_recomp (1,850→1,900) = {s_recomp:.3f} in")
    print(f"      S_virgin (1,900→2,750) = {s_virgin:.3f} in")
    print(f"      Sc (bilinear)          = {sc_bi:.3f} in  ({sc_bi/TOL_TOTAL_IN:.2f}× 1.0 in tolerance)")
    print(f"    Case B — Simplified NC (Cc only, σ'0=1,850, GIR Eq. 8.1):")
    print(f"      Sc (NC single-branch)  = {sc_nc:.3f} in  ({sc_nc/TOL_TOTAL_IN:.2f}× 1.0 in tolerance)")
    print(f"    Check using unrounded σ'0 = {s0_check['effective_stress_psf']:.1f} psf:")
    print(f"      Sc (bilinear, exact)   = {sc_bi_exact_s0:.3f} in")
    print(f"      Sc (NC, exact)         = {sc_nc_exact_s0:.3f} in")
    print(f"    18-sublayer numerical check (constant Δσ=900 psf):")
    print(f"      Sc (bilinear, 18 lay.) = {sc_bi_18:.3f} in")
    print(f"      Sc (NC, 18 lay.)       = {sc_nc_18:.3f} in")

    print("\n[3] CROSS-CHECK vs. GIR TABLE 8-1 (Cc=0.28, H=18 ft, e0=0.92, σ'0=1,850 psf)")
    for row in gir_crosscheck:
        print(f"    q={row['q_psf']:>6.0f} psf | GIR={row['gir_table_8_1_in']:.1f} in | Calc={row['computed_nc_in']:.3f} in | Diff={row['diff_in']:+.3f} in")

    print("\n[4] TOTAL SETTLEMENT (IMMEDIATE + PRIMARY CONSOLIDATION)")
    print(f"    CB-GEO-007 Si (F-C6 max)       = {S_I_MAX_FC6_IN:.3f} in (reported 0.90 in)")
    print(f"    Total S (Si + Sc, bilinear)    = {s_total_bi_in:.3f} in  ({s_total_bi_in/TOL_TOTAL_IN:.2f}× 1.0 in limit) — EXCEEDS")
    print(f"    Total S (Si + Sc, NC)          = {s_total_nc_in:.3f} in  ({s_total_nc_in/TOL_TOTAL_IN:.2f}× 1.0 in limit) — EXCEEDS")
    print(f"    Exceedance (bilinear / NC)     = +{s_total_bi_in-TOL_TOTAL_IN:.2f} in / +{s_total_nc_in-TOL_TOTAL_IN:.2f} in above 1.0 in limit")

    print("\n[5] TIME-RATE OF CONSOLIDATION (DOUBLE DRAINAGE, H_dr = 9.0 ft)")
    print(f"    cv (avg) = {CV_AVG_CM2_S:.2e} cm²/s = {CV_AVG_FT2_DAY:.5f} ft²/day")
    print(f"    t_50 (Tv={tv_50:.3f}) = {t50_days:,.0f} days ({t50_yr:.2f} yr)")
    print(f"    t_90 (Tv={tv_90:.3f}) = {t90_days:,.0f} days ({t90_yr:.2f} yr)  [B-06: {t90_yr_b06:.2f} yr; B-08: {t90_yr_b08:.2f} yr]")
    print(f"    t_95 (Tv={tv_95:.3f}) = {t95_days:,.0f} days ({t95_yr:.2f} yr)")
    print(f"    At t = 196 days (12/12/2025 → 06/26/2026): Tv = {tv_obs:.4f}, U ≈ {u_obs_approx*100:.1f}%")
    print(f"      Expected 1-D consolidation at constant full Δσ=900 psf: {sc_at_196d_bi:.2f} in (bi) / {sc_at_196d_nc:.2f} in (NC)")

    print("\n[6] MONITORING TREND ANALYSIS (SM-BLKC-2026-Rev14.xlsx, MP-7)")
    print(f"    Cumulative max 06/26/2026: {LATEST_READINGS_0626_IN[max_pt]:.2f} in at {max_pt}; min {LATEST_READINGS_0626_IN[min_pt]:.2f} in at {min_pt}")
    print(f"    Max − Min differential (MP-7 vs MP-12, diagonal): {diff_max_min:.2f} in")
    print(f"    First 3 rounds (12/12→01/23, 42 d): {first3_total:.2f} in ({first3_total/42:.5f} in/day)")
    print(f"    Last  3 rounds (05/15→06/26, 42 d): {last3_total:.2f} in ({last3_total/42:.5f} in/day)")
    print(f"    Rate acceleration ratio (last 3 / first 3): {rate_ratio:.2f}×  — NOT STABILIZED / ACCELERATING")
    print("    Selected adjacent-point differentials on 06/26/2026:")
    for pair, dv in adj_diffs.items():
        print(f"      {pair:14s}: {dv:.2f} in")

    print("\n[7] CB-GEO-007 vs. S-201 FOOTING DIMENSION & STRESS CHECK (sample)")
    for fc in footing_checks:
        if fc["mark"] in ("F-C1", "F-C6", "F-C7", "F-C12"):
            print(f"    {fc['mark']} (B={fc['B_ft']} ft, P={fc['P_kips']} k): q_gross={fc['q_gross_psf']} psf, q_net_rep={fc['q_net_reported_psf']} psf (diff={fc['q_diff_psf']:+.1f}) | 2:1 Δσ @729 (CB El.740.5)={fc['ds_2to1_cb_psf']} psf, (S-201 El.746)={fc['ds_2to1_s201_psf']} psf")

    # Save structured JSON for memo cross-check
    summary = {
        "sigma_0_prime_profile": s0_check,
        "sc_bilinear_in": round(sc_bi, 4),
        "s_recomp_in": round(s_recomp, 4),
        "s_virgin_in": round(s_virgin, 4),
        "sc_nc_in": round(sc_nc, 4),
        "sc_bilinear_exact_s0_in": round(sc_bi_exact_s0, 4),
        "sc_nc_exact_s0_in": round(sc_nc_exact_s0, 4),
        "sc_bilinear_18lay_in": round(sc_bi_18, 4),
        "sc_nc_18lay_in": round(sc_nc_18, 4),
        "s_i_max_fc6_in": round(S_I_MAX_FC6_IN, 4),
        "s_total_bilinear_in": round(s_total_bi_in, 4),
        "s_total_nc_in": round(s_total_nc_in, 4),
        "gir_crosscheck": gir_crosscheck,
        "t50_yr": round(t50_yr, 2),
        "t90_yr": round(t90_yr, 2),
        "t95_yr": round(t95_yr, 2),
        "u_at_196d_pct": round(u_obs_approx * 100, 1),
        "mp7_first3_in": round(first3_total, 2),
        "mp7_last3_in": round(last3_total, 2),
        "mp7_rate_ratio": round(rate_ratio, 2),
        "adj_diffs_0626_in": adj_diffs,
        "footing_checks": footing_checks,
    }
    with open("/tmp/settlement_results.json", "w") as f:
        json.dump(summary, f, indent=2)


if __name__ == "__main__":
    main()
