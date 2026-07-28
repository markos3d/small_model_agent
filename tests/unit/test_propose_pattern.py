from datetime import UTC, datetime

import pytest

from smc.application.ports.source_repository import (
    SourceDocument,
    SourceEntry,
    SourceScanResult,
)
from smc.application.propose_pattern import ProposePattern, ProposePatternRequest
from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    EvidenceSignal,
    RepositoryArtifact,
)
from smc.domain.errors import (
    PatternProposalInputError,
    PatternProposalRepositoryError,
    PatternValidationError,
)
from smc.domain.fingerprint import fingerprint_source_text
from smc.domain.pattern import Pattern
from smc.domain.repository import RepositoryDescriptor
from smc.domain.scan import RepositoryScanSnapshot, ScanRecord, ScanStatus


class StubSourceRepository:
    def __init__(self, scan: SourceScanResult) -> None:
        self.scan_result = scan

    def scan(self) -> SourceScanResult:
        return self.scan_result

    def entries(self) -> object:
        return ()

    def read_text(self, entry: SourceEntry) -> str:
        raise AssertionError(f"unexpected read: {entry}")


class StubArtifactIndex:
    def __init__(self, snapshot: RepositoryScanSnapshot | None) -> None:
        self.snapshot = snapshot

    def load_latest_completed_scan(self, repository_id: str) -> RepositoryScanSnapshot | None:
        assert repository_id == "repo_test"
        return self.snapshot


class StubPatternSource:
    def __init__(self, patterns: tuple[Pattern, ...] = ()) -> None:
        self.patterns = patterns

    def load(self) -> tuple[Pattern, ...]:
        return self.patterns


class StubProposalSupport:
    def __init__(self, *, destination_exists: bool = False) -> None:
        self.exists = destination_exists
        self.rendered: list[Pattern] = []

    def destination_exists(self, relative_path: str) -> bool:
        assert relative_path.startswith("patterns/angular/")
        return self.exists

    def render_metadata(self, pattern: Pattern) -> str:
        self.rendered.append(pattern)
        return f"id: {pattern.id}\nstatus: {pattern.status.value}\n"


def document(path: str, text: str = "source\n") -> SourceDocument:
    return SourceDocument(
        SourceEntry(relative_path=path, absolute_path=None, size_bytes=len(text.encode())),  # type: ignore[arg-type]
        text,
    )


def artifact(
    path: str,
    *,
    role: ArtifactRole = ArtifactRole.PRODUCTION,
    quality: ArtifactQuality = ArtifactQuality.APPROVED_CANDIDATE,
) -> RepositoryArtifact:
    return RepositoryArtifact(
        id=f"artifact-{path}",
        path=path,
        language="typescript",
        artifact_type="source",
        classification=ArtifactClassification(
            role=role,
            quality=quality,
            confidence=1.0,
            reasons=(EvidenceSignal(code="classified", path=path, detail="fixture"),),
        ),
    )


def snapshot(
    documents: tuple[SourceDocument, ...],
    artifacts: tuple[RepositoryArtifact, ...],
) -> RepositoryScanSnapshot:
    return RepositoryScanSnapshot(
        scan=ScanRecord(
            id="scan_test",
            repository_id="repo_test",
            started_at=datetime(2026, 7, 28, tzinfo=UTC),
            completed_at=datetime(2026, 7, 28, tzinfo=UTC),
            status=ScanStatus.COMPLETED,
            schema_version=1,
        ),
        artifacts=artifacts,
        fingerprints=tuple(
            fingerprint_source_text(
                item.relative_path,
                item.text,
                size_bytes=item.entry.size_bytes,
            )
            for item in documents
        ),
    )


def request(**updates: object) -> ProposePatternRequest:
    values: dict[str, object] = {
        "source_path": "src/customer",
        "identifier": "angular-customer-v1",
        "name": "Angular customer",
        "stack_name": "angular",
        "stack_constraint": ">=17",
        "intents": ("create_customer",),
        "constraints": ("use_facade",),
        "allowed_copy": ("structure",),
    }
    values.update(updates)
    return ProposePatternRequest(**values)  # type: ignore[arg-type]


def service(
    documents: tuple[SourceDocument, ...],
    artifacts: tuple[RepositoryArtifact, ...],
    *,
    stored_snapshot: RepositoryScanSnapshot | None | object = ...,
    clean: bool | None = True,
    commit: str | None = "a" * 40,
    patterns: tuple[Pattern, ...] = (),
    destination_exists: bool = False,
) -> ProposePattern:
    current_snapshot = snapshot(documents, artifacts) if stored_snapshot is ... else stored_snapshot
    return ProposePattern(
        repository=RepositoryDescriptor(
            id="repo_test",
            root=".",  # type: ignore[arg-type]
            commit_sha=commit,
        ),
        repository_name="customer-portal",
        configured_stacks=("angular", "spring"),
        pattern_location="patterns",
        working_tree_clean=clean,
        source_repository=StubSourceRepository(SourceScanResult(documents, ())),
        artifact_index=StubArtifactIndex(current_snapshot),  # type: ignore[arg-type]
        pattern_source=StubPatternSource(patterns),
        proposal_support=StubProposalSupport(destination_exists=destination_exists),
    )


def test_preview_is_deterministic_candidate_and_plans_direct_source_copies() -> None:
    documents = (
        document("src/customer/facade.ts"),
        document("src/customer/component.ts"),
        document("src/customer/nested/not-selected.ts"),
        document("src/other/ignored.ts"),
    )
    artifacts = tuple(artifact(item.relative_path) for item in documents)

    result = service(documents, artifacts).execute(
        request(prohibited_copy=("secrets", "identifiers"))
    )

    assert result.input_path == "src/customer"
    assert result.scan_id == "scan_test"
    assert result.destination == "patterns/angular/angular-customer-v1"
    assert result.pattern.status.value == "candidate"
    assert result.pattern.source.repository == "customer-portal"
    assert result.pattern.source.commit == "a" * 40
    assert result.pattern.prohibited_copy == (
        "business_constants",
        "identifiers",
        "mock_data",
        "secrets",
    )
    assert [(item.source, item.destination) for item in result.source_files] == [
        (
            "src/customer/component.ts",
            "patterns/angular/angular-customer-v1/component.ts",
        ),
        ("src/customer/facade.ts", "patterns/angular/angular-customer-v1/facade.ts"),
    ]
    assert result.metadata_yaml == "id: angular-customer-v1\nstatus: candidate\n"


def test_file_input_selects_only_the_exact_file() -> None:
    documents = (
        document("src/customer/component.ts"),
        document("src/customer/facade.ts"),
    )
    artifacts = tuple(artifact(item.relative_path) for item in documents)

    result = service(documents, artifacts).execute(
        request(source_path=r"src\customer\component.ts")
    )

    assert [item.source for item in result.source_files] == ["src/customer/component.ts"]


@pytest.mark.parametrize(
    ("source_path", "code"),
    [
        ("../outside", "invalid_source_path"),
        ("patterns/angular/existing", "pattern_library_as_source"),
        ("src/missing", "source_not_available"),
    ],
)
def test_invalid_source_inputs_are_actionable(source_path: str, code: str) -> None:
    documents = (document("src/customer/component.ts"),)
    artifacts = (artifact(documents[0].relative_path),)

    with pytest.raises(PatternProposalInputError) as captured:
        service(documents, artifacts).execute(request(source_path=source_path))

    assert captured.value.code == code


def test_unconfigured_stack_is_rejected() -> None:
    documents = (document("src/customer/component.ts"),)
    artifacts = (artifact(documents[0].relative_path),)

    with pytest.raises(PatternProposalInputError) as captured:
        service(documents, artifacts).execute(request(stack_name="vue", stack_constraint=">=3"))

    assert captured.value.code == "unconfigured_stack"


@pytest.mark.parametrize(
    ("stored_snapshot", "clean", "commit", "code"),
    [
        (None, True, "a" * 40, "missing_completed_scan"),
        (..., False, "a" * 40, "dirty_working_tree"),
        (..., None, "a" * 40, "unavailable_git_status"),
        (..., True, None, "missing_git_head"),
    ],
)
def test_repository_preconditions_are_required(
    stored_snapshot: RepositoryScanSnapshot | None | object,
    clean: bool | None,
    commit: str | None,
    code: str,
) -> None:
    documents = (document("src/customer/component.ts"),)
    artifacts = (artifact(documents[0].relative_path),)

    with pytest.raises(PatternProposalRepositoryError) as captured:
        service(
            documents,
            artifacts,
            stored_snapshot=stored_snapshot,
            clean=clean,
            commit=commit,
        ).execute(request(source_path=documents[0].relative_path))

    assert captured.value.code == code


def test_changed_repository_content_requires_a_new_scan() -> None:
    previous = (document("src/customer/component.ts", "before\n"),)
    current = (document("src/customer/component.ts", "after\n"),)
    artifacts = (artifact(current[0].relative_path),)

    with pytest.raises(PatternProposalRepositoryError) as captured:
        service(
            current,
            artifacts,
            stored_snapshot=snapshot(previous, artifacts),
        ).execute(request(source_path=current[0].relative_path))

    assert captured.value.code == "stale_completed_scan"
    assert "changed" in str(captured.value)


def test_ineligible_source_is_rejected_by_the_central_policy() -> None:
    documents = (document("src/customer/component.spec.ts"),)
    artifacts = (
        artifact(
            documents[0].relative_path,
            role=ArtifactRole.TEST,
            quality=ArtifactQuality.NEUTRAL,
        ),
    )

    with pytest.raises(PatternValidationError) as captured:
        service(documents, artifacts).execute(request(source_path=documents[0].relative_path))

    assert captured.value.issues[0].code == "ineligible_pattern_source"
    assert "role 'test'" in captured.value.issues[0].message


@pytest.mark.parametrize(
    ("patterns", "destination_exists", "code"),
    [
        (
            (
                Pattern.model_validate(
                    {
                        "id": "angular-customer-v1",
                        "name": "Existing",
                        "status": "approved",
                        "quality": "production",
                        "intents": ["create_customer"],
                        "stack": {"angular": ">=17"},
                        "source": {"repository": "portal", "commit": "abc123"},
                        "allowed_copy": ["structure"],
                        "prohibited_copy": ["mock_data"],
                        "constraints": ["use_facade"],
                        "metadata_path": "patterns/angular/existing/pattern.yaml",
                    }
                ),
            ),
            False,
            "pattern_identifier_exists",
        ),
        ((), True, "pattern_destination_exists"),
    ],
)
def test_existing_identifier_or_destination_is_never_overwritten(
    patterns: tuple[Pattern, ...],
    destination_exists: bool,
    code: str,
) -> None:
    documents = (document("src/customer/component.ts"),)
    artifacts = (artifact(documents[0].relative_path),)

    with pytest.raises(PatternValidationError) as captured:
        service(
            documents,
            artifacts,
            patterns=patterns,
            destination_exists=destination_exists,
        ).execute(request(source_path=documents[0].relative_path))

    assert captured.value.issues[0].code == code
