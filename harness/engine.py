"""6-Phase Verification-Gated Physical Engineering (PE) State Machine.

Orchestrates:
  Phase 1: Auto-triage of task family (A/B/C/D) & workspace corpus/revision discovery
  Phase 2: Lazy MCP discovery (`mcp_find`, `mcp_schema`, `mcp_call`) over WS `http`
  Phase 3: Source-traced Hard-Constraint Register (`constraints.json`, Eq. 1 G=1 gate)
  Phase 4: Early feasible draft + vector-first CAD/PDF/IFC helpers + rolling image eviction
  Phase 5: Clean-context Independent Verification Gate (blocks `done` until verified) + atomic rollback
  Phase 6: Rubric-aligned final synthesis & `final_message` generation

All runtime state is written strictly under `/tmp/ple_harness` (respecting RO rootfs).
"""

from __future__ import annotations

import asyncio
import dataclasses
import enum
import json
import os
import pathlib
import re
import tempfile
import uuid
from typing import Any

from .constraints import ConstraintRegister
from .context_mgr import (
    ContextManager,
    DEFAULT_COMPACT_AT_TOKENS,
    DEFAULT_KEEP_RECENT_TURNS,
    DEFAULT_MAX_ACTIVE_IMAGES,
    DEFAULT_MAX_IMAGE_BYTES,
    resolve_compact_at_tokens,
    truncate_tool_output,
)
from .helpers import (
    build_dxf_inspect_cmd,
    build_ifc_validate_cmd,
    build_image_prepare_cmd,
    build_pdf_crop_cmd,
    build_pdf_inspect_cmd,
)
from .llm_client import ContextLengthError, LLMClient, LLMError, is_qwen4_model
from .mcp_lazy import LazyMCPRegistry
from .overlay import HarnessOverlay
from .protocol import Cancelled, Session, TaskError
from .triage import (
    FAMILY_A,
    FAMILY_B,
    TriageResult,
    build_corpus_discovery_command,
    classify_task,
    load_selected_skills,
)
from .verifier_gate import AtomicSnapshotManager, VerificationGate, resolve_verifier_reasoning_effort

FREEZE_OPT_MARGIN_SEC = 900.0   # T - 15 min: freeze optimization, rollback if needed
FINALIZE_MARGIN_SEC = 300.0     # T - 5 min: force Phase 6 final synthesis

BINARY_FILE_EXTS = frozenset({
    ".pdf", ".xlsx", ".xls", ".xlsm", ".zip", ".tar", ".gz", ".7z",
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp",
    ".docx", ".pptx", ".odt", ".ods", ".odp", ".dwg", ".bin", ".exe", ".so",
})


def _escape_newlines_in_json_strings(raw: str) -> str:
    """Escapes literal newline/tab characters appearing inside double-quoted JSON strings."""
    out: list[str] = []
    in_str = False
    escaped = False
    for ch in raw:
        if escaped:
            out.append(ch)
            escaped = False
            continue
        if ch == "\\":
            out.append(ch)
            escaped = True
            continue
        if ch == '"':
            in_str = not in_str
            out.append(ch)
            continue
        if in_str and ch == "\n":
            out.append("\\n")
        elif in_str and ch == "\r":
            out.append("\\r")
        elif in_str and ch == "\t":
            out.append("\\t")
        else:
            out.append(ch)
    return "".join(out)


def _parse_tool_arguments(raw_args: Any) -> dict[str, Any]:
    """Parses tool arguments JSON with repair for minor open-weight model formatting flaws."""
    if isinstance(raw_args, dict):
        return raw_args
    text = str(raw_args or "").strip()
    if not text:
        return {}
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {}
    except ValueError:
        pass

    # Repair pass: strip markdown fences, extract {...}, remove trailing commas, escape string newlines
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S).strip()
    m = re.search(r"\{.*\}", cleaned, flags=re.S)
    if m:
        cleaned = m.group(0)
    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
    cleaned = _escape_newlines_in_json_strings(cleaned)
    parsed = json.loads(cleaned)
    return parsed if isinstance(parsed, dict) else {}


class Phase(str, enum.Enum):
    TRIAGE = "phase_1_triage"
    MCP_DISCOVERY = "phase_2_mcp_discovery"
    CONSTRAINTS = "phase_3_constraints"
    DRAFT_AND_OPTIMIZE = "phase_4_draft_and_optimize"
    VERIFICATION_GATE = "phase_5_verification_gate"
    FINAL_SYNTHESIS = "phase_6_final_synthesis"


PREFIX_SYSTEM_PROMPT = """You are a licensed Professional Engineer (PE) executing a Physical-Engineering's Last Exam (PLE) task inside an isolated Linux container (no internet access).

Follow this strict 6-phase PE workflow:
1. TRIAGE & REVISION CONTROL: Review the Phase 1 corpus index, emails (`.eml`), revision markers (`Rev.1` vs `Rev.2`, `SUPERSEDED`, `ADDENDUM`, `AMENDED`), and exact cutoff dates before calculating.
2. LAZY MCP DISCOVERY: When MCP servers exist, use `mcp_find` -> `mcp_schema` -> `mcp_call`. If the task requires live app mutations (closing a case, opening a work package, sending email, updating DB/wiki/Nextcloud), execute them and verify state.
3. SOURCE-TRACED HARD-CONSTRAINT REGISTER: Register every required deliverable (`register_deliverable`) and every hard/soft constraint (`register_constraint`) with exact `source_file`, `clause_or_page`, `threshold`, `units`, and `tolerance`. In Eq. 1 (`s = 0.4*p + 0.6*G*O'`), violating even ONE hard constraint sets `G = 0` and zeroes out the entire 60% objective term.
4. EARLY FEASIBLE DRAFT & VECTOR-FIRST INSPECTION: Use `inspect_dxf`, `inspect_pdf`, and `validate_ifc` (vector-first) before viewing images (`view_image`). Write a complete, 100% feasible (`G=1`) deliverable early, verify it with code, and call `snapshot_feasible` before optimizing cost/length. Never leave deliverables in `/tmp` or as symlinks; never deliver `.odt`/`.ods`/`.odp` (always `.docx`/`.xlsx`/`.pptx`/`.pdf`/`.csv`/`.md`).
5. INDEPENDENT VERIFICATION GATE: Before your final answer is accepted, an independent clean-context verifier audits all deliverables (ZIP structure, CSV/JSON/XLSX formula errors, IFC4 `express_rules=True`, DXF geometry, MCP state) against `constraints.json`. Fix every reported defect.
6. RUBRIC-ALIGNED FINAL SYNTHESIS: When verification passes, stop calling tools and write a concise, evidence-cited final summary listing every deliverable path, key calculated quantities, verified code clauses, and live MCP actions completed."""


def _tool_def(name: str, description: str, required: list[str], /, **properties: Any) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        },
    }


def build_tool_definitions(has_mcp: bool) -> list[dict[str, Any]]:
    """Builds the prefix-stable OpenAI function-tool list (kept compact & well under 128 tools)."""
    tools: list[dict[str, Any]] = [
        _tool_def(
            "bash",
            "Run a stateless bash command in the task container workdir (max 600 s). Use Python for all calculations and file generation.",
            ["command"],
            command={"type": "string", "description": "Shell command to execute."},
            timeout_sec={"type": "integer", "description": "Timeout in seconds (1-600, default 120)."},
        ),
        _tool_def(
            "read_file",
            "Read a UTF-8 text file from the task container (rejects binary files like PDF/XLSX/ZIP/PNG).",
            ["path"],
            path={"type": "string", "description": "Absolute or workdir-relative file path."},
            max_chars={"type": "integer", "description": "Max characters to return (default 18000)."},
        ),
        _tool_def(
            "write_file",
            "Write UTF-8 text to a file in the task container (auto-creates parent dirs).",
            ["path", "content"],
            path={"type": "string", "description": "Target file path."},
            content={"type": "string", "description": "UTF-8 file content."},
            append={"type": "boolean", "description": "Append instead of overwrite (default false)."},
        ),
        _tool_def(
            "register_constraint",
            "Add or update a source-traced hard or soft engineering constraint in constraints.json (enforces Eq. 1 G=1 gate).",
            ["id", "kind", "description", "source_file"],
            id={"type": "string", "description": "Unique constraint ID (e.g. 'NEC-215-VD')."},
            kind={"type": "string", "enum": ["hard", "soft"]},
            description={"type": "string", "description": "Clear engineering requirement."},
            source_file={"type": "string", "description": "Governing source filename."},
            clause_or_page={"type": "string", "description": "Section, clause, sheet, or page citation."},
            threshold={"type": "string", "description": "Numeric limit or acceptance criterion."},
            units={"type": "string", "description": "Physical units (SI/IP)."},
            tolerance={"type": "string", "description": "Allowed tolerance if any."},
            status={"type": "string", "enum": ["pending", "pass", "fail"]},
            measured_value={"type": "string", "description": "Computed/verified value."},
            evidence={"type": "string", "description": "Verification script or output reference."},
        ),
        _tool_def(
            "update_constraint",
            "Update verification status and measured evidence of an existing constraint in constraints.json.",
            ["id", "status"],
            id={"type": "string"},
            status={"type": "string", "enum": ["pending", "pass", "fail"]},
            measured_value={"type": "string"},
            evidence={"type": "string"},
        ),
        _tool_def(
            "register_deliverable",
            "Register an expected deliverable path and format (rejects unsupported .odt/.ods/.odp).",
            ["path"],
            path={"type": "string", "description": "Exact deliverable path inside task container."},
            format={"type": "string", "description": "Expected format (zip, docx, xlsx, ifc, py, pdf, csv, json, md)."},
            notes={"type": "string"},
        ),
        _tool_def(
            "snapshot_feasible",
            "Atomically snapshot verified-feasible deliverables to /tmp/ple_best_feasible before optimizing objective.",
            ["objective_value"],
            objective_value={"type": "number", "description": "Current objective value (e.g. total cost or cable length)."},
            objective_name={"type": "string", "description": "Name of objective metric."},
            direction={"type": "string", "enum": ["min", "max"]},
        ),
        _tool_def(
            "inspect_dxf",
            "Vector-first DXF inspection: extracts extents/bbox, layers, dimensions, polyline lengths, text callouts, and block attributes.",
            ["path"],
            path={"type": "string"},
        ),
        _tool_def(
            "inspect_pdf",
            "Vector-first PDF text, table, and scanned-page inspection with pagination before rendering pixels.",
            ["path"],
            path={"type": "string"},
            start_page={"type": "integer", "description": "1-based start page (default 1)."},
            end_page={"type": "integer", "description": "1-based inclusive end page (optional)."},
            max_pages={"type": "integer", "description": "Max pages from start_page if end_page omitted (default 15)."},
        ),
        _tool_def(
            "validate_ifc",
            "Run mandatory IFC4 validation with `express_rules=True` and list property sets (e.g., DCD_Networks).",
            ["path"],
            path={"type": "string"},
        ),
        _tool_def(
            "view_image",
            "Attach a PNG/JPG image (or cropped PDF page) for visual inspection with automatic PIL downscaling and rolling image eviction.",
            ["path"],
            path={"type": "string", "description": "Path to PNG/JPG image or PDF inside task container."},
            label={"type": "string", "description": "Short label for eviction tracking."},
            pdf_page={"type": "integer", "description": "1-based page number if `path` is a PDF."},
            dpi={"type": "integer", "description": "Render DPI for PDFs (default 200)."},
            crop_box={
                "type": "array",
                "items": {"type": "number"},
                "description": "Optional normalized [x0, y0, x1, y1] ROI in 0..1 for high-DPI PDF crop.",
            },
        ),
    ]

    if has_mcp:
        tools.extend(
            [
                _tool_def(
                    "mcp_find",
                    "Search the lazy MCP tool index by keyword without bloating context.",
                    ["query"],
                    query={"type": "string", "description": "Keywords to search tool names and descriptions."},
                    server={"type": "string", "description": "Optional MCP server name filter."},
                    limit={"type": "integer", "description": "Max results (default 15)."},
                ),
                _tool_def(
                    "mcp_schema",
                    "Fetch the exact JSON inputSchema for one MCP tool on demand.",
                    ["server", "tool_name"],
                    server={"type": "string"},
                    tool_name={"type": "string"},
                ),
                _tool_def(
                    "mcp_call",
                    "Invoke an MCP tool over the WebSocket HTTP proxy.",
                    ["server", "tool_name"],
                    server={"type": "string"},
                    tool_name={"type": "string"},
                    arguments={"type": "object", "description": "JSON arguments matching mcp_schema."},
                ),
            ]
        )
    return tools


@dataclasses.dataclass
class EngineConfig:
    tmp_dir: str = "/tmp/ple_harness"
    max_turns: int = 180
    max_verify_retries: int = 4
    verify_required: bool = True
    compact_at_tokens: int = DEFAULT_COMPACT_AT_TOKENS
    keep_recent_turns: int = DEFAULT_KEEP_RECENT_TURNS
    max_active_images: int = DEFAULT_MAX_ACTIVE_IMAGES
    max_image_bytes: int = DEFAULT_MAX_IMAGE_BYTES
    verifier_max_tokens: int = 16384
    verifier_reasoning_effort: str | None = None
    overlay_dir: str = ""

    @classmethod
    def from_env(cls, overlay: HarnessOverlay | None = None) -> EngineConfig:
        ver_eff = resolve_verifier_reasoning_effort(
            is_qwen4=is_qwen4_model(
                os.environ.get("MODEL_NAME", ""),
                os.environ.get("MODEL_API", ""),
            )
        )
        cfg = cls(
            tmp_dir=os.environ.get("PLE_TMP_DIR", "/tmp/ple_harness"),
            max_turns=int(os.environ.get("PLE_MAX_TURNS", "180")),
            max_verify_retries=int(os.environ.get("PLE_MAX_VERIFY_RETRIES", "4")),
            verify_required=os.environ.get("PLE_VERIFY_REQUIRED", "1") != "0",
            compact_at_tokens=resolve_compact_at_tokens(),
            keep_recent_turns=int(os.environ.get("PLE_KEEP_RECENT_TURNS", str(DEFAULT_KEEP_RECENT_TURNS))),
            max_active_images=int(os.environ.get("PLE_MAX_ACTIVE_IMAGES", str(DEFAULT_MAX_ACTIVE_IMAGES))),
            max_image_bytes=int(os.environ.get("PLE_MAX_IMAGE_BYTES", str(DEFAULT_MAX_IMAGE_BYTES))),
            verifier_max_tokens=int(os.environ.get("PLE_VERIFIER_MAX_TOKENS", "16384")),
            verifier_reasoning_effort=ver_eff,
            overlay_dir=os.environ.get("PLE_HARNESS2_OVERLAY_DIR", "").strip(),
        )
        ov = overlay if overlay is not None else HarnessOverlay.load(cfg.overlay_dir or None)
        if ov.active:
            ov.apply_to_engine_config(cfg)
        return cfg


class PEEngine:
    """Executes the 6-phase PE state machine for a single PLE `Session`."""

    def __init__(
        self,
        session: Session,
        llm: LLMClient,
        config: EngineConfig | None = None,
        verifier: VerificationGate | None = None,
        overlay: HarnessOverlay | None = None,
    ):
        self.session = session
        self.llm = llm
        self.overlay = overlay if overlay is not None else HarnessOverlay.load(
            config.overlay_dir if config and config.overlay_dir else None
        )
        self.config = config or EngineConfig.from_env(overlay=self.overlay)
        if config is not None and self.overlay.active:
            self.overlay.apply_to_engine_config(self.config)

        self.verifier = verifier or VerificationGate(
            llm=llm,
            max_tokens=self.config.verifier_max_tokens,
            reasoning_effort=self.config.verifier_reasoning_effort,
        )

        safe_sid = "".join(c if c.isalnum() or c in "-_" else "_" for c in (session.session_id or "task"))[:48]
        base_tmp = pathlib.Path(self.config.tmp_dir)
        try:
            base_tmp.mkdir(parents=True, exist_ok=True)
        except OSError:
            base_tmp = pathlib.Path(tempfile.gettempdir()) / "ple_harness"
            base_tmp.mkdir(parents=True, exist_ok=True)

        self.state_dir = base_tmp / safe_sid
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir = self.state_dir / "logs"
        self.logs_dir.mkdir(parents=True, exist_ok=True)

        self.phase: Phase = Phase.TRIAGE
        self.triage: TriageResult = classify_task(
            session.instruction,
            workdir=session.workdir,
            mcp_servers=session.mcp_servers,
        )
        self.mcp = LazyMCPRegistry(session)
        self.register = ConstraintRegister(
            self.state_dir,
            require_hard_constraints=(self.triage.family in (FAMILY_A, FAMILY_B)),
        )
        self.snapshots = AtomicSnapshotManager()
        self.mcp_actions_log: list[str] = []
        self.verify_attempts = 0
        self.last_prompt_tokens = 0
        self.total_turns = 0

        sys_prompt = PREFIX_SYSTEM_PROMPT
        ov_sys = self.overlay.system_prompt_addendum()
        if ov_sys:
            sys_prompt = f"{PREFIX_SYSTEM_PROMPT}\n\n{ov_sys}"

        self.context = ContextManager(
            system_prompt=sys_prompt,
            task_instruction=session.instruction,
            max_active_images=self.config.max_active_images,
            max_image_bytes=self.config.max_image_bytes,
            compact_at_tokens=self.config.compact_at_tokens,
            keep_recent_turns=self.config.keep_recent_turns,
        )
        self.tools = build_tool_definitions(has_mcp=self.triage.has_mcp)

    async def _run_phase_1_and_2(self) -> None:
        """Runs deterministic workspace triage & lazy MCP discovery in parallel."""
        self.phase = Phase.TRIAGE
        for p in self.triage.detected_deliverable_paths:
            try:
                self.register.register_deliverable(p, notes="auto-detected from prompt")
            except ValueError:
                pass
        if self.triage.detected_dates:
            self.register.cutoff_date = self.triage.detected_dates[0]
            self.register.save()

        # Materialize Harness² c6 custom helper scripts into task container `/tmp/ple_harness_c6/`
        if self.overlay.c6_scripts:
            for sname, sbody in self.overlay.c6_scripts.items():
                try:
                    await self.session.write_file(f"/tmp/ple_harness_c6/{sname}", sbody)
                except Exception:  # noqa: BLE001
                    pass

        corpus_task = asyncio.create_task(
            self.session.exec(build_corpus_discovery_command(self.session.workdir), timeout_sec=60)
        )
        self.phase = Phase.MCP_DISCOVERY
        mcp_task = asyncio.create_task(self.mcp.discover_all())

        corpus_out = ""
        try:
            res = await corpus_task
            corpus_out = truncate_tool_output(str(res.get("output") or ""), max_chars=8000)
        except (TaskError, Exception) as exc:  # noqa: BLE001
            corpus_out = f"(corpus scan skipped: {exc})"

        try:
            await mcp_task
        except Exception as exc:  # noqa: BLE001
            await self.session.log(f"[phase2] MCP discovery warning: {exc}")

        bootstrap_parts = [
            self.triage.to_markdown(),
        ]
        # Selective domain skills: inject ONLY the 1 matching family + 1 matching discipline skill!
        _, skills_md = load_selected_skills(self.triage.family, self.triage.discipline)
        if skills_md:
            bootstrap_parts.append(f"### Selective Domain Playbooks\n{skills_md}")

        ov_boot = self.overlay.bootstrap_addendum(selected_skill_names=self.triage.selected_skills)
        if ov_boot:
            bootstrap_parts.append(ov_boot)

        bootstrap_parts.append(
            f"### Workspace Corpus & Revision Discovery (`workdir={self.session.workdir}`)\n```json\n{corpus_out}\n```"
        )
        if self.triage.has_mcp:
            bootstrap_parts.append(f"### Phase 2 Lazy MCP Index\n{self.mcp.compact_catalog_summary()}")

        # Merge Phase 1 bootstrap into the initial user message so Turn 1 is strictly `[system, user]`
        # (prevents `[system, user, user]` HTTP 400 on strict Qwen4/GLM Jinja templates & Anthropic).
        self.context.set_bootstrap_appendix("\n\n".join(bootstrap_parts))
        self.phase = Phase.CONSTRAINTS

    def _build_compaction_summary(self) -> str:
        return "\n\n".join(
            [
                f"Current Phase: {self.phase.value} | Turn: {self.total_turns}",
                self.triage.to_markdown(),
                self.register.compact_markdown(),
                f"MCP actions executed ({len(self.mcp_actions_log)}): "
                + "; ".join(self.mcp_actions_log[-10:]),
            ]
        )

    async def _execute_tool_call(self, tc: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
        """Executes a single tool call and returns `(tool_result_text, optional_image_payload)`."""
        fn = tc.get("function") or {}
        name = str(fn.get("name") or "")
        raw_args = fn.get("arguments") or "{}"
        try:
            args = _parse_tool_arguments(raw_args)
        except ValueError as exc:
            return json.dumps({"ok": False, "error": f"Invalid JSON arguments: {exc}"}), None

        try:
            if name == "bash":
                req_timeout = int(args.get("timeout_sec") or 120)
                rem = self.session.time_left()
                if rem is not None:
                    req_timeout = max(5, min(req_timeout, int(rem - 5)))
                res = await self.session.exec(
                    str(args.get("command") or ""),
                    timeout_sec=req_timeout,
                )
                raw_out = str(res.get("output") or "")
                log_path = ""
                if len(raw_out) > 18_000:
                    lp = self.logs_dir / f"turn_{self.total_turns}_{uuid.uuid4().hex[:6]}.log"
                    try:
                        lp.write_text(raw_out, encoding="utf-8", errors="replace")
                        log_path = str(lp)
                    except OSError:
                        log_path = ""
                out = truncate_tool_output(raw_out, log_path=log_path)
                payload = {
                    "ok": True,
                    "exit_code": res.get("exit_code"),
                    "timed_out": res.get("timed_out", False),
                    "truncated": bool(res.get("truncated", False) or len(raw_out) > 18_000),
                    "output": out,
                }
                return json.dumps(payload, ensure_ascii=False), None

            if name == "read_file":
                fpath = str(args.get("path") or "")
                ext = pathlib.Path(fpath).suffix.lower()
                if ext in BINARY_FILE_EXTS:
                    hint = (
                        "Use `inspect_pdf` or `view_image` for PDFs/images, or `bash` with Python "
                        "(openpyxl/python-docx/zipfile/ifcopenshell) for binary office/CAD/archive files."
                    )
                    return json.dumps(
                        {"ok": False, "binary": True, "error": f"Refusing to decode binary file '{fpath}' ({ext}) as UTF-8. {hint}"},
                        ensure_ascii=False,
                    ), None
                if hasattr(self.session, "read_file_info"):
                    data, proto_trunc, reported_size = await self.session.read_file_info(fpath)
                else:
                    data = await self.session.read_file(fpath)
                    proto_trunc = False
                    reported_size = len(data)
                if b"\x00" in data[:4096]:
                    return json.dumps(
                        {
                            "ok": False,
                            "binary": True,
                            "size": reported_size,
                            "error": f"File '{fpath}' appears to be binary (contains NUL bytes). Inspect via `bash`/Python instead.",
                        },
                        ensure_ascii=False,
                    ), None
                max_c = int(args.get("max_chars") or 18000)
                decoded = data.decode("utf-8", errors="replace")
                text = truncate_tool_output(decoded, max_chars=max_c)
                return json.dumps(
                    {
                        "ok": True,
                        "size": reported_size,
                        "truncated": bool(proto_trunc or len(decoded) > max_c),
                        "content": text,
                    },
                    ensure_ascii=False,
                ), None

            if name == "write_file":
                nbytes = await self.session.write_file(
                    str(args.get("path") or ""),
                    str(args.get("content") or ""),
                    append=bool(args.get("append", False)),
                )
                self.phase = Phase.DRAFT_AND_OPTIMIZE
                return json.dumps({"ok": True, "bytes_written": nbytes}), None

            if name == "register_constraint":
                item = self.register.upsert_constraint(args)
                return json.dumps({"ok": True, "constraint": item.to_dict(), "summary": self.register.summary()}), None

            if name == "update_constraint":
                item = self.register.update_status(
                    str(args["id"]),
                    str(args["status"]),
                    measured_value=str(args.get("measured_value") or ""),
                    evidence=str(args.get("evidence") or ""),
                )
                return json.dumps({"ok": True, "constraint": item.to_dict(), "summary": self.register.summary()}), None

            if name == "register_deliverable":
                spec = self.register.register_deliverable(
                    str(args["path"]),
                    fmt=str(args.get("format") or ""),
                    notes=str(args.get("notes") or ""),
                )
                return json.dumps({"ok": True, "deliverable": spec.to_dict()}), None

            if name == "snapshot_feasible":
                if args.get("objective_name"):
                    self.register.objective_name = str(args["objective_name"])
                if args.get("direction") in ("min", "max"):
                    self.register.objective_direction = str(args["direction"])
                obj_val = float(args["objective_value"])
                if self.register.hard_gate_g() != 1:
                    return json.dumps({
                        "ok": False,
                        "error": "Cannot snapshot feasible state while G=0; satisfy all hard constraints first.",
                        "summary": self.register.summary(),
                    }), None
                if not self.register.is_better_objective(obj_val):
                    return json.dumps({
                        "ok": False,
                        "error": f"Objective {obj_val} does not improve over best feasible {self.register.best_feasible_objective}.",
                    }), None
                ok = await self.snapshots.snapshot(self.session, list(self.register.deliverables.keys()))
                if ok:
                    self.register.record_feasible_snapshot(self.snapshots.snapshot_root, obj_val)
                return json.dumps({"ok": ok, "summary": self.register.summary()}), None

            if name == "inspect_dxf":
                res = await self.session.exec(build_dxf_inspect_cmd(str(args["path"])), timeout_sec=90)
                return truncate_tool_output(str(res.get("output") or "")), None

            if name == "inspect_pdf":
                end_p = int(args["end_page"]) if args.get("end_page") is not None else None
                res = await self.session.exec(
                    build_pdf_inspect_cmd(
                        str(args["path"]),
                        max_pages=int(args.get("max_pages") or 15),
                        start_page=int(args.get("start_page") or 1),
                        end_page=end_p,
                    ),
                    timeout_sec=90,
                )
                return truncate_tool_output(str(res.get("output") or "")), None

            if name == "validate_ifc":
                res = await self.session.exec(build_ifc_validate_cmd(str(args["path"])), timeout_sec=120)
                return truncate_tool_output(str(res.get("output") or "")), None

            if name == "view_image":
                img_path = str(args["path"])
                label = str(args.get("label") or pathlib.Path(img_path).name)
                uid = uuid.uuid4().hex[:12]
                if img_path.lower().endswith(".pdf"):
                    crop_out = f"/tmp/ple_pdf_view_{uid}.png"
                    await self.session.exec(
                        build_pdf_crop_cmd(
                            img_path,
                            page_1based=int(args.get("pdf_page") or 1),
                            dpi=int(args.get("dpi") or 200),
                            crop_box=args.get("crop_box"),
                            out_path=crop_out,
                        ),
                        timeout_sec=90,
                    )
                    img_path = crop_out
                # Downscale oversized PNG/JPG (> 2 MB) via PIL before base64 transfer
                prep_out = f"/tmp/ple_img_cap_{uid}.jpg"
                prep_res = await self.session.exec(
                    build_image_prepare_cmd(img_path, prep_out, max_bytes=2_000_000),
                    timeout_sec=60,
                )
                mime = "image/jpeg" if img_path.lower().endswith((".jpg", ".jpeg")) else "image/png"
                try:
                    prep_info = json.loads(str(prep_res.get("output") or "").strip())
                    if isinstance(prep_info, dict) and prep_info.get("ok") and prep_info.get("path"):
                        img_path = str(prep_info["path"])
                        if prep_info.get("mime"):
                            mime = str(prep_info["mime"])
                except ValueError:
                    pass
                raw = await self.session.read_file(img_path)
                return json.dumps({"ok": True, "label": label, "bytes": len(raw)}), {
                    "bytes": raw,
                    "mime": mime,
                    "label": label,
                }

            if name == "mcp_find":
                hits = self.mcp.mcp_find(
                    query=str(args.get("query") or ""),
                    server=args.get("server"),
                    limit=int(args.get("limit") or 15),
                )
                return json.dumps({"ok": True, "results": hits}, ensure_ascii=False), None

            if name == "mcp_schema":
                schema = self.mcp.mcp_schema(str(args.get("server") or ""), str(args.get("tool_name") or ""))
                return json.dumps(schema, ensure_ascii=False), None

            if name == "mcp_call":
                srv = str(args.get("server") or "")
                tname = str(args.get("tool_name") or "")
                call_args = args.get("arguments") if isinstance(args.get("arguments"), dict) else {}
                res = await self.mcp.mcp_call(srv, tname, call_args)
                self.mcp_actions_log.append(f"{srv}.{tname} -> ok={res.get('ok')}")
                if isinstance(res.get("output"), str):
                    res["output"] = truncate_tool_output(res["output"])
                return json.dumps(res, ensure_ascii=False), None

            return json.dumps({"ok": False, "error": f"Unknown tool: {name}"}), None

        except Cancelled:
            raise
        except Exception as exc:  # noqa: BLE001
            return json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}), None

    def _synthesize_fallback_summary(self, candidate: str = "") -> str:
        """Guarantees a structured, rubric-aligned `final_message` even on timeout/cancel."""
        if candidate and candidate.strip():
            return candidate.strip()
        s = self.register.summary()
        lines = [
            "## Deliverable & Verification Summary",
            f"- Task family: `{self.triage.family}` | Discipline: `{self.triage.discipline}` | Final phase: `{self.phase.value}`",
            f"- Constraint register: G={s['G']}, p={s['p']:.2%} ({s['hard_pass']}/{s['hard_total']} hard pass)",
        ]
        if self.register.deliverables:
            lines.append("- Deliverables:")
            for p, d in sorted(self.register.deliverables.items()):
                lines.append(f"  - `{p}` ({d.format or 'file'})")
        if self.mcp_actions_log:
            lines.append("- Live MCP actions executed:")
            for act in self.mcp_actions_log[-15:]:
                lines.append(f"  - {act}")
        return "\n".join(lines)

    async def run(self) -> str:
        """Runs the full 6-phase loop until verified `done` or graceful time-budget exit."""
        await self._run_phase_1_and_2()
        opt_frozen = False

        for turn in range(1, self.config.max_turns + 1):
            if self.session.cancelled.is_set():
                break
            self.total_turns = turn

            rem = self.session.time_left()
            if rem is not None and rem <= FINALIZE_MARGIN_SEC:
                self.phase = Phase.FINAL_SYNTHESIS
                if self.snapshots.has_snapshot and self.register.hard_gate_g() != 1:
                    await self.snapshots.rollback(self.session)
                self.session.final_message = self._synthesize_fallback_summary(self.session.final_message)
                return self.session.final_message

            if rem is not None and rem <= FREEZE_OPT_MARGIN_SEC and not opt_frozen:
                opt_frozen = True
                if self.snapshots.has_snapshot and self.register.hard_gate_g() != 1:
                    await self.snapshots.rollback(self.session)
                self.context.append(
                    {
                        "role": "user",
                        "content": (
                            f"[TIME GUARDRAIL: {int(rem // 60)} min remaining] Stop optimization now. "
                            "Finalize deliverables, ensure G=1, and present your rubric-aligned final summary."
                        ),
                    }
                )

            if self.context.needs_compaction(self.last_prompt_tokens):
                self.context.compact(self._build_compaction_summary())
                await self.session.log(f"[context] milestone compaction #{self.context.compaction_count}")

            try:
                resp = await self.llm.chat_stream(
                    messages=self.context.api_messages(),
                    tools=self.tools,
                )
            except ContextLengthError:
                self.context.force_compact(self._build_compaction_summary())
                await self.session.log(
                    f"[context] emergency force_compact #{self.context.compaction_count} after ContextLengthError"
                )
                try:
                    resp = await self.llm.chat_stream(
                        messages=self.context.api_messages(),
                        tools=self.tools,
                    )
                except (ContextLengthError, LLMError) as retry_exc:
                    await self.session.log(f"[llm-error] turn {turn} retry failed: {retry_exc}")
                    break
            except LLMError as exc:
                await self.session.log(f"[llm-error] turn {turn}: {exc}")
                break

            self.last_prompt_tokens = resp.usage.input_tokens
            await self.session.usage(
                model=resp.model or self.llm.config.model_name,
                input_tokens=resp.usage.input_tokens,
                output_tokens=resp.usage.output_tokens,
                cache_read_tokens=resp.usage.cache_read_tokens,
            )

            self.context.append(resp.to_message())

            # If the model wants to finish (no tool calls), run Phase 5 Independent Verification Gate!
            if not resp.tool_calls:
                candidate_final = resp.content.strip()
                if candidate_final:
                    self.session.final_message = candidate_final

                must_verify = (
                    self.config.verify_required
                    and self.verify_attempts < self.config.max_verify_retries
                    and (rem is None or rem > FINALIZE_MARGIN_SEC)
                )
                if must_verify:
                    self.phase = Phase.VERIFICATION_GATE
                    self.verify_attempts += 1
                    report = await self.verifier.verify(
                        session=self.session,
                        register=self.register,
                        triage=self.triage,
                        proposed_final_message=candidate_final,
                        mcp_actions_log=self.mcp_actions_log,
                    )
                    await self.session.log(
                        f"[verify-gate] attempt={self.verify_attempts} passed={report.passed} "
                        f"prog={report.programmatic_ok} G={report.g_gate_ok} llm={report.llm_verdict}"
                    )
                    if not report.passed:
                        # Block `done` and feed exact independent verification defects back to solver!
                        self.context.append(
                            {
                                "role": "user",
                                "content": (
                                    report.to_feedback()
                                    + "\n\nFix all blocking issues above, update constraints.json, and re-verify."
                                ),
                            }
                        )
                        self.phase = Phase.DRAFT_AND_OPTIMIZE
                        continue

                self.phase = Phase.FINAL_SYNTHESIS
                self.session.final_message = self._synthesize_fallback_summary(candidate_final)
                return self.session.final_message

            # Execute tool calls concurrently (bounded by Session's MAX_IN_FLIGHT=8 semaphore).
            results = await asyncio.gather(*(self._execute_tool_call(tc) for tc in resp.tool_calls))
            pending_images: list[dict[str, Any]] = []
            for tc, (res_text, img_payload) in zip(resp.tool_calls, results):
                self.context.append(
                    {
                        "role": "tool",
                        "tool_call_id": str(tc.get("id") or "call_0"),
                        "content": res_text,
                    }
                )
                if img_payload is not None:
                    pending_images.append(img_payload)

            if pending_images:
                self.context.add_images(pending_images)

        # Fallback if max_turns or cancel hit
        if self.snapshots.has_snapshot and self.register.hard_gate_g() != 1:
            try:
                await self.snapshots.rollback(self.session)
            except Exception:  # noqa: BLE001
                pass
        self.phase = Phase.FINAL_SYNTHESIS
        self.session.final_message = self._synthesize_fallback_summary(self.session.final_message)
        return self.session.final_message
