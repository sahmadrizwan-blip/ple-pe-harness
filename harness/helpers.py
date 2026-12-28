"""Vector-first CAD/PDF/IFC inspection & deliverable audit helpers.

Generates safe, self-contained Python snippets executed inside the task
container via `session.exec(...)` so the agent inspects vector geometry/text
programmatically before spending vision tokens, and verifies deliverables
against strict PLE format & physics gates.
"""

from __future__ import annotations

import json
from typing import Any, Sequence

AUDIT_BEGIN_MARKER = "__PLE_AUDIT_BEGIN__"
AUDIT_END_MARKER = "__PLE_AUDIT_END__"


def parse_sentinel_json(output: str) -> dict[str, Any]:
    """Extracts JSON framed between `__PLE_AUDIT_BEGIN__` and `__PLE_AUDIT_END__`.

    Falls back to raw `json.loads` so plain JSON outputs (e.g. unit test mocks) still parse.
    """
    raw = (output or "").strip()
    if AUDIT_BEGIN_MARKER in raw and AUDIT_END_MARKER in raw:
        start = raw.rfind(AUDIT_BEGIN_MARKER) + len(AUDIT_BEGIN_MARKER)
        end = raw.find(AUDIT_END_MARKER, start)
        if end > start:
            payload = raw[start:end].strip()
            obj = json.loads(payload)
            if isinstance(obj, dict):
                return obj
    obj = json.loads(raw)
    if isinstance(obj, dict):
        return obj
    raise ValueError("Audit JSON payload is not a JSON object")


def build_dxf_inspect_cmd(path: str, max_entities: int = 200) -> str:
    """Extracts layers, extents/bbox, dimensions, polyline lengths, text callouts, and block attributes."""
    script = f"""
import json, math, sys
try:
    import ezdxf
except ImportError:
    print(json.dumps({{"ok": False, "error": "ezdxf not installed"}}))
    sys.exit(0)
doc = ezdxf.readfile({path!r})
msp = doc.modelspace()
layers = sorted(l.dxf.name for l in doc.layers)
counts, texts, blocks, dims = {{}}, [], [], []
layer_lengths = {{}}
for e in msp:
    t = e.dxftype()
    counts[t] = counts.get(t, 0) + 1
    lyr = getattr(e.dxf, "layer", "0")
    if t in ("TEXT", "MTEXT") and len(texts) < {int(max_entities)}:
        txt = e.dxf.text if t == "TEXT" else e.plain_text()
        ins = getattr(e.dxf, "insert", None)
        texts.append({{"type": t, "layer": lyr, "text": txt[:200], "pos": [round(ins.x, 3), round(ins.y, 3)] if ins else None}})
    elif t == "INSERT" and len(blocks) < {int(max_entities)}:
        attrs = {{a.dxf.tag: a.dxf.text for a in e.attribs}} if hasattr(e, "attribs") else {{}}
        blocks.append({{"name": e.dxf.name, "layer": lyr, "attrs": attrs}})
    elif t == "DIMENSION" and len(dims) < {int(max_entities)}:
        meas = None
        try:
            meas = round(float(e.get_measurement()), 4)
        except Exception:
            meas = getattr(e.dxf, "actual_measurement", None)
        dims.append({{"layer": lyr, "text": str(getattr(e.dxf, "text", "") or "")[:120], "measurement": meas}})
    elif t == "LINE":
        try:
            s, en = e.dxf.start, e.dxf.end
            dist = math.hypot(en.x - s.x, en.y - s.y)
            st = layer_lengths.setdefault(lyr, {{"count": 0, "total_length": 0.0}})
            st["count"] += 1
            st["total_length"] += dist
        except Exception:
            pass
    elif t == "LWPOLYLINE":
        try:
            pts = list(e.get_points("xy"))
            dist = sum(math.hypot(pts[i+1][0] - pts[i][0], pts[i+1][1] - pts[i][1]) for i in range(len(pts) - 1))
            if getattr(e, "closed", False) and len(pts) > 2:
                dist += math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1])
            st = layer_lengths.setdefault(lyr, {{"count": 0, "total_length": 0.0}})
            st["count"] += 1
            st["total_length"] += dist
        except Exception:
            pass

for lyr, st in layer_lengths.items():
    st["total_length"] = round(st["total_length"], 3)

extents = None
try:
    from ezdxf import bbox as dxf_bbox
    box = dxf_bbox.extents(msp, fast=True)
    if box.has_data:
        extents = {{
            "min": [round(box.extmin.x, 3), round(box.extmin.y, 3)],
            "max": [round(box.extmax.x, 3), round(box.extmax.y, 3)],
            "size": [round(box.size.x, 3), round(box.size.y, 3)],
        }}
except Exception:
    pass

print(json.dumps({{
    "ok": True,
    "path": {path!r},
    "extents": extents,
    "layers": layers[:80],
    "entity_counts": counts,
    "layer_lengths": dict(list(sorted(layer_lengths.items()))[:50]),
    "dimensions": dims,
    "texts": texts,
    "blocks": blocks,
}}, indent=2))
"""
    return f"python3 - <<'PY'\n{script.strip()}\nPY"


def build_pdf_inspect_cmd(
    path: str,
    max_pages: int = 15,
    start_page: int = 1,
    end_page: int | None = None,
) -> str:
    """Extracts paginated vector text, pdfplumber table previews, and scanned-page flags."""
    sp = max(1, int(start_page))
    ep_expr = str(int(end_page)) if end_page is not None else "None"
    script = f"""
import json
out = {{"ok": False, "path": {path!r}, "pages": []}}
try:
    import fitz
    doc = fitz.open({path!r})
    out["ok"] = True
    total = len(doc)
    out["page_count"] = total
    sp = max(1, min({sp}, max(1, total)))
    ep_req = {ep_expr}
    if ep_req is not None:
        ep = max(sp, min(ep_req, total))
    else:
        ep = min(total, sp + {int(max_pages)} - 1)
    out["range"] = [sp, ep]

    plumber_doc = None
    try:
        import pdfplumber
        plumber_doc = pdfplumber.open({path!r})
    except Exception:
        plumber_doc = None

    scanned_pages = []
    for p1 in range(sp, ep + 1):
        page = doc[p1 - 1]
        txt = page.get_text("text").strip()
        scanned = len(txt) < 50
        if scanned:
            scanned_pages.append(p1)
        pinfo = {{
            "page": p1,
            "chars": len(txt),
            "scanned_likely": scanned,
            "text_preview": txt[:1800],
        }}
        if scanned:
            pinfo["hint"] = "Likely scanned/image page; inspect with view_image."
        if plumber_doc is not None and p1 - 1 < len(plumber_doc.pages):
            try:
                tables = plumber_doc.pages[p1 - 1].extract_tables() or []
                if tables:
                    pinfo["table_count"] = len(tables)
                    pinfo["tables_preview"] = [t[:6] for t in tables[:3]]
            except Exception:
                pass
        out["pages"].append(pinfo)
    if plumber_doc is not None:
        try:
            plumber_doc.close()
        except Exception:
            pass
    out["scanned_pages"] = scanned_pages
except Exception as e:
    out["error"] = str(e)
print(json.dumps(out, indent=2, ensure_ascii=False))
"""
    return f"python3 - <<'PY'\n{script.strip()}\nPY"


def build_pdf_crop_cmd(
    path: str,
    page_1based: int = 1,
    dpi: int = 200,
    crop_box: Sequence[float] | None = None,
    out_path: str = "/tmp/ple_crop.png",
) -> str:
    """Renders a PDF page (or normalized [x0, y0, x1, y1] ROI in 0..1) to PNG for visual inspection."""
    box_json = json.dumps(list(crop_box)) if crop_box is not None else "None"
    script = f"""
import json, fitz
doc = fitz.open({path!r})
pidx = max(0, min({int(page_1based)} - 1, len(doc) - 1))
page = doc[pidx]
box = {box_json}
clip = None
if box and len(box) == 4:
    r = page.rect
    clip = fitz.Rect(r.x0 + box[0]*r.width, r.y0 + box[1]*r.height, r.x0 + box[2]*r.width, r.y0 + box[3]*r.height)
pix = page.get_pixmap(dpi={int(dpi)}, clip=clip)
pix.save({out_path!r})
print(json.dumps({{"ok": True, "out_path": {out_path!r}, "width": pix.width, "height": pix.height, "page": pidx + 1}}))
"""
    return f"python3 - <<'PY'\n{script.strip()}\nPY"


def build_image_prepare_cmd(
    src_path: str,
    out_path: str,
    max_bytes: int = 2_000_000,
    max_dim: int = 2048,
) -> str:
    """Downscales/compresses oversized images via PIL inside the task container before base64 transfer."""
    script = f"""
import json, os
src, dst = {src_path!r}, {out_path!r}
if not os.path.isfile(src):
    print(json.dumps({{"ok": False, "error": f"Image not found: {{src}}"}}))
    raise SystemExit(0)
sz = os.path.getsize(src)
if sz <= {int(max_bytes)}:
    print(json.dumps({{"ok": True, "path": src, "bytes": sz, "resized": False}}))
    raise SystemExit(0)
try:
    from PIL import Image
    with Image.open(src) as im:
        im.thumbnail(({int(max_dim)}, {int(max_dim)}))
        if im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        im.save(dst, format="JPEG", quality=85, optimize=True)
    new_sz = os.path.getsize(dst)
    print(json.dumps({{"ok": True, "path": dst, "bytes": new_sz, "resized": True, "mime": "image/jpeg"}}))
except Exception as exc:
    print(json.dumps({{"ok": True, "path": src, "bytes": sz, "resized": False, "warning": str(exc)}}))
"""
    return f"python3 - <<'PY'\n{script.strip()}\nPY"


def build_ifc_validate_cmd(path: str) -> str:
    """Validates an IFC4 model with mandatory `express_rules=True` (Family B Gate 0)."""
    script = f"""
import json, sys
try:
    import ifcopenshell
    import ifcopenshell.validate
except ImportError:
    print(json.dumps({{"ok": False, "error": "ifcopenshell not installed"}}))
    sys.exit(0)
model = ifcopenshell.open({path!r})
logger = ifcopenshell.validate.json_logger()
ifcopenshell.validate.validate(model, logger, express_rules=True)
issues = list(logger.statements)
psets = [p.Name for p in model.by_type("IfcPropertySet") if getattr(p, "Name", None)]
print(json.dumps({{
    "ok": len(issues) == 0,
    "schema": model.schema,
    "issue_count": len(issues),
    "issues_sample": issues[:15],
    "psets_sample": sorted(set(psets))[:30],
}}, indent=2, default=str))
"""
    return f"python3 - <<'PY'\n{script.strip()}\nPY"


def build_deliverable_audit_cmd(
    paths: Sequence[str],
    smoke_run_solution_py: bool = False,
) -> str:
    """Comprehensive programmatic audit framed with sentinel markers.

    Audits:
    - Regular file existence, non-zero size, no symlinks, no forbidden `.odt`/`.ods`/`.odp`
    - Inside-ZIP recursive inspection of CSV/JSON/XLSX/DOCX/IFC/DXF/PY members
    - XLSX formula recalculation via LibreOffice (`soffice`) or `pycel` when available
    - Family B `solution.py` syntax + optional smoke execution + IFC4 `express_rules=True`
    """
    paths_json = json.dumps(list(paths))
    smoke_flag = "True" if smoke_run_solution_py else "False"
    script = f"""
import csv, json, math, os, shutil, subprocess, tempfile, zipfile

FORBIDDEN = {{".odt", ".ods", ".odp"}}
EXCEL_ERRS = ("#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!")
paths = {paths_json}
SMOKE_RUN_PY = {smoke_flag}
report = {{"ok": True, "files": [], "errors": []}}

def fail(msg):
    report["ok"] = False
    report["errors"].append(msg)

def audit_xlsx(fpath, label):
    import openpyxl
    recalc_path = fpath
    recalc_method = "cached"
    tmp_recalc_dir = None
    try:
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        if soffice:
            tmp_recalc_dir = tempfile.mkdtemp(prefix="ple_recalc_")
            proc = subprocess.run(
                [soffice, "--headless", "--convert-to", "xlsx", "--outdir", tmp_recalc_dir, fpath],
                capture_output=True, text=True, timeout=45,
            )
            cand = os.path.join(tmp_recalc_dir, os.path.basename(fpath))
            if proc.returncode == 0 and os.path.isfile(cand):
                recalc_path = cand
                recalc_method = "libreoffice"
    except Exception:
        pass

    wb_val = openpyxl.load_workbook(recalc_path, data_only=True)
    wb_f = openpyxl.load_workbook(fpath, data_only=False)
    bad_cells = []
    formula_count = 0
    for sname in wb_val.sheetnames:
        ws_v, ws_f = wb_val[sname], wb_f[sname]
        for row in ws_v.iter_rows(values_only=False):
            for cell in row:
                v = cell.value
                if isinstance(v, str) and any(tok in v for tok in EXCEL_ERRS):
                    bad_cells.append(f"{{sname}}!{{cell.coordinate}}={{v}}")
        for row in ws_f.iter_rows(values_only=False):
            for cell in row:
                v = cell.value
                if isinstance(v, str):
                    if v.startswith("="):
                        formula_count += 1
                    if any(tok in v for tok in EXCEL_ERRS):
                        tok_str = f"{{sname}}!{{cell.coordinate}}={{v}}"
                        if tok_str not in bad_cells:
                            bad_cells.append(tok_str)

    # Optional pycel fallback when LibreOffice was unavailable and formulas exist
    if recalc_method == "cached" and formula_count > 0:
        try:
            from pycel import ExcelCompiler
            ec = ExcelCompiler(filename=fpath)
            recalc_method = "pycel"
            for sname in wb_f.sheetnames:
                ws_f = wb_f[sname]
                for row in ws_f.iter_rows(values_only=False):
                    for cell in row:
                        if isinstance(cell.value, str) and cell.value.startswith("="):
                            try:
                                val = ec.evaluate(f"{{sname}}!{{cell.coordinate}}")
                                if isinstance(val, str) and any(tok in val for tok in EXCEL_ERRS):
                                    bad_cells.append(f"{{sname}}!{{cell.coordinate}}={{val}}")
                            except ZeroDivisionError:
                                bad_cells.append(f"{{sname}}!{{cell.coordinate}}=#DIV/0!")
                            except Exception:
                                pass
        except Exception:
            pass

    if tmp_recalc_dir:
        shutil.rmtree(tmp_recalc_dir, ignore_errors=True)
    if bad_cells:
        fail(f"XLSX formula errors in {{label}}: " + ", ".join(bad_cells[:10]))
    return {{"sheets": wb_val.sheetnames, "formula_count": formula_count, "recalc_method": recalc_method}}

def audit_single_file(fpath, label, is_zip_member=False):
    ext = os.path.splitext(fpath)[1].lower()
    info = {{"path": label, "size": os.path.getsize(fpath) if os.path.exists(fpath) else 0}}
    if ext in FORBIDDEN:
        fail(f"Forbidden office format {{ext}} at {{label}}; deliver .docx/.xlsx/.pdf/.csv/.md instead.")
        return info
    if info["size"] == 0:
        fail(f"Deliverable {{label}} is empty (0 bytes).")
        return info
    try:
        if ext == ".json":
            with open(fpath, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            info["json_type"] = type(data).__name__
            if isinstance(data, dict):
                info["keys_sample"] = list(data.keys())[:20]
        elif ext == ".csv":
            with open(fpath, "r", encoding="utf-8", newline="") as fh:
                rows = list(csv.reader(fh))
            info["csv_rows"] = len(rows)
            if not rows:
                fail(f"Empty CSV: {{label}}")
            else:
                info["csv_headers"] = rows[0][:20]
                bad_vals = []
                for r_idx, r in enumerate(rows[1:], start=2):
                    for c_val in r:
                        cv = c_val.strip().lower()
                        if cv in ("nan", "inf", "-inf", "#ref!", "#div/0!", "#value!", "#name?"):
                            bad_vals.append(f"row {{r_idx}}={{c_val}}")
                            if len(bad_vals) >= 5:
                                break
                    if len(bad_vals) >= 5:
                        break
                if bad_vals:
                    fail(f"CSV invalid numeric/error values in {{label}}: " + ", ".join(bad_vals))
        elif ext == ".xlsx":
            info.update(audit_xlsx(fpath, label))
        elif ext == ".docx":
            with zipfile.ZipFile(fpath, "r") as dzf:
                if "word/document.xml" not in dzf.namelist():
                    fail(f"Malformed DOCX (missing word/document.xml): {{label}}")
                else:
                    info["docx_xml_bytes"] = len(dzf.read("word/document.xml"))
        elif ext == ".ifc":
            import ifcopenshell, ifcopenshell.validate
            m = ifcopenshell.open(fpath)
            lg = ifcopenshell.validate.json_logger()
            ifcopenshell.validate.validate(m, lg, express_rules=True)
            info["ifc_issues"] = len(lg.statements)
            if lg.statements:
                fail(f"IFC4 express_rules validation failed for {{label}} ({{len(lg.statements)}} issues)")
        elif ext == ".dxf":
            import ezdxf
            d = ezdxf.readfile(fpath)
            info["dxf_entities"] = len(list(d.modelspace()))
            if info["dxf_entities"] == 0:
                fail(f"DXF {{label}} has 0 modelspace entities")
        elif ext == ".py":
            import py_compile
            py_compile.compile(fpath, doraise=True)
            if SMOKE_RUN_PY and not is_zip_member and os.path.basename(fpath) == "solution.py":
                proc = subprocess.run(
                    ["python3", fpath],
                    cwd=os.path.dirname(fpath) or ".",
                    capture_output=True, text=True, timeout=60,
                )
                info["smoke_exit_code"] = proc.returncode
                if proc.returncode != 0:
                    fail(f"solution.py smoke run failed (exit {{proc.returncode}}): {{(proc.stderr or proc.stdout)[:300]}}")
    except Exception as exc:
        fail(f"Validation error for {{label}}: {{type(exc).__name__}}: {{exc}}")
    return info

for p in paths:
    ext = os.path.splitext(p)[1].lower()
    entry = {{"path": p, "exists": os.path.exists(p), "is_symlink": os.path.islink(p), "size": 0}}
    if ext in FORBIDDEN:
        fail(f"Forbidden office format {{ext}} at {{p}}; deliver .docx/.xlsx/.pdf/.csv/.md instead.")
    if entry["is_symlink"]:
        fail(f"Deliverable {{p}} is a symlink; write a regular file.")
    if not entry["exists"]:
        fail(f"Missing required deliverable: {{p}}")
        report["files"].append(entry)
        continue
    sz = os.path.getsize(p)
    entry["size"] = sz
    if sz == 0:
        fail(f"Deliverable {{p}} is empty (0 bytes).")
        report["files"].append(entry)
        continue
    if ext == ".zip":
        try:
            with zipfile.ZipFile(p, "r") as zf:
                bad = zf.testzip()
                names = [n for n in zf.namelist() if not n.endswith("/")]
                entry["zip_members"] = len(names)
                entry["member_names"] = names[:40]
                if bad is not None:
                    fail(f"Corrupt ZIP member {{bad}} in {{p}}")
                if not names:
                    fail(f"Empty ZIP archive: {{p}}")
                member_reports = []
                with tempfile.TemporaryDirectory(prefix="ple_zip_audit_") as ztmp:
                    for n in names:
                        if os.path.splitext(n)[1].lower() in FORBIDDEN:
                            fail(f"Forbidden format inside ZIP {{p}}: {{n}}")
                            continue
                        # Safe extraction preventing zip-slip
                        target = os.path.normpath(os.path.join(ztmp, n))
                        if not target.startswith(os.path.normpath(ztmp)):
                            continue
                        os.makedirs(os.path.dirname(target), exist_ok=True)
                        with zf.open(n) as src_f, open(target, "wb") as dst_f:
                            shutil.copyfileobj(src_f, dst_f)
                        m_info = audit_single_file(target, f"{{p}}::{{n}}", is_zip_member=True)
                        member_reports.append(m_info)
                entry["zip_audit"] = member_reports[:30]
        except Exception as exc:
            fail(f"Validation error for {{p}}: {{type(exc).__name__}}: {{exc}}")
    else:
        entry.update(audit_single_file(p, p, is_zip_member=False))
    report["files"].append(entry)

print("{AUDIT_BEGIN_MARKER}")
print(json.dumps(report, indent=2))
print("{AUDIT_END_MARKER}")
"""
    return f"python3 - <<'PY'\n{script.strip()}\nPY"
