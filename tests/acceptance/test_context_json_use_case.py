from __future__ import annotations

import json
from pathlib import Path

from smc.adapters.filesystem.repository_context_content import (
    FilesystemRepositoryContextContentReader,
)
from smc.adapters.patterns.yaml_source import YamlPatternSource
from smc.adapters.repository_context_token_estimator import (
    Utf8BytesRepositoryContextTokenEstimator,
)
from smc.application.ports.context_json_token_estimator import (
    ContextJsonTokenEstimate,
    ContextJsonTokenEstimateRequest,
)
from smc.application.run_context_json_use_case import (
    DeterministicContextJsonUseCase,
    RunContextJsonUseCaseRequest,
)
from smc.domain.artifact import RepositoryArtifact
from smc.domain.context_json_accounting import (
    ContextJsonBudgetOutcomeCode,
    ContextJsonTokenAccounting,
    ContextJsonTokenEstimatorIdentity,
)
from smc.domain.context_patterns import ProjectStackVersion
from smc.domain.knowledge import KnowledgeItem

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures"
EXPECTED_ROOT = FIXTURE_ROOT / "expected"
REPOSITORY = FIXTURE_ROOT / "angular_spring_repository"
PATTERN_REPOSITORY = FIXTURE_ROOT / "pattern_repository"
TEST_JSON_ESTIMATOR_V1 = ContextJsonTokenEstimatorIdentity(
    name="acceptance_context_json_estimator",
    version=1,
)


class AcceptanceContextJsonTokenEstimator:
    @property
    def identity(self) -> ContextJsonTokenEstimatorIdentity:
        return TEST_JSON_ESTIMATOR_V1

    def estimate(
        self,
        request: ContextJsonTokenEstimateRequest,
    ) -> ContextJsonTokenEstimate:
        return ContextJsonTokenEstimate(
            estimator_identity=TEST_JSON_ESTIMATOR_V1,
            source_rendered_context=request.source_rendered_context,
            estimated_tokens=200,
        )


def test_context_json_use_case_composes_raw_context_inputs_through_budgeted_json() -> None:
    candidate_fixture = json.loads(
        (EXPECTED_ROOT / "phase3-lexical-candidate-generation-v1.json").read_text(encoding="utf-8")
    )
    mandatory_fixture = json.loads(
        (EXPECTED_ROOT / "phase4-context-mandatory-rules-section-planning-v1.json").read_text(
            encoding="utf-8"
        )
    )
    artifacts = tuple(
        RepositoryArtifact.model_validate(item) for item in candidate_fixture["artifacts"]
    )
    knowledge = tuple(
        KnowledgeItem.model_validate(item) for item in mandatory_fixture["knowledge_inventory"]
    )

    result = DeterministicContextJsonUseCase(
        FilesystemRepositoryContextContentReader(REPOSITORY),
        Utf8BytesRepositoryContextTokenEstimator(),
        AcceptanceContextJsonTokenEstimator(),
    ).run(
        RunContextJsonUseCaseRequest(
            task_text=candidate_fixture["task"],
            artifacts=tuple(reversed(artifacts)),
            known_feature_modules=tuple(reversed(candidate_fixture["known_feature_modules"])),
            maximum_included_candidates=5,
            maximum_tokens=300,
            model_output_reserve_tokens=51,
            knowledge_inventory=knowledge,
            pattern_inventory=YamlPatternSource(
                PATTERN_REPOSITORY,
                PATTERN_REPOSITORY / "patterns",
            ).load(),
            task_intents=("add_filtering",),
            project_stack_versions=(ProjectStackVersion(stack="angular", version="21"),),
        )
    )

    assert isinstance(result, ContextJsonTokenAccounting)
    assert result.budget_outcome is ContextJsonBudgetOutcomeCode.WITHIN_BUDGET
    assert result.maximum_context_tokens == 249
    assert result.estimated_tokens == 200
    assert result.remaining_tokens == 49
    assert result.estimator_identity is TEST_JSON_ESTIMATOR_V1

    rendered = result.source_rendered_context
    projection = json.loads(rendered.text)
    assert tuple(projection) == (
        "task",
        "mandatory_rules",
        "architecture_constraints",
        "approved_patterns",
        "repository_evidence",
        "warnings",
        "output_contract",
    )
    assert projection["task"]["text"] == candidate_fixture["task"]
    assert projection["repository_evidence"][0]["candidate_identity"]["value"] == (
        "artifact-component"
    )
    assert projection["repository_evidence"][0]["content"] == (
        REPOSITORY / "src/app/customer/customer-table.component.ts"
    ).read_text(encoding="utf-8")
    repository_section = rendered.source_context_sections.sections[4]
    source_handoff = (
        repository_section.source_excerpt_plan.source_representation_plan.source_handoff
    )
    assert source_handoff.source_section_budget_allocation.maximum_tokens == 300
