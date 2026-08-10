"""Exact independent JSON projection of canonical aggregated context sections."""

from __future__ import annotations

import json
from typing import cast

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.context_architecture import SerializedArchitectureConstraintsSection
from smc.domain.context_mandatory_rules import SerializedMandatoryRulesSection
from smc.domain.context_patterns import SerializedApprovedPatternsSection
from smc.domain.context_sections import AggregatedContextSections
from smc.domain.context_task import SerializedContextTaskSection
from smc.domain.output_contract import SerializedOutputContractSection
from smc.domain.repository_evidence import (
    SerializedRepositoryEvidenceSection,
    SerializedRepositoryWarningsSection,
)


class ContextJsonRendererIdentity(BaseModel):
    """Stable name and version of one context JSON rendering contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXT_JSON_RENDERER_V1 = ContextJsonRendererIdentity(
    name="canonical_context_json",
    version=1,
)


class RenderedContextJson(BaseModel):
    """Exact immutable JSON text retaining its complete aggregate source."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_context_sections: InstanceOf[AggregatedContextSections]
    renderer_identity: ContextJsonRendererIdentity
    media_type: str = Field(strict=True)
    text: str = Field(strict=True)

    @model_validator(mode="after")
    def validate_rendering(self) -> RenderedContextJson:
        if self.renderer_identity != CANONICAL_CONTEXT_JSON_RENDERER_V1:
            raise ValueError("context JSON requires the supported renderer identity")
        if self.media_type != "application/json":
            raise ValueError("context JSON requires the application/json media type")
        if self.text != canonical_context_json_text(self.source_context_sections):
            raise ValueError("context JSON text must be the exact version 1 source projection")
        return self


def canonical_context_json_text(source: AggregatedContextSections) -> str:
    """Render the exact canonical version 1 Unicode JSON text projection."""

    projection = _canonical_context_json_projection(source)
    return (
        json.dumps(
            projection,
            ensure_ascii=True,
            allow_nan=False,
            sort_keys=False,
            separators=(",", ":"),
        )
        + "\n"
    )


def _canonical_context_json_projection(source: AggregatedContextSections) -> dict[str, object]:
    """Build the exact ordered version 1 JSON value projection."""

    (
        task,
        mandatory_rules,
        architecture,
        patterns,
        repository_evidence,
        warnings,
        output_contract,
    ) = _sections(source)

    classification = task.classification
    return {
        "task": {
            "text": task.task_text,
            "classification": {
                "stack": classification.stack.value,
                "intent": classification.intent.value,
                "artifact_target": classification.artifact_target.value,
                "feature_module": classification.feature_module,
                "risk": classification.risk.value,
            },
        },
        "mandatory_rules": [
            {
                "section_order": item.section_order,
                "id": item.id,
                "kind": item.kind.value,
                "priority": item.priority.value,
                "status": item.status.value,
                "origin": item.origin.value,
                "source": item.source,
                "content": item.content,
            }
            for item in mandatory_rules.items
        ],
        "architecture_constraints": [
            {
                "section_order": item.section_order,
                "id": item.id,
                "kind": item.kind.value,
                "priority": item.priority.value,
                "status": item.status.value,
                "origin": item.origin.value,
                "source": item.source,
                "content": item.content,
            }
            for item in architecture.items
        ],
        "approved_patterns": [
            {
                "section_order": item.section_order,
                "id": item.id,
                "name": item.name,
                "status": item.status.value,
                "quality": item.quality.value,
                "intents": list(item.intents),
                "stack": dict(item.stack),
                "provenance": {
                    "repository": item.source.repository,
                    "commit": item.source.commit,
                },
                "allowed_copy": list(item.allowed_copy),
                "prohibited_copy": list(item.prohibited_copy),
                "constraints": list(item.constraints),
                "metadata_path": item.metadata_path,
                "source_paths": list(item.source_paths),
            }
            for item in patterns.items
        ],
        "repository_evidence": [
            {
                "section_order": item.section_order,
                "candidate_identity": {
                    "source": item.candidate_identity.source.value,
                    "value": item.candidate_identity.value,
                },
                "path": item.path,
                "inclusion_reason": item.inclusion_reason.value,
                "line_range": {
                    "start_line": item.line_range.start_line,
                    "end_line": item.line_range.end_line,
                },
                "content": item.content,
            }
            for item in repository_evidence.items
        ],
        "warnings": [
            {
                "section_order": item.section_order,
                "candidate_identity": {
                    "source": item.candidate_identity.source.value,
                    "value": item.candidate_identity.value,
                },
                "path": item.path,
                "exclusion_reasons": [
                    {
                        "code": reason.code.value,
                        "values": list(reason.values),
                        "detail": reason.detail,
                    }
                    for reason in item.exclusion_reasons
                ],
            }
            for item in warnings.items
        ],
        "output_contract": {
            "required_response_elements": [
                item.identity.value for item in output_contract.required_response_elements
            ],
            "prohibitions": [item.identity.value for item in output_contract.prohibitions],
        },
    }


def _sections(
    source: AggregatedContextSections,
) -> tuple[
    SerializedContextTaskSection,
    SerializedMandatoryRulesSection,
    SerializedArchitectureConstraintsSection,
    SerializedApprovedPatternsSection,
    SerializedRepositoryEvidenceSection,
    SerializedRepositoryWarningsSection,
    SerializedOutputContractSection,
]:
    return cast(
        tuple[
            SerializedContextTaskSection,
            SerializedMandatoryRulesSection,
            SerializedArchitectureConstraintsSection,
            SerializedApprovedPatternsSection,
            SerializedRepositoryEvidenceSection,
            SerializedRepositoryWarningsSection,
            SerializedOutputContractSection,
        ],
        source.sections,
    )
