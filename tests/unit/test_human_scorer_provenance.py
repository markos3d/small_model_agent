from __future__ import annotations

import pytest
from pydantic import ValidationError

from smc.domain.human_scorer_authentication import (
    CANONICAL_AUTHENTICATED_HUMAN_SCORER_PRINCIPAL_V1,
    AuthenticatedHumanScorerPrincipal,
)
from smc.domain.human_scorer_provenance import (
    CANONICAL_HUMAN_SCORER_IDENTITY_V1,
    HumanScorerIdentity,
    create_human_scorer_provenance,
    decode_canonical_human_scorer_provenance,
    derive_human_scorer_identity,
)


def _principal(
    issuer_id: str = "local-benchmark-team",
    principal_id: str = "scorer-001",
) -> AuthenticatedHumanScorerPrincipal:
    return AuthenticatedHumanScorerPrincipal(
        format_identity=CANONICAL_AUTHENTICATED_HUMAN_SCORER_PRINCIPAL_V1,
        issuer_id=issuer_id,
        principal_id=principal_id,
    )


def test_identity_derives_only_canonical_fields_from_authenticated_principal() -> None:
    principal = _principal()

    identity = derive_human_scorer_identity(principal)

    assert identity.model_dump(mode="json") == {
        "format_identity": {"name": "canonical_human_scorer_identity", "version": 1},
        "issuer_id": "local-benchmark-team",
        "principal_id": "scorer-001",
    }
    assert identity.authenticated_principal is principal


def test_provenance_document_is_exact_compact_ascii_utf8_with_one_lf() -> None:
    provenance = create_human_scorer_provenance("suite-run-001", _principal())

    assert provenance.document_bytes == (
        b'{"format_identity":{"name":"canonical_user_prompt_only_human_scorer_provenance",'
        b'"version":1},"run_id":"suite-run-001","scorer_identity":{"format_identity":'
        b'{"name":"canonical_human_scorer_identity","version":1},'
        b'"issuer_id":"local-benchmark-team","principal_id":"scorer-001"}}\n'
    )
    decoded = decode_canonical_human_scorer_provenance(provenance.document_bytes)
    assert decoded.model_dump() == provenance.model_dump()
    assert decoded.document_bytes is provenance.document_bytes


def test_noncanonical_or_invalid_provenance_is_rejected() -> None:
    canonical = create_human_scorer_provenance("suite-run-001", _principal()).document_bytes

    with pytest.raises((ValueError, ValidationError)):
        decode_canonical_human_scorer_provenance(
            canonical.replace(b'"run_id":', b'"extra":1,"run_id":')
        )
    with pytest.raises((ValueError, ValidationError)):
        decode_canonical_human_scorer_provenance(
            canonical.replace(b'"version":1', b'"version":2', 1)
        )
    with pytest.raises((ValueError, ValidationError)):
        decode_canonical_human_scorer_provenance(canonical[:-1])


def test_identity_rejects_unsupported_format() -> None:
    with pytest.raises(ValidationError):
        HumanScorerIdentity(
            format_identity=CANONICAL_HUMAN_SCORER_IDENTITY_V1.model_copy(update={"version": 2}),
            issuer_id="local-benchmark-team",
            principal_id="scorer-001",
        )
