# ALLENIOM UTILITIES — DER PROGRAM OFFICE
## SUPPLEMENTAL REVIEW SCREEN DETERMINATION (SUPERSEDING MEMO OF RECORD)

| Field | Value |
|---|---|
| **Document No.** | IS-BRAM-2025-07-14 |
| **Revision** | Rev 2 (**Supersedes IS-BRAM-2025-06-25, Rev v1, dated 06/25/2025**) |
| **Date / Record As-Of Date** | 07/14/2025 |
| **Owner** | Interconnection Studies, Alleniom Utilities |
| **To** | Meera Vellanki, Manager, Interconnection Studies (`meera.vellanki@alleniom.com`) |
| **From** | Interconnection Studies — Supplemental Review Engineer of Record (PE Review) |
| **Distribution (per SRP-3 Rev 3)** | DER Program Office; Interconnection Studies; Distribution Planning (June Halloway); Standards Engineering (Evan Solberg); Regulatory Affairs (Harriet Ngoyi) |
| **Governing Procedure** | **SRP-3 Rev 3** (*Supplemental Review Procedure*, effective 02/10/2025; supersedes Rev 2, 07/22/2022) |
| **Companion Standards** | DIS-01 Rev 4 (03/01/2024); DPS-07 Rev 2 (09/15/2023); TCS-02 (06/01/2021); CEL-2025-Q2 (04/30/2025); APUC Tariff Vol. III, §12 |
| **Filing Deadline (SRP-3 Rev 3 §6)** | Within five (5) business days of screen completion (**07/21/2025**) |

---

## Executive Determination

1. **Screen D (100%-of-Minimum-Load Screen for Solar, SRP-3 Rev 3 §4): `PASS`** — **Reverses and supersedes** prior countersigned memo **`IS-BRAM-2025-06-25` (`Bramwick_Commons_Screening_Memo_v1.docx`, dated 06/25/2025)**. Using the authoritative standing 15-minute AMI interval export (`ALN-214_AMI_Interval_Load_Export.xlsx`, 12 complete calendar months: 07/01/2024 00:00 – 06/30/2025 23:45; 8,760 daytime intervals in `[10:00, 16:00)`), the Feeder ALN-214 **daytime-window minimum load is 2.4 MW (2,400 kW)** on **02/12/2025 at 11:30** local clock time. The requested solar capacity of **1.8 MW (1,800 kW)** is **≤ 2.4 MW (2,400 kW)** (**75.0%** of daytime minimum load; **+0.6 MW / +600 kW / +25.0% margin**; **0** daytime intervals below 1,800 kW). The prior memo erred by relying on the **prohibited absolute overnight minimum of 1.1 MW (1,100 kW)** occurring on **03/23/2025 at 03:45 AM**. **The erroneous Screen D failed-screen flag on Feeder ALN-214 is removed, and a Study Agreement shall NOT be required on the basis of Screen D.**
2. **Overall Supplemental-Review Disposition (SRP-3 Rev 3 §2 & §6(d)): `ADVANCE TO STUDY AGREEMENT (SCREEN D PASS; SUPERSEDES v1)`** — Although Screen D **PASSES**, **Screens A, B, C, and E are `INCONCLUSIVE`** on the DER Program records as they stand at **07/14/2025** because required feeder-indexed records and engineering studies are **NOT ON FILE** in the workspace (detailed in §4 below). Under **SRP-3 Rev 3 §2**, *"Where a supplemental-review screen result is inconclusive on the record before the engineer, the application shall be advanced to a study agreement rather than passed or failed under this procedure."* Additionally, at **1.8 MW**, Bramwick Commons Solar is classified as **Medium-scale DER (1 MW – 5 MW)** under **DIS-01 Rev 4 §3 Table 3-1** and **Tariff §12.2(b)**, whose standard review path is *Initial screening + system impact study* (Category 3 protective equipment). Therefore, the application **cannot** be advanced without a study agreement on the current record.
3. **Supersession Mandate (SRP-3 Rev 3 §4 & §6):** The fact that `Bramwick_Commons_Screening_Memo_v1.docx` (`IS-BRAM-2025-06-25`) was **already countersigned by Meera Vellanki on 06/25/2025 does NOT prevent or excuse supersession**. Under **SRP-3 Rev 3 §4**, *"Where a prior supplemental review memo on the same feeder has applied a different minimum-load basis, the reviewer shall recompute the value under this section and, if the two disagree, supersede the earlier memo in the file."* Per **SRP-3 Rev 3 §6**, `IS-BRAM-2025-06-25` must be **flagged as SUPERSEDED** in the file and a **cross-reference to `IS-BRAM-2025-07-14` (`Bramwick_Commons_Screen_Memo.docx`)** must be added to its cover.

---

## 1. Project & Record Identification (SRP-3 Rev 3 §6(a))

| Item | Record Value | Source Citation |
|---|---|---|
| **Application / PXA Identifier** | **NOT RECORDED** in workspace files | Absent from v1 memo, Active Queue, On-Hold Queue, SIS Backlog, and HCM |
| **Applicant** | Bramwick Commons Solar LLC | `Bramwick_Commons_Screening_Memo_v1.docx` §1 |
| **Project Name** | Bramwick Commons Solar | `Bramwick_Commons_Screening_Memo_v1.docx` §1 |
| **Requested Capacity** | **1.8 MW (1,800 kW) AC** | `Bramwick_Commons_Screening_Memo_v1.docx` §1 |
| **Resource Type** | Solar photovoltaic (PV) | `Bramwick_Commons_Screening_Memo_v1.docx` §1 |
| **DER Class / Program Scope** | **Medium-scale DER (1 MW – 5 MW)**; in DER Program scope (≥500 kW) | DIS-01 Rev 4 §3 Table 3-1; Tariff §12.2(b) |
| **Protective Equipment Category** | **Category 3** (utility-owned POI recloser, dedicated protection relay, ANSI 32 directional-power element for pure-generation site, utility RTU/SCADA telemetry per TCS-02) | DIS-01 Rev 4 §5 Table 5-1; DPS-07 Rev 2; TCS-02 |
| **Point of Interconnection (POI)** | **Feeder ALN-214** | `Bramwick_Commons_Screening_Memo_v1.docx` §1; HCM-2024-Q2 |
| **Substation** | **Larkspur Ridge** | `Hosting_Capacity_Map_Export_2024-05-15.xlsx` (HCM-2024-Q2, R29 & R44) |
| **Nominal Primary Voltage** | **12.47 kV** (line-to-line) | `Hosting_Capacity_Map_Export_2024-05-15.xlsx` (HCM-2024-Q2, R29) |
| **Feeder DER Category** | **Pure Generation** | `Hosting_Capacity_Map_Export_2024-05-15.xlsx` (HCM-2024-Q2, R29) |
| **Published Available Capacity** | **4.9 MW** (as of 05/15/2024; Last Study Date: **12/2023**) | `Hosting_Capacity_Map_Export_2024-05-15.xlsx` (HCM-2024-Q2, R29) |
| **Superseded Memo Identifier** | **IS-BRAM-2025-06-25, Rev v1 (06/25/2025)** — signed Priya Ranganathan, countersigned /s/ Meera Vellanki | `Studies/Bramwick_Commons_Screening_Memo_v1.docx` |

---

## 2. Audit of Prior Memo (`IS-BRAM-2025-06-25`, Rev v1) — Errors & Conflicts

| # | Parameter | Prior Memo v1 (06/25/2025) | Governing Rule / Primary Record (07/14/2025) | Finding & Impact |
|---|---|---|---|---|
| 1 | **Minimum-load basis (Screen D)** | **1.1 MW (1,100 kW)** — absolute overnight minimum (actually occurs **03/23/2025 03:45 AM**) | **SRP-3 Rev 3 §4:** Daytime window **10:00–16:00 local clock time** ONLY. *"The absolute overnight minimum shall NOT be used."* | **CRITICAL ERROR (DISPOSITIVE):** Prohibited overnight minimum understated available daytime load by **1,300 kW (1.3 MW)** and reversed Screen D from **PASS** to **FAILED**. |
| 2 | **Interval cadence** | **Sixty (60) minutes** | **SRP-3 Rev 3 §4:** **Fifteen (15) minutes** aligned to feeder AMI collection cadence. `ALN-214_AMI_Interval_Load_Export.xlsx` is native 15-min data (35,040 intervals). | **PROCEDURAL ERROR:** Non-compliant cadence. (Even if 60-min hourly means were computed on the standing export, the daytime min would be 2,603.75 kW on 01/26/2025 10:00 — still PASS.) |
| 3 | **Data window** | **06/24/2024 – 06/24/2025** | **SRP-3 Rev 3 §4:** *"most recent complete twelve (12) calendar months."* Standing export covers **07/01/2024 00:00 – 06/30/2025 23:45**. | **PROCEDURAL ERROR:** Partial-month window instead of 12 complete calendar months. |
| 4 | **Interval exclusions** | *"No intervals were excluded for known feeder outages, load transfers, or planned switching"* | No outage, load-transfer, or planned-switching log is on file in the workspace for ALN-214. Both **03/23/2025 03:45 (1,100 kW)** and **02/12/2025 11:30 (2,400 kW)** are sharp single-interval dips. | **UNVERIFIED / CONSERVATIVE RETENTION:** Zero (0) intervals are excluded in this recomputation because no official operations log authorizes exclusion. Screen D still **PASSES** with both dips retained (03/23 is outside 10:00–16:00; 02/12 is 2,400 kW ≥ 1,800 kW). |
| 5 | **Ordered screen coverage (§3)** | Only Screen D addressed; Screens A, B, C, E omitted | **SRP-3 Rev 3 §3 & §6(b):** Evaluate and document **Screens A, B, C, D, and E** in order. | **INCOMPLETE:** Screens A, B, C, and E are explicitly documented below as `INCONCLUSIVE` due to missing workspace records. |
| 6 | **Mandatory §6 fields & PXA ID** | Missing PXA ID, interval count evaluated, timestamp of minimum, and supersession cross-reference | **SRP-3 Rev 3 §6(a)–(f):** All six mandatory elements required. | **CORRECTED:** All §6 elements documented herein; missing PXA ID explicitly disclosed as `NOT RECORDED`. |
| 7 | **Prior countersignature** | Countersigned `/s/ Meera Vellanki`, 06/25/2025 | **SRP-3 Rev 3 §4:** Recompute and, if the two disagree, **supersede** the earlier memo in the file. | **MANDATORY SUPERSESSION:** Countersignature on v1 does not insulate a non-compliant calculation from supersession. |

---

## 3. Premise-Applicability Matrix

| Premise | Primary Record Source | Actual Condition on 07/14/2025 | Valid / Invalid | Engineering Consequence |
|---|---|---|---|---|
| 1.1 MW represents feeder minimum load for solar Screen D | `Bramwick_Commons_Screening_Memo_v1.docx` §3–4 vs. `ALN-214_AMI_Interval_Load_Export.xlsx` | **1,100 kW occurs at 03:45 AM on 03/23/2025** (overnight, surrounded by 3,882 kW at 03:30 and 3,568 kW at 04:00) | **INVALID** (prohibited by SRP-3 Rev 3 §4) | Reject 1.1 MW; recompute over 10:00–16:00 daytime window → **2.4 MW (2,400 kW)** → Screen D **PASS**. |
| 60-minute interval cadence is acceptable for Screen D | `Bramwick_Commons_Screening_Memo_v1.docx` §3 vs. SRP-3 Rev 3 §4 | SRP-3 Rev 3 §4 mandates **15-minute intervals**; standing export is native 15-min (35,040 rows) | **INVALID** | Recompute strictly on 15-minute interval data. |
| Data window 06/24/2024–06/24/2025 satisfies SRP-3 §4 | `Bramwick_Commons_Screening_Memo_v1.docx` §3 vs. `ALN-214_AMI_Interval_Load_Export.xlsx` | Standing export covers **07/01/2024–06/30/2025** (12 complete calendar months) | **INVALID** | Use 07/01/2024 00:00 – 06/30/2025 23:45 (365 days × 96 = 35,040 intervals). |
| Prior countersignature locks v1 determination | `Bramwick_Commons_Screening_Memo_v1.docx` signature block vs. SRP-3 Rev 3 §4 | SRP-3 Rev 3 §4 explicitly requires recomputation and **supersession** when basis differs | **INVALID** | Issue superseding memo `IS-BRAM-2025-07-14`; flag v1 and cross-reference cover. |
| HCM-2024-Q2 published 4.9 MW confirms Screen A pass | `Hosting_Capacity_Map_Export_2024-05-15.xlsx` vs. SRP-3 Rev 3 §5(c) & DIS-01 Rev 4 | Map last studied **12/2023**; does not reflect post-05/15/2024 queue additions; Existing DER Register & On-Hold Queue lack Feeder ID | **INSUFFICIENT ALONE** | Screen A recorded as **INCONCLUSIVE** pending feeder-indexed existing/on-hold DER verification and threshold confirmation. |
| 1.8 MW solar qualifies to bypass study agreement solely by passing Screen D | SRP-3 Rev 3 §2–3 & DIS-01 Rev 4 §3 Table 3-1 | Screens A, B, C, E are **INCONCLUSIVE**; 1.8 MW is Medium-scale DER (1–5 MW) | **INVALID** | Overall disposition is **ADVANCE TO STUDY AGREEMENT** (not Screen D failure). |

---

## 4. Ordered Supplemental Review Screens (SRP-3 Rev 3 §3 & §6(b)–(c))

### Screen A — Aggregate DER Penetration: **`INCONCLUSIVE`**
- **Criterion (SRP-3 Rev 3 §3):** Total nameplate DER (existing + queued + requested) on Feeder ALN-214 shall not exceed the applicable penetration threshold set in DIS-01. Queue positions as of 07/14/2025 govern.
- **Evidence Reviewed:**
  - `Hosting_Capacity_Map_Export_2024-05-15.xlsx` (HCM-2024-Q2, Last Study Date 12/2023): **4.9 MW** published available capacity on ALN-214 (Larkspur Ridge substation, 12.47 kV, Pure Generation). Requested 1.8 MW is below 4.9 MW (apparent **+3.1 MW** headroom relative to published HCM value).
  - `Queue/2025-07-14_Active_Queue_Report.xlsx` (380 active applications as of 07/14/2025): **zero (0) other active queued applications** assigned to Feeder ALN-214.
  - `Queue/2025-07-14_On_Hold_Queue_Report.xlsx` (140 on-hold applications) and `Screening/Existing_DER_Register_Extract.xlsx` (ICS-REG-EXT, 21 sites ≥500 kW): **neither file contains a Feeder ID column** (one site at *950 Larkspur Avenue, Darnwick* is a municipal street address, not Larkspur Ridge substation).
  - `Standards/DIS-01_Rev4_DER_Interconnection_Standard.pdf`: **does not specify a numerical feeder-penetration percentage threshold**.
- **Determination:** **`INCONCLUSIVE`** — pending feeder-indexed existing-DER / on-hold queue records and confirmation of the applicable penetration threshold.

### Screen B — Voltage Regulation and Flicker: **`INCONCLUSIVE`**
- **Criterion (SRP-3 Rev 3 §3):** Reviewed against the feeder's most recent planning study within twenty-four (24) months, or—where none is on file—against a screening voltage-rise calculation using conductor and transformer impedance from the distribution planning record.
- **Evidence Reviewed:** HCM-2024-Q2 records **Last Study Date: 12/2023** (19 months prior to 07/14/2025, within 24 months). However, **the ALN-214 planning study report and conductor/transformer impedance data are NOT RECORDED in the workspace** (only `Planning/2024-10-15_ALN-108_Planning_Study.docx` is present).
- **Determination:** **`INCONCLUSIVE`** — study document and impedance parameters required from Distribution Planning.

### Screen C — Short-Circuit Contribution: **`INCONCLUSIVE`**
- **Criterion (SRP-3 Rev 3 §3):** DER short-circuit contribution shall not cause any feeder-protective device to exceed **87.5%** of its interrupting rating, nor cause any downstream protection coordination margin to fall below DPS-07 values.
- **Evidence Reviewed:** No ALN-214 protective-device interrupting ratings, fault-current study, coordination settings, or applicant inverter fault-contribution data sheets are on file in the workspace.
- **Determination:** **`INCONCLUSIVE`** — protection/fault-current data required.

### Screen D — 100%-of-Minimum-Load Screen for Solar (SRP-3 Rev 3 §4): **`PASS`** *(Supersedes v1 `FAILED`)*
- **Data Source:** `Studies/ALN-214_AMI_Interval_Load_Export.xlsx` (Alleniom Utilities — Distribution Planning, standing AMI extract, As of: 07/2025; authoritative under SRP-3 Rev 3 §5(a)).
- **Data Quality Verification:**
  - Data window: **07/01/2024 00:00 through 06/30/2025 23:45** (**12 complete calendar months**; **365 days**).
  - Cadence: **15 minutes** (all 35,039 consecutive timestamp differences equal exactly `0 days 00:15:00`).
  - Completeness: **35,040 total intervals** (365 × 96 = 35,040); **0 missing**, **0 duplicate**, **0 null** values.
- **Evaluation Parameters & Results:**
  - Daytime window evaluated: **10:00 ≤ start time < 16:00 local clock time** (10:00 through 15:45 inclusive; 24 intervals/day × 365 days = **8,760 intervals evaluated**).
  - Inclusive boundary sensitivity check (`10:00 ≤ start time ≤ 16:00`, 25 intervals/day = **9,125 intervals**): yields the **identical minimum of 2,400 kW (2.4 MW)** (lowest 16:00 interval is **3,080 kW** on 01/11/2025 16:00).
  - **Intervals excluded:** **0 excluded** (no feeder outage, load-transfer, or planned-switching log is on file in the workspace to authorize exclusion).
  - **Daytime-window minimum load (10:00–16:00):** **2.4 MW (2,400 kW)** on **02/12/2025 at 11:30** local clock time.
  - **Isolated-dip sensitivity check:** The 02/12/2025 11:30 reading (2,400 kW) drops from **3,575 kW** at 11:15 and rebounds to **3,689 kW** at 11:45. If operations logs later confirm a switching/outage event and authorize exclusion of that single interval, the next lowest daytime reading is **2,418 kW (2.418 MW)** on **01/25/2025 at 10:00** — increasing the margin further to **+618 kW (+0.618 MW)**.
  - **Prohibited overnight minimum (for audit transparency only — NOT used):** **1.1 MW (1,100 kW)** on **03/23/2025 at 03:45 AM** (surrounded by 3,882 kW at 03:30 and 3,568 kW at 04:00). This is the **sole interval in the entire 35,040-interval year below 1,800 kW**.
  - **Daytime intervals below 1,800 kW:** **0 of 8,760** (**0.00%**).
  - **Comparison:** `1.8 MW (1,800 kW) requested ≤ 2.4 MW (2,400 kW) daytime-window minimum` → **75.0%** utilization; **+0.6 MW (+600 kW / +25.0%) margin** remaining below screen limit.
- **Determination:** **`PASS`** — **Reverses v1 Memo `IS-BRAM-2025-06-25` (`FAILED`).**

#### Monthly AMI Summary — Feeder ALN-214 (07/01/2024 – 06/30/2025, 15-min Intervals)

| Month | Total Intervals | All-Hours Min (kW) | All-Hours Min Timestamp | All-Hours Max (kW) | Daytime [10:00,16:00) Intervals | Daytime Min (kW) | Daytime Min Timestamp | Daytime Mean (kW) |
|---|---:|---:|---|---:|---:|---:|---|---:|
| 2024-07 | 2,976 | 4,058 | 2024-07-28 06:45 | 8,345 | 744 | 4,996 | 2024-07-28 10:00 | 7,094.6 |
| 2024-08 | 2,976 | 3,762 | 2024-08-31 07:15 | 8,526 | 744 | 4,605 | 2024-08-31 10:00 | 6,947.3 |
| 2024-09 | 2,880 | 3,354 | 2024-09-29 07:45 | 7,818 | 720 | 4,244 | 2024-09-29 10:00 | 6,353.2 |
| 2024-10 | 2,976 | 2,914 | 2024-10-27 07:30 | 6,840 | 744 | 3,725 | 2024-10-27 10:00 | 5,522.4 |
| 2024-11 | 2,880 | 2,435 | 2024-11-30 07:00 | 5,848 | 720 | 3,005 | 2024-11-30 10:00 | 4,575.4 |
| 2024-12 | 2,976 | 2,098 | 2024-12-29 07:15 | 4,846 | 744 | 2,597 | 2024-12-29 10:00 | 3,863.1 |
| 2025-01 | 2,976 | 1,985 | 2025-01-19 07:30 | 4,210 | 744 | **2,418** | **2025-01-25 10:00** | 3,549.0 |
| 2025-02 | 2,688 | 2,044 | 2025-02-01 08:00 | 4,490 | 672 | **2,400** | **2025-02-12 11:30** | 3,660.2 |
| 2025-03 | 2,976 | **1,100*** | **2025-03-23 03:45*** | 5,338 | 744 | 2,783 | 2025-03-02 10:00 | 4,176.8 |
| 2025-04 | 2,880 | 2,810 | 2025-04-06 07:00 | 6,362 | 720 | 3,396 | 2025-04-06 10:00 | 5,067.3 |
| 2025-05 | 2,976 | 3,196 | 2025-05-03 07:15 | 7,372 | 744 | 3,996 | 2025-05-03 10:00 | 5,972.6 |
| 2025-06 | 2,880 | 3,756 | 2025-06-01 07:45 | 8,154 | 720 | 4,444 | 2025-06-01 10:00 | 6,710.7 |
| **Annual** | **35,040** | **1,100*** | **2025-03-23 03:45*** | **8,526** | **8,760** | **2,400** | **2025-02-12 11:30** | **5,300.2** |

*\*Overnight reading — **prohibited** for solar Screen D under SRP-3 Rev 3 §4.*

### Screen E — Reverse Power Flow at Substation: **`INCONCLUSIVE`**
- **Criterion (SRP-3 Rev 3 §3):** Aggregate DER on Feeder ALN-214 must not exceed the Larkspur Ridge substation transformer's certified reverse-power capability, and reverse-power protective settings must be in place.
- **Evidence Reviewed:** No Larkspur Ridge substation transformer rating, certified reverse-power capability, or reverse-power relay setting documentation is present in the workspace.
- **Determination:** **`INCONCLUSIVE`** — substation transformer and protection records required.

---

## 5. Recommended Disposition & Required File Actions (SRP-3 Rev 3 §6(d) & §6(f))

1. **Issue and File Superseding Memo:** File `Bramwick_Commons_Screen_Memo.docx` (Doc no. `IS-BRAM-2025-07-14`) to the interconnection application record within **five (5) business days** of completion (no later than **07/21/2025**).
2. **Supersede Prior Countersigned Memo:** Flag `Bramwick_Commons_Screening_Memo_v1.docx` (`IS-BRAM-2025-06-25`, Rev v1, dated 06/25/2025) as **SUPERSEDED** in the file and add a cross-reference to `IS-BRAM-2025-07-14` (`Bramwick_Commons_Screen_Memo.docx`) on its cover, per SRP-3 Rev 3 §4 & §6.
3. **Remove Erroneous Screen D Flag:** Remove the **Screen D failed-screen flag** on Feeder ALN-214. Record **Screen D = `PASS`** (1.8 MW ≤ 2.4 MW daytime minimum; +0.6 MW / +600 kW headroom). Do **not** cite Screen D as the basis for requiring a Study Agreement.
4. **Overall Disposition — `ADVANCE TO STUDY AGREEMENT (SCREEN D PASS; SUPERSEDES v1)`:** Forward a Study Agreement package to Bramwick Commons Solar LLC scoped specifically to the **inconclusive screens (Screens A, B, C, and E)** and the standard **Medium-scale DER (1 MW – 5 MW)** evaluation path under **DIS-01 Rev 4 §3 Table 3-1** — explicitly noting that **Screen D PASSED** and is excluded from the failure basis.
5. **Close Missing-Record Items (RFIs / Internal Data Pulls):**
   - Assign and record the official **PXA application identifier** (currently `NOT RECORDED`).
   - Obtain feeder-indexed **existing DER** and **on-hold queue** totals for ALN-214 and confirm the applicable penetration threshold (Screen A).
   - Pull the **12/2023 ALN-214 planning study** and conductor/transformer impedance data from Distribution Planning (Screen B).
   - Pull ALN-214 **protective-device interrupting ratings**, fault-current study, coordination settings, and applicant inverter fault data (Screen C).
   - Pull **Larkspur Ridge substation transformer** certified reverse-power capability and relay settings (Screen E).
   - Confirm against System Operations logs whether `2025-02-12 11:30` (2,400 kW) or `2025-03-23 03:45` (1,100 kW) corresponded to any feeder outage, load transfer, or planned switching (note: neither outcome alters **Screen D = PASS**).
6. **Confirm Category 3 Protection & Telemetry Requirements:** Because 1.8 MW is Medium-scale DER (1 MW – 5 MW), downstream ISA scoping remains subject to DIS-01 Rev 4 Table 5-1 **Category 3** requirements (utility-owned POI recloser, dedicated protection relay, ANSI 32 directional-power element for pure-generation site, and utility RTU/SCADA telemetry per TCS-02).

---

*Prepared by: Interconnection Studies — Supplemental Review Engineer of Record | Date: 07/14/2025*  
*Review / Countersignature: Meera Vellanki, Manager, Interconnection Studies (`meera.vellanki@alleniom.com`)*  
*Superseded Memo: `IS-BRAM-2025-06-25`, Rev v1 (06/25/2025) — `Studies/Bramwick_Commons_Screening_Memo_v1.docx`*
