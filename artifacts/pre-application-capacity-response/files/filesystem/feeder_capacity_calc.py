#!/usr/bin/env python3
"""
Feeder ALN-108 Pre-Application Capacity Verification & First-Principles Audit
Task: pre-application-capacity-response (Alleniom Utilities / Northline Renewables LLC)
Record Anchor Date: 2025-07-14
Pre-Application Request Date: 2025-07-02
League Response Deadline: 2025-08-15
APUC Briefing Date: 2025-09-10

All physical ratings and queue entries are read directly from primary records
in /workspace/ (no invented conductor ampacities or transformer ratings).
"""

from datetime import date
import math
import json

# ---------------------------------------------------------------------------
# 1. Governing Dates & Staleness Calculations
# ---------------------------------------------------------------------------
DATE_STUDY_BASELINE = date(2024, 4, 15)      # Study recorded as "04/2024" (day not recorded)
DATE_HCM_PUBLISHED = date(2024, 5, 15)       # HCM-2024-Q2 Rev 1
DATE_INTERIM_STUDY = date(2024, 10, 15)      # PLN-ALN-108-2024-10 Rev 1
DATE_PREAPP_REQUEST = date(2025, 7, 2)       # Northline Renewables LLC
DATE_RECORD_ANCHOR = date(2025, 7, 14)       # Active Queue Report & task cutoff
DATE_LEAGUE_RESPONSE = date(2025, 8, 15)     # DIR-2025-0627 / RA-2025-07-01
DATE_APUC_BRIEFING = date(2025, 9, 10)       # APUC-2025-ER-014

# ---------------------------------------------------------------------------
# 2. Feeder & Applicant Parameters (Exact Primary Record Inputs)
# ---------------------------------------------------------------------------
FEEDER_ID = "ALN-108"
SUBSTATION = "Elderpine"
VOLTAGE_KV_LL = 13.2                         # Primary line-to-line nominal voltage (kV)
DER_CATEGORY_FEEDER = "Pure Generation"
PUBLISHED_AVAILABLE_MW = 3.00                # HCM-2024-Q2, Feeder Capacity sheet R15

# Northline Renewables LLC pre-application request (2025-07-02_PreApp_Request_ALN-108.pdf)
REQUEST_NAME = "Elderpine Solar I"
REQUEST_AC_MW = 3.00                         # Nameplate AC requested (MW-AC)
REQUEST_DC_MW = 3.90                         # Approximate nameplate DC (MW-DC)
DC_AC_RATIO = REQUEST_DC_MW / REQUEST_AC_MW

# Sister feeders at Elderpine substation (HCM-2024-Q2 + 2025-07-14 Active Queue check)
SISTER_FEEDERS = [
    {"feeder": "ALN-097", "voltage_kv": 13.2, "published_mw": 6.10, "category": "Pure Generation", "last_study": "04/2024", "active_queue_count": 0},
    {"feeder": "ALN-103", "voltage_kv": 13.2, "published_mw": 5.50, "category": "Pure Generation", "last_study": "04/2024", "active_queue_count": 0},
]

# ---------------------------------------------------------------------------
# 3. Active Queue Entries on Feeder ALN-108 (2025-07-14_Active_Queue_Report.xlsx)
# ---------------------------------------------------------------------------
ACTIVE_QUEUE_ALN108 = [
    {
        "project_id": "PXA-2023-0894",
        "customer": "Ravenford Data Services",
        "site": "Ravenford Campus Rooftop PV",
        "capacity_as_filed": "1.1 MW",
        "capacity_mw": 1.10,
        "queue_date": date(2023, 11, 20),
        "status": "ISA executed",
        "post_hcm_publication": False,
        "included_in_2024_10_study": False,
        "baseline_inclusion_status": "UNVERIFIED (04/2024 model not in record; pre-dates map)",
        "source_row": "Active Queue R46",
    },
    {
        "project_id": "PXA-2024-0091",
        "customer": "Fenwyn Industries Corp",
        "site": "Fenwyn Facility 3 Array",
        "capacity_as_filed": "690 kW",
        "capacity_mw": 0.69,
        "queue_date": date(2024, 4, 3),
        "status": "construction",
        "post_hcm_publication": False,
        "included_in_2024_10_study": False,
        "baseline_inclusion_status": "UNVERIFIED (queued during 04/2024 study month; model not in record)",
        "source_row": "Active Queue R102",
    },
    {
        "project_id": "PXA-2024-0231",
        "customer": "Grantwyck Solar LLC",
        "site": "Grantwyck ALN-108 Field Solar",
        "capacity_as_filed": "1.2 MW",
        "capacity_mw": 1.20,
        "queue_date": date(2024, 9, 18),
        "status": "system impact study",
        "post_hcm_publication": True,
        "included_in_2024_10_study": True,
        "baseline_inclusion_status": "Post-publication (netted in PLN-ALN-108-2024-10)",
        "source_row": "Active Queue R175",
    },
    {
        "project_id": "PXA-2025-0044",
        "customer": "Cindermere Renewables LLC",
        "site": "Cindermere Feeder Site A",
        "capacity_as_filed": "1.0 MW",
        "capacity_mw": 1.00,
        "queue_date": date(2025, 2, 6),
        "status": "technical screening",
        "post_hcm_publication": True,
        "included_in_2024_10_study": False,
        "baseline_inclusion_status": "Post-publication AND post-10/15/2024 interim study",
        "source_row": "Active Queue R342",
    },
]

# ---------------------------------------------------------------------------
# 4. Three-Phase Current Helper (First-Principles AC Power Relation)
# ---------------------------------------------------------------------------
def three_phase_current_amps(p_mw: float, v_ll_kv: float = VOLTAGE_KV_LL, pf: float = 1.0) -> float:
    """I_line = P / (sqrt(3) * V_LL * PF) [A] where P is in MW and V_LL in kV."""
    return (p_mw * 1000.0) / (math.sqrt(3.0) * v_ll_kv * pf)


def main() -> None:
    # Sanity / conservation assertions
    assert all(p["post_hcm_publication"] == (p["queue_date"] > DATE_HCM_PUBLISHED) for p in ACTIVE_QUEUE_ALN108)
    assert math.isclose(sum(p["capacity_mw"] for p in ACTIVE_QUEUE_ALN108), 3.99, abs_tol=1e-9)

    pre_pub_mw = sum(p["capacity_mw"] for p in ACTIVE_QUEUE_ALN108 if not p["post_hcm_publication"])
    post_pub_mw = sum(p["capacity_mw"] for p in ACTIVE_QUEUE_ALN108 if p["post_hcm_publication"])
    total_active_mw = pre_pub_mw + post_pub_mw

    # Historical & current interim netted capacity calculations
    interim_2024_10_mw = PUBLISHED_AVAILABLE_MW - 1.20
    # Primary governing calculation per HCM-2024-Q2 Applicability Rule:
    # Published value adjusted for queue entries added SINCE publication (05/15/2024)
    netted_post_pub_mw = PUBLISHED_AVAILABLE_MW - post_pub_mw
    deficit_vs_request_mw = netted_post_pub_mw - REQUEST_AC_MW

    # Independent cross-check from 10/15/2024 interim study baseline:
    netted_from_interim_mw = interim_2024_10_mw - 1.00
    assert math.isclose(netted_post_pub_mw, netted_from_interim_mw, abs_tol=1e-9), "Cross-check mismatch!"
    assert math.isclose(netted_post_pub_mw, 0.80, abs_tol=1e-9)

    # Sensitivity cases for unverified 04/2024 baseline inclusion of pre-publication entries
    case_a_base_mw = PUBLISHED_AVAILABLE_MW - post_pub_mw                    # Both pre-pub included in 04/2024 model
    case_b_no_fenwyn_mw = PUBLISHED_AVAILABLE_MW - (0.69 + post_pub_mw)      # PXA-2024-0091 missed 04/2024 cutoff
    case_c_neither_mw = PUBLISHED_AVAILABLE_MW - total_active_mw             # Neither pre-pub modeled in 04/2024

    # Staleness metrics
    days_map_stale_at_req = (DATE_PREAPP_REQUEST - DATE_HCM_PUBLISHED).days
    days_map_stale_at_anchor = (DATE_RECORD_ANCHOR - DATE_HCM_PUBLISHED).days
    days_interim_stale_at_anchor = (DATE_RECORD_ANCHOR - DATE_INTERIM_STUDY).days
    days_to_league_resp = (DATE_LEAGUE_RESPONSE - DATE_RECORD_ANCHOR).days
    days_to_apuc_brief = (DATE_APUC_BRIEFING - DATE_RECORD_ANCHOR).days
    overdue_quarters = max(0, int((days_map_stale_at_anchor - 91) // 91))

    # Tariff §12.2 program classification check
    def tariff_class(mw: float) -> str:
        kw = mw * 1000.0
        if kw < 500.0:
            return "Sub-500 kW (Simplified Small-Systems Process — outside DER Program)"
        elif kw < 1000.0:
            return "Commercial small-scale DER (500 kW – 1 MW, DER Program)"
        elif kw <= 5000.0:
            return "Medium-scale DER (1 MW – 5 MW, DER Program)"
        return "Above 5 MW (outside §12.2(a)-(b) bands)"

    print("=" * 78)
    print("FEEDER ALN-108 CAPACITY AUDIT — FIRST-PRINCIPLES CALCULATION OUTPUT")
    print("=" * 78)
    print(f"Feeder: {FEEDER_ID} | Substation: {SUBSTATION} | V_LL: {VOLTAGE_KV_LL:.1f} kV | Category: {DER_CATEGORY_FEEDER}")
    print(f"Request: {REQUEST_NAME} (Northline Renewables LLC) | {REQUEST_AC_MW:.2f} MW-AC / ~{REQUEST_DC_MW:.2f} MW-DC (DC/AC = {DC_AC_RATIO:.2f})")
    print()
    print("--- 1. TIMELINE & STALENESS ---")
    print(f"HCM-2024-Q2 published:          {DATE_HCM_PUBLISHED} (age at 07/02/2025: {days_map_stale_at_req} days; at 07/14/2025: {days_map_stale_at_anchor} days / {days_map_stale_at_anchor/30.4375:.1f} months)")
    print(f"Missed quarterly refresh cycles (approx): {overdue_quarters}+ cycles (Q3 2024, Q4 2024, Q1 2025, Q2 2025)")
    print(f"PLN-ALN-108-2024-10 issued:     {DATE_INTERIM_STUDY} (age at 07/14/2025: {days_interim_stale_at_anchor} days / {days_interim_stale_at_anchor/30.4375:.1f} months)")
    print(f"Days from 07/14/2025 to League response (08/15/2025): {days_to_league_resp} calendar days")
    print(f"Days from 07/14/2025 to APUC briefing (09/10/2025):   {days_to_apuc_brief} calendar days")
    print()
    print("--- 2. ACTIVE QUEUE BREAKDOWN (AS OF 07/14/2025) ---")
    for p in ACTIVE_QUEUE_ALN108:
        delta_pub = (p["queue_date"] - DATE_HCM_PUBLISHED).days
        rel = f"+{delta_pub}d POST-pub" if delta_pub > 0 else f"{delta_pub}d PRE-pub"
        print(f"  {p['project_id']} | {p['capacity_mw']:.2f} MW ({p['capacity_as_filed']:>6s}) | {p['queue_date']} ({rel:>12s}) | {p['status']:<20s} | {p['customer']}")
    print(f"Subtotal pre-publication  (<=05/15/2024): {pre_pub_mw:.2f} MW ({pre_pub_mw*1000:.0f} kW)")
    print(f"Subtotal post-publication ( >05/15/2024): {post_pub_mw:.2f} MW ({post_pub_mw*1000:.0f} kW)")
    print(f"TOTAL active queue on ALN-108:            {total_active_mw:.2f} MW ({total_active_mw*1000:.0f} kW)")
    print()
    print("--- 3. CAPACITY RECONCILIATION (MW-AC, STRAIGHT-LINE NAMEPLATE) ---")
    print(f"Published HCM-2024-Q2 (05/15/2024):                {PUBLISHED_AVAILABLE_MW:6.2f} MW")
    print(f"PLN-ALN-108-2024-10 interim (10/15/2024):          {interim_2024_10_mw:6.2f} MW  (3.00 - 1.20)")
    print(f"CURRENT GOVERNING INTERIM (07/14/2025):            {netted_post_pub_mw:6.2f} MW  (3.00 - 1.20 - 1.00 = {netted_post_pub_mw*1000:.0f} kW)")
    print(f"Cross-check from 10/15/2024 interim:               {netted_from_interim_mw:6.2f} MW  (1.80 - 1.00) -> EXACT MATCH")
    print(f"Northline request:                                 {REQUEST_AC_MW:6.2f} MW")
    print(f"Surplus / (Deficit) vs. current interim figure:    {deficit_vs_request_mw:+6.2f} MW  ({100*netted_post_pub_mw/REQUEST_AC_MW:.1f}% of requested)")
    print(f"Total active queue / published headroom ratio:     {100*total_active_mw/PUBLISHED_AVAILABLE_MW:6.1f}%")
    print(f"Tariff §12.2 class (3.00 MW request):              {tariff_class(REQUEST_AC_MW)}")
    print(f"Tariff §12.2 class (0.80 MW interim):              {tariff_class(netted_post_pub_mw)}")
    print()
    print("--- 4. PRE-PUBLICATION BASELINE SENSITIVITY (04/2024 MODEL NOT IN RECORD) ---")
    print(f"Case A — Base (both pre-pub in 04/2024 baseline):  {case_a_base_mw:+6.2f} MW available | deficit vs 3.0 MW: {case_a_base_mw-REQUEST_AC_MW:+.2f} MW")
    print(f"Case B — PXA-2024-0091 (04/03/2024) excluded:      {case_b_no_fenwyn_mw:+6.2f} MW available | deficit vs 3.0 MW: {case_b_no_fenwyn_mw-REQUEST_AC_MW:+.2f} MW | {tariff_class(case_b_no_fenwyn_mw)}")
    print(f"Case C — Both pre-pub excluded (worst-case):       {case_c_neither_mw:+6.2f} MW (oversubscribed by {abs(case_c_neither_mw):.2f} MW; 0.00 MW avail) | deficit vs 3.0 MW: {case_c_neither_mw-REQUEST_AC_MW:+.2f} MW")
    print()
    print("--- 5. FIRST-PRINCIPLES THREE-PHASE CURRENT SANITY CHECK (13.2 kV L-L, PF=1.0 & PF=0.95) ---")
    for label, mw in [
        ("Published map baseline (3.00 MW)", 3.00),
        ("Interim 10/15/2024 (1.80 MW)", 1.80),
        ("Current interim 07/14/2025 (0.80 MW)", 0.80),
        ("Total active queue ALN-108 (3.99 MW)", total_active_mw),
        ("Active queue + Northline (6.99 MW)", total_active_mw + REQUEST_AC_MW),
    ]:
        i_100 = three_phase_current_amps(mw, VOLTAGE_KV_LL, 1.00)
        i_095 = three_phase_current_amps(mw, VOLTAGE_KV_LL, 0.95)
        print(f"  {label:<40s}: {i_100:6.1f} A (PF=1.00) | {i_095:6.1f} A (PF=0.95)")
    print("  NOTE: Conductor ampacity & transformer ratings are NOT RECORDED in workspace files.")
    print()
    print("--- 6. ALTERNATIVE ELDERPINE SUBSTATION FEEDERS (HCM-2024-Q2; REFRESH OVERDUE) ---")
    for sf in SISTER_FEEDERS:
        print(f"  {sf['feeder']} | {sf['voltage_kv']} kV | {sf['published_mw']:.1f} MW published | {sf['category']} | Last study: {sf['last_study']} | Active queue (07/14/2025): {sf['active_queue_count']}")
    print("=" * 78)

    # Save structured JSON summary for downstream script verification
    summary = {
        "feeder_id": FEEDER_ID,
        "substation": SUBSTATION,
        "voltage_kv_ll": VOLTAGE_KV_LL,
        "record_anchor_date": DATE_RECORD_ANCHOR.isoformat(),
        "published_available_mw": PUBLISHED_AVAILABLE_MW,
        "interim_2024_10_mw": round(interim_2024_10_mw, 4),
        "post_publication_queue_mw": round(post_pub_mw, 4),
        "pre_publication_queue_mw": round(pre_pub_mw, 4),
        "total_active_queue_mw": round(total_active_mw, 4),
        "current_interim_available_mw": round(netted_post_pub_mw, 4),
        "current_interim_available_kw": round(netted_post_pub_mw * 1000.0, 1),
        "requested_mw": REQUEST_AC_MW,
        "deficit_vs_request_mw": round(deficit_vs_request_mw, 4),
        "sensitivity": {
            "case_a_base_mw": round(case_a_base_mw, 4),
            "case_b_no_fenwyn_mw": round(case_b_no_fenwyn_mw, 4),
            "case_c_neither_mw": round(case_c_neither_mw, 4),
        },
        "map_age_days_at_anchor": days_map_stale_at_anchor,
        "interim_study_age_days_at_anchor": days_interim_stale_at_anchor,
        "determination": "CANNOT CONFIRM 3.0 MW; WITHHOLD FIRM CAPACITY CONFIRMATION PENDING REFRESHED FEEDER STUDY; REPORT 0.8 MW (800 kW) NON-FIRM WORKING INTERIM AVAILABLE CAPACITY",
    }
    with open("/tmp/aln108_calc_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)


if __name__ == "__main__":
    main()
