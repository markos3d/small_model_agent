from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from smc.application.explain_repository_candidate_failure import (
    DeterministicRepositoryCandidateRetrievalFailureExplainer,
    ExplainRepositoryCandidateRetrievalFailureRequest,
)
from smc.application.render_context_json import (
    DeterministicContextJsonRenderer,
    RenderContextJsonRequest,
)
from smc.domain.context import SerializedContext
from smc.domain.context_architecture import (
    ArchitectureConstraintsSectionPlan,
    SerializedArchitectureConstraintItem,
    SerializedArchitectureConstraintsSection,
)
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_input import (
    LoadedRepositoryContextInput,
    LoadedRepositoryContextInputs,
    RepositoryContextInput,
    RepositoryContextInputLoadFailureCode,
    RepositoryContextInputLoadingFailure,
    RepositoryContextInputPlan,
    RepositoryContextTokenEstimationFailure,
    RepositoryContextTokenEstimationFailureCode,
    RepositoryContextTokenEstimatorIdentity,
)
from smc.domain.context_json import (
    CANONICAL_CONTEXT_JSON_RENDERER_V1,
    ContextJsonRendererIdentity,
    RenderedContextJson,
)
from smc.domain.context_mandatory_rules import (
    MandatoryRulesSectionPlan,
    SerializedMandatoryRuleItem,
    SerializedMandatoryRulesSection,
)
from smc.domain.context_markdown_budget_response import ContextMarkdownBudgetExceededFailure
from smc.domain.context_patterns import (
    ApprovedPatternsSectionPlan,
    SerializedApprovedPatternItem,
    SerializedApprovedPatternsSection,
)
from smc.domain.context_sections import (
    CANONICAL_CONTEXT_SECTIONS_AGGREGATION_V1,
    AggregatedContextSections,
)
from smc.domain.context_task import ContextTaskSectionPlan, SerializedContextTaskSection
from smc.domain.knowledge import (
    KnowledgeKind,
    KnowledgeOrigin,
    KnowledgePriority,
    KnowledgeStatus,
)
from smc.domain.output_contract import (
    OutputContractSectionPlan,
    OutputProhibitionIdentity,
    RequiredResponseElementIdentity,
    SerializedOutputContractSection,
    SerializedOutputProhibitionDirective,
    SerializedRequiredResponseElementDirective,
)
from smc.domain.pattern import PatternProvenance, PatternQuality, PatternStatus
from smc.domain.repository_evidence import (
    RepositoryEvidenceLineRange,
    RepositoryWarningsSectionPlan,
    SerializedRepositoryEvidenceItem,
    SerializedRepositoryEvidenceSection,
    SerializedRepositoryWarningItem,
    SerializedRepositoryWarningsSection,
)
from smc.domain.retrieval_candidate import RetrievalCandidateIdentity, RetrievalCandidateSource
from smc.domain.retrieval_explanation import (
    RepositoryCandidateRetrievalFailure,
    RetrievalExplanationReasonCode,
    RetrievalFailureReasonCode,
)
from smc.domain.retrieval_filter import CandidateFilterReason, CandidateFilterReasonCode
from smc.domain.task_classification import (
    TaskArtifactTarget,
    TaskClassification,
    TaskIntent,
    TaskRisk,
    TaskStack,
)


def _aggregate(*, include_items: bool = True) -> AggregatedContextSections:
    candidate_identity = RetrievalCandidateIdentity(
        source=RetrievalCandidateSource.REPOSITORY_ARTIFACT,
        value='src/"café"\\file.ts',
    )

    evidence_items: tuple[SerializedRepositoryEvidenceItem, ...] = ()
    warning_items: tuple[SerializedRepositoryWarningItem, ...] = ()
    if include_items:
        evidence_items = (
            SerializedRepositoryEvidenceItem.model_construct(
                section_order=1,
                candidate_identity=candidate_identity,
                path="src/customer.ts",
                inclusion_reason=RetrievalExplanationReasonCode.LEXICAL_RANK_PRESERVED,
                line_range=RepositoryEvidenceLineRange.model_construct(
                    start_line=None,
                    end_line=None,
                ),
                content="",
            ),
        )
        warning_items = (
            SerializedRepositoryWarningItem.model_construct(
                section_order=1,
                candidate_identity=candidate_identity,
                path="src/demo.ts",
                exclusion_reasons=(
                    CandidateFilterReason(
                        code=CandidateFilterReasonCode.QUALITY_NOT_ALLOWED,
                        values=("demo", "mock"),
                        detail="Keep\r\nline endings / intact.",
                    ),
                ),
            ),
        )

    evidence = SerializedRepositoryEvidenceSection.model_construct(
        section=ContextSectionIdentity.REPOSITORY_EVIDENCE,
        items=evidence_items,
    )
    warnings_plan = RepositoryWarningsSectionPlan.model_construct(
        source_repository_evidence_section=evidence
    )
    warnings = SerializedRepositoryWarningsSection.model_construct(
        source_warnings_plan=warnings_plan,
        section=ContextSectionIdentity.WARNINGS,
        items=warning_items,
    )

    required = tuple(
        SerializedRequiredResponseElementDirective.model_construct(
            identity=identity,
            section_order=position,
        )
        for position, identity in enumerate(RequiredResponseElementIdentity, start=1)
    )
    prohibitions = tuple(
        SerializedOutputProhibitionDirective.model_construct(
            identity=identity,
            section_order=position,
        )
        for position, identity in enumerate(OutputProhibitionIdentity, start=1)
    )
    output_plan = OutputContractSectionPlan.model_construct(
        source_repository_warnings_section=warnings
    )
    output_contract = SerializedOutputContractSection.model_construct(
        source_output_contract_plan=output_plan,
        section=ContextSectionIdentity.OUTPUT_CONTRACT,
        required_response_elements=required,
        prohibitions=prohibitions,
    )

    context = SerializedContext.model_construct(output_contract_section=output_contract)
    task_plan = ContextTaskSectionPlan.model_construct(source_context=context)
    task = SerializedContextTaskSection.model_construct(
        source_task_section_plan=task_plan,
        section=ContextSectionIdentity.TASK,
        task_text='Ship "café"\\path\n\ud800',
        classification=TaskClassification.model_construct(
            stack=TaskStack.ANGULAR,
            intent=TaskIntent.MODIFY,
            artifact_target=TaskArtifactTarget.COMPONENT,
            feature_module=None,
            risk=TaskRisk.MEDIUM,
        ),
    )

    mandatory_items: tuple[SerializedMandatoryRuleItem, ...] = ()
    architecture_items: tuple[SerializedArchitectureConstraintItem, ...] = ()
    pattern_items: tuple[SerializedApprovedPatternItem, ...] = ()
    if include_items:
        mandatory_items = (
            SerializedMandatoryRuleItem.model_construct(
                section_order=1,
                id="SEC-1",
                kind=KnowledgeKind.RULE,
                priority=KnowledgePriority.MANDATORY,
                status=KnowledgeStatus.ACTIVE,
                origin=KnowledgeOrigin.COMPANY,
                source="knowledge/rules.md",
                content="Never trim.\r",
            ),
        )
        architecture_items = (
            SerializedArchitectureConstraintItem.model_construct(
                section_order=1,
                id="ADR-7",
                kind=KnowledgeKind.ARCHITECTURE_DECISION,
                priority=KnowledgePriority.RECOMMENDED,
                status=KnowledgeStatus.ACTIVE,
                origin=KnowledgeOrigin.PROJECT,
                source="docs/adr/ADR-7.md",
                content="Use a facade.",
            ),
        )
        pattern_items = (
            SerializedApprovedPatternItem.model_construct(
                section_order=1,
                id="table-filter",
                name="Table filter",
                status=PatternStatus.APPROVED,
                quality=PatternQuality.PRODUCTION,
                intents=("add_filtering", "create_table"),
                stack={"angular": ">=17,<22", "typescript": ">=5"},
                source=PatternProvenance(repository="patterns", commit="abc123"),
                allowed_copy=("structure",),
                prohibited_copy=("identifiers", "mock_data"),
                constraints=("use_facade",),
                metadata_path="patterns/angular/table-filter/pattern.yaml",
                source_paths=(),
            ),
        )

    mandatory_plan = MandatoryRulesSectionPlan.model_construct(source_task_section=task)
    mandatory = SerializedMandatoryRulesSection.model_construct(
        source_mandatory_rules_plan=mandatory_plan,
        section=ContextSectionIdentity.MANDATORY_RULES,
        items=mandatory_items,
    )
    architecture_plan = ArchitectureConstraintsSectionPlan.model_construct(
        source_mandatory_rules_section=mandatory
    )
    architecture = SerializedArchitectureConstraintsSection.model_construct(
        source_architecture_constraints_plan=architecture_plan,
        section=ContextSectionIdentity.ARCHITECTURE,
        items=architecture_items,
    )
    patterns_plan = ApprovedPatternsSectionPlan.model_construct(
        source_architecture_constraints_section=architecture
    )
    patterns = SerializedApprovedPatternsSection.model_construct(
        source_approved_patterns_plan=patterns_plan,
        section=ContextSectionIdentity.PATTERNS,
        items=pattern_items,
    )

    return AggregatedContextSections.model_construct(
        source_approved_patterns_section=patterns,
        aggregation_identity=CANONICAL_CONTEXT_SECTIONS_AGGREGATION_V1,
        sections=(
            task,
            mandatory,
            architecture,
            patterns,
            evidence,
            warnings,
            output_contract,
        ),
    )


def _render(source: AggregatedContextSections) -> RenderedContextJson:
    result = DeterministicContextJsonRenderer().render(
        RenderContextJsonRequest(context_sections_result=source)
    )
    assert isinstance(result, RenderedContextJson)
    return result


def test_renderer_produces_exact_compact_projection_and_preserves_source_identity() -> None:
    source = _aggregate()

    result = _render(source)

    assert result.source_context_sections is source
    assert result.renderer_identity is CANONICAL_CONTEXT_JSON_RENDERER_V1
    assert result.media_type == "application/json"
    assert result.text == (
        '{"task":{"text":"Ship \\"caf\\u00e9\\"\\\\path\\n\\ud800",'
        '"classification":{"stack":"angular","intent":"modify",'
        '"artifact_target":"component","feature_module":null,"risk":"medium"}},'
        '"mandatory_rules":[{"section_order":1,"id":"SEC-1","kind":"rule",'
        '"priority":"mandatory","status":"active","origin":"company",'
        '"source":"knowledge/rules.md","content":"Never trim.\\r"}],'
        '"architecture_constraints":[{"section_order":1,"id":"ADR-7",'
        '"kind":"architecture_decision","priority":"recommended","status":"active",'
        '"origin":"project","source":"docs/adr/ADR-7.md","content":"Use a facade."}],'
        '"approved_patterns":[{"section_order":1,"id":"table-filter",'
        '"name":"Table filter","status":"approved","quality":"production",'
        '"intents":["add_filtering","create_table"],'
        '"stack":{"angular":">=17,<22","typescript":">=5"},'
        '"provenance":{"repository":"patterns","commit":"abc123"},'
        '"allowed_copy":["structure"],"prohibited_copy":["identifiers","mock_data"],'
        '"constraints":["use_facade"],'
        '"metadata_path":"patterns/angular/table-filter/pattern.yaml","source_paths":[]}],'
        '"repository_evidence":[{"section_order":1,'
        '"candidate_identity":{"source":"repository_artifact",'
        '"value":"src/\\"caf\\u00e9\\"\\\\file.ts"},"path":"src/customer.ts",'
        '"inclusion_reason":"lexical_rank_preserved",'
        '"line_range":{"start_line":null,"end_line":null},"content":""}],'
        '"warnings":[{"section_order":1,'
        '"candidate_identity":{"source":"repository_artifact",'
        '"value":"src/\\"caf\\u00e9\\"\\\\file.ts"},"path":"src/demo.ts",'
        '"exclusion_reasons":[{"code":"quality_not_allowed",'
        '"values":["demo","mock"],"detail":"Keep\\r\\nline endings / intact."}]}],'
        '"output_contract":{"required_response_elements":'
        '["concise_task_interpretation","files_that_should_change","implementation_plan",'
        '"risks_and_unknowns"],"prohibitions":'
        '["write_code","call_tools_not_listed_by_runtime"]}}\n'
    )
    assert result.text.count("\n") == 1
    assert result.text.endswith("\n") and not result.text.endswith("\n\n")


def test_renderer_keeps_empty_collections_and_optional_nulls() -> None:
    result = _render(_aggregate(include_items=False))

    assert '"feature_module":null' in result.text
    assert '"mandatory_rules":[]' in result.text
    assert '"architecture_constraints":[]' in result.text
    assert '"approved_patterns":[]' in result.text
    assert '"repository_evidence":[]' in result.text
    assert '"warnings":[]' in result.text


def test_markdown_budget_failure_is_not_a_json_fallback_request() -> None:
    markdown_failure = ContextMarkdownBudgetExceededFailure.model_construct()

    with pytest.raises(ValidationError):
        RenderContextJsonRequest(context_sections_result=markdown_failure)


def test_request_result_identity_and_validation_order_are_closed_and_immutable() -> None:
    source = _aggregate()
    result = _render(source)
    values: dict[str, Any] = {
        "source_context_sections": source,
        "renderer_identity": result.renderer_identity,
        "media_type": result.media_type,
        "text": result.text,
    }

    with pytest.raises(ValidationError) as source_error:
        RenderedContextJson.model_validate(
            {
                **values,
                "source_context_sections": source.source_approved_patterns_section,
                "renderer_identity": {"name": "canonical_context_json", "version": 2},
                "media_type": "text/json",
                "text": "{}\n",
            }
        )
    assert source_error.value.errors()[0]["loc"] == ("source_context_sections",)

    with pytest.raises(ValidationError, match="supported renderer identity"):
        RenderedContextJson.model_validate(
            {
                **values,
                "renderer_identity": {"name": "canonical_context_json", "version": 2},
                "media_type": "text/json",
                "text": "{}\n",
            }
        )
    with pytest.raises(ValidationError, match="application/json media type"):
        RenderedContextJson.model_validate({**values, "media_type": "text/json", "text": "{}\n"})
    with pytest.raises(ValidationError, match="exact version 1 source projection"):
        RenderedContextJson.model_validate({**values, "text": "{}\n"})
    with pytest.raises(ValidationError):
        ContextJsonRendererIdentity.model_validate({"name": "Canonical JSON", "version": 1})
    with pytest.raises(ValidationError):
        RenderedContextJson.model_validate({**values, "unknown": "rejected"})
    with pytest.raises(ValidationError):
        RenderContextJsonRequest.model_validate(
            {"context_sections_result": source, "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        result.text = "changed"
    request = RenderContextJsonRequest(context_sections_result=source)
    with pytest.raises(ValidationError):
        request.context_sections_result = source
    with pytest.raises(ValidationError):
        result.renderer_identity.version = 2


def _upstream_failures() -> tuple[
    RepositoryCandidateRetrievalFailure,
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
]:
    retrieval = DeterministicRepositoryCandidateRetrievalFailureExplainer().explain(
        ExplainRepositoryCandidateRetrievalFailureRequest(
            reason=RetrievalFailureReasonCode.TASK_TEXT_INVALID
        )
    )
    planned_input = RepositoryContextInput.model_construct()
    plan = RepositoryContextInputPlan.model_construct(planned_inputs=(planned_input,))
    loading = RepositoryContextInputLoadingFailure.model_construct(
        source_plan=plan,
        failed_input=planned_input,
        failure=RepositoryContextInputLoadFailureCode.MISSING_INPUT,
    )
    loaded_input = LoadedRepositoryContextInput.model_construct()
    loaded_inputs = LoadedRepositoryContextInputs.model_construct(loaded_inputs=(loaded_input,))
    estimation = RepositoryContextTokenEstimationFailure.model_construct(
        source_loaded_inputs=loaded_inputs,
        estimator_identity=RepositoryContextTokenEstimatorIdentity(
            name="test_estimator",
            version=1,
        ),
        failed_input=loaded_input,
        input_order=1,
        failure=RepositoryContextTokenEstimationFailureCode.MISSING_ESTIMATE,
    )
    return retrieval, loading, estimation


@pytest.mark.parametrize("failure", _upstream_failures())
def test_renderer_passes_each_upstream_failure_through_by_identity(failure: object) -> None:
    result = DeterministicContextJsonRenderer().render(
        RenderContextJsonRequest(context_sections_result=failure)  # type: ignore[arg-type]
    )

    assert result is failure
