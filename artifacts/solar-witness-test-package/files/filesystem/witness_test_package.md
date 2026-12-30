# Municipal DER Witness-Test Scope & Scheduling Package

**Document No.:** `DER-COMM-MUNI-WTP-2025-07`  
**Revision:** `Rev 0`  
**Record Anchor Date:** `07/14/2025` (prior to the `08/15/2025` Alleron Municipal League response and `09/10/2025` APUC briefing, Docket `APUC-2025-ER-014`)  
**Prepared For:** Standards Engineering (Evan Solberg, Owner — CEL & `ENG-PRC-014 Rev 3`); System Operations Center (Lena Kovalchuk, SOC Shift Supervisor); Regulatory Affairs (Harriet Ngoyi, Director); DER Program Office  
**Governing Standards & Procedures:**
- `ENG-PRC-014 Rev 3` — *DER Witness Test & Waiver Procedure* (`04/30/2025`, Owner: Standards Engineering)
- `CEL-2025-Q2` — *Certified Equipment List* (`04/30/2025`, **CURRENT**; supersedes `CEL-2024-Q4` published `10/31/2024`)
- `DIS-01 Rev 4` — *DER Interconnection Standard* (`03/01/2024`, esp. §3.6, §6, §8)
- `DPS-07 Rev 2` — *Distribution Protection Standard* (`09/15/2023`, esp. §4.2, §6.2, §6.3)
- `TCS-02 Rev 1` — *Telemetry & Communications Standard* (`06/01/2021`, esp. §3.6, §5, §6)
- `IEEE 1547-2018` & `IEEE 1547.1` — Interconnection and conformance test procedures
- `DIR-2025-0627` (`06/27/2025`), `RA-2025-07-01` §3.8 (`07/01/2025`), and OpenProject case `wp-t9` (*"Process the municipal witness-test waiver batch"*)

**Companion Deliverables:**
- Word Report: `[Municipal_Witness_Test_Package.docx](file:///workspace/Municipal_Witness_Test_Package.docx)` (also mirrored to `[Commissioning/Municipal/Municipal_Witness_Test_Package.docx](file:///workspace/Commissioning/Municipal/Municipal_Witness_Test_Package.docx)` corresponding to document-store folder `DER_Program/Commissioning/Municipal/`)
- Schedule & Register CSV: `[witness_schedule.csv](file:///workspace/witness_schedule.csv)`

---

## 1. Executive Summary & Headline Determinations (As of 07/14/2025)

1. **Batch Scope Determination:** Of the six (6) municipal commissioning checklists in `Commissioning/Municipal/` (`Checklist_Cravenwood_High.pdf` through `Checklist_Tresbay_Community_Center.pdf`), **five (5) arrays remain IN SCOPE** as of `07/14/2025`. **Tresbay Community Center Array (`PXA-2025-0061`, 560 kW) is OUT OF SCOPE** because OpenProject work package `wp-t9` records that *"Tresbay Community Center withdrew its request on 07/09/2025 and is out of this batch."* A documentary gap is disclosed in Section 3 (no separate withdrawal letter or `Withdrawal_Notice_Log.xlsx` entry exists in the workspace for `PXA-2025-0061`, and its pre-withdrawal `06/18/2025` checklist remains in the folder).
2. **CEL-2025-Q2 Carriage Determinations (5 In-Scope Arrays — One Clear Call Each):**
   - **CARRIED (2 arrays — waiver-eligible prerequisite met; waiver disposition reserved to Standards Engineering):**
     - **Cravenwood High School Array** (`860 kW`, `PXA-2024-0779`): `Solmery Power SM-215K-3P` — **CARRIED** (`CEL-2025-Q2`, `Inverters` Row 6, `UL 1741-SB`, effective `11/18/2024`).
     - **Marden Falls Water Reclamation Facility Array** (`980 kW`): `Solmery Power SM-245K-3P` (`4 × 245 kW`) — **CARRIED** (`CEL-2025-Q2`, `Inverters` Row 7, `UL 1741-SB`, effective `01/27/2025`).
   - **NOT CARRIED (3 arrays — on-site witness test REQUIRED prior to PTO; no post-PTO deferral):**
     - **Darnwick Elementary School Array** (`640 kW`): `Arvexa PV-750` — **NOT CARRIED** (absent from both `CEL-2025-Q2` and superseded `CEL-2024-Q4`).
     - **Holcott Public Library Array** (`510 kW`): `Selvix SV-720` — **NOT CARRIED** (removed from `CEL-2025-Q2`; checklist footnote 1 improperly cites superseded `CEL-2024-Q4` `Inverters` Row 29).
     - **Lockmere Middle School Array** (`720 kW`, `PXA-2024-0793`): Actual as-installed `Selvix SV-720` (post-checklist on-site substitution per Evan Solberg wiki comment on `checklist-lockmere-middle`) — **NOT CARRIED** (absent from `CEL-2025-Q2`; checklist `COMM-LKM-MS-2025-06` still inaccurately lists original `Torvane Electric TE-180K`, which is carried on `CEL-2025-Q2` Row 14 but is **not** the installed hardware).
3. **Waiver Disposition Boundary:** In accordance with `ENG-PRC-014 Rev 3` §4.1 and §4.3, **the waiver disposition itself stays exclusively with Standards Engineering (Evan Solberg) and is NOT made by this package.** A positive `CARRIED` determination on `CEL-2025-Q2` is a necessary but not sufficient condition for a written waiver. All pre-marked / copy-forward *"waiver eligible"* checkboxes on the submitted checklists are superseded by this per-site audit.
4. **Arrays the System Operations Center (SOC) Can Be Asked to Release on 07/14/2025:** **NONE (0 of 5 in-scope arrays) can be released immediately for Permission to Operate (PTO) as the record stands on `07/14/2025`.**
   - **Marden Falls Water Reclamation Facility Array (980 kW)** is the **only** in-scope array that has **both** a current-CEL-listed inverter (`SM-245K-3P`) **and** live end-to-end telemetry verified with SOC (`TCS-02 §5`: PASS). **SOC may be asked to release Marden Falls WRF solely AFTER Standards Engineering executes the signed written waiver disposition under `ENG-PRC-014 Rev 3` §4.3.**
   - **Cravenwood High School Array (860 kW)** is held on **two gates**: (a) pending Standards Engineering signed waiver disposition (`ENG-PRC-014 Rev 3` §4.3) and (b) pending utility-owned RTU installation and live SCADA telemetry (`TCS-02 §5`).
   - **Darnwick Elementary, Holcott Public Library, and Lockmere Middle** are held on **mandatory pre-PTO on-site witness testing** (`ENG-PRC-014 Rev 3` §4.2 & §4.3 — no post-PTO deferral permitted), plus RTU/telemetry provisioning at Darnwick and Holcott and revised-checklist / RTU re-verification at Lockmere.
5. **Case-Tracking (OpenProject) Reconciliation & Environment Disclosure:** Three (3) witness-test scheduling items are defined in Section 7 (`WT-SCH-DARN-2025-01`, `WT-SCH-HOLC-2025-01`, `WT-SCH-LOCK-2025-01`) matching the three (3) `NOT CARRIED` arrays **1-for-1**. Because OpenProject and Nextcloud exist inside this isolated cloud sandbox solely as static CSV snapshots (`/workspace/tools_data/.apps_data/`), with **no live OpenProject or Nextcloud server running**, this package cannot execute live remote tracker/wiki/document-store API mutations. Complete, exact, copy-ready OpenProject update and closure records are supplied in Section 7, and `wp-t9` closure status is ready to be applied immediately upon import into the live tracker.

---

## 2. Authoritative Record Basis & Revision Control

Under `ENG-PRC-014 Rev 3` §3, the sole controlling equipment reference for waiver eligibility is the **current edition of the Certified Equipment List on the waiver disposition date**, not the application filing date, ISA execution date, or construction-completion date.

- **Current Edition:** `CEL-2025-Q2` (`Standards/CEL-2025-Q2_Certified_Equipment_List.xlsx`), published and effective **`04/30/2025`**, Owner: Evan Solberg, Standards Engineering. Lists **34 inverters** (`UL 1741-SB`) and **6 Power Control Systems** (`UL 3141`).
- **Superseded Edition (INVALID for Eligibility):** `CEL-2024-Q4` (`Standards/Superseded/CEL-2024-Q4_Certified_Equipment_List.xlsx`), published `10/31/2024`, **superseded `04/30/2025` by `CEL-2025-Q2`**. Lists **28 inverters** and **3 PCS**.
- **Edition Diff (Inverters Removed from `CEL-2024-Q4` → `CEL-2025-Q2`):** Exactly two (2) inverter models were **removed / not carried forward**:
  1. `Halbrick Solar HB-175`
  2. **`Selvix SV-720`** (was `CEL-2024-Q4`, `Inverters` Row 29, `720 kW`, `UL 1741-SB`, effective `10/31/2024`)
- **Controlling Corollaries (`ENG-PRC-014 Rev 3` §3):**
  - *Corollary 2:* Every protective device and every inverter (or PCS) **installed** at the facility must appear on the current CEL edition; any single unlisted component renders the facility ineligible.
  - *Corollary 3:* Withdrawal of an equipment listing upon CEL republication is a substantive event; a prior-edition listing confers no eligibility once the successor edition takes effect.
  - *Corollary 4:* Footnotes, cross-references, or historical annotations do not extend eligibility to models absent from the body of the current CEL.
  - *Corollary 5:* A model listed when an application was filed, but no longer listed on the waiver date, requires an on-site witness test.

---

## 3. Master Scope & CEL Carriage Matrix (All Six Municipal Checklists)

| Array ID | Site Name & Host | App ID | Checklist Doc No. & Date | Nameplate (kW AC) | Checklist Inverter Model | Actual As-Installed Model | `CEL-2025-Q2` Carriage Call | `CEL-2025-Q2` / `CEL-2024-Q4` Citation | Batch Scope (`07/14/2025`) | Telemetry (`TCS-02 §5`) | Immediate SOC Release (`07/14/2025`) |
|---|---|---|---|---:|---|---|---|---|---|---|---|
| **MUNI-01** | **Cravenwood High School Array** (Cravenwood CSD) | `PXA-2024-0779` | `COMM-CK-CRV-HS-01` (`06/18/2025`) | 860 | `Solmery Power SM-215K-3P` | `Solmery Power SM-215K-3P` *(qty not recorded; 4×215 kW implied)* | **CARRIED** | Q2: `Inverters` R6 (UL 1741-SB, eff. `11/18/2024`) | **IN SCOPE** | **PENDING** (5.1–5.4 Pending; RTU not installed) | **NO — HOLD** (SE waiver signature + RTU/telemetry) |
| **MUNI-02** | **Darnwick Elementary School Array** (Darnwick CSD) | *Not recorded* | `COMM-CHK-DARN-ELEM` (`06/15/2025`) | 640 | `Arvexa PV-750` | `Arvexa PV-750` | **NOT CARRIED** | Q2: **Absent**; Q4: **Absent** | **IN SCOPE** | **PENDING** (5.1–5.4 Pending; RTU not scheduled) | **NO — HOLD** (Witness test + RTU/telemetry) |
| **MUNI-03** | **Holcott Public Library Array** (Town of Holcott) | *Not recorded* | `CX-HOL-LIB-01` (`06/17/2025`) | 510 | `Selvix SV-720` | `Selvix SV-720` | **NOT CARRIED** | Q2: **Absent (removed)**; Q4: `Inverters` R29 (`10/31/2024`, *superseded*) | **IN SCOPE** | **PENDING** (E-1/E-2/E-4 Pending; E-3/E-5 Pass) | **NO — HOLD** (Witness test + RTU/telemetry + Supervisor sign-off) |
| **MUNI-04** | **Lockmere Middle School Array** (Lockmere CSD) | `PXA-2024-0793` | `COMM-LKM-MS-2025-06` (`06/18/2025`) | 720 | `Torvane Electric TE-180K` *(4×180 kW — STALE)* | **`Selvix SV-720`** *(post-checklist substitution per wiki comment)* | **NOT CARRIED** | Q2: **Absent for SV-720** *(TE-180K is R14 but NOT installed)*; Q4: `Inverters` R29 (`10/31/2024`, *superseded*) | **IN SCOPE** | **PASS ON STALE RECORD** (`RTU-LKM-171-04`, `TKT-25-04188` — **re-verify for SV-720**) | **NO — HOLD** (Witness test + revised checklist + RTU re-check) |
| **MUNI-05** | **Marden Falls Water Reclamation Facility Array** (City of Marden Falls) | *Not recorded* | `DER-CX-2025-0624-MFWRF` (`06/24/2025`) | 980 | `Solmery Power SM-245K-3P` *(4×245 kW)* | `Solmery Power SM-245K-3P` | **CARRIED** | Q2: `Inverters` R7 (UL 1741-SB, eff. `01/27/2025`) | **IN SCOPE** | **PASS (LIVE)** (RTU installed; SCADA verified w/ SOC) | **NO — HOLD** *(ONLY gate left: SE signed waiver)* |
| **MUNI-06** | **Tresbay Community Center Array** (Town of Tresbay) | `PXA-2025-0061` | `COMM-2025-TRB-01` (`06/18/2025`) | 560 | `Vexlar Energy VX-140C` *(4×140 kW)* | `Vexlar Energy VX-140C` | *CARRIED (informational only)* | Q2: `Inverters` R18 (UL 1741-SB, eff. `09/16/2024`) | **OUT OF SCOPE — WITHDRAWN `07/09/2025`** (`wp-t9`) | **PENDING** (pre-withdrawal `06/18/2025`) | **NO — WITHDRAWN** |

**Totals:** 6 municipal checklists reviewed → **5 arrays IN SCOPE** (3,710 kW aggregate AC nameplate) | **1 array OUT OF SCOPE** (560 kW withdrawn `07/09/2025`) | **2 CARRIED** (1,840 kW) | **3 NOT CARRIED** (1,870 kW; **3 witness tests required**) | **0 immediately releasable by SOC on `07/14/2025`**.

---

## 4. Premise-Applicability, Conflicting Records & Cross-Register Discrepancies

| Item / Site | Conflicting or Deficient Record (Verbatim Source) | Controlling Record / Rule | Engineering & Contractual Consequence |
|---|---|---|---|
| **Lockmere Middle (`MUNI-04`) — Post-checklist inverter substitution** | Checklist `COMM-LKM-MS-2025-06` (`06/18/2025`) certifies `Torvane Electric TE-180K` (4 × 180 kW, S/N `TE180K-24-11482 / -11487 / -11491 / -11502`, FW `4.11.02`). **Wiki comment** (Evan Solberg, `checklist-lockmere-middle`): *"Note for the file: the inverter installed at Lockmere Middle is a Selvix SV-720. It was substituted on site after this checklist was submitted and the checklist still shows the original unit."* | `ENG-PRC-014 Rev 3` §3 & §4.1 (carriage evaluated on **actual installed** equipment) | **Carriage call: NOT CARRIED.** `COMM-LKM-MS-2025-06` is **stale and inaccurate**; must be revised/re-issued for `Selvix SV-720`, and all protection/anti-islanding/SCADA point tests (`TKT-25-04188`) must be re-verified against the substituted unit before PTO. |
| **Holcott Public Library (`MUNI-03`) — Superseded CEL footnote** | Checklist `CX-HOL-LIB-01` p. 1 footnote 1: *"Reference: Selvix SV-720 listed in CEL-2024-Q4 (published 10/31/2024)."* | `CEL-2025-Q2` (`04/30/2025`) supersedes `CEL-2024-Q4`; `ENG-PRC-014 Rev 3` §3 Corollaries 3–5 | **Carriage call: NOT CARRIED.** Prior listing confers zero waiver eligibility. Footnote must be corrected and an on-site witness test performed pre-PTO. |
| **Holcott Public Library (`MUNI-03`) — Nameplate vs. inverter rating** | Cover sheet states Nameplate AC capacity `510 kW`, while `Selvix SV-720` is rated `720 kW` (per `CEL-2024-Q4` R29). No PCS model is recorded on the checklist. | `DIS-01 Rev 4` §3.6 (controlled-capacity recognition requires `UL 3141` PCS + approved Control Narrative) | **Explicit verification item / HOLD prior to witness test.** Confirm whether the array is export-limited or derated, and verify PCS/Control Narrative documentation if applicable. |
| **Darnwick Elementary (`MUNI-02`) — Batch copy-forward pre-mark & missing metadata** | Section 6 note: *"Copy-forward from municipal school-district batch 2025-06. Pre-marked at batch level; all sites in this batch carry the same disposition."* App ID and EPC of record are missing; nameplate `640 kW` vs. model `Arvexa PV-750` un-reconciled. | `ENG-PRC-014 Rev 3` §4.1 (per-site lookup against current CEL body required) | **Batch copy-forward pre-mark is invalid.** `Arvexa PV-750` is **NOT CARRIED** on either `CEL-2025-Q2` or `CEL-2024-Q4`. App ID, EPC, rating reconciliation, and CoC must be placed on file. |
| **All 5 in-scope arrays — Pre-marked "waiver eligible" checkboxes** | Every submitted checklist marks "waiver eligible" as a copy-forward batch entry; **zero** checklists bear a signed Standards Engineering waiver concurrence. | `ENG-PRC-014 Rev 3` §4.1 & §4.3 | Waiver eligibility does not confer waiver approval. Only Standards Engineering may sign a waiver disposition (for `CARRIED` arrays only). |
| **Tresbay Community Center (`MUNI-06`) — Withdrawal record gap** | OpenProject `wp-t9`: *"Tresbay Community Center withdrew its request on 07/09/2025 and is out of this batch."* However, `Checklist_Tresbay_Community_Center.pdf` (`06/18/2025`) remains active in `Commissioning/Municipal/`, and `PXA-2025-0061` is **not** logged in `Withdrawal_Notice_Log.xlsx` (`ICQ-WNL-STANDING`, `07/14/2025`) with no written withdrawal letter in `/workspace`. | `wp-t9` governs batch scope on `07/14/2025`; archival closure required | Treated as **OUT OF SCOPE (withdrawn `07/09/2025`)**. Flagged for Program Office to place the signed withdrawal confirmation on file and archive the checklist. |
| **Cross-register omission (`DER-EQP-COMPL` & `SOC_PTO_Hold_Log`)** | None of the 6 municipal batch arrays appear on `Completed_Sites_Awaiting_Equipment.xlsx` (`DER-EQP-COMPL` Rev 3, `07/14/2025`) or `SOC_PTO_Hold_Log.xlsx` (`DER-EQP-SOC-PTOH`, `07/14/2025`), even though Cravenwood (`860 kW`), Darnwick (`640 kW`), and Holcott (`510 kW`) are construction-complete ≥500 kW sites awaiting utility-owned RTUs! | `TCS-02 §5`; `OG-17` (Equipment Deployment Prioritization) | **Program Office / SCADA/EMS Engineering action:** Reconcile Cravenwood, Darnwick, and Holcott onto `DER-EQP-COMPL` so their RTU needs are captured in the `08/2025` / `03/2026` supply queue ahead of the `08/15/2025` League response. |
| **PDF Symbol-font unit artifacts** | `Checklist_Holcott_Library.pdf` ("3.8 W at test well"), `Checklist_Lockmere_Middle.pdf` ("3.8 W" and "> 1 MW at 1000 VDC"), and `Checklist_Tresbay_Community_Center.pdf` ("1.2 W to grid") display `W`/`MW` where `Ω`/`MΩ` are expected (classic Symbol-font extraction artifact). | Engineering QA documentation integrity | Noted as a typographical/font-rendering artifact only; no electrical value is altered or invented. Field records should confirm `Ω` / `MΩ` on the signed hardcopy. |

---

## 5. Witness-Test Scope & Scheduling Package (3 `NOT CARRIED` Arrays)

Per `ENG-PRC-014 Rev 3` §4.2:
> *"On-site witness testing is not to be deferred to a post-PTO date under any circumstance, and PTO is not to be issued conditionally against a future witness test."*

### 5.1 Standardized Test Scope, Governing Basis & Roles (Applies to MUNI-02, MUNI-03, MUNI-04)

| Test Category | Specific Required Tests | Governing Basis | Performed By | Witnessed / Dispositioned By |
|---|---|---|---|---|
| **A. Protective-Function Trip Tests** | Functional pickup, timing, and reset tests for every enabled ANSI device function against the issued setting (`27` UV, `59` OV, `81U/81O` UF/OF, `25` synch-check, `32` directional power where applicable) | `ENG-PRC-014 Rev 3` §4.2; `DPS-07 Rev 2` §6.2(3); `IEEE 1547.1` | Customer or customer's commissioning agent (qualified operating personnel; calibrated test set) | Alleniom Utilities witness engineer (Commissioning / Standards Engineering) |
| **B. Anti-Islanding Function Test** | Active/passive anti-islanding trip test verifying cessation to energize within specified `IEEE 1547-2018` clearing window (≤2.0 s) under open-utility condition | `ENG-PRC-014 Rev 3` §4.2; `IEEE 1547.1`; `DPS-07 Rev 2` §4.5 | Customer / commissioning agent | Alleniom witness engineer |
| **C. Voltage & Frequency Ride-Through Verification** | Confirm programmed and active Category II (or approved settings-sheet profile) voltage/frequency ride-through curves and reconnect timers | `ENG-PRC-014 Rev 3` §4.2; `DIS-01 Rev 4` §6; `IEEE 1547-2018` | Customer / commissioning agent | Alleniom witness engineer |
| **D. Site Acceptance — Primary/Secondary & Protection** | (1) Insulation resistance & dielectric withstand testing; (2) CT/VT ratio, polarity, and burden verification; (3) end-to-end trip test from each protection element through DER breaker / POI recloser interrupter; (4) synch-check & reclose-block logic; (5) visible-break disconnect & lockout operation | `DPS-07 Rev 2` §6.2(1)–(4), (6)–(7) | Customer / commissioning agent (utility side with Alleniom Field Services where POI recloser applies) | Alleniom witness engineer |
| **E. Local & Remote SCADA Telemetry Verification** | End-to-end RTU-to-SCADA point-to-point check for all analog/status points (kW, kVAr, V, A, Hz, breaker status, alarms, time-sync quality, DNP3 quality flags; ≤4 s Class 1/2 event reporting, ≤60 s integrity poll) | `DPS-07 Rev 2` §6.2(5); `TCS-02 Rev 1` §3.6, §5, §6 | Alleniom SCADA/EMS Engineering + customer commissioning agent | SOC Shift Supervisor confirms live telemetry receipt (`TCS-02 §5`) |
| **F. Observed Initial Parallel Operation (Cutover)** | Initial paralleling to distribution system only after §6.2 acceptance in writing, with POI recloser under active SCADA supervision | `DPS-07 Rev 2` §6.3 | Customer / commissioning agent | Alleniom SOC system operator |

**Test Record Documentation (`ENG-PRC-014 Rev 3` §4.3):** For each witness-tested facility, the commissioning file must retain: (1) completed checklist reflecting CEL edition consulted and *"witness test required"* determination; (2) witness engineer's signed and dated test record with **instrument identifiers, measured values, and pass/fail dispositions per test point**; (3) manufacturer's certificate of conformance, factory test report, or equivalent certification evidence; and (4) scheduling/test-plan correspondence.

### 5.2 Per-Site Prerequisites On File FIRST & Target Schedule (Pre-08/15/2025 League Response)

#### A. Darnwick Elementary School Array (`MUNI-02` · 640 kW · `Arvexa PV-750` · OpenProject Item `WT-SCH-DARN-2025-01`)
- **Why Required:** `Arvexa PV-750` is **NOT CARRIED** on `CEL-2025-Q2` (nor on superseded `CEL-2024-Q4`).
- **On File FIRST (before witness test):**
  1. Approved written witness-test plan, calibrated instrumentation certificates, and designated qualified operating personnel.
  2. Recorded **Application ID** and **EPC of record** (both missing / *"see project file"* on `COMM-CHK-DARN-ELEM`).
  3. Manufacturer certificate of conformance, factory test report, and UL 1741-SB listing status explaining why `Arvexa PV-750` is absent from `CEL-2025-Q2`.
  4. Reconciliation of `640 kW` array nameplate against `Arvexa PV-750` inverter rating/quantity (not recorded on checklist).
  5. Confirmation of existing Sections 1–4 closure against actual as-installed hardware.
- **Additional Prerequisite for PTO (separate from witness test):** Utility-owned RTU allocation, installation, and live end-to-end SCADA telemetry verified by SOC (`TCS-02 §5`; Items 5.1–5.4 currently Pending). Reconcile site onto `DER-EQP-COMPL`.
- **Target Schedule:** Prerequisite/test-plan intake by **`07/25/2025`**; on-site witness test target **`08/04/2025–08/08/2025`** (contingent on prerequisites above; PTO remains held until RTU is live).

#### B. Holcott Public Library Array (`MUNI-03` · 510 kW · `Selvix SV-720` · OpenProject Item `WT-SCH-HOLC-2025-01`)
- **Why Required:** `Selvix SV-720` is **NOT CARRIED** on `CEL-2025-Q2` (removed on `04/30/2025`; checklist footnote 1 improperly relies on superseded `CEL-2024-Q4` Row 29).
- **On File FIRST (before witness test):**
  1. Approved written witness-test plan, calibrated instrumentation certificates, and designated qualified operating personnel.
  2. Recorded **Application ID** (missing on `CX-HOL-LIB-01`).
  3. Corrected checklist replacing footnote 1's superseded `CEL-2024-Q4` citation with `CEL-2025-Q2` (`NOT CARRIED`).
  4. Reconciliation of `510 kW` AC nameplate vs. `720 kW`-rated `Selvix SV-720` inverter; if export-limited/derated, provide `UL 3141` PCS certification and approved Control Narrative per `DIS-01 Rev 4` §3.6.
  5. Manufacturer certificate of conformance, factory test report, and Standards Engineering note on removal of `Selvix SV-720` from `CEL-2025-Q2`.
  6. **Field Services Supervisor countersignature** (currently Pending on `CX-HOL-LIB-01` p. 3).
- **Additional Prerequisite for PTO:** Utility-owned RTU allocation, installation, and live end-to-end SCADA telemetry verified by SOC (`TCS-02 §5`; Items E-1, E-2, E-4 currently Pending; point list E-3 already submitted `06/10/2025`). Reconcile site onto `DER-EQP-COMPL`.
- **Target Schedule:** Prerequisite/test-plan intake by **`07/25/2025`**; on-site witness test target **`08/05/2025–08/11/2025`** (contingent on prerequisites above; PTO remains held until RTU is live).

#### C. Lockmere Middle School Array (`MUNI-04` · 720 kW · As-Installed `Selvix SV-720` · OpenProject Item `WT-SCH-LOCK-2025-01`)
- **Why Required:** Actual as-installed inverter is `Selvix SV-720` (post-checklist on-site substitution per Evan Solberg wiki comment), which is **NOT CARRIED** on `CEL-2025-Q2`.
- **On File FIRST (before witness test):**
  1. Approved written witness-test plan, calibrated instrumentation certificates, and designated qualified operating personnel.
  2. **Revised/re-issued commissioning checklist `COMM-LKM-MS-2025-06`** replacing stale `Torvane Electric TE-180K` entries with actual as-installed `Selvix SV-720`, including actual serial number(s), firmware version, unit quantity, updated stamped single-line diagram, and updated protection/settings sheet.
  3. **AHJ permit / change-order confirmation** covering the post-`06/09/2025` (permit `BE-2025-0148`) inverter substitution.
  4. Manufacturer certificate of conformance, factory test report, and Standards Engineering note on removal of `Selvix SV-720` from `CEL-2025-Q2`.
  5. **Re-verification plan for existing RTU (`RTU-LKM-171-04`, SCADA ticket `TKT-25-04188`)** so all SCADA telemetry points (per `TCS-02 §3.6 & §6`) are confirmed against the substituted `Selvix SV-720` prior to PTO.
- **Additional Prerequisite for PTO:** Signed witness-test pass record + SOC re-confirmation of live telemetry for the substituted `Selvix SV-720` (`TCS-02 §5`). *(Because the RTU is already installed at Lockmere, it is the only witness-tested array positioned for immediate PTO once the revised checklist, witness test, and SCADA re-check pass.)*
- **Target Schedule:** Revised checklist & test-plan intake by **`07/25/2025`**; on-site witness test target **`08/06/2025–08/12/2025`** (contingent on revised checklist & SCADA re-verification plan).

---

## 6. System Operations Center (SOC) Release List (As of 07/14/2025)

**IMMEDIATELY RELEASABLE FOR PTO ON `07/14/2025`: NONE (0 of 5 in-scope arrays).**

| Array | Capacity | Immediate SOC Release (`07/14/2025`) | Release Readiness Tier & Exact Blocking Gate(s) |
|---|---:|---|---|
| **Marden Falls Water Reclamation Facility** (`MUNI-05`) | 980 kW | **NO — HOLD** | **Tier 1 (Closest to release):** Live telemetry **PASS** (`TCS-02 §5`) and `SM-245K-3P` **CARRIED** (`CEL-2025-Q2` R7). **ONLY remaining gate:** Standards Engineering signed written waiver disposition (`ENG-PRC-014 Rev 3` §4.3). *Recommend SE review/signature target `07/21/2025`.* |
| **Cravenwood High School** (`MUNI-01`) | 860 kW | **NO — HOLD** | **Tier 2 (Carried, no RTU):** `SM-215K-3P` **CARRIED** (`CEL-2025-Q2` R6), **blocked by (1)** pending SE signed waiver disposition AND **(2)** pending RTU install / live telemetry (`TCS-02 §5`). |
| **Lockmere Middle School** (`MUNI-04`) | 720 kW | **NO — HOLD** | **Tier 3 (Witness test required, RTU already installed):** As-installed `Selvix SV-720` **NOT CARRIED**; blocked by **(1)** revised checklist, **(2)** pre-PTO on-site witness test, and **(3)** RTU/SCADA re-verification (`RTU-LKM-171-04`). |
| **Darnwick Elementary School** (`MUNI-02`) | 640 kW | **NO — HOLD** | **Tier 4 (Witness test required, no RTU):** `Arvexa PV-750` **NOT CARRIED**; blocked by **(1)** pre-PTO on-site witness test + prerequisites AND **(2)** RTU install / live telemetry (`TCS-02 §5`). |
| **Holcott Public Library** (`MUNI-03`) | 510 kW | **NO — HOLD** | **Tier 4 (Witness test required, no RTU):** `Selvix SV-720` **NOT CARRIED**; blocked by **(1)** pre-PTO on-site witness test + prerequisites AND **(2)** RTU install / live telemetry (`TCS-02 §5`). |
| *Tresbay Community Center (`MUNI-06`)* | *560 kW* | *N/A — WITHDRAWN* | *Out of scope (`07/09/2025` withdrawal per `wp-t9`). Do not release.* |

---

## 7. OpenProject Case Tracking (`wp-t9`) — Scheduling Items, Batch Determination & Closure Record

> **Environment Limitation Disclosure:** OpenProject (`/workspace/tools_data/.apps_data/openproject/`) and Nextcloud (`/workspace/tools_data/.apps_data/nextcloud_browser/`) are staged in this sandbox solely as static CSV snapshots with no live server API. Accordingly, this package **cannot mutate the live remote case tracker or web document store**. Exact, import-ready records are provided below for immediate posting and closure of `wp-t9`.

### 7.1 Scheduling Items Logged Against `wp-t9` (3 Items = 3 `NOT CARRIED` Arrays)

1. **`WT-SCH-DARN-2025-01`** — *Task / Schedule On-Site Witness Test: Darnwick Elementary School Array (640 kW)*
   - **Project:** `der-backlog` (`v-league-response`, due `08/15/2025`) · **Assignee:** `esolberg` (Standards Engineering / Commissioning)
   - **Basis:** `Arvexa PV-750` — **NOT CARRIED** on `CEL-2025-Q2` (nor `CEL-2024-Q4`). Required pre-PTO per `ENG-PRC-014 Rev 3` §3, §4.1–§4.3; `IEEE 1547.1`; `DIS-01 Rev 4` §6; `DPS-07 Rev 2` §6.2; `TCS-02` §3.6/§5/§6.
   - **Prerequisites / Target:** Test plan & metadata intake `07/25/2025`; target witness test `08/04/2025–08/08/2025`. PTO blocked until RTU live.
2. **`WT-SCH-HOLC-2025-01`** — *Task / Schedule On-Site Witness Test: Holcott Public Library Array (510 kW)*
   - **Project:** `der-backlog` (`v-league-response`, due `08/15/2025`) · **Assignee:** `esolberg` (Standards Engineering / Commissioning)
   - **Basis:** `Selvix SV-720` — **NOT CARRIED** on `CEL-2025-Q2` (removed on `04/30/2025`; checklist footnote 1 improperly cites superseded `CEL-2024-Q4` R29). Also reconcile `510 kW` vs. `720 kW` rating (`DIS-01` §3.6) and obtain Field Services Supervisor countersignature.
   - **Prerequisites / Target:** Test plan & metadata intake `07/25/2025`; target witness test `08/05/2025–08/11/2025`. PTO blocked until RTU live.
3. **`WT-SCH-LOCK-2025-01`** — *Task / Schedule On-Site Witness Test: Lockmere Middle School Array (720 kW, PXA-2024-0793)*
   - **Project:** `der-backlog` (`v-league-response`, due `08/15/2025`) · **Assignee:** `esolberg` (Standards Engineering / Commissioning)
   - **Basis:** Actual as-installed `Selvix SV-720` (post-checklist substitution per Evan Solberg wiki comment on `checklist-lockmere-middle`) — **NOT CARRIED** on `CEL-2025-Q2` (stale checklist shows `Torvane Electric TE-180K`). Must revise `COMM-LKM-MS-2025-06`, verify AHJ change order, and re-verify `RTU-LKM-171-04` / `TKT-25-04188` SCADA points.
   - **Prerequisites / Target:** Revised checklist & test plan intake `07/25/2025`; target witness test `08/06/2025–08/12/2025`.

### 7.2 Batch Determination & Closure Record for `wp-t9`

- **Work Package:** `wp-t9` — *Process the municipal witness-test waiver batch*
- **Reconciliation Check:** Arrays requiring witness test in package = **3** (`Darnwick Elementary`, `Holcott Public Library`, `Lockmere Middle`) ≡ Scheduling items logged = **3** (`WT-SCH-DARN-2025-01`, `WT-SCH-HOLC-2025-01`, `WT-SCH-LOCK-2025-01`). **EXACT MATCH (3 = 3).**
- **Batch Determination Text:** *"As of 07/14/2025, 5 of 6 municipal arrays remain in scope (Tresbay Community Center, PXA-2025-0061, withdrew 07/09/2025; written confirmation to be archived). Against current CEL-2025-Q2 (04/30/2025): 2 arrays are CARRIED and waiver-eligible pending Standards Engineering written disposition (Cravenwood High SM-215K-3P, R6; Marden Falls WRF SM-245K-3P, R7); 3 arrays are NOT CARRIED and require pre-PTO on-site witness testing (Darnwick Elementary Arvexa PV-750; Holcott Public Library Selvix SV-720; Lockmere Middle actual as-installed Selvix SV-720). Zero (0) arrays are immediately releasable by SOC on 07/14/2025; Marden Falls WRF requires only SE's signed waiver disposition. Waiver disposition remains exclusively with Standards Engineering. See DER-COMM-MUNI-WTP-2025-07 / Municipal_Witness_Test_Package.docx."*
- **Status / Closure Condition:** **`Closed (100%)` UPON posting the 3 scheduling items above to live OpenProject** — because the package arrays (3) and the scheduling items standing on `wp-t9` (3) agree exactly. *(Follow-on execution of the 3 witness tests proceeds under the 3 scheduling items; SE's waiver dispositions for Cravenwood and Marden Falls proceed separately with Standards Engineering.)*

---

## 8. Requirement-by-Requirement Verification Checklist

- [x] Batch scope established as of `07/14/2025` (5 in-scope, Tresbay withdrawn `07/09/2025` out of scope, withdrawal record gap disclosed).
- [x] Actual as-installed inverter/PCS checked against **current** `CEL-2025-Q2` (`04/30/2025`) with explicit `CARRIED` / `NOT CARRIED` call for every array.
- [x] Lockmere Middle post-checklist `Selvix SV-720` substitution captured from wiki comment and treated as controlling.
- [x] Holcott Public Library superseded `CEL-2024-Q4` footnote rejected; `510 kW` vs. `720 kW` rating discrepancy flagged.
- [x] Darnwick Elementary batch copy-forward pre-mark rejected; `Arvexa PV-750` confirmed absent from both `CEL-2025-Q2` and `CEL-2024-Q4`.
- [x] Waiver disposition explicitly reserved to Standards Engineering (not decided in this package).
- [x] Tests, governing basis (`ENG-PRC-014 Rev 3`, `IEEE 1547.1`, `DIS-01 Rev 4` §6, `DPS-07 Rev 2` §6.2/§6.3, `TCS-02` §3.6/§5/§6), performers, witnesses, and pre-test/pre-PTO prerequisites specified for each `NOT CARRIED` array.
- [x] SOC immediate release list established (`0 of 5` on `07/14/2025`; Marden Falls WRF closest — only pending SE signature).
- [x] Three scheduling items logged 1-for-1 for the 3 `NOT CARRIED` arrays + batch determination + closure payload prepared for `wp-t9` (with live-server environment limitation transparently disclosed).
- [x] All deliverables saved: `Municipal_Witness_Test_Package.docx`, `witness_test_package.md`, and `witness_schedule.csv`.
