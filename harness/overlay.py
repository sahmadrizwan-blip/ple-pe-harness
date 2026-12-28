"""Harness² (`c1..c8`) Runtime Overlay Loader.

Consumes `PLE_HARNESS2_OVERLAY_DIR` written by Harness² continual-evolution
substrates (e.g., Kaggle T4x2 / TPU v5e-8 notebooks) so every evolved component
actually mutates runtime behavior:
  - c1 (`c1_system_prompt.md`): System prompt addendum
  - c2 (`c2_guardrails.md`): Engineering & Eq. 1 guardrails addendum
  - c3 (`c3_memory.md` / `EXPERIENCE.md`): Continual experience memory
  - c4 (`c4_skills.md` / `c4_skills/*.md`): Domain skill addenda
  - c5 (`c5_tool_guidance.md`): Tool usage guidance addendum
  - c6 (`c6_scripts.py` / `c6_scripts/*.py`): Custom verification/helper scripts
  - c7 (`c7_subagents.json`): Subagent/verifier settings (`verify_required`, `max_verify_retries`, etc.)
  - c8 (`c8_plugins.json` / `c8_config.json`): Runtime limits (`max_active_images`,
    `compaction_threshold_tokens` / `compact_at_tokens`, `max_turns`, `max_image_bytes`)
"""

from __future__ import annotations

import dataclasses
import json
import os
import pathlib
from typing import Any


def _read_text_if_exists(path: pathlib.Path, max_chars: int = 12_000) -> str:
    if not path.is_file():
        return ""
    try:
        text = path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""
    if len(text) > max_chars:
        text = text[: max_chars - 24] + "\n...[overlay truncated]"
    return text


def _read_json_if_exists(path: pathlib.Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


@dataclasses.dataclass
class HarnessOverlay:
    """Loaded Harness² `c1..c8` overlay ready to apply to `PEEngine` & `EngineConfig`."""

    overlay_dir: str = ""
    c1_system_prompt: str = ""
    c2_guardrails: str = ""
    c3_experience: str = ""
    c4_skills_text: str = ""
    c4_skills_by_name: dict[str, str] = dataclasses.field(default_factory=dict)
    c5_tool_guidance: str = ""
    c6_scripts: dict[str, str] = dataclasses.field(default_factory=dict)
    c7_subagents: dict[str, Any] = dataclasses.field(default_factory=dict)
    c8_config: dict[str, Any] = dataclasses.field(default_factory=dict)

    @property
    def active(self) -> bool:
        return bool(
            self.c1_system_prompt
            or self.c2_guardrails
            or self.c3_experience
            or self.c4_skills_text
            or self.c4_skills_by_name
            or self.c5_tool_guidance
            or self.c6_scripts
            or self.c7_subagents
            or self.c8_config
        )

    @classmethod
    def load(cls, overlay_dir: str | pathlib.Path | None = None) -> HarnessOverlay:
        raw_dir = str(overlay_dir) if overlay_dir is not None else os.environ.get("PLE_HARNESS2_OVERLAY_DIR", "").strip()
        if not raw_dir:
            return cls()
        root = pathlib.Path(raw_dir)
        if not root.is_dir():
            return cls(overlay_dir=raw_dir)

        c1 = _read_text_if_exists(root / "c1_system_prompt.md")
        c2 = _read_text_if_exists(root / "c2_guardrails.md")

        # c3 supports both `c3_memory.md` and `EXPERIENCE.md`
        c3_parts: list[str] = []
        for fname in ("c3_memory.md", "EXPERIENCE.md"):
            txt = _read_text_if_exists(root / fname)
            if txt and "no lessons recorded yet" not in txt.lower():
                c3_parts.append(txt)
        c3 = "\n\n".join(c3_parts)

        # c4 supports `c4_skills.md` and/or `c4_skills/` (or `skills/`) directory
        c4_text = _read_text_if_exists(root / "c4_skills.md")
        c4_by_name: dict[str, str] = {}
        for sdir_name in ("c4_skills", "skills"):
            sdir = root / sdir_name
            if sdir.is_dir():
                for p in sorted(sdir.glob("*.md")):
                    txt = _read_text_if_exists(p, max_chars=4000)
                    if txt:
                        c4_by_name[p.stem.lower()] = txt

        c5 = _read_text_if_exists(root / "c5_tool_guidance.md")

        # c6 supports `c6_scripts.py` and/or `c6_scripts/` directory
        c6_scripts: dict[str, str] = {}
        c6_file = root / "c6_scripts.py"
        if c6_file.is_file():
            src = _read_text_if_exists(c6_file, max_chars=30_000)
            # Ignore pure comment stubs
            non_comment = [ln for ln in src.splitlines() if ln.strip() and not ln.strip().startswith("#")]
            if non_comment:
                c6_scripts["c6_scripts.py"] = src
        c6_dir = root / "c6_scripts"
        if c6_dir.is_dir():
            for p in sorted(c6_dir.glob("*.py")):
                src = _read_text_if_exists(p, max_chars=30_000)
                if src:
                    c6_scripts[p.name] = src

        c7 = _read_json_if_exists(root / "c7_subagents.json")

        # c8 supports `c8_plugins.json` and `c8_config.json` (later overrides earlier)
        c8 = _read_json_if_exists(root / "c8_plugins.json")
        c8.update(_read_json_if_exists(root / "c8_config.json"))

        return cls(
            overlay_dir=str(root),
            c1_system_prompt=c1,
            c2_guardrails=c2,
            c3_experience=c3,
            c4_skills_text=c4_text,
            c4_skills_by_name=c4_by_name,
            c5_tool_guidance=c5,
            c6_scripts=c6_scripts,
            c7_subagents=c7,
            c8_config=c8,
        )

    def system_prompt_addendum(self) -> str:
        """Builds a prefix-stable system prompt addendum from `c1`, `c2`, `c5`."""
        sections: list[str] = []
        if self.c1_system_prompt:
            sections.append(f"## Harness² System Addendum (c1)\n{self.c1_system_prompt}")
        if self.c2_guardrails:
            sections.append(f"## Harness² Guardrails (c2)\n{self.c2_guardrails}")
        if self.c5_tool_guidance:
            sections.append(f"## Harness² Tool Guidance (c5)\n{self.c5_tool_guidance}")
        return "\n\n".join(sections)

    def bootstrap_addendum(self, selected_skill_names: list[str] | None = None) -> str:
        """Builds a Phase 1 bootstrap addendum from `c3` experience, matching `c4` skills, and `c6` scripts."""
        sections: list[str] = []
        if self.c3_experience:
            sections.append(f"### Harness² Continual Experience Memory (c3)\n{self.c3_experience}")
        if self.c4_skills_text:
            sections.append(f"### Harness² Skill Guidance (c4)\n{self.c4_skills_text}")
        if self.c4_skills_by_name:
            wanted = {s.lower().removesuffix(".md") for s in (selected_skill_names or [])}
            matched = [
                (name, body)
                for name, body in sorted(self.c4_skills_by_name.items())
                if not wanted or name in wanted
            ]
            for name, body in matched[:2]:
                sections.append(f"### Harness² Skill Overlay (`c4:{name}`)\n{body}")
        if self.c6_scripts:
            names = ", ".join(sorted(self.c6_scripts.keys()))
            sections.append(
                f"### Harness² Custom Helper Scripts (c6)\n"
                f"Available under `/tmp/ple_harness_c6/`: {names}"
            )
        return "\n\n".join(sections)

    def apply_to_engine_config(self, config: Any) -> Any:
        """Applies `c7` & `c8` JSON overrides onto an `EngineConfig` instance (mutating & returning it)."""
        c7 = self.c7_subagents
        if "verify_required" in c7:
            config.verify_required = bool(c7["verify_required"])
        if "max_verify_retries" in c7:
            try:
                config.max_verify_retries = max(0, int(c7["max_verify_retries"]))
            except (TypeError, ValueError):
                pass
        if "verifier_max_tokens" in c7:
            try:
                config.verifier_max_tokens = max(1024, int(c7["verifier_max_tokens"]))
            except (TypeError, ValueError):
                pass
        if "verifier_reasoning_effort" in c7:
            val = c7["verifier_reasoning_effort"]
            config.verifier_reasoning_effort = None if val in (None, "", "none", "off") else str(val)

        c8 = self.c8_config
        if "max_active_images" in c8:
            try:
                config.max_active_images = max(1, int(c8["max_active_images"]))
            except (TypeError, ValueError):
                pass
        if "max_image_bytes" in c8:
            try:
                config.max_image_bytes = max(500_000, int(c8["max_image_bytes"]))
            except (TypeError, ValueError):
                pass
        for key in ("compaction_threshold_tokens", "compact_at_tokens"):
            if key in c8:
                try:
                    config.compact_at_tokens = max(8_000, int(c8[key]))
                except (TypeError, ValueError):
                    pass
        if "max_turns" in c8:
            try:
                config.max_turns = max(1, int(c8["max_turns"]))
            except (TypeError, ValueError):
                pass
        if "keep_recent_turns" in c8:
            try:
                config.keep_recent_turns = max(2, int(c8["keep_recent_turns"]))
            except (TypeError, ValueError):
                pass
        return config
