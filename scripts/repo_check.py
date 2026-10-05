#!/usr/bin/env python3
"""Repository governance check (stdlib only, no installs).

Validates the operational memory described in docs/source-plan (plan v2.0, pp. 73-78, 91-93):
  * PROJECT_STATE.json, task files and the requirements map against schemas/core/*.schema.json
  * task dependencies and two-way requirement links resolve; status rules (dependencies, checkpoints, evidence)
  * every requirement REQ-C01..C33 and REQ-001..014 exists with an owner and planned tests
  * PROJECT_STATE.json agrees with the task files, ADRs and the PERMISSIONS grant log
  * the source PDF matches its recorded SHA-256
  * required governance files exist and relative Markdown links are not broken
  * task base commits exist (needs full git history; skipped with a warning in a shallow or non-git checkout)
  * no obvious secrets are committed (scans files git would commit; every file when git is unavailable)
  * vendored third-party skills carry a licence and PROVENANCE.json, and contain no Claude settings, instruction
    files (any case), active MCP configs, symlinks, unaudited prebuilt binaries (by suffix or magic bytes; the hash
    must match an audited_binaries entry), risky frontmatter (allowed-tools Bash/network/"*", hooks,
    permissionMode), or files over 10 MB (25 MB for reference PDFs)
  * our own .claude settings, agents and commands, and any root .mcp.json, do not widen permissions

Usage:
  python3 scripts/repo_check.py            # check, exit 1 on any failure
  python3 scripts/repo_check.py --render   # also regenerate requirements/COVERAGE.md
"""
from __future__ import annotations

import hashlib
import subprocess
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

GOVERNANCE_FILES = [
    "README.md", "MASTER.md", "AGENTS.md", "PERMISSIONS.md", "TASK_PROTOCOL.md",
    "CONTEXT_INDEX.md", "CURRENT_FOCUS.md", "CHANGELOG.md", "ROADMAP.md", "PROJECT_STATE.json",
    "docs/source-plan/SOURCE_PLAN.md", "docs/roles/ROLE_REGISTRY.md", "docs/architecture/MODULES.md",
    "docs/decisions/OWNER_DECISIONS.md", "security/task-summary.md", "requirements/requirements.json",
]
SOURCE_PDF = "docs/source-plan/AI-MEP-Platform-Master-Plan-AR-v2.pdf"
# Vendored third-party content: licence/provenance/forbidden-config/size checks by file name; the secret scan
# covers it too; our own Markdown link check skips it (upstream docs use their own layout).
VENDORED_DIRS = ("third_party", ".claude/skills")
VENDOR_ROOT = "third_party/skills"
# Compared case-insensitively: case-insensitive file systems load claude.md as CLAUDE.md.
FORBIDDEN_VENDORED_NAMES = {".mcp.json", "claude.md", "claude.local.md", "agents.md", "hooks.json"}
# Binaries/archives/bytecode are unreviewable as text: allowed only with a matching audited_binaries hash.
# They are recognised by suffix and by magic bytes (a binary without a suffix is still a binary).
AUDIT_REQUIRED_SUFFIXES = {".exe", ".dll", ".so", ".dylib", ".pyc", ".pyo", ".whl", ".jar", ".zip", ".gz", ".tgz", ".7z"}
BINARY_MAGIC = (b"MZ", b"\x7fELF", b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf", b"\xce\xfa\xed\xfe", b"\xcf\xfa\xed\xfe",
                b"\xca\xfe\xba\xbe", b"PK\x03\x04", b"\x1f\x8b", b"7z\xbc\xaf")
RISKY_SKILL_TOOLS = {"Bash", "WebFetch", "WebSearch", "Write", "Edit", "MultiEdit", "NotebookEdit"}
RISKY_ALLOW = re.compile(r"^\s*(\*|Bash|WebFetch|WebSearch|mcp__)")
BINARY_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".dll", ".exe", ".zip", ".pwd"}
STARTED_STATUSES = {"ready", "in_progress", "in_review", "changes_requested", "verified"}
ACTIVE_OR_DONE_STATUSES = {"in_progress", "in_review", "changes_requested", "verified"}
ACTIVE_STATUSES = {"in_progress", "in_review", "changes_requested"}
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_REFERENCE_PDF_BYTES = 25 * 1024 * 1024  # vendored reference books/manuals
SECRET_PATTERNS = [
    re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{30,}"),
]

errors: list[str] = []
warnings: list[str] = []


def fail(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    if msg not in warnings:
        warnings.append(msg)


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
    for n in range(1, 15):
        if f"REQ-{n:03d}" not in reqs:
            fail(f"traceability requirement REQ-{n:03d} missing")
    for tid, task in tasks.items():
        for dep in task["dependencies"] + task.get("verification_dependencies", []):
            if dep not in tasks:
                fail(f"task {tid}: unknown dependency {dep}")
        for rid in task["requirement_ids"]:
            if rid not in reqs:
                fail(f"task {tid}: unknown requirement {rid}")
            elif tid not in reqs[rid]["tasks"]:
                fail(f"task {tid} -> {rid} is not linked back in requirements.json")
        status = task["status"]
        if status in STARTED_STATUSES:
            unverified = [d for d in task["dependencies"] if tasks.get(d, {}).get("status") != "verified"]
            if unverified:
                fail(f"task {tid}: status {status} but dependencies not verified: {unverified}")
        if status in ACTIVE_OR_DONE_STATUSES:
            for name in ("checkpoint.json", "state-delta.json"):
                if not (ROOT / "tasks" / tid / name).is_file():
                    fail(f"task {tid}: status {status} requires tasks/{tid}/{name}")
            if task["base_commit"] is None:
                fail(f"task {tid}: status {status} requires base_commit")
            elif git_history() != "full":
                where = "shallow clone" if git_history() == "shallow" else "not a git checkout"
                warn(f"base_commit existence not checked ({where}); it needs full history "
                     "(CI checks out with fetch-depth: 0)")
            elif not git_commit_exists(task["base_commit"]):
                fail(f"task {tid}: base_commit {task['base_commit']} is not a commit in this repository")
        if status == "verified":
            if not task["evidence"]:
                fail(f"task {tid}: 'verified' without evidence")
            for ev in task["evidence"]:
                ev_path = (ROOT / ev).resolve()
                if not ev_path.is_file() or ROOT not in ev_path.parents:
                    fail(f"task {tid}: evidence must be an existing file inside the repository: {ev}")
            pending = [d for d in task.get("verification_dependencies", [])
                       if tasks.get(d, {}).get("status") != "verified"]
            if pending:
                fail(f"task {tid}: 'verified' but verification dependencies not verified: {pending}")
    roles = registry_roles()
    for rid, r in reqs.items():
        if roles and r["owner"] not in roles:
            fail(f"{rid}: owner '{r['owner']}' is not a role in docs/roles/ROLE_REGISTRY.md")
        if not r["tests"]:
            fail(f"{rid}: needs at least one planned test")
        for tid in r["tasks"]:
            if tid not in tasks:
                fail(f"{rid}: links unknown task {tid}")
            elif rid not in tasks[tid]["requirement_ids"]:
                fail(f"{rid} -> {tid} is not linked back in the task file")
        if r["status"] == "verified":
            if not r["tasks"] or any(tasks.get(x, {}).get("status") != "verified" for x in r["tasks"]):
                fail(f"{rid}: 'verified' requires linked tasks that are all verified")
    check_cycles(tasks)
    check_lease_overlap(tasks)
    return reqs, tasks


def git(*args: str) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None  # git unavailable


_history: str | None = None


def git_history() -> str:
    """'full', 'shallow' (e.g. CI's default depth-1 checkout) or 'none' (git missing, or ROOT is not the checkout
    root, e.g. an extracted archive). Base commits can only be proven missing with full history."""
    global _history
    if _history is None:
        res = git("rev-parse", "--show-toplevel", "--is-shallow-repository")
        lines = res.stdout.decode().split() if res and res.returncode == 0 else []
        if len(lines) != 2 or Path(lines[0]).resolve() != ROOT:
            _history = "none"
        else:
            _history = "shallow" if lines[1] == "true" else "full"
    return _history


def git_commit_exists(ref: str) -> bool:
    res = git("cat-file", "-e", f"{ref}^{{commit}}")
    return res is not None and res.returncode == 0


def repo_files() -> list[Path]:
    """Files that can be committed: tracked plus untracked-but-not-ignored (so a local .venv or .env is skipped).
    Without git, every file under ROOT except .git."""
    res = git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    if res is not None and res.returncode == 0 and git_history() != "none":
        paths = {ROOT / p for p in res.stdout.decode("utf-8", "replace").split("\0") if p}
        return sorted(p for p in paths if p.is_file())
    return sorted(p for p in ROOT.rglob("*") if ".git" not in p.relative_to(ROOT).parts and p.is_file())


def registry_roles() -> set[str]:
    path = ROOT / "docs" / "roles" / "ROLE_REGISTRY.md"
    if not path.is_file():
        return set()
    return set(re.findall(r"\*\*\d+\. ([A-Z][A-Z /&]+ AGENT)\.\*\*", path.read_text(encoding="utf-8")))


def check_lease_overlap(tasks: dict) -> None:
    """One owner per file at a time (AGENTS.md): active tasks may not own overlapping paths."""
    active = [(tid, t["owned_paths"]) for tid, t in tasks.items() if t["status"] in ACTIVE_STATUSES]
    for i, (a, pa) in enumerate(active):
        for b, pb in active[i + 1:]:
            for x in pa:
                for y in pb:
                    if x.startswith(y) or y.startswith(x):
                        fail(f"tasks {a} and {b} both own '{x}' / '{y}' while active")


def check_cycles(tasks: dict) -> None:
    state: dict[str, int] = {}

    def visit(tid: str, stack: list[str]) -> None:
        if state.get(tid) == 1:
            fail(f"dependency cycle: {' -> '.join(stack + [tid])}")
            return
        if state.get(tid) == 2 or tid not in tasks:
            return
        state[tid] = 1
        for dep in tasks[tid]["dependencies"] + tasks[tid].get("verification_dependencies", []):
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
    active = set(state.get("active_tasks", []))
    completed = set(state.get("completed_tasks", []))
    blocked = {b["id"] for b in state.get("blocked_tasks", []) if isinstance(b, dict) and "id" in b}
    for tid in active | completed | blocked:
        if tid not in tasks:
            fail(f"PROJECT_STATE.json references unknown task {tid}")
    for tid, task in tasks.items():
        status = task["status"]
        if (status == "verified") != (tid in completed):
            fail(f"PROJECT_STATE.json completed_tasks disagrees with {tid} status '{status}'")
        if (status in ACTIVE_STATUSES) != (tid in active):
            fail(f"PROJECT_STATE.json active_tasks disagrees with {tid} status '{status}'")
        if (status == "blocked") != (tid in blocked):
            fail(f"PROJECT_STATE.json blocked_tasks disagrees with {tid} status '{status}'")
    expected_deps = {tid: t["dependencies"] for tid, t in tasks.items() if t["dependencies"]}
    if state.get("dependencies") != expected_deps:
        fail("PROJECT_STATE.json dependencies differ from the task files")
    adr_ids = {m.group(1) for p in (ROOT / "docs" / "adr").glob("ADR-*.md")
               if (m := re.match(r"(ADR-\d{4})", p.name))}
    for d in state.get("decisions", []):
        if d not in adr_ids:
            fail(f"PROJECT_STATE.json decision {d} has no file in docs/adr/")
    permissions = (ROOT / "PERMISSIONS.md").read_text(encoding="utf-8")
    for a in state.get("approvals", []):
        if f"| {a} |" not in permissions:
            fail(f"PROJECT_STATE.json approval {a} is not in the PERMISSIONS.md grant log")
    lv = state.get("last_verified", {})
    if not completed and (lv.get("commit") or lv.get("commands") or lv.get("evidence_paths")):
        fail("PROJECT_STATE.json last_verified must stay empty until a task is verified")
    for ev in lv.get("evidence_paths", []):
        if not (ROOT / ev).exists():
            fail(f"PROJECT_STATE.json last_verified evidence missing: {ev}")
    now = datetime.now(timezone.utc)
    try:
        ts = datetime.fromisoformat(state.get("updated_at", "").replace("Z", "+00:00"))
        if ts > now + timedelta(minutes=5):
            fail(f"PROJECT_STATE.json updated_at {state['updated_at']} is in the future (guessed time?)")
    except ValueError:
        fail("PROJECT_STATE.json updated_at is not ISO-8601")


LINK = re.compile(r"\[[^\]]*\]\(([^)#\s]+)(?:#[^)]*)?\)")


def is_vendored(path: Path) -> bool:
    rel = path.relative_to(ROOT).as_posix()
    return any(rel == d or rel.startswith(d + "/") for d in VENDORED_DIRS)


def check_markdown_links(files: list[Path]) -> None:
    for md in files:
        if md.suffix != ".md" or is_vendored(md):
            continue
        for target in LINK.findall(md.read_text(encoding="utf-8")):
            if re.match(r"^[a-z]+:", target):
                continue
            if not (md.parent / target).exists():
                fail(f"{md.relative_to(ROOT)}: broken link -> {target}")


def check_secrets(files: list[Path]) -> None:
    for path in files:
        if path.suffix.lower() in BINARY_SUFFIXES:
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
    recorded_risks: set[str] = set()  # vendored (inactive) files whose risky content is recorded in PROVENANCE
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
                for item in data.get("recorded_risks", []):
                    recorded_risks.add(str(Path(VENDOR_ROOT) / src.name / item))
            has_licence = any(re.match(r"(?i)^(licen[cs]e|copying)", n.name) for n in src.iterdir())
            per_skill = any(src.glob("skills/*/LICENSE*"))
            if not (has_licence or per_skill):
                fail(f"{rel}: no licence file")
    for d in VENDORED_DIRS:
        base = ROOT / d
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            rel = path.relative_to(ROOT)
            if path.is_symlink():
                fail(f"{rel}: symlink in vendored content (copy the file, or remove it)")
                continue
            if not path.is_file():
                continue
            if path.name.lower() in FORBIDDEN_VENDORED_NAMES:
                fail(f"{rel}: '{path.name}' would be loaded as instructions/config; rename it (e.g. *.upstream.md, *.example)")
            suffix = path.suffix.lower()
            if suffix in AUDIT_REQUIRED_SUFFIXES or has_binary_magic(path):
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if digest not in audited:
                    fail(f"{rel}: binary/archive/bytecode without a matching audited_binaries entry (sha256 {digest})")
            is_settings = path.name.startswith("settings") and suffix == ".json"
            if is_settings and (path.parent.name == ".claude" or d == ".claude/skills"
                                or path.parent.parent == root):
                fail(f"{rel}: vendored Claude/plugin settings file is not allowed (rename to *.example)")
            if path.name == "SKILL.md" and (d == ".claude/skills" or str(rel) not in recorded_risks):
                for problem in frontmatter_problems(path, "allowed-tools"):
                    fail(f"{rel}: {problem}")
            limit = MAX_REFERENCE_PDF_BYTES if path.suffix.lower() == ".pdf" else MAX_FILE_BYTES
            if path.stat().st_size > limit:
                fail(f"{rel}: larger than {limit // (1024 * 1024)} MB")


def has_binary_magic(path: Path) -> bool:
    try:
        with path.open("rb") as f:
            head = f.read(4)
    except OSError:
        return False
    return any(head.startswith(m) for m in BINARY_MAGIC)


def frontmatter_problems(path: Path, tools_key: str) -> list[str]:
    """Frontmatter fields of an auto-loaded skill, command or agent that widen what it may do without a prompt:
    risky pre-approved tools (or "*"), hooks, or a permission mode."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if not text.startswith("---") or text.count("---") < 2:
        return []
    front = text.split("---", 2)[1]
    problems = []
    m = re.search(rf"^{tools_key}:(.*?)(?=^\S|\Z)", front, re.M | re.S)
    if m:
        risky = set(re.findall(r"[A-Za-z]+", m.group(1))) & RISKY_SKILL_TOOLS
        if "*" in re.sub(r"\([^)]*\)", "", m.group(1)):  # a bare "*" (all tools), not a glob such as Read(docs/**)
            risky.add("*")
        if risky:
            verb = "pre-approves" if tools_key == "allowed-tools" else "grants"
            problems.append(f"{tools_key} {verb} {sorted(risky)}")
    for key in ("hooks", "permissionMode"):
        if re.search(rf"^{key}\s*:", front, re.M):
            problems.append(f"frontmatter sets '{key}'")
    return problems


def check_project_settings() -> None:
    """Our own auto-loaded Claude config may never disable permission prompts, run hooks, pre-approve shell/network
    tools or activate MCP servers; such changes go through PERMISSIONS.md."""
    if (ROOT / ".mcp.json").exists():
        fail(".mcp.json: an active project MCP config needs an owner grant in PERMISSIONS.md")
    for name in ("settings.json", "settings.local.json"):
        path = ROOT / ".claude" / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for bad in ("bypassPermissions", "dontAsk", "Bash(*)", '"Bash"'):
            if bad in text:
                fail(f".claude/{name}: contains '{bad}'; permission changes go through PERMISSIONS.md")
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            fail(f".claude/{name}: not valid JSON ({exc})")
            continue
        perms = data.get("permissions") or {}
        risky = [a for a in perms.get("allow") or [] if isinstance(a, str) and RISKY_ALLOW.match(a)]
        if risky:
            fail(f".claude/{name}: permissions.allow pre-approves {risky}")
        for key in ("hooks", "enableAllProjectMcpServers", "enabledMcpjsonServers", "apiKeyHelper"):
            if data.get(key):
                fail(f".claude/{name}: sets '{key}'")
    for sub, tools_key in (("agents", "tools"), ("commands", "allowed-tools")):
        base = ROOT / ".claude" / sub
        for path in sorted(base.rglob("*.md")) if base.is_dir() else []:
            for problem in frontmatter_problems(path, tools_key):
                fail(f"{path.relative_to(ROOT)}: {problem}")


def check_state_deltas(state: dict | None) -> None:
    if not state:
        return
    seen: dict[int, str] = {}
    for path in sorted((ROOT / "tasks").glob("*/state-delta.json")):
        d = load_json(str(path.relative_to(ROOT))) or {}
        did, base = d.get("delta_id"), d.get("base_state_version")
        if did not in state.get("applied_delta_ids", []):
            fail(f"{path.relative_to(ROOT)}: delta {did} is not in PROJECT_STATE applied_delta_ids (pending?)")
        if not isinstance(base, int) or base >= state.get("state_version", 0):
            fail(f"{path.relative_to(ROOT)}: base_state_version {base} must be below state_version")
        elif base in seen:
            fail(f"{path.relative_to(ROOT)}: base_state_version {base} also used by {seen[base]} (compare-and-swap)")
        else:
            seen[base] = did


def render_coverage(reqs: dict) -> None:
    lines = [
        "# Requirements coverage map",
        "",
        "Generated by `python3 scripts/repo_check.py --render` from [requirements.json](requirements.json). "
        "Do not edit by hand.",
        "",
        "This maps every plan requirement to milestones, an owner role, tasks, planned tests and acceptance evidence. "
        "It is **not** a claim that anything is implemented: `verified` requires real evidence on an integration commit. "
        "REQ-001..014 are a seed, not an upper limit (p.99): they are broken down per engine, screen, adapter and "
        "export, with pinned tests, before a milestone closes.",
        "",
        "| ID | Requirement | Plan pages | Milestones | Owner | Tasks | Planned tests | Acceptance evidence | Status |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in reqs.values():
        tasks = ", ".join(r["tasks"]) or "_not yet scheduled_"
        pages = ", ".join(str(p) for p in r["source_pages"])
        owner = r["owner"].replace(" AGENT", "")
        lines.append(f"| {r['id']} | {r['title']} | {pages} | {', '.join(r['milestones'])} | {owner} | {tasks} | "
                     f"{', '.join(r['tests'])} | {r['acceptance']} | {r['status']} |")
    (ROOT / "requirements" / "COVERAGE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    check_files_exist()
    check_source_pdf()
    reqs, tasks = check_requirements_and_tasks()
    check_state(tasks)
    if "--render" in sys.argv:
        render_coverage(reqs)
    files = repo_files()
    check_markdown_links(files)
    check_secrets(files)
    check_vendored()
    check_project_settings()
    check_state_deltas(load_json("PROJECT_STATE.json"))
    for w in warnings:
        print(f"repo_check: warning: {w}")
    if errors:
        print(f"repo_check: {len(errors)} problem(s)")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"repo_check: OK ({len(reqs)} requirements, {len(tasks)} tasks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
