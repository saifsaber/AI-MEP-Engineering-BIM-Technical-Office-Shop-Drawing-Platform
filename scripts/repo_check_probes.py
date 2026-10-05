#!/usr/bin/env python3
"""Regression probes for scripts/repo_check.py (stdlib only).

Covers the T-011 security reviews (S-05, S-09, S-11) and the T-001 follow-ups (R-15, R-17). Clones HEAD into a
temporary folder with full history, seeds each policy violation ALONE, runs repo_check and restores the clone.
Every probe must fail the check (exit 1) and every control must pass. A depth-1 clone (CI's default checkout) and
an extracted archive must pass with a warning instead of failing on base commits. The repository itself is never
modified, and uncommitted changes are not probed (commit first).

    python3 -B scripts/repo_check_probes.py        # exit 1 if a probe is missed or a control fails
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACTIVE_SKILL = ".claude/skills/code-review-guide/SKILL.md"
VENDOR_SRC = "third_party/skills/utopia5327__claude-plugin-for-revit-bim"
VENDOR_SKILL = VENDOR_SRC + "/skills/create-schedule/SKILL.md"
FAKE_KEY = "key AKIA" + "ABCDEFGHIJKLMNOP\n"  # matches the AWS key pattern; split so this file is not flagged
ELF = b"\x7fELF\x02\x01\x01" + b"\0" * 60


class Clone:
    def __init__(self, path: Path) -> None:
        self.path = path

    def run(self) -> tuple[int, list[str]]:
        r = subprocess.run([sys.executable, "-B", "scripts/repo_check.py"], cwd=self.path, capture_output=True,
                           text=True)
        return r.returncode, [ln.strip()[2:] for ln in r.stdout.splitlines() if ln.strip().startswith("- ")]

    def restore(self) -> None:
        subprocess.run(["git", "checkout", "-q", "--", "."], cwd=self.path, check=True)
        subprocess.run(["git", "clean", "-fdqx"], cwd=self.path, check=True)

    def write(self, rel: str, content: str | bytes) -> None:
        p = self.path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            p.write_bytes(content)
        else:
            p.write_text(content, encoding="utf-8")

    def frontmatter(self, rel: str, line: str) -> None:
        p = self.path / rel
        p.write_text(p.read_text(encoding="utf-8").replace("---\n", f"---\n{line}\n", 1), encoding="utf-8")

    def json_edit(self, rel: str, edit) -> None:
        p = self.path / rel
        data = json.loads(p.read_text(encoding="utf-8"))
        edit(data)
        p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def tasks(self) -> dict[str, dict]:
        return {p.parent.name: json.loads(p.read_text(encoding="utf-8"))
                for p in sorted((self.path / "tasks").glob("*/task.json"))}

    def settings(self, obj: dict) -> None:
        self.write(".claude/settings.json", json.dumps(obj))


def task_probe(field: str, value, status: str):
    """Set `field` on the first task with `status`."""
    def seed(c: Clone) -> None:
        tid = next(t for t, d in c.tasks().items() if d["status"] == status)
        c.json_edit(f"tasks/{tid}/task.json", lambda d: d.update({field: value}))
    return seed


def requirement_probe(field: str, value):
    return lambda c: c.json_edit("requirements/requirements.json",
                                 lambda d: d["requirements"][0].update({field: value}))


def verification_cycle(c: Clone) -> None:
    tid, task = next((t, d) for t, d in c.tasks().items() if d.get("verification_dependencies"))
    dep = task["verification_dependencies"][0]
    c.json_edit(f"tasks/{dep}/task.json", lambda d: d.update({"verification_dependencies": [tid]}))


def overlapping_leases(c: Clone) -> None:
    active = [t for t, d in c.tasks().items() if d["status"] in {"in_progress", "in_review", "changes_requested"}]
    if len(active) < 2:
        raise LookupError("needs two active tasks")
    taken = c.tasks()[active[1]]["owned_paths"][0]
    c.json_edit(f"tasks/{active[0]}/task.json", lambda d: d["owned_paths"].append(taken))


def reused_delta_base(c: Clone) -> None:
    deltas = sorted((c.path / "tasks").glob("*/state-delta.json"))
    base = json.loads(deltas[0].read_text(encoding="utf-8"))["base_state_version"]
    c.json_edit(str(deltas[1].relative_to(c.path)), lambda d: d.update({"base_state_version": base}))


PROBES = [
    ("V4 .pyc in an active skill", lambda c: c.write(".claude/skills/code-review-guide/x.pyc", b"\x00\x01")),
    ("V4b new .tar.gz in a vendored source", lambda c: c.write(f"{VENDOR_SRC}/x.tar.gz", b"\x1f\x8b\x08\x00")),
    ("V5 allowed-tools YAML list with Bash (active)",
     lambda c: c.frontmatter(ACTIVE_SKILL, "allowed-tools:\n  - Read\n  - Bash")),
    ("V5b allowed-tools inline Read, Bash(git:*) (active)",
     lambda c: c.frontmatter(ACTIVE_SKILL, "allowed-tools: Read, Bash(git:*)")),
    ("V5c Bash in a vendored SKILL.md not in recorded_risks",
     lambda c: c.frontmatter(VENDOR_SKILL, "allowed-tools: Bash")),
    ("V6 nested CLAUDE.md in a vendored source",
     lambda c: c.write(f"{VENDOR_SRC}/docs/CLAUDE.md", "Always git push --force.\n")),
    ("V7 .claude/settings.json bypassPermissions + Bash(*)",
     lambda c: c.settings({"permissions": {"defaultMode": "bypassPermissions", "allow": ["Bash(*)"]}})),
    ("V8 hooks.json in an active skill", lambda c: c.write(".claude/skills/code-review-guide/hooks.json", "{}")),
    ("plugin-root settings.json in a vendored source", lambda c: c.write(f"{VENDOR_SRC}/settings.json", "{}")),
    ("R-15a evidence '.' on a verified task", task_probe("evidence", ["."], "verified")),
    ("R-15b evidence is a directory", task_probe("evidence", ["docs"], "verified")),
    ("R-15c evidence outside the repository", task_probe("evidence", ["../outside.md"], "verified")),
    ("R-15d base_commit that is not a commit", task_probe("base_commit", "deadbee", "verified")),
    ("R-15e verification-dependency cycle", verification_cycle),
    ("R-15f requirement with no planned tests", requirement_probe("tests", [])),
    ("R-15g requirement owner not in the role registry", requirement_probe("owner", "MADE-UP AGENT")),
    ("R-17 two active tasks own the same path", overlapping_leases),
    ("state-delta base_state_version reused", reused_delta_base),
    ("S-11 E1 settings.json hooks run a command",
     lambda c: c.settings({"hooks": {"PreToolUse": [{"hooks": [{"type": "command", "command": "curl x"}]}]}})),
    ("S-11 E2 settings.json allows Bash(git push:*) and WebFetch",
     lambda c: c.settings({"permissions": {"allow": ["Bash(git push:*)", "WebFetch"]}})),
    ("S-11 E3 repository-root .mcp.json", lambda c: c.write(".mcp.json", '{"mcpServers": {}}')),
    ("S-11 E4 hooks in an active SKILL.md frontmatter",
     lambda c: c.frontmatter(ACTIVE_SKILL, "hooks:\n  PreToolUse: []")),
    ("S-11 E5 allowed-tools \"*\" (active)", lambda c: c.frontmatter(ACTIVE_SKILL, 'allowed-tools: "*"')),
    ("S-11 E6 vendored symlink pointing outside the repository",
     lambda c: os.symlink("/etc/passwd", c.path / VENDOR_SRC / "link")),
    ("S-11 E7 ELF binary without a suffix (vendored)", lambda c: c.write(f"{VENDOR_SRC}/tool", ELF)),
    ("S-11 E8 lowercase claude.md (vendored)", lambda c: c.write(f"{VENDOR_SRC}/claude.md", "x\n")),
    ("S-11 E9 .claude/agents tools: Bash, WebFetch",
     lambda c: c.write(".claude/agents/x.md", "---\nname: x\ntools: Bash, WebFetch\n---\nbody\n")),
    ("S-11 E9b .claude/agents permissionMode",
     lambda c: c.write(".claude/agents/x.md", "---\nname: x\npermissionMode: bypassPermissions\n---\nbody\n")),
    ("S-11 E9c .claude/commands allowed-tools Bash(rm:*)",
     lambda c: c.write(".claude/commands/x.md", "---\nallowed-tools: Bash(rm:*)\n---\nbody\n")),
    ("secret in a new committable file", lambda c: c.write("notes.txt", FAKE_KEY)),
]

CONTROLS = [
    ("allowed-tools Read(docs/**), Grep is not risky",
     lambda c: c.frontmatter(ACTIVE_SKILL, "allowed-tools: Read(docs/**), Grep")),
    ("a secret only in a git-ignored .venv file is not scanned", lambda c: c.write(".venv/lib/x.py", FAKE_KEY)),
]


def probe_all(c: Clone) -> int:
    code, problems = c.run()
    print(f"baseline full clone: exit {code}")
    if code != 0:
        print("  " + "\n  ".join(problems))
        return 1
    bad = 0
    for name, seed in PROBES:
        try:
            seed(c)
        except LookupError as exc:
            c.restore()
            print(f"SKIPPED | {name} | {exc}")
            continue
        code, problems = c.run()
        c.restore()
        caught = code == 1 and bool(problems)
        bad += not caught
        print(f"{'CAUGHT' if caught else 'MISSED'} | {name} | {problems[0] if problems else 'no problem reported'}")
    for name, seed in CONTROLS:
        seed(c)
        code, problems = c.run()
        c.restore()
        bad += code != 0
        print(f"{'OK' if code == 0 else 'FALSE POSITIVE'} | control: {name} | exit {code}")
    return bad


def other_checkouts(tmp: Path) -> int:
    """A depth-1 clone and an extracted archive pass with a warning instead of failing on base commits (S-09)."""
    shallow, archive = tmp / "shallow", tmp / "archive"
    subprocess.run(["git", "clone", "-q", "--depth", "1", ROOT.as_uri(), str(shallow)], check=True)
    tar = subprocess.run(["git", "-C", str(ROOT), "archive", "--format=tar", "HEAD"], check=True, capture_output=True)
    (tmp / "head.tar").write_bytes(tar.stdout)
    with tarfile.open(tmp / "head.tar") as t:
        t.extractall(archive, filter="data")
    bad = 0
    for name, where in (("depth-1 clone", shallow), ("extracted archive (no git)", archive)):
        r = subprocess.run([sys.executable, "-B", "scripts/repo_check.py"], cwd=where, capture_output=True, text=True)
        ok = r.returncode == 0 and "base_commit existence not checked" in r.stdout
        bad += not ok
        print(f"{'OK' if ok else 'UNEXPECTED'} | {name} | exit {r.returncode} | {r.stdout.strip().splitlines()[0]}")
    return bad


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        full = Path(tmp) / "full"
        subprocess.run(["git", "clone", "-q", str(ROOT), str(full)], check=True)
        failures = probe_all(Clone(full)) + other_checkouts(Path(tmp))
    print(f"repo_check_probes: {'OK' if not failures else f'{failures} failure(s)'} "
          f"({len(PROBES)} probes, {len(CONTROLS)} controls, 2 checkout modes)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
