"""``python -m owasp_hunting_mcp`` must run the same CLI as the console script."""

from __future__ import annotations

import subprocess
import sys


def test_module_entry_prints_version() -> None:
    out = subprocess.run(
        [sys.executable, "-m", "owasp_hunting_mcp", "--version"],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert out.returncode == 0
    assert "0." in (out.stdout + out.stderr)
