"""Exclusive filesystem initialization of one canonical local scorer registry."""

from __future__ import annotations

import hashlib
import json
import os
import stat
from contextlib import suppress
from pathlib import Path
from typing import Protocol

from smc.application.initialize_human_scorer_registry import (
    InitializeLocalHumanScorerAuthenticationRegistryRequest,
)
from smc.application.ports.human_scorer_registry_initialization import (
    AuthenticationProofUnavailableError,
    RegistryAlreadyExistsError,
    RegistryDestinationUnavailableError,
    UnsafeAuthenticationProofError,
)

MIN_PROOF_BYTES = 32
MAX_PROOF_BYTES = 4096


class StableAuthenticationProofReaderPort(Protocol):
    def read(self, path: Path) -> bytes: ...


class ExclusiveRegistryCreatorPort(Protocol):
    def create(self, destination: Path, content: bytes) -> None: ...


class StableAuthenticationProofReader:
    """Read one explicitly selected stable regular file through a possible symlink."""

    def read(self, path: Path) -> bytes:
        try:
            before = path.stat()
        except OSError:
            raise AuthenticationProofUnavailableError() from None
        if not stat.S_ISREG(before.st_mode):
            raise UnsafeAuthenticationProofError()
        if before.st_size < MIN_PROOF_BYTES or before.st_size > MAX_PROOF_BYTES:
            raise UnsafeAuthenticationProofError()
        try:
            with path.open("rb") as stream:
                open_before = os.fstat(stream.fileno())
                data = stream.read(MAX_PROOF_BYTES + 1)
                open_after = os.fstat(stream.fileno())
        except OSError:
            raise AuthenticationProofUnavailableError() from None
        try:
            after = path.stat()
        except OSError:
            raise UnsafeAuthenticationProofError() from None

        def identity(value: os.stat_result) -> tuple[int, int, int, int]:
            return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns

        if not (
            identity(before) == identity(open_before) == identity(open_after) == identity(after)
        ):
            raise UnsafeAuthenticationProofError()
        if len(data) != after.st_size or not MIN_PROOF_BYTES <= len(data) <= MAX_PROOF_BYTES:
            raise UnsafeAuthenticationProofError()
        return data


class ExclusiveRegistryCreator:
    """Directly create, fully write, sync, and close one visible destination file."""

    def create(self, destination: Path, content: bytes) -> None:
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
        flags |= getattr(os, "O_NOFOLLOW", 0)
        flags |= getattr(os, "O_BINARY", 0)
        try:
            descriptor = os.open(destination, flags, 0o600)
        except FileExistsError:
            raise RegistryAlreadyExistsError() from None
        except OSError:
            raise RegistryDestinationUnavailableError() from None

        created_identity: tuple[int, int] | None = None
        descriptor_open = True
        try:
            created = os.fstat(descriptor)
            created_identity = created.st_dev, created.st_ino
            view = memoryview(content)
            written = 0
            while written < len(view):
                accepted = os.write(descriptor, view[written:])
                if accepted == 0:
                    raise OSError("zero-length registry write")
                written += accepted
            os.fsync(descriptor)
            os.close(descriptor)
            descriptor_open = False
        except BaseException:
            if descriptor_open:
                with suppress(OSError):
                    os.close(descriptor)
            try:
                self._rollback_if_owned(destination, created_identity)
            except OSError:
                raise RuntimeError() from None
            raise RuntimeError() from None

    @staticmethod
    def _rollback_if_owned(destination: Path, identity: tuple[int, int] | None) -> None:
        if identity is None:
            return
        try:
            current = os.lstat(destination)
        except FileNotFoundError:
            return
        if (current.st_dev, current.st_ino) == identity:
            os.unlink(destination)


class FilesystemLocalHumanScorerAuthenticationRegistryInitializer:
    """Own all credential reading, digesting, serialization, and storage details."""

    def __init__(
        self,
        proof_reader: StableAuthenticationProofReaderPort | None = None,
        registry_creator: ExclusiveRegistryCreatorPort | None = None,
    ) -> None:
        self._proof_reader = proof_reader or StableAuthenticationProofReader()
        self._registry_creator = registry_creator or ExclusiveRegistryCreator()

    def initialize(
        self,
        request: InitializeLocalHumanScorerAuthenticationRegistryRequest,
    ) -> None:
        self._inspect_absent_destination(request.registry_destination_path)
        try:
            proof = self._proof_reader.read(request.authentication_proof_path)
        except (UnsafeAuthenticationProofError, AuthenticationProofUnavailableError):
            raise
        except Exception:
            raise RuntimeError() from None
        if not MIN_PROOF_BYTES <= len(proof) <= MAX_PROOF_BYTES:
            raise UnsafeAuthenticationProofError()
        try:
            digest = hashlib.sha256(proof).hexdigest()
            content = serialize_local_human_scorer_authentication_registry(
                request.issuer_id,
                request.principal_id,
                digest,
            )
            self._registry_creator.create(request.registry_destination_path, content)
        except (RegistryAlreadyExistsError, RegistryDestinationUnavailableError):
            raise
        except Exception:
            raise RuntimeError() from None

    @staticmethod
    def _inspect_absent_destination(destination: Path) -> None:
        try:
            os.lstat(destination)
        except FileNotFoundError:
            return
        except OSError:
            raise RegistryDestinationUnavailableError() from None
        raise RegistryAlreadyExistsError()


def serialize_local_human_scorer_authentication_registry(
    issuer_id: str,
    principal_id: str,
    proof_sha256: str,
) -> bytes:
    document = {
        "format_identity": {
            "name": "local_human_scorer_authentication_registry",
            "version": 1,
        },
        "issuer_id": issuer_id,
        "principals": [
            {
                "principal_id": principal_id,
                "proof_sha256": proof_sha256,
            }
        ],
    }
    return (
        json.dumps(
            document,
            ensure_ascii=True,
            allow_nan=False,
            separators=(",", ":"),
        )
        + "\n"
    ).encode("utf-8")


class DeterministicAuthenticationProofReader:
    """Adapter-test double containing only explicitly supplied proof bytes."""

    def __init__(self, content: bytes | None = None, error: Exception | None = None) -> None:
        self.content = content
        self.error = error
        self.paths: list[Path] = []

    def read(self, path: Path) -> bytes:
        self.paths.append(path)
        if self.error is not None:
            raise self.error
        if self.content is None:
            raise AuthenticationProofUnavailableError()
        return self.content


class DeterministicExclusiveRegistryCreator:
    """Adapter-test double recording canonical bytes without touching a filesystem."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.created: list[tuple[Path, bytes]] = []

    def create(self, destination: Path, content: bytes) -> None:
        self.created.append((destination, content))
        if self.error is not None:
            raise self.error
