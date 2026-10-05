"""Licence and security check of the pinned dependencies (grant G-07, review C-14). Stdlib only.

For every `name==version` in requirements-dev.lock, and the build-only pins in pyproject.toml `[build-system]`, it
reads the PyPI JSON API for that exact release: the licence, the known vulnerabilities (PyPI's advisory data, the
same source `pip-audit --vulnerability-service pypi` uses) and the SHA-256 of every file of the release.
pip-audit itself was considered (reuse-first) and not installed: it pulls in about ten packages for the same lookup.

    python -B packages/contracts/tools/dependency_audit.py                 # report; exit 1 on any advisory
    python -B packages/contracts/tools/dependency_audit.py --write-hashes  # rewrite the lock with --hash lines

Only public package names and versions are sent to pypi.org; no project data.
"""
from __future__ import annotations

import json
import re
import sys
import tomllib
import urllib.request
from pathlib import Path

LOCK = Path(__file__).resolve().parents[1] / "requirements-dev.lock"
PYPROJECT = LOCK.parent / "pyproject.toml"
PIN = re.compile(r"^([A-Za-z0-9_.-]+)==([^\s;\\]+)")


def pins(text: str) -> list[tuple[str, str]]:
    return [(m.group(1), m.group(2)) for line in text.splitlines() if (m := PIN.match(line.strip()))]


def release(name: str, version: str) -> dict:
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=30) as resp:
        return json.load(resp)


def licence(info: dict) -> str:
    if info.get("license_expression"):
        return info["license_expression"]
    classifiers = [c.split(" :: ")[-1] for c in info.get("classifiers", []) if c.startswith("License ::")]
    if classifiers:
        return ", ".join(classifiers)
    first = (info.get("license") or "").strip().splitlines()
    return first[0][:60] if first else "UNKNOWN"


def main(argv: list[str]) -> int:
    text = LOCK.read_text(encoding="utf-8")
    header = [ln for ln in text.splitlines() if ln.startswith("#")]
    advisories = 0
    hashed: list[str] = []
    print("| Package | Version | Licence | Known advisories (PyPI) |")
    print("|---|---|---|---|")
    build = pins("\n".join(tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["build-system"]["requires"]))
    for name, version in pins(text) + build:
        data = release(name, version)
        vulns = data.get("vulnerabilities", [])
        advisories += len(vulns)
        ids = ", ".join(v.get("id", "?") for v in vulns) or "none"
        print(f"| {name} | {version} | {licence(data['info'])} | {ids} |")
        if (name, version) in build:
            continue  # build-only: audited, not installed from the lock
        digests = sorted({f["digests"]["sha256"] for f in data.get("urls", [])})
        hashed.append(f"{name}=={version} \\\n" + " \\\n".join(f"    --hash=sha256:{d}" for d in digests))
    if "--write-hashes" in argv:
        LOCK.write_text("\n".join(header) + "\n" + "\n".join(hashed) + "\n", encoding="utf-8")
        print(f"\nwrote hashes for {len(hashed)} pins to {LOCK.name}")
    print(f"\ndependency_audit: {len(hashed)} lock pins + {len(build)} build pin(s), {advisories} known advisories")
    return 1 if advisories else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
