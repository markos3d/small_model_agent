import json

import pytest

from smc.application.validate_planning_answer import (
    render_planning_proposal,
    validate_planning_answer,
)


def proposal():
    return {
        "format_identity": "grounded_plan_v1",
        "findings": [
            {
                "claim": "The configured interval is 900 seconds.",
                "citations": [{"source_id": "S1", "line": 7, "quote": "INTERVAL = 900"}],
            }
        ],
        "hypotheses": ["Runtime configuration may override the default."],
        "missing_evidence": [{"description": "Check callers.", "search_terms": ["Collector"]}],
        "recommendation": "Proveriti pozivaoce čćšđž.",
        "implementation_steps": ["Inspect runtime configuration before changing the default."],
        "regression_scenarios": ["Verify a configured override."],
    }


SOURCES = {"S1": {7: "int INTERVAL = 900;", 100: "return INTERVAL;"}}


def test_valid_proposal_checks_exact_supplied_lines_and_renders_paths():
    result = validate_planning_answer(json.dumps(proposal()), SOURCES)
    assert result.status == "valid"
    assert result.issues == ()
    rendered = render_planning_proposal(result.proposal, {"S1": "src/Constants.java"})
    assert "src/Constants.java:7 — INTERVAL = 900" in rendered
    assert "conclusions not independently verified" in rendered
    assert "not executed" in rendered
    assert "Proveriti pozivaoce čćšđž." in rendered
    assert rendered.startswith("Provisional model proposal")


@pytest.mark.parametrize(
    "citation,reason",
    [
        ({"source_id": "S2"}, "unknown_source"),
        ({"line": 8}, "line_not_supplied"),
        ({"quote": "INTERVAL = 300"}, "quote_mismatch"),
        ({"quote": "7: int INTERVAL = 900;"}, "quote_mismatch"),
    ],
)
def test_citations_cannot_invent_sources_lines_or_quotes(citation, reason):
    value = proposal()
    value["findings"][0]["citations"][0].update(citation)
    result = validate_planning_answer(json.dumps(value), SOURCES)
    assert result.status == "invalid_citations"
    assert result.issues == ({"finding": 0, "citation": 0, "reason": reason},)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda value: value.update(extra="unrecognized"),
        lambda value: value.update(format_identity="grounded_plan_v2"),
        lambda value: value.pop("recommendation"),
        lambda value: value.update(recommendation="   "),
        lambda value: value["findings"][0].update(citations=[]),
        lambda value: value["findings"][0]["citations"][0].update(line=True),
        lambda value: value["findings"][0]["citations"][0].update(line="7"),
        lambda value: value["missing_evidence"][0].update(search_terms=["../secrets"]),
        lambda value: value.update(hypotheses=["hypothesis"] * 9),
    ],
)
def test_invalid_schema_is_rejected_without_exposing_validation_details(mutate):
    value = proposal()
    mutate(value)
    result = validate_planning_answer(json.dumps(value), SOURCES)
    assert result.status == "invalid_schema"
    assert result.proposal is None
    assert result.issues == ()


@pytest.mark.parametrize(
    "text",
    ["plain text", "[]", '{"findings": [], "findings": []}', "[" * 1500, "x" * 200001],
    ids=["plain-text", "array", "duplicate-member", "deep-nesting", "oversized"],
)
def test_non_proposals_duplicate_members_and_oversized_answers_are_rejected(text):
    assert validate_planning_answer(text, SOURCES).status == "invalid_schema"


def test_insufficient_evidence_can_be_reported_without_inventing_findings():
    value = proposal()
    value["findings"] = []
    assert validate_planning_answer(json.dumps(value), {}).status == "valid"


@pytest.mark.parametrize("identifier", ["P1D", "SQL", "UI", "CSV"])
def test_follow_up_can_request_short_uppercase_technical_identifiers(identifier):
    value = proposal()
    value["missing_evidence"][0]["search_terms"] = [identifier]
    assert validate_planning_answer(json.dumps(value), SOURCES).status == "valid"


@pytest.mark.parametrize("identifier", ["A", "id", "sql", "1D", "../", "A B"])
def test_short_follow_up_terms_still_reject_noise_and_non_identifiers(identifier):
    value = proposal()
    value["missing_evidence"][0]["search_terms"] = [identifier]
    assert validate_planning_answer(json.dumps(value), SOURCES).status == "invalid_schema"


@pytest.mark.parametrize("identifier", ["focus-visible", "sample-link", "--sys-primary"])
def test_followup_accepts_css_identifiers(identifier):
    value = proposal()
    value["missing_evidence"][0]["search_terms"] = [identifier]
    assert validate_planning_answer(json.dumps(value), SOURCES).status == "valid"


@pytest.mark.parametrize("identifier", ["../styles", "src/styles.scss", "x;DROP", "--"])
def test_css_followup_does_not_allow_paths_or_commands(identifier):
    value = proposal()
    value["missing_evidence"][0]["search_terms"] = [identifier]
    assert validate_planning_answer(json.dumps(value), SOURCES).status == "invalid_schema"


def test_one_character_proposal_from_live_run_is_not_a_usable_plan():
    value = proposal()
    value.update(
        recommendation="P",
        hypotheses=[],
        missing_evidence=[],
        implementation_steps=[],
        regression_scenarios=[],
    )
    value["findings"] = [
        {
            "claim": "P",
            "citations": [
                {"source_id": "S1", "line": 51, "quote": "P"},
            ],
        }
    ]
    result = validate_planning_answer(
        json.dumps(value),
        {
            "S1": {51: "public static final int POLL_INTERVAL_SECONDS = 900;"},
        },
    )
    assert result.status == "invalid_schema"
