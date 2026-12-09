"""Allow ``python -m owasp_hunting_mcp``."""

from owasp_hunting_mcp.cli import main

if __name__ == "__main__":  # pragma: no cover - thin entry point
    raise SystemExit(main())
