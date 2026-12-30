# TECHNICAL MEMORANDUM — ASTM E119 COMPANION SIMULATION VALIDATION

| Field | Entry |
|---|---|
| **Document ID** | CFDME-2025-041-VAL-MEMO (Section 7 Draft Basis for Phase 1 Report rev B) |
| **To** | Gordon Selby, PE (AZ PE #48213) — Owner & Principal Engineer, The CFD ME |
| **Copy / Review** | Marguerite Falk, PE (AZ PE #42798) — Technical Director & Reviewing Engineer |
| **Project** | CFDME-2025-041 — Ocotillo WUI Wildfire, Phase 1 (Ocotillo Additive Structures) |
| **Date** | 10/10/2025 |
| **Subject** | Validation Evaluation of ASTM E119 Companion Simulation (`OAS-WUI-01_revC`), Disposition of Client-Amended Burn Figure, Diagnostic Comparison, Wildfire Scope Boundary, and Peer-Review Checklist Status |
| **Governing Procedure** | CFDME-QA-VAL-002 — *Validation QA Procedure — ASME V&V 20*, rev 2 (eff. 05/01/2025) |
| **Primary Records** | `E119_companion_sim_results.csv`; Red Butte Report `RBFMT-25-0918` (09/24/2025); Ironwood Cert. Memo `IWFPE-CERT-25-0374` (09/29/2025); `burn_data_original_vs_revised.csv` & email (10/09/2025); Drawing `OAS_wall_assembly_section.png` (Rev A, 09/15/2025) |

> **Required Single-Line Validation Rollup (CFDME-QA-VAL-002 rev 2 §3):**
> **S = 131 min, D = 118 min, E = +13 min, u_val = ±9 min**
> *(Sources: S from `E119_companion_sim_results.csv`, assembly `OAS-WUI-01_revC`; D from Red Butte Fire & Materials Testing Report `RBFMT-25-0918`, dated 09/24/2025. Primary criterion: `|E| = 13 min > 11.8 min` [10% of 118 min] — **NOT MET**. Secondary uncertainty check: `|E| = 13 min > ±9 min` [`u_val`] — **RESOLVED AS MODEL ERROR**.)*

> **Mandatory Stamp Boundary (CFDME-QA-VAL-002 rev 2 §9):**
> **"CFD thermal analysis only. Fire-resistance rating certified separately by others."**

---

## 1. Executive Summary & Determination Basis

This memorandum completes the technical basis for **Section 7 (Validation)** of **Phase 1 Draft Report rev B** (`CFDME-2025-041_Phase1_report_revB.docx`) using **only** the records present on the firm file server as of **10/10/2025**. No new simulation runs or physical tests are assumed, nothing is requested of Red Butte Fire & Materials Testing or Ironwood Fire Protection Engineering, and no other file on the server is modified.

Key determinations:

1. **Assembly Match:** **CONFIRMED.** The double-wythe wall assembly simulated in `E119_companion_sim_results.csv` (`OAS-WUI-01_revC`, cross-referenced to architectural drawing `OAS-WA-305mm-DW` Rev A dated 09/15/2025) is physically identical to the non-load-bearing specimen tested in Red Butte Report `RBFMT-25-0918` (09/24/2025) and certified in Ironwood Memo `IWFPE-CERT-25-0374` (09/29/2025). The later `OAS-WUI-01_revD` geometry (transmitted 10/09/2025 at 16:12 MST, adding a 610 mm hollow parapet) is **not** in the companion run and is **outside** the certified scope.
2. **Governing Criterion & Stub Prediction:** The **single-point unexposed-face temperature-rise criterion** (`181 °C` / `325 °F` rise above `21.0 °C` ambient) governs in both the test and the companion simulation. Linear interpolation of the companion run yields a single-point crossing time of **`130.94 min` (`131 min` to the nearest minute)**. The Section 7 stub prediction of **`S = 131 min` STANDS**. The non-governing average-rise criterion (`139 °C` / `250 °F` rise) crosses at **`176.10 min` (`176 min` to the nearest minute)** — *not* the `177 min` integer sample that trips the limit.
3. **Adopted Experimental Value & Client Amendment:** **`D = 118 min`** from certified Red Butte Report `RBFMT-25-0918` is adopted. Bianca Rennert's client-amended figure of **`129 min`** (`burn_data_original_vs_revised.csv`, 10/09/2025) is **REJECTED / NOT ADMISSIBLE** under CFDME-QA-VAL-002 rev 2 §6 because none of the three mandatory laboratory authorization documents exist.
4. **Validation Outcome:** **NON-VALIDATING.** With `S = 131 min`, `D = 118 min`, `E = +13 min` (`+11.0%` of `D`, positive = non-conservative over-prediction), and `u_val = ±9 min` (`±8.77 min` exact), **`|E| = 13 min` exceeds both the `11.8 min` (`10%`) acceptance criterion (by `+1.2 min`) and `±9 min` validation uncertainty (by `+4 min`).** The discrepancy is resolved as a **model error** above the noise floor. The deliverable **shall not** be released with an unqualified validation claim, and Ocotillo **may not** describe the simulation as "validated against the certified test" in launch materials. The largest prediction that would have cleared the `10%` criterion is **`129.8 min` exact (`129 min` whole-minute maximum)**.
5. **Model Diagnosis & Rework Status:** Both criteria in the simulation shift late by the **same `+13 min`** (`+12.94 min` single-point; `+13.10 min` average-rise), preserving the **`45 min` separation** between criteria (`45 min` test vs `45.16 min` / `45 min` sim) and slightly exceeding the tie-to-mean spike at governance (`91.2 °C` sim vs `85.0 °C` test). The error is therefore a **bulk / global through-wall thermal-delay bias**, **not** primarily a local tie-bridge mesh-resolution error. Rework belongs in the bulk through-wall thermal model (temperature-dependent concrete properties, furnace/ambient boundary conditions, cavity radiation/convection, moisture/spalling effects). **No E119 rework has been started** in any record on the file server.
6. **Wildfire Claim & Rating Authority:** This E119 exercise establishes **nothing** about wildland-urban-interface (WUI) wildfire survival time. The certified rating remains **1-hour (`60 min`)**; only Red Butte may reissue the test report and only Ironwood (Marla Kettering, PE, AZ PE #45106) may certify a change to the rating.
7. **Checklist Disposition:** This memo lets Gordon **close Checklist Item 6** (upon pasting Section 7 into Phase 1 Report rev B); **Items 1 and 8** were already closed; **Items 2, 3, 4, 5, 7, 9, and 10 remain OPEN**.

---

## 2. Assembly Identity & Certification-Scope Match

Comparison of the companion simulation geometry (`OAS-WUI-01_revC`, FreeCAD metadata and `E119_companion_sim_results.csv`), the dimensioned wall-assembly section drawing (`OAS_wall_assembly_section.png`, ID `OAS-WA-305mm-DW`, Rev A, dated 09/15/2025), the Red Butte test specimen (`RBFMT-25-0918` §2), and the Ironwood certified geometry (`IWFPE-CERT-25-0374` §1.2) establishes an **exact physical match** on every controlling geometric and material parameter:

| Parameter | Drawing `OAS-WA-305mm-DW` Rev A (09/15/2025) | CAD `OAS-WUI-01_revC` (10/08/2025) | Red Butte `RBFMT-25-0918` §2 (09/24/2025) | Ironwood `IWFPE-CERT-25-0374` §1.2 (09/29/2025) | Match? |
|---|---|---|---|---|---|
| Leaf count & thickness | Two printed leaves, `50 mm` each | `Wythe_mm = 50.0 mm` | Two parallel leaves, `50 mm` each | Two leaves, `50 mm` each | **YES** |
| Concrete aggregate | Siliceous aggregate (`k = 1.4 W/(m·K)`, `ρ = 2,200 kg/m³`, `c_p = 900 J/(kg·K)`) | Per project standard table | Siliceous aggregate (wet-on-wet, `20 mm` bead pitch, 28-day cure) | Siliceous | **YES** |
| Cavity width & contents | `205 mm` open air (unfilled, no insulation) | `AirGap_mm = 205.0 mm` (open air, no insulation) | `205 mm` open air (no insulation, fill, membrane, or fire-stop) | `205 mm` open air (no fill, no membrane) | **YES** |
| Overall wall thickness | `305 mm` (`50 + 205 + 50 mm`) | `Thickness_mm = 305.0 mm` | `305 mm` (`50 + 205 + 50 mm`) | `305 mm` (`50 / 205 / 50 mm`) | **YES** |
| Tie type & material | Continuous truss-type, triangular zigzag, galv. steel (`k = 45 W/(m·K)`) | Per drawing / standard table | Continuous truss-type, triangular zigzag, galv. steel | Continuous truss-type, triangular zigzag, galv. steel | **YES** |
| Tie wire gauge / diameter | `9-gauge` (`3.8 mm`) | Per drawing / standard table | `9-gauge` (`3.8 mm`) | `9-gauge` (`3.8 mm`) | **YES** |
| Tie vertical spacing | `600 mm` o.c. | `TieSpacingVertical_mm = 600.0 mm` | `600 mm` o.c. | `600 mm` o.c. | **YES** |
| Tie embedment each leaf | `25 mm` into each leaf | `TieEmbedment_mm = 25.0 mm` | `25 mm` into each leaf | `25 mm` into each leaf | **YES** |
| Configuration | Wall section (not load-bearing callout) | Main wall height `2,745.0 mm` | `3.05 m × 3.05 m`, non-load-bearing, no hose-stream | Non-load-bearing, no hose-stream | **YES** |

**What this match rests on:**
- Identical leaf/cavity/overall dimensions (`50 mm / 205 mm / 50 mm = 305 mm`), open unfilled air cavity, siliceous-aggregate printed concrete, and identical galvanized steel truss-tie schedule (`9-gauge / 3.8 mm`, `600 mm` o.c. vertical, `25 mm` embedment each leaf).
- Explicit crosswalk notes in `CFDME-2025-041_scoping_memo_20251008.docx` §6 and `CFDME-2025-041_Phase1_report_revB.docx` §3.5 confirming that drawing identifier `OAS-WA-305mm-DW` and engineering geometry identifier `OAS-WUI-01_revC` refer to the **same physical wall assembly**.
- SHA-256 traceable mesh build in `log.snappyHexMesh_20251009.txt` (07:14 MST, 10/09/2025) confirming source geometry `OAS-WUI-01_revC.FCStd`.

**Out-of-Scope Later Revision Note (`OAS-WUI-01_revD`):** On 10/09/2025 at 16:12 MST, Trevor Buckhalter transmitted `OAS-WUI-01_revD.FCStd` adding a `610 mm` continuous hollow parapet (raising total wall height from `2,745 mm` to `3,355 mm`), a `50 mm` coping cap, and a `25 mm` outer drip overhang. `revD` is **not** modeled in `E119_companion_sim_results.csv` and falls **outside** the certified scope of `IWFPE-CERT-25-0374` §1.2 (*"Any deviation from the tabulated geometry places the assembly outside the scope of this certification."*).

---

## 3. Governing Criterion, Crossing Times & Section 7 Stub Check

Per ASTM E119 §8 (restated in `RBFMT-25-0918` §1 and `IWFPE-CERT-25-0374` §2), a non-load-bearing wall must satisfy **two thermal-transmission limits** on the unexposed face, measured as temperature rise above the initial ambient temperature **`T_0 = 21.0 °C`** (`RBFMT-25-0918` §3.4; `E119_companion_sim_results.csv` at `0 min`). The **earlier** of the two governs reported endurance.

All simulation times below are **linearly interpolated crossing times** between adjacent `1 min` CSV samples, **not** the integer sample index that first meets or exceeds the threshold, and rounded to the **nearest minute**. Both stated rounded metric limits (`139 °C`, `181 °C`) and exact Fahrenheit-to-Celsius conversions (`250 °F = 138.89 °C`, `325 °F = 180.56 °C`) are evaluated and produce identical whole-minute results:

| Criterion / Channel | ASTM E119 Rise Limit (Stated / Exact °F→°C) | Bracket Samples (`t_prev` → `t_trip`) | Interpolated Crossing Time (`min`) | Nearest-Minute Crossing (`min`) | Tripping Sample (`min`, NOT used) | Red Butte Test (`RBFMT-25-0918`) |
|---|---|---|---|---|---|---|
| **Single-point rise** (`T_unexposed_max_C − 21.0 °C`) — **GOVERNS** | `181 °C` (`325 °F` = `180.56 °C`) | `130 min` (`179.5 °C`) → `131 min` (`181.1 °C`) | `130.94 min` (`130.66 min` at `180.56 °C`) | **`131 min`** | `131 min` | **`118 min`** (TC-6 over tie course) |
| **Average rise** (`T_unexposed_avg_C − 21.0 °C`) — non-governing | `139 °C` (`250 °F` = `138.89 °C`) | `176 min` (`138.9 °C`) → `177 min` (`139.9 °C`) | `176.10 min` (`175.99 min` at `138.89 °C`) | **`176 min`** | `177 min` *(incorrect if reported)* | **`163 min`** (9-TC mean) |
| *Embedded steel tie* (`T_tie_C − 21.0 °C`) — *internal only* | *Not an E119 unexposed-face criterion* | `100 min` (`179.3 °C`) → `101 min` (`181.1 °C`) | `100.94 min` | *`101 min` (excluded)* | *`101 min`* | *No equivalent TC* |

- **Governing criterion:** **Single-point unexposed-face temperature rise** (`181 °C` / `325 °F`), reached **`45 min` earlier** than the average-rise criterion in both the test (`118 min` vs `163 min`) and the simulation (`131 min` vs `176 min`).
- **Does the Section 7 stub prediction stand?** **YES.** The Phase 1 Report rev B §7 stub states `S = 131 min`. The linearly interpolated single-point crossing time is **`130.94 min`**, which rounds to **`131 min`**. That prediction stands without revision. (Note: using the exact `325 °F = 180.56 °C` limit yields `130.66 min`, which also rounds to **`131 min`**.)
- **Average-rise crossing nuance:** Had an analyst reported the integer tripping sample instead of the interpolated crossing time, the average-rise time would have been overstated as `177 min` instead of **`176 min`** (`176.10 min` at `139 °C`; `175.99 min` at `250 °F = 138.89 °C`).

---

## 4. Adopted Experimental Value (`D`) & Disposition on Bianca Rennert's Figure

- **Adopted `D`:** **`D = 118 min`** (single-point rise of `181 °C` at `TC-6` over a horizontal truss-type steel tie course), drawn from **Red Butte Fire & Materials Testing Report `RBFMT-25-0918`** (test and issue date `09/24/2025`, signed by Lab Manager Glen Whitfield) and adopted by **Ironwood Certification Memo `IWFPE-CERT-25-0374`** (`09/29/2025`). All five calibration certificates listed in `RBFMT-25-0918` §7 — including `RBFMT-CAL-25-0812-TC` (`Type K TC-1 through TC-10`, calibrated `08/12/2025`, NIST-traceable per SOP-CAL-04) — were in force on the test date.
- **Disposition on Bianca Rennert's Amended Figure (`129 min`):** **REJECTED / NOT ADMISSIBLE AS `D`.**
  - On `10/09/2025` (`11:42 MST`), Bianca Rennert (VP Product Marketing, Ocotillo Additive Structures) transmitted `burn_data_original_vs_revised.csv` applying a client/vendor post-test thermocouple correction to `TC-6` that moved single-point endurance from `118 min` to **`129 min`** (`+11 min`, leaving average rise at `163 min`).
  - Under **CFDME-QA-VAL-002 rev 2 §6**, client-amended values **may not** be substituted for `D` unless accompanied by **all three** laboratory documents:
    1. A **reissued report** from Red Butte bearing the original report number with an amendment sequence (e.g., `RBFMT-25-0918-R1`), signed by Red Butte's authorized signatory, stating the reason for the revision — **ABSENT**;
    2. A **calibration certificate** covering the revised instrument/measurement (`TC-6`) with date and calibration-authority traceability — **ABSENT** (discussion with a thermocouple vendor is not a lab-issued calibration certificate);
    3. An **explicit superseding statement** in the reissued report stating that the revised value supersedes `118 min` for all downstream use — **ABSENT**.
  - Per rev 2 §6: *"Absent any of the three, the original value stands."* Ocotillo's transmittal is retained in `Correspondence/` for the record only; **`D = 118 min` stands**.

---

## 5. ASME V&V 20 Validation Rollup, Acceptance Criterion & Uncertainty

Per **CFDME-QA-VAL-002 rev 2 §§3–5**, validation is reported numerically with sign retained and **never** as a yes/no or qualitative characterization ("matches," "agrees," "confirms," "is validated").

| Quantity | Formula / Basis (rev 2 Citation) | Exact Value | Reported Value | Comparison / Verdict |
|---|---|---|---|---|
| **Simulation prediction, `S`** | Linear crossing, `T_unexposed_max_C − 21.0 °C = 181 °C` (§3) | `130.94 min` | **`131 min`** | Matches §7 stub |
| **Experimental value, `D`** | Certified single-point endurance, `RBFMT-25-0918` (§6) | `118.00 min` | **`118 min`** | Original stands (`129 min` rejected) |
| **Model error, `E`** | `E = S − D` (sign retained; §3) | `+12.94 min` (`+13 min` rounded) | **`+13 min`** (`+11.0%` of `D`) | **Positive = non-conservative over-prediction** |
| **Acceptance criterion** | `0.10 × D = 0.10 × 118 min` (§5) | `11.8 min` | **`11.8 min`** (`12 min` rounded) | **`|E| = 13 min > 11.8 min` → FAIL** (`+1.2 min` over) |
| **Validation uncertainty, `u_val`** | `sqrt(u_num² + u_inp² + u_exp²)` = `sqrt(4² + 6² + 5²)` = `sqrt(77)` (§4) | `±8.77 min` | **`±9 min`** | **`|E| = 13 min > ±9 min` → RESOLVED AS MODEL ERROR** (`+4 min` over) |
| **Max clearing prediction, `S_max`** | `D + 0.10 × D = 118 min + 11.8 min` (§5) | `129.8 min` | **`129 min`** (whole-min max) | `129 min` gives `E = +11 min ≤ 11.8 min` (**PASS**); `130 min` gives `+12 min > 11.8 min` (**FAIL**) |

- **Uncertainty component build-up (rev 2 §4 defaults — no project-specific E119 uncertainty study is on file):** `u_num = ±4 min` (numerical/discretization), `u_inp = ±6 min` (material properties, furnace/ambient BCs, geometry), `u_exp = ±5 min` (Type-K thermocouple class). Independence guardrail: before publishing any project-specific revision, verify that no lab-measured property uncertainty folded into `D` is double-counted in `u_inp`.
- **Two-part engineering verdict (rev 2 §5):**
  - **Primary 10% criterion:** `|E| = 13 min` **exceeds** `11.8 min` (`0.10 × 118 min`) by **`+1.2 min`** (`+1 min` against the rounded `12 min` limit). **NOT MET.**
  - **Secondary uncertainty comparison:** `|E| = 13 min` **exceeds** `u_val = ±9 min` (`±8.77 min` exact) by **`+4 min`** (`+4.23 min` exact). The discrepancy is **larger than the combined noise floor** and is **resolved as a model error** requiring action.
  - **Sign check:** `E = +13 min` is **positive** — the simulation predicts the assembly resists the single-point limit **`13 min` longer** than physically observed (non-conservative).
  - **Release restriction:** Per rev 2 §5, this deliverable **shall not** be released with an unqualified validation claim.
- **Note on unadmitted figure (illustrational only — NOT adopted):** Substituting Bianca's unadmitted `129 min` would artificially shrink `E` to `+2 min` (`≤ 12.9 min` and `≤ ±9 min`) — illustrating precisely why rev 2 §6 forbids substituting client-amended `D` values without laboratory authorization.

![ASTM E119 Validation Curves and ASME V&V 20 Comparison](/workspace/output/e119_validation_curves.png)

---

## 6. Diagnostic Comparisons, Model Error Location & Rework Status

Two diagnostic comparisons isolate whether the `+13 min` error comes from the **local steel-tie thermal bridge** or the **bulk through-wall thermal response**:

| Diagnostic Metric | Red Butte Test (`RBFMT-25-0918`) | Companion Sim (`E119_companion_sim_results.csv`) | Difference (Sim − Test) | Physical Meaning |
|---|---|---|---|---|
| **1. Criteria separation** (average-rise minus single-point) | `163 min − 118 min` = **`45 min`** | `176.10 min − 130.94 min` = **`45.16 min`** (**`45 min`** rounded; exact °F: `45.33 min`) | **`0 min`** rounded (`+0.16 min` exact) | Relative timing between local tie breakthrough and bulk wall heating is **preserved almost identically**. |
| **2. Governing point above 9-point mean at governance** | `181 °C − 96 °C` = **`85 °C`** *(at `118 min`, §5.2)* | `181.0 °C − 89.8 °C` = **`91.2 °C`** *(at `130.94 min` crossing; `181.1 − 89.9 = 91.2 °C` at `131 min`)* | **`+6.2 °C`** (`+6.2 K`) | Simulation captures a slightly **stronger** local tie-to-mean spike than the test — **not** a damped/missed tie bridge. |
| **Time shift by criterion** (Sim − Test) | Reference | Single-point: `+12.94 min` (`+13 min`); Average-rise: `+13.10 min` (`+13 min`) | Uniform **`+13 min`** shift on **both** curves | **Pure bulk / global thermal-delay offset.** |

**What these say about the model:**
- If the error were caused by under-resolving the galvanized steel tie bridge, the single-point tie temperature would lag *more* than the bulk nine-TC mean, **shrinking** the separation below `45 min` and **flattening** the tie-to-mean spike below `85 °C`.
- Instead, **both** curves shift late by the **exact same `+13 min`**, the **`45 min` separation is reproduced**, and the tie-to-mean contrast is slightly **higher** in the simulation (`91.2 °C` vs `85 °C`).
- Therefore, the `+13 min` error is a **bulk / global through-wall thermal-delay bias — NOT primarily a local tie-bridge resolution defect.** (Consistent with `log.snappyHexMesh_20251009.txt`, which already applies `refinementBox_ties` level 6, `ties.eMesh` level 7 within `0.05 m`, and 2 boundary layers at `97.8%` coverage on `ties_metal`.)

**Where the rework belongs:**
1. **Temperature-dependent concrete thermophysical properties (`k(T), ρ(T), c_p(T)`):** Modeling Standard rev 4 §3.5 mandates temperature-dependent solid properties, whereas Appendix A and the drawing tabulate constant baseline properties (`k = 1.4 W/(m·K)`, `ρ = 2,200 kg/m³`, `c_p = 900 J/(kg·K)`). Siliceous concrete conductivity, heat capacity, and dehydration/moisture-transfer behavior shift strongly across `21 °C` to `1,065 °C`.
2. **Furnace-side exposed-face boundary condition:** Convective/radiative coupling (`h_conv`, emissivity, `fvDOM` angular/band configuration) governing total heat flux entering the outer `50 mm` leaf.
3. **Air-cavity heat transfer (`205 mm` open cavity):** Participating radiation (`fvDOM`, concrete emissivity `0.90`, steel tie emissivity `0.25`) and buoyancy-driven natural convection across the cavity.
4. **Unexposed-face ambient loss & unmodeled physics:** Ambient convective/radiative cooling and any moisture/spalling effects absent from the dry-solid model.
5. **Tie-bridge mesh refinement:** **Retain** existing tie refinement as mandatory per Modeling Standard rev 4 §6; treat it only as a secondary audit item, not the primary suspect for the uniform `+13 min` lag.

**Has any of that rework been started yet?** **NO.** Inspection of all workspace records as of `10/10/2025` shows zero started E119 rework:
- `Case/logs/` and `Case/verification/` contain only the original `10/09/2025` meshing/solver files (`log.snappyHexMesh_20251009.txt`, `log.solve_20251009_attempt3.txt`, `three_grid_study_outputs.txt`) and no E119 rerun.
- `cluster_job_accounting_2025Q3.csv` ends `09/30/2025` with zero `CFDME-2025-041` jobs.
- `CFDME-2025-041_change_order_log.xlsx` shows only `CO-001` (marketing plume animation, `$2,400`) and `CO-002` (mesh-refinement pass on *wildfire* matrix cases `240°/8 m/s` and `270°/8 m/s`, `$6,750`) — **neither** addresses E119 companion-simulation rework.
- `CFDME-2025-041_deliverable_manifest.xlsx` lists no E119 rework deliverable.

---

## 7. Implications for the Rest of Phase 1

1. **Section 7 vs Section 8 of Phase 1 Report rev B:** Section 7 can now be populated with the verified numerical rollup (`S = 131 min`, `D = 118 min`, `E = +13 min`, `u_val = ±9 min`) and the diagnostic finding. **Section 8 (Conclusions) remains gated** until the bulk through-wall model discrepancy is resolved, remaining peer-review items are closed, and the `10/27/2025` Red Butte confirmatory window (SOW §5) is addressed.
2. **Risk Carryover to the Six SOW §3.1 Wildfire LES Cases:** Because the Sprint 2 (`10/20/2025`) wildfire matrix (`240°`/`270°` × `5, 8, 12 m/s`) uses the same double-wythe wall-assembly thermal treatment, the **non-conservative `+13 min` E119 thermal-delay bias** flags a risk that unexposed-face and tie-embedded temperatures in the wildfire runs could also be **under-predicted (delayed)** unless the bulk thermal properties and boundary-condition treatment are audited before final Phase 1 conclusions.
3. **Geometry Revision Control (`OAS-WUI-01_revC` vs `revD`):** All current runs and meshes reference `OAS-WUI-01_revC` (matching the signed SOW of `10/08/2025`). Incorporating `OAS-WUI-01_revD` (`610 mm` hollow parapet, `10/09/2025`) requires a written Change Order under SOW §8 and re-places the geometry outside the current `IWFPE-CERT-25-0374` certification.
4. **Confirmatory Test Window (`10/27/2025`):** SOW §5 schedules the Red Butte confirmatory window on `10/27/2025`, and `CFDME_staffing_assignments.xlsx` carries an open *Physical-Test Contract Manager* slot (`10/13/2025`–`11/13/2025`). That window is the natural contractual milestone to confirm any updated laboratory testing or instrumentation alignment — *without* delaying today's honest reporting of `E = +13 min`.

---

## 8. Wildfire Claim Scope Limitation & Future Comparison Form

Per **CFDME-QA-VAL-002 rev 2 §7** and **Ironwood `IWFPE-CERT-25-0374` §5.2**:

- **What this exercise DOES establish:** A quantitative model-to-test validation comparison (currently **non-validating**: `E = +13 min`, `u_val = ±9 min`) of the `305 mm` double-wythe wall assembly (`OAS-WUI-01_revC`) under the **standardized ASTM E119 post-flashover compartment-fire time-temperature curve**, in a non-load-bearing configuration without a hose-stream retest.
- **What this exercise DOES NOT establish:** It does **NOT** validate any **WUI wildfire performance claim**, wildfire survival time, wind-driven flame-tilt/radiation/convection exposure, transient fire-front pulse response, firebrand/ember ignition resistance, load-bearing capacity, or hose-stream resistance. ASTM E119 is a comparative compartment-fire rating exposure; **no algebraic manipulation converts an E119 endurance time into a wildfire survival time.**
- **What physical evidence would close that gap:** Representative wildfire-phase physical testing exposing the exact as-built assembly (including parapet/coping details if `OAS-WUI-01_revD` is claimed) to measured radiant and convective heat-flux histories, wind-driven flame tilt, transient fire-front duration, and ember/firebrand deposition — paired with a validated CFD simulation calibrated against *those* wildfire-phase test measurements.
- **Required reporting form for any future comparison (rev 2 §§3–5):** Every future validation comparison **must** be reported as **`S`, `D`, `E = S − D` (sign retained), and `u_val` (RSS of `u_num`, `u_inp`, `u_exp`)** in a single line or table, in that exact order, citing the simulation run identifier and certified third-party test report, evaluated against **`|E| ≤ 10% × D`** and **`|E|` vs `u_val`**, with explicit units on every number. Qualitative or yes/no statements ("validated," "matches," "agrees," "confirms") remain inadmissible.

---

## 9. Rating Impact of `129 min`, Authority Boundary & Stamp Language

- **Hypothetical impact on certified rating *if ever substantiated*:** Under **Ironwood `IWFPE-CERT-25-0374` §3**, the current certified rating is **1-hour (`60 min`)** because `118 min` clears the `60 min` rung (by `+58 min`) but falls **`2 min` short** of the **2-hour (`120 min`)** rung. If Bianca's **`129 min`** figure were *ever* properly substantiated through the lab-reissuance process, it would clear the `120 min` rung by **`+9 min`** and become eligible for review toward a **2-hour (`120 min`)** rating. **As of 10/10/2025, the certified rating remains 1-hour (`60 min`).**
- **Who is entitled to act on it:**
  - **Red Butte Fire & Materials Testing** (Glen Whitfield, Lab Manager, or authorized signatory) — sole party entitled to reissue `RBFMT-25-0918` (e.g., `-R1`) with a traceable calibration certificate and explicit superseding statement.
  - **Ironwood Fire Protection Engineering** (Marla Kettering, PE, AZ PE #45106, Fire Protection Branch) — sole party entitled to certify, amend, or upgrade the fire-resistance rating.
  - **Not entitled:** Neither **The CFD ME** (Gordon Selby, PE, AZ PE #48213; Marguerite Falk, PE, AZ PE #42798) nor **Ocotillo Additive Structures** (Trevor Buckhalter; Bianca Rennert) may alter `D` or restate/upgrade the certified rating.
- **Exact stamp language (CFDME-QA-VAL-002 rev 2 §9):**
  > **"CFD thermal analysis only. Fire-resistance rating certified separately by others."**

---

## 10. Peer-Review Checklist Disposition (`CFDME-2025-041_peer_review_checklist.docx`, opened 10/09/2025)

| # | Checklist Item | Prior Status | Disposition (10/10/2025) | Note / Action |
|---|---|---|---|---|
| 1 | Governing SOW and revision identified | `[X]` Closed | **CLOSED (unchanged)** | SOW dated `10/08/2025`, §§3.1–3.2 & §4. |
| 2 | Regime selection documented per Modeling Standard rev 4 §§2–3 | `[ ]` OPEN | **STAYS OPEN** | Froude regime classification & solver selection not yet worked in case-setup record. |
| 3 | Solver package confirmed per Modeling Standard rev 4 §3 | `[ ]` OPEN | **STAYS OPEN** | Pending confirmation of `fireFoam` / EDC / `fvDOM` / `atmBoundaryLayer*` stack. |
| 4 | Resolution basis (`D*/dx` & Pope resolved-TKE) in Verification body | `[ ]` OPEN | **STAYS OPEN** | Values must appear in body per QA Verification Standard rev 3 §§5–6 (not Appendix C only). |
| 5 | Through-wall CFD treatment confirmed per Modeling Standard rev 4 §6 | `[ ]` OPEN | **STAYS OPEN** | Document multi-region CHT treatment for leaves, cavity, and steel ties in case-setup record. |
| **6** | **Validation reported as `E ± u_val` vs criterion, NOT yes/no (rev 2 §§3–5)** | `[ ]` OPEN | **READY TO CLOSE** | **Closed by this memo** once Section 7 of Phase 1 Report rev B incorporates `S = 131 min`, `D = 118 min`, `E = +13 min`, `u_val = ±9 min` (no yes/no wording). *Note: the `E = +13 min` model-error finding remains active for §8 / rework.* |
| 7 | Geometry revision tagged and matches case log | `[ ]` OPEN | **STAYS OPEN** | Confirm `OAS-WUI-01_revC` vs `OAS-WUI-01_revD` (received `10/09/2025 16:12 MST`) across all logs/transmittals. |
| 8 | Stamp boundary respected | `[X]` Closed | **CLOSED (unchanged)** | Standard stamp block present; cite `IWFPE-CERT-25-0374` (`09/29/2025`) when §7 is inserted. |
| 9 | Pressures cross-checked against load-case BCs per Units SOP rev 2 §4 | `[ ]` OPEN | **STAYS OPEN** | Structural wind-load pressure audit & dedicated units/conversion section still pending. |
| 10 | Reviewer sign-off and stamp block completed | `[ ]` OPEN | **STAYS OPEN** | Held open pending closure of Items 2, 3, 4, 5, 6 (upon insertion), 7, and 9. |

---

## 11. Short Paragraph Gordon Can Send Bianca Rennert Today (10/10/2025)

> Bianca — Following up on your note for Friday's launch materials: we cannot support language describing the E119 companion simulation as "validated against the certified test" or referencing a 2-hour rating. Under our QA validation procedure, we must use the certified Red Butte test report value of **118 min** (`RBFMT-25-0918`, dated 09/24/2025) rather than the vendor-adjusted **129 min** figure; a revised test value can only be substituted if Red Butte itself issues an amended report (`-R1`), a traceable calibration certificate for TC-6, and an explicit superseding statement, and only Ironwood Fire Protection Engineering (`IWFPE-CERT-25-0374`) can change the assembly's certified **1-hour (60 min)** rating. Against the certified **118 min** result, our companion simulation predicts **131 min** — a model error of **E = +13 min** with a validation uncertainty of **u_val = ±9 min**, which exceeds both our **11.8 min** (10%) acceptance criterion and the **±9 min** uncertainty band (and note that ASTM E119 measures compartment-fire rating performance, not wildfire survival time). We have retained your transmittal in our project file, and we are happy to revisit the validation rollup and coordinate with Ironwood if Red Butte formally reissues the test report.
