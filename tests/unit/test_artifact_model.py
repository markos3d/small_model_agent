import pytest
from pydantic import ValidationError

from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    EvidenceSignal,
    OverrideProvenance,
)


def test_manual_override_requires_provenance() -> None:
    with pytest.raises(ValidationError, match="provenance"):
        ArtifactClassification(
            role=ArtifactRole.PRODUCTION,
            quality=ArtifactQuality.APPROVED,
            confidence=1.0,
            reasons=(
                EvidenceSignal(
                    code="manual_override_role",
                    path="src/example.ts",
                    detail="reviewed",
                ),
            ),
        )


def test_override_provenance_requires_visible_override_reason() -> None:
    with pytest.raises(ValidationError, match="visible provenance"):
        ArtifactClassification(
            role=ArtifactRole.PRODUCTION,
            quality=ArtifactQuality.APPROVED,
            confidence=1.0,
            reasons=(
                EvidenceSignal(code="source", path="src/example.ts", detail="source evidence"),
            ),
            override_provenance=OverrideProvenance(
                source=".smc/classifications.yaml",
                reason="reviewed",
            ),
        )
