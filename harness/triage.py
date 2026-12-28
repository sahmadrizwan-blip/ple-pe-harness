"""Phase 1 Auto-Triage: Task family classification & workspace corpus/revision discovery.

Classifies any PLE task into one of the four architectural families:
- Family A (`corrino_zip`): `submission.zip` engineering packages (Eq. 1 G=1 gate)
- Family B (`bim_ifc`): 3D BIM/IFC4 modeling & clash-free routing (`solution.py` or `model.ifc`)
- Family C (`standalone_rubric`): Standalone file-system rubric tasks (`/app/files/` + `final_message`)
- Family D (`mcp_world`): Enterprise world-environment MCP rubric tasks (8-13 live MCP servers + DB/app state)
"""

from __future__ import annotations

import dataclasses
import pathlib
import re
from typing import Any

FAMILY_A = "family_a_corrino_zip"
FAMILY_B = "family_b_bim_ifc"
FAMILY_C = "family_c_standalone_rubric"
FAMILY_D = "family_d_mcp_world"

DISCIPLINE_ELECTRICAL = "electrical"
DISCIPLINE_STRUCTURAL_CIVIL = "structural_civil"
DISCIPLINE_MECHANICAL = "mechanical"
DISCIPLINE_GENERAL = "general"

SKILLS_DIR = pathlib.Path(__file__).resolve().parent / "skills"

FAMILY_SKILL_MAP: dict[str, str] = {
    FAMILY_A: "corrino_eq1.md",
    FAMILY_B: "bim_ifc4.md",
    FAMILY_D: "mcp_world_db.md",
}

DISCIPLINE_SKILL_MAP: dict[str, str] = {
    DISCIPLINE_ELECTRICAL: "electrical.md",
    DISCIPLINE_STRUCTURAL_CIVIL: "structural_civil.md",
    DISCIPLINE_MECHANICAL: "mechanical.md",
}

DATE_RE = re.compile(
    r"\b(?:as of|dated|date:|deadline|by|on)\s+([0-1]?\d/[0-3]?\d/20\d{2}|20\d{2}-[0-1]\d-[0-3]\d|[A-Z][a-z]+\s+\d{1,2},?\s+20\d{2})\b",
    re.I,
)
DELIVERABLE_PATH_RE = re.compile(
    r"(?:/[A-Za-z0-9_.-]+)+(?:\.(?:zip|py|ifc|docx|xlsx|pdf|csv|json|md|dxf|txt))",
)

_OUTPUT_VERBS_RE = re.compile(
    r"\b(?:write|save|produce|deliver|create|output|generate|submit|export|place|store|package|named|as)\b",
    re.I,
)
_INPUT_VERBS_RE = re.compile(
    r"\b(?:read|reads|from|located\s+(?:at|in)|provided\s+(?:in|at)|given\s+(?:in|at)|see|refer\s+to|review|inspect|parse|existing|baseline|input\s+file|source\s+file|reference\s+file)\b",
    re.I,
)
_OUTPUT_DIR_HINTS = ("/output/", "/outputs/", "/submission/", "/submissions/", "/deliverables/")
_OUTPUT_BASENAMES = frozenset({"submission.zip", "solution.py", "model.ifc"})
_INPUT_DIR_HINTS = (
    "/input/",
    "/inputs/",
    "/ref/",
    "/reference/",
    "/references/",
    "/docs/",
    "/specs/",
    "/drawings/",
    "/emails/",
    "/baseline/",
    "/archive/",
    "/data/",
)
_DOUBLE_PREFIX_RE = re.compile(r"^(/[^/]+)\1(/.*)$")

_ELECTRICAL_KW = (
    "nec",
    "ampacity",
    "voltage drop",
    "ductbank",
    "conduit",
    "switchgear",
    "transformer",
    "feeder",
    "panelboard",
    "photometric",
    ".ies",
    "div 26",
    "division 26",
    "interconnection",
    "pto",
    "active queue",
    "ami load",
    "pv ",
    "solar",
    "der ",
    "kv ",
    "mv ",
    "lv cable",
    "ocpd",
)
_STRUCTURAL_CIVIL_KW = (
    "asce 7",
    "asce7",
    "diaphragm",
    "lrfd",
    "asd",
    "steel deck",
    "sdi ",
    "footing",
    "geotech",
    "bearing pressure",
    "proctor",
    "31 20 00",
    "drainage",
    "hgl",
    "spillway",
    "weir",
    "freeboard",
    "detention",
    "eor",
    "seismic",
    "wind load",
    "structural",
    "culvert",
    "grading",
)
_MECHANICAL_KW = (
    "hvac",
    "cooling tower",
    "coolprop",
    "chiller",
    "psychrometric",
    "femp",
    "lcc",
    "life-cycle cost",
    "life cycle cost",
    "pcw",
    "flush velocity",
    "reynolds",
    "pump curve",
    "astm e119",
    "furnace",
    "thermocouple",
    "les ",
    "plume",
    "cfd",
    "puffing",
    "ashrae",
    "hydronic",
    "ductwork",
)


def detect_discipline(instruction: str) -> str:
    """Classifies the primary engineering discipline by keyword weight."""
    low = (instruction or "").lower()
    scores = {
        DISCIPLINE_ELECTRICAL: sum(1 for kw in _ELECTRICAL_KW if kw in low),
        DISCIPLINE_STRUCTURAL_CIVIL: sum(1 for kw in _STRUCTURAL_CIVIL_KW if kw in low),
        DISCIPLINE_MECHANICAL: sum(1 for kw in _MECHANICAL_KW if kw in low),
    }
    best_disc, best_score = max(scores.items(), key=lambda kv: kv[1])
    return best_disc if best_score > 0 else DISCIPLINE_GENERAL


def select_skill_files(family: str, discipline: str) -> list[str]:
    """Selects at most 2 skill files: 1 family skill + 1 discipline skill (never dumps all 6)."""
    chosen: list[str] = []
    fam_skill = FAMILY_SKILL_MAP.get(family)
    if fam_skill:
        chosen.append(fam_skill)
    disc_skill = DISCIPLINE_SKILL_MAP.get(discipline)
    if disc_skill and disc_skill not in chosen:
        chosen.append(disc_skill)
    return chosen


def load_selected_skills(family: str, discipline: str, skills_dir: pathlib.Path = SKILLS_DIR) -> tuple[list[str], str]:
    """Loads ONLY the selected 1 family + 1 discipline skill markdown files."""
    files = select_skill_files(family, discipline)
    loaded_names: list[str] = []
    chunks: list[str] = []
    for fname in files:
        p = skills_dir / fname
        if p.is_file():
            txt = p.read_text(encoding="utf-8", errors="replace").strip()
            if txt:
                loaded_names.append(fname)
                chunks.append(txt)
    return loaded_names, "\n\n".join(chunks)


def _is_likely_deliverable_path(text: str, match: re.Match[str]) -> bool:
    """Distinguishes output deliverable paths from read-only input/reference paths."""
    path = match.group(0)
    low_path = path.lower()
    basename = pathlib.PurePosixPath(low_path).name

    # Strong output path signals always win
    if basename in _OUTPUT_BASENAMES or any(h in low_path for h in _OUTPUT_DIR_HINTS):
        return True

    # Look at the preceding clause (~80 chars)
    prefix = text[max(0, match.start() - 80) : match.start()]
    out_matches = list(_OUTPUT_VERBS_RE.finditer(prefix))
    in_matches = list(_INPUT_VERBS_RE.finditer(prefix))
    last_out = out_matches[-1].end() if out_matches else -1
    last_in = in_matches[-1].end() if in_matches else -1

    # Strong input directory hints reject unless immediately preceded by an output verb
    if any(h in low_path for h in _INPUT_DIR_HINTS):
        return last_out > last_in and last_out >= 0

    if last_in > last_out:
        return False
    if last_out > last_in:
        return True

    # Ambiguous bare path (no verb): do not auto-register as a required deliverable
    return False


def extract_deliverable_candidates(text: str) -> tuple[list[str], list[list[str]]]:
    """Extracts candidate output deliverable paths and groups alternative double-paths."""
    found: list[str] = []
    seen: set[str] = set()
    for m in DELIVERABLE_PATH_RE.finditer(text or ""):
        p = m.group(0)
        if p in seen:
            continue
        if _is_likely_deliverable_path(text, m):
            seen.add(p)
            found.append(p)

    # Group double-prefix alternatives (e.g. /filesystem/foo/output/submission.zip vs /filesystem/filesystem/foo/output/submission.zip)
    alt_groups: list[list[str]] = []
    grouped: set[str] = set()
    by_canonical: dict[str, list[str]] = {}
    for p in found:
        canon = _DOUBLE_PREFIX_RE.sub(r"\1\2", p)
        by_canonical.setdefault(canon, []).append(p)
    for canon, members in by_canonical.items():
        if len(members) > 1:
            alt_groups.append(sorted(members))
            grouped.update(members)

    # Keep only canonical / non-duplicate primary paths in detected_deliverable_paths
    primary_paths: list[str] = []
    for p in sorted(found):
        if p in grouped:
            continue
        primary_paths.append(p)
    for grp in alt_groups:
        # Prefer the shorter canonical path as the primary registration
        primary_paths.append(min(grp, key=len))

    return sorted(set(primary_paths)), alt_groups


@dataclasses.dataclass
class TriageResult:
    family: str
    final_message_graded: bool
    has_mcp: bool
    mcp_server_count: int
    detected_deliverable_paths: list[str]
    detected_dates: list[str]
    db_mutation_likely: bool
    strategy_notes: list[str]
    discipline: str = DISCIPLINE_GENERAL
    selected_skills: list[str] = dataclasses.field(default_factory=list)
    alternative_deliverable_groups: list[list[str]] = dataclasses.field(default_factory=list)

    def to_markdown(self) -> str:
        lines = [
            "### Phase 1 Auto-Triage",
            f"- **Task Family:** `{self.family}` | **Discipline:** `{self.discipline}`",
            f"- **Final Message Graded:** `{self.final_message_graded}`",
            f"- **MCP Servers:** {self.mcp_server_count} (live DB/app mutation likely: `{self.db_mutation_likely}`)",
        ]
        if self.selected_skills:
            lines.append("- **Loaded Domain Skills (Selective 1+1):** " + ", ".join(self.selected_skills))
        if self.detected_deliverable_paths:
            lines.append("- **Candidate Deliverable Paths:** " + ", ".join(self.detected_deliverable_paths[:10]))
        if self.alternative_deliverable_groups:
            alt_str = "; ".join(" OR ".join(g) for g in self.alternative_deliverable_groups)
            lines.append(f"- **Alternative Deliverable Path Groups:** {alt_str}")
        if self.detected_dates:
            lines.append("- **Detected Cutoff/Action Dates:** " + ", ".join(self.detected_dates[:6]))
        lines.append("- **Family-Specific Playbook:**")
        for note in self.strategy_notes:
            lines.append(f"  - {note}")
        return "\n".join(lines)


def classify_task(
    instruction: str,
    workdir: str = "/app",
    mcp_servers: list[dict[str, Any]] | None = None,
) -> TriageResult:
    """Deterministically classifies a PLE task into Family A, B, C, or D + discipline."""
    text = instruction or ""
    low = text.lower()
    servers = mcp_servers or []
    has_mcp = len(servers) > 0

    paths, alt_groups = extract_deliverable_candidates(text)
    dates = sorted(set(m.group(1) for m in DATE_RE.finditer(text)))
    discipline = detect_discipline(text)

    db_mutation_keywords = (
        "close the case",
        "close tracking",
        "open a work package",
        "open work package",
        "create a work package",
        "reply via email",
        "send an email",
        "send email",
        "update openproject",
        "update the ticket",
        "upload to nextcloud",
        "post to wiki",
    )
    db_mutation_likely = has_mcp and any(k in low for k in db_mutation_keywords)

    # Classification priority: D (MCP) -> B (BIM/IFC) -> A (corrino/zip) -> C (standalone rubric)
    if has_mcp:
        family = FAMILY_D
        final_msg_graded = True
        notes = [
            "Use lazy MCP discovery (`mcp_find` -> `mcp_schema` -> `mcp_call`) — NEVER request raw bulk schemas.",
            "Triage `.eml` emails, revision numbers (Rev.1 vs Rev.2), and exact cutoff dates BEFORE drafting.",
            "If the prompt requests closing a case, opening a work package, emailing, or updating an app, execute the live MCP tool mutations (DB diffs are graded!).",
            "Deliver only `.docx`/`.xlsx`/`.pdf`/`.md`/`.csv` (NEVER `.odt`/`.ods`/`.odp`), and write a thorough, evidence-cited `final_message`.",
        ]
    elif (
        "submission/model.ifc" in low
        or "dcd_networks" in low
        or ("solution.py" in low and ("ifc" in low or "clash" in low or "data hall" in low or "mep" in low))
    ):
        family = FAMILY_B
        final_msg_graded = False
        notes = [
            "Mandatory Gate 0: validate generated IFC4 model with `ifcopenshell.validate.validate(model, express_rules=True)`.",
            "Verify SI units (`ifcopenshell.geom` outputs metres), zero 3D clashes, 100% equipment connectivity, and clearance envelopes.",
            "For raster floor-plan PNGs, inspect targeted high-DPI crops with rolling image eviction and verify grid offsets programmatically.",
        ]
    elif (
        "submission.zip" in low
        or "output/submission.zip" in low
        or "constraint register" in low
        or "design basis" in low
        or "paper_score" in low
    ):
        family = FAMILY_A
        final_msg_graded = False
        notes = [
            "Eq. 1 scoring (`s = 0.4*p + 0.6*G*O'`): violating even ONE hard constraint zeroes out the 60% objective term (G=0).",
            "Build `constraints.json` with source-file + clause citations, tolerances, and units BEFORE solving.",
            "Materialize a complete, verified feasible `output/submission.zip` early, snapshot it, then optimize objective with atomic rollback.",
            "Check exact deliverable path carefully (avoid double `/filesystem/filesystem/...` mistakes unless explicitly required).",
        ]
    else:
        family = FAMILY_C
        final_msg_graded = True
        notes = [
            "Audit all emails (`.eml`), superseded revisions, and amended numbers before computing.",
            "Cross-check every headline number in `.docx`/`.pdf` memos against calculation spreadsheets.",
            "Deliver only `.docx`/`.xlsx`/`.pdf`/`.md`/`.csv` (NEVER `.odt`/`.ods`/`.odp`), and write a complete, rubric-aligned `final_message`.",
        ]

    selected_skills = select_skill_files(family, discipline)

    return TriageResult(
        family=family,
        final_message_graded=final_msg_graded,
        has_mcp=has_mcp,
        mcp_server_count=len(servers),
        detected_deliverable_paths=paths,
        detected_dates=dates,
        db_mutation_likely=db_mutation_likely,
        strategy_notes=notes,
        discipline=discipline,
        selected_skills=selected_skills,
        alternative_deliverable_groups=alt_groups,
    )


def build_corpus_discovery_command(workdir: str = "/app") -> str:
    """Returns a fast, deterministic Python one-liner to catalog workspace files & revisions."""
    # Runs inside the task container (python3 is guaranteed in all 29 task images).
    script = (
        "import json, os, re\n"
        f"root = {workdir!r}\n"
        "rev_re = re.compile(r'(rev[._\\s-]*\\d+|superseded|addendum|amended|final|ifc|for[._\\s-]*construction|rfi|eor|draft)', re.I)\n"
        "by_ext, flagged, emails, total = {}, [], [], 0\n"
        "for dp, dirs, files in os.walk(root):\n"
        "    dirs[:] = [d for d in sorted(dirs) if d not in ('.git', '__pycache__', 'node_modules', '.venv')]\n"
        "    for fn in sorted(files):\n"
        "        fp = os.path.join(dp, fn)\n"
        "        rel = os.path.relpath(fp, root)\n"
        "        ext = os.path.splitext(fn)[1].lower() or '(none)'\n"
        "        try:\n"
        "            sz = os.path.getsize(fp)\n"
        "        except OSError:\n"
        "            sz = -1\n"
        "        by_ext[ext] = by_ext.get(ext, 0) + 1\n"
        "        total += 1\n"
        "        if ext == '.eml':\n"
        "            emails.append({'path': rel, 'size': sz})\n"
        "        if rev_re.search(rel):\n"
        "            flagged.append({'path': rel, 'size': sz})\n"
        "print(json.dumps({'workdir': root, 'total_files': total, 'by_ext': by_ext, 'emails': emails[:40], 'revision_flagged': flagged[:60]}, indent=2))\n"
    )
    return f"python3 - <<'PY'\n{script}PY"
