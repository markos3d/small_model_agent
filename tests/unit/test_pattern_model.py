from datetime import date

import pytest
from pydantic import ValidationError

from smc.domain.pattern import Pattern, PatternQuality, PatternStatus


def make_pattern(**updates: object) -> Pattern:
    values: dict[str, object] = {
        "id": "angular-table-filtering-v1",
        "name": "Angular table filtering",
        "status": PatternStatus.APPROVED,
        "quality": PatternQuality.PRODUCTION,
        "intents": ["create_table", "add_filtering"],
        "stack": {"spring": ">=3.3", "angular": ">=17"},
        "source": {"repository": "customer-portal", "commit": "abc123"},
        "allowed_copy": ["structure", "control_flow"],
        "prohibited_copy": ["mock_data", "identifiers"],
        "constraints": ["no_direct_http", "component_uses_facade"],
        "metadata_path": "patterns/angular/table-filtering/pattern.yaml",
        "source_paths": [
            "patterns/angular/table-filtering/facade.ts",
            "patterns/angular/table-filtering/component.ts",
        ],
    }
    values.update(updates)
    return Pattern.model_validate(values)


def test_pattern_normalizes_symbolic_lists_stack_and_source_paths() -> None:
    pattern = make_pattern()

    assert pattern.intents == ("add_filtering", "create_table")
    assert pattern.stack == {"angular": ">=17", "spring": ">=3.3"}
    assert pattern.constraints == ("component_uses_facade", "no_direct_http")
    assert pattern.source_paths == (
        "patterns/angular/table-filtering/component.ts",
        "patterns/angular/table-filtering/facade.ts",
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", "invalid identifier"),
        ("name", " Angular table filtering"),
        ("status", "active"),
        ("quality", "test"),
        ("intents", ["invalid intent"]),
        ("stack", {"angular": ""}),
        ("metadata_path", "patterns/angular/metadata.yaml"),
        ("source_paths", ["../outside.ts"]),
    ],
)
def test_pattern_rejects_invalid_contract_values(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        make_pattern(**{field: value})


@pytest.mark.parametrize(
    "field",
    [
        "id",
        "name",
        "status",
        "quality",
        "intents",
        "stack",
        "source",
        "allowed_copy",
        "prohibited_copy",
        "constraints",
        "metadata_path",
    ],
)
def test_pattern_requires_documented_and_derived_fields(field: str) -> None:
    values = make_pattern().model_dump()
    del values[field]

    with pytest.raises(ValidationError, match="Field required"):
        Pattern.model_validate(values)


def test_pattern_source_paths_default_to_empty() -> None:
    values = make_pattern().model_dump()
    del values["source_paths"]

    assert Pattern.model_validate(values).source_paths == ()


def test_pattern_rejects_unknown_nested_fields_and_invalid_copy_policy() -> None:
    with pytest.raises(ValidationError, match="Extra inputs"):
        make_pattern(unexpected=True)

    with pytest.raises(ValidationError, match="Extra inputs"):
        make_pattern(source={"repository": "portal", "commit": "abc123", "branch": "main"})

    with pytest.raises(ValidationError, match="both allowed and prohibited"):
        make_pattern(allowed_copy=["structure", "mock_data"])

    with pytest.raises(ValidationError, match="must include mock_data"):
        make_pattern(prohibited_copy=["identifiers"])


def test_pattern_rejects_duplicate_symbolic_values() -> None:
    with pytest.raises(ValidationError, match="duplicates"):
        make_pattern(constraints=["no_direct_http", "no_direct_http"])


@pytest.mark.parametrize("status", list(PatternStatus))
def test_pattern_accepts_every_documented_status(status: PatternStatus) -> None:
    assert make_pattern(status=status).status is status


def test_pattern_validates_provenance_and_optional_staleness() -> None:
    with pytest.raises(ValidationError, match="Field required"):
        make_pattern(source={"repository": "portal"})

    with pytest.raises(ValidationError, match="no whitespace"):
        make_pattern(source={"repository": "customer portal", "commit": "abc123"})

    with pytest.raises(ValidationError, match="valid_until"):
        make_pattern(valid_from=date(2026, 2, 1), valid_until=date(2026, 1, 1))

    pattern = make_pattern(
        valid_from=date(2026, 1, 1),
        valid_until=date(2026, 2, 1),
        replacement_id="angular-table-filtering-v2",
    )

    assert pattern.replacement_id == "angular-table-filtering-v2"
