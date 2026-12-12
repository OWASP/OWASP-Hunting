"""Retrieval metrics: formulas checked by hand, plus question-file validation."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from owasp_hunting_mcp.evaluation import _aggregate, load_questions, score_question
from owasp_hunting_mcp.exceptions import InvalidRequestError


def test_perfect_ranking_scores_one() -> None:
    row = score_question(
        relevant_docs_in_corpus=2,
        ranked_categories=["XSS", "XSS", "SQL-Injection"],
        ranked_hashes=["a", "b", "c"],
        relevant=frozenset({"XSS"}),
    )
    assert row["rr"] == 1.0
    assert row["precision_at_5"] == pytest.approx(2 / 5)
    assert row["ndcg_at_10"] == pytest.approx((1 + 1 / math.log2(3)) / (1 + 1 / math.log2(3)))
    assert row["duplicates"] == 0.0


def test_reciprocal_rank_and_recall_by_hand() -> None:
    row = score_question(
        relevant_docs_in_corpus=4,
        ranked_categories=["A", "B", "XSS", "XSS"],
        ranked_hashes=["h1", "h2", "h3", "h4"],
        relevant=frozenset({"XSS", "SSTI"}),
    )
    assert row["rr"] == pytest.approx(1 / 3)
    # distinct relevant categories found in top 10 / number of relevant categories
    assert row["recall_at_10"] == pytest.approx(1 / 2)


def test_duplicates_and_no_results_are_counted() -> None:
    dup = score_question(1, ["XSS", "XSS"], ["same", "same"], frozenset({"XSS"}))
    assert dup["duplicates"] == 1.0
    empty = score_question(1, [], [], frozenset({"XSS"}))
    assert empty["no_result"] == 1.0 and empty["rr"] == 0.0 and empty["ndcg_at_10"] == 0.0


def test_aggregate_averages_and_rates() -> None:
    rows = [
        score_question(1, ["XSS"], ["a"], frozenset({"XSS"})),
        score_question(1, [], [], frozenset({"XSS"})),
    ]
    agg = _aggregate(rows)
    assert agg["questions"] == 2
    assert agg["no_result_rate"] == 0.5
    assert agg["mrr"] == 0.5
    assert _aggregate([]) == {}


def _write(path: Path, lines: list[dict[str, object]]) -> Path:
    path.write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")
    return path


_OK = {
    "id": "q1",
    "question": "xss",
    "type": "terminology",
    "relevant_categories": ["XSS"],
    "labelled_by": "test",
}


def test_load_questions_accepts_valid_file(tmp_path: Path) -> None:
    questions = load_questions(_write(tmp_path / "q.jsonl", [_OK]))
    assert questions[0].relevant_categories == frozenset({"XSS"})


@pytest.mark.parametrize(
    "bad_rows",
    [
        [],
        [{**_OK, "id": "q1"}, {**_OK, "id": "q1"}],
        [{k: v for k, v in _OK.items() if k != "labelled_by"}],
    ],
)
def test_load_questions_rejects_bad_files(
    tmp_path: Path, bad_rows: list[dict[str, object]]
) -> None:
    with pytest.raises(InvalidRequestError):
        load_questions(_write(tmp_path / "bad.jsonl", bad_rows))


def test_load_questions_rejects_invalid_json(tmp_path: Path) -> None:
    path = tmp_path / "broken.jsonl"
    path.write_text("{not json}\n", encoding="utf-8")
    with pytest.raises(InvalidRequestError):
        load_questions(path)


def test_bundled_question_set_is_well_formed() -> None:
    bundled = Path(__file__).resolve().parents[2] / "evaluation" / "questions.jsonl"
    questions = load_questions(bundled)
    assert len(questions) >= 50
    assert all(q.relevant_categories for q in questions)
