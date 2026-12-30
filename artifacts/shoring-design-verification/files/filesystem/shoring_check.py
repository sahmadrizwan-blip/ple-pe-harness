#!/usr/bin/env python3
"""
Independent First-Principles Verification Calculations
Block B Plant-Room Support of Excavation — Submittal 31-SH-B Rev.1 & Rev.2 (KE-L-2026-0713)
Package A Verification Register Item 048
Birchwood Village Expansion Program — Thornbury State University
Author: Adrian Vance, Owner's Representative Engineer (Thelbridge Project Management Services)
Date: 07/20/2026
"""

import math
import json

def main():
    results = {}

    # ------------------------------------------------------------------
    # GOVERNING PROJECT RECORD INPUTS
    # ------------------------------------------------------------------
    el_grade = 750.0        # Working grade behind wall (ft)
    el_subgrade = 726.0     # Plant-room excavation subgrade (ft)
    el_gwt = 742.0          # Unconfined design water table in upper sand/fill (ft)
    el_clay_top = 738.0     # Top of CL clay aquitard (ft)
    el_aquifer_top = 720.0  # Top of confined SW-GW aquifer (ft)
    el_head_init = 738.0    # Initial unpumped confined piezometric head (ft)
    el_head_ctrl = 726.5    # Rev.2 relief-well controlled confined head (ft)
    el_head_trigger = 727.0 # Rev.2 piezometer stop-work trigger (ft)
    el_anchor = 745.5       # Tieback anchor row elevation (ft)
    el_toe_rev1 = 722.0     # Rev.1 sheet-pile tip elevation (ft)
    el_toe_rev2 = 719.5     # Rev.2 sheet-pile tip elevation (ft)

    gamma_w = 62.4          # Unit weight of water (pcf)
    gamma_fill = 118.0      # Total unit weight, upper fill/SP-SM (pcf) — Index Data / KGI Rev.2
    gamma_clay = 120.0      # Total unit weight, CL clay aquitard (pcf) — Index Data / KGI Rev.2
    gamma_sand = 130.0      # Total unit weight, SW-GW aquifer (pcf) — Index Data / KGI Rev.2
    q_surch = 250.0         # Uniform construction surcharge (psf) — Rev.1 §4.1 / RFI 058

    phi_fill_deg = 32.0     # Drained friction angle, engineered fill (deg) — Rev.1 §3.2
    phi_clay_deg = 26.0     # Drained friction angle, CL clay (deg) — Rev.1 §3.2
    c_clay = 100.0          # Drained cohesion, CL clay (psf) — Rev.1 §3.2

    # Undrained shear strength values in the project record (psf)
    su_kgi_low = 900.0      # KGI-2024-0417 Rev.2 §6.3 lower bound (CONTROLLING)
    su_kgi_mid = 1000.0     # KGI-2024-0417 Rev.2 §6.3 midpoint (CONTROLLING)
    su_kgi_high = 1100.0    # KGI-2024-0417 Rev.2 §6.3 upper bound (CONTROLLING)
    su_kesterline = 1400.0  # Rev.1 §3.2 / Rev.2 R2.4 (UNSUPPORTED; cites nonexistent Table 6.2)
    su_cb_geo = 1820.0      # CB-GEO-004 (UNSUPPORTED; cites nonexistent CU series)

    # Sheet-pile section: PZ-35 Grade 50
    Fy = 50.0               # ksi
    Sx_pz35 = 48.5          # in^3/ft
    I_pz35 = 681.0          # in^4/ft
    H = el_grade - el_subgrade  # 24.0 ft

    # Tieback geometry
    anchor_spacing = 6.0    # ft o.c.
    anchor_incl_deg = 20.0  # deg below horizontal
    free_len = 25.0         # ft
    bond_len = 24.0         # ft (Rev.2 & final Rev.1; Rev.1 §10.1 text says 20 ft)
    total_len = free_len + bond_len
    d_hole_in = 6.0         # in nominal drill hole diameter
    tau_bond_psi = 20.0     # psi (Rev.1 §10.4 / Rev.2 R2.5 — FHWA-IF-99-015 Table 4, dense sand & gravel)

    print("=" * 78)
    print("INDEPENDENT VERIFICATION — SUBMITTAL 31-SH-B REV.1 & REV.2 (KE-L-2026-0713)")
    print("=" * 78)

    # ------------------------------------------------------------------
    # CHECK 1: EXCAVATION BASE HEAVE (DBM §6.2: 0.9W / u >= 1.50)
    # ------------------------------------------------------------------
    t_plug = el_subgrade - el_aquifer_top  # 6.0 ft
    W_plug = t_plug * gamma_clay           # 720.0 psf
    W_fact = 0.9 * W_plug                  # 648.0 psf

    u_unmitigated = (el_head_init - el_aquifer_top) * gamma_w   # 18.0 * 62.4 = 1,123.2 psf
    FS_heave_unmit_unfact = W_plug / u_unmitigated
    FS_heave_unmit_fact = W_fact / u_unmitigated

    u_ctrl = (el_head_ctrl - el_aquifer_top) * gamma_w          # 6.5 * 62.4 = 405.6 psf
    FS_heave_ctrl_unfact = W_plug / u_ctrl
    FS_heave_ctrl_fact = W_fact / u_ctrl

    u_trig = (el_head_trigger - el_aquifer_top) * gamma_w       # 7.0 * 62.4 = 436.8 psf
    FS_heave_trig_fact = W_fact / u_trig

    # Max allowable confined head for FS_heave >= 1.50 (0.9W / u >= 1.50)
    u_max_fact = W_fact / 1.50                                  # 432.0 psf
    h_max_fact = u_max_fact / gamma_w                           # 6.923 ft above El. 720.0
    el_head_max_fact = el_aquifer_top + h_max_fact              # El. 726.92 ft

    # Sensitivity to D2435 initial total unit weight (118.3 pcf, B-06 U3)
    W_plug_d2435 = t_plug * 118.3
    FS_heave_ctrl_d2435 = 0.9 * W_plug_d2435 / u_ctrl
    el_head_max_d2435 = el_aquifer_top + (0.9 * W_plug_d2435 / 1.50) / gamma_w

    print("\n--- 1. BASE HEAVE STABILITY (t_plug = 6.0 ft, DBM §6.2) ---")
    print(f"  Plug weight W = {t_plug:.1f} × {gamma_clay:.1f} = {W_plug:.1f} psf; 0.9W = {W_fact:.1f} psf")
    print(f"  Unmitigated (head El. {el_head_init:.1f}): u = {u_unmitigated:.1f} psf")
    print(f"    FS (unfactored W/u)   = {FS_heave_unmit_unfact:.3f}  (<< 1.50 — FAIL)")
    print(f"    FS (factored 0.9W/u)  = {FS_heave_unmit_fact:.3f}  (<< 1.50 — FAIL)")
    print(f"  Rev.2 Controlled (head El. {el_head_ctrl:.1f}): u = {u_ctrl:.1f} psf")
    print(f"    FS (unfactored W/u)   = {FS_heave_ctrl_unfact:.3f}")
    print(f"    FS (factored 0.9W/u)  = {FS_heave_ctrl_fact:.3f}  (vs. Kesterline 1.60 — {'OK' if FS_heave_ctrl_fact >= 1.5 else 'FAIL'})")
    print(f"  Rev.2 Stop-Work Trigger (head El. {el_head_trigger:.1f}): u = {u_trig:.1f} psf")
    print(f"    FS (factored 0.9W/u)  = {FS_heave_trig_fact:.3f}  ({'OK' if FS_heave_trig_fact >= 1.5 else 'BELOW 1.50!'})")
    print(f"  Max permissible head for 0.9W/u = 1.50: El. {el_head_max_fact:.2f} ft (hw = {h_max_fact:.3f} ft)")
    print(f"  Sensitivity (B-06 U3 γ_t = 118.3 pcf): FS_ctrl = {FS_heave_ctrl_d2435:.3f}, max head = El. {el_head_max_d2435:.2f} ft")

    results['base_heave'] = {
        't_plug_ft': t_plug, 'W_psf': W_plug, 'W_09_psf': W_fact,
        'u_unmit_psf': u_unmitigated, 'FS_unmit_unfact': FS_heave_unmit_unfact,
        'FS_unmit_fact': FS_heave_unmit_fact,
        'u_ctrl_psf': u_ctrl, 'FS_ctrl_fact': FS_heave_ctrl_fact,
        'u_trig_psf': u_trig, 'FS_trig_fact': FS_heave_trig_fact,
        'el_head_max_fact': el_head_max_fact,
        'FS_ctrl_d2435': FS_heave_ctrl_d2435,
    }

    # ------------------------------------------------------------------
    # CHECK 2: LAYERED EFFECTIVE-STRESS + HYDROSTATIC LOADING (R2.3)
    # ------------------------------------------------------------------
    Ka_fill = math.tan(math.radians(45.0 - phi_fill_deg / 2.0)) ** 2
    Ka_clay = math.tan(math.radians(45.0 - phi_clay_deg / 2.0)) ** 2
    gamma_fill_b = gamma_fill - gamma_w  # 55.6 pcf
    gamma_clay_b = gamma_clay - gamma_w  # 57.6 pcf

    # Integrate exact active soil + surcharge pressure from El. 750.0 to El. 726.0
    # Segment 1: El. 750.0 to El. 742.0 (8 ft, fill above GWT, dry)
    # Segment 2: El. 742.0 to El. 738.0 (4 ft, fill below GWT, buoyant)
    # Segment 3: El. 738.0 to El. 726.0 (12 ft, clay below GWT, buoyant, c'=0 per Rev.2 check)
    def integrate_layer(el_top, el_bot, sv_top, gamma_eff, Ka, c_prime=0.0):
        h = el_top - el_bot
        pa_top = max(0.0, Ka * sv_top - 2 * c_prime * math.sqrt(Ka))
        sv_bot = sv_top + gamma_eff * h
        pa_bot = max(0.0, Ka * sv_bot - 2 * c_prime * math.sqrt(Ka))
        P = 0.5 * (pa_top + pa_bot) * h
        # centroid below el_top
        if (pa_top + pa_bot) > 0:
            y_bar = (h / 3.0) * (pa_top + 2 * pa_bot) / (pa_top + pa_bot)
        else:
            y_bar = h / 2.0
        el_bar = el_top - y_bar
        arm = el_anchor - el_bar
        M = P * arm
        return {'el_top': el_top, 'el_bot': el_bot, 'h': h,
                'sv_top': sv_top, 'sv_bot': sv_bot,
                'pa_top': pa_top, 'pa_bot': pa_bot,
                'P': P, 'el_bar': el_bar, 'arm': arm, 'M': M}

    s1 = integrate_layer(750.0, 742.0, q_surch, gamma_fill, Ka_fill)
    s2 = integrate_layer(742.0, 738.0, s1['sv_bot'], gamma_fill_b, Ka_fill)
    s3 = integrate_layer(738.0, 726.0, s2['sv_bot'], gamma_clay_b, Ka_clay, c_prime=0.0)

    P_soil = s1['P'] + s2['P'] + s3['P']
    M_soil = s1['M'] + s2['M'] + s3['M']
    arm_soil_eff = M_soil / P_soil

    # Also check with c' = 100 psf in clay (for comparison)
    s3_c = integrate_layer(738.0, 726.0, s2['sv_bot'], gamma_clay_b, Ka_clay, c_prime=c_clay)
    P_soil_c = s1['P'] + s2['P'] + s3_c['P']
    M_soil_c = s1['M'] + s2['M'] + s3_c['M']

    # Hydrostatic water pressure behind wall, El. 742.0 to El. 726.0 (hw = 16.0 ft)
    hw_wall = el_gwt - el_subgrade  # 16.0 ft
    Pw = 0.5 * gamma_w * hw_wall ** 2  # 7,987.2 lb/ft
    el_w = el_subgrade + hw_wall / 3.0  # 731.333 ft
    arm_w = el_anchor - el_w            # 14.167 ft
    Mw = Pw * arm_w                     # 113,152.0 ft-lb/ft

    P_total = P_soil + Pw
    M_total = M_soil + Mw

    # Total vertical overburden behind wall at subgrade El. 726.0
    sigma_v0 = q_surch + 12.0 * gamma_fill + 12.0 * gamma_clay  # 3,106.0 psf

    print("\n--- 2. LAYERED ACTIVE EARTH + HYDROSTATIC LOADING (El. 750.0 to El. 726.0) ---")
    print(f"  Ka_fill (φ'=32°) = {Ka_fill:.5f};  Ka_clay (φ'=26°) = {Ka_clay:.5f}")
    for nm, s in [('Seg 1 (Fill dry 750–742)', s1), ('Seg 2 (Fill sub 742–738)', s2), ('Seg 3 (Clay sub 738–726, c\'=0)', s3)]:
        print(f"  {nm}: σ'v = {s['sv_top']:.1f}→{s['sv_bot']:.1f} psf, pa = {s['pa_top']:.1f}→{s['pa_bot']:.1f} psf, P = {s['P']:.2f} lb/ft, arm = {s['arm']:.3f} ft, M = {s['M']:.1f} ft-lb/ft")
    print(f"  Total Psoil (c'=0)   = {P_soil:.2f} lb/ft  (Kesterline Rev.2: 11,622.8 lb/ft, diff = {P_soil - 11622.8:+.2f} lb/ft)")
    print(f"  Eff. arm about 745.5 = {arm_soil_eff:.3f} ft  (Kesterline Rev.2: 10.681 ft)")
    print(f"  Total Msoil          = {M_soil:.1f} ft-lb/ft  (Kesterline Rev.2: 124,141 ft-lb/ft)")
    print(f"  (Check with c'=100 psf: Psoil = {P_soil_c:.2f} lb/ft, Msoil = {M_soil_c:.1f} ft-lb/ft)")
    print(f"  Hydrostatic Pw       = {Pw:.2f} lb/ft at El. {el_w:.3f}, arm = {arm_w:.3f} ft, Mw = {Mw:.1f} ft-lb/ft  (Kesterline Rev.2: 7,987.2 / 113,152)")
    print(f"  TOTAL P_driv         = {P_total:.2f} lb/ft  (Kesterline Rev.2: 19,610 lb/ft)")
    print(f"  TOTAL M_driv (745.5) = {M_total:.1f} ft-lb/ft  (Kesterline Rev.2: 237,293 ft-lb/ft)")
    print(f"  Total σv0 at 726.0   = {sigma_v0:.1f} psf  (Kesterline Rev.2: 3,106 psf)")

    # ------------------------------------------------------------------
    # CHECK 3: SHEET-PILE TOE EMBEDMENT (R2.4) — su CONFLICT!
    # ------------------------------------------------------------------
    D_rev2 = el_subgrade - el_toe_rev2  # 6.5 ft
    el_mid_toe = el_subgrade - D_rev2 / 2.0  # 722.75 ft
    z_p = el_anchor - el_mid_toe  # 22.75 ft

    print("\n--- 3. SHEET-PILE TOE EMBEDMENT (D = 6.5 ft, tip El. 719.5 — 0.5 ft INTO SW-GW!) ---")
    su_cases = [
        ("KGI Rev.2 §6.3 low", su_kgi_low),
        ("KGI Rev.2 §6.3 mid", su_kgi_mid),
        ("KGI Rev.2 §6.3 high", su_kgi_high),
        ("Kesterline Rev.1/R2", su_kesterline),
        ("CB-GEO-004 (ref only)", su_cb_geo),
    ]
    toe_results = []
    for label, su in su_cases:
        pn = 4.0 * su - sigma_v0
        Pp = pn * D_rev2
        MR = Pp * z_p
        FS_toe = MR / M_total
        # Required D for FS_toe = 1.50 (solving pn * D * (19.5 + D/2) = 1.5 * M_total)
        # 0.5*pn*D^2 + 19.5*pn*D - 1.5*M_total = 0
        if pn > 0:
            a = 0.5 * pn
            b = (el_anchor - el_subgrade) * pn
            c = -1.5 * M_total
            D_req = (-b + math.sqrt(b*b - 4*a*c)) / (2*a)
            el_toe_req = el_subgrade - D_req
        else:
            D_req = float('inf')
            el_toe_req = float('-inf')
        toe_results.append({'label': label, 'su': su, 'pn': pn, 'Pp': Pp, 'MR': MR, 'FS_toe': FS_toe, 'D_req': D_req, 'el_toe_req': el_toe_req})
        print(f"  {label:22s}: su = {su:6.0f} psf | pn = {pn:7.1f} psf | Pp = {Pp:8.1f} lb/ft | MR = {MR:9.0f} ft-lb/ft | FS = {FS_toe:5.2f} | D_req(FS=1.5) = {D_req:5.2f} ft (tip El. {el_toe_req:6.2f})")

    # Cross-check: also check net passive using active side effective stress vs passive undrained
    # Note: Kesterline R2.4 omits active soil & water pressure BELOW subgrade (El. 726.0 to El. 719.5)
    # because they assume the 4su - sigma_v0 formulation already accounts for active pressure behind the toe
    # (which IS standard for undrained net passive in clay: pp - pa = (sv0 + 2su) - (sv0 - 2su) = 4su - sv0_exc).
    # Note: in our check above we used Kesterline's own formula pn = 4*su - sigma_v0 to isolate the su error!

    # ------------------------------------------------------------------
    # CHECK 4: TIEBACK GROUND ANCHOR DESIGN (R2.5)
    # ------------------------------------------------------------------
    Pp_kest = (4 * su_kesterline - sigma_v0) * D_rev2  # 16,211 lb/ft
    Pp_allow_kest = Pp_kest / 1.50                     # 10,807.3 lb/ft
    Th_kest = P_total - Pp_allow_kest                  # 8,802.7 lb/ft
    T_design_kest = (Th_kest * anchor_spacing) / math.cos(math.radians(anchor_incl_deg)) / 1000.0  # kips

    Q_ult_bond = math.pi * d_hole_in * (bond_len * 12.0) * tau_bond_psi / 1000.0  # kips
    FS_bond_kest = Q_ult_bond / T_design_kest

    # Actual anchor geometry elevations!
    sin_20 = math.sin(math.radians(anchor_incl_deg))
    cos_20 = math.cos(math.radians(anchor_incl_deg))
    el_free_end = el_anchor - free_len * sin_20
    el_bond_end = el_anchor - total_len * sin_20
    horiz_free = free_len * cos_20
    horiz_total = total_len * cos_20
    req_free_len_to_720 = (el_anchor - el_aquifer_top) / sin_20

    # Anchor demand using actual KGI su (if wall were somehow stabilized with required Pp):
    # At limiting equilibrium with FS_toe = 1.50, Pp_allow = MR_req / (1.50 * z_p) = M_total / z_p
    # Wait: if su = 1,000 psf, even at D = 6.0 ft (base of clay El. 720.0), Pp = 894 * 6 = 5,364 lb/ft!
    Pp_su1000_6ft = (4 * su_kgi_mid - sigma_v0) * 6.0
    Th_su1000_6ft = P_total - Pp_su1000_6ft / 1.50
    T_design_su1000_6ft = (Th_su1000_6ft * anchor_spacing) / cos_20 / 1000.0

    # Anchor bond capacity if actually in CL clay (illustrative FHWA-IF-99-015 pressure-grouted clay ~ 6-10 psi?
    # Note: let's report as illustrative check only since site-specific clay bond stress is not tested in KGI Rev.2)
    Q_bond_at_8psi = math.pi * d_hole_in * (bond_len * 12.0) * 8.0 / 1000.0
    Q_bond_at_10psi = math.pi * d_hole_in * (bond_len * 12.0) * 10.0 / 1000.0

    print("\n--- 4. TIEBACK GROUND ANCHOR DESIGN (El. 745.5, 20° below horiz., 6 ft c/c) ---")
    print(f"  Using Kesterline su=1,400: Pp_allow = {Pp_allow_kest:.1f} lb/ft, Th = {Th_kest:.1f} lb/ft, Tdesign = {T_design_kest:.2f} kips (claimed 56.2 kips)")
    print(f"  Qult (τ=20 psi, Lb=24 ft, d=6 in) = {Q_ult_bond:.2f} kips (claimed 108.6 kips)")
    print(f"  FS_bond (Kesterline Tdesign) = {FS_bond_kest:.3f}  (claimed 1.93 — NOTE: < 2.00 typical FHWA-IF-99-015!)")
    print(f"  Tendon: (4) 0.6-in Gr.270 -> GUTS = 234.4 kips, 0.6*GUTS = 140.6 kips (DCR = {T_design_kest/140.0:.2f})")
    print(f"  Proof test = 1.33 * {T_design_kest:.2f} = {1.33*T_design_kest:.2f} kips (claimed 74.8 kips); Lock-off = 0.75 * {T_design_kest:.2f} = {0.75*T_design_kest:.2f} kips (claimed 42.2 kips)")
    print(f"  *** CRITICAL GEOMETRY CHECK ***")
    print(f"    Free length end (25 ft @ 20°): El. {el_free_end:.2f} ft  (horiz = {horiz_free:.2f} ft behind wall)")
    print(f"    Bond zone end   (49 ft @ 20°): El. {el_bond_end:.2f} ft  (horiz = {horiz_total:.2f} ft behind wall)")
    print(f"    CL clay aquitard interval: El. 738.0 to El. 720.0 -> 100% OF BOND ZONE IS IN CL CLAY, NOT SW-GW!")
    print(f"    Free length needed just to reach top of SW-GW (El. 720.0) @ 20°: {req_free_len_to_720:.1f} ft (vs. 25 ft provided!)")
    print(f"    (Check Rev.1 §10.1 bond length conflict: text says 20 ft, drawing/§10.4 says 24 ft; Rev.2 says 24 ft.)")
    print(f"    With su=1,000 psf & D=6.0 ft: Pp = {Pp_su1000_6ft:.0f} lb/ft, Th = {Th_su1000_6ft:.0f} lb/ft, Tdesign = {T_design_su1000_6ft:.1f} kips")
    print(f"    Illustrative clay bond capacity (24 ft, d=6 in): @ 8 psi -> {Q_bond_at_8psi:.1f} kips; @ 10 psi -> {Q_bond_at_10psi:.1f} kips")

    # ------------------------------------------------------------------
    # CHECK 5: SHEET-PILE FLEXURE (R2.6) — PZ-35 GRADE 50
    # ------------------------------------------------------------------
    # Numerical integration of shear V(z) and moment M(z) from El. 750.0 down to El. 726.0
    # using exact layered effective-stress + hydrostatic pressure and anchor force Th_kest at El. 745.5
    def p_active_total(el):
        # Returns total horizontal active pressure (soil effective + surcharge + hydrostatic water) at elevation el
        if el > el_gwt:
            sv_eff = q_surch + gamma_fill * (el_grade - el)
            p_soil = Ka_fill * sv_eff
            p_w = 0.0
        elif el > el_clay_top:
            sv_eff = q_surch + gamma_fill * (el_grade - el_gwt) + gamma_fill_b * (el_gwt - el)
            p_soil = Ka_fill * sv_eff
            p_w = gamma_w * (el_gwt - el)
        else:
            sv_eff = q_surch + gamma_fill * (el_grade - el_gwt) + gamma_fill_b * (el_gwt - el_clay_top) + gamma_clay_b * (el_clay_top - el)
            p_soil = Ka_clay * sv_eff
            p_w = gamma_w * (el_gwt - el)
        return p_soil + p_w

    dz = 0.001
    n_steps = int(H / dz)
    V = 0.0
    M = 0.0
    M_max = 0.0
    el_M_max = el_grade
    anchor_applied = False
    for i in range(n_steps):
        el_top = el_grade - i * dz
        el_mid = el_top - 0.5 * dz
        el_bot = el_top - dz
        if (not anchor_applied) and el_top <= el_anchor:
            V -= Th_kest
            anchor_applied = True
        p_mid = p_active_total(el_mid)
        V_prev = V
        V += p_mid * dz
        M += 0.5 * (V_prev + V) * dz
        if abs(M) > M_max:
            M_max = abs(M)
            el_M_max = el_mid

    M_max_kipft = M_max / 1000.0
    Fb_allow = 0.60 * Fy
    M_allow = Fb_allow * Sx_pz35 / 12.0  # 121.25 kip-ft/ft
    FS_flex = M_allow / M_max_kipft

    print("\n--- 5. SHEET-PILE FLEXURAL CHECK (PZ-35 Gr. 50, Sx = 48.5 in^3/ft) ---")
    print(f"  Using Rev.2 loading & Th = {Th_kest:.1f} lb/ft at El. 745.5:")
    print(f"    Max span moment Mmax = {M_max_kipft:.2f} kip-ft/ft at El. {el_M_max:.2f} ft  (Kesterline Rev.2: 62.4 kip-ft/ft at El. 733.1)")
    print(f"    Allowable moment Mallow = {M_allow:.2f} kip-ft/ft  (Kesterline Rev.2: 121 kip-ft/ft)")
    print(f"    FS_flex = {FS_flex:.2f}  (Kesterline Rev.2: 1.94 >= 1.50 — OK for Rev.2 reaction)")

    # ------------------------------------------------------------------
    # CHECK 6: REV.1 LOAD SUMMARY EQUILIBRIUM CHECK (FOR COMPLETENESS)
    # ------------------------------------------------------------------
    # Rev.1 had dry excavation, blended profile (gamma=119, Ka=0.333), toe at El. 722.0
    # Check Rev.1 §7.2-§7.4 and §10.5
    pa_sub_rev1 = 0.333 * 119.0 * 24.0  # 951.0 psf
    print("\n--- 6. REV.1 HISTORICAL CHECKS (SUPERSEDED BY REV.2, FOR TRACEABILITY) ---")
    print(f"  Rev.1 dry-excavation active soil pressure at subgrade: {pa_sub_rev1:.1f} psf (Rev.1: 950 psf)")
    print(f"  Rev.1 toe embedment D = 4.0 ft vs. Rev.1 closed-form d_req = 4.5 ft (shortfall 11.1%)")
    print(f"  Rev.1 bond FS = 108.6 / 100.3 = {108.573 / 100.3:.2f} (Rev.1 Table §10.5: DCR = 0.92, FS = 1.09!)")
    print(f"  Rev.1 proof test = 133 kips vs. tendon design strength 140 kips (DCR = 0.95)")
    print(f"  Rev.1 base heave: NOT CHECKED (omitted completely; actual unmitigated FS = {FS_heave_unmit_fact:.2f})")

    # ------------------------------------------------------------------
    # CHECK 7: IMPACT ON PERMANENT WORK ALREADY BUILT AT BLOCK B
    # ------------------------------------------------------------------
    el_mat_top = 734.5
    el_mat_bot = 731.5
    el_cap_bot = 732.0
    el_pile_cutoff = 732.5
    el_pile_tip_hi = 690.0
    el_pile_tip_lo = 686.0

    print("\n--- 7. IMPACT ON PERMANENT WORK ALREADY BUILT AT BLOCK B ---")
    print(f"  Plant-room subgrade El. {el_subgrade:.1f} vs. Basement mat underside El. {el_mat_bot:.1f}: {el_mat_bot - el_subgrade:.1f} ft BELOW mat underside!")
    print(f"  Plant-room subgrade El. {el_subgrade:.1f} vs. Pile cap underside El. {el_cap_bot:.1f}: {el_cap_bot - el_subgrade:.1f} ft BELOW pile cap underside!")
    print(f"  Plant-room subgrade El. {el_subgrade:.1f} vs. Pile cutoff El. {el_pile_cutoff:.1f}: {el_pile_cutoff - el_subgrade:.1f} ft BELOW pile cutoff!")
    print(f"  48 driven closed-end steel pipe piles (16-in OD, tips El. {el_pile_tip_lo:.0f}–{el_pile_tip_hi:.0f}) penetrate clay & SW-GW across Block B.")
    print(f"  Mat poured 01/12/2026; Piles installed 11/06/2025–11/21/2025; Fill placed 10/06/2025–11/02/2025.")
    print(f"  Rev.2 relief wells (RW-B1 to RW-B4) draw down confined aquifer head from El. 738.0 to El. 726.5 (Δh = 11.5 ft -> Δu = {11.5*gamma_w:.1f} psf).")
    print(f"  That Δσ' = +{11.5*gamma_w:.1f} psf at base of normally-consolidated CL clay (OCR ≈ 1.03) initiates/accelerates virgin consolidation!")

    # Save structured JSON summary
    results.update({
        'loading': {
            'Ka_fill': round(Ka_fill, 5), 'Ka_clay': round(Ka_clay, 5),
            'P_soil_lbft': round(P_soil, 2), 'M_soil_ftlbft': round(M_soil, 1),
            'arm_soil_ft': round(arm_soil_eff, 3),
            'Pw_lbft': round(Pw, 2), 'Mw_ftlbft': round(Mw, 1),
            'P_total_lbft': round(P_total, 2), 'M_total_ftlbft': round(M_total, 1),
            'sigma_v0_psf': round(sigma_v0, 1),
        },
        'toe_embedment': toe_results,
        'tieback': {
            'T_design_kest_kips': round(T_design_kest, 2),
            'Q_ult_bond_24ft_20psi_kips': round(Q_ult_bond, 2),
            'FS_bond_kest': round(FS_bond_kest, 3),
            'el_free_end': round(el_free_end, 2),
            'el_bond_end': round(el_bond_end, 2),
            'req_free_len_to_720_ft': round(req_free_len_to_720, 1),
        },
        'flexure': {
            'M_max_kipft': round(M_max_kipft, 2),
            'el_M_max': round(el_M_max, 2),
            'M_allow_kipft': round(M_allow, 2),
            'FS_flex': round(FS_flex, 2),
        }
    })
    with open('/tmp/shoring_check_results.json', 'w') as f:
        json.dump(results, f, indent=2)
    print("\nSaved structured results to /tmp/shoring_check_results.json")

if __name__ == '__main__':
    main()
