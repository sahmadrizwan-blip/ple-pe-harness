"""Phase 5 Clean-Context Independent Verification Gate & Atomic Rollback.

Blocks `done` until an independent verification pass confirms:
1. Programmatic deliverable audit passes (ZIP integrity, CSV/JSON/XLSX formula
   errors, IFC4 `express_rules=True`, DXF geometry, no `.odt`/`.ods`/`.odp`).
2. Hard-Constraint Register satisfies Eq. 1's `G = 1` gate (0 failing/pending hard
   constraints).
3. Clean-context LLM verifier (which sees ONLY the verbatim task instruction,
   `constraints.json`, programmatic audit results, and deliverable list — NOT
   the solver's biased chain of thought) returns `verdict == "PASS"`.

Also provides atomic snapshot & rollback of verified-feasible deliverables in
`/tmp/ple_best_feasible` inside the task container during Phase 5 optimization.
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
from typing import Any, Sequence

from .constraints import ConstraintRegister
from .helpers import build_deliverable_audit_cmd, parse_sentinel_json
from .llm_client import LLMClient, is_qwen4_model, sanitize_qwen4_reasoning_effort
from .protocol import Session
from .triage import FAMILY_A, FAMILY_B, TriageResult

VERIFIER_SYSTEM_PROMPT = """You are an independent Professional Engineer (PE) QA/QC Verifier.
You did NOT author the solution. Your job is to catch ANY missing deliverable, violated hard
constraint, unit error, superseded revision error, missing live MCP/database mutation, or
transcription mismatch before final submission.

Respond with a single strict JSON object ONLY:
{
  "verdict": "PASS" or "FAIL",
  "g_gate_ok": true or false,
  "issues": ["specific actionable defect 1", ...],
  "missing_mcp_actions": ["any unexecuted required MCP/DB action", ...],
  "rubric_checklist": ["key verified item 1", ...]
}
Be strict: return "FAIL" if ANY hard constraint is unverified/failed, if ANY required deliverable
is missing or malformed, or if a required live MCP action (close case, open work package, email)
was not confirmed."""


@dataclasses.dataclass
class VerificationReport:
    passed: bool
    programmatic_ok: bool
    g_gate_ok: bool
    llm_verdict: str
    issues: list[str] = dataclasses.field(default_factory=list)
    missing_mcp_actions: list[str] = dataclasses.field(default_factory=list)
    programmatic_report: dict[str, Any] = dataclasses.field(default_factory=dict)

    def to_feedback(self) -> str:
        status = "PASS" if self.passed else "FAIL"
        lines = [
            f"=== INDEPENDENT VERIFICATION GATE: {status} ===",
            f"- Programmatic deliverable audit: {'OK' if self.programmatic_ok else 'FAILED'}",
            f"- Hard-constraint G=1 gate: {'OK' if self.g_gate_ok else 'FAILED'}",
            f"- Clean-context PE verifier verdict: {self.llm_verdict}",
        ]
        if self.issues:
            lines.append("- Blocking issues to fix before `done`:")
            for iss in self.issues:
                lines.append(f"  * {iss}")
        if self.missing_mcp_actions:
            lines.append("- Missing live MCP/DB actions:")
            for act in self.missing_mcp_actions:
                lines.append(f"  * {act}")
        return "\n".join(lines)


def _extract_json_object(text: str) -> dict[str, Any]:
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S).strip()
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict):
            return obj
    except ValueError:
        pass
    m = re.search(r"\{.*\}", raw, flags=re.S)
    if m:
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
    return {"verdict": "FAIL", "issues": ["Verifier returned non-JSON response: " + raw[:300]]}


class AtomicSnapshotManager:
    """Snapshots and restores verified-feasible deliverables inside the task container's `/tmp`."""

    def __init__(self, snapshot_root: str = "/tmp/ple_best_feasible"):
        self.snapshot_root = snapshot_root
        self.has_snapshot = False
        self.snapshotted_paths: list[str] = []

    async def snapshot(self, session: Session, deliverable_paths: Sequence[str]) -> bool:
        paths = [p for p in deliverable_paths if p]
        if not paths:
            return False
        script = f"""
import json, os, shutil
root = {self.snapshot_root!r}
paths = {json.dumps(paths)}
if os.path.isdir(root):
    for name in os.listdir(root):
        if name.startswith("item_"):
            fp = os.path.join(root, name)
            if os.path.isdir(fp) and not os.path.islink(fp):
                shutil.rmtree(fp, ignore_errors=True)
            else:
                try:
                    os.unlink(fp)
                except OSError:
                    pass
os.makedirs(root, exist_ok=True)
saved = []
for i, p in enumerate(paths):
    if os.path.islink(p):
        continue
    dst = os.path.join(root, f"item_{{i}}")
    if os.path.isfile(p):
        shutil.copy2(p, dst)
        saved.append({{"src": p, "dst": dst, "is_dir": False}})
    elif os.path.isdir(p):
        shutil.copytree(p, dst, dirs_exist_ok=True)
        saved.append({{"src": p, "dst": dst, "is_dir": True}})
with open(os.path.join(root, "manifest.json"), "w", encoding="utf-8") as fh:
    json.dump(saved, fh)
print(json.dumps({{"ok": True, "count": len(saved)}}))
"""
        res = await session.exec(f"python3 - <<'PY'\n{script.strip()}\nPY", timeout_sec=60)
        if res.get("exit_code") == 0:
            self.has_snapshot = True
            self.snapshotted_paths = list(paths)
            return True
        return False

    async def rollback(self, session: Session) -> bool:
        if not self.has_snapshot:
            return False
        script = f"""
import json, os, shutil
root = {self.snapshot_root!r}
mf = os.path.join(root, "manifest.json")
if not os.path.isfile(mf):
    print(json.dumps({{"ok": False, "error": "no manifest"}}))
    raise SystemExit(1)
items = json.load(open(mf, encoding="utf-8"))
restored = 0
for it in items:
    os.makedirs(os.path.dirname(it["src"]) or ".", exist_ok=True)
    if it.get("is_dir"):
        if os.path.isdir(it["src"]):
            shutil.rmtree(it["src"], ignore_errors=True)
        shutil.copytree(it["dst"], it["src"])
    else:
        shutil.copy2(it["dst"], it["src"])
    restored += 1
print(json.dumps({{"ok": True, "restored": restored}}))
"""
        res = await session.exec(f"python3 - <<'PY'\n{script.strip()}\nPY", timeout_sec=60)
        return res.get("exit_code") == 0


_UNSET: Any = object()


def _llm_is_qwen4(llm: Any) -> bool:
    cfg = getattr(llm, "config", None)
    if cfg is None:
        return False
    if getattr(cfg, "is_qwen4", False):
        return True
    return is_qwen4_model(
        str(getattr(cfg, "model_name", "") or ""),
        str(getattr(cfg, "model_api", "") or ""),
    )


def resolve_verifier_reasoning_effort(
    explicit: str | None = _UNSET,
    *,
    is_qwen4: bool = False,
) -> str | None:
    """Resolves `reasoning_effort` for clean-context verifier JSON calls.

    Respects `PLE_VERIFY_REASONING_EFFORT` (falling back to legacy
    `PLE_VERIFIER_REASONING_EFFORT`), defaulting to `None` (omitted) so thinking
    tokens never starve JSON output or trigger Qwen4 Jinja HTTP 500.
    Never returns `"medium"` (or any unsupported effort) for Qwen4 models.
    """
    if explicit is _UNSET:
        raw = os.environ.get("PLE_VERIFY_REASONING_EFFORT")
        if raw is None or not raw.strip():
            raw = os.environ.get("PLE_VERIFIER_REASONING_EFFORT", "")
    elif explicit is None:
        return None
    else:
        raw = str(explicit)

    val = raw.strip().lower()
    if not val or val in ("none", "disabled"):
        return None
    if is_qwen4:
        return sanitize_qwen4_reasoning_effort(val)
    if val == "off":
        return None
    return val


class VerificationGate:
    """Orchestrates independent programmatic + clean-context LLM verification."""

    def __init__(
        self,
        llm: LLMClient | None = None,
        max_tokens: int = 16384,
        reasoning_effort: str | None = _UNSET,
    ):
        self.llm = llm
        self.max_tokens = max(1024, int(max_tokens))
        self.reasoning_effort = resolve_verifier_reasoning_effort(
            reasoning_effort,
            is_qwen4=_llm_is_qwen4(llm),
        )

    async def verify(
        self,
        session: Session,
        register: ConstraintRegister,
        triage: TriageResult,
        proposed_final_message: str = "",
        mcp_actions_log: list[str] | None = None,
        run_llm_check: bool = True,
    ) -> VerificationReport:
        issues: list[str] = []
        missing_mcp: list[str] = []

        # 1. Programmatic deliverable audit inside task container
        # Prefer explicitly registered deliverables; fall back to filtered triage candidates only if none registered.
        deliverable_paths = sorted(register.deliverables.keys()) if register.deliverables else sorted(triage.detected_deliverable_paths)
        prog_report: dict[str, Any] = {"ok": True, "files": [], "errors": []}
        if deliverable_paths:
            cmd = build_deliverable_audit_cmd(
                deliverable_paths,
                smoke_run_solution_py=(triage.family == FAMILY_B),
            )
            res = await session.exec(cmd, timeout_sec=180)
            out = (res.get("output") or "").strip()
            try:
                prog_report = parse_sentinel_json(out)
            except ValueError:
                prog_report = {"ok": False, "errors": [f"Audit output was not JSON: {out[:300]}"]}
            if not prog_report.get("ok", False):
                issues.extend(str(e) for e in prog_report.get("errors", []))
        programmatic_ok = bool(prog_report.get("ok", True))

        # 2. Hard-constraint register G=1 gate (Family A/B require >=1 registered hard constraint)
        require_hard = triage.family in (FAMILY_A, FAMILY_B)
        g_val = register.hard_gate_g(require_non_empty=require_hard)
        g_gate_ok = g_val == 1
        if not g_gate_ok:
            if require_hard and not register.hard_constraints():
                issues.append(
                    "No hard constraints registered in constraints.json (Family A/B requires >=1 verified hard constraint for G=1)."
                )
            for item in register.failing_or_pending_hard():
                issues.append(
                    f"Hard constraint [{item.id}] is '{item.status}': {item.description} "
                    f"(source: {item.source_file} {item.clause_or_page}, limit: {item.threshold} {item.units})"
                )

        # 3. Clean-context independent LLM verification pass
        llm_verdict = "SKIPPED"
        if run_llm_check and self.llm is not None:
            verifier_user = (
                f"## Original Task Instruction\n{session.instruction}\n\n"
                f"## Task Family & Triage\n{triage.to_markdown()}\n\n"
                f"## Constraint Register\n{register.compact_markdown()}\n\n"
                f"## Programmatic Deliverable Audit\n```json\n{json.dumps(prog_report, indent=2)[:8000]}\n```\n\n"
                f"## Recorded Live MCP Actions\n{json.dumps(mcp_actions_log or [], indent=2)}\n\n"
                f"## Proposed Final Message\n{proposed_final_message[:8000]}\n"
            )
            try:
                eff = resolve_verifier_reasoning_effort(
                    self.reasoning_effort,
                    is_qwen4=_llm_is_qwen4(self.llm),
                )
                # Explicitly pass reasoning_effort=None (omitted by default) or sanitized
                # PLE_VERIFY_REASONING_EFFORT + generous max_tokens so thinking tokens never
                # starve the JSON verdict or trigger Qwen4 Jinja HTTP 500.
                resp = await self.llm.chat_stream(
                    messages=[
                        {"role": "system", "content": VERIFIER_SYSTEM_PROMPT},
                        {"role": "user", "content": verifier_user},
                    ],
                    tools=None,
                    reasoning_effort=eff,
                    max_tokens=self.max_tokens,
                )
                parsed = _extract_json_object(resp.content)
                llm_verdict = str(parsed.get("verdict") or "FAIL").upper()
                for iss in parsed.get("issues") or []:
                    if isinstance(iss, str) and iss.strip() and iss not in issues:
                        issues.append(iss.strip())
                for act in parsed.get("missing_mcp_actions") or []:
                    if isinstance(act, str) and act.strip():
                        missing_mcp.append(act.strip())
                if parsed.get("g_gate_ok") is False:
                    g_gate_ok = False
            except Exception as exc:  # noqa: BLE001
                llm_verdict = "ERROR"
                issues.append(f"Verifier LLM call failed ({type(exc).__name__}: {exc})")
        elif not run_llm_check:
            llm_verdict = "PASS" if (programmatic_ok and g_gate_ok) else "FAIL"

        passed = programmatic_ok and g_gate_ok and (llm_verdict == "PASS") and not missing_mcp
        return VerificationReport(
            passed=passed,
            programmatic_ok=programmatic_ok,
            g_gate_ok=g_gate_ok,
            llm_verdict=llm_verdict,
            issues=issues,
            missing_mcp_actions=missing_mcp,
            programmatic_report=prog_report,
        )
