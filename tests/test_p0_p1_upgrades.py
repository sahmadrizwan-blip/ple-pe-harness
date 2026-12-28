"""Regression tests covering all P0 & P1 harness upgrades."""

from __future__ import annotations

import asyncio
import json
import pathlib
import subprocess
import zipfile
from typing import Any

import httpx
import pytest

from harness.constraints import ConstraintRegister
from harness.context_mgr import (
    ContextManager,
    normalize_role_alternation,
    resolve_compact_at_tokens,
)
from harness.engine import EngineConfig, PEEngine, _parse_tool_arguments
from harness.helpers import (
    AUDIT_BEGIN_MARKER,
    AUDIT_END_MARKER,
    build_deliverable_audit_cmd,
    build_dxf_inspect_cmd,
    build_pdf_inspect_cmd,
    parse_sentinel_json,
)
from harness.llm_client import (
    ContextLengthError,
    LLMClient,
    LLMError,
    LLMResponse,
    LLMUsage,
    ModelConfig,
    StreamAccumulator,
)
from harness.mcp_lazy import LazyMCPRegistry
from harness.overlay import HarnessOverlay
from harness.protocol import Session, serialize_frame
from harness.triage import (
    DISCIPLINE_ELECTRICAL,
    DISCIPLINE_MECHANICAL,
    DISCIPLINE_STRUCTURAL_CIVIL,
    FAMILY_A,
    FAMILY_B,
    SKILLS_DIR,
    classify_task,
    load_selected_skills,
)
from harness.verifier_gate import VerificationGate


# ---------------------------------------------------------------------------
# 1. Harness² Overlay (c1..c8)
# ---------------------------------------------------------------------------


def test_harness2_overlay_c1_to_c8_loads_and_applies(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ov_dir = tmp_path / "overlay"
    ov_dir.mkdir()
    (ov_dir / "c1_system_prompt.md").write_text("Custom c1 PE rule.", encoding="utf-8")
    (ov_dir / "c2_guardrails.md").write_text("Custom c2 guardrail.", encoding="utf-8")
    (ov_dir / "EXPERIENCE.md").write_text("- Cue: NEC 215 -> Lesson: check 3% VD.", encoding="utf-8")
    skills_dir = ov_dir / "c4_skills"
    skills_dir.mkdir()
    (skills_dir / "electrical.md").write_text("Extra electrical check.", encoding="utf-8")
    (ov_dir / "c5_tool_guidance.md").write_text("Prefer vector tools first.", encoding="utf-8")
    (ov_dir / "c6_scripts.py").write_text("def check_vd():\n    return True\n", encoding="utf-8")
    (ov_dir / "c7_subagents.json").write_text(
        json.dumps({"verify_required": False, "max_verify_retries": 2, "verifier_max_tokens": 8192}),
        encoding="utf-8",
    )
    (ov_dir / "c8_plugins.json").write_text(
        json.dumps({"max_active_images": 3, "compaction_threshold_tokens": 32000, "max_turns": 75}),
        encoding="utf-8",
    )

    monkeypatch.setenv("PLE_HARNESS2_OVERLAY_DIR", str(ov_dir))
    ov = HarnessOverlay.load()
    assert ov.active is True
    assert "Custom c1 PE rule." in ov.system_prompt_addendum()
    assert "Custom c2 guardrail." in ov.system_prompt_addendum()
    assert "Prefer vector tools first." in ov.system_prompt_addendum()
    boot = ov.bootstrap_addendum(selected_skill_names=["electrical.md"])
    assert "NEC 215" in boot
    assert "Extra electrical check." in boot
    assert "c6_scripts.py" in boot

    cfg = EngineConfig.from_env(overlay=ov)
    assert cfg.verify_required is False
    assert cfg.max_verify_retries == 2
    assert cfg.verifier_max_tokens == 8192
    assert cfg.max_active_images == 3
    assert cfg.compact_at_tokens == 32000
    assert cfg.max_turns == 75


# ---------------------------------------------------------------------------
# 2. Selective Domain Skills (6 files <= 50 lines each, 1+1 injection)
# ---------------------------------------------------------------------------


def test_six_domain_skills_concise_and_selective_routing() -> None:
    expected = {
        "corrino_eq1.md",
        "bim_ifc4.md",
        "mcp_world_db.md",
        "electrical.md",
        "structural_civil.md",
        "mechanical.md",
    }
    present = {p.name for p in SKILLS_DIR.glob("*.md")}
    assert expected.issubset(present)
    for fname in expected:
        lines = (SKILLS_DIR / fname).read_text(encoding="utf-8").splitlines()
        assert 5 <= len(lines) <= 50, f"{fname} has {len(lines)} lines (must be <= 50)"

    t_elec = classify_task(
        "Size NEC Art. 215 feeder cables for 3% voltage drop and write /app/output/submission.zip."
    )
    assert t_elec.family == FAMILY_A
    assert t_elec.discipline == DISCIPLINE_ELECTRICAL
    assert t_elec.selected_skills == ["corrino_eq1.md", "electrical.md"]

    loaded, md = load_selected_skills(t_elec.family, t_elec.discipline)
    assert loaded == ["corrino_eq1.md", "electrical.md"]
    assert "NEC Ampacity" in md
    assert "ASCE 7" not in md
    assert "ASTM E119" not in md

    t_struct = classify_task("Check ASCE 7 diaphragm shear, SDI steel deck, and EOR comments.")
    assert t_struct.discipline == DISCIPLINE_STRUCTURAL_CIVIL
    t_mech = classify_task("Validate ASTM E119 furnace thermocouples and CoolProp cooling tower approach.")
    assert t_mech.discipline == DISCIPLINE_MECHANICAL


# ---------------------------------------------------------------------------
# 3. Open-Weight Model Hardening (text tool calls, missing index, 400 fallback, JSON repair)
# ---------------------------------------------------------------------------


def test_stream_accumulator_text_fallback_and_missing_index() -> None:
    # A. Text-embedded `<tool_call>` + `<think>`
    acc = StreamAccumulator("Qwen4-35B-A3B")
    acc.feed_chunk(
        {
            "choices": [
                {
                    "delta": {
                        "content": (
                            "<think>Checking voltage drop first.</think>"
                            "Running check.\n"
                            '<tool_call>{"name": "bash", "arguments": {"command": "python3 calc.py"}}</tool_call>'
                        )
                    },
                    "finish_reason": "stop",
                }
            ]
        }
    )
    resp = acc.build()
    assert resp.reasoning_content == "Checking voltage drop first."
    assert len(resp.tool_calls) == 1
    assert resp.tool_calls[0]["function"]["name"] == "bash"
    assert json.loads(resp.tool_calls[0]["function"]["arguments"]) == {"command": "python3 calc.py"}
    assert "<tool_call>" not in resp.content

    # B. `<function=name><parameter=k>v</parameter></function>` format
    acc2 = StreamAccumulator("GLM-5.3-Flash")
    acc2.feed_chunk(
        {
            "choices": [
                {
                    "delta": {
                        "content": "<function=read_file><parameter=path>/app/spec.txt</parameter><parameter=max_chars>5000</parameter></function>"
                    }
                }
            ]
        }
    )
    resp2 = acc2.build()
    assert len(resp2.tool_calls) == 1
    assert resp2.tool_calls[0]["function"]["name"] == "read_file"
    assert json.loads(resp2.tool_calls[0]["function"]["arguments"]) == {"path": "/app/spec.txt", "max_chars": 5000}

    # C. Missing `index` on streamed argument continuation chunks must NOT create duplicate slots
    acc3 = StreamAccumulator("Qwen4-35B-A3B")
    acc3.feed_chunk({"choices": [{"delta": {"tool_calls": [{"id": "c0", "type": "function", "function": {"name": "bash", "arguments": '{"com'}}]}}]})
    acc3.feed_chunk({"choices": [{"delta": {"tool_calls": [{"function": {"arguments": 'mand": "ls"}'}}]}}]})
    resp3 = acc3.build()
    assert len(resp3.tool_calls) == 1
    assert resp3.tool_calls[0]["id"] == "c0"
    assert resp3.tool_calls[0]["function"]["name"] == "bash"
    assert resp3.tool_calls[0]["function"]["arguments"] == '{"command": "ls"}'


@pytest.mark.asyncio
async def test_http_400_strips_reasoning_content_and_retries() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        body = json.loads(request.content.decode("utf-8"))
        if any("reasoning_content" in m for m in body["messages"]):
            return httpx.Response(400, text="Bad Request: extra inputs not permitted: reasoning_content")
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            content=json.dumps({"choices": [{"message": {"content": "recovered"}, "finish_reason": "stop"}]}).encode(),
        )

    cfg = ModelConfig(
        model_api="google-cloud/gemini-4-neon",
        model_name="gemini-4-neon",
        base_url="https://mock.local/v1",
        api_key="none",
        max_tokens=16000,
        reasoning_effort="high",
        is_claude=False,
        is_gemini=True,
        is_open_weight=False,
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as hc:
        client = LLMClient(config=cfg, http_client=hc)
        resp = await client.chat_stream(
            messages=[
                {"role": "user", "content": "hi"},
                {"role": "assistant", "content": "ok", "reasoning_content": "secret thinking"},
                {"role": "user", "content": "next"},
            ]
        )
    assert resp.content == "recovered"
    assert calls == 2


def test_claude_sliding_cache_control_skips_empty_tail() -> None:
    cfg = ModelConfig(
        model_api="google-cloud/claude-opus-5-5",
        model_name="claude-opus-5-5",
        base_url="https://mock.local/v1",
        api_key="none",
        max_tokens=32000,
        reasoning_effort="max",
        is_claude=True,
        is_gemini=False,
        is_open_weight=False,
    )
    client = LLMClient(config=cfg)
    payload = client.build_payload(
        messages=[
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "task"},
            {"role": "assistant", "content": "working"},
            {"role": "tool", "tool_call_id": "c1", "content": ""},
        ]
    )
    assert payload["messages"][2]["content"][0]["cache_control"] == {"type": "ephemeral"}


def test_malformed_tool_arguments_repair() -> None:
    repaired = _parse_tool_arguments('```json\n{"command": "echo hi\necho bye",}\n```')
    assert repaired == {"command": "echo hi\necho bye"}


# ---------------------------------------------------------------------------
# 4. Role Alternation & PLE_CONTEXT_WINDOW Auto-Scaling
# ---------------------------------------------------------------------------


def test_strict_role_alternation_and_context_window_scaling(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLE_COMPACT_AT_TOKENS", raising=False)
    monkeypatch.setenv("PLE_CONTEXT_WINDOW", "32768")
    assert resolve_compact_at_tokens() == 16384
    monkeypatch.setenv("PLE_CONTEXT_WINDOW", "65536")
    assert resolve_compact_at_tokens() == 32768
    monkeypatch.delenv("PLE_CONTEXT_WINDOW", raising=False)
    assert resolve_compact_at_tokens() == 140_000

    # Verify consecutive user messages and orphaned tool messages are normalized
    raw = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "task"},
        {"role": "user", "content": "bootstrap"},
        {"role": "tool", "tool_call_id": "orphan", "content": "bad"},
        {"role": "assistant", "content": "ok"},
        {"role": "user", "content": "u1"},
        {"role": "user", "content": "u2"},
    ]
    norm = normalize_role_alternation(raw)
    roles = [m["role"] for m in norm]
    assert roles == ["system", "user", "assistant", "user"]
    assert "bootstrap" in norm[1]["content"]
    assert "u1" in norm[3]["content"] and "u2" in norm[3]["content"]

    # Verify ContextManager.prune_old_reasoning keeps recent reasoning and strips old
    ctx = ContextManager("sys", "task", keep_recent_turns=2)
    ctx.append({"role": "assistant", "content": "t1", "reasoning_content": "old thought"})
    ctx.append({"role": "user", "content": "u1"})
    ctx.append({"role": "assistant", "content": "t2", "reasoning_content": "recent thought"})
    ctx.append({"role": "user", "content": "u2"})
    pruned = ctx.prune_old_reasoning()
    assert pruned == 1
    assert "reasoning_content" not in ctx.messages[2]
    assert ctx.messages[4]["reasoning_content"] == "recent thought"


# ---------------------------------------------------------------------------
# 5. Triage Input Filter, Sentinel Audit, Inside-ZIP Check, Empty G=0, Verifier Error
# ---------------------------------------------------------------------------


def test_triage_ignores_readonly_inputs_and_groups_double_paths() -> None:
    prompt = (
        "Read the specification from /app/inputs/spec.pdf and baseline data in /app/data/loads.csv. "
        "Refer to /app/ref/nec_table.json. "
        "Produce /filesystem/lv/output/submission.zip (also accepted at /filesystem/filesystem/lv/output/submission.zip)."
    )
    t = classify_task(prompt)
    assert "/app/inputs/spec.pdf" not in t.detected_deliverable_paths
    assert "/app/data/loads.csv" not in t.detected_deliverable_paths
    assert "/app/ref/nec_table.json" not in t.detected_deliverable_paths
    assert t.detected_deliverable_paths == ["/filesystem/lv/output/submission.zip"]
    assert len(t.alternative_deliverable_groups) == 1


def test_sentinel_json_and_inside_zip_broken_member_detection(tmp_path: pathlib.Path) -> None:
    noisy = f"UserWarning: openpyxl deprecation\n{AUDIT_BEGIN_MARKER}\n{{\"ok\": true, \"errors\": []}}\n{AUDIT_END_MARKER}\n"
    parsed = parse_sentinel_json(noisy)
    assert parsed["ok"] is True

    # Build a real submission.zip with a bad CSV (NaN) and execute the audit script
    zpath = tmp_path / "submission.zip"
    with zipfile.ZipFile(zpath, "w") as zf:
        zf.writestr("results.csv", "id,value\n1,NaN\n")
        zf.writestr("meta.json", '{"status": "ok"}')

    cmd = build_deliverable_audit_cmd([str(zpath)])
    proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0
    report = parse_sentinel_json(proc.stdout)
    assert report["ok"] is False
    assert any("NaN" in e or "CSV" in e for e in report["errors"])


def test_dxf_and_pdf_helper_scripts_include_upgraded_features() -> None:
    dxf_cmd = build_dxf_inspect_cmd("/app/plan.dxf")
    assert "DIMENSION" in dxf_cmd
    assert "layer_lengths" in dxf_cmd
    assert "extents" in dxf_cmd

    pdf_cmd = build_pdf_inspect_cmd("/app/spec.pdf", start_page=5, end_page=10)
    assert "pdfplumber" in pdf_cmd
    assert "scanned_likely" in pdf_cmd
    assert "range" in pdf_cmd


@pytest.mark.asyncio
async def test_empty_constraints_returns_g0_on_family_a_and_verifier_handles_llm_error(tmp_path: pathlib.Path) -> None:
    reg = ConstraintRegister(tmp_path, require_hard_constraints=True)
    assert reg.hard_gate_g() == 0

    class BoomLLM:
        async def chat_stream(self, *args: Any, **kwargs: Any) -> LLMResponse:
            raise LLMError("upstream 503", status_code=503)

    class DummySession:
        instruction = "Write /app/output/submission.zip"
        workdir = "/app"
        mcp_servers: list[dict] = []

        async def exec(self, cmd: str, timeout_sec: int = 120) -> dict[str, Any]:
            return {
                "ok": True,
                "exit_code": 0,
                "output": f"{AUDIT_BEGIN_MARKER}\n" + json.dumps({"ok": True, "files": [], "errors": []}) + f"\n{AUDIT_END_MARKER}",
            }

    triage = classify_task(DummySession.instruction)
    gate = VerificationGate(llm=BoomLLM())  # type: ignore[arg-type]
    report = await gate.verify(DummySession(), reg, triage)  # type: ignore[arg-type]
    assert report.passed is False
    assert report.g_gate_ok is False
    assert report.llm_verdict == "ERROR"
    assert any("No hard constraints registered" in i for i in report.issues)
    assert any("Verifier LLM call failed" in i for i in report.issues)


# ---------------------------------------------------------------------------
# 6. Parallel view_image UUIDs, Binary read_file Rejection, ContextLengthError Safety
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_parallel_view_image_unique_paths_and_binary_read_file_rejection(tmp_path: pathlib.Path) -> None:
    seen_pdf_outs: list[str] = []

    class ToolSession:
        session_id = "tool-test"
        instruction = "Inspect drawings"
        workdir = "/app"
        mcp_servers: list[dict] = []
        cancelled = asyncio.Event()
        final_message = ""

        def time_left(self) -> float:
            return 3600.0

        async def exec(self, command: str, timeout_sec: int = 120) -> dict[str, Any]:
            if "ple_img_cap_" in command:
                return {"ok": True, "exit_code": 0, "output": '{"ok": true, "resized": false}'}
            if "/tmp/ple_pdf_view_" in command:
                import re as _re
                m = _re.search(r"/tmp/ple_pdf_view_[a-f0-9]+\.png", command)
                if m:
                    seen_pdf_outs.append(m.group(0))
                return {"ok": True, "exit_code": 0, "output": '{"ok": true}'}
            return {"ok": True, "exit_code": 0, "output": "{}"}

        async def read_file(self, path: str) -> bytes:
            return b"\x89PNG\r\n\x1a\nFAKE"

        async def read_file_info(self, path: str) -> tuple[bytes, bool, int]:
            return b"hello text", True, 20_000_000

        async def write_file(self, path: str, content: bytes | str, append: bool = False) -> int:
            return len(content)

        async def log(self, text: str) -> None:
            pass

        async def usage(self, **kwargs: Any) -> None:
            pass

    class DummyLLM:
        config = ModelConfig("m/m", "m", "http://x", "k", 16000, None, False, False, True)

        async def chat_stream(self, *args: Any, **kwargs: Any) -> LLMResponse:
            raise ContextLengthError("still too long", status_code=400)

    engine = PEEngine(
        session=ToolSession(),  # type: ignore[arg-type]
        llm=DummyLLM(),         # type: ignore[arg-type]
        config=EngineConfig(tmp_dir=str(tmp_path), max_turns=2, verify_required=False),
    )

    # Parallel PDF view_image calls must use unique temp paths
    res1, res2 = await asyncio.gather(
        engine._execute_tool_call({"function": {"name": "view_image", "arguments": json.dumps({"path": "/app/a.pdf", "pdf_page": 1})}}),
        engine._execute_tool_call({"function": {"name": "view_image", "arguments": json.dumps({"path": "/app/b.pdf", "pdf_page": 2})}}),
    )
    assert len(seen_pdf_outs) == 2
    assert seen_pdf_outs[0] != seen_pdf_outs[1]
    assert json.loads(res1[0])["ok"] is True
    assert json.loads(res2[0])["ok"] is True

    # Binary read_file rejected with helpful error
    bin_res, _ = await engine._execute_tool_call({"function": {"name": "read_file", "arguments": json.dumps({"path": "/app/plan.pdf"})}})
    bin_obj = json.loads(bin_res)
    assert bin_obj["ok"] is False
    assert bin_obj["binary"] is True

    # Text read_file surfaces truncated flag from read_file_info
    txt_res, _ = await engine._execute_tool_call({"function": {"name": "read_file", "arguments": json.dumps({"path": "/app/notes.txt"})}})
    txt_obj = json.loads(txt_res)
    assert txt_obj["ok"] is True
    assert txt_obj["truncated"] is True
    assert txt_obj["size"] == 20_000_000

    # Double ContextLengthError in run() exits cleanly with fallback summary instead of crashing
    final = await engine.run()
    assert "Deliverable & Verification Summary" in final


# ---------------------------------------------------------------------------
# 7. MCP Hardening (startup retry, notifications/initialized, 404 session recovery, truncated)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_mcp_startup_retry_and_session_expiry_recovery() -> None:
    class FlakyMCPSession:
        mcp_servers = [{"name": "op", "url": "http://127.0.0.1:9000/mcp/"}]

        def __init__(self) -> None:
            self.init_attempts = 0
            self.notifications_seen = 0
            self.call_attempts = 0

        async def http(self, method: str, url: str, headers: dict | None = None, body: bytes | str | None = None, timeout_sec: int = 60) -> dict[str, Any]:
            req = json.loads(body if isinstance(body, str) else (body or b"{}").decode())
            m = req.get("method")
            rid = req.get("id")
            if m == "initialize":
                self.init_attempts += 1
                if self.init_attempts == 1:
                    raise ConnectionError("server still booting")
                return {
                    "ok": True,
                    "status": 200,
                    "headers": {"Content-Type": "application/json", "Mcp-Session-Id": f"sid-{self.init_attempts}"},
                    "body_bytes": json.dumps({"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2025-06-18"}}).encode(),
                }
            if m == "notifications/initialized":
                self.notifications_seen += 1
                return {"ok": True, "status": 202, "headers": {}, "body_bytes": b""}
            if m == "tools/list":
                return {
                    "ok": True,
                    "status": 200,
                    "headers": {"Content-Type": "application/json"},
                    "body_bytes": json.dumps({"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": "ping", "description": "ping", "inputSchema": {}}]}}).encode(),
                }
            if m == "tools/call":
                self.call_attempts += 1
                if self.call_attempts == 1:
                    # Simulate expired session returning HTTP 404
                    return {"ok": True, "status": 404, "headers": {}, "body_bytes": b"Session not found"}
                return {
                    "ok": True,
                    "status": 200,
                    "truncated": True,
                    "headers": {"Content-Type": "application/json"},
                    "body_bytes": json.dumps({"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": "pong"}]}}).encode(),
                }
            return {"ok": True, "status": 400, "headers": {}, "body_bytes": b"bad"}

    sess = FlakyMCPSession()
    reg = LazyMCPRegistry(sess, startup_retry_delay_sec=0.01)  # type: ignore[arg-type]
    stats = await reg.discover_all()
    assert stats["tools"] == 1
    assert sess.init_attempts == 2
    assert sess.notifications_seen == 1

    res = await reg.mcp_call("op", "ping", {})
    assert res["ok"] is True
    assert res["output"] == "pong"
    assert res["truncated"] is True
    assert sess.call_attempts == 2
    assert sess.notifications_seen == 2


# ---------------------------------------------------------------------------
# 8. Protocol Surrogate Sanitization
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_protocol_sanitizes_unpaired_surrogates_in_log_and_done() -> None:
    sent: list[dict[str, Any]] = []

    class FakeWS:
        async def send(self, frame: str) -> None:
            sent.append(json.loads(frame))

    sess = Session(FakeWS(), {"type": "task", "instruction": "test", "workdir": "/app"})
    await sess.log("bad surrogate: \ud800 and nul \x00")
    await sess.done("final \udfff message \x00")

    assert len(sent) == 2
    assert sent[0]["type"] == "log"
    assert "\x00" not in sent[0]["text"]
    assert sent[1]["type"] == "done"
    assert "\x00" not in sent[1]["final_message"]
    # Re-serializing must pass strict UTF-8 framing
    serialize_frame(sent[0])
    serialize_frame(sent[1])


# ---------------------------------------------------------------------------
# 9. Qwen4 reasoning_effort Sanitization, HTTP 500/400 Fallback, Verifier Gate & PLE_COMPACT_AT_TOKENS
# ---------------------------------------------------------------------------


def test_qwen4_reasoning_effort_sanitization_and_env_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODEL_NAME", "unsloth/Qwen4-35B-A3B-UD-IQ4_NL")
    monkeypatch.delenv("MODEL_API", raising=False)

    # Default when PLE_REASONING_EFFORT is unset: "high" (never "xhigh" unless explicitly set)
    monkeypatch.delenv("PLE_REASONING_EFFORT", raising=False)
    cfg_default = ModelConfig.from_env()
    assert cfg_default.is_qwen4 is True
    assert cfg_default.reasoning_effort == "high"

    # "medium" triggers HTTP 500 in Qwen4 Jinja template -> sanitized to "high"
    monkeypatch.setenv("PLE_REASONING_EFFORT", "medium")
    cfg_med = ModelConfig.from_env()
    assert cfg_med.reasoning_effort == "high"

    # Explicit allowed efforts ("xhigh", "high", "low", "off") are preserved
    for allowed in ("xhigh", "high", "low", "off"):
        monkeypatch.setenv("PLE_REASONING_EFFORT", allowed)
        assert ModelConfig.from_env().reasoning_effort == allowed

    # Unsupported values outside {"xhigh", "high", "low", "off"} are omitted (None)
    for unsupported in ("max", "minimal", "auto"):
        monkeypatch.setenv("PLE_REASONING_EFFORT", unsupported)
        cfg_bad = ModelConfig.from_env()
        assert cfg_bad.reasoning_effort is None
        payload = LLMClient(config=cfg_bad).build_payload([{"role": "user", "content": "hi"}])
        assert "reasoning_effort" not in payload

    # Direct build_payload calls also sanitize "medium" -> "high", omit unknown, and omit explicit None
    client = LLMClient(config=cfg_default)
    assert client.build_payload([{"role": "user", "content": "hi"}])["reasoning_effort"] == "high"
    assert client.build_payload([{"role": "user", "content": "hi"}], reasoning_effort="medium")["reasoning_effort"] == "high"
    assert "reasoning_effort" not in client.build_payload([{"role": "user", "content": "hi"}], reasoning_effort="max")
    assert "reasoning_effort" not in client.build_payload([{"role": "user", "content": "hi"}], reasoning_effort=None)


@pytest.mark.asyncio
async def test_http_500_and_400_strip_reasoning_effort_retry() -> None:
    # A. HTTP 500 from llama-server Qwen4 Jinja template strips reasoning_effort and retries immediately
    seen_500_payloads: list[dict[str, Any]] = []

    def handler_500(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_500_payloads.append(body)
        if "reasoning_effort" in body:
            return httpx.Response(
                500,
                text='{"error":{"message":"Unexpected reasoning effort medium. Supported efforts are xhigh, high, low and off."}}',
            )
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            content=json.dumps({"choices": [{"message": {"content": "ok-after-500"}, "finish_reason": "stop"}]}).encode(),
        )

    cfg = ModelConfig(
        model_api="openai-compatible/Qwen4-35B-A3B",
        model_name="Qwen4-35B-A3B",
        base_url="http://127.0.0.1:8000/v1",
        api_key="none",
        max_tokens=16384,
        reasoning_effort="high",
        is_claude=False,
        is_gemini=False,
        is_open_weight=True,
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler_500)) as hc:
        client = LLMClient(config=cfg, http_client=hc)
        resp = await client.chat_stream([{"role": "user", "content": "solve"}])
        assert resp.content == "ok-after-500"
        assert len(seen_500_payloads) == 2
        assert seen_500_payloads[0]["reasoning_effort"] == "high"
        assert "reasoning_effort" not in seen_500_payloads[1]

        # Subsequent call remembers server rejects reasoning_effort (no second HTTP 500)
        resp2 = await client.chat_stream([{"role": "user", "content": "next"}])
        assert resp2.content == "ok-after-500"
        assert len(seen_500_payloads) == 3
        assert "reasoning_effort" not in seen_500_payloads[2]

    # B. HTTP 400 rejecting reasoning_effort strips reasoning_effort while preserving reasoning_content
    seen_400_payloads: list[dict[str, Any]] = []

    def handler_400(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_400_payloads.append(body)
        if "reasoning_effort" in body:
            return httpx.Response(400, text="Bad Request: unknown parameter 'reasoning_effort'")
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            content=json.dumps({"choices": [{"message": {"content": "ok-after-400"}, "finish_reason": "stop"}]}).encode(),
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler_400)) as hc:
        client400 = LLMClient(config=cfg, http_client=hc)
        resp400 = await client400.chat_stream(
            [
                {"role": "user", "content": "q1"},
                {"role": "assistant", "content": "a1", "reasoning_content": "keep-me"},
                {"role": "user", "content": "q2"},
            ]
        )
        assert resp400.content == "ok-after-400"
        assert len(seen_400_payloads) == 2
        assert "reasoning_effort" not in seen_400_payloads[1]
        assert seen_400_payloads[1]["messages"][1]["reasoning_content"] == "keep-me"


@pytest.mark.asyncio
async def test_verifier_gate_qwen4_omits_default_and_never_sends_medium(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MODEL_NAME", "Qwen4-35B-A3B")
    monkeypatch.setenv("PLE_REASONING_EFFORT", "high")
    monkeypatch.delenv("PLE_VERIFY_REASONING_EFFORT", raising=False)
    monkeypatch.delenv("PLE_VERIFIER_REASONING_EFFORT", raising=False)

    seen_payloads: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_payloads.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            content=json.dumps(
                {
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {"verdict": "PASS", "g_gate_ok": True, "issues": [], "missing_mcp_actions": []}
                                )
                            },
                            "finish_reason": "stop",
                        }
                    ]
                }
            ).encode(),
        )

    class PassSession:
        instruction = "Produce /app/output/submission.zip"
        workdir = "/app"
        mcp_servers: list[dict] = []

        async def exec(self, cmd: str, timeout_sec: int = 120) -> dict[str, Any]:
            return {
                "ok": True,
                "exit_code": 0,
                "output": f"{AUDIT_BEGIN_MARKER}\n" + json.dumps({"ok": True, "files": [], "errors": []}) + f"\n{AUDIT_END_MARKER}",
            }

    reg = ConstraintRegister(tmp_path, require_hard_constraints=True)
    reg.upsert_constraint({"id": "H1", "kind": "hard", "description": "VD <= 3%", "source_file": "spec.pdf", "status": "pass"})
    triage = classify_task(PassSession.instruction)

    cfg = ModelConfig.from_env()
    assert cfg.is_qwen4 is True
    assert cfg.reasoning_effort == "high"
    assert EngineConfig.from_env().verifier_reasoning_effort is None

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as hc:
        client = LLMClient(config=cfg, http_client=hc)

        # 1. Default (PLE_VERIFY_REASONING_EFFORT unset): reasoning_effort is OMITTED even though solver uses "high"
        gate_default = VerificationGate(llm=client)
        assert gate_default.reasoning_effort is None
        rep1 = await gate_default.verify(PassSession(), reg, triage)  # type: ignore[arg-type]
        assert rep1.passed is True
        assert "reasoning_effort" not in seen_payloads[-1]

        # 2. Explicit or env "medium" is sanitized away (never sent as "medium" to Qwen4)
        monkeypatch.setenv("PLE_VERIFY_REASONING_EFFORT", "medium")
        assert EngineConfig.from_env().verifier_reasoning_effort == "high"
        gate_med = VerificationGate(llm=client)
        assert gate_med.reasoning_effort == "high"
        gate_med.reasoning_effort = "medium"  # Even post-init mutation is sanitized before send
        await gate_med.verify(PassSession(), reg, triage)  # type: ignore[arg-type]
        assert seen_payloads[-1]["reasoning_effort"] == "high"

        # 3. Respects PLE_VERIFY_REASONING_EFFORT="low" and "off" on Qwen4
        monkeypatch.setenv("PLE_VERIFY_REASONING_EFFORT", "low")
        gate_low = VerificationGate(llm=client)
        await gate_low.verify(PassSession(), reg, triage)  # type: ignore[arg-type]
        assert seen_payloads[-1]["reasoning_effort"] == "low"

        monkeypatch.setenv("PLE_VERIFY_REASONING_EFFORT", "off")
        gate_off = VerificationGate(llm=client)
        await gate_off.verify(PassSession(), reg, triage)  # type: ignore[arg-type]
        assert seen_payloads[-1]["reasoning_effort"] == "off"


def test_ple_compact_at_tokens_override_and_context_window_alignment(monkeypatch: pytest.MonkeyPatch) -> None:
    # Explicit PLE_COMPACT_AT_TOKENS aligned inside PLE_CONTEXT_WINDOW (Kaggle T4x2 --ctx-size 65536)
    monkeypatch.setenv("PLE_CONTEXT_WINDOW", "65536")
    monkeypatch.setenv("PLE_COMPACT_AT_TOKENS", "36000")
    assert resolve_compact_at_tokens() == 36000
    assert EngineConfig.from_env().compact_at_tokens == 36000
    assert ContextManager("sys", "task").compact_at_tokens == 36000

    # Oversized PLE_COMPACT_AT_TOKENS is safely capped at 85% of PLE_CONTEXT_WINDOW
    monkeypatch.setenv("PLE_COMPACT_AT_TOKENS", "62000")
    assert resolve_compact_at_tokens() == int(65536 * 0.85)

    # Misconfigured compact > context window (e.g. 24000 > 16384) is clamped below context window
    monkeypatch.setenv("PLE_CONTEXT_WINDOW", "16384")
    monkeypatch.setenv("PLE_COMPACT_AT_TOKENS", "24000")
    assert resolve_compact_at_tokens() == int(16384 * 0.85)

    # Explicit PLE_COMPACT_AT_TOKENS works standalone without PLE_CONTEXT_WINDOW (incl. underscore formatting)
    monkeypatch.delenv("PLE_CONTEXT_WINDOW", raising=False)
    monkeypatch.setenv("PLE_COMPACT_AT_TOKENS", "44_000")
    assert resolve_compact_at_tokens() == 44000

    # Floor enforced at 8,000 tokens
    monkeypatch.setenv("PLE_COMPACT_AT_TOKENS", "4000")
    assert resolve_compact_at_tokens() == 8000

