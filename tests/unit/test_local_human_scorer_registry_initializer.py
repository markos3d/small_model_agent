import hashlib
import json
import os
from pathlib import Path

import pytest

from smc.adapters.authentication.local_registry import LocalRegistryHumanScorerAuthenticator
from smc.adapters.authentication.local_registry_initializer import (
    DeterministicAuthenticationProofReader,
    DeterministicExclusiveRegistryCreator,
    ExclusiveRegistryCreator,
    FilesystemLocalHumanScorerAuthenticationRegistryInitializer,
    StableAuthenticationProofReader,
    serialize_local_human_scorer_authentication_registry,
)
from smc.application.initialize_human_scorer_registry import (
    InitializeLocalHumanScorerAuthenticationRegistryRequest,
)
from smc.application.ports.human_scorer_registry_initialization import (
    AuthenticationProofUnavailableError,
    RegistryAlreadyExistsError,
    RegistryDestinationUnavailableError,
    UnsafeAuthenticationProofError,
)


def _request(tmp_path: Path) -> InitializeLocalHumanScorerAuthenticationRegistryRequest:
    return InitializeLocalHumanScorerAuthenticationRegistryRequest(
        issuer_id="issuer-1",
        principal_id="principal.1",
        authentication_proof_path=tmp_path / "proof",
        registry_destination_path=tmp_path / "registry.json",
    )


def test_serializes_exact_canonical_ascii_bytes_with_one_terminal_lf() -> None:
    digest = "ab" * 32

    content = serialize_local_human_scorer_authentication_registry("issüer", "principal", digest)

    assert content == (
        b'{"format_identity":{"name":"local_human_scorer_authentication_registry",'
        b'"version":1},"issuer_id":"iss\\u00fcer","principals":[{"principal_id":'
        b'"principal","proof_sha256":"' + digest.encode("ascii") + b'"}]}\n'
    )
    assert not content.endswith(b"\n\n")


def test_adapter_hashes_complete_proof_and_created_document_authenticates(tmp_path: Path) -> None:
    proof = bytes(range(256))
    request = _request(tmp_path)
    request.authentication_proof_path.write_bytes(proof)

    FilesystemLocalHumanScorerAuthenticationRegistryInitializer().initialize(request)

    document = json.loads(request.registry_destination_path.read_text(encoding="utf-8"))
    assert document["principals"][0]["proof_sha256"] == hashlib.sha256(proof).hexdigest()
    principal = LocalRegistryHumanScorerAuthenticator(
        request.registry_destination_path
    ).authenticate(request.authentication_proof_path)
    assert (principal.issuer_id, principal.principal_id) == ("issuer-1", "principal.1")


@pytest.mark.parametrize(
    ("size", "accepted"),
    [(31, False), (32, True), (4096, True), (4097, False)],
)
def test_exact_proof_boundaries(tmp_path: Path, size: int, accepted: bool) -> None:
    path = tmp_path / "proof"
    path.write_bytes(b"x" * size)

    if accepted:
        assert StableAuthenticationProofReader().read(path) == b"x" * size
    else:
        with pytest.raises(UnsafeAuthenticationProofError):
            StableAuthenticationProofReader().read(path)


def test_missing_proof_is_unavailable_and_directory_is_unsafe(tmp_path: Path) -> None:
    with pytest.raises(AuthenticationProofUnavailableError):
        StableAuthenticationProofReader().read(tmp_path / "missing")
    with pytest.raises(UnsafeAuthenticationProofError):
        StableAuthenticationProofReader().read(tmp_path)


def test_explicit_proof_symlink_to_regular_file_is_accepted(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.write_bytes(b"x" * 32)
    link = tmp_path / "proof-link"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("symlinks are unavailable")

    assert StableAuthenticationProofReader().read(link) == b"x" * 32


@pytest.mark.parametrize("kind", ["file", "directory", "symlink", "broken_symlink"])
def test_every_existing_destination_kind_is_refused_before_proof_read(
    tmp_path: Path, kind: str
) -> None:
    request = _request(tmp_path)
    destination = request.registry_destination_path
    if kind == "file":
        destination.write_text("malformed registry", encoding="utf-8")
    elif kind == "directory":
        destination.mkdir()
    else:
        target = tmp_path / ("target" if kind == "symlink" else "missing")
        if kind == "symlink":
            target.write_text("target", encoding="utf-8")
        try:
            destination.symlink_to(target)
        except OSError:
            pytest.skip("symlinks are unavailable")
    reader = DeterministicAuthenticationProofReader(b"x" * 32)

    with pytest.raises(RegistryAlreadyExistsError):
        FilesystemLocalHumanScorerAuthenticationRegistryInitializer(reader).initialize(request)

    assert reader.paths == []


def test_concurrent_creation_from_creator_is_authoritative(tmp_path: Path) -> None:
    request = _request(tmp_path)
    reader = DeterministicAuthenticationProofReader(b"x" * 32)
    creator = DeterministicExclusiveRegistryCreator(RegistryAlreadyExistsError())

    with pytest.raises(RegistryAlreadyExistsError):
        FilesystemLocalHumanScorerAuthenticationRegistryInitializer(reader, creator).initialize(
            request
        )


def test_missing_parent_is_destination_unavailable(tmp_path: Path) -> None:
    destination = tmp_path / "missing" / "registry"
    with pytest.raises(RegistryDestinationUnavailableError):
        ExclusiveRegistryCreator().create(destination, b"document\n")


def test_zero_write_rolls_back_created_destination(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "registry"
    monkeypatch.setattr(os, "write", lambda descriptor, content: 0)

    with pytest.raises(RuntimeError):
        ExclusiveRegistryCreator().create(destination, b"document\n")

    assert not destination.exists()


def test_positive_short_writes_continue_until_complete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "registry"
    actual_write = os.write
    calls: list[int] = []

    def short_write(descriptor: int, content: bytes | memoryview) -> int:
        limited = content[:3]
        calls.append(len(limited))
        return actual_write(descriptor, limited)

    monkeypatch.setattr(os, "write", short_write)
    ExclusiveRegistryCreator().create(destination, b"complete document\n")

    assert destination.read_bytes() == b"complete document\n"
    assert len(calls) > 1


@pytest.mark.parametrize("failure", ["write", "fsync", "close", "interrupt"])
def test_storage_failures_and_interruptions_roll_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    destination = tmp_path / "registry"

    def raise_os_error(*args: object) -> int:
        raise OSError

    if failure == "write":
        monkeypatch.setattr(os, "write", raise_os_error)
    elif failure == "fsync":
        monkeypatch.setattr(os, "fsync", raise_os_error)
    elif failure == "interrupt":

        def interrupt(*args: object) -> int:
            raise KeyboardInterrupt

        monkeypatch.setattr(os, "write", interrupt)
    else:
        actual_close = os.close
        close_calls = 0

        def fail_once(descriptor: int) -> None:
            nonlocal close_calls
            close_calls += 1
            if close_calls == 1:
                raise OSError
            actual_close(descriptor)

        monkeypatch.setattr(os, "close", fail_once)

    with pytest.raises(RuntimeError):
        ExclusiveRegistryCreator().create(destination, b"complete document\n")

    assert not destination.exists()


def test_identity_checked_rollback_never_unlinks_replacement(tmp_path: Path) -> None:
    destination = tmp_path / "registry"
    destination.write_bytes(b"created")
    created = os.lstat(destination)
    identity = created.st_dev, created.st_ino
    destination.unlink()
    destination.write_bytes(b"replacement")

    ExclusiveRegistryCreator._rollback_if_owned(destination, identity)

    assert destination.read_bytes() == b"replacement"


def test_rollback_failure_leaves_partial_that_later_initialization_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    request = _request(tmp_path)
    monkeypatch.setattr(os, "write", lambda descriptor, content: 0)

    def fail_rollback(destination: Path, identity: tuple[int, int] | None) -> None:
        raise OSError

    monkeypatch.setattr(
        ExclusiveRegistryCreator,
        "_rollback_if_owned",
        staticmethod(fail_rollback),
    )

    with pytest.raises(RuntimeError):
        ExclusiveRegistryCreator().create(request.registry_destination_path, b"partial")
    assert request.registry_destination_path.exists()
    with pytest.raises(RegistryAlreadyExistsError):
        FilesystemLocalHumanScorerAuthenticationRegistryInitializer(
            DeterministicAuthenticationProofReader(b"x" * 32)
        ).initialize(request)


def test_destination_inspection_failure_precedes_proof_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    request = _request(tmp_path)
    reader = DeterministicAuthenticationProofReader(b"x" * 32)

    def unavailable(path: Path) -> os.stat_result:
        raise PermissionError

    monkeypatch.setattr(os, "lstat", unavailable)

    with pytest.raises(RegistryDestinationUnavailableError):
        FilesystemLocalHumanScorerAuthenticationRegistryInitializer(reader).initialize(request)

    assert reader.paths == []


def test_serialization_failure_crosses_as_an_unclassified_storage_exception(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import smc.adapters.authentication.local_registry_initializer as adapter_module

    request = _request(tmp_path)

    def fail_serialization(issuer: str, principal: str, digest: str) -> bytes:
        raise ValueError("sensitive")

    monkeypatch.setattr(
        adapter_module,
        "serialize_local_human_scorer_authentication_registry",
        fail_serialization,
    )

    with pytest.raises(RuntimeError) as raised:
        FilesystemLocalHumanScorerAuthenticationRegistryInitializer(
            DeterministicAuthenticationProofReader(b"x" * 32)
        ).initialize(request)
    assert raised.value.args == ()
    assert raised.value.__cause__ is None
