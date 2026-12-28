"""Tests for Source-Traced ConstraintRegister (Eq. 1 G=1 gate) and ContextManager image eviction."""

from __future__ import annotations

import pathlib

import pytest

from harness.constraints import ConstraintRegister
from harness.context_mgr import ContextManager


def test_constraint_register_g_gate_citations_and_persistence(tmp_path: pathlib.Path) -> None:
    reg = ConstraintRegister(tmp_path)
    reg.objective_name = "total_cable_cost_usd"
    reg.objective_direction = "min"

    # Source file citation is mandatory
    with pytest.raises(ValueError, match="source_file"):
        reg.upsert_constraint({"id": "C1", "kind": "hard", "description": "VD <= 3%", "source_file": ""})

    # Forbidden office formats rejected
    with pytest.raises(ValueError, match="unsupported format"):
        reg.register_deliverable("/app/output/memo.odt")

    reg.register_deliverable("/app/output/submission.zip", fmt="zip")
    reg.upsert_constraint(
        {
            "id": "NEC-215-VD",
            "kind": "hard",
            "description": "Feeder voltage drop <= 3.0%",
            "source_file": "specs/NEC_2023.pdf",
            "clause_or_page": "Art. 215.2(A)(4)",
            "threshold": "<= 3.0",
            "units": "%",
            "tolerance": "0.0",
            "status": "pending",
        }
    )
    reg.upsert_constraint(
        {
            "id": "NEC-310-AMP",
            "kind": "hard",
            "description": "Ampacity after derating >= load",
            "source_file": "specs/NEC_2023.pdf",
            "clause_or_page": "Table 310.16",
            "threshold": ">= 1.25 * FLA",
            "units": "A",
            "status": "pass",
        }
    )
    reg.upsert_constraint(
        {
            "id": "SOFT-CITE",
            "kind": "soft",
            "description": "Include source citations in narrative",
            "source_file": "prompt",
            "status": "pending",
        }
    )

    # One pending hard constraint -> G = 0!
    assert reg.hard_gate_g() == 0
    assert reg.record_feasible_snapshot("/tmp/snap1", objective_value=100_000.0) is False

    # Pass the remaining hard constraint -> G = 1!
    reg.update_status("NEC-215-VD", "pass", measured_value="2.41%", evidence="verify.py")
    assert reg.hard_gate_g() == 1
    assert reg.record_feasible_snapshot("/tmp/snap1", objective_value=100_000.0) is True
    # Worse objective rejected
    assert reg.record_feasible_snapshot("/tmp/snap2", objective_value=105_000.0) is False
    # Better objective accepted
    assert reg.record_feasible_snapshot("/tmp/snap3", objective_value=92_500.0) is True

    # Verify persistence to constraints.json
    reloaded = ConstraintRegister.load(tmp_path)
    assert reloaded.hard_gate_g() == 1
    assert reloaded.best_feasible_objective == 92_500.0
    assert reloaded.best_feasible_snapshot_dir == "/tmp/snap3"


def test_context_manager_rolling_image_eviction_and_prefix_stability() -> None:
    ctx = ContextManager(
        system_prompt="FROZEN SYSTEM PREFIX",
        task_instruction="FROZEN TASK INSTRUCTION",
        max_active_images=4,
        max_image_bytes=2_000_000,
        compact_at_tokens=10_000,
        keep_recent_turns=4,
    )

    # Simulate attaching 70 high-res floor-plan images (would crash 64-image / 30 MB API limits!)
    fake_png = b"\x89PNG\r\n\x1a\n" + (b"X" * 300_000)  # 300 KB each
    for i in range(70):
        ctx.add_image(fake_png, label=f"sheet_{i}.png")

    active_count, active_bytes = ctx.active_image_stats()
    assert active_count <= 4
    assert active_bytes <= 2_000_000
    assert ctx.evicted_image_count >= 66

    # Ensure internal `_ple_*` metadata is stripped before API calls
    api_msgs = ctx.api_messages()
    for m in api_msgs:
        if isinstance(m.get("content"), list):
            for p in m["content"]:
                assert not any(str(k).startswith("_ple_") for k in p)

    # Compaction preserves prefix [0:2] verbatim for prompt caching
    ctx.compact("Verified G=1 summary")
    assert ctx.messages[0]["content"] == "FROZEN SYSTEM PREFIX"
    assert ctx.messages[1]["content"] == "FROZEN TASK INSTRUCTION"
    assert "MILESTONE COMPACTION CHECKPOINT" in ctx.messages[2]["content"]
