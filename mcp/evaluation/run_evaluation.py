"""Run the retrieval-quality evaluation on the active index and write a JSON report.

Usage (from the mcp/ directory)::

    uv run python evaluation/run_evaluation.py --output evaluation/results.json

Settings come from the usual sources (CLI flags are not repeated here; use the
OWASP_HUNTING_* environment variables or --config).
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

from owasp_hunting_mcp.config import load_settings, resolve_paths
from owasp_hunting_mcp.evaluation import MODES, load_questions, run_evaluation


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--questions", type=Path, default=Path(__file__).with_name("questions.jsonl"))
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--config", type=Path, default=None)
    args = parser.parse_args(argv)
    settings = load_settings(config_file=args.config)
    paths = resolve_paths(settings)
    questions = load_questions(args.questions)
    results = run_evaluation(settings, paths, questions, modes=MODES)
    report = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "questions_file": args.questions.name,
        "questions": len(questions),
        "labelling": "author-labelled; not independently reviewed",
        "environment": {"os": platform.system(), "python": platform.python_version(), "machine": platform.machine()},
        "results": results,
    }
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    sys.stdout.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
