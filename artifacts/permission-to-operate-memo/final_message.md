# ENGINEERING MEMORANDUM — PERMISSION TO OPERATE REVIEW

**ALLENIOM UTILITIES — DER PROGRAM OFFICE**  
4200 Veldmere Boulevard, Halston, Alleron 01HA · (612) 555-0100 · der.program@alleniom.com

| Field | Entry |
|---|---|
| **TO:** | Lena Kovalchuk, Shift Supervisor, System Operations Center (`lena.kovalchuk@alleniom.com`) |
| **FROM:** | Reviewing Engineer, P.E., DER Program Office, Alleniom Utilities |
| **CC:** | Dana Whitcomb (VP, Distribution Operations); Harriet Ngoyi (Director, Regulatory Affairs); Marcus Deele (SCADA/EMS Engineering); Evan Solberg (Standards Engineering); S. Rennick (Commissioning) |
| **RECORD DATE:** | 07/14/2025 (review based solely on the interconnection record as it stands on 07/14/2025) |
| **SUBJECT:** | Permission to Operate Determination — Corwyn Office Complex PV (`PXA-2023-0629`), Feeder `ALN-072`, Requested PTO Date `08/04/2025` |
| **REFERENCE:** | `ISA-Corwyn-Office-Complex` (09/12/2024); `CX-CW-01` Rev 2 (07/14/2025); `WT-0629-01` Rev 0 (07/08/2025); `WEP-25-0317` Final Approval (07/02/2025); `E-101/E-201/E-301/E-401` Rev C (06/24/2025); `TCS-02` Rev 1; `DIS-01` Rev 4; `DPS-07` Rev 2; `ENG-PRC-014` Rev 3; `CEL-2025-Q2`; `OL1500R-DS` Rev 4 |

---

> ### DETERMINATION
> **HOLD / WITHHOLD — Permission to Operate CANNOT issue on 08/04/2025 on the record as it stands at 07/14/2025.**

---

## 1. Executive Answer and Basis

On the record as it stands at **07/14/2025**, **Permission to Operate (PTO) CANNOT issue on 08/04/2025** for Corwyn Office Complex PV (`PXA-2023-0629`, 700 kW ac, Feeder `ALN-072`, 13.2 kV). The System Operations Center (SOC) must **HOLD / WITHHOLD** Permission to Operate until the blocking prerequisites below are resolved, documented, and closed on the record.

1. **Blocker 1 — RTU Station-Service Topology & Circular Dependency (FATAL):** The utility RTU's dedicated 20 A station-service circuit (`PP-1`, Circuit 1) is fed from auxiliary transformer `TX-1`, which is fed from a 40 A two-pole breaker in PV switchboard `SWBD-PV` on the 480 V secondary of step-up transformer `T-1` — on the **DER side of the utility POI recloser**. Under `ISA §6.1`, the POI recloser must remain **OPEN** at all times before PTO (except solely for the witness test). It was opened at **15:35 on 07/08/2025** (`WT-0629-01`), de-energizing `SWBD-PV`, `TX-1`, `PP-1`, and the RTU station-service feed. Even accepting the unverified `5.5 h` UPS runtime claim at face value, the UPS depleted around `~21:05 on 07/08/2025`; **128.4 hours (5.35 days)** have elapsed to `07/14/2025 00:00`, and **632.4 hours (26.35 days)** will have elapsed to `08/04/2025 00:00`. Consequently, Lena Kovalchuk's `07/08/2025` SOC live-telemetry confirmation on `CX-CW-01` Rev 2 is **stale** and cannot satisfy `TCS-02 §5`'s requirement for live telemetry **at the moment PTO is issued**.
2. **Blocker 2 — Unsubstantiated RTU UPS Runtime & Missing Record (HIGH):** `E-101 Rev C` (`PP-1` row) asserts that the 1.5 kVA online UPS in the RTU enclosure provides **"5.5 h at the RTU load,"** but the Corwyn file does **NOT** record the UPS manufacturer/model, battery capacity (Wh), RTU model, continuous RTU/modem draw (W), or enclosure heater load (W). Independent check against the workspace's 1.5 kVA online UPS datasheet (`Corvane OL-1500R`, `OL1500R-DS Rev 4`: 376 Wh usable, 88% efficiency, 40 W standing loss, 20% derating for end-of-life/<10 °C) proves `5.5 h` new at 25 °C holds **only** if continuous output load is **≤ 24.96 W**. Citing Prairie Corridor `PC-RTU-01` (`SCADA-PC-RTU-DWG-01`) **solely as an external benchmark (NOT Corwyn's record)**, a typical 38 W RTU + 12 W modem (50 W) yields only **3.88 h new / 3.11 h derated** — failing `TCS-02 §3.4`'s **4.0-hour minimum** even without a 60 W heater (110 W → **2.28 h new / 1.82 h derated**).
3. **Observations / Administrative Record Closures:** `CX-CW-01` Rev 2 flagged `SWBD-PV` breakers as requiring a witness test, yet `WT-0629-01` Rev 0 tested only the five `Vexlar VX-140C` inverters and facility anti-islanding/enter-service (using `VX-Service 3.8` software threshold shifts). Note also `CEL-2025-Q3` is planned for `07/31/2025` (before `08/04/2025`).

## 2. Scope and Matters Expressly Excluded (Under Separate Review)

Per task instructions, the following four matters are under separate review and are **NOT** decided in this memo:

| # | Excluded Matter | Responsible Group / Record Holder |
|---|---|---|
| 1 | Installation, configuration, and commissioning tests of the Company's RTU and POI recloser at the site | SCADA/EMS Engineering (Marcus Deele) and Distribution Protection Engineering (N. Achterberg, P.E.) |
| 2 | POI recloser settings and the protection coordination study behind them | Distribution Protection Engineering (N. Achterberg, P.E.), kept outside these records |
| 3 | The site's queue position | Meera Vellanki, Manager, Interconnection Studies (weekly queue reports) |
| 4 | The system impact study and its conditions | Ivo Grantham, Manager, DER Planning Group, kept outside these records |

**Nothing else is under separate review.**

## 3. Premise-Applicability & Power-Chain Audit Matrix

| Premise / Criterion | Primary Record Source | Actual Condition (07/14/2025) | Status | Consequence |
|---|---|---|---|---|
| POI recloser closed / AC source live | `ISA §6.1`; `WT-0629-01` p.1 | Opened `15:35 on 07/08/2025`; must remain open until PTO | **INVALID (OPEN)** | `T-1`, `PSW-1`, `SWBD-PV`, `TX-1`, `PP-1`, `INV-C1..C5` de-energized |
| RTU AC service independent of POI recloser | `E-101 Rev C`; `TCS-02 §3.4`; `ISA §5.2` | `PP-1 Ckt 1` fed from `TX-1` ← `SWBD-PV` (DER side) | **INVALID** | Structural pre-PTO catch-22 & post-PTO outage loss |
| RTU UPS ≥ 4 h ride-through | `E-101 Rev C`; `TCS-02 §3.4`; `OL1500R-DS` | UPS model & enclosure loads **NOT RECORDED** | **UNVERIFIED / HOLD** | Cannot certify `TCS-02 §3.4` compliance |
| Live telemetry at SOC at PTO issuance | `CX-CW-01 Rev 2`; `TCS-02 §5`; `ISA §6.2` | Confirmed `07/08/2025`; 128.4 h elapsed (632.4 h to 08/04) | **STALE / FAIL** | Prior confirmation cannot carry forward; PTO withheld |
| Inverter RS-485 (`COM-RTU`) live pre-PTO | `E-401 Rev C`; `E-101 Rev C` | Inverters self-powered from 480 V AC terminals | **DE-ENERGIZED** | Per-inverter points unavailable while POI recloser open |
| AHJ final approval covers modified scope | `WEP-25-0317` (07/02/2025) | Covers as-built `PP-1` feed only | **NEEDS UPDATE** | Re-feed requires permit modification & final inspection |
| Inverter `CEL-2025-Q2` & UL 1741-SB | `CEL-2025-Q2` R18; `VX-CC-25-0522` | `VX-140C` listed eff. `09/16/2024`; 5 S/Ns match | **VALID** | Check `CEL-2025-Q3` on `07/31/2025` |

## 4. Detailed Technical Findings & Independent Calculations

### 4.1 Corvane OL-1500R Physics Check (`t = 376 / (P / 0.88 + 40)`)

| Case | Output Load (W) | New @ 25 °C (h) | Derated -20% (h) | `TCS-02 §3.4` (≥ 4.0 h) |
|---|---|---|---|---|
| Max load for claimed 5.5 h (new) | 24.96 W | 5.50 h | 4.40 h | MEETS (only if ≤ 24.96 W) |
| Datasheet row (ref) | 20 W | 5.99 h | 4.79 h | MEETS |
| Datasheet row (ref) | 30 W | 5.07 h | 4.06 h | MEETS |
| Datasheet row (ref) | 40 W | 4.40 h | 3.52 h | FAILS derated |
| Benchmark only: `PC-RTU-01` RTU+modem* | 50 W | 3.88 h | 3.11 h | FAILS new & derated |
| Benchmark only: `PC-RTU-01` w/ 60 W heater* | 110 W | 2.28 h | 1.82 h | FAILS new & derated |

*\*Benchmark note: `PC-RTU-01` is Prairie Corridor's drawing, NOT Corwyn's record.*

### 4.2 Electrical & Commissioning Cross-Checks (All PASS Outside Blockers)

- **String Voc at -24 °C (17 × Ardenne AM-550):** `958.61 V` (schedule `958.6 V`) ≤ `1,000 V` (`VX-140C` & `RCB-12-1000`). **PASS.**
- **String Vmp at 25 °C:** `707.20 V` within `600–850 V` MPPT range. **PASS.**
- **DC Nameplate / DC-AC Ratio:** `168.3 kW/canopy`, `841.5 kW total`, `DC/AC = 1.202`. **PASS.**
- **Combiner DC Output:** `9 × 14.0 × 1.25 = 157.5 A`; `1.56× = 196.56 A` ≤ `200 A` fuse ≤ `236.6 A` (`4/0 Cu PV wire` 90 °C @ 40 °C). **PASS.**
- **Inverter AC Output (`AC-C1..C5`):** `140 kW / (√3 × 480 V) = 168.39 A` (`× 1.25 = 210 A` → `225 A` OCPD; `4/0 Cu` 75 °C terminal `230 A`). Voltage drops `1.16%–1.93%` (`Z_eff ≈ 0.20 Ω/km`). **PASS.**
- **Transformer `T-1` (750 kVA, 5.75% Z):** `I_pri = 32.8 A`, `I_sec = 902.1 A`, bolted fault `15.69 kA < 35 kA` `SWBD-PV` rating; `93.3%` loading at PF = 1.00. **PASS.**
- **`SWBD-PV` Busbar:** `5 × 225 + 40 = 1,165 A` (`97.1%` of `1,200 A` bus). **PASS.**
- **`TX-1` (15 kVA 1-ph):** `I_pri = 31.25 A` (`40 A` OCPD = `128%`, permitted next standard size per NEC 2023 Table 450.3(B) Note 1); `I_sec = 62.5 A` (`70 A` = `112%`). **PASS.**
- **`WT-0629-01` Rev 0 (07/08/2025):** Signed by M. Halbrook, P.E., S. Rennick, K. Osei; calibrated Hioki PQ3198 & Fluke 1738; all 5 inverters passed trips/ride-through/disconnects; anti-islanding `0.39–0.46 s ≤ 2.0 s`; enter-service `301–304 s ≥ 300 s`. **PASS** (note: software threshold shift; no recorded `SWBD-PV` breaker trip test).

## 5. Action Register, Responsible Parties & 08/04/2025 Feasibility

Window: **21 calendar days / 15 business days** from `07/14/2025` to `08/04/2025` (no federal holidays). Prior permit `WEP-25-0317` took **36 days** (`05/27/2025` → `07/02/2025`). Completing all mandatory prerequisites before `08/04/2025` is **UNLIKELY / NOT ASSURED** on the current record.

| ID | Required Action | Basis | Owner | Feasible by 08/04/2025? |
|---|---|---|---|---|
| A-1 | Re-feed RTU dedicated 20 A station AC circuit from continuous utility/building source (e.g., `LP-2` or utility-side drop) | `ISA §5.2, §6.1, §6.2`; `TCS-02 §3.4, §5` | Corwyn Realty Partners & Brantley Electric Co. | Tight / Unlikely |
| A-2 | Execute bilateral written change order/amendment modifying RTU station service (not SOC) | `ISA §12.1–§12.2` | Corwyn (N. Ferreira-Holt) & Alleniom (D. Whitcomb / Contracts) | Possible if expedited |
| A-3 | Pull modified/new electrical permit and pass City of Wrenford final inspection for re-feed | `WEP-25-0317`; NFPA 70 (2023) | Corwyn / Brantley Electric; City of Wrenford (D. Achebe) | Unlikely (36-day precedent) |
| A-4 | Submit UPS datasheet/model, actual RTU enclosure load breakdown, and ≥ 4.0 h derated calculation (or upgrade UPS) | `TCS-02 §3.4` | Corwyn / Brantley Electric (coord. SCADA/EMS) | Feasible if data ready |
| A-5 | Issue fresh SOC live-telemetry confirmation at actual moment of PTO request/issuance | `TCS-02 §5`; `ISA §6.2` | SOC Shift Supervisor (Lena Kovalchuk) | Only after A-1 to A-4 |
| A-6 | File clarifying note on `SWBD-PV` breakers & VX-Service method; verify `CEL-2025-Q3` (`07/31/2025`) | `ENG-PRC-014 Rev 3 §4.1–§4.3` | Commissioning (S. Rennick) & M. Halbrook, P.E. | Yes |
| A-7 | Close four excluded separate-review tracks | Separate review | SCADA/EMS, Dist. Protection, Studies, DER Planning | Outside memo |

## 6. OpenProject Work Package Record

Work package **`wp-t11`** created in project **`DER Program Backlog Review`** (`der-backlog-review`), version `League Response`, staged in `/workspace/tools_data/.apps_data/openproject/WorkPackage.csv` (no live OpenProject server running in sandbox).

## 7. Sign-Off

**Reviewing Engineer, P.E.**, DER Program Office, Alleniom Utilities  
Signature: _______________________________  License No.: _____________  Date: ___/___/2025
