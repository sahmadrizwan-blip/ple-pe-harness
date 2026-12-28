"""Source-Traced Hard-Constraint Register (`constraints.json`) enforcing Eq. 1's G=1 gate.

In PLE's co-authored scoring formula:
    s = 0.4 * p + 0.6 * G * O'
where G = 1 iff EVERY hard constraint passes. Violating even one hard constraint
zeros out the entire 60% objective term.

This module tracks:
- Every hard & soft constraint with exact source file, clause/page citation,
  threshold, units, tolerance, verification status, and measured value.
- Required deliverables (paths, formats, forbidden .odt/.ods/.odp check).
- Objective value tracking & atomic feasible snapshot metadata for rollback.
- Persistence strictly under `/tmp` (never `/opt/harness`, respecting RO rootfs).
"""

from __future__ import annotations

import dataclasses
import json
import os
import pathlib
import time
from typing import Any

VALID_KINDS = frozenset({"hard", "soft"})
VALID_STATUSES = frozenset({"pending", "pass", "fail"})
FORBIDDEN_OFFICE_EXTS = frozenset({".odt", ".ods", ".odp"})


@dataclasses.dataclass
class ConstraintItem:
    id: str
    kind: str  # "hard" or "soft"
    description: str
    source_file: str
    clause_or_page: str = ""
    threshold: str = ""
    units: str = ""
    tolerance: str = ""
    status: str = "pending"  # "pending", "pass", "fail"
    measured_value: str = ""
    evidence: str = ""

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ConstraintItem:
        kind = str(data.get("kind") or "hard").lower()
        if kind not in VALID_KINDS:
            kind = "hard"
        status = str(data.get("status") or "pending").lower()
        if status not in VALID_STATUSES:
            status = "pending"
        return cls(
            id=str(data["id"]),
            kind=kind,
            description=str(data.get("description") or ""),
            source_file=str(data.get("source_file") or ""),
            clause_or_page=str(data.get("clause_or_page") or ""),
            threshold=str(data.get("threshold") or ""),
            units=str(data.get("units") or ""),
            tolerance=str(data.get("tolerance") or ""),
            status=status,
            measured_value=str(data.get("measured_value") or ""),
            evidence=str(data.get("evidence") or ""),
        )


@dataclasses.dataclass
class DeliverableSpec:
    path: str
    format: str = ""
    required: bool = True
    verified: bool = False
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


class ConstraintRegister:
    """In-memory and `/tmp`-persisted source-traced constraint register."""

    def __init__(self, state_dir: str | pathlib.Path, require_hard_constraints: bool = False):
        self.state_dir = pathlib.Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.state_dir / "constraints.json"
        self.require_hard_constraints = bool(require_hard_constraints)
        self.constraints: dict[str, ConstraintItem] = {}
        self.deliverables: dict[str, DeliverableSpec] = {}
        self.objective_name: str = ""
        self.objective_direction: str = "min"  # "min" or "max"
        self.best_feasible_objective: float | None = None
        self.best_feasible_snapshot_dir: str = ""
        self.best_feasible_timestamp: float | None = None
        self.cutoff_date: str = ""
        self.governing_revisions: list[str] = []

    def upsert_constraint(self, item: ConstraintItem | dict[str, Any]) -> ConstraintItem:
        obj = item if isinstance(item, ConstraintItem) else ConstraintItem.from_dict(item)
        if not obj.id.strip():
            raise ValueError("Constraint id must be non-empty")
        if not obj.source_file.strip():
            raise ValueError(f"Constraint '{obj.id}' must include a source_file citation")
        self.constraints[obj.id] = obj
        self.save()
        return obj

    def update_status(
        self,
        constraint_id: str,
        status: str,
        measured_value: str = "",
        evidence: str = "",
    ) -> ConstraintItem:
        if constraint_id not in self.constraints:
            raise KeyError(f"Unknown constraint_id: {constraint_id}")
        st = status.lower().strip()
        if st not in VALID_STATUSES:
            raise ValueError(f"Invalid status '{status}'; must be one of {sorted(VALID_STATUSES)}")
        item = self.constraints[constraint_id]
        item.status = st
        if measured_value:
            item.measured_value = measured_value
        if evidence:
            item.evidence = evidence
        self.save()
        return item

    def register_deliverable(self, path: str, fmt: str = "", required: bool = True, notes: str = "") -> DeliverableSpec:
        ext = pathlib.Path(path).suffix.lower()
        if ext in FORBIDDEN_OFFICE_EXTS:
            raise ValueError(
                f"Deliverable '{path}' uses unsupported format '{ext}'; use .docx/.xlsx/.pptx/.pdf/.csv/.md instead."
            )
        spec = DeliverableSpec(path=path, format=fmt or ext.lstrip("."), required=required, notes=notes)
        self.deliverables[path] = spec
        self.save()
        return spec

    def hard_constraints(self) -> list[ConstraintItem]:
        return [c for c in self.constraints.values() if c.kind == "hard"]

    def soft_constraints(self) -> list[ConstraintItem]:
        return [c for c in self.constraints.values() if c.kind == "soft"]

    def hard_gate_g(self, require_non_empty: bool | None = None) -> int:
        """Computes Eq. 1's binary hard-constraint gate G in {0, 1}.

        When `require_non_empty` (or `self.require_hard_constraints` on Family A/B) is True,
        an empty constraint register returns `0` so skipping `register_constraint` cannot bypass `G=1`.
        """
        hards = self.hard_constraints()
        must_have = self.require_hard_constraints if require_non_empty is None else bool(require_non_empty)
        if not hards:
            return 0 if must_have else 1
        return 1 if all(c.status == "pass" for c in hards) else 0

    def satisfaction_fraction_p(self) -> float:
        """Computes Eq. 1's total constraint-satisfaction fraction p in [0, 1]."""
        total = len(self.constraints)
        if total == 0:
            return 0.0 if self.require_hard_constraints else 1.0
        passed = sum(1 for c in self.constraints.values() if c.status == "pass")
        return passed / total

    def failing_or_pending_hard(self) -> list[ConstraintItem]:
        return [c for c in self.hard_constraints() if c.status != "pass"]

    def is_better_objective(self, candidate: float) -> bool:
        """Returns True if `candidate` strictly improves over `best_feasible_objective`."""
        if self.best_feasible_objective is None:
            return True
        if self.objective_direction == "max":
            return candidate > self.best_feasible_objective
        return candidate < self.best_feasible_objective

    def record_feasible_snapshot(self, snapshot_dir: str, objective_value: float | None = None) -> bool:
        """Records an atomic feasible snapshot ONLY when G=1 and objective improves (if set)."""
        if self.hard_gate_g() != 1:
            return False
        if objective_value is not None and not self.is_better_objective(objective_value):
            return False
        self.best_feasible_snapshot_dir = snapshot_dir
        if objective_value is not None:
            self.best_feasible_objective = objective_value
        self.best_feasible_timestamp = time.time()
        self.save()
        return True

    def summary(self) -> dict[str, Any]:
        hards = self.hard_constraints()
        softs = self.soft_constraints()
        return {
            "G": self.hard_gate_g(),
            "p": round(self.satisfaction_fraction_p(), 4),
            "hard_total": len(hards),
            "hard_pass": sum(1 for c in hards if c.status == "pass"),
            "hard_fail": sum(1 for c in hards if c.status == "fail"),
            "hard_pending": sum(1 for c in hards if c.status == "pending"),
            "soft_total": len(softs),
            "soft_pass": sum(1 for c in softs if c.status == "pass"),
            "deliverables_count": len(self.deliverables),
            "objective_name": self.objective_name,
            "best_feasible_objective": self.best_feasible_objective,
            "best_feasible_snapshot_dir": self.best_feasible_snapshot_dir,
        }

    def compact_markdown(self) -> str:
        """Compact summary for injection into compaction checkpoints & verifier prompts."""
        s = self.summary()
        lines = [
            f"### Constraint Register Summary (G={s['G']}, p={s['p']:.2%})",
            f"- Hard constraints: {s['hard_pass']}/{s['hard_total']} pass ({s['hard_fail']} fail, {s['hard_pending']} pending)",
            f"- Soft constraints: {s['soft_pass']}/{s['soft_total']} pass",
        ]
        if self.objective_name:
            lines.append(
                f"- Objective ({self.objective_direction}): {self.objective_name} | best feasible = {self.best_feasible_objective}"
            )
        if self.cutoff_date:
            lines.append(f"- Governing cutoff date: {self.cutoff_date}")
        if self.deliverables:
            lines.append("- Registered deliverables: " + ", ".join(sorted(self.deliverables.keys())))
        blockers = self.failing_or_pending_hard()
        if blockers:
            lines.append("- Unsatisfied hard constraints:")
            for b in blockers[:15]:
                lines.append(
                    f"  - [{b.id}] ({b.status}) {b.description} | src: {b.source_file} {b.clause_or_page} | limit: {b.threshold} {b.units}"
                )
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": self.summary(),
            "require_hard_constraints": self.require_hard_constraints,
            "cutoff_date": self.cutoff_date,
            "governing_revisions": self.governing_revisions,
            "objective": {
                "name": self.objective_name,
                "direction": self.objective_direction,
                "best_feasible": self.best_feasible_objective,
                "best_feasible_snapshot_dir": self.best_feasible_snapshot_dir,
                "best_feasible_timestamp": self.best_feasible_timestamp,
            },
            "deliverables": {k: v.to_dict() for k, v in self.deliverables.items()},
            "constraints": [c.to_dict() for c in self.constraints.values()],
        }

    def save(self) -> None:
        tmp_path = self.path.with_suffix(".json.tmp")
        tmp_path.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp_path, self.path)

    @classmethod
    def load(cls, state_dir: str | pathlib.Path) -> ConstraintRegister:
        reg = cls(state_dir)
        if not reg.path.exists():
            return reg
        data = json.loads(reg.path.read_text(encoding="utf-8"))
        reg.require_hard_constraints = bool(data.get("require_hard_constraints", False))
        reg.cutoff_date = str(data.get("cutoff_date") or "")
        reg.governing_revisions = list(data.get("governing_revisions") or [])
        obj = data.get("objective") or {}
        reg.objective_name = str(obj.get("name") or "")
        reg.objective_direction = str(obj.get("direction") or "min")
        reg.best_feasible_objective = obj.get("best_feasible")
        reg.best_feasible_snapshot_dir = str(obj.get("best_feasible_snapshot_dir") or "")
        reg.best_feasible_timestamp = obj.get("best_feasible_timestamp")
        for path, d in (data.get("deliverables") or {}).items():
            reg.deliverables[path] = DeliverableSpec(**d)
        for item in data.get("constraints") or []:
            c = ConstraintItem.from_dict(item)
            reg.constraints[c.id] = c
        return reg
