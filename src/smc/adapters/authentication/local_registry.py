"""Offline bearer-proof verification against one local principal registry."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from smc.application.ports.human_scorer_authentication import (
    HumanScorerAuthenticationRejectedError,
    HumanScorerAuthenticationUnavailableError,
)
from smc.domain.human_scorer_authentication import (
    CANONICAL_AUTHENTICATED_HUMAN_SCORER_PRINCIPAL_V1,
    AuthenticatedHumanScorerPrincipal,
)

MAX_PROOF_BYTES = 4096
MAX_REGISTRY_BYTES = 1024 * 1024
_IDENTIFIER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class _RegistryIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(strict=True)
    version: int = Field(strict=True)


class _RegistryPrincipal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    principal_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)
    proof_sha256: str = Field(pattern=r"^[0-9a-f]{64}$", strict=True)


class _Registry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: _RegistryIdentity
    issuer_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)
    principals: tuple[_RegistryPrincipal, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_registry(self) -> _Registry:
        if self.format_identity.name != "local_human_scorer_authentication_registry":
            raise ValueError("unsupported registry identity")
        if self.format_identity.version != 1:
            raise ValueError("unsupported registry version")
        principal_ids = tuple(item.principal_id for item in self.principals)
        digests = tuple(item.proof_sha256 for item in self.principals)
        if len(set(principal_ids)) != len(principal_ids) or len(set(digests)) != len(digests):
            raise ValueError("registry entries must be unique")
        return self


class LocalRegistryHumanScorerAuthenticator:
    """Verify one bounded proof without exposing credential or registry detail."""

    def __init__(self, registry_path: Path) -> None:
        self._registry_path = registry_path

    def authenticate(self, proof_path: Path) -> AuthenticatedHumanScorerPrincipal:
        if not isinstance(proof_path, Path) or not proof_path.is_absolute():
            raise ValueError("authentication proof path must be absolute")
        try:
            proof = self._stable_read(proof_path, MAX_PROOF_BYTES)
        except Exception:
            raise HumanScorerAuthenticationRejectedError() from None
        if len(proof) < 32:
            raise HumanScorerAuthenticationRejectedError()
        try:
            registry_bytes = self._stable_read(self._registry_path, MAX_REGISTRY_BYTES)
            registry = _Registry.model_validate(
                json.loads(registry_bytes.decode("utf-8"), object_pairs_hook=self._unique_object)
            )
        except (OSError, UnicodeError, json.JSONDecodeError, ValidationError, ValueError):
            raise HumanScorerAuthenticationUnavailableError() from None

        proof_digest = hashlib.sha256(proof).hexdigest()
        matches = tuple(
            item
            for item in registry.principals
            if hmac.compare_digest(proof_digest, item.proof_sha256)
        )
        if len(matches) != 1:
            raise HumanScorerAuthenticationRejectedError()
        return AuthenticatedHumanScorerPrincipal(
            format_identity=CANONICAL_AUTHENTICATED_HUMAN_SCORER_PRINCIPAL_V1,
            issuer_id=registry.issuer_id,
            principal_id=matches[0].principal_id,
        )

    @staticmethod
    def _stable_read(path: Path, maximum: int) -> bytes:
        before = path.stat()
        if not path.is_file() or before.st_size > maximum:
            raise ValueError("unsafe authentication input")
        with path.open("rb") as stream:
            open_stat_before = os.fstat(stream.fileno())
            data = stream.read(maximum + 1)
            open_stat_after = os.fstat(stream.fileno())
        after = path.stat()

        def identity(value: os.stat_result) -> tuple[int, int, int, int]:
            return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns

        if not (
            identity(before)
            == identity(open_stat_before)
            == identity(open_stat_after)
            == identity(after)
        ):
            raise ValueError("authentication input changed")
        if len(data) != after.st_size or len(data) > maximum:
            raise ValueError("unsafe authentication input")
        return data

    @staticmethod
    def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate registry key")
            result[key] = value
        return result
