#!/usr/bin/env python3
"""Dependency license check, rule 3 of Serious AI's code copyright procedure.

Reads `pip-licenses --from=mixed --format=json` for the installed packages and fails when any
license a package reports is outside the allowed list. A package that reports several licenses
(classifiers joined with "; ") passes only when every one of them is allowed. A license
expression such as "MIT AND PSF-2.0" is matched whole, so it passes only when it is listed.

Packages in THIRD_PARTY.md's exceptions table with a Status of Pending or Approved are skipped,
by name. That table is the only skip list.

Run: python3 scripts/check_licenses.py   (pip-licenses must be installed)
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ALLOWED = {
    "MIT", "MIT License",
    "BSD-2-Clause", "BSD-3-Clause", "BSD License",
    "Apache-2.0", "Apache Software License",
    "Apache-2.0 OR BSD-2-Clause", "Apache-2.0 OR BSD-3-Clause",
    "ISC", "ISC License (ISCL)",
    "Python-2.0",
    "Unlicense", "The Unlicense (Unlicense)",
    "0BSD", "Zero-Clause BSD (0BSD)",
    "CC0-1.0", "CC0 1.0 Universal (CC0 1.0) Public Domain Dedication",
}

THIRD_PARTY = Path(__file__).resolve().parent.parent / "THIRD_PARTY.md"


def exceptions(text):
    """Package names in the exceptions table whose Status starts Pending or Approved."""
    names = set()
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and re.match(r"(Pending|Approved)\b", cells[-1]):
            names.add(cells[0].lower())
    return names


def problems(rows, skip):
    """One line per package with a license outside ALLOWED."""
    out = []
    for row in rows:
        if row["Name"].lower() in skip:
            continue
        bad = [p for p in (s.strip() for s in row["License"].split(";")) if p not in ALLOWED]
        if bad:
            out.append(f"{row['Name']} {row['Version']}: {', '.join(bad)} is not on the allowed list")
    return out


def main():
    skip = exceptions(THIRD_PARTY.read_text(encoding="utf-8"))
    raw = subprocess.run(["pip-licenses", "--from=mixed", "--format=json"],
                         capture_output=True, text=True, check=True).stdout
    rows = json.loads(raw)
    for row in rows:
        mark = "skipped (THIRD_PARTY.md)" if row["Name"].lower() in skip else ""
        print(f"{row['Name']:<20} {row['Version']:<10} {row['License']}  {mark}".rstrip())
    found = problems(rows, skip)
    print("\n".join(found) or f"licenses: ok, {len(rows)} packages, {len(skip)} skipped by name")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
