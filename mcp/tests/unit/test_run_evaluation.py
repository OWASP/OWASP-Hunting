"""The evaluation runner: per-mode metrics, per-type breakdown, and index metadata."""

from __future__ import annotations

from owasp_hunting_mcp.evaluation import Question, run_evaluation


def test_run_evaluation_reports_each_mode_and_type(settings, paths, built) -> None:  # type: ignore[no-untyped-def]
    questions = [
        Question(
            id="q1",
            text="cross site scripting",
            kind="terminology",
            relevant_categories=frozenset({"XSS"}),
        ),
        Question(
            id="q2",
            text="sql injection",
            kind="terminology",
            relevant_categories=frozenset({"SQL-Injection"}),
        ),
    ]
    result = run_evaluation(settings, paths, questions, modes=("lexical", "hybrid"))
    assert set(result) >= {"lexical", "hybrid", "by_type", "index_version", "neural_available"}
    for mode in ("lexical", "hybrid"):
        row = result[mode]
        assert 0.0 <= row["precision_at_5"] <= 1.0
        assert row["no_result_rate"] == 0.0
        assert row["latency_ms_median"] >= 0.0
    assert set(result["by_type"]) == {"terminology"}
    assert result["index_version"] == built.version
    assert result["neural_available"] is False
