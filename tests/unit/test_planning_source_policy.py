import pytest

from smc.domain.artifact import ArtifactClassification, RepositoryArtifact
from smc.domain.policies import planning_source_eligibility, production_pattern_eligibility


def migration(*, quality="neutral", reason="path_role"):
    return RepositoryArtifact(
        id="migration",
        path="db/001.sql",
        artifact_type="sql",
        classification=ArtifactClassification(
            role="migration",
            quality=quality,
            confidence=1,
            reasons=({"code": reason, "path": "db/001.sql", "detail": "fixture"},),
        ),
    )


@pytest.mark.parametrize("quality", ["approved", "approved_candidate", "neutral"])
def test_safe_migration_needs_explicit_scope_even_if_approved(quality):
    item = migration(quality=quality)
    assert not planning_source_eligibility(item).eligible
    assert planning_source_eligibility(item, migration_evidence=True).eligible


@pytest.mark.parametrize("quality", ["forbidden", "discouraged", "unknown"])
def test_explicit_migration_scope_does_not_override_quality(quality):
    assert not planning_source_eligibility(
        migration(quality=quality), migration_evidence=True
    ).eligible


@pytest.mark.parametrize("reason", ["mock", "test_path", "generated_file", "deprecated_symbol"])
def test_explicit_migration_scope_does_not_override_safety_evidence(reason):
    assert not planning_source_eligibility(
        migration(reason=reason), migration_evidence=True
    ).eligible


def test_reading_neutral_sql_does_not_approve_it_as_a_pattern():
    item = migration()
    assert planning_source_eligibility(item, migration_evidence=True).eligible
    assert not production_pattern_eligibility(item).eligible
