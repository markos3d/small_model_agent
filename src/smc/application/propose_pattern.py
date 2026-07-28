"""Deterministic, read-only pattern proposal preview."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from pydantic import ValidationError

from smc.application.incremental_fingerprints import IncrementalFingerprintPlanner
from smc.application.ports.artifact_index import ArtifactIndexPort
from smc.application.ports.pattern_proposal import PatternProposalSupportPort
from smc.application.ports.pattern_source import PatternSourcePort
from smc.application.ports.source_repository import SourceDocument, SourceRepositoryPort
from smc.domain.artifact import RepositoryArtifact
from smc.domain.errors import (
    PatternProposalInputError,
    PatternProposalRepositoryError,
    PatternValidationError,
    PatternValidationIssue,
)
from smc.domain.fingerprint import IncrementalDecisionKind
from smc.domain.pattern import Pattern
from smc.domain.policies import production_pattern_eligibility
from smc.domain.repository import RepositoryDescriptor

_DEFAULT_PROHIBITED_COPY = ("business_constants", "identifiers", "mock_data")


@dataclass(frozen=True)
class ProposePatternRequest:
    source_path: str
    identifier: str
    name: str
    stack_name: str
    stack_constraint: str
    intents: tuple[str, ...]
    constraints: tuple[str, ...]
    allowed_copy: tuple[str, ...]
    prohibited_copy: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProposedSourceCopy:
    source: str
    destination: str


@dataclass(frozen=True)
class ProposePatternResult:
    input_path: str
    scan_id: str
    pattern: Pattern
    destination: str
    source_files: tuple[ProposedSourceCopy, ...]
    metadata_yaml: str
    warnings: tuple[str, ...] = ()


class ProposePattern:
    def __init__(
        self,
        *,
        repository: RepositoryDescriptor,
        repository_name: str,
        configured_stacks: tuple[str, ...],
        pattern_location: str,
        working_tree_clean: bool | None,
        source_repository: SourceRepositoryPort,
        artifact_index: ArtifactIndexPort,
        pattern_source: PatternSourcePort,
        proposal_support: PatternProposalSupportPort,
    ) -> None:
        self._repository = repository
        self._repository_name = repository_name
        self._configured_stacks = frozenset(configured_stacks)
        self._pattern_location = pattern_location
        self._working_tree_clean = working_tree_clean
        self._source_repository = source_repository
        self._artifact_index = artifact_index
        self._pattern_source = pattern_source
        self._proposal_support = proposal_support

    def execute(self, request: ProposePatternRequest) -> ProposePatternResult:
        source_path = _normalized_input_path(request.source_path)
        if source_path == self._pattern_location or source_path.startswith(
            f"{self._pattern_location}/"
        ):
            raise PatternProposalInputError(
                "pattern_library_as_source",
                "existing pattern-library content cannot be used as proposal source input",
            )
        self._validate_repository_state()
        if request.stack_name not in self._configured_stacks:
            configured = ", ".join(sorted(self._configured_stacks)) or "none"
            raise PatternProposalInputError(
                "unconfigured_stack",
                f"stack '{request.stack_name}' is not configured; configured stacks: {configured}",
            )

        snapshot = self._artifact_index.load_latest_completed_scan(self._repository.id)
        if snapshot is None:
            raise PatternProposalRepositoryError(
                "missing_completed_scan",
                "a completed smc analyze scan is required before proposing a pattern",
            )

        source_scan = self._source_repository.scan()
        freshness = IncrementalFingerprintPlanner().plan(
            source_scan,
            snapshot.fingerprints,
        )
        stale = tuple(
            decision
            for decision in freshness.decisions
            if decision.decision is not IncrementalDecisionKind.UNCHANGED
        )
        if stale:
            summary = ", ".join(
                f"{decision.path} ({decision.decision.value})" for decision in stale[:5]
            )
            if len(stale) > 5:
                summary += f", and {len(stale) - 5} more"
            raise PatternProposalRepositoryError(
                "stale_completed_scan",
                f"repository contents changed since the latest completed scan: {summary}",
            )

        selected = _select_documents(source_path, source_scan.documents)
        self._validate_selected_artifacts(selected, snapshot.artifacts)

        pattern_directory = (
            PurePosixPath(self._pattern_location) / request.stack_name / request.identifier
        ).as_posix()
        metadata_path = f"{pattern_directory}/pattern.yaml"
        source_files = tuple(
            ProposedSourceCopy(
                source=document.relative_path,
                destination=f"{pattern_directory}/{PurePosixPath(document.relative_path).name}",
            )
            for document in selected
        )

        prohibited_copy = tuple(
            sorted(set(_DEFAULT_PROHIBITED_COPY).union(request.prohibited_copy))
        )
        try:
            pattern = Pattern.model_validate(
                {
                    "id": request.identifier,
                    "name": request.name,
                    "status": "candidate",
                    "quality": "production",
                    "intents": request.intents,
                    "stack": {request.stack_name: request.stack_constraint},
                    "source": {
                        "repository": self._repository_name,
                        "commit": self._repository.commit_sha,
                    },
                    "allowed_copy": request.allowed_copy,
                    "prohibited_copy": prohibited_copy,
                    "constraints": request.constraints,
                    "metadata_path": metadata_path,
                    "source_paths": tuple(item.destination for item in source_files),
                }
            )
        except ValidationError as error:
            issues = tuple(
                PatternValidationIssue(
                    path=metadata_path,
                    code="invalid_pattern_proposal",
                    message=(
                        f"{'.'.join(str(part) for part in detail['loc']) or 'metadata'}: "
                        f"{detail['msg']}"
                    ),
                )
                for detail in error.errors(include_url=False)
            )
            raise PatternValidationError(issues) from error

        self._validate_collisions(request.identifier, pattern_directory, metadata_path)
        return ProposePatternResult(
            input_path=source_path,
            scan_id=snapshot.scan.id,
            pattern=pattern,
            destination=pattern_directory,
            source_files=source_files,
            metadata_yaml=self._proposal_support.render_metadata(pattern),
        )

    def _validate_repository_state(self) -> None:
        if self._repository.commit_sha is None:
            raise PatternProposalRepositoryError(
                "missing_git_head",
                "a resolvable Git HEAD is required for pattern provenance",
            )
        if self._working_tree_clean is None:
            raise PatternProposalRepositoryError(
                "unavailable_git_status",
                "Git working-tree status could not be determined",
            )
        if not self._working_tree_clean:
            raise PatternProposalRepositoryError(
                "dirty_working_tree",
                "the Git working tree must be clean before proposing a pattern",
            )

    @staticmethod
    def _validate_selected_artifacts(
        selected: tuple[SourceDocument, ...],
        artifacts: tuple[RepositoryArtifact, ...],
    ) -> None:
        artifacts_by_path: dict[str, list[RepositoryArtifact]] = {}
        for artifact in artifacts:
            artifacts_by_path.setdefault(artifact.path, []).append(artifact)

        issues: list[PatternValidationIssue] = []
        for document in selected:
            matching = artifacts_by_path.get(document.relative_path, [])
            if not matching:
                issues.append(
                    PatternValidationIssue(
                        path=document.relative_path,
                        code="missing_indexed_artifact",
                        message="selected source has no artifact in the completed scan",
                    )
                )
                continue
            for artifact in matching:
                decision = production_pattern_eligibility(artifact)
                if not decision.eligible:
                    issues.append(
                        PatternValidationIssue(
                            path=document.relative_path,
                            code="ineligible_pattern_source",
                            message=decision.reason,
                        )
                    )
                    break
        if issues:
            raise PatternValidationError(tuple(issues))

    def _validate_collisions(
        self,
        identifier: str,
        pattern_directory: str,
        metadata_path: str,
    ) -> None:
        patterns = self._pattern_source.load()
        identifier_matches = tuple(
            pattern.metadata_path for pattern in patterns if pattern.id == identifier
        )
        if identifier_matches:
            raise PatternValidationError(
                (
                    PatternValidationIssue(
                        path=identifier_matches[0],
                        code="pattern_identifier_exists",
                        message=f"pattern identifier '{identifier}' already exists",
                    ),
                )
            )
        try:
            destination_exists = self._proposal_support.destination_exists(pattern_directory)
        except ValueError as error:
            raise PatternValidationError(
                (
                    PatternValidationIssue(
                        path=metadata_path,
                        code="invalid_pattern_destination",
                        message=str(error),
                    ),
                )
            ) from error
        if destination_exists:
            raise PatternValidationError(
                (
                    PatternValidationIssue(
                        path=metadata_path,
                        code="pattern_destination_exists",
                        message=f"pattern destination already exists: {pattern_directory}",
                    ),
                )
            )


def _normalized_input_path(value: str) -> str:
    candidate = value.replace("\\", "/")
    path = PurePosixPath(candidate)
    if (
        not candidate
        or candidate.startswith("/")
        or (len(candidate) >= 2 and candidate[1] == ":")
        or any(part in {"", ".."} for part in path.parts)
    ):
        raise PatternProposalInputError(
            "invalid_source_path",
            "source path must be a normalized repository-relative file or directory",
        )
    normalized = path.as_posix()
    return "." if normalized == "." else normalized.removeprefix("./")


def _select_documents(
    source_path: str,
    documents: tuple[SourceDocument, ...],
) -> tuple[SourceDocument, ...]:
    exact = tuple(document for document in documents if document.relative_path == source_path)
    if exact:
        selected = exact
    else:
        selected = tuple(
            document
            for document in documents
            if PurePosixPath(document.relative_path).parent.as_posix() == source_path
        )
    if not selected:
        raise PatternProposalInputError(
            "source_not_available",
            f"source path is missing, empty, ignored, or not readable: {source_path}",
        )
    if any(PurePosixPath(document.relative_path).name == "pattern.yaml" for document in selected):
        raise PatternProposalInputError(
            "metadata_as_source",
            "pattern.yaml cannot be proposed as a pattern source file",
        )
    return tuple(sorted(selected, key=lambda document: document.relative_path))
