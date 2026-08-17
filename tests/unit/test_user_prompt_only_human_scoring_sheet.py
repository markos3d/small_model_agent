from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from smc.domain.user_prompt_only_human_scoring_sheet import (
    CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_V1,
    UserPromptOnlyHumanRubricScores,
    UserPromptOnlyHumanScoringSheetJsonDocument,
    canonical_user_prompt_only_human_scoring_sheet_json_text,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set

EXPECTED = (
    Path(__file__).parents[1]
    / "fixtures/expected/phase5-user-prompt-only-human-scoring-sheet-json-v1.json"
)


def test_exact_sheet_projects_review_evidence_and_blank_trace_bound_scores() -> None:
    trace_set = _trace_set()

    text = canonical_user_prompt_only_human_scoring_sheet_json_text(trace_set)
    document = UserPromptOnlyHumanScoringSheetJsonDocument(
        source_trace_set=trace_set,
        serializer_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_V1,
        media_type="application/json",
        encoding="utf-8",
        text=text,
    )

    assert text == EXPECTED.read_text(encoding="utf-8")
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert document.source_trace_set is trace_set
    assert "runtime_observation" not in text
    assert "source_path" not in text
    assert "exact_benchmark_retrieval_scorer" not in text
    assert "7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108" in text


def test_human_rubric_slots_accept_only_null_or_strict_zero_through_four() -> None:
    blank = UserPromptOnlyHumanRubricScores()
    completed = UserPromptOnlyHumanRubricScores(
        task_understanding=0,
        selected_files=1,
        selected_patterns=2,
        rule_compliance=3,
        plan_feasibility=4,
        risk_awareness=4,
    )

    assert all(value is None for value in blank.model_dump().values())
    assert tuple(completed.model_dump().values()) == (0, 1, 2, 3, 4, 4)
    with pytest.raises(ValidationError):
        UserPromptOnlyHumanRubricScores(task_understanding=True)
    with pytest.raises(ValidationError):
        UserPromptOnlyHumanRubricScores(task_understanding=2.0)
    with pytest.raises(ValidationError):
        UserPromptOnlyHumanRubricScores(task_understanding=5)


def test_sheet_rejects_changed_text_and_noncanonical_source_evidence() -> None:
    trace_set = _trace_set()
    text = canonical_user_prompt_only_human_scoring_sheet_json_text(trace_set)

    with pytest.raises(ValidationError, match="exact version 1 projection"):
        UserPromptOnlyHumanScoringSheetJsonDocument(
            source_trace_set=trace_set,
            serializer_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_V1,
            media_type="application/json",
            encoding="utf-8",
            text=text.replace('"suite_id": "phase5-core"', '"suite_id": "changed"'),
        )

    noncanonical = trace_set.model_copy(update={"traces": tuple(reversed(trace_set.traces))})
    with pytest.raises(ValueError, match="canonical trace order"):
        canonical_user_prompt_only_human_scoring_sheet_json_text(noncanonical)
