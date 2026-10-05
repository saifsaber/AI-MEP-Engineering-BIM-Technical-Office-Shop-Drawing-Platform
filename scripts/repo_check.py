#!/usr/bin/env python3
"""Repository governance check (stdlib only, no installs).

Validates the operational memory described in docs/source-plan (plan v2.0, pp. 73-78, 91-93):
  * PROJECT_STATE.json, task files and the requirements map against schemas/core/*.schema.json
  * task dependencies and requirement links resolve; no task is 'verified' without evidence
  * every consolidated requirement REQ-C01..C33 exists
  * the source PDF matches its recorded SHA-256
  * required governance files exist and relative Markdown links are not broken
  * no obvious secrets are committed
  * vendored third-party skills carry a licence and PROVENANCE.json, and contain no Claude settings, active MCP
    configs, unaudited prebuilt binaries (hash must match an audited_binaries entry), or files over 10 MB
    (25 MB for reference PDFs)

Usage:
  python3 scripts/repo_check.py            # check, exit 1 on any failure
  python3 scripts/repo_check.py --render   # also regenerate requirements/COVERAGE.md
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

GOVERNANCE_FILES = [
    "README.md", "MASTER.md", "AGENTS.md", "PERMISSIONS.md", "TASK_PROTOCOL.md",
    "CONTEXT_INDEX.md", "CURRENT_FOCUS.md", "CHANGELOG.md", "ROADMAP.md", "PROJECT_STATE.json",
    "docs/source-plan/SOURCE_PLAN.md", "docs/roles/ROLE_REGISTRY.md", "docs/architecture/MODULES.md",
    "docs/decisions/OWNER_DECISIONS.md", "security/task-summary.md", "requirements/requirements.json",
]
SOURCE_PDF = "docs/source-plan/AI-MEP-Platform-Master-Plan-AR-v2.pdf"
# Vendored third-party content is checked by file names only (licence, provenance, forbidden configs, size);
# our own link and secret scans do not read it.
VENDORED_DIRS = ("third_party", ".claude/skills")
VENDOR_ROOT = "third_party/skills"
FORBIDDEN_VENDORED_NAMES = {".mcp.json"}
FORBIDDEN_VENDORED_SUFFIXES = {".exe", ".dll", ".so", ".dylib"}
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_REFERENCE_PDF_BYTES = 25 * 1024 * 1024  # vendored reference books/manuals
SECRET_PATTERNS = [
    re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{30,}"),
]

errors: list[str] = []


def fail(msg: str) -> None:
    errors.append(msg)


def load_json(rel: str):
    try:
        return json.loads((ROOT / rel).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"{rel}: cannot load JSON ({exc})")
        return None


_TYPES = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool, "null": type(None)}


def validate(value, schema: dict, where: str) -> None:
    """Minimal JSON Schema subset: type, required, properties, additionalProperties=false, enum, items, pattern."""
    types = schema.get("type")
    if types is not None:
        allowed = types if isinstance(types, list) else [types]
        ok = any(isinstance(value, _TYPES[t]) and not (t == "integer" and isinstance(value, bool)) for t in allowed)
        if not ok:
            fail(f"{where}: expected {allowed}, got {type(value).__name__}")
            return
    if "enum" in schema and value not in schema["enum"]:
        fail(f"{where}: {value!r} not in {schema['enum']}")
    if "pattern" in schema and isinstance(value, str) and not re.search(schema["pattern"], value):
        fail(f"{where}: {value!r} does not match {schema['pattern']}")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                fail(f"{where}: missing required field '{key}'")
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    fail(f"{where}: unexpected field '{key}'")
        for key, sub in props.items():
            if key in value:
                validate(value[key], sub, f"{where}.{key}")
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            validate(item, schema["items"], f"{where}[{i}]")


def check_files_exist() -> None:
    for rel in GOVERNANCE_FILES:
        if not (ROOT / rel).is_file():
            fail(f"missing governance file: {rel}")


def check_source_pdf() -> None:
    pdf = ROOT / SOURCE_PDF
    record = ROOT / (SOURCE_PDF + ".sha256")
    if not pdf.is_file() or not record.is_file():
        fail("source PDF or its .sha256 record is missing")
        return
    expected = record.read_text().split()[0]
    actual = hashlib.sha256(pdf.read_bytes()).hexdigest()
    if expected != actual:
        fail(f"source PDF hash mismatch: recorded {expected}, actual {actual}")


def check_requirements_and_tasks() -> tuple[dict, dict]:
    req_doc = load_json("requirements/requirements.json")
    req_schema = load_json("schemas/core/requirements.schema.json")
    task_schema = load_json("schemas/core/task.schema.json")
    reqs: dict = {}
    tasks: dict = {}
    if req_doc and req_schema:
        validate(req_doc, req_schema, "requirements.json")
        for r in req_doc.get("requirements", []):
            if r["id"] in reqs:
                fail(f"duplicate requirement id {r['id']}")
            reqs[r["id"]] = r
        for n in range(1, 34):
            if f"REQ-C{n:02d}" not in reqs:
                fail(f"consolidated requirement REQ-C{n:02d} missing")
    for path in sorted((ROOT / "tasks").glob("*/task.json")):
        task = load_json(str(path.relative_to(ROOT)))
        if task is None or task_schema is None:
            continue
        rel = str(path.relative_to(ROOT))
        validate(task, task_schema, rel)
        if task.get("id") != path.parent.name:
            fail(f"{rel}: id {task.get('id')} does not match folder name")
        tasks[task["id"]] = task
    for tid, task in tasks.items():
        for dep in task["dependencies"]:
            if dep not in tasks:
                fail(f"task {tid}: unknown dependency {dep}")
        for rid in task["requirement_ids"]:
            if rid not in reqs:
                fail(f"task {tid}: unknown requirement {rid}")
        if task["status"] == "verified" and not task["evidence"]:
            fail(f"task {tid}: 'verified' without evidence")
        if task["status"] in ("ready", "in_progress"):
            unverified = [d for d in task["dependencies"] if tasks.get(d, {}).get("status") != "verified"]
            if unverified:
                fail(f"task {tid}: status {task['status']} but dependencies not verified: {unverified}")
    for rid, r in reqs.items():
        for tid in r["tasks"]:
            if tid not in tasks:
                fail(f"{rid}: links unknown task {tid}")
    check_cycles(tasks)
    return reqs, tasks


def check_cycles(tasks: dict) -> None:
    state: dict[str, int] = {}

    def visit(tid: str, stack: list[str]) -> None:
        if state.get(tid) == 1:
            fail(f"dependency cycle: {' -> '.join(stack + [tid])}")
            return
        if state.get(tid) == 2 or tid not in tasks:
            return
        state[tid] = 1
        for dep in tasks[tid]["dependencies"]:
            visit(dep, stack + [tid])
        state[tid] = 2

    for tid in tasks:
        visit(tid, [])


def check_state(tasks: dict) -> None:
    state = load_json("PROJECT_STATE.json")
    schema = load_json("schemas/core/project_state.schema.json")
    if state is None or schema is None:
        return
    validate(state, schema, "PROJECT_STATE.json")
    listed = list(state.get("completed_tasks", [])) + list(state.get("active_tasks", []))
    listed += [b["id"] for b in state.get("blocked_tasks", []) if isinstance(b, dict) and "id" in b]
    for tid in listed:
        if tid not in tasks:
            fail(f"PROJECT_STATE.json references unknown task {tid}")
    for tid in state.get("completed_tasks", []):
        if tasks.get(tid, {}).get("status") != "verified":
            fail(f"PROJECT_STATE.json lists {tid} as completed but task status is not 'verified'")


LINK = re.compile(r"\[[^\]]*\]\(([^)#\s]+)(?:#[^)]*)?\)")


def is_vendored(path: Path) -> bool:
    rel = path.relative_to(ROOT).as_posix()
    return any(rel == d or rel.startswith(d + "/") for d in VENDORED_DIRS)


def check_markdown_links() -> None:
    for md in ROOT.rglob("*.md"):
        if ".git" in md.parts or is_vendored(md):
            continue
        for target in LINK.findall(md.read_text(encoding="utf-8")):
            if re.match(r"^[a-z]+:", target):
                continue
            if not (md.parent / target).exists():
                fail(f"{md.relative_to(ROOT)}: broken link -> {target}")


def check_secrets() -> None:
    for path in ROOT.rglob("*"):
        if ".git" in path.parts or not path.is_file() or path.suffix in {".pdf"} or is_vendored(path):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for pat in SECRET_PATTERNS:
            if pat.search(text):
                fail(f"possible secret in {path.relative_to(ROOT)} ({pat.pattern[:20]}...)")


def check_vendored() -> None:
    """Policy checks on third-party skills using file names and our own PROVENANCE.json only."""
    root = ROOT / VENDOR_ROOT
    audited: dict[str, str] = {}  # sha256 -> audit report path
    if root.is_dir():
        for src in sorted(p for p in root.iterdir() if p.is_dir()):
            rel = src.relative_to(ROOT)
            prov = src / "PROVENANCE.json"
            if not prov.is_file():
                fail(f"{rel}: missing PROVENANCE.json")
            else:
                data = load_json(str(prov.relative_to(ROOT))) or {}
                for key in ("source", "commit", "licence", "priority", "approved_by"):
                    if key not in data:
                        fail(f"{rel}/PROVENANCE.json: missing '{key}'")
                for item in data.get("audited_binaries", []):
                    if not isinstance(item, dict) or not {"path", "sha256", "audit"} <= item.keys():
                        fail(f"{rel}/PROVENANCE.json: audited_binaries entries need path, sha256 and audit")
                        continue
                    if not (ROOT / item["audit"]).is_file():
                        fail(f"{rel}/PROVENANCE.json: audit report {item['audit']} not found")
                    audited[item["sha256"]] = item["audit"]
            has_licence = any(re.match(r"(?i)^(licen[cs]e|copying)", n.name) for n in src.iterdir())
            per_skill = any(src.glob("skills/*/LICENSE*"))
            if not (has_licence or per_skill):
                fail(f"{rel}: no licence file")
    for d in VENDORED_DIRS:
        base = ROOT / d
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(ROOT)
            if path.name in FORBIDDEN_VENDORED_NAMES:
                fail(f"{rel}: active MCP config is not allowed in vendored content (rename to *.example)")
            if path.suffix.lower() in FORBIDDEN_VENDORED_SUFFIXES:
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if digest not in audited:
                    fail(f"{rel}: prebuilt binary without a matching audited_binaries entry (sha256 {digest})")
            if path.parent.name == ".claude" and path.name.startswith("settings"):
                fail(f"{rel}: vendored Claude settings file is not allowed")
            limit = MAX_REFERENCE_PDF_BYTES if path.suffix.lower() == ".pdf" else MAX_FILE_BYTES
            if path.stat().st_size > limit:
                fail(f"{rel}: larger than {limit // (1024 * 1024)} MB")


def render_coverage(reqs: dict) -> None:
    lines = [
        "# Requirements coverage map",
        "",
        "Generated by `python3 scripts/repo_check.py --render` from [requirements.json](requirements.json). "
        "Do not edit by hand.",
        "",
        "This maps every plan requirement to milestones, tasks and acceptance evidence. It is **not** a claim that "
        "anything is implemented: `verified` requires real evidence on an integration commit.",
        "",
        "| ID | Requirement | Plan pages | Milestones | Tasks | Acceptance evidence | Status |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in reqs.values():
        tasks = ", ".join(r["tasks"]) or "_not yet scheduled_"
        pages = ", ".join(str(p) for p in r["source_pages"])
        lines.append(f"| {r['id']} | {r['title']} | {pages} | {', '.join(r['milestones'])} | {tasks} | "
                     f"{r['acceptance']} | {r['status']} |")
    (ROOT / "requirements" / "COVERAGE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    check_files_exist()
    check_source_pdf()
    reqs, tasks = check_requirements_and_tasks()
    check_state(tasks)
    if "--render" in sys.argv:
        render_coverage(reqs)
    check_markdown_links()
    check_secrets()
    check_vendored()
    if errors:
        print(f"repo_check: {len(errors)} problem(s)")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"repo_check: OK ({len(reqs)} requirements, {len(tasks)} tasks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
