# PLE General Harness² v2 (`ple-harness2-general-v2`)

A clean, **100% general, zero-task-leakage** Professional Engineering (PE) harness synthesized via Harness² meta-analysis of:
- `rizahmed83/ple-muse-ember-harness2-checkpoints` (`harness_v=8`, 10 refinement rounds, mean `0.5074`)
- `drmariarizwan/ple-muse-realtime-h2-checkpoints` (`harness_v=6`, real-time per-turn tool coaching, mean `0.5076`)

## What Was Audited & Included
- **Zero task IDs, zero task-specific rubric mirrors, zero hardcoded answers, zero secrets.**
- Fixes the 7,500-character truncation bug observed in `c4_skills.md` during iterative runs.
- Combines universal engineering verification guardrails (`c2_guardrails.md`), Maria's real-time anti-truncation & multi-layer deliverable validation rules (`c5_tool_guidance.md`), 4 clean cross-discipline PE playbooks (`c4_skills.md`), and an upgraded executable Python self-audit toolkit (`c6_scripts.py`: ZIP, XLSX formula/error, DOCX structure/coverage, and manifest validators).
- Configured for **100-turn** deep execution with iterative self-audit until all constraints pass.
