import pytest

from smc.application.classify_task import ClassifyTaskRequest, RuleFirstTaskClassifier
from smc.domain.task_classification import (
    TaskArtifactTarget,
    TaskClassificationDimension,
    TaskClassificationReasonCode,
    TaskIntent,
    TaskRisk,
    TaskStack,
)


def _classify(
    text: str,
    modules: tuple[str, ...] = (),
):
    return RuleFirstTaskClassifier().classify(
        ClassifyTaskRequest(text=text, known_feature_modules=modules)
    )


def test_documented_filtering_example_is_cross_stack_and_explainable() -> None:
    result = _classify(
        "Add server-side filtering to the customer table.",
        ("orders", "customer"),
    )

    assert result.stack is TaskStack.MIXED
    assert result.intent is TaskIntent.MODIFY
    assert result.artifact_target is TaskArtifactTarget.COMPONENT
    assert result.feature_module == "customer"
    assert result.risk is TaskRisk.MEDIUM
    assert {reason.code for reason in result.reasons} == {
        TaskClassificationReasonCode.STACK_KEYWORD_MATCH,
        TaskClassificationReasonCode.STACK_ARTIFACT_TARGET_MATCH,
        TaskClassificationReasonCode.STACK_MULTIPLE_MATCHES,
        TaskClassificationReasonCode.INTENT_KEYWORD_MATCH,
        TaskClassificationReasonCode.ARTIFACT_TARGET_KEYWORD_MATCH,
        TaskClassificationReasonCode.FEATURE_MODULE_MATCH,
        TaskClassificationReasonCode.RISK_CROSS_STACK,
    }


def test_classification_is_stable_for_module_catalog_order_and_repeated_runs() -> None:
    classifier = RuleFirstTaskClassifier()
    first = classifier.classify(
        ClassifyTaskRequest(
            text="Review the Customer component",
            known_feature_modules=("orders", "customer"),
        )
    )
    second = classifier.classify(
        ClassifyTaskRequest(
            text="Review the Customer component",
            known_feature_modules=("customer", "orders"),
        )
    )

    assert first == second
    assert first.risk is TaskRisk.LOW
    assert [reason.dimension for reason in first.reasons] == sorted(
        (reason.dimension for reason in first.reasons),
        key=list(TaskClassificationDimension).index,
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Create an Angular component", TaskIntent.CREATE),
        ("Add a Spring service", TaskIntent.MODIFY),
        ("Fix the controller failure", TaskIntent.DEBUG),
        ("Refactor the customer repository", TaskIntent.REFACTOR),
        ("Review the database migration", TaskIntent.REVIEW),
        ("Explain the frontend component", TaskIntent.EXPLAIN),
        ("Customer behavior", TaskIntent.UNKNOWN),
    ],
)
def test_all_documented_intents_are_classified(text: str, expected: TaskIntent) -> None:
    assert _classify(text).intent is expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Angular frontend behavior", TaskStack.ANGULAR),
        ("Spring backend behavior", TaskStack.SPRING),
        ("PostgreSQL database behavior", TaskStack.POSTGRESQL),
        ("Component calls controller", TaskStack.MIXED),
        ("Unscoped behavior", TaskStack.UNKNOWN),
    ],
)
def test_all_documented_stack_outcomes_are_classified(text: str, expected: TaskStack) -> None:
    assert _classify(text).stack is expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Modify the component", TaskArtifactTarget.COMPONENT),
        ("Modify the service", TaskArtifactTarget.SERVICE),
        ("Modify the controller", TaskArtifactTarget.CONTROLLER),
        ("Modify the repository", TaskArtifactTarget.REPOSITORY),
        ("Modify the migration", TaskArtifactTarget.MIGRATION),
        ("Modify customer behavior", TaskArtifactTarget.UNKNOWN),
    ],
)
def test_all_documented_artifact_targets_are_classified(
    text: str,
    expected: TaskArtifactTarget,
) -> None:
    assert _classify(text).artifact_target is expected


def test_earliest_term_is_primary_and_ambiguity_is_visible() -> None:
    result = _classify("Review and fix the component and service")

    assert result.intent is TaskIntent.REVIEW
    assert result.artifact_target is TaskArtifactTarget.COMPONENT
    assert TaskClassificationReasonCode.INTENT_MULTIPLE_MATCHES in {
        reason.code for reason in result.reasons
    }
    assert TaskClassificationReasonCode.ARTIFACT_TARGET_MULTIPLE_MATCHES in {
        reason.code for reason in result.reasons
    }


def test_multiple_feature_modules_remain_unresolved() -> None:
    result = _classify(
        "Explain the customer-orders integration",
        ("customer", "orders"),
    )

    assert result.feature_module is None
    reason = next(
        item
        for item in result.reasons
        if item.dimension is TaskClassificationDimension.FEATURE_MODULE
    )
    assert reason.code is TaskClassificationReasonCode.FEATURE_MODULE_MULTIPLE_MATCHES
    assert reason.matched_terms == ("customer", "orders")


def test_compound_module_names_match_separator_variants() -> None:
    result = _classify("Review customer orders component", ("customer-orders",))

    assert result.feature_module == "customer-orders"


@pytest.mark.parametrize(
    ("text", "risk", "code"),
    [
        (
            "Review payment authorization service",
            TaskRisk.HIGH,
            TaskClassificationReasonCode.RISK_HIGH_INDICATOR,
        ),
        (
            "Review the customer migration",
            TaskRisk.HIGH,
            TaskClassificationReasonCode.RISK_MIGRATION_TARGET,
        ),
        (
            "Change the customer service",
            TaskRisk.MEDIUM,
            TaskClassificationReasonCode.RISK_CHANGE_INTENT,
        ),
        (
            "Customer service behavior",
            TaskRisk.MEDIUM,
            TaskClassificationReasonCode.RISK_UNRESOLVED_INTENT,
        ),
        (
            "Explain the customer service",
            TaskRisk.LOW,
            TaskClassificationReasonCode.RISK_READ_ONLY_INTENT,
        ),
    ],
)
def test_risk_rules_are_conservative_and_explainable(
    text: str,
    risk: TaskRisk,
    code: TaskClassificationReasonCode,
) -> None:
    result = _classify(text)

    assert result.risk is risk
    assert code in {reason.code for reason in result.reasons}


@pytest.mark.parametrize("text", ["", " padded", "padded "])
def test_invalid_task_text_is_rejected(text: str) -> None:
    with pytest.raises(ValueError, match="task text"):
        ClassifyTaskRequest(text=text)


def test_duplicate_normalized_module_names_are_rejected() -> None:
    with pytest.raises(ValueError, match="duplicates"):
        ClassifyTaskRequest(text="Review customer", known_feature_modules=("Customer", "customer"))


def test_invalid_feature_module_identifier_is_rejected() -> None:
    with pytest.raises(ValueError, match="symbolic identifiers"):
        ClassifyTaskRequest(text="Review customer", known_feature_modules=("---",))


def test_plural_repository_and_permission_terms_are_matched() -> None:
    result = _classify("Review permissions in customer repositories")

    assert result.artifact_target is TaskArtifactTarget.REPOSITORY
    assert result.risk is TaskRisk.HIGH
