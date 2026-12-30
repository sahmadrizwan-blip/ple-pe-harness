#!/usr/bin/env python3
"""
residual_analysis.py
First-principles analysis & log parser for CFDME-2025-041 (Ocotillo WUI, Phase 1)
Third steady-solve attempt (SLURM Job 41304, 10/09/2025).

Parses:
  - /workspace/Projects/CFDME-2025-041_Ocotillo_WUI/Case/logs/log.solve_20251009_attempt3.txt
  - /workspace/Projects/CFDME-2025-041_Ocotillo_WUI/Case/verification/three_grid_study_outputs.txt
  - /workspace/Projects/CFDME-2025-041_Ocotillo_WUI/Case/logs/log.snappyHexMesh_20251009.txt

Outputs:
  - Printed engineering verification summary (stdout)
  - /tmp/analysis_results.json (structured results for report generation)
  - /tmp/plots/residual_plateau.png
  - /tmp/plots/wall_clock_comparison.png
"""

import json
import math
import os
import re
import numpy as np
from scipy.optimize import curve_fit
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

LOG_SOLVE = "/workspace/Projects/CFDME-2025-041_Ocotillo_WUI/Case/logs/log.solve_20251009_attempt3.txt"
LOG_STUDY = "/workspace/Projects/CFDME-2025-041_Ocotillo_WUI/Case/verification/three_grid_study_outputs.txt"
LOG_MESH = "/workspace/Projects/CFDME-2025-041_Ocotillo_WUI/Case/logs/log.snappyHexMesh_20251009.txt"
OUT_JSON = "/tmp/analysis_results.json"
PLOT_DIR = "/tmp/plots"
os.makedirs(PLOT_DIR, exist_ok=True)


def fmt_hm(hours: float) -> str:
    total_min = int(round(hours * 60.0))
    h, m = divmod(total_min, 60)
    return f"{h} h {m:02d} min"


def parse_solve_log(path: str):
    with open(path, "r") as f:
        text = f.read()

    iters = []
    current = None
    for line in text.splitlines():
        m_t = re.match(r"^Time\s*=\s*(\d+)\s*$", line)
        if m_t:
            if current is not None:
                iters.append(current)
            current = {"iter": int(m_t.group(1)), "residuals": {}, "probes": {}}
            continue
        if current is None:
            continue
        m_r = re.search(
            r"Solving for (\w+),\s*Initial residual\s*=\s*([0-9.eE+-]+),\s*Final residual\s*=\s*([0-9.eE+-]+)",
            line,
        )
        if m_r:
            field = m_r.group(1)
            current["residuals"][field] = {
                "initial": float(m_r.group(2)),
                "final": float(m_r.group(3)),
            }
            continue
        m_tm = re.search(r"min/max\(T\)\s*=\s*([0-9.+-]+),\s*([0-9.+-]+)", line)
        if m_tm:
            current["T_min_K"] = float(m_tm.group(1))
            current["T_max_K"] = float(m_tm.group(2))
            continue
        m_et = re.search(r"ExecutionTime\s*=\s*([0-9.]+)\s*s\s+ClockTime\s*=\s*([0-9.]+)\s*s", line)
        if m_et:
            current["exec_time_s"] = float(m_et.group(1))
            current["clock_time_s"] = float(m_et.group(2))
            continue
        m_p = re.search(
            r"probe (\d+)\s*:\s*U\s*=\s*\(([0-9.+-]+)\s+([0-9.+-]+)\s+([0-9.+-]+)\)\s+T\s*=\s*([0-9.+-]+)",
            line,
        )
        if m_p:
            pid = int(m_p.group(1))
            current["probes"][pid] = {
                "Ux": float(m_p.group(2)),
                "Uy": float(m_p.group(3)),
                "Uz": float(m_p.group(4)),
                "T_K": float(m_p.group(5)),
            }
    if current is not None:
        iters.append(current)
    return iters


def sine_model(x, offset, amp, period, phase):
    return offset + amp * np.sin(2.0 * np.pi * x / period + phase)


def main():
    iters = parse_solve_log(LOG_SOLVE)
    plateau = [r for r in iters if r["iter"] >= 400]

    n_arr = np.array([r["iter"] for r in plateau], dtype=float)
    ux_arr = np.array([r["residuals"]["Ux"]["initial"] for r in plateau], dtype=float)
    uy_arr = np.array([r["residuals"]["Uy"]["initial"] for r in plateau], dtype=float)
    uz_arr = np.array([r["residuals"]["Uz"]["initial"] for r in plateau], dtype=float)
    p_arr = np.array([r["residuals"]["p"]["initial"] for r in plateau], dtype=float)
    h_arr = np.array([r["residuals"]["h"]["initial"] for r in plateau], dtype=float)
    t_arr = np.array([r["residuals"]["T"]["initial"] for r in plateau], dtype=float)

    # Fit sinusoid to Ux and p initial residuals on iter 400..800
    p0_ux = [np.mean(ux_arr), 0.5 * (np.max(ux_arr) - np.min(ux_arr)), 140.0, 0.0]
    popt_ux, _ = curve_fit(sine_model, n_arr, ux_arr, p0=p0_ux, maxfev=10000)
    T_fit_iter_ux = abs(popt_ux[2])
    R2_ux = 1.0 - np.sum((ux_arr - sine_model(n_arr, *popt_ux)) ** 2) / np.sum(
        (ux_arr - np.mean(ux_arr)) ** 2
    )

    p0_p = [np.mean(p_arr), 0.5 * (np.max(p_arr) - np.min(p_arr)), 140.0, 0.0]
    popt_p, _ = curve_fit(sine_model, n_arr, p_arr, p0=p0_p, maxfev=10000)
    T_fit_iter_p = abs(popt_p[2])
    R2_p = 1.0 - np.sum((p_arr - sine_model(n_arr, *popt_p)) ** 2) / np.sum(
        (p_arr - np.mean(p_arr)) ** 2
    )

    # Theoretical Cetegen-Ahmed puffing frequency & period (D = 3.0 m)
    D_fire_m = 3.0
    g_m_s2 = 9.81
    f_theory_hz = 1.5 * (D_fire_m ** -0.5)
    T_theory_s = 1.0 / f_theory_hz

    # Operator-reported period (log closing narrative & iter 600 note)
    T_reported_s = 1.15
    f_reported_hz = 1.0 / T_reported_s

    # Percentage closeness / difference (reported vs exact theory)
    pct_diff_T_exact = (T_reported_s - T_theory_s) / T_theory_s * 100.0
    pct_diff_f_exact = (f_reported_hz - f_theory_hz) / f_theory_hz * 100.0
    pct_agreement_T = (1.0 - abs(T_reported_s - T_theory_s) / T_theory_s) * 100.0
    pct_agreement_f = (1.0 - abs(f_reported_hz - f_theory_hz) / f_theory_hz) * 100.0

    # At deltaT = 0.01 s (from delivered controlDict), convert fitted iteration period
    dt_delivered_s = 0.01
    T_fit_s_ux = T_fit_iter_ux * dt_delivered_s
    f_fit_hz_ux = 1.0 / T_fit_s_ux
    pct_diff_fit_ux_T = (T_fit_s_ux - T_theory_s) / T_theory_s * 100.0

    # Check Froude number across matrix wind speeds
    u_winds = [5.0, 8.0, 12.0]
    buoy_vel = math.sqrt(g_m_s2 * D_fire_m)
    fr_vals = {f"{u:.0f} m/s": round(u / buoy_vel, 3) for u in u_winds}

    # Plume characteristic diameter D* (per QA Verification Standard rev 3 Sec 2)
    Q_dot_W = 30.1e6
    rho_inf = 1.204
    cp_air = 1005.0
    T_inf = 293.15
    D_star_m = (Q_dot_W / (rho_inf * cp_air * T_inf * math.sqrt(g_m_s2))) ** (2.0 / 5.0)
    dx_bg_fine_m = 0.5
    dx_refined_fine_m = 0.125  # 2 snappy levels above 0.5 m background
    Dstar_dx_bg = D_star_m / dx_bg_fine_m
    Dstar_dx_refined = D_star_m / dx_refined_fine_m

    # Authorized transient controlDict limits (CFDME_Modeling_Standards_Fire_rev4 Sec 4)
    # >= 25 samples per puffing period, >= 20 puffing periods post-transient
    max_write_interval_exact = T_theory_s / 25.0
    # Largest 4-decimal writeInterval that still gives >= 25 samples/period
    write_interval_auth_exact = math.floor(max_write_interval_exact * 10000.0) / 10000.0
    samples_per_period_exact = T_theory_s / write_interval_auth_exact
    write_interval_auth_roundedT = T_reported_s / 25.0  # 0.0460 s

    min_end_time_exact = 20.0 * T_theory_s
    # Shortest 2-decimal endTime that still covers >= 20 puffing periods
    end_time_auth_exact = math.ceil(min_end_time_exact * 100.0) / 100.0
    cycles_exact = end_time_auth_exact / T_theory_s
    end_time_auth_roundedT = 20.0 * T_reported_s  # 23.00 s

    # Including ~8.00 s initial transient cleared (three_grid_study_outputs.txt line 120)
    t_transient_s = 8.00
    end_time_incl_transient_s = end_time_auth_exact + t_transient_s
    end_time_ref_dict_s = 60.00

    # Wall-clock projection basis (Falk email 10/09/2025 + case_fine in three_grid_study_outputs.txt)
    study_fine_wall_h = 5.0 + 45.0 / 60.0  # 5h 45m = 5.75 h = 345 min
    study_fine_t_sim_s = 40.00
    wall_rate_h_per_s = study_fine_wall_h / study_fine_t_sim_s  # 0.14375 h/s
    wall_rate_min_per_s = wall_rate_h_per_s * 60.0  # 8.625 min/s

    n_cases_matrix = 6  # SOW Sec 3.1: 2 directions x 3 wind speeds

    one_case_2310_h = end_time_auth_exact * wall_rate_h_per_s
    matrix_2310_h = n_cases_matrix * one_case_2310_h

    one_case_2300_h = end_time_auth_roundedT * wall_rate_h_per_s
    matrix_2300_h = n_cases_matrix * one_case_2300_h

    one_case_3110_h = end_time_incl_transient_s * wall_rate_h_per_s
    matrix_3110_h = n_cases_matrix * one_case_3110_h

    one_case_6000_h = end_time_ref_dict_s * wall_rate_h_per_s
    matrix_6000_h = n_cases_matrix * one_case_6000_h

    # Attempt 3 actual wall clock (SLURM Job 41304)
    attempt3_wall_s = 24060.0
    attempt3_wall_h = attempt3_wall_s / 3600.0  # 6h 41m 00s = 6.6833 h
    attempt3_cpu_h = 424.3
    attempt3_cores = 64

    ratio_att3_vs_2310 = attempt3_wall_h / one_case_2310_h
    ratio_att3_vs_3110 = attempt3_wall_h / one_case_3110_h
    ratio_att3_vs_6000 = attempt3_wall_h / one_case_6000_h

    # Production mesh cellZone sum check (log.snappyHexMesh_20251009.txt)
    cell_zones = {
        "atmosphere": 9872108,
        "outerLeaf": 582214,
        "cavity": 212486,
        "innerLeaf": 460872,
        "ties": 87182,
    }
    total_prod_cells = sum(cell_zones.values())
    assert total_prod_cells == 11214862, f"Cell sum mismatch: {total_prod_cells}"

    # Estimated minimum cell edge length from Min volume
    dx_min_study_fine_m = (0.001936) ** (1.0 / 3.0)  # 0.1246 m
    dx_min_prod_m = (3.02e-6) ** (1.0 / 3.0)  # 0.01445 m
    dx_ratio = dx_min_study_fine_m / dx_min_prod_m

    results = {
        "theory": {
            "D_fire_m": D_fire_m,
            "f_theory_hz": f_theory_hz,
            "T_theory_s": T_theory_s,
            "buoyancy_velocity_m_s": buoy_vel,
            "froude_numbers": fr_vals,
            "D_star_m": D_star_m,
            "Dstar_dx_bg_0p5": Dstar_dx_bg,
            "Dstar_dx_refined_0p125": Dstar_dx_refined,
        },
        "attempt3_plateau": {
            "n_samples_total": len(iters),
            "n_samples_plateau_400_800": len(plateau),
            "Ux_initial_min": float(np.min(ux_arr)),
            "Ux_initial_max": float(np.max(ux_arr)),
            "Ux_initial_mean": float(np.mean(ux_arr)),
            "Uy_initial_min": float(np.min(uy_arr)),
            "Uy_initial_max": float(np.max(uy_arr)),
            "Uz_initial_min": float(np.min(uz_arr)),
            "Uz_initial_max": float(np.max(uz_arr)),
            "p_initial_min": float(np.min(p_arr)),
            "p_initial_max": float(np.max(p_arr)),
            "p_initial_mean": float(np.mean(p_arr)),
            "h_initial_min": float(np.min(h_arr)),
            "h_initial_max": float(np.max(h_arr)),
            "T_initial_min": float(np.min(t_arr)),
            "T_initial_max": float(np.max(t_arr)),
            "reported_T_s": T_reported_s,
            "reported_f_hz": f_reported_hz,
            "pct_diff_reported_T_vs_exact_theory": pct_diff_T_exact,
            "pct_diff_reported_f_vs_exact_theory": pct_diff_f_exact,
            "pct_agreement_reported_T": pct_agreement_T,
            "pct_agreement_reported_f": pct_agreement_f,
            "fitted_Ux_period_iters": float(T_fit_iter_ux),
            "fitted_Ux_period_s_at_dt0p01": float(T_fit_s_ux),
            "fitted_Ux_freq_hz_at_dt0p01": float(f_fit_hz_ux),
            "fitted_Ux_R2": float(R2_ux),
            "fitted_Ux_pct_diff_T_vs_exact": float(pct_diff_fit_ux_T),
            "fitted_p_period_iters": float(T_fit_iter_p),
            "fitted_p_R2": float(R2_p),
        },
        "authorized_controlDict": {
            "max_writeInterval_exact_s": max_write_interval_exact,
            "writeInterval_auth_4dec_s": write_interval_auth_exact,
            "samples_per_period_at_auth": samples_per_period_exact,
            "writeInterval_roundedT_s": write_interval_auth_roundedT,
            "min_endTime_exact_s": min_end_time_exact,
            "endTime_auth_2dec_s": end_time_auth_exact,
            "cycles_at_auth_endTime": cycles_exact,
            "endTime_roundedT_s": end_time_auth_roundedT,
            "endTime_incl_8s_transient_s": end_time_incl_transient_s,
            "endTime_ref_dict_s": end_time_ref_dict_s,
        },
        "wall_clock": {
            "study_fine_wall_h": study_fine_wall_h,
            "study_fine_t_sim_s": study_fine_t_sim_s,
            "rate_h_per_s": wall_rate_h_per_s,
            "rate_min_per_s": wall_rate_min_per_s,
            "one_case_2310_h": one_case_2310_h,
            "one_case_2310_hm": fmt_hm(one_case_2310_h),
            "matrix_6_2310_h": matrix_2310_h,
            "matrix_6_2310_hm": fmt_hm(matrix_2310_h),
            "one_case_2300_h": one_case_2300_h,
            "one_case_2300_hm": fmt_hm(one_case_2300_h),
            "matrix_6_2300_h": matrix_2300_h,
            "matrix_6_2300_hm": fmt_hm(matrix_2300_h),
            "one_case_3110_h": one_case_3110_h,
            "one_case_3110_hm": fmt_hm(one_case_3110_h),
            "matrix_6_3110_h": matrix_3110_h,
            "matrix_6_3110_hm": fmt_hm(matrix_3110_h),
            "one_case_6000_h": one_case_6000_h,
            "one_case_6000_hm": fmt_hm(one_case_6000_h),
            "matrix_6_6000_h": matrix_6000_h,
            "matrix_6_6000_hm": fmt_hm(matrix_6000_h),
            "attempt3_wall_s": attempt3_wall_s,
            "attempt3_wall_h": attempt3_wall_h,
            "attempt3_wall_hm": fmt_hm(attempt3_wall_h),
            "attempt3_cpu_h": attempt3_cpu_h,
            "attempt3_cores": attempt3_cores,
            "ratio_att3_vs_2310": ratio_att3_vs_2310,
            "ratio_att3_vs_3110": ratio_att3_vs_3110,
            "ratio_att3_vs_6000": ratio_att3_vs_6000,
        },
        "mesh_comparison": {
            "production_cell_zones": cell_zones,
            "production_total_cells": total_prod_cells,
            "study_fine_total_cells": 11196000,
            "dx_min_study_fine_m": dx_min_study_fine_m,
            "dx_min_prod_m": dx_min_prod_m,
            "dx_min_ratio": dx_ratio,
        },
    }

    with open(OUT_JSON, "w") as f:
        json.dump(results, f, indent=2)

    # Print summary
    print("=== CFDME-2025-041 RESIDUAL & CONVERGENCE ANALYSIS ===")
    print(f"Cetegen-Ahmed (D = {D_fire_m:.1f} m): f = {f_theory_hz:.6f} Hz ({f_theory_hz:.2f} Hz), T = {T_theory_s:.6f} s ({T_theory_s:.2f} s)")
    print(f"Reported in attempt 3 log:  f = {f_reported_hz:.6f} Hz ({f_reported_hz:.2f} Hz), T = {T_reported_s:.2f} s")
    print(f"Closeness (reported vs exact theory): T diff = {pct_diff_T_exact:+.2f}% ({pct_agreement_T:.2f}% agreement); f diff = {pct_diff_f_exact:+.2f}% ({pct_agreement_f:.2f}% agreement)")
    print(f"Sinusoid fit on logged Ux plateau (iter 400-800): period = {T_fit_iter_ux:.1f} iters ({T_fit_s_ux:.2f} s at dt=0.01 s), R^2 = {R2_ux:.4f}")
    print(f"Plateau Ux initial residual: {np.min(ux_arr):.2e} to {np.max(ux_arr):.2e} (mean {np.mean(ux_arr):.2e})")
    print(f"Plateau p  initial residual: {np.min(p_arr):.2e} to {np.max(p_arr):.2e} (mean {np.mean(p_arr):.2e})")
    print(f"\nAuthorized controlDict (exact theory T = {T_theory_s:.6f} s):")
    print(f"  writeInterval <= {max_write_interval_exact:.6f} s -> {write_interval_auth_exact:.4f} s ({samples_per_period_exact:.2f} samples/period)")
    print(f"  endTime       >= {min_end_time_exact:.4f} s -> {end_time_auth_exact:.2f} s ({cycles_exact:.4f} cycles)")
    print(f"  (From rounded T=1.15 s: writeInterval = {write_interval_auth_roundedT:.4f} s, endTime = {end_time_auth_roundedT:.2f} s)")
    print(f"  (Ref dict controlDict: writeInterval = 0.1000 s, endTime = 60.00 s)")
    print(f"\nSolver wall-clock projection (rate = {wall_rate_min_per_s:.3f} min/s = {wall_rate_h_per_s:.5f} h/s from case_fine 5h 45m / 40.00 s):")
    print(f"  1 case @ 23.10 s: {fmt_hm(one_case_2310_h)} ({one_case_2310_h:.3f} h) | 6-case matrix: {fmt_hm(matrix_2310_h)} ({matrix_2310_h:.3f} h)")
    print(f"  1 case @ 23.00 s: {fmt_hm(one_case_2300_h)} ({one_case_2300_h:.3f} h) | 6-case matrix: {fmt_hm(matrix_2300_h)} ({matrix_2300_h:.3f} h)")
    print(f"  1 case @ 31.10 s (incl 8 s transient): {fmt_hm(one_case_3110_h)} | 6-case matrix: {fmt_hm(matrix_3110_h)}")
    print(f"  1 case @ 60.00 s (ref dict): {fmt_hm(one_case_6000_h)} | 6-case matrix: {fmt_hm(matrix_6000_h)}")
    print(f"  Attempt 3 actual consumed (64 cores): {fmt_hm(attempt3_wall_h)} ({attempt3_wall_s:.0f} s, {attempt3_cpu_h:.1f} CPU-h)")
    print(f"  Ratio Attempt 3 / 1 authorized case (23.10 s): {ratio_att3_vs_2310:.2f}x")
    print(f"  Ratio Attempt 3 / 1 case incl transient (31.10 s): {ratio_att3_vs_3110:.2f}x")
    print(f"  Ratio Attempt 3 / 1 ref case (60.00 s): {ratio_att3_vs_6000:.2f}x")

    # --- Plot 1: Residual history & plateau ---
    all_n = np.array([r["iter"] for r in iters], dtype=float)
    all_ux = np.array([r["residuals"]["Ux"]["initial"] for r in iters], dtype=float)
    all_p = np.array([r["residuals"]["p"]["initial"] for r in iters], dtype=float)
    all_h = np.array([r["residuals"]["h"]["initial"] for r in iters], dtype=float)
    all_k = np.array([r["residuals"]["k"]["initial"] for r in iters], dtype=float)

    fig, ax = plt.subplots(figsize=(8.2, 4.4), dpi=180)
    ax.axvspan(400, 800, color="#FDEBD0", alpha=0.55, label="Periodic plateau (iter 400–800)")
    ax.semilogy(all_n, all_ux, "o-", color="#1B4F72", lw=1.6, ms=3.5, label="Ux initial residual")
    ax.semilogy(all_n, all_p, "s-", color="#B03A2E", lw=1.5, ms=3.2, label="p initial residual")
    ax.semilogy(all_n, all_h, "^--", color="#1E8449", lw=1.2, ms=3.0, alpha=0.85, label="h initial residual")
    ax.semilogy(all_n, all_k, "d:", color="#6C3483", lw=1.2, ms=2.8, alpha=0.85, label="k initial residual")

    # Sinusoid fit overlay on plateau
    x_fine = np.linspace(400, 800, 300)
    ax.semilogy(x_fine, sine_model(x_fine, *popt_ux), "-", color="#2E86C1", lw=1.0, alpha=0.7,
                label=f"Ux sinusoid fit (T={T_fit_iter_ux:.0f} iters, R²={R2_ux:.2f})")

    ax.axhline(1e-5, color="#1B4F72", ls=":", lw=0.9, alpha=0.6)
    ax.text(10, 1.15e-5, "Initial Ux tol (1e-5)", fontsize=7, color="#1B4F72")
    ax.axhline(1e-6, color="#B03A2E", ls=":", lw=0.9, alpha=0.6)
    ax.text(10, 1.15e-6, "Initial p tol (1e-6)", fontsize=7, color="#B03A2E")

    ax.axvline(500, color="#7D6608", ls="--", lw=0.9, alpha=0.7)
    ax.text(505, 0.25, "iter 500:\nUx tol→1e-4", fontsize=6.8, color="#7D6608")
    ax.axvline(700, color="#7D6608", ls="--", lw=0.9, alpha=0.7)
    ax.text(705, 0.08, "iter 700:\np tol→1e-5", fontsize=6.8, color="#7D6608")

    ax.set_xlabel("Outer Iteration Count (SIMPLE Pseudo-Time Index)")
    ax.set_ylabel("Initial Residual (dimensionless, log scale)")
    ax.set_title("Attempt 3 (SLURM Job 41304): Steady SIMPLE Residual Decay and Buoyancy-Driven Plateau", fontsize=10, fontweight="bold")
    ax.set_xlim(0, 815)
    ax.set_ylim(5e-7, 2.0)
    ax.grid(True, which="both", ls=":", alpha=0.35)
    ax.legend(loc="upper right", fontsize=7.2, frameon=True)
    plt.tight_layout()
    plt.savefig(os.path.join(PLOT_DIR, "residual_plateau.png"), dpi=180)
    plt.close(fig)

    # --- Plot 2: Solver wall-clock comparison ---
    labels = [
        "1 Authorized Case\n(23.10 s, 20 cycles)",
        "1 Case incl. 8 s\ntransient (31.10 s)",
        "Attempt 3 Actual\n(64 cores, wasted)",
        "1 Reference Case\n(60.00 s)",
        "6-Case Matrix\n(23.10 s each)",
    ]
    vals = [one_case_2310_h, one_case_3110_h, attempt3_wall_h, one_case_6000_h, matrix_2310_h]
    colors = ["#1B4F72", "#2E86C1", "#B03A2E", "#5D6D7E", "#145A32"]

    fig, ax = plt.subplots(figsize=(7.6, 3.8), dpi=180)
    bars = ax.bar(labels, vals, color=colors, width=0.58, edgecolor="#1C2833", linewidth=0.6)
    for b, v in zip(bars, vals):
        ax.text(
            b.get_x() + b.get_width() / 2.0,
            v + 0.45,
            fmt_hm(v),
            ha="center",
            va="bottom",
            fontsize=8,
            fontweight="bold",
        )
    ax.set_ylabel("Solver Wall Clock (hours)")
    ax.set_title("CFDME-2025-041: Solver Wall Clock Comparison (Linear Projection Basis — NOT Validated)", fontsize=9.8, fontweight="bold")
    ax.set_ylim(0, max(vals) * 1.18)
    ax.grid(axis="y", ls=":", alpha=0.45)
    plt.xticks(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(PLOT_DIR, "wall_clock_comparison.png"), dpi=180)
    plt.close(fig)

    print(f"\nSaved JSON -> {OUT_JSON}")
    print(f"Saved plots -> {PLOT_DIR}/residual_plateau.png, wall_clock_comparison.png")


if __name__ == "__main__":
    main()
