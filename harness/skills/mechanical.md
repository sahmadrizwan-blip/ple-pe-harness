# Skill: Mechanical, Thermal & Fire Engineering (HVAC / LCC / CFD)
- **Thermodynamics & Cooling (`CoolProp`):** Use exact psychrometric/fluid properties (`CoolProp` if installed); verify cooling-tower approach (`T_cws - T_wb`), range (`T_cwr - T_cws`), wet-bulb design conditions, and heat-rejection balance (`Q = m_dot * cp * dT`).
- **FEMP Life-Cycle Cost (LCC):** Apply exact NIST/FEMP present-worth factors (UPV / UPV* with energy escalation indices), real vs nominal discount rate, study period, residual value, and O&M/replacement timing.
- **Hydronics & PCW Flushing:** Verify flushing velocity and Reynolds number (`Re = rho*v*D/mu > 4000`, turbulent), Darcy-Weisbach/Hazen-Williams headloss, NPSHa > NPSHr, and pump curve operating point.
- **Fire Testing (ASTM E119):** Validate furnace time-temperature curve tolerance (area under curve within ASTM E119 limits), unexposed-side thermocouple limits (avg +139°C / max +181°C), and hose-stream/structural criteria.
- **Fire / Plume LES & CFD:** Check mesh resolution parameter (`D*/dx` in 4–16+ range), puffing frequency/period (`f ~ 1.5/sqrt(D)`), and verify steady-state statistics are averaged ONLY after transient/residual plateau.
