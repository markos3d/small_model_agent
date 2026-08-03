"""Exact Unicode Markdown projection of canonical aggregated context sections."""

from __future__ import annotations

import re
from typing import cast

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.context_architecture import SerializedArchitectureConstraintsSection
from smc.domain.context_mandatory_rules import SerializedMandatoryRulesSection
from smc.domain.context_patterns import SerializedApprovedPatternsSection
from smc.domain.context_sections import AggregatedContextSections
from smc.domain.context_task import SerializedContextTaskSection
from smc.domain.output_contract import (
    OutputProhibitionIdentity,
    RequiredResponseElementIdentity,
    SerializedOutputContractSection,
)
from smc.domain.repository_evidence import (
    SerializedRepositoryEvidenceSection,
    SerializedRepositoryWarningsSection,
)


class ContextMarkdownRendererIdentity(BaseModel):
    """Stable name and version of one context Markdown rendering contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXT_MARKDOWN_RENDERER_V1 = ContextMarkdownRendererIdentity(
    name="canonical_context_markdown",
    version=1,
)


class RenderedContextMarkdown(BaseModel):
    """Exact immutable Markdown text retaining its complete aggregate source."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_context_sections: InstanceOf[AggregatedContextSections]
    renderer_identity: ContextMarkdownRendererIdentity
    media_type: str = Field(strict=True)
    text: str = Field(strict=True)

    @model_validator(mode="after")
    def validate_rendering(self) -> RenderedContextMarkdown:
        if self.renderer_identity != CANONICAL_CONTEXT_MARKDOWN_RENDERER_V1:
            raise ValueError("context Markdown requires the supported renderer identity")
        if self.media_type != "text/markdown":
            raise ValueError("context Markdown requires the text/markdown media type")
        if self.text != canonical_context_markdown_text(self.source_context_sections):
            raise ValueError("context Markdown text must be the exact version 1 source projection")
        return self


def canonical_context_markdown_text(source: AggregatedContextSections) -> str:
    """Render the exact canonical version 1 Unicode Markdown projection."""

    (
        task,
        mandatory_rules,
        architecture,
        patterns,
        repository_evidence,
        warnings,
        output_contract,
    ) = _sections(source)

    fragments = [
        "# Task",
        _literal_block(task.task_text),
        "# Task Classification",
        _classification(task),
        "# Mandatory Rules",
        *_knowledge_items(mandatory_rules, "Rule"),
        "# Architecture Constraints",
        *_knowledge_items(architecture, "Constraint"),
        "# Approved Patterns",
        *_pattern_items(patterns),
        "# Relevant Repository Evidence",
        *_repository_evidence_items(repository_evidence),
        "# Excluded or Dangerous Examples",
        *_warning_items(warnings),
        "# Output Contract",
        *_output_contract(output_contract),
    ]
    return "\n\n".join(fragments) + "\n"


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


def _inline(value: str | int) -> str:
    return f"`{value}`"


def _literal_block(value: str) -> str:
    normalized = value.replace("\r\n", "\n").replace("\r", "\n")
    longest_run = max((len(run) for run in re.findall(r"`+", normalized)), default=0)
    fence = "`" * max(3, longest_run + 1)
    ending = "" if normalized.endswith("\n") else "\n"
    return f"{fence}text\n{normalized}{ending}{fence}"


def _labeled_literal(label: str, value: str) -> str:
    return f"{label}:\n\n{_literal_block(value)}"


def _classification(section: SerializedContextTaskSection) -> str:
    classification = section.classification
    feature_module = classification.feature_module or "none"
    return "\n".join(
        (
            f"- Stack: {_inline(classification.stack.value)}",
            f"- Intent: {_inline(classification.intent.value)}",
            f"- Artifact target: {_inline(classification.artifact_target.value)}",
            f"- Feature module: {_inline(feature_module)}",
            f"- Risk: {_inline(classification.risk.value)}",
        )
    )


def _knowledge_items(
    section: SerializedMandatoryRulesSection | SerializedArchitectureConstraintsSection,
    heading_label: str,
) -> list[str]:
    if not section.items:
        return ["_None._"]
    fragments: list[str] = []
    for item in section.items:
        fragments.extend(
            (
                f"## {heading_label} {item.section_order}",
                "\n".join(
                    (
                        f"- ID: {_inline(item.id)}",
                        f"- Kind: {_inline(item.kind.value)}",
                        f"- Priority: {_inline(item.priority.value)}",
                        f"- Status: {_inline(item.status.value)}",
                        f"- Origin: {_inline(item.origin.value)}",
                    )
                ),
                _labeled_literal("Source", item.source),
                _labeled_literal("Content", item.content),
            )
        )
    return fragments


def _pattern_items(section: SerializedApprovedPatternsSection) -> list[str]:
    if not section.items:
        return ["_None._"]
    fragments: list[str] = []
    for item in section.items:
        fragments.extend(
            (
                f"## Pattern {item.section_order}",
                "\n".join(
                    (
                        f"- ID: {_inline(item.id)}",
                        f"- Status: {_inline(item.status.value)}",
                        f"- Quality: {_inline(item.quality.value)}",
                    )
                ),
                _labeled_literal("Name", item.name),
                "### Intents",
                "\n".join(f"- {_inline(intent)}" for intent in item.intents),
                "### Stack",
                "\n".join(
                    f"- {_inline(name)}: {_inline(constraint)}"
                    for name, constraint in item.stack.items()
                ),
                _labeled_literal("Provenance repository", item.source.repository),
                _labeled_literal("Provenance commit", item.source.commit),
                "### Allowed Copy",
                "\n".join(f"- {_inline(value)}" for value in item.allowed_copy),
                "### Prohibited Copy",
                "\n".join(f"- {_inline(value)}" for value in item.prohibited_copy),
                "### Constraints",
                "\n".join(f"- {_inline(value)}" for value in item.constraints),
                _labeled_literal("Metadata path", item.metadata_path),
                "### Source Paths",
            )
        )
        if item.source_paths:
            fragments.extend(
                _labeled_literal(f"Source path {position}", path)
                for position, path in enumerate(item.source_paths, start=1)
            )
        else:
            fragments.append("_None._")
    return fragments


def _repository_evidence_items(section: SerializedRepositoryEvidenceSection) -> list[str]:
    if not section.items:
        return ["_None._"]
    fragments: list[str] = []
    for item in section.items:
        line_range = item.line_range
        lines = (
            "none"
            if line_range.start_line is None and line_range.end_line is None
            else f"{line_range.start_line}-{line_range.end_line}"
        )
        fragments.extend(
            (
                f"## Repository Evidence {item.section_order}",
                f"Candidate source: {_inline(item.candidate_identity.source.value)}",
                _labeled_literal("Candidate value", item.candidate_identity.value),
                _labeled_literal("Path", item.path),
                f"Inclusion reason: {_inline(item.inclusion_reason.value)}",
                f"Lines: {_inline(lines)}",
                _labeled_literal("Content", item.content),
            )
        )
    return fragments


def _warning_items(section: SerializedRepositoryWarningsSection) -> list[str]:
    if not section.items:
        return ["_None._"]
    fragments: list[str] = []
    for item in section.items:
        fragments.extend(
            (
                f"## Warning {item.section_order}",
                f"Candidate source: {_inline(item.candidate_identity.source.value)}",
                _labeled_literal("Candidate value", item.candidate_identity.value),
                _labeled_literal("Path", item.path),
            )
        )
        for reason_position, reason in enumerate(item.exclusion_reasons, start=1):
            fragments.extend(
                (
                    f"### Reason {reason_position}",
                    f"Code: {_inline(reason.code.value)}",
                    "### Values",
                )
            )
            fragments.extend(
                _labeled_literal(f"Value {value_position}", value)
                for value_position, value in enumerate(reason.values, start=1)
            )
            fragments.append(_labeled_literal("Detail", reason.detail))
    return fragments


_REQUIRED_RESPONSE_PROSE = {
    RequiredResponseElementIdentity.CONCISE_TASK_INTERPRETATION: "Concise task interpretation.",
    RequiredResponseElementIdentity.FILES_THAT_SHOULD_CHANGE: "Files that should change.",
    RequiredResponseElementIdentity.IMPLEMENTATION_PLAN: "Implementation plan.",
    RequiredResponseElementIdentity.RISKS_AND_UNKNOWNS: "Risks and unknowns.",
}

_PROHIBITION_PROSE = {
    OutputProhibitionIdentity.WRITE_CODE: "Do not write code.",
    OutputProhibitionIdentity.CALL_TOOLS_NOT_LISTED_BY_RUNTIME: (
        "Do not call tools not listed by the runtime."
    ),
}


def _output_contract(section: SerializedOutputContractSection) -> list[str]:
    requirements = "\n".join(
        f"{item.section_order}. {_REQUIRED_RESPONSE_PROSE[item.identity]}"
        for item in section.required_response_elements
    )
    prohibitions = "\n".join(
        f"- {_PROHIBITION_PROSE[item.identity]}" for item in section.prohibitions
    )
    return ["## Return", requirements, "## Prohibitions", prohibitions]
