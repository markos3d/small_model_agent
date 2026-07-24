import pytest
from pydantic import ValidationError

from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    EvidenceSignal,
)


def test_manual_override_requires_provenance() -> None:
    with pytest.raises(ValidationError, match="provenance"):
        ArtifactClassification(
            role=ArtifactRole.PRODUCTION,
            quality=ArtifactQuality.APPROVED,
            confidence=1.0,
            reasons=(EvidenceSignal(code="manual", detail="reviewed"),),
            manually_overridden=True,
        )
