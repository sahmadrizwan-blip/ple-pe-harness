# Skill: BIM / IFC4 Modeling & 3D MEP Routing (`solution.py` / `model.ifc`)
- **Mandatory Gate 0 (`express_rules=True`):** Run `ifcopenshell.validate.validate(model, logger, express_rules=True)` on every generated `.ifc`. Fix 100% of schema & EXPRESS rule violations.
- **2D Profile Trap:** `IfcArbitraryClosedProfileDef` and 2D profile curves MUST use 2D `IfcCartesianPoint((x, y))` — 3D points fail `express_rules=True`.
- **SI Metres Rule:** `ifcopenshell.geom` outputs coordinates in **metres** regardless of project length unit (`IfcSIUnit`). Verify unit conversions explicitly when converting mm drawings to IFC geometry.
- **Property Sets (`DCD_Networks`):** Attach required `IfcPropertySet` / `IfcRelDefinesByProperties` with exact property names, types, and non-null values on all routed elements and equipment.
- **Grid & Tile-Offset Geometry:** Verify structural grid spacing (e.g., 7200 mm) vs raised-floor tile grid offsets (e.g., 150 mm) programmatically; inspect raster floor plans via targeted high-DPI `view_image` crops.
- **3D Clash, Clearance & Connectivity:** Run programmatic bounding-box/mesh clash checks (zero hard clashes), verify required maintenance/aisle clearances, and assert 100% equipment-to-main connectivity.
- **Reproducible `solution.py`:** Ensure `python3 solution.py` runs cleanly end-to-end without hardcoded `/tmp` inputs and writes the exact required output `.ifc`/artifacts.
