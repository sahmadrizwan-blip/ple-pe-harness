# Technical Memorandum — LES Mesh Resolution Basis Audit (Item 4)

**Project:** CFDME-2025-041 — Ocotillo Additive Structures WUI Wildfire, Phase 1  
**Document Reference:** CFDME-2025-041_resolution_note_revA  
**To:** Marguerite Falk, PE (AZ PE #42798) — Technical Director & Reviewing Engineer  
**From:** Gordon Selby, PE (AZ PE #48213) — Owner & Principal Engineer (prepared for peer-review closure check)  
**Subject:** Peer-Review Checklist Item 4 — LES Resolution Basis (`D*/dx` and Pope Resolved-TKE) on Existing File-Server Record  
**Date:** October 9, 2025  
**Revision:** rev A (Internal Peer-Review Note)  
**Governing Standards:**  
- `CFDME_QA_Verification_Standard_rev3.pdf` (Effective 07/01/2025), §§3, 5, 6  
- `CFDME_Modeling_Standards_Fire_rev4.pdf` (Effective 08/15/2025), §§4, 5  
- `CFDME_Units_SOP_rev2.pdf` (Effective 04/01/2025)  
**Determination:** **ITEM 4 CANNOT CLOSE — HOLD / REMAIN OPEN** pending Verification-section rewrite, existing case-dictionary confirmation (probe/SGS/averaging window), and Reviewing Engineer decision on Pope-only acceptance.

---

## Executive Summary

On the existing file-server record (no new CFD runs executed), Peer-Review Checklist Item 4 for **Phase 1 Report rev B** (`CFDME-2025-041_Phase1_report_revB.docx`) **cannot close**. The report cites a plume resolution index of `D*/dx = 7.5` inside the required `5–10` band by dividing `D* = 3.76 m` by the **background** cell size `dx_bg = 0.5 m`. However, the fire-source refinement zone in the three-grid study (`three_grid_study_outputs.txt`) carries **two additional refinement levels above background**, giving an actual fire-region cell edge length of **`dx_fire = 0.125 m`** (confirmed by `checkMesh` minimum cell volume `0.001936 m³ ≈ 0.125³ = 0.001953 m³`). On the governing fire-region mesh, **`D*/dx_fire = 30.1`** (or **`29.9`** using exact unrounded `D* = 3.742 m`), which **exceeds the upper bound of 10 by approximately 3.0×** and is therefore **NOT MET** under `CFDME_QA_Verification_Standard_rev3` §5.1.

Because §5 accepts **either** `D*/dx` in `5–10` **or** Pope resolved-TKE `≥ 80%` alone, resolution acceptance rests **strictly on §5.2 (Pope resolved-TKE = 84% ≥ 80%, +4 percentage points margin)** — *not* on `D*/dx`. However, the file-server record does **not** record the radius or height of `fireRefinementZone`, the SGS closure name, or the exact Pope averaging-window length; therefore, it cannot yet confirm that the Pope probe at `0.75·D* = 2.82 m` above the source top lies inside the refined fire region.

---

## 1. Plume Resolution Index (`D*/dx`), Cell Size, and Length Scale

### 1.1 Plume Length Scale (`D*`)

From `CFDME-2025-041_scoping_memo_20251008.docx` §5.1, `CFDME-2025-041_Phase1_report_revB.docx` Appendix C, and `three_grid_study_outputs.txt` lines 393–396:

- Fire-source front segment: `L_seg = 3.0 m`
- Fire-source total heat release rate: `Q_dot = 30.1 MW` (`30.1 × 10⁶ W`; exact `h·w·R·L_seg = 18,600 kJ/kg × 0.6 kg/m² × 0.9 m/s × 3.0 m = 30.132 MW`)
- Assumed ambient properties (standard sea-level 20 °C atmosphere): `ρ_∞ = 1.204 kg/m³`, `c_p = 1,005 J/(kg·K)`, `T_∞ = 293.15 K`, `g = 9.81 m/s²`
- Formula (`CFDME_QA_Verification_Standard_rev3` §2):
  $$D^* = \left(\frac{\dot Q}{\rho_\infty c_p T_\infty \sqrt{g}}\right)^{2/5}$$
- **Reported value:** `D* = 3.76 m`
- **Independent Python recomputation (`mesh_resolution_calc.py`):** `30.1 × 10⁶ / (1.204 × 1,005 × 293.15 × √9.81) = 27.0925 m^(5/2)` → **`D* = 3.742 m`** (`+0.47%` rounding difference vs. scoping memo §5.1, which printed `27.08^(2/5) = 3.76 m`, though `27.08^0.4 = 3.742 m`).

### 1.2 Actual Fire-Region Cell Size vs. Background Cell Size

`three_grid_study_outputs.txt` lines 9–10 state explicitly:

> *"Fire-source refinement zone (cylinder over the 3.0 m front segment, 30.1 MW) carries two additional snappy refinement levels above background in every case."*

Two octree/snappy refinement levels divide cell edge length by `2² = 4`. Checking directly against the OpenFOAM `checkMesh` geometry outputs:

| Grid | Total Cells | `dx_bg` (m) | `dx_fire = dx_bg/4` (m) | `dx_fire³` (m³) | `checkMesh` Min Vol (m³) | `D*/dx_bg` (Report Basis) | Band 5–10 (`dx_bg`) | `D*/dx_fire` (Actual Fire Zone) | Band 5–10 (`dx_fire`) |
|---|---|---|---|---|---|---|---|---|---|
| Coarse | 1,410,240 | 1.00 | 0.250 | 0.015625 | 0.015410 | 3.76 | NOT MET (below 5) | **15.0** | **NOT MET (above 10)** |
| Medium | 4,023,680 | 0.70 | 0.175 | 0.005359 | 0.005280 | 5.37 | MET | **21.5** | **NOT MET (above 10)** |
| **Fine (Reporting Grid)** | **11,196,000** | **0.50** | **0.125** | **0.001953** | **0.001936** | **7.52 (7.5)** | MET | **30.1 (29.9 exact)** | **NOT MET (above 10)** |

*Notes:*  
- Minimum face areas corroborate the same factor-of-4 refinement: Fine `0.01547 m² ≈ 0.125² = 0.015625 m²`, Medium `0.0303 m² ≈ 0.175² = 0.030625 m²`, Coarse `0.0619 m² ≈ 0.250² = 0.0625 m²`.  
- Values above the upper bound of `10` are **NOT MET** under the two-sided `5–10` band of `CFDME_QA_Verification_Standard_rev3` §5.1. The standard states that *"values above 10 are wasteful of compute without corresponding gain in fidelity."* Thus the fine grid is **over-resolved**, not under-resolved.  
- To land inside `5–10` for `D* = 3.76 m`, the representative fire-region cell size would need to lie between **`0.376 m` and `0.752 m`**.

### 1.3 Cross-Check Against the Separate Production Mesh (`log.snappyHexMesh_20251009.txt`)

The production conjugate mesh (`11,214,862` cells, domain top `z = 40 m`, distinct from the `11,196,000`-cell fluid-only study mesh with domain top `z = 60 m`) shows the same pattern:

- `L3` (`dx = 0.50 m`, `128,872` cells, labeled *"fine grid target, plume core"*): `D*/dx = 7.52` (inside `5–10`).
- `L4` (`dx = 0.25 m`, `1,316,784` cells, **`refinementBox_plume`**): `D*/dx = 15.0` (**above 10**).
- `L5` (`dx = 0.125 m`, `2,001,117` cells, **`plumeSource.eMesh` within `3.00 m`** and wall boundary layer): `D*/dx = 30.1` (**above 10**).

Thus, in the actual plume and near-source refinement regions of **both** the three-grid study fine mesh and the production mesh, `D*/dx` exceeds the upper bound of `10`.

---

## 2. What Resolution Acceptance Rests On & Decision Needed from Marguerite

Under `CFDME_QA_Verification_Standard_rev3` §5:

- *"For large-eddy simulations, the firm accepts **either** of the following as sufficient evidence that the resolution is adequate in the fire or plume region of interest. **Both are preferred; either alone is acceptable.**"*
  - **§5.1 (`D*/dx` in `5–10`):** **NOT MET** (`30.1 > 10` on the study fine grid fire zone; `15.0` / `30.1` in production `L4` / `L5`).
  - **§5.2 (Pope resolved-TKE `k_res / (k_res + k_sgs) ≥ 0.80`):** **Reported as `0.84` (84%)**, which is **`+4 percentage points`** above the `80%` threshold — **MET on its reported value**, subject to verifying probe location and averaging window (Section 3).

**Consequence:** Because `D*/dx` fails the two-sided `5–10` band, **resolution acceptance cannot rest on §5.1**. It rests **solely on §5.2 (Pope resolved-TKE)**.

**Does this require a decision from Marguerite Falk, PE?**  
- Under §5.2's literal escalation trigger (*"where a physical constraint prevents meeting **either** criterion, the constraint and its consequence shall be stated explicitly in the Verification section and the deliverable escalated to the Reviewing Engineer before release"*), formal escalation is **not strictly triggered solely by `D*/dx > 10`** because Pope is reported as passing and `D*/dx` exceeds the *upper* bound (not insufficient resolution).  
- **However, two explicit Reviewing Engineer decisions/confirmations are required from Marguerite:**
  1. **Pope-alone acceptability for this deliverable:** §5.2 notes *"Meeting both is preferred and is the default expectation for deliverables prepared for authorities-having-jurisdiction or life-safety end use."* Marguerite must confirm whether accepting **Pope alone** is acceptable for the Ocotillo residential WUI Phase 1 report.
  2. **Upper-bound `D*/dx` variance:** Confirm that exceeding `10` (`30.1` in the study fire zone) is documented transparently as over-resolution / compute-efficiency variance without requiring a coarsened rerun (consistent with no new runs being performed).

---

## 3. Pope Probe Location, `fireRefinementZone` Geometry & Missing Records

- **Probe location:** `three_grid_study_outputs.txt` lines 11–12 and 362 state that the centreline probe is located at `z = 0.75·D*` above the source top surface. For `D* = 3.76 m`, **`z = 2.82 m`** above the source top (for exact `D* = 3.742 m`, `2.81 m`).
- **Missing `fireRefinementZone` dimensions (NOT RECORDED):** The workspace files do **not** record the cylinder radius `r` or height `h` of `fireRefinementZone` in the three-grid study. Only its cell count (`1,256,640` cells on the fine grid) is recorded.
- **Volume inference & non-uniqueness:** Multiplying cell count by `dx_fire³` yields an inferred volume of **`V ≈ 2,454 m³`** (consistent across Coarse `2,450 m³` and Medium `2,455 m³`). For a cylinder, `V = π r² h` has **infinitely many `(r, h)` solutions**:
  - If `r = 5.0 m` → `h = 31.25 m` (probe at `2.82 m` **inside**).
  - If `r = 10.0 m` → `h = 7.81 m` (probe at `2.82 m` **inside**).
  - If `r = 15.0 m` → `h = 3.47 m` (probe at `2.82 m` **inside**).
  - If `r = 16.6 m` → `h = 2.84 m` (borderline).
  - If `r ≥ 18.0 m` → `h ≤ 2.41 m` (probe at `2.82 m` **outside**).
- **Finding:** From the existing file-server record alone, **it cannot be verified whether the Pope probe at `z = 2.82 m` lies inside `fireRefinementZone`**. (By contrast, in the separate production mesh, `plumeSource.eMesh` distance refinement extends `3.00 m` at `L5`, which would enclose `2.82 m` above the source top at `z = 0.100 m`, i.e., `z_probe = 2.92 m`; however, `refinementBox_plume` height is likewise not recorded.)
- **Additional unrecorded §3/§6 items in `three_grid_study_outputs.txt`:**
  - Sub-grid-scale (SGS) closure (`Dynamic Smagorinsky` vs. `WALE` per Modeling Standard rev 4 §5) is **NOT RECORDED**.
  - Exact averaging-window length for the fine-grid Pope ratio (`k_res/(k_res+k_sgs) = 0.84`) is **NOT RECORDED** (the fine-grid block prints only `Sample time : t = 40.00 s`; the coarse-grid note mentions transient cleared by `t ~ 8 s` and `20+ puffing cycles`).

---

## 4. Site Ambient Conditions vs. Standard-Atmosphere `D*`

The values used to compute `D*` (`ρ_∞ = 1.204 kg/m³`, `c_p = 1,005 J/(kg·K)`, `T_∞ = 293.15 K` / `20.0 °C`) are **standard sea-level 20 °C air** (`P_std = 101,325 Pa`), **not** the Avra Valley WUI site design envelope (`35–42 °C` / `308.15–315.15 K`, `10–25% RH`, per `site_met_avra_valley_2015-2024.csv` and SOW §3.1).

**Physical effect on `D*` (computed in `mesh_resolution_calc.py`):**

| Scenario | `P_∞` (Pa) | `T_∞` (K) | `ρ_∞` (kg/m³) | `D*` (m) | Change vs. Baseline | `D* / 0.125 m` |
|---|---|---|---|---|---|---|
| Report baseline (SL, 20 °C) | 101,325 | 293.15 | 1.2040 | 3.742 | 0.00% | 29.94 |
| SL, site `T = 35 °C` (ideal-gas `ρ`) | 101,325 | 308.15 | 1.1455 | 3.741 | −0.04% | 29.93 |
| SL, site `T = 42 °C` (ideal-gas `ρ`) | 101,325 | 315.15 | 1.1200 | 3.739 | −0.08% | 29.91 |
| *Inconsistent:* fixed `ρ = 1.204`, `T = 35 °C` | — | 308.15 | 1.2040 | 3.668 | −1.98% | 29.35 |
| *Inconsistent:* fixed `ρ = 1.204`, `T = 42 °C` | — | 315.15 | 1.2040 | 3.636 | −2.85% | 29.08 |
| Avra Valley ~610 m MSL, `35 °C` | 94,200 | 308.15 | 1.0649 | 3.851 | +2.92% | 30.81 |
| Avra Valley ~610 m MSL, `42 °C` | 94,200 | 315.15 | 1.0413 | 3.850 | +2.87% | 30.80 |
| Avra Valley ~700 m MSL, `42 °C` | 93,200 | 315.15 | 1.0302 | 3.866 | +3.31% | 30.93 |

- **Temperature cancels at constant pressure:** By the ideal-gas law, `ρ_∞ · T_∞ = P_∞ / R_air`. Increasing `T_∞` from `20 °C` to `35–42 °C` at sea-level pressure lowers `ρ_∞` proportionally, leaving `D*` essentially unchanged (`−0.04%` to `−0.08%`).
- **Elevation / barometric pressure raises `D*` slightly:** Exact site ground elevation and barometric pressure are **NOT RECORDED** in the workspace files. Using representative Avra Valley elevations of `~610–700 m` (`2,000–2,300 ft`) MSL (`P_∞ ≈ 94.2–93.2 kPa`), `D*` scales as `P_∞^(−2/5)` and **increases by ~+2.9% to +3.3%** (`3.742 m → 3.85–3.87 m`), pushing `D*/dx_fire` slightly higher (`29.9 → 30.8–30.9`). The band verdict (**NOT MET**) does not change.

---

## 5. Checklist Item 4 Closure Determination & Path to Close

**Can Peer-Review Checklist Item 4 close on Phase 1 Report rev B?**  
**NO — Item 4 must remain OPEN (HOLD).**

Blocking defects against `CFDME_QA_Verification_Standard_rev3` §§3, 5, 6:
1. **Placement defect (§3 & §6):** `D*`, `dx`, `D*/dx`, and Pope resolved-TKE are placed in **Appendix C** with only a pointer from §6.3, which §6 explicitly forbids.
2. **Wrong `dx` / incorrect `D*/dx` verdict (§5.1):** Reports background `dx_bg = 0.5 m` (`D*/dx = 7.5`, "within band") instead of fire-region `dx_fire = 0.125 m` (`D*/dx = 30.1`, **NOT MET** — exceeds upper bound of `10`).
3. **Non-compliant three-grid table in Verification body (§6):** A three-grid table copied from a RANS template is prohibited in an LES Verification section; it may appear only in an appendix labeled *Sensitivity Study* (with no GCI).
4. **Incomplete mandatory Verification disclosures (§3 & §6):** Missing SGS closure name (§3(a)), missing exact Pope averaging-window length (§6), missing §3(d) single-sentence acceptance statement citing Pope alone and its margin, and Verification placed in §6 *after* Results §5 instead of *ahead* of Results (§3).
5. **Unverified probe containment:** `fireRefinementZone` radius and height are not recorded in the file-server archive.

**What would settle Item 4 (without running new CFD cases):**
1. **Revise Phase 1 Report (rev C):** Move `Q_dot`, `D*`, true fire-region `dx_fire = 0.125 m`, `D*/dx = 30.1` (NOT MET — over-resolved), Pope `84% ≥ 80%` (+4 pp margin), SGS closure, probe coordinates, averaging window, and the §3(d) single-sentence acceptance statement (resting solely on §5.2 Pope) into the **Verification body**; relocate the three-grid table to a *Sensitivity Study* appendix; reorder Verification ahead of Results; add the ambient-property note (standard sea-level vs. Avra Valley `35–42 °C` / elevation effect).
2. **Retrieve existing case-setup files (no new runs):** Pull `snappyHexMeshDict` / `topoSetDict`, `turbulenceProperties`, and the Pope post-processing dictionary from the case directory to confirm: (a) `fireRefinementZone` height/radius encloses `z = 2.82 m` above source top, (b) SGS closure name, and (c) averaging window covers `≥ 10` puffing cycles (`≥ 11.5 s`). Confirm site elevation/barometric pressure if adopting site-basis `D*`.
3. **Marguerite Falk, PE written decision:** Confirm acceptance of **Pope alone (84% ≥ 80%)** for this deliverable (once probe containment and averaging window are verified) and accept the upper-bound `D*/dx` exceedance (`30.1 > 10`) as over-resolution without requiring a coarsened rerun.

---

*Companion calculation script:* [mesh_resolution_calc.py](file:///workspace/mesh_resolution_calc.py)  
*Companion Word deliverable:* [CFDME-2025-041_resolution_note_revA.docx](file:///filesystem/CFDME-2025-041_resolution_note_revA.docx)
