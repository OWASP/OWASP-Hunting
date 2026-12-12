"""Verify that every version reference of the owasp-hunting package agrees.

Run from the mcp/ directory before tagging a release:

    python scripts/check_release.py            # check consistency
    python scripts/check_release.py --tag mcp-v1.0.4   # also check the tag

Exit code 0 means the release metadata is consistent; 1 lists every mismatch.
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--tag", help="release tag to compare, for example mcp-v1.0.4")
    args = parser.parse_args(argv)

    with (ROOT / "pyproject.toml").open("rb") as fh:
        project = tomllib.load(fh)["project"]
    name = project["name"]
    pkg_version = project["version"]

    init_text = (ROOT / "src" / "owasp_hunting_mcp" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'__version__ = "([^"]+)"', init_text)
    module_version = match.group(1) if match else None

    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    top = re.search(r"^## (\d+\.\d+\.\d+)\s*$", changelog, flags=re.MULTILINE)
    changelog_version = top.group(1) if top else None

    problems: list[str] = []
    if name != "owasp-hunting":
        problems.append(f"distribution name is {name!r}, expected 'owasp-hunting'")
    if module_version != pkg_version:
        problems.append(f"__version__ is {module_version!r}, pyproject says {pkg_version!r}")
    if changelog_version != pkg_version:
        problems.append(f"CHANGELOG.md top entry is {changelog_version!r}, expected {pkg_version!r}")
    if args.tag is not None and args.tag != f"mcp-v{pkg_version}":
        problems.append(f"tag {args.tag!r} does not match package version {pkg_version!r}")

    if problems:
        print("Release metadata is inconsistent:")
        for line in problems:
            print(f"  - {line}")
        return 1
    print(f"OK: {name} {pkg_version} is consistent across pyproject, __init__ and CHANGELOG.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
