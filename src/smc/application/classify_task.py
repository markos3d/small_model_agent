"""Deterministic rule-first task classification with no model dependency."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from smc.domain.task_classification import (
    TaskArtifactTarget,
    TaskClassification,
    TaskClassificationDimension,
    TaskClassificationReason,
    TaskClassificationReasonCode,
    TaskIntent,
    TaskRisk,
    TaskStack,
    task_classification_reason_sort_key,
)


@dataclass(frozen=True)
class ClassifyTaskRequest:
    text: str
    known_feature_modules: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.text.strip() or self.text.strip() != self.text:
            raise ValueError("task text must be non-empty and have no surrounding whitespace")
        normalized_modules = tuple(
            sorted(module.casefold() for module in self.known_feature_modules)
        )
        if any(not module or module.strip() != module for module in normalized_modules):
            raise ValueError(
                "known feature modules must be non-empty and have no surrounding whitespace"
            )
        if any(
            re.fullmatch(r"[a-z0-9]+(?:[._/-][a-z0-9]+)*", module) is None
            for module in normalized_modules
        ):
            raise ValueError("known feature modules must be symbolic identifiers")
        if len(set(normalized_modules)) != len(normalized_modules):
            raise ValueError("known feature modules must not contain duplicates")
        object.__setattr__(self, "known_feature_modules", normalized_modules)


@dataclass(frozen=True)
class _Match[EnumValue: StrEnum]:
    value: EnumValue
    term: str
    position: int


_STACK_TERMS = {
    TaskStack.ANGULAR: ("angular", "frontend", "client-side"),
    TaskStack.SPRING: ("spring boot", "spring", "backend", "server-side", "java"),
    TaskStack.POSTGRESQL: ("postgresql", "postgres", "database", "sql"),
}
_INTENT_TERMS = {
    TaskIntent.CREATE: ("create", "implement", "introduce", "new"),
    TaskIntent.MODIFY: ("add", "change", "extend", "modify", "remove", "update"),
    TaskIntent.DEBUG: ("bug", "debug", "error", "failure", "fix", "repair", "resolve"),
    TaskIntent.REFACTOR: ("refactor", "restructure", "simplify"),
    TaskIntent.REVIEW: ("audit", "check", "inspect", "review"),
    TaskIntent.EXPLAIN: ("describe", "document", "explain", "how", "why"),
}
_ARTIFACT_TARGET_TERMS = {
    TaskArtifactTarget.COMPONENT: ("component", "table", "template", "view"),
    TaskArtifactTarget.SERVICE: ("facade", "service"),
    TaskArtifactTarget.CONTROLLER: ("controller", "endpoint", "rest api"),
    TaskArtifactTarget.REPOSITORY: ("dao", "repository"),
    TaskArtifactTarget.MIGRATION: ("migration", "schema change"),
}
_TARGET_STACK = {
    TaskArtifactTarget.COMPONENT: TaskStack.ANGULAR,
    TaskArtifactTarget.CONTROLLER: TaskStack.SPRING,
    TaskArtifactTarget.REPOSITORY: TaskStack.SPRING,
    TaskArtifactTarget.MIGRATION: TaskStack.POSTGRESQL,
}
_HIGH_RISK_TERMS = (
    "authentication",
    "authorization",
    "billing",
    "credential",
    "encryption",
    "payment",
    "permission",
    "personal data",
    "pii",
    "secret",
    "security",
)


class RuleFirstTaskClassifier:
    """Classify a bounded task with stable lexical rules and explicit uncertainty."""

    def classify(self, request: ClassifyTaskRequest) -> TaskClassification:
        text = request.text.casefold()
        reasons: list[TaskClassificationReason] = []

        target, target_matches = _classify_single_dimension(
            text,
            _ARTIFACT_TARGET_TERMS,
            TaskArtifactTarget.UNKNOWN,
        )
        reasons.extend(_artifact_target_reasons(target, target_matches))

        stack, stack_reasons = _classify_stack(text, target_matches)
        reasons.extend(stack_reasons)

        intent, intent_matches = _classify_single_dimension(
            text,
            _INTENT_TERMS,
            TaskIntent.UNKNOWN,
        )
        reasons.extend(_intent_reasons(intent, intent_matches))

        feature_module, module_reasons = _classify_feature_module(
            text,
            request.known_feature_modules,
        )
        reasons.extend(module_reasons)

        risk, risk_reasons = _classify_risk(text, stack, intent, target)
        reasons.extend(risk_reasons)

        ordered_reasons = tuple(sorted(reasons, key=task_classification_reason_sort_key))
        return TaskClassification(
            stack=stack,
            intent=intent,
            artifact_target=target,
            feature_module=feature_module,
            risk=risk,
            reasons=ordered_reasons,
        )


def _classify_single_dimension[EnumValue: StrEnum](
    text: str,
    terms_by_value: Mapping[EnumValue, tuple[str, ...]],
    unknown: EnumValue,
) -> tuple[EnumValue, tuple[_Match[EnumValue], ...]]:
    matches = _find_matches(text, terms_by_value)
    if not matches:
        return unknown, ()
    selected = min(matches, key=lambda match: (match.position, -len(match.term), match.value.value))
    return selected.value, matches


def _find_matches[EnumValue: StrEnum](
    text: str,
    terms_by_value: Mapping[EnumValue, tuple[str, ...]],
) -> tuple[_Match[EnumValue], ...]:
    matches: list[_Match[EnumValue]] = []
    for value, terms in terms_by_value.items():
        for term in terms:
            matched = re.search(_term_pattern(term), text)
            if matched is not None:
                matches.append(_Match(value=value, term=term, position=matched.start()))
    return tuple(sorted(matches, key=lambda item: (item.position, item.value.value, item.term)))


def _artifact_target_reasons(
    selected: TaskArtifactTarget,
    matches: tuple[_Match[TaskArtifactTarget], ...],
) -> tuple[TaskClassificationReason, ...]:
    dimension = TaskClassificationDimension.ARTIFACT_TARGET
    if not matches:
        return (
            _reason(
                dimension,
                TaskClassificationReasonCode.ARTIFACT_TARGET_NO_MATCH,
                "no documented artifact-target term matched",
            ),
        )
    terms = _terms(matches)
    reasons = [
        _reason(
            dimension,
            TaskClassificationReasonCode.ARTIFACT_TARGET_KEYWORD_MATCH,
            f"selected {selected.value} from the earliest artifact-target term",
            terms,
        )
    ]
    if len({match.value for match in matches}) > 1:
        reasons.append(
            _reason(
                dimension,
                TaskClassificationReasonCode.ARTIFACT_TARGET_MULTIPLE_MATCHES,
                "multiple artifact targets matched; the earliest term is primary",
                terms,
            )
        )
    return tuple(reasons)


def _classify_stack(
    text: str,
    target_matches: tuple[_Match[TaskArtifactTarget], ...],
) -> tuple[TaskStack, tuple[TaskClassificationReason, ...]]:
    keyword_matches = _find_matches(text, _STACK_TERMS)
    inferred_matches = tuple(
        _Match(
            value=_TARGET_STACK[match.value],
            term=match.term,
            position=match.position,
        )
        for match in target_matches
        if match.value in _TARGET_STACK
    )
    matched_stacks = {match.value for match in (*keyword_matches, *inferred_matches)}
    if not matched_stacks:
        return (
            TaskStack.UNKNOWN,
            (
                _reason(
                    TaskClassificationDimension.STACK,
                    TaskClassificationReasonCode.STACK_NO_MATCH,
                    "no stack keyword or stack-specific artifact target matched",
                ),
            ),
        )

    stack = TaskStack.MIXED if len(matched_stacks) > 1 else next(iter(matched_stacks))
    reasons: list[TaskClassificationReason] = []
    if keyword_matches:
        reasons.append(
            _reason(
                TaskClassificationDimension.STACK,
                TaskClassificationReasonCode.STACK_KEYWORD_MATCH,
                "matched explicit stack terms",
                _terms(keyword_matches),
            )
        )
    if inferred_matches:
        reasons.append(
            _reason(
                TaskClassificationDimension.STACK,
                TaskClassificationReasonCode.STACK_ARTIFACT_TARGET_MATCH,
                "inferred stack scope from documented artifact targets",
                _terms(inferred_matches),
            )
        )
    if stack is TaskStack.MIXED:
        reasons.append(
            _reason(
                TaskClassificationDimension.STACK,
                TaskClassificationReasonCode.STACK_MULTIPLE_MATCHES,
                "independent rules matched more than one stack",
                tuple(sorted(value.value for value in matched_stacks)),
            )
        )
    return stack, tuple(reasons)


def _intent_reasons(
    selected: TaskIntent,
    matches: tuple[_Match[TaskIntent], ...],
) -> tuple[TaskClassificationReason, ...]:
    dimension = TaskClassificationDimension.INTENT
    if not matches:
        return (
            _reason(
                dimension,
                TaskClassificationReasonCode.INTENT_NO_MATCH,
                "no documented intent term matched",
            ),
        )
    terms = _terms(matches)
    reasons = [
        _reason(
            dimension,
            TaskClassificationReasonCode.INTENT_KEYWORD_MATCH,
            f"selected {selected.value} from the earliest intent term",
            terms,
        )
    ]
    if len({match.value for match in matches}) > 1:
        reasons.append(
            _reason(
                dimension,
                TaskClassificationReasonCode.INTENT_MULTIPLE_MATCHES,
                "multiple intents matched; the earliest term is primary",
                terms,
            )
        )
    return tuple(reasons)


def _classify_feature_module(
    text: str,
    known_modules: tuple[str, ...],
) -> tuple[str | None, tuple[TaskClassificationReason, ...]]:
    dimension = TaskClassificationDimension.FEATURE_MODULE
    if not known_modules:
        return (
            None,
            (
                _reason(
                    dimension,
                    TaskClassificationReasonCode.FEATURE_MODULE_NO_CATALOG,
                    "no known feature-module catalog was supplied",
                ),
            ),
        )

    matches = tuple(module for module in known_modules if _module_pattern(module).search(text))
    if not matches:
        return (
            None,
            (
                _reason(
                    dimension,
                    TaskClassificationReasonCode.FEATURE_MODULE_NO_MATCH,
                    "no known feature module matched the task text",
                ),
            ),
        )
    if len(matches) > 1:
        return (
            None,
            (
                _reason(
                    dimension,
                    TaskClassificationReasonCode.FEATURE_MODULE_MULTIPLE_MATCHES,
                    "multiple known feature modules matched; module scope remains unresolved",
                    matches,
                ),
            ),
        )
    return (
        matches[0],
        (
            _reason(
                dimension,
                TaskClassificationReasonCode.FEATURE_MODULE_MATCH,
                "matched one module from the supplied feature-module catalog",
                matches,
            ),
        ),
    )


def _module_pattern(module: str) -> re.Pattern[str]:
    parts = tuple(part for part in re.split(r"[\s._/-]+", module) if part)
    expression = r"[\s._/-]+".join(re.escape(part) for part in parts)
    return re.compile(rf"(?<!\w){expression}(?!\w)")


def _term_pattern(term: str) -> str:
    if term.endswith("y"):
        expression = rf"{re.escape(term[:-1])}(?:y|ies)"
    elif term.endswith("s"):
        expression = re.escape(term)
    else:
        expression = rf"{re.escape(term)}(?:s|es)?"
    return rf"(?<!\w){expression}(?!\w)"


def _classify_risk(
    text: str,
    stack: TaskStack,
    intent: TaskIntent,
    target: TaskArtifactTarget,
) -> tuple[TaskRisk, tuple[TaskClassificationReason, ...]]:
    high_risk_matches = tuple(
        term for term in _HIGH_RISK_TERMS if re.search(_term_pattern(term), text) is not None
    )
    if high_risk_matches:
        return (
            TaskRisk.HIGH,
            (
                _reason(
                    TaskClassificationDimension.RISK,
                    TaskClassificationReasonCode.RISK_HIGH_INDICATOR,
                    "security, privacy, or financial terms require high-risk handling",
                    high_risk_matches,
                ),
            ),
        )
    if target is TaskArtifactTarget.MIGRATION:
        return (
            TaskRisk.HIGH,
            (
                _reason(
                    TaskClassificationDimension.RISK,
                    TaskClassificationReasonCode.RISK_MIGRATION_TARGET,
                    "database migration work is classified as high risk",
                    ("migration",),
                ),
            ),
        )
    if stack is TaskStack.MIXED:
        return (
            TaskRisk.MEDIUM,
            (
                _reason(
                    TaskClassificationDimension.RISK,
                    TaskClassificationReasonCode.RISK_CROSS_STACK,
                    "cross-stack scope is classified as medium risk",
                ),
            ),
        )
    if intent in {
        TaskIntent.CREATE,
        TaskIntent.MODIFY,
        TaskIntent.DEBUG,
        TaskIntent.REFACTOR,
    }:
        return (
            TaskRisk.MEDIUM,
            (
                _reason(
                    TaskClassificationDimension.RISK,
                    TaskClassificationReasonCode.RISK_CHANGE_INTENT,
                    "a source-changing intent is classified as medium risk",
                    (intent.value,),
                ),
            ),
        )
    if intent is TaskIntent.UNKNOWN:
        return (
            TaskRisk.MEDIUM,
            (
                _reason(
                    TaskClassificationDimension.RISK,
                    TaskClassificationReasonCode.RISK_UNRESOLVED_INTENT,
                    "unresolved intent is conservatively classified as medium risk",
                ),
            ),
        )
    return (
        TaskRisk.LOW,
        (
            _reason(
                TaskClassificationDimension.RISK,
                TaskClassificationReasonCode.RISK_READ_ONLY_INTENT,
                "review and explanation intents are classified as low risk",
                (intent.value,),
            ),
        ),
    )


def _terms[EnumValue: StrEnum](
    matches: tuple[_Match[EnumValue], ...],
) -> tuple[str, ...]:
    return tuple(sorted({match.term for match in matches}))


def _reason(
    dimension: TaskClassificationDimension,
    code: TaskClassificationReasonCode,
    detail: str,
    matched_terms: tuple[str, ...] = (),
) -> TaskClassificationReason:
    return TaskClassificationReason(
        dimension=dimension,
        code=code,
        detail=detail,
        matched_terms=matched_terms,
    )
