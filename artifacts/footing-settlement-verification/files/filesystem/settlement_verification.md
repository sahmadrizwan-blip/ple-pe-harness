# Verification Report — Package A, Item 051: Block C Spread Footing Long-Term Settlement

**Project:** Birchwood Village Expansion Program — Package A  
**Site:** 1802 Larchwood Avenue, Columbus, OH 43210  
**Owner:** Thornbury State University, Office of Capital Programs  
**Register Item:** Item 051 (Due: `07/20/2026`, ahead of `07/22/2026` Level-3 concrete placement hold-point)  
**To:** Adrian Vance, Project Engineer — Thelbridge Project Management Services (`avance@thelbridgepm.com`)  
**From:** Rahul Nimkar, Geotechnical Reviewer — Thelbridge Project Management Services (`rnimkar@thelbridgepm.com`)  
**Cc:** Rachel Marlbeck, University Program Director — Thornbury State University (`rmarlbeck@thornbury.edu`)  
**Date:** `07/20/2026`  
**Disposition:** **`NOT VERIFIED`** *(Hold Open — EOR Written Disposition & No-Additional-Load Notice Triggered)*  
**Companion Deliverables:** [`Thelbridge_Verification_Memo_Item051_BlockC.docx`](file:///workspace/Thelbridge_Verification_Memo_Item051_BlockC.docx), [`settlement_calc.py`](file:///workspace/settlement_calc.py)

> *Note on terminology:* Per Thelbridge register conventions (`Thelbridge_Verification_Register_PkgA.xlsx`, COVER tab), design-review dispositions use `VERIFIED`, `VERIFIED WITH COMMENT`, or `NOT VERIFIED`. Formal approval authority rests solely with the Engineer of Record (EOR).

---

## 1. Purpose

This report documents the independent geotechnical verification of **Package A Verification Register Item 051**, covering Block C spread-footing foundations and long-term primary consolidation settlement of the underlying 18-ft-thick compressible CL clay aquitard (`El. 738.0 ft` to `El. 720.0 ft`). Per Owner Program Director Rachel Marlbeck's written directive dated `07/06/2026`, no permanent work on Package A proceeds until Thelbridge has issued a written verification.

---

## 2. Documents Reviewed

| Document Title / Identifier | Rev. / Date | Originator | Scope / Key Reference |
|---|---|---|---|
| `Thelbridge_Verification_Register_PkgA.xlsx` | `07/15/2026` | Thelbridge PM Services | Item 051 scope, conventions, schedule |
| Geotechnical Investigation Report `KGI-2024-0417` | Rev.2 / `02/14/2025` | Kelbrook Geotechnical, Inc. | §§5.2, 6.3, 7.1, 8.1, Table 5-1, Table 8-1, §9.1 |
| Boring Logs & GW Monitoring `B-01` to `B-09` (App. A) | `11/2024`; 19 rounds | Kelbrook Geotechnical, Inc. | Boring `B-09` (Block C), shallow piezometer `P-09` |
| Consolidation Test Data (ASTM D2435) `VMT-2025-0109-CON` | Rev.0 / `01/09/2025` | Vantree Materials Testing, LLC | `B-06 U3` & `B-08 U2`: `Cc`, `Cr`, `e0`, `σ'0`, `σ'p`, `cv` |
| Geotechnical Index Test Data `VMT-2024-0917-PkgA-INDEX` | `01/09/2025` | Vantree Materials Testing, LLC | Unit weights (ASTM D7263), Atterberg limits, USCS |
| Design Basis Memorandum `CB-DBM-001` | Rev.2 / `11/14/2025` | Calloway Braddock (EOR) | §7.3 Shallow Foundations — Block C |
| Block C Settlement Calculation `CB-GEO-007` | Rev.0 / `09/30/2025` | Calloway Braddock (EOR) | Sheets 1–5 (Schmertmann; Sheet 4 blank) |
| Sheet `S-101` Foundation Plan | Rev.4 / `05/29/2026` | Calloway Braddock (EOR) | Block C plan & revision block (`Rev.2 = 12/12/2025`) |
| Sheet `S-201` Foundation Sections & Details | Rev.4 / `05/29/2026` | Calloway Braddock (EOR) | Detail `3/S-201` (`7'-6"×7'-6"×2'-0"`, `El. 746.0`) |
| Specification Section `31 20 00` — Earth Moving | Rev.3 / `03/06/2026` | Calloway Braddock (EOR) | Article 3.6.A–C settlement tolerance & notice |
| Settlement Monitoring `SM-BLKC-2026-Rev14.xlsx` | Rev.14 / `06/26/2026` | Rowan Bay Constructors, Inc. | Rounds 1–15, `MP-1` to `MP-12`, `BM-SITE-A1` |
| Monthly Progress Report No. 14 (June 2026) | `07/06/2026` | Thelbridge PM Services | §5.5 settlement monitoring status (`0.61 in`) |
| Progress Meeting Minutes No. 26 | `07/09/2026` | Thelbridge PM Services | Items `26.4.1` and `26.7.1` |
| Project Directory and Distribution List | Rev.4 / `06/30/2026` | Thelbridge PM Services | Standing lists `5.1`–`5.5` & contact directory |
| Owner Verification Directive (R. Marlbeck email) | `07/06/2026` | Thornbury State University | Written verification hold-point directive |
| Pour-Readiness Notification (S. Kendrow email) | `07/14/2026` | Rowan Bay Constructors, Inc. | `07/22/2026` 0530 Level-3 placement request |

---

## 3. Basis of Review

- **Governing Tolerance & Notice (`Spec 31 20 00 Rev.3`, Article 3.6.A–C):**
  - Maximum total settlement: **`1.0 in`**.
  - Maximum differential settlement: **`0.5 in` over `30 ft`**.
  - Article 3.6.B: *"Where predicted or monitored settlements exceed the tolerances of Paragraph A, the Structural Engineer of Record shall be notified in writing and no additional load shall be applied until a written disposition is issued."*
  - Article 3.6.C: Cumulative settlement approaching either tolerance shall be reported immediately.
- **Geotechnical Framework (`KGI-2024-0417 Rev.2`, §§5.2, 6.3, 8.1, 9.1):**
  - Total settlement = Immediate elastic settlement ($S_i$) + Primary consolidation settlement ($S_c$) of the 18-ft CL clay aquitard (`El. 738.0` to `El. 720.0`, double drainage, $H_{dr} = 9.0\text{ ft}$).
  - Because $\sigma'_p = 1,900\text{ psf}$ exceeds recorded $\sigma'_0 = 1,850\text{ psf}$ by only $50\text{ psf}$ ($\text{OCR} = 1.03$), the clay is essentially normally consolidated. Any $\Delta\sigma > 50\text{ psf}$ triggers virgin compression along $C_c = 0.28$.
- **Equations Evaluated (Python `settlement_calc.py`):**
  - **Case A (Bilinear $C_r/C_c$):** $S_c = \frac{C_r H}{1+e_0}\log_{10}\!\left(\frac{\sigma'_p}{\sigma'_0}\right) + \frac{C_c H}{1+e_0}\log_{10}\!\left(\frac{\sigma'_0+\Delta\sigma}{\sigma'_p}\right)$
  - **Case B (Simplified NC, GIR Eq. 8.1):** $S_c = \frac{C_c H}{1+e_0}\log_{10}\!\left(\frac{\sigma'_0+\Delta\sigma}{\sigma'_0}\right)$
  - **Time-rate (Terzaghi 1-D):** $t = T_v H_{dr}^2 / c_v$ with $T_v = (\pi/4)U^2$ for $U \le 0.60$ and $T_v = -0.9332\log_{10}(1-U) - 0.0851$ for $U > 0.60$.

---

## 4. Quantitative Verification Results

### 4.1 Primary Consolidation & Total Settlement ($\Delta\sigma = 900\text{ psf}$ at `El. 729.0 ft`)

| Component / Case | Computed | Tolerance | Ratio / DCR | Status |
|---|---|---|---|---|
| Immediate elastic $S_i$ (`CB-GEO-007` Sheet 3, `F-C6` max) | `0.901 in` (`0.90 in`) | `1.0 in` | `90%` | Incomplete alone |
| Case A — Recompression (`1,850 → 1,900 psf`, $C_r = 0.045$) | `0.059 in` | — | — | Component |
| Case A — Virgin compression (`1,900 → 2,750 psf`, $C_c = 0.28$) | `5.058 in` | — | — | Component |
| **Case A — Primary Consolidation $S_c$ (bilinear)** | **`5.117 in`** | `1.0 in` | **`512%`** | **EXCEEDS (+4.12 in)** |
| **Case B — Primary Consolidation $S_c$ (simplified NC)** | **`5.423 in`** | `1.0 in` | **`542%`** | **EXCEEDS (+4.42 in)** |
| **Total Settlement ($S_i + S_c$) — Case A (bilinear)** | **`6.018 in`** | `1.0 in` | **`602%`** | **EXCEEDS (+5.02 in)** |
| **Total Settlement ($S_i + S_c$) — Case B (simplified NC)** | **`6.324 in`** | `1.0 in` | **`632%`** | **EXCEEDS (+5.32 in)** |
| Sensitivity: profile $\sigma'_0 = 1,684.8\text{ psf}$ (bilinear / NC) | `4.475 / 5.855 in` | `1.0 in` | `448–586%` | **EXCEEDS** |
| 18-sublayer numerical check (constant $\Delta\sigma = 900\text{ psf}$, bi / NC) | `4.418 / 5.984 in` | `1.0 in` | `442–598%` | **EXCEEDS** |

### 4.2 Independent Cross-Check vs. Kelbrook GIR Rev.2 Table 8-1

| Mid-Clay $q$ (psf) | GIR Table 8-1 (in) | Computed NC $S_c$ (in) | Difference (in) |
|---:|---:|---:|---:|
| `100` | `0.7` | `0.720` | `+0.020` |
| `300` | `2.1` | `2.056` | `-0.044` |
| `600` | `3.8` | `3.843` | `+0.043` |
| `1,000` | `5.9` | `5.912` | `+0.012` |
| `1,200` | `6.8` | `6.840` | `+0.040` |

### 4.3 Time-Rate of Consolidation (Double Drainage, $H_{dr} = 9.0\text{ ft}$, $c_v = 4.4\times 10^{-4}\text{ cm}^2/\text{s} = 0.04092\text{ ft}^2/\text{day}$)

- **$t_{50}$ ($T_v = 0.196$):** **`389 days` (`1.06 yr`)**
- **$t_{90}$ ($T_v = 0.848$):** **`1,679 days` (`4.60 yr`)** *(range: `4.49 yr` for B-06 to `4.70 yr` for B-08)*
- **$t_{95}$ ($T_v = 1.129$):** **`2,235 days` (`6.12 yr`)**

### 4.4 Field Settlement Monitoring (`SM-BLKC-2026-Rev14.xlsx`, `12/12/2025` to `06/26/2026`)

- **Latest maximum cumulative settlement (`06/26/2026`):** **`-0.61 in`** at **`MP-7`** (`FTG-C7`, `61%` of `1.0 in` limit).
- **Latest minimum cumulative settlement (`06/26/2026`):** **`-0.31 in`** at **`MP-12`** (`FTG-C12`).
- **Max–min differential across Block C (`MP-7` vs. `MP-12`, diagonal):** **`0.30 in`** (`60%` of `0.5 in` limit).
- **Largest adjacent-bay differential (`MP-7` vs. `MP-3`):** **`0.23 in`** (`46%` of `0.5 in` limit).
- **Rate acceleration at `MP-7` (NOT stabilized):**
  - First three 14-day intervals (`12/12/2025` → `01/23/2026`, 42 days): **`-0.09 in`** (`-0.00214 in/day`).
  - Last three 14-day intervals (`05/15/2026` → `06/26/2026`, 42 days): **`-0.19 in`** (`-0.00452 in/day`; final round `-0.07 in` = `-0.00500 in/day`).
  - **Acceleration ratio:** **`2.11×`** — concave-downward curve; settlement has not entered a decelerating phase.

---

## 5. Premise-Applicability Matrix & Conflicting-Record Register

| Parameter / Item | Source A (Verbatim) | Source B / Independent Check | Valid? / Impact |
|---|---|---|---|
| **Consolidation calculation** | `CB-GEO-007` Sheet 4: *"Not computed. Serviceability taken from the immediate settlement result on Sheet 3."* | `GIR Rev.2` §§8.1 & 9.1 require EOR to compute clay consolidation. | **INVALID** — Omission invalidates "SATISFACTORY" conclusion. |
| **Footing size & bearing El.** | `S-201 Rev.4` (`05/29/2026`) Detail 3: `7'-6"×7'-6"×2'-0"`, underside `El. 746.0` (8.0 ft above clay). | `CB-GEO-007` Sheet 2: `8.5×8.5` to `10.5×10.5`, underside `El. 740.5` (2.5 ft above clay); `SM-BLKC-2026-Rev14` lists `8.5×8.5×30"` to `10.5×10.5×36"`. | **HOLD** — Reconcile as-built geometry & recompute exact $\Delta\sigma$ (even at `El. 746.0`, 2:1 stress of ~`544 psf` gives >`3.5 in` consolidation). |
| **`S-101` Rev.2 date** | `CB-GEO-007` Sheet 2 cites `S-101 Foundation Plan Rev.2 (09/12/2025)`. | `S-101 Rev.4` revision block records `Rev.2` as **`12/12/2025`**. | **Error** — Correct revision citation in `CB-GEO-007 Rev.1`. |
| **Effective stress $\sigma'_0$ at `El. 729.0`** | Recorded **`1,850 psf`** in `VMT-2025-0109-CON`, `GIR Table 5-1`, `CB-GEO-007`. | First-principles profile check: `12×118 + 9×120 − 13×62.4 = 2,496.0 − 811.2 =` **`1,684.8 psf`** (`-165.2 psf`). | **Conflict** — Kelbrook to reconcile; both values exceed `1.0 in` by `4.5–6.3×`. |
| **Governing footing mark** | `CB-GEO-007`: `F-C6` heaviest (`432 kips`, `3,730 psf`); `F-C7 = 412 kips`. | `SM-BLKC-2026-Rev14`: `MP-7 / FTG-C7` settled most (`-0.61 in`), noted as *"heaviest tributary load"*. | **Conflict** — EOR to verify actual tributary column loads. |
| **CL clay $\gamma_t$** | `VMT-2025-0109-CON` specimen tabs: `118.3 pcf` (`B-06 U3`), `118.5 pcf` (`B-08 U2`). | `Geotech_Index_Test_Data.xlsx` (`D7263`) & `VMT-2025-0109-CON` Summary: design `120 pcf`. | Minor (`<2%`); confirm basis in reconciliation. |
| **Secondary compression $C_\alpha$** | **NOT RECORDED** in `VMT-2025-0109-CON` or `GIR Rev.2`. | Post-primary creep beyond $t_{90} \approx 4.6\text{ yr}$ is unquantified. | Open — Kelbrook to advise if $C_\alpha$ testing is required. |

---

## 6. Determination & Required Actions Before Closure

**Determination: `NOT VERIFIED` (Item 051 Remains OPEN)**

Verification Register Item 051 is dispositioned as **`NOT VERIFIED`** and remains **OPEN**. Under **Specification Section 31 20 00 Rev.3 Article 3.6.B**, **Gregory Nash, PE (EOR, Calloway Braddock Structural Engineers, LLC)** must be notified in writing immediately, and **NO ADDITIONAL LOAD MAY BE APPLIED TO BLOCK C** until a sealed written EOR disposition is issued.

| # | Responsible Party | Required Deliverable / Action Prior to Closure |
|---|---|---|
| 1 | Calloway Braddock Structural Engineers, LLC (`Gregory Nash, PE` — EOR) | Issue sealed `CB-GEO-007 Rev.1` computing full 1-D primary consolidation (bilinear $C_r/C_c$ and/or NC), time-rate, and differential consolidation settlement across all 12 Block C footings, correcting `S-101 Rev.4` citations and reconciling `F-C6` vs. `F-C7` tributary loads. |
| 2 | Calloway Braddock Structural Engineers, LLC (`Gregory Nash, PE` — EOR) | Issue written Article 3.6.B engineering disposition and remediation plan for Block C and reconcile `S-201 Detail 3` (`7'-6"×7'-6"`, `El. 746.0`) vs. as-built footings. |
| 3 | Kelbrook Geotechnical, Inc. (`Alden Roscombe, PE`) | Reconcile recorded $\sigma'_0 = 1,850\text{ psf}$ vs. profile-derived `1,684.8 psf` (`165.2 psf` difference) and design $\gamma_t = 120\text{ pcf}$ vs. specimen `118.3–118.5 pcf`; advise on secondary compression ($C_\alpha$). |
| 4 | Rowan Bay Constructors, Inc. (`Dennis Halloran, PLS` / `Marcus Whitfield`) | Submit as-built Block C footing dimensions, thicknesses, and bottom elevations (`El. 740.5` vs. `El. 746.0`). Continue closed-loop monitoring on `MP-1` to `MP-12` (consider weekly frequency) and confirm halt of additional loading on Block C. |
| 5 | Thelbridge PM Services (`Adrian Vance`, Project Engineer) | Issue formal written Article 3.6.B notice to Gregory Nash, PE (cc Rachel Marlbeck, plus List `5.4` Hold-Point Release recipients as applicable). Hold Item 051 `OPEN` as `NOT VERIFIED` until Actions 1–4 are verified. |
