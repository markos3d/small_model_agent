from __future__ import annotations

from dataclasses import dataclass, field

import pytest
from pydantic import ValidationError

from smc.application.load_repository_context_inputs import (
    DeterministicRepositoryContextInputLoader,
    LoadRepositoryContextInputsRequest,
)
from smc.application.plan_repository_context_inputs import (
    DeterministicRepositoryContextInputPlanner,
    PlanRepositoryContextInputsRequest,
)
from smc.application.ports.repository_context_content import (
    RepositoryContextContent,
    RepositoryContextContentFailure,
    RepositoryContextContentReadResult,
)
from smc.application.run_repository_candidate_retrieval import (
    DeterministicRepositoryCandidateRetrievalCoordinator,
    RunRepositoryCandidateRetrievalRequest,
)
from smc.application.select_repository_candidates import (
    DeterministicRepositoryCandidateSelector,
    SelectRepositoryCandidatesRequest,
)
from smc.domain.artifact import RepositoryArtifact
from smc.domain.context_input import (
    LoadedRepositoryContextInputs,
    RepositoryContextInputLoadFailureCode,
    RepositoryContextInputLoadingFailure,
    RepositoryContextInputPlan,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure


@dataclass
class _Reader:
    results: dict[str, RepositoryContextContentReadResult]
    calls: list[str] = field(default_factory=list)

    def read(self, relative_path: str) -> RepositoryContextContentReadResult:
        self.calls.append(relative_path)
        return self.results[relative_path]


def _artifact(
    identity: str,
    path: str,
    artifact_type: str,
    language: str,
    *,
    role: str = "production",
    quality: str = "approved_candidate",
) -> RepositoryArtifact:
    return RepositoryArtifact.model_validate(
        {
            "id": identity,
            "path": path,
            "language": language,
            "artifact_type": artifact_type,
            "classification": {
                "role": role,
                "quality": quality,
                "confidence": 1.0,
                "reasons": [{"code": "fixture", "path": path, "detail": "fixture"}],
            },
        }
    )


def _plan(
    *,
    text: str = "Add server-side filtering to the customer table.",
    artifacts: tuple[RepositoryArtifact, ...] | None = None,
    maximum: int = 2,
) -> RepositoryContextInputPlan | RepositoryCandidateRetrievalFailure:
    if artifacts is None:
        artifacts = (
            _artifact(
                "artifact-service",
                "src/main/java/example/customer/CustomerService.java",
                "spring_service",
                "java",
            ),
            _artifact(
                "artifact-component",
                "src/app/customer/customer-table.component.ts",
                "angular_component",
                "typescript",
            ),
            _artifact(
                "artifact-mock",
                "src/app/customer/mocks/customer.mock.ts",
                "typescript_source",
                "typescript",
                role="mock",
                quality="forbidden",
            ),
        )
    retrieval = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text=text,
            known_feature_modules=("customer",),
            artifacts=artifacts,
        )
    )
    selection = DeterministicRepositoryCandidateSelector().select(
        SelectRepositoryCandidatesRequest(
            retrieval=retrieval,
            maximum_included_candidates=maximum,
        )
    )
    return DeterministicRepositoryContextInputPlanner().plan(
        PlanRepositoryContextInputsRequest(selection=selection)
    )


def _load(
    plan: RepositoryContextInputPlan | RepositoryCandidateRetrievalFailure,
    reader: _Reader,
) -> (
    LoadedRepositoryContextInputs
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
):
    return DeterministicRepositoryContextInputLoader(reader).load(
        LoadRepositoryContextInputsRequest(plan=plan)
    )


def test_loader_preserves_plan_order_metadata_content_and_exclusions() -> None:
    plan = _plan()
    assert isinstance(plan, RepositoryContextInputPlan)
    reader = _Reader(
        {
            item.provenance.path: RepositoryContextContent(
                relative_path=item.provenance.path,
                text=f"content:{item.candidate_identity.value}",
            )
            for item in plan.planned_inputs
        }
    )

    result = _load(plan, reader)

    assert isinstance(result, LoadedRepositoryContextInputs)
    assert result.source_plan is plan
    assert reader.calls == [item.provenance.path for item in plan.planned_inputs]
    assert tuple(item.planned_input for item in result.loaded_inputs) == plan.planned_inputs
    assert [item.content for item in result.loaded_inputs] == [
        "content:artifact-component",
        "content:artifact-service",
    ]
    assert result.excluded_candidates == plan.excluded_candidates
    for loaded, planned in zip(result.loaded_inputs, plan.planned_inputs, strict=True):
        assert loaded.candidate_identity == planned.candidate_identity
        assert loaded.provenance == planned.provenance
        assert loaded.lexical_rank == planned.lexical_rank
        assert loaded.inclusion_reason == planned.inclusion_reason


@pytest.mark.parametrize(
    ("text", "artifacts"),
    (
        ("Review customer component", ()),
        (
            "Explain banana orchard",
            (
                _artifact(
                    "artifact-component",
                    "src/customer/customer.component.ts",
                    "angular_component",
                    "typescript",
                ),
            ),
        ),
    ),
)
def test_empty_index_and_no_match_are_successful_empty_loaded_results(
    text: str,
    artifacts: tuple[RepositoryArtifact, ...],
) -> None:
    plan = _plan(text=text, artifacts=artifacts)
    assert isinstance(plan, RepositoryContextInputPlan)
    reader = _Reader({})

    result = _load(plan, reader)

    assert isinstance(result, LoadedRepositoryContextInputs)
    assert result.source_plan is plan
    assert result.loaded_inputs == ()
    assert result.excluded_candidates == ()
    assert reader.calls == []


def test_existing_retrieval_failure_passes_through_as_same_object() -> None:
    failure = _plan(text=" invalid", artifacts=())
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)
    reader = _Reader({})

    result = _load(failure, reader)

    assert result is failure
    assert reader.calls == []


@pytest.mark.parametrize("failure", tuple(RepositoryContextInputLoadFailureCode))
def test_closed_reader_failure_stops_at_first_input_without_partial_success(
    failure: RepositoryContextInputLoadFailureCode,
) -> None:
    plan = _plan()
    assert isinstance(plan, RepositoryContextInputPlan)
    first = plan.planned_inputs[0]
    reader = _Reader(
        {
            first.provenance.path: RepositoryContextContentFailure(
                relative_path=first.provenance.path,
                failure=failure,
            )
        }
    )

    result = _load(plan, reader)

    assert isinstance(result, RepositoryContextInputLoadingFailure)
    assert result.source_plan is plan
    assert result.failed_input == first
    assert result.failure is failure
    assert reader.calls == [first.provenance.path]


def test_inconsistent_reader_path_evidence_is_a_closed_failure() -> None:
    plan = _plan(maximum=1)
    assert isinstance(plan, RepositoryContextInputPlan)
    planned = plan.planned_inputs[0]
    reader = _Reader(
        {
            planned.provenance.path: RepositoryContextContent(
                relative_path="src/other.ts",
                text="wrong evidence",
            )
        }
    )

    result = _load(plan, reader)

    assert isinstance(result, RepositoryContextInputLoadingFailure)
    assert result.failed_input == planned
    assert result.failure is RepositoryContextInputLoadFailureCode.INCONSISTENT_PATH_EVIDENCE


def test_inconsistent_failure_path_evidence_overrides_reader_failure_code() -> None:
    plan = _plan(maximum=1)
    assert isinstance(plan, RepositoryContextInputPlan)
    planned = plan.planned_inputs[0]
    reader = _Reader(
        {
            planned.provenance.path: RepositoryContextContentFailure(
                relative_path="src/other.ts",
                failure=RepositoryContextInputLoadFailureCode.MISSING_INPUT,
            )
        }
    )

    result = _load(plan, reader)

    assert isinstance(result, RepositoryContextInputLoadingFailure)
    assert result.failed_input == planned
    assert result.failure is RepositoryContextInputLoadFailureCode.INCONSISTENT_PATH_EVIDENCE


def test_loaded_contract_rejects_changed_metadata_order_exclusions_and_extra_fields() -> None:
    plan = _plan()
    assert isinstance(plan, RepositoryContextInputPlan)
    reader = _Reader(
        {
            item.provenance.path: RepositoryContextContent(
                relative_path=item.provenance.path,
                text=item.candidate_identity.value,
            )
            for item in plan.planned_inputs
        }
    )
    valid = _load(plan, reader)
    assert isinstance(valid, LoadedRepositoryContextInputs)
    data = valid.model_dump()
    first, second = data["loaded_inputs"]

    with pytest.raises(ValidationError, match="preserve its planned metadata"):
        type(valid.loaded_inputs[0]).model_validate(
            {**first, "lexical_rank": first["lexical_rank"] + 1}
        )
    with pytest.raises(ValidationError, match="planned input order and identity"):
        LoadedRepositoryContextInputs.model_validate({**data, "loaded_inputs": (second, first)})
    with pytest.raises(ValidationError, match="every hard-filter exclusion unchanged"):
        LoadedRepositoryContextInputs.model_validate({**data, "excluded_candidates": ()})
    with pytest.raises(ValidationError):
        LoadedRepositoryContextInputs.model_validate({**data, "estimated_tokens": 10})
