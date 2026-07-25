from smc.application.list_patterns import ListPatterns
from smc.domain.pattern import Pattern


def pattern(identifier: str, status: str, metadata_path: str) -> Pattern:
    return Pattern.model_validate(
        {
            "id": identifier,
            "name": f"Pattern {identifier}",
            "status": status,
            "quality": "production",
            "intents": ["create_feature"],
            "stack": {"angular": ">=17"},
            "source": {"repository": "customer-portal", "commit": "abc123"},
            "allowed_copy": ["structure"],
            "prohibited_copy": ["identifiers", "mock_data"],
            "constraints": ["use_facade"],
            "metadata_path": metadata_path,
        }
    )


class StubPatternSource:
    def __init__(self, patterns: tuple[Pattern, ...]) -> None:
        self._patterns = patterns

    def load(self) -> tuple[Pattern, ...]:
        return self._patterns


def test_list_patterns_returns_every_status_in_deterministic_order() -> None:
    patterns = (
        pattern("forbidden-id", "forbidden", "patterns/angular/forbidden/pattern.yaml"),
        pattern("candidate-id", "candidate", "patterns/angular/candidate/pattern.yaml"),
        pattern("approved-id", "approved", "patterns/angular/approved/pattern.yaml"),
        pattern("deprecated-id", "deprecated", "patterns/angular/deprecated/pattern.yaml"),
    )

    result = ListPatterns(StubPatternSource(patterns)).execute()

    assert [(item.id, item.metadata_path, item.status.value) for item in result.patterns] == [
        ("approved-id", "patterns/angular/approved/pattern.yaml", "approved"),
        ("candidate-id", "patterns/angular/candidate/pattern.yaml", "candidate"),
        ("deprecated-id", "patterns/angular/deprecated/pattern.yaml", "deprecated"),
        ("forbidden-id", "patterns/angular/forbidden/pattern.yaml", "forbidden"),
    ]
    assert result.counts_by_status == {
        "approved": 1,
        "candidate": 1,
        "deprecated": 1,
        "forbidden": 1,
    }
