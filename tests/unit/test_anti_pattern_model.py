import pytest
from pydantic import ValidationError

from smc.domain.anti_pattern import AntiPattern
from smc.domain.artifact import ArtifactRole
from smc.domain.knowledge import KnowledgeKind


def make_anti_pattern(**updates: object) -> AntiPattern:
    values: dict[str, object] = {
        "id": "anti-inline-mock-data",
        "kind": "anti_pattern",
        "severity": "high",
        "match": {
            "artifact_roles": ["production"],
            "indicators": ["large_inline_object_array"],
        },
        "message": "Production components must not contain inline mock data.",
        "action": {
            "retrieval": "exclude_as_pattern",
            "review": "fail",
        },
    }
    values.update(updates)
    return AntiPattern.model_validate(values)


def test_anti_pattern_represents_the_documented_contract() -> None:
    anti_pattern = make_anti_pattern()

    assert anti_pattern.id == "anti-inline-mock-data"
    assert anti_pattern.kind == "anti_pattern"
    assert anti_pattern.severity == "high"
    assert anti_pattern.match.artifact_roles == (ArtifactRole.PRODUCTION,)
    assert anti_pattern.match.indicators == ("large_inline_object_array",)
    assert anti_pattern.action.retrieval == "exclude_as_pattern"
    assert anti_pattern.action.review == "fail"


def test_anti_pattern_normalizes_match_collections() -> None:
    anti_pattern = make_anti_pattern(
        match={
            "artifact_roles": ["test", "production"],
            "indicators": ["mock_service", "large_inline_object_array"],
        }
    )

    assert anti_pattern.match.artifact_roles == (
        ArtifactRole.PRODUCTION,
        ArtifactRole.TEST,
    )
    assert anti_pattern.match.indicators == (
        "large_inline_object_array",
        "mock_service",
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", "invalid identifier"),
        ("kind", "rule"),
        ("severity", " high"),
        ("message", " "),
        ("message", " Message with surrounding whitespace. "),
    ],
)
def test_anti_pattern_rejects_invalid_contract_values(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        make_anti_pattern(**{field: value})


@pytest.mark.parametrize("field", ["id", "kind", "severity", "match", "message", "action"])
def test_anti_pattern_requires_every_documented_field(field: str) -> None:
    values = make_anti_pattern().model_dump()
    del values[field]

    with pytest.raises(ValidationError, match="Field required"):
        AntiPattern.model_validate(values)


def test_anti_pattern_rejects_unknown_fields_and_invalid_nested_contracts() -> None:
    with pytest.raises(ValidationError, match="Extra inputs"):
        make_anti_pattern(unexpected=True)

    with pytest.raises(ValidationError, match="Extra inputs"):
        make_anti_pattern(
            match={
                "artifact_roles": ["production"],
                "indicators": ["large_inline_object_array"],
                "scope": "frontend",
            }
        )

    with pytest.raises(ValidationError, match="Input should be"):
        make_anti_pattern(
            match={
                "artifact_roles": ["implementation"],
                "indicators": ["large_inline_object_array"],
            }
        )

    with pytest.raises(ValidationError, match="identifier characters"):
        make_anti_pattern(
            match={
                "artifact_roles": ["production"],
                "indicators": ["inline mock data"],
            }
        )

    with pytest.raises(ValidationError, match="duplicates"):
        make_anti_pattern(
            match={
                "artifact_roles": ["production", "production"],
                "indicators": ["large_inline_object_array"],
            }
        )

    with pytest.raises(ValidationError, match="Extra inputs"):
        make_anti_pattern(
            action={
                "retrieval": "exclude_as_pattern",
                "review": "fail",
                "generation": "block",
            }
        )


def test_anti_pattern_and_nested_models_are_immutable() -> None:
    anti_pattern = make_anti_pattern()

    with pytest.raises(ValidationError, match="frozen"):
        anti_pattern.message = "Changed."  # type: ignore[misc]

    with pytest.raises(ValidationError, match="frozen"):
        anti_pattern.match.indicators = ("changed",)  # type: ignore[misc]

    with pytest.raises(ValidationError, match="frozen"):
        anti_pattern.action.review = "warn"  # type: ignore[misc]


def test_anti_pattern_remains_separate_from_knowledge_item_kinds() -> None:
    assert "anti_pattern" not in {kind.value for kind in KnowledgeKind}
