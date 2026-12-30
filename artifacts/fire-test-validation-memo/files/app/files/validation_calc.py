#!/usr/bin/env python3
"""
validation_calc.py — First-principles ASTM E119 companion-simulation validation calculations
Project: CFDME-2025-041 (Ocotillo Additive Structures — WUI Wildfire, Phase 1)
Governing procedure: CFDME-QA-VAL-002 (Validation QA Procedure — ASME V&V 20, rev 2, eff. 05/01/2025)
Analysis date: 10/10/2025
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np
import pandas as pd


WORKSPACE = Path("/workspace")
PROJECT_DIR = WORKSPACE / "Projects" / "CFDME-2025-041_Ocotillo_WUI"
SIM_CSV = PROJECT_DIR / "Validation" / "E119_companion_sim_results.csv"
BURN_CSV = PROJECT_DIR / "Validation" / "burn_data_original_vs_revised.csv"
OUT_DIR = WORKSPACE / "output"


def linear_crossing(times: np.ndarray, values: np.ndarray, threshold: float) -> dict:
    """Return bracket samples, interpolated crossing time, and tripping sample."""
    hits = np.where(values >= threshold)[0]
    if len(hits) == 0:
        raise ValueError(f"Threshold {threshold} never reached.")
    idx = int(hits[0])
    if idx == 0:
        return {
            "threshold": threshold,
            "t_prev": float(times[0]),
            "v_prev": float(values[0]),
            "t_trip": float(times[0]),
            "v_trip": float(values[0]),
            "t_cross": float(times[0]),
            "t_cross_round": int(round(float(times[0]))),
        }
    t0, t1 = float(times[idx - 1]), float(times[idx])
    v0, v1 = float(values[idx - 1]), float(values[idx])
    t_cross = t0 + (threshold - v0) / (v1 - v0) * (t1 - t0)
    return {
        "threshold": threshold,
        "t_prev": t0,
        "v_prev": v0,
        "t_trip": t1,
        "v_trip": v1,
        "t_cross": t_cross,
        "t_cross_round": int(round(t_cross)),
    }


def interp_at(times: np.ndarray, values: np.ndarray, t_query: float) -> float:
    return float(np.interp(t_query, times, values))


def run_calculations() -> dict:
    df = pd.read_csv(SIM_CSV, comment="#")
    burn = pd.read_csv(BURN_CSV, comment="#")

    # Initial ambient from Red Butte RBFMT-25-0918 §3.4 and simulation t = 0
    T_amb_C = 21.0
    assert abs(float(df.loc[df["time_min"] == 0, "T_unexposed_avg_C"].iloc[0]) - T_amb_C) < 1e-9
    assert abs(float(df.loc[df["time_min"] == 0, "T_unexposed_max_C"].iloc[0]) - T_amb_C) < 1e-9

    times = df["time_min"].to_numpy(dtype=float)
    dT_avg = df["T_unexposed_avg_C"].to_numpy(dtype=float) - T_amb_C
    dT_max = df["T_unexposed_max_C"].to_numpy(dtype=float) - T_amb_C
    dT_tie = df["T_tie_C"].to_numpy(dtype=float) - T_amb_C

    # ASTM E119 thermal-transmission limits (both stated rounded °C and exact °F conversions)
    lim_avg_stated_C = 139.0             # 250 °F rounded per RBFMT-25-0918 / IWFPE-CERT-25-0374
    lim_avg_exact_C = 250.0 * 5.0 / 9.0  # 138.8889 °C
    lim_sp_stated_C = 181.0              # 325 °F rounded per RBFMT-25-0918 / IWFPE-CERT-25-0374
    lim_sp_exact_C = 325.0 * 5.0 / 9.0   # 180.5556 °C

    # Crossing times in companion simulation
    sim_sp_181 = linear_crossing(times, dT_max, lim_sp_stated_C)
    sim_sp_exact = linear_crossing(times, dT_max, lim_sp_exact_C)
    sim_avg_139 = linear_crossing(times, dT_avg, lim_avg_stated_C)
    sim_avg_exact = linear_crossing(times, dT_avg, lim_avg_exact_C)
    sim_tie_181 = linear_crossing(times, dT_tie, lim_sp_stated_C)

    # Certified test values of record (RBFMT-25-0918 §§5.1–5.3 & IWFPE-CERT-25-0374 §2)
    D_sp_test_min = 118.0
    D_avg_test_min = 163.0
    D_mean_at_gov_test_C = 96.0          # RBFMT-25-0918 §5.2 ("approximately 96 degC")
    D_sp_at_gov_test_C = 181.0

    # Unadmitted client-amended figure (burn_data_original_vs_revised.csv, 10/09/2025)
    bianca_revised_min = float(burn.loc[burn["metric"] == "single_point_endurance", "revised_min"].iloc[0])

    # Adopted validation quantities (CFDME-QA-VAL-002 rev 2 §§3–6)
    D_min = D_sp_test_min
    S_exact_min = sim_sp_181["t_cross"]
    S_min = float(sim_sp_181["t_cross_round"])  # 131 min

    E_min = S_min - D_min                       # +13 min
    E_exact_min = S_exact_min - D_min           # +12.9375 min
    E_pct_of_D = 100.0 * E_min / D_min
    E_exact_pct_of_D = 100.0 * E_exact_min / D_min

    # Acceptance criterion: |E| <= 10% of D
    crit_pct = 0.10
    crit_exact_min = crit_pct * D_min           # 11.8 min
    crit_round_min = round(crit_exact_min)      # 12 min
    max_S_exact_clear_min = D_min + crit_exact_min  # 129.8 min
    max_S_int_clear_min = math.floor(max_S_exact_clear_min)  # 129 min

    # Validation uncertainty: RSS of rev 2 §4 default components
    u_num_min = 4.0
    u_inp_min = 6.0
    u_exp_min = 5.0
    u_val_exact_min = math.sqrt(u_num_min**2 + u_inp_min**2 + u_exp_min**2)  # sqrt(77) = 8.77496 min
    u_val_min = float(round(u_val_exact_min))   # 9 min

    # Two diagnostic comparisons
    # 1. Separation between average-rise and single-point criteria
    sep_test_min = D_avg_test_min - D_sp_test_min                     # 45 min
    sep_sim_181_139_min = sim_avg_139["t_cross"] - sim_sp_181["t_cross"]  # 45.1625 min
    sep_sim_exact_min = sim_avg_exact["t_cross"] - sim_sp_exact["t_cross"]  # 45.3292 min
    sep_sim_round_min = sim_avg_139["t_cross_round"] - sim_sp_181["t_cross_round"]  # 45 min

    # 2. Governing point minus nine-point mean at governance
    sim_mean_at_cross_181_C = interp_at(times, dT_avg, sim_sp_181["t_cross"])
    sim_mean_at_131_C = interp_at(times, dT_avg, 131.0)
    sim_max_at_131_C = interp_at(times, dT_max, 131.0)
    sim_mean_at_cross_exact_C = interp_at(times, dT_avg, sim_sp_exact["t_cross"])

    spike_test_C = D_sp_at_gov_test_C - D_mean_at_gov_test_C             # 85.0 °C
    spike_sim_cross_181_C = lim_sp_stated_C - sim_mean_at_cross_181_C    # 91.17 °C
    spike_sim_131_C = sim_max_at_131_C - sim_mean_at_131_C               # 91.20 °C
    spike_sim_cross_exact_C = lim_sp_exact_C - sim_mean_at_cross_exact_C # 91.03 °C

    # Informational-only check if Bianca's unadmitted figure were used (NOT adopted)
    hypo_E_bianca_min = S_min - bianca_revised_min                       # +2 min
    hypo_crit_bianca_min = crit_pct * bianca_revised_min                 # 12.9 min

    # Check both criteria shift (sim - test)
    shift_sp_min = sim_sp_181["t_cross"] - D_sp_test_min
    shift_avg_min = sim_avg_139["t_cross"] - D_avg_test_min

    # Independent hand/sanity check
    assert abs(u_val_exact_min - math.sqrt(77.0)) < 1e-12
    assert abs(E_min) > crit_exact_min
    assert abs(E_min) > u_val_exact_min
    assert abs(E_min) > u_val_min
    assert abs(max_S_int_clear_min - D_min) <= crit_exact_min
    assert abs((max_S_int_clear_min + 1) - D_min) > crit_exact_min

    # Rating margin check (Ironwood IWFPE-CERT-25-0374 §3)
    margin_to_2hr_test_min = 120.0 - D_sp_test_min         # -2 min short of 120 min (2-hr rung)
    margin_above_1hr_test_min = D_sp_test_min - 60.0       # +58 min above 60 min (1-hr rung)
    margin_above_2hr_bianca_min = bianca_revised_min - 120.0  # +9 min above 120 min

    results = {
        "T_amb_C": T_amb_C,
        "D_min": D_min,
        "D_avg_test_min": D_avg_test_min,
        "bianca_revised_min": bianca_revised_min,
        "sim_sp_181": sim_sp_181,
        "sim_sp_exact_325F": sim_sp_exact,
        "sim_avg_139": sim_avg_139,
        "sim_avg_exact_250F": sim_avg_exact,
        "sim_tie_181_internal": sim_tie_181,
        "S_min": S_min,
        "S_exact_min": S_exact_min,
        "E_min": E_min,
        "E_exact_min": E_exact_min,
        "E_pct_of_D": E_pct_of_D,
        "E_exact_pct_of_D": E_exact_pct_of_D,
        "crit_exact_min": crit_exact_min,
        "crit_round_min": crit_round_min,
        "max_S_exact_clear_min": max_S_exact_clear_min,
        "max_S_int_clear_min": max_S_int_clear_min,
        "u_num_min": u_num_min,
        "u_inp_min": u_inp_min,
        "u_exp_min": u_exp_min,
        "u_val_exact_min": u_val_exact_min,
        "u_val_min": u_val_min,
        "exceed_crit_exact_min": abs(E_min) - crit_exact_min,
        "exceed_uval_round_min": abs(E_min) - u_val_min,
        "exceed_uval_exact_min": abs(E_min) - u_val_exact_min,
        "sep_test_min": sep_test_min,
        "sep_sim_181_139_min": sep_sim_181_139_min,
        "sep_sim_exact_min": sep_sim_exact_min,
        "sep_sim_round_min": sep_sim_round_min,
        "shift_sp_min": shift_sp_min,
        "shift_avg_min": shift_avg_min,
        "D_mean_at_gov_test_C": D_mean_at_gov_test_C,
        "sim_mean_at_cross_181_C": sim_mean_at_cross_181_C,
        "sim_mean_at_131_C": sim_mean_at_131_C,
        "sim_max_at_131_C": sim_max_at_131_C,
        "sim_mean_at_cross_exact_C": sim_mean_at_cross_exact_C,
        "spike_test_C": spike_test_C,
        "spike_sim_cross_181_C": spike_sim_cross_181_C,
        "spike_sim_131_C": sim_sim_131_diff if False else spike_sim_131_C,
        "spike_sim_cross_exact_C": spike_sim_cross_exact_C,
        "spike_diff_cross_181_C": spike_sim_cross_181_C - spike_test_C,
        "hypo_E_bianca_min": hypo_E_bianca_min,
        "hypo_crit_bianca_min": hypo_crit_bianca_min,
        "margin_above_1hr_test_min": margin_above_1hr_test_min,
        "margin_to_2hr_test_min": margin_to_2hr_test_min,
        "margin_above_2hr_bianca_min": margin_above_2hr_bianca_min,
    }
    return results


def make_figure(res: dict, out_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    df = pd.read_csv(SIM_CSV, comment="#")
    T_amb = res["T_amb_C"]
    t = df["time_min"].to_numpy(dtype=float)
    dT_avg = df["T_unexposed_avg_C"].to_numpy(dtype=float) - T_amb
    dT_max = df["T_unexposed_max_C"].to_numpy(dtype=float) - T_amb
    dT_tie = df["T_tie_C"].to_numpy(dtype=float) - T_amb

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.4), gridspec_kw={"width_ratios": [1.55, 1.0]})

    # Panel A: Temperature-rise histories vs ASTM E119 limits
    ax1.plot(t, dT_max, color="#C0392B", lw=2.0, label="Sim max unexposed rise (T_unexposed_max − 21.0 °C)")
    ax1.plot(t, dT_avg, color="#1F618D", lw=2.0, label="Sim mean unexposed rise (T_unexposed_avg − 21.0 °C)")
    ax1.plot(t, dT_tie, color="#7F8C8D", lw=1.2, ls="--", label="Sim embedded tie rise (internal, not E119 TC)")

    ax1.axhline(181.0, color="#C0392B", lw=0.9, ls=":", alpha=0.8)
    ax1.axhline(139.0, color="#1F618D", lw=0.9, ls=":", alpha=0.8)
    ax1.text(3, 184, "Single-point limit: 181 °C (325 °F)", fontsize=7.5, color="#922B21")
    ax1.text(3, 142, "Average-rise limit: 139 °C (250 °F)", fontsize=7.5, color="#154360")

    # Test crossing markers
    ax1.scatter([118], [181], color="#C0392B", s=48, zorder=5, edgecolor="black", linewidth=0.8, label="Red Butte test crossings (118 min, 163 min)")
    ax1.scatter([163], [139], color="#1F618D", s=48, zorder=5, edgecolor="black", linewidth=0.8)
    ax1.annotate("Test\n118 min", xy=(118, 181), xytext=(96, 158), fontsize=7.2, ha="center",
                 arrowprops=dict(arrowstyle="->", lw=0.7, color="#333333"))
    ax1.annotate("Sim\n131 min", xy=(res["sim_sp_181"]["t_cross"], 181), xytext=(145, 206), fontsize=7.2, ha="center",
                 arrowprops=dict(arrowstyle="->", lw=0.7, color="#C0392B"))
    ax1.annotate("Test\n163 min", xy=(163, 139), xytext=(148, 108), fontsize=7.2, ha="center",
                 arrowprops=dict(arrowstyle="->", lw=0.7, color="#333333"))
    ax1.annotate("Sim\n176 min", xy=(res["sim_avg_139"]["t_cross"], 139), xytext=(171, 95), fontsize=7.2, ha="center",
                 arrowprops=dict(arrowstyle="->", lw=0.7, color="#1F618D"))

    # Highlight +13 min shift
    ax1.annotate("", xy=(130.94, 181), xytext=(118, 181), arrowprops=dict(arrowstyle="<->", color="#111111", lw=1.1))
    ax1.text(124.5, 169, "+13 min", fontsize=7.0, ha="center", fontweight="bold")

    ax1.set_xlim(0, 182)
    ax1.set_ylim(0, 275)
    ax1.set_xlabel("Elapsed exposure time (min)", fontsize=9)
    ax1.set_ylabel("Temperature rise above 21.0 °C ambient (°C)", fontsize=9)
    ax1.set_title("A. ASTM E119 Thermal-Transmission Curves", fontsize=10, fontweight="bold")
    ax1.grid(True, alpha=0.25)
    ax1.legend(loc="upper left", fontsize=6.6, frameon=True, framealpha=0.92)

    # Panel B: Validation error bar vs acceptance criterion & u_val
    labels = ["|E| = |S − D|\n(Adopted)", "10% Criterion\n(0.10 × 118 min)", "Uncertainty\n(u_val, RSS)"]
    vals = [abs(res["E_min"]), res["crit_exact_min"], res["u_val_min"]]
    colors = ["#C0392B", "#2E86AB", "#6C757D"]
    bars = ax2.bar(labels, vals, color=colors, width=0.56, edgecolor="#222222", linewidth=0.8)
    for bar, v, txt in zip(bars, vals, ["+13 min\n(11.0% of D)", "11.8 min\n(12 min rnd)", "±9 min\n(±8.77 min)"]):
        ax2.text(bar.get_x() + bar.get_width() / 2, v + 0.35, txt, ha="center", va="bottom", fontsize=7.6, fontweight="bold")

    ax2.set_ylim(0, 16.5)
    ax2.set_ylabel("Time magnitude (min)", fontsize=9)
    ax2.set_title("B. ASME V&V 20 / rev 2 Comparison", fontsize=10, fontweight="bold")
    ax2.grid(True, axis="y", alpha=0.25)
    ax2.text(0.5, 0.92, "FAIL: |E| > 11.8 min AND |E| > ±9 min", transform=ax2.transAxes,
             ha="center", va="center", fontsize=7.8, fontweight="bold", color="#922B21",
             bbox=dict(boxstyle="round,pad=0.3", facecolor="#FDEDEC", edgecolor="#C0392B", lw=0.8))

    plt.tight_layout(pad=1.6)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_path, dpi=220, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    res = run_calculations()

    print("=== VALIDATION CALCULATION SUMMARY (CFDME-2025-041 / CFDME-QA-VAL-002 rev 2) ===")
    print(f"Initial ambient: {res['T_amb_C']:.1f} °C")
    print(f"Single-point crossing (181 °C rise): bracket [{res['sim_sp_181']['t_prev']:.0f} min ({res['sim_sp_181']['v_prev']:.1f} °C), "
          f"{res['sim_sp_181']['t_trip']:.0f} min ({res['sim_sp_181']['v_trip']:.1f} °C)] -> "
          f"{res['sim_sp_181']['t_cross']:.4f} min (nearest min: {res['sim_sp_181']['t_cross_round']} min)")
    print(f"Single-point crossing (325 °F = {res['sim_sp_exact_325F']['threshold']:.2f} °C): "
          f"{res['sim_sp_exact_325F']['t_cross']:.4f} min (nearest min: {res['sim_sp_exact_325F']['t_cross_round']} min)")
    print(f"Average-rise crossing (139 °C rise): bracket [{res['sim_avg_139']['t_prev']:.0f} min ({res['sim_avg_139']['v_prev']:.1f} °C), "
          f"{res['sim_avg_139']['t_trip']:.0f} min ({res['sim_avg_139']['v_trip']:.1f} °C)] -> "
          f"{res['sim_avg_139']['t_cross']:.4f} min (nearest min: {res['sim_avg_139']['t_cross_round']} min) "
          f"[tripping sample would be {res['sim_avg_139']['t_trip']:.0f} min]")
    print(f"Average-rise crossing (250 °F = {res['sim_avg_exact_250F']['threshold']:.2f} °C): "
          f"{res['sim_avg_exact_250F']['t_cross']:.4f} min (nearest min: {res['sim_avg_exact_250F']['t_cross_round']} min)")
    print(f"Embedded-tie internal crossing (181 °C rise, NOT an E119 criterion): "
          f"{res['sim_tie_181_internal']['t_cross']:.4f} min (nearest min: {res['sim_tie_181_internal']['t_cross_round']} min)")
    print("---")
    print(f"Single-line rollup: S = {res['S_min']:.0f} min, D = {res['D_min']:.0f} min, E = {res['E_min']:+.0f} min ({res['E_pct_of_D']:+.2f}% of D), u_val = ±{res['u_val_min']:.0f} min (±{res['u_val_exact_min']:.2f} min exact)")
    print(f"Acceptance criterion (0.10 x D): {res['crit_exact_min']:.1f} min (nearest min: {res['crit_round_min']} min)")
    print(f"Exceedance vs criterion: +{res['exceed_crit_exact_min']:.1f} min (+{res['E_min'] - res['crit_round_min']:.0f} min vs rounded 12 min)")
    print(f"Exceedance vs u_val: +{res['exceed_uval_round_min']:.0f} min vs ±9 min (+{res['exceed_uval_exact_min']:.2f} min vs ±8.77 min exact)")
    print(f"Largest S clearing 10% criterion: {res['max_S_exact_clear_min']:.1f} min exact -> {res['max_S_int_clear_min']} min whole-minute max (130 min fails at +12 min > 11.8 min)")
    print("---")
    print(f"Diagnostic 1 — Separation (avg - single-point): test = {res['sep_test_min']:.0f} min, "
          f"sim = {res['sep_sim_181_139_min']:.2f} min ({res['sep_sim_round_min']} min rounded; exact °F limits: {res['sep_sim_exact_min']:.2f} min)")
    print(f"Shift (sim - test): single-point = {res['shift_sp_min']:+.2f} min, avg = {res['shift_avg_min']:+.2f} min")
    print(f"Diagnostic 2 — Spike above 9-point mean at governance: test = {res['spike_test_C']:.1f} °C (181 − 96 °C), "
          f"sim at crossing = {res['spike_sim_cross_181_C']:.2f} °C (181.0 − {res['sim_mean_at_cross_181_C']:.2f} °C); "
          f"sim at 131 min = {res['spike_sim_131_C']:.2f} °C ({res['sim_max_at_131_C']:.1f} − {res['sim_mean_at_131_C']:.1f} °C); "
          f"diff = {res['spike_diff_cross_181_C']:+.2f} °C")
    print("---")
    print(f"Informational-only (NOT ADMITTED) Bianca figure {res['bianca_revised_min']:.0f} min: "
          f"would yield E = {res['hypo_E_bianca_min']:+.0f} min vs {res['hypo_crit_bianca_min']:.1f} min criterion "
          f"and +{res['margin_above_2hr_bianca_min']:.0f} min above 120 min (2-hr rung) — REJECTED per rev 2 §6.")
    print(f"Certified 1-hr rating margin (D = 118 min): +{res['margin_above_1hr_test_min']:.0f} min above 60 min; "
          f"{res['margin_to_2hr_test_min']:+.0f} min short of 120 min (2-hr rung).")

    fig_path = OUT_DIR / "e119_validation_curves.png"
    make_figure(res, fig_path)
    json_path = OUT_DIR / "validation_results.json"
    json_path.write_text(json.dumps(res, indent=2))
    print(f"Saved figure: {fig_path}")
    print(f"Saved JSON:   {json_path}")


if __name__ == "__main__":
    main()
