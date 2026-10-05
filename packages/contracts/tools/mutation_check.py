"""Mutation smoke check for the contract tests (T-002 evidence).

Each mutation breaks one rule the contracts must enforce. The tests must fail ("KILLED") for every mutation.
Runs on a temporary copy, so the repository is never modified.

    python -B packages/contracts/tools/mutation_check.py      # exit 1 if any mutation survives
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

MUTATIONS = [
    ("M1 UNVERIFIED source may PASS", "checks.py",
     "if self.outcome is Outcome.PASS and self.verification is Verification.UNVERIFIED:", "if False:"),
    ("M2 VA treated as W", "quantities.py",
     '"VA": (Dimension.APPARENT_POWER, 1.0),', '"VA": (Dimension.ACTIVE_POWER, 1.0),'),
    ("M3 circuit compatibility check removed", "commands.py",
     'findings.append(_finding(cmd, "CIRCUIT_INCOMPATIBLE"))', "pass"),
    ("M4 impact counts not unique", "changes.py",
     '"objects": len(set(self.impacted_object_ids)),', '"objects": len(self.impacted_object_ids),'),
    ("M5 stale check passes the gate", "checks.py",
     'blockers.append(GateBlocker(check_id=c.check_id, reason="STALE"))', "pass"),
    ("M6 invented 1% connector voltage tolerance", "connectors.py",
     "self.voltage.is_close(voltage, rel=1e-9)", "self.voltage.is_close(voltage, rel=1e-2)"),
    ("M7 invented 1% command voltage tolerance", "commands.py",
     "is_close(circuit.voltage, rel=1e-9)", "is_close(circuit.voltage, rel=1e-2)"),
    ("M8 evolve may change object_id", "objects.py",
     'for forbidden in ("object_id", "project_id", "revision", "lineage"):',
     'for forbidden in ("project_id", "revision", "lineage"):'),
]


def run_tests(work: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-rf", "-p", "no:cacheprovider", "tests"],
                          capture_output=True, text=True, cwd=work / "packages" / "contracts")


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copytree(ROOT / "packages" / "contracts", work / "packages" / "contracts",
                        ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "schemas" / "contracts", work / "schemas" / "contracts")
        shutil.copy(ROOT / "MASTER.md", work / "MASTER.md")  # export.repo_root() marker
        if run_tests(work).returncode != 0:
            print("baseline: tests fail before any mutation")
            return 1
        src = work / "packages" / "contracts" / "src" / "mep_contracts"
        survived = 0
        for name, file, old, new in MUTATIONS:
            path = src / file
            original = path.read_text(encoding="utf-8")
            if original.count(old) != 1:
                print(f"{name}: target text not found once in {file} (update this tool)")
                return 1
            path.write_text(original.replace(old, new), encoding="utf-8")
            res = run_tests(work)
            path.write_text(original, encoding="utf-8")
            failed = [ln.split(" - ")[0].removeprefix("FAILED ") for ln in res.stdout.splitlines()
                      if ln.startswith("FAILED")]
            if res.returncode == 0:
                survived += 1
            print(f"{name}: {'KILLED by ' + ', '.join(failed) if res.returncode else 'SURVIVED'}")
        print(f"mutation_check: {len(MUTATIONS) - survived}/{len(MUTATIONS)} killed")
        return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
