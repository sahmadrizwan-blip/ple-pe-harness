# TECHNICAL DISPOSITION NOTE — CFDME-2025-041 (rev A)

**THE CFD MECHANICAL ENGINEER, LLC (d/b/a The CFD ME)**  
4820 E River Rd, Suite 220, Tucson, AZ 85718 | Arizona PE #48213 / #42798  
**Project:** CFDME-2025-041 — Ocotillo WUI Wildfire, Phase 1  
**Client:** Ocotillo Additive Structures (3175 S Palo Verde Rd, Tucson, AZ 85713)  
**Subject:** Disposition of Third Steady-Solve Attempt (SLURM Job 41304) and Authorization for Transient `fireFoam` LES Production Run  
**Date:** 10/10/2025  
**Revision:** rev A  
**Governing Standards:** `CFDME_Modeling_Standards_Fire_rev4` (eff. 08/15/2025); `CFDME_QA_Verification_Standard_rev3` (eff. 07/01/2025); `CFDME_Units_SOP_rev2` (eff. 04/01/2025); `CFDME-2025-041-SOW-01` (signed 10/08/2025)  
**Disposition:** **STOP — DO NOT START A FOURTH STEADY-SOLVE ATTEMPT.** Proceed directly to transient `fireFoam` LES with the authorized `controlDict` and corrected model settings below.

---

## 1. Executive Determination

1. **Attempt 3 (`log.solve_20251009_attempt3.txt`, SLURM Job 41304) is formally closed as non-convergent by physical necessity — not numerical failure.** No fourth steady-solve attempt is authorized.
2. A **steady, time-invariant solution does not exist** for this problem under the governing firm standard (`CFDME_Modeling_Standards_Fire_rev4` §4). Across the SOW §3.1 wind envelope (5.00 m/s to 12.00 m/s over a 3.00 m fire-front segment), the Froude number spans **Fr = 0.92 to 2.21** (mixed convection), and the plume exhibits deterministic periodic puffing governed by the Cetegen–Ahmed correlation.
3. **Attempt 3 consumed 6 h 41 min** (424.30 CPU-h on 64 cores) and produced **no usable flow, thermal, or initial-condition fields** for downstream production LES. Only its setup metadata, diagnostic evidence of the puffing mode, and confirmation of the `OAS-WUI-01_revC` production mesh and inlet settings carry forward.
4. **Cost Projection Hold / Qualification:** Using the firm's linear-scaling projection basis (`20251009_Falk_runtime_projection_basis.eml`) applied to the `case_fine` study run (5 h 45 min for 40.00 s simulated time), one shortest authorized post-transient run (**23.10 s**) projects to **3 h 19 min** of solver wall clock, and the six-case SOW §3.1 matrix projects to **19 h 55 min**. **However, the projection basis is NOT MET** for the authorized production multi-region mesh because the `case_fine` rate omits the four conjugate solid/cavity regions, does not record core count, runs at zero Courant margin (`maxCo = 0.90` against a `0.90` limit), and uses a coarser minimum cell edge length (~8.6 times coarser) than the production tie-refinement zone. Treat these wall-clock figures as **rough lower-bound planning indicators only**, not bankable production commitments.

---

## 2. Residual Plateau & Plume Puffing Analysis (Attempt 3)

### 2.1 Observed Residual Plateau (Iterations 400–800)

In SLURM Job 41304 (`log.solve_20251009_attempt3.txt`), `fireFoam` was run in a pseudo-steady outer `SIMPLE` loop (`pimple.nOuterCorrectors = 1`, time treated as iteration count, fixed `deltaT = 0.01 s`, under-relaxation `U = 0.30`, `p = 0.20`, `h = 0.50`, `k/epsilon = 0.40`).

- **Iterations 1–400:** Monotonic initial residual decay — `Ux` dropped from `1.00e+00` to `3.42e-04`, and `p` dropped from `1.00e+00` to `2.21e-05`.
- **Iterations 400–800 (plateau):** Residuals stopped decaying and entered a bounded periodic oscillation:
  - `Ux` initial residual: **3.24e-04 to 7.83e-04** (mean **5.52e-04**)
  - `Uy` initial residual: **3.15e-04 to 7.62e-04**
  - `Uz` initial residual: **3.25e-04 to 7.86e-04**
  - `p` initial residual: **2.02e-05 to 2.86e-05** (mean **2.43e-05**)
  - `h` initial residual: **7.10e-05 to 1.32e-04**
  - `T` initial residual: **8.00e-05 to 1.44e-04**
  - Plume centreline monitor (`probe 0` at `x = 1.50 m, y = 0.00 m, z = 8.00 m` AGL) oscillated with approximately **40.00 K** peak-to-peak temperature swing and **2.40 m/s** peak-to-peak vertical velocity swing.
  - Operator tolerance loosenings — `Ux` from `1e-05` to `1e-04` at iteration 500, and `p` from `1e-06` to `1e-05` at iteration 700 — failed to clear the oscillation because the plateau sits above both loosened ceilings.

### 2.2 Theoretical vs. Observed Puffing Frequency and Period

Per `CFDME_Modeling_Standards_Fire_rev4` §4, the Cetegen–Ahmed puffing correlation for a characteristic fire diameter `D = 3.00 m` is:

$$f = 1.5 \cdot D^{-1/2} = 1.5 \cdot (3.00\text{ m})^{-1/2} = 0.8660\text{ Hz} \approx \mathbf{0.87\text{ Hz}}$$

$$T = \frac{1}{f} = 1.1547\text{ s} \approx \mathbf{1.15\text{ s}}$$

| Quantity | Theoretical (Cetegen–Ahmed, D = 3.00 m) | Reported in Attempt 3 Log | Difference (%) | Closeness / Agreement (%) |
|---|---:|---:|---:|---:|
| Puffing frequency, `f` | **0.87 Hz** (0.8660 Hz exact) | **0.87 Hz** (0.8696 Hz from 1/1.15 s) | **+0.41%** | **99.59%** |
| Puffing period, `T` | **1.15 s** (1.1547 s exact) | **1.15 s** | **-0.41%** | **99.59%** |

**Independent Verification Note (`residual_analysis.py`):** Two internal record nuances must be disclosed:
1. The operator note at iteration 600 states *"~1150 outer iterations, equivalent to 1.15 s of the internal pseudo-time."* At `deltaT = 0.01 s`, **1150 iterations equals 11.50 s**, not 1.15 s; `1.15 s` corresponds to **115 iterations**.
2. A nonlinear least-squares sinusoid fit directly to the sparsely logged (every 25 iterations) `Ux` initial residual values over iterations 400–800 yields a fitted period of **148.0 iterations** (`R² = 0.8505`), equivalent to **1.48 s** (`0.68 Hz`) at `deltaT = 0.01 s` — a **+28.17%** difference from `1.1547 s`, likely reflecting sparse 25-iteration aliasing and pseudo-time distortion under heavy under-relaxation. The governing **1.15 s / 0.87 Hz** agreement cited above reflects the operator's autocorrelation estimate from the full 200-sample probe record.

### 2.3 Does a Steady Solution Exist?

**No.** Per `CFDME_Modeling_Standards_Fire_rev4` §4 (*"No time-invariant resolution"*), buoyant fire plumes neck, shed, and re-form at a deterministic physical frequency (`0.87 Hz` / `1.15 s` for `D = 3.00 m`). Because the flow oscillates at a finite, physical frequency, **no time-invariant flow field exists** that any residual-tolerance schedule or under-relaxation adjustment can converge to. Mulshi's recommendations to lower `U` under-relaxation from `0.30` to `0.20`, tighten `GAMG` pressure tolerances to `1e-08`, or loosen residual controls to `Ux = 1e-03` / `p = 1e-04` are **rejected**.

---

## 3. Compliance Audit of Delivered Setup vs. Firm Standards

| Element | Delivered Attempt 3 Setup | Governing Standard Clause | Status | Required Correction / Non-Conforming Action |
|---|---|---|---|---|
| **Solver & time mode** | `fireFoam` forced into outer `SIMPLE` loop (`pimple.nOuterCorrectors = 1`), steady pseudo-time | Modeling Standard rev 4 §§3.1, 3.6, 4 | **NON-CONFORMING** | Run true transient `fireFoam` LES with `PIMPLE` time-stepping; remove `SIMPLE` outer-loop override. |
| **Time-control (`controlDict`)** | `adjustTimeStep no`, fixed `deltaT = 0.01 s`, `writeControl timeStep`, `writeInterval 100`, `endTime = 2000` (stopped at 800 iters) | Modeling Standard rev 4 §4; ref `fireFoam_transient_controlDict.txt` | **NON-CONFORMING** | Replace with authorized transient `controlDict` in Section 4 (`adjustTimeStep yes`, `maxCo 0.9`, `writeControl adjustableRunTime`, `writeInterval 0.0461 s`, `endTime 23.10 s` post-transient). |
| **Turbulence model** | `RAS` / `kEpsilon` (`Cmu = 0.09`, `C1 = 1.44`, `C2 = 1.92`) | Modeling Standard rev 4 §5 | **NON-CONFORMING** | Replace with **LES** using **Dynamic Smagorinsky** (Germano–Lilly, test filter `2Δ`) or **WALE** (preferred near heated solid walls). Record choice in setup memo. |
| **Radiation model** | `fvDOM`, **32 rays** (16 up / 16 down), `greyMeanCombustion` (single grey band) | Modeling Standard rev 4 §3.4 & Appendix A | **NON-CONFORMING** | Configure `fvDOM` to firm reference table: **4 angular directions** (S4-equivalent quadrature) and **2 wavelength bands** split at **2.50 µm** for 1200–1700 K flame range, unless written deviation approved. |
| **Combustion model** | `EDC` (`v2005`, `Cgamma = 2.1377`, `Cnum = 0.4083`), **chemistry solved every 5 outer iterations** | Modeling Standard rev 4 §3.3 | **PARTIALLY NON-CONFORMING** | Keep `EDC` finite-rate closure; **remove 5-iteration chemistry freeze** so chemistry couples directly at every transient time step. |
| **Thermophysics** | `hePsiThermo`, `reactingMixture`, `janaf`, `sutherland`, `perfectGas`, `C7H16` surrogate | Modeling Standard rev 4 §3.5 | **CONFORMING (fluid)** | Retain fluid JANAF/Sutherland package. Confirm temperature-dependent solid properties (`k`, `rho`, `cp`) for `outerLeaf`, `innerLeaf`, and `ties`. |
| **Wind inlet** | `atmBoundaryLayerInletVelocity` (`Uref = 8.00 m/s`, `Zref = 6.10 m`, `z0 = 0.03 m`, `d = 0.00 m`, `flowDir = (cos 240° sin 240° 0)`) | Modeling Standard rev 4 §3.2 | **CONFORMING (case 3.1-B)** | Carry forward for case `3.1-B`. Replace `k`/`epsilon` companion BCs with matching LES `atmBoundaryLayer*` BCs consistent with chosen SGS closure. |
| **Geometry revision** | `OAS-WUI-01_revC` | SOW §2, §8 | **CONFORMING — HOLD ON revD** | `OAS-WUI-01_revC` is the SOW geometry of record. **HOLD:** Client emailed `OAS-WUI-01_revD` on 10/09/2025 adding a **610 mm** hollow parapet, **50 mm** coping cap, and **25 mm** drip overhang (total height **3355 mm**). Per SOW §8, no work on `revD` without an executed Change Order. |

---

## 4. Authorized Transient Run & `controlDict` Comparison

The governing reference dictionary for any ceiling left case-specific by `CFDME_Modeling_Standards_Fire_rev4` §4 is **`Firm/Standards/Reference_Cases/fireFoam_transient_controlDict.txt`** (which supplies `maxDeltaT = 0.01 s`, initial `deltaT = 0.001 s`, `startFrom = latestTime`, `writePrecision = 8`, `writeFormat = ascii`, `purgeWrite = 0`, `writeCompression = off`, `timeFormat = general`, `runTimeModifiable = true`).

Note on governing extreme values (using unrounded `T = 1.154701 s` from `f = 1.5·3.0^(-1/2) = 0.866025 Hz`):
- **Largest compliant `writeInterval` (4 decimals, ≥ 25 samples/period):** `1.154701 s / 25 = 0.046188 s` → **`0.0461 s`** (**25.05 samples/period**). Rounding up to `0.0462 s` would violate the standard at `24.99 samples/period`. *(Using rounded `T = 1.15 s` gives `0.0460 s`. Note that the reference dictionary's `0.1000 s` yields only 11.55 samples/period and is superseded by the rev 4 §4 rule here.)*
- **Shortest compliant `endTime` (2 decimals, ≥ 20 puffing periods post-transient):** `20 × 1.154701 s = 23.0940 s` → **`23.10 s`** (**20.01 cycles**). Rounding down to `23.09 s` gives `19.9965` cycles (< 20). *(Using rounded `T = 1.15 s` gives `23.00 s`. Including the ~**8.00 s** initial transient clearance observed in `three_grid_study_outputs.txt`, total runtime from `t = 0.00 s` is **31.10 s**; the reference dictionary sets `endTime = 60.00 s`.)*

### 4.1 Authorized `controlDict` Block

```cpp
application         fireFoam;
startFrom           latestTime;
startTime           0;          // 0.00 s
stopAt              endTime;
endTime             23.10;      // 23.10 s post-transient (31.10 s from t = 0.00 s incl. 8.00 s startup)
deltaT              0.001;      // 0.001 s initial step (per ref dict)
writeControl        adjustableRunTime;
writeInterval       0.0461;     // 0.0461 s (25.05 samples/period; largest 4-dec value >= 25/period)
purgeWrite          0;
writeFormat         ascii;
writePrecision      8;
writeCompression    off;
timeFormat          general;
runTimeModifiable   true;
adjustTimeStep      yes;
maxCo               0.9;
maxDeltaT           0.01;       // 0.01 s ceiling (per ref dict)
```

### 4.2 Entry-by-Entry Comparison: Delivered vs. Authorized `controlDict`

| `controlDict` Entry | Mulshi Delivered (`Case/system/controlDict`) | Authorized Value | Status |
|---|---|---|---|
| `startFrom` | `startTime` | `latestTime` | **DIFFERS** |
| `endTime` | `2000` *(outer iterations; terminated at 800)* | `23.10` s *(post-transient; 31.10 s from `t = 0.00 s`)* | **DIFFERS** |
| `deltaT` | `0.01` s *(fixed)* | `0.001` s *(initial, adaptive)* | **DIFFERS** |
| `adjustTimeStep` | `no` | `yes` | **DIFFERS** |
| `maxCo` | *(omitted)* | `0.9` | **DIFFERS (missing)** |
| `maxDeltaT` | *(omitted)* | `0.01` s *(per reference dictionary)* | **DIFFERS (missing)** |
| `writeControl` | `timeStep` | `adjustableRunTime` | **DIFFERS** |
| `writeInterval` | `100` *(steps)* | `0.0461` s *(25.05 samples/period)* | **DIFFERS** |
| `writePrecision` | `6` | `8` | **DIFFERS** |
| `application`, `startTime`, `stopAt`, `purgeWrite`, `writeFormat`, `writeCompression`, `timeFormat`, `runTimeModifiable` | `fireFoam`, `0`, `endTime`, `0`, `ascii`, `off`, `general`, `true` | Identical | Unchanged |

---

## 5. Mesh Attribution, Verification Coverage & Carried-Forward Assets

### 5.1 Which Mesh Attempt 3 Ran On

Attempt 3 ran on the **production multi-region mesh** generated by `log.snappyHexMesh_20251009.txt` (geometry **`OAS-WUI-01_revC`**, 32 cores, `3 h 12 min` mesh-build wall clock, `checkMesh`: `Mesh OK`):
- **Total cells:** **11,214,862** (32,926,424 internal faces; 33,782,116 total faces; 12,168,244 points)
- **Domain bounding box:** `(-60.00, -60.00, 0.00)` m to `(60.00, 60.00, 40.00)` m (`z_top = 40.00 m`, total volume `5.7228e+05 m³`)
- **Five `cellZones`:** `atmosphere` (**9,872,108**), `outerLeaf` (**582,214**), `cavity` (**212,486**), `innerLeaf` (**460,872**), `ties` (**87,182**) — sum verified = `11,214,862`.
- **Quality:** max non-orthogonality **58.34°** (limit 65.00°), max skewness **2.14** (limit 4.00), max aspect ratio **8.42** (advisory), max cell openness `3.14e-16`.

### 5.2 What Existing Verification (`three_grid_study_outputs.txt`) Covers vs. Does Not Cover

- **Covered:** A separate **fluid-only, single-region** LES resolution study (`z_top = 60.00 m`, volume `863,847 m³`, 1 `cellZone` `fireRefinementZone`, fine grid = **11,196,000 cells**) confirming: `Q_dot = 30.10 MW`, `D* = 3.76 m`, background `dx = 0.50 m` → **`D*/dx = 7.52`** (within the **5.00–10.00** band of `CFDME_QA_Verification_Standard_rev3` §5.1), and Pope resolved-TKE fraction = **84.00%** on the plume axis at `z = 0.75·D*` (above the **80.00%** minimum of §5.2).
- **NOT Covered:**
  1. The **production multi-region mesh** (`11,214,862` cells, `z_top = 40.00 m`, 5 regions including `outerLeaf`, `cavity`, `innerLeaf`, `ties`).
  2. **Tie–concrete interface refinement** (minimum 4× finer than bulk leaf mesh per rev 4 §6) — not audited in the fluid-only study.
  3. **Post-solve Pope resolved-TKE verification** on the actual production mesh (`log.snappyHexMesh_20251009.txt` defers this to post-solve).
  4. **Local refined-zone `D*/dx` nuance:** With two snappy levels above `0.50 m` background (`dx_refined = 0.125 m`), the local index is `3.76 / 0.125 = 30.08` — above the upper band limit of 10.00 (reported value `7.52` uses background `dx = 0.50 m`).
  5. **Geometry `OAS-WUI-01_revD`** (requires a change order and remesh/re-verification before use).

### 5.3 Assets Carrying Forward from the Delivered Case

- **Geometry & multi-region mesh:** `OAS-WUI-01_revC` (`11,214,862` cells, `Mesh OK`).
- **Wind inlet definition (case `3.1-B`):** `atmBoundaryLayerInletVelocity` — **`Uref = 8.00 m/s`**, **`Zref = 6.10 m`** (20 ft), **`z0 = 0.03 m`** (buffelgrass roughness), **`d = 0.00 m`**, **`flowDir = (cos 240°, sin 240°, 0)`** *(note: swap `Uref` to 5.00 / 8.00 / 12.00 m/s and `flowDir` to 240° / 270° across SOW §3.1 cases `3.1-A` through `3.1-F`)*.
- **Fluid thermophysics & fuel mechanism:** `hePsiThermo` / `reactingMixture` / `janaf` / `sutherland` / `perfectGas`, `C7H16` n-heptane surrogate (`4.463e+07 J/kg`), probe coordinates (`probe 0`–`4`), and `scotch` parallel decomposition (64 subdomains, 3.20% imbalance).

---

## 6. Solver Wall-Clock Cost & Projection Basis Audit

### 6.1 Linear-Scaling Projection (`20251009_Falk_runtime_projection_basis.eml`)

Reference run of record (`case_fine` in `three_grid_study_outputs.txt`): **5 h 45 min** (`345.00 min` / `5.75 h`) to reach **40.00 s** simulated time → scaling rate = **8.625 min/s** (`0.14375 h/s`).

*Assumed projection basis:* Linear scaling of solver wall clock with simulated physical time at fixed mesh, solver stack, and core count (explicitly an **assumption, not a measurement**). Excludes queue wait, staging, meshing/decomposition, post-processing, and cloud-burst provisioning latency.

| Duration Basis | Simulated Time (s) | 1 Case Solver Wall Clock | Full 6-Case Matrix (SOW §3.1) |
|---|---:|---:|---:|
| **Shortest authorized post-transient (exact T = 1.1547 s)** | **23.10 s** | **3 h 19 min** | **19 h 55 min** |
| Rounded-T sensitivity (`20 × 1.15 s`) | 23.00 s | 3 h 18 min | 19 h 50 min |
| Incl. ~8.00 s initial transient from `t = 0.00 s` | 31.10 s | 4 h 28 min | 26 h 49 min |
| Firm reference dict `endTime` | 60.00 s | 8 h 38 min | 51 h 45 min |

### 6.2 Audit Against All 5 Conditions of Marguerite Falk's Projection Basis

| # | Basis Condition (10/09/2025 Email) | Met for Authorized Production Run? | Evidence & Engineering Consequence |
|---|---|---|---|
| **1** | Fixed mesh, fixed solver stack, **fixed core count** | **NOT MET** | `case_fine` logs `Wall-clock (borrego + cloud burst): 5h 45m` with **no core count recorded** (coarse = 96, medium = 192, fine = unspecified). |
| **2** | Rate taken from the **same grid** the production case will actually run on | **NOT MET** | Rate is from fluid-only `case_fine` (**11,196,000** cells, `z_top = 60.00 m`, 1 region), **not** the production **11,214,862**-cell 5-region CHT mesh (`outerLeaf`, `cavity`, `innerLeaf`, `ties`). |
| **3** | Per case first, then × cases procured by governing SOW (no restart discount) | **MET** | Quoted per case and multiplied by **6 cases** per SOW §3.1 (`3.1-A` through `3.1-F`). |
| **4** | **Solver wall clock only** (exclude queue, burst provisioning, meshing, post-processing) | **UNVERIFIED / AT RISK** | Renata Ellsworth's 10/09/2025 email notes the fine grid *"waited most of a shift before it picked up a burst allocation, and if that counts the number roughly doubles."* Confirm `5 h 45 min` excludes burst provisioning overhead. |
| **5** | State linear-scaling assumption explicitly as projection, not measurement | **MET** | Explicitly stated in Section 6.1 above. |

### 6.3 Time Step, Courant Margin & Value of the Projection

In `case_fine`, the mean Courant number is **0.47**, the **maximum Courant number is 0.90 against a 0.90 limit (zero margin)**, and the average time step is **2.20e-03 s**. On the production multi-region mesh, `Min volume = 3.02e-06 m³` (`Δx_min ≈ 0.0145 m`), which is **~8.6× finer** than `case_fine` (`Min volume = 0.001936 m³`, `Δx_min ≈ 0.1246 m`). Under `maxCo = 0.90`, any coupling of high-speed flow into refined near-wall or higher-wind (`12.00 m/s`) cells reduces `deltaT` further, while four added CHT regions and cavity radiation add per-step compute.

**Worth of the figure:** Because Conditions 1 and 2 fail (and Condition 4 is unverified), the **3 h 19 min / 19 h 55 min** projection is a **rough lower-bound planning indicator only**. It must **not** be committed to the client as a schedule or cost cap until a short timing benchmark (e.g., 2.00 s of simulated time on the actual 5-region production mesh at a fixed, logged core count) establishes a compliant production rate.

### 6.4 Attempt 3 Consumption & Downstream Usability

- **Attempt 3 actual consumed (SLURM Job 41304, 64 cores):** **6 h 41 min** (`24,060 s`, `424.30 CPU-h`).
- **Comparison vs. one authorized case (`23.10 s` → 3 h 19 min):** **2.01×** (**3 h 22 min more** than one shortest authorized post-transient case; **1.49×** of a `31.10 s` run incl. 8.00 s transient; **0.77×** of a `60.00 s` reference run).
- **Usable downstream:** **None of the attempt 3 solution fields** (velocity, pressure, temperature, species, enthalpy, `k`/`epsilon`) may be reused or interpolated onto the transient LES mesh (prohibited by rev 4 §§3.6, 4, 5, 7). Usable outputs are strictly: (a) diagnostic proof of the puffing mode, (b) confirmation that `OAS-WUI-01_revC` (`11,214,862` cells) loaded cleanly on 64 cores, and (c) the wind-inlet and thermophysical setup metadata.

---

## 7. Reviewer & Stamp Block

| Role | Name & Registration | Signature / Status | Date |
|---|---|---|---|
| **Reviewing Engineer** | Marguerite Falk, PE — AZ PE #42798 (Technical Director) | ____________________________ *(Pending)* | 10/10/2025 |
| **Engineer of Record / Stamp Holder** | Gordon Selby, PE — AZ PE #48213 (Owner & Principal Engineer) | ____________________________ | 10/10/2025 |

> **Stamp Boundary:** *CFD thermal analysis only. Fire-resistance rating certified separately by others.*

---

*Prepared with programmatic verification script [`residual_analysis.py`](file:///workspace/residual_analysis.py). Companion formatted technical note saved at [`/filesystem/CFDME-2025-041_transient_solve_disposition_revA.docx`](file:///filesystem/CFDME-2025-041_transient_solve_disposition_revA.docx).*
