"""Tests for Phase 1 auto-triage, Phase 5 Clean-Context Verification Gate, and full 6-phase PEEngine."""

from __future__ import annotations

import asyncio
import json
import pathlib
from typing import Any

import pytest

from harness.constraints import ConstraintRegister
from harness.engine import EngineConfig, PEEngine, Phase
from harness.llm_client import LLMResponse, LLMUsage, ModelConfig
from harness.triage import FAMILY_A, FAMILY_B, FAMILY_C, FAMILY_D, classify_task
from harness.verifier_gate import VerificationGate


def test_auto_triage_all_four_families() -> None:
    t_a = classify_task(
        "Complete the LV cable sizing package and write /filesystem/lv/output/submission.zip with constraint register.",
        workdir="/filesystem",
        mcp_servers=[],
    )
    assert t_a.family == FAMILY_A
    assert t_a.final_message_graded is False
    assert "/filesystem/lv/output/submission.zip" in t_a.detected_deliverable_paths

    t_b = classify_task(
        "Write /app/output/solution.py to generate a clash-free IFC4 model for the 128-cabinet data hall MEP routing.",
        workdir="/app",
        mcp_servers=[],
    )
    assert t_b.family == FAMILY_B

    t_c = classify_task(
        "Review furnace test data in /app/files/ and write Section 7 validation memo as /app/files/memo.docx.",
        workdir="/app/files",
        mcp_servers=[],
    )
    assert t_c.family == FAMILY_C
    assert t_c.final_message_graded is True

    t_d = classify_task(
        "Advise SOC as of 08/04/2025 on Corwyn PV PTO and open a work package for blockers.",
        workdir="/filesystem",
        mcp_servers=[{"name": "openproject", "url": "http://127.0.0.1:8000/mcp/"}],
    )
    assert t_d.family == FAMILY_D
    assert t_d.db_mutation_likely is True
    assert "08/04/2025" in t_d.detected_dates


class MockSession:
    """In-memory Session mock for testing PEEngine and VerificationGate end-to-end."""

    def __init__(self, instruction: str, workdir: str = "/app", mcp_servers: list[dict] | None = None):
        self.session_id = "unit-test-session"
        self.instruction = instruction
        self.workdir = workdir
        self.mcp_servers = mcp_servers or []
        self.cancelled = asyncio.Event()
        self.final_message = ""
        self.files: dict[str, bytes] = {}
        self.logs: list[str] = []
        self.usages: list[dict[str, Any]] = []
        self.audit_ok = False

    def time_left(self) -> float | None:
        return 3600.0

    async def exec(self, command: str, timeout_sec: int = 120) -> dict[str, Any]:
        if "FORBIDDEN" in command and "EXCEL_ERRS" in command:
            if self.audit_ok:
                out = json.dumps({"ok": True, "files": [{"path": "/app/output/submission.zip", "exists": True, "size": 1024}], "errors": []})
            else:
                out = json.dumps({"ok": False, "files": [], "errors": ["Missing required deliverable: /app/output/submission.zip"]})
            return {"ok": True, "exit_code": 0, "output": out, "truncated": False, "timed_out": False}
        if "revision_flagged" in command:
            out = json.dumps({"workdir": self.workdir, "total_files": 5, "by_ext": {".pdf": 3, ".xlsx": 2}, "emails": [], "revision_flagged": []})
            return {"ok": True, "exit_code": 0, "output": out, "truncated": False, "timed_out": False}
        return {"ok": True, "exit_code": 0, "output": "ok", "truncated": False, "timed_out": False}

    async def read_file(self, path: str) -> bytes:
        return self.files.get(path, b"")

    async def write_file(self, path: str, content: bytes | str, append: bool = False) -> int:
        data = content.encode("utf-8") if isinstance(content, str) else content
        self.files[path] = (self.files.get(path, b"") + data) if append else data
        if path == "/app/output/submission.zip":
            self.audit_ok = True
        return len(data)

    async def log(self, text: str) -> None:
        self.logs.append(text)

    async def usage(self, model: str, input_tokens: int = 0, output_tokens: int = 0, cache_read_tokens: int = 0) -> None:
        self.usages.append({"model": model, "in": input_tokens, "out": output_tokens, "cache": cache_read_tokens})


class ScriptedLLM:
    """Deterministic scripted LLM simulating solver + clean-context verifier turns."""

    def __init__(self) -> None:
        self.config = ModelConfig(
            model_api="google-cloud/gemini-4-neon",
            model_name="gemini-4-neon",
            base_url="https://mock.local/v1",
            api_key="none",
            max_tokens=32000,
            reasoning_effort="high",
            is_claude=False,
            is_gemini=True,
            is_open_weight=False,
        )
        self.solver_turn = 0
        self.verifier_calls = 0

    async def chat_stream(self, messages: list[dict[str, Any]], tools: Any = None, **kwargs: Any) -> LLMResponse:
        # Clean-context verifier calls pass tools=None and VERIFIER_SYSTEM_PROMPT
        if tools is None and "QA/QC Verifier" in str(messages[0].get("content", "")):
            self.verifier_calls += 1
            user_text = str(messages[1].get("content", ""))
            # First verification sees missing deliverable & G=0 -> returns FAIL
            if "Missing required deliverable" in user_text or "(G=0," in user_text:
                return LLMResponse(
                    content=json.dumps({"verdict": "FAIL", "g_gate_ok": False, "issues": ["Deliverable missing and G=0"]}),
                    usage=LLMUsage(500, 100, 0),
                )
            return LLMResponse(
                content=json.dumps({"verdict": "PASS", "g_gate_ok": True, "issues": [], "missing_mcp_actions": []}),
                usage=LLMUsage(500, 100, 0),
            )

        self.solver_turn += 1
        if self.solver_turn == 1:
            # Register hard constraint (pending)
            return LLMResponse(
                content="",
                reasoning_content="Registering hard constraint first.",
                tool_calls=[
                    {
                        "id": "c1",
                        "type": "function",
                        "function": {
                            "name": "register_constraint",
                            "arguments": json.dumps(
                                {
                                    "id": "H1",
                                    "kind": "hard",
                                    "description": "All clearances >= 300 mm",
                                    "source_file": "spec.pdf",
                                    "clause_or_page": "Sec 4.2",
                                    "threshold": ">= 300",
                                    "units": "mm",
                                    "status": "pending",
                                }
                            ),
                        },
                    }
                ],
                usage=LLMUsage(1000, 200, 500),
            )
        if self.solver_turn == 2:
            # Prematurely attempt to finish WITHOUT writing deliverable or passing H1!
            return LLMResponse(
                content="Prematurely claiming done.",
                usage=LLMUsage(1200, 50, 900),
            )
        if self.solver_turn == 3:
            # After verification gate blocks `done`, fix both: write deliverable & mark H1 pass
            return LLMResponse(
                content="",
                tool_calls=[
                    {
                        "id": "c2",
                        "type": "function",
                        "function": {
                            "name": "write_file",
                            "arguments": json.dumps({"path": "/app/output/submission.zip", "content": "ZIPDATA"}),
                        },
                    },
                    {
                        "id": "c3",
                        "type": "function",
                        "function": {
                            "name": "update_constraint",
                            "arguments": json.dumps({"id": "H1", "status": "pass", "measured_value": "350 mm"}),
                        },
                    },
                ],
                usage=LLMUsage(1500, 120, 1000),
            )
        # Final rubric-aligned synthesis
        return LLMResponse(
            content="Verified delivery at /app/output/submission.zip. Hard constraint H1 passed (350 mm >= 300 mm, G=1).",
            usage=LLMUsage(1600, 80, 1200),
        )


@pytest.mark.asyncio
async def test_verification_gate_blocks_premature_done_until_fixed(tmp_path: pathlib.Path) -> None:
    session = MockSession(
        instruction="Produce /app/output/submission.zip meeting all hard constraints.",
        workdir="/app",
    )
    llm = ScriptedLLM()
    engine = PEEngine(
        session=session,  # type: ignore[arg-type]
        llm=llm,          # type: ignore[arg-type]
        config=EngineConfig(tmp_dir=str(tmp_path), max_turns=10, verify_required=True),
        verifier=VerificationGate(llm=llm),  # type: ignore[arg-type]
    )

    final_msg = await engine.run()

    # Gate must have run twice: attempt 1 blocked premature done, attempt 2 passed!
    assert llm.verifier_calls == 2
    assert engine.verify_attempts == 2
    assert engine.phase == Phase.FINAL_SYNTHESIS
    assert engine.register.hard_gate_g() == 1
    assert "/app/output/submission.zip" in final_msg
    assert any("passed=False" in lg for lg in session.logs)
    assert any("passed=True" in lg for lg in session.logs)
