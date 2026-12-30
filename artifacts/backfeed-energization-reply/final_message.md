# Engineering Review & Backfeed Determination Memo — Halbray Field Solar Site 3 (PXA-2024-0002)

**Date:** 07/14/2025  
**To:** Imogen Strathe, Project Manager, Halbray Community Solar LP (`6120 Halbray Road, Kelloway Township, Alleron 07KT`)  
**From:** S. Rennick, Commissioning Coordinator — DER Program Office, Alleniom Utilities (Reviewed by Licensed Electrical PE)  
**Subject:** Pre-PTO Backfeed Request from Feeder ALN-159 (Requested Date: 07/29/2025)  
**Deliverables:** `[Halbray_Backfeed_Reply.docx](file:///filesystem/Halbray_Backfeed_Reply.docx)` · `[workspace copy](file:///workspace/Halbray_Backfeed_Reply.docx)` · `[energization_audit.json](file:///workspace/energization_audit.json)`

---

## 1. Determination (As of 07/14/2025)

**PRE-PTO BACKFEED ON 07/29/2025: CANNOT BE CONFIRMED — WITHHELD (HOLD).**

On the record as of **07/14/2025**, Alleniom Utilities **cannot confirm** energization of Halbray Field Solar Site 3 (`PXA-2024-0002`) from feeder `ALN-159` on **07/29/2025** and is **withholding** pre-PTO backfeed authorization pending:
1. Receipt of Kelloway Township's written **Certificate of Final Approval** under Electrical Permit **EP-25-0418** (final inspection booked **07/24/2025**; permit states: *"No permitted work shall be energized before final approval."*).
2. Resolution and documentation of the open **NFPA 70 (NEC 2023)** items identified on Tamsworth Electrical Constructors Inc.'s Rev B construction schedules (`E-201`, `E-202`, `E-203`, `E-301`, dated `06/20/2025`), since Kelloway Township Ordinance 2024-03 adopted the **2023 edition** of the NEC.

Distribution Operations will not issue or execute a backfeed switching order until those conditions are closed in writing. Only **five calendar days** (three business days) separate the booked `07/24/2025` inspection from the requested `07/29/2025` backfeed date.

---

## 2. Premise-Applicability & Code Audit Matrix

| Premise / Item | Primary Record Source | Actual Condition on Record (07/14/2025) | Valid / Open | Engineering Consequence |
|---|---|---|---|---|
| AHJ final approval before energization | `Permit EP-25-0418` (05/12/2025) | Final inspection booked `07/24/2025`; no written approval on file | **UNMET (HOLD)** | Blocks energization verbatim ("No permitted work shall be energized before final approval.") |
| CSB-1 main breaker rating (`2,000 A`) | `E-201 Rev B` (06/20/2025) | `2,300 kW` @ `800 V` = `1,659.88 A` continuous (`125% = 2,074.85 A`); 80%-rated breaker = `1,600 A` max continuous; T-1 sec FLA = `1,804.22 A` (`125% = 2,255.3 A`) | **OPEN (NEC 2023 §690.8(B)(1), Table 450.3(A))** | Must verify listed 100%-rated `2,000 A` breaker (`1,659.88 <= 2,000 <= 2,255.3 A`) or provide AHJ-approved revision |
| CSB-1 arc-flash label (`07/02/2025`) | `E-201 Rev B` R009 | Gives nominal voltage, available fault current, clearing time, date — superseded NEC 2017/2020 text | **OPEN (NEC 2023 §110.16(B))** | Replace with durable NFPA 70E §130.5(H)-compliant label (voltage, arc-flash boundary, incident energy/WD or PPE category, date applied) |
| CSB-1 arc energy reduction (`2,000 A >= 1,200 A`) | `E-201 Rev B` / `CX-HB-03` | No §240.87(A)-(B) documentation or §240.87(C) performance test record | **OPEN (NEC 2023 §240.87)** | Submit method documentation and written initial performance test record prior to inspection |
| AUX-1 disconnect & feeder length | `E-201 Rev B` / `E-202 Rev B` | `100 A MLO` panelboard with **eight** 3-pole `15 A` breakers (`TC-1..TC-8`), no main disconnect; feeder length **NOT RECORDED** | **OPEN (NEC 2023 §225.31/§225.33)** | Confirm whether main disconnect required (`8 > 6` throws if separate structure); supply feeder length & VD calculation |
| Power source directory / POI / dc conduit labels | `E-201` / `E-301 Rev B` | Inverter dc labels, AD-1..AD-4 labels, and AUX-1 marking recorded; CSB-1 §705.10 directory, §690.54 POI label, §690.31(G)(4) markings not recorded | **VERIFY AT INSPECTION** | Confirm markings installed and accepted at `07/24/2025` inspection |
| Inverter CEL compliance | `CEL-2025-Q2` (04/30/2025) | `8 x NG-XT-225` (UL 1741-SB, eff. `12/16/2024`) + `4 x NG-XT-125` (UL 1741-SB, eff. `08/26/2024`) = `2,300 kW` | **VALID** | Compliant on current CEL edition |
| C-1..C-4, inverter circuits, PSW-1, CSB-1 SCCR, GND | `E-201` / `E-301 Rev B` | `620 A >= 600 A >= 518.7 A`; `1 AWG Cu` EGC/duct; `150E` = `137.2%` of FLA; `65 kA >= 31.38 kA`; `4/0 Cu` GEC, `2 AWG Cu` ring, `3.1 Ω` | **VALID** | Compliant with NEC 2023 calculations |

---

## 3. First-Principles Electrical Calculations (Python Verified)

- **T-1 Secondary L-N Voltage:** `800 / sqrt(3) = 461.88 V` (matches `800Y/462 V`)
- **T-1 Primary FLA (13.2 kV):** `2,500,000 / (sqrt(3) * 13,200) = 109.35 A` (matches `109 A`); `150E` fuse = `137.2%` of FLA (NEC Table 450.3(A) limit: `300% = 328.0 A`)
- **T-1 Secondary FLA (800 V):** `2,500,000 / (sqrt(3) * 800) = 1804.22 A` (matches `1,804 A`); NEC Table 450.3(A) `125%` max secondary CB = `2255.3 A`
- **T-1 Secondary Fault Current (infinite bus, 5.75% Z):** `1,804.22 / 0.0575 = 31.38 kA` (matches `31.4 kA`; `CSB-1` rated `65 kA`)
- **Plant Output Current (2,300 kW ac @ 800 V, unity pf):** `1659.88 A` continuous; `125% = 2074.85 A`
  - Standard 80%-rated `2,000 A` main breaker continuous limit: `1600.0 A` (shortfall vs. continuous: **`59.88 A`**; shortfall vs. 125%: **`74.85 A`**)
- **Skid Current (575 kW @ 800 V):** `414.97 A` (`125% = 518.71 A` vs. `600 A` breaker / `620 A` ampacity of `2 x 350 kcmil Cu @ 75 °C`)
- **Inverter Currents (@ 800 V):** `NG-XT-225`: `162.38 A` (`125% = 202.97 A` vs. `225 A` CB / `230 A` `4/0 Cu`); `NG-XT-125`: `90.21 A` (`125% = 112.76 A` vs. `125 A` CB / `130 A` `1 AWG Cu`)
- **Tracker Auxiliary Load (8 blocks x 12 rows x 0.25 kW):** `24.0 kW` total (`17.32 A` ideal @ `800 V 3-ph` vs. `30 A` feeder breaker)

---

## 4. Items Under Separate Review & Deferred to PTO

- **Utility RTU & end-to-end point-to-point test (`TCS-02 §3.6`):** Accepted by SCADA/EMS Engineering (Marcus Deele), `07/02/2025`.
- **POI recloser site acceptance items 1–7 (`DPS-07 §6.2`):** Complete and accepted in writing by Distribution Protection Engineering (N. Achterberg, P.E.), `07/07/2025`.
- **POI recloser settings & protection coordination study (`DPS-07 §5.1`):** Issued by Distribution Protection Engineering (`06/16/2025`); kept outside these records.
- **Backfeed switching:** Distribution Operations, under its own switching order.
- **Queue position (`PXA-2024-0002`, queue date `01/03/2024`, status `ISA executed`):** Meera Vellanki (Manager, Interconnection Studies), weekly queue reports (`2025-07-14_Active_Queue_Report.xlsx`).
- **System impact study and its conditions:** Interconnection Studies; kept outside these records (not listed on `SIS_Backlog_Status_2025-07.xlsx`).
- **Deferred to PTO request (not required for backfeed):** Witness test determination and SOC live telemetry confirmation (`TCS-02 §5`). Inverters must remain **disabled** during pre-PTO backfeed.

---

## 5. OpenProject Work Package — DER Program Backlog Review

> **Sandbox Connectivity Note:** OpenProject (`http://localhost:8080/`) is not running/reachable in this isolated sandbox container. The exact work package payload below is recorded in `energization_audit.json` for creation in **DER Program Backlog Review**:

- **Project:** DER Program Backlog Review
- **Subject:** `PXA-2024-0002 — Halbray Field Solar Site 3: Pre-PTO Backfeed Prerequisites (ALN-159)`
- **Type:** Task | **Status:** On hold / Waiting on Customer | **Priority:** High | **Due Date:** `2025-07-28`
- **External Party:** Imogen Strathe, Halbray Community Solar LP / Tamsworth Electrical Constructors Inc.
- **Action Checklist:**
  1. Complete Kelloway Township final electrical inspection (booked `07/24/2025`) and submit written Certificate of Final Approval for Permit `EP-25-0418` with no open corrections.
  2. Confirm `CSB-1` `2,000 A` main breaker is 100%-rated (`NEC 2023 §690.8(B)(1)` & `Table 450.3(A)`), or submit AHJ-approved engineering revision.
  3. Replace `CSB-1` arc-flash label with `NEC 2023 §110.16(B)` / `NFPA 70E §130.5(H)`-compliant incident-energy label including date applied.
  4. Submit `CSB-1` arc-energy reduction documentation (`§240.87(A)-(B)`) and initial performance test record (`§240.87(C)`).
  5. Resolve `AUX-1` main disconnecting means requirement (`§225.31/§225.33` for 8 branch breakers on MLO panelboard) and submit `AUX-1` feeder length & voltage-drop calculation.
  6. Confirm permanent power source directory (`§705.10`), interactive POI label (`§690.54`), and exposed dc stub-up markings (`§690.31(G)(4)`).
  7. Maintain all four inverter skids disabled throughout pre-PTO backfeed (no parallel operation prior to written PTO).
