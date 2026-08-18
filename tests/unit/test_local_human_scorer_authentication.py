import hashlib
import json
from pathlib import Path

import pytest

from smc.adapters.authentication.local_registry import LocalRegistryHumanScorerAuthenticator
from smc.application.ports.human_scorer_authentication import (
    HumanScorerAuthenticationRejectedError,
    HumanScorerAuthenticationUnavailableError,
)
from smc.domain.human_scorer_authentication import (
    CANONICAL_AUTHENTICATED_HUMAN_SCORER_PRINCIPAL_V1,
)


def _registry(path: Path, proof: bytes) -> None:
    path.write_text(
        json.dumps(
            {
                "format_identity": {
                    "name": "local_human_scorer_authentication_registry",
                    "version": 1,
                },
                "issuer_id": "local-benchmark-team",
                "principals": [
                    {
                        "principal_id": "scorer-001",
                        "proof_sha256": hashlib.sha256(proof).hexdigest(),
                    }
                ],
            }
        ),
        encoding="utf-8",
    )


def test_authenticates_one_unique_local_principal(tmp_path: Path) -> None:
    proof = b"one scorer controlled opaque bearer proof"
    proof_path = tmp_path / "proof"
    registry_path = tmp_path / "registry.json"
    proof_path.write_bytes(proof)
    _registry(registry_path, proof)

    principal = LocalRegistryHumanScorerAuthenticator(registry_path).authenticate(proof_path)

    assert principal.format_identity == CANONICAL_AUTHENTICATED_HUMAN_SCORER_PRINCIPAL_V1
    assert principal.issuer_id == "local-benchmark-team"
    assert principal.principal_id == "scorer-001"
    assert "proof" not in principal.model_dump()


def test_rejects_wrong_proof_without_detail(tmp_path: Path) -> None:
    proof_path = tmp_path / "proof"
    registry_path = tmp_path / "registry.json"
    proof_path.write_bytes(b"a wrong but sufficiently long opaque bearer proof")
    _registry(registry_path, b"the actual scorer controlled opaque proof")

    with pytest.raises(HumanScorerAuthenticationRejectedError) as raised:
        LocalRegistryHumanScorerAuthenticator(registry_path).authenticate(proof_path)

    assert raised.value.args == ()


def test_malformed_registry_is_sanitized_as_unavailable(tmp_path: Path) -> None:
    proof_path = tmp_path / "proof"
    registry_path = tmp_path / "registry.json"
    proof_path.write_bytes(b"one scorer controlled opaque bearer proof")
    registry_path.write_text('{"secret":"sensitive"}', encoding="utf-8")

    with pytest.raises(HumanScorerAuthenticationUnavailableError) as raised:
        LocalRegistryHumanScorerAuthenticator(registry_path).authenticate(proof_path)

    assert raised.value.args == ()
