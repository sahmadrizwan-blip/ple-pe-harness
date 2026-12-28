# General Harness^2 v2 — Reusable Flight-Grade PE Self-Audit Helpers
from __future__ import annotations

from pathlib import Path
from typing import Any


def verify_zip_entries(zip_path: str | Path, required_names: list[str]) -> list[str]:
    """Return any required archive entries missing from zip_path."""
    import zipfile

    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
    return [r for r in required_names if r not in names]


def audit_xlsx_workbook(xlsx_path: str | Path) -> dict[str, Any]:
    """Audit an Excel workbook for formula presence, error tokens, and sheet population."""
    import openpyxl

    err_tokens = ("#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!", "#NULL!")
    wb = openpyxl.load_workbook(str(xlsx_path), data_only=False)
    report: dict[str, Any] = {"file": str(xlsx_path), "sheets": {}, "formula_count": 0, "errors": []}
    for name in wb.sheetnames:
        ws = wb[name]
        non_empty = 0
        formulas = 0
        for row in ws.iter_rows(values_only=False):
            for cell in row:
                v = cell.value
                if v is None or v == "":
                    continue
                non_empty += 1
                s = str(v)
                if s.startswith("="):
                    formulas += 1
                for tok in err_tokens:
                    if tok in s:
                        report["errors"].append(f"{name}!{cell.coordinate}: {s[:80]}")
        report["sheets"][name] = {"non_empty_cells": non_empty, "formulas": formulas}
        report["formula_count"] += formulas
    wb.close()
    # Also check cached evaluated values for error tokens
    wb_val = openpyxl.load_workbook(str(xlsx_path), data_only=True)
    for name in wb_val.sheetnames:
        ws = wb_val[name]
        for row in ws.iter_rows(values_only=False):
            for cell in row:
                if cell.value is not None:
                    s = str(cell.value)
                    for tok in err_tokens:
                        if tok in s:
                            msg = f"{name}!{cell.coordinate} (cached): {s[:80]}"
                            if msg not in report["errors"]:
                                report["errors"].append(msg)
    wb_val.close()
    return report


def audit_docx_deliverable(docx_path: str | Path, required_terms: list[str] | None = None) -> dict[str, Any]:
    """Reopen a .docx deliverable, count paragraphs/tables, and verify required phrases appear."""
    from docx import Document

    doc = Document(str(docx_path))
    chunks = [p.text for p in doc.paragraphs if p.text.strip()]
    for tbl in doc.tables:
        for row in tbl.rows:
            chunks.append(" | ".join(c.text.strip() for c in row.cells))
    full_text = "\n".join(chunks)
    low = full_text.lower()
    missing = [t for t in (required_terms or []) if t.lower() not in low]
    return {
        "file": str(docx_path),
        "paragraphs": len(doc.paragraphs),
        "tables": len(doc.tables),
        "chars": len(full_text),
        "missing_terms": missing,
    }


def audit_deliverable_manifest(root_dir: str | Path, required_relpaths: list[str]) -> dict[str, Any]:
    """Verify every required relative path exists and is non-empty."""
    root = Path(root_dir)
    present, missing, empty = [], [], []
    for rel in required_relpaths:
        p = root / rel
        if not p.is_file():
            missing.append(rel)
        elif p.stat().st_size <= 0:
            empty.append(rel)
        else:
            present.append({"path": rel, "bytes": p.stat().st_size})
    return {"present": present, "missing": missing, "empty": empty, "ok": not missing and not empty}
