import pytest
from pydantic import ValidationError

from smc.domain.task_classification import (
    TaskArtifactTarget,
    TaskClassification,
    TaskClassificationDimension,
    TaskClassificationReason,
    TaskClassificationReasonCode,
    TaskIntent,
    TaskRisk,
    TaskStack,
)


def _reason(
    dimension: TaskClassificationDimension,
    code: TaskClassificationReasonCode,
) -> TaskClassificationReason:
    return TaskClassificationReason(
        dimension=dimension,
        code=code,
        detail=f"{dimension.value} reason",
    )


def _reasons() -> tuple[TaskClassificationReason, ...]:
    return (
        _reason(
            TaskClassificationDimension.STACK,
            TaskClassificationReasonCode.STACK_NO_MATCH,
        ),
        _reason(
            TaskClassificationDimension.INTENT,
            TaskClassificationReasonCode.INTENT_NO_MATCH,
        ),
        _reason(
            TaskClassificationDimension.ARTIFACT_TARGET,
            TaskClassificationReasonCode.ARTIFACT_TARGET_NO_MATCH,
        ),
        _reason(
            TaskClassificationDimension.FEATURE_MODULE,
            TaskClassificationReasonCode.FEATURE_MODULE_NO_CATALOG,
        ),
        _reason(
            TaskClassificationDimension.RISK,
            TaskClassificationReasonCode.RISK_UNRESOLVED_INTENT,
        ),
    )


def test_task_classification_is_immutable_and_explains_every_dimension() -> None:
    classification = TaskClassification(
        stack=TaskStack.UNKNOWN,
        intent=TaskIntent.UNKNOWN,
        artifact_target=TaskArtifactTarget.UNKNOWN,
        risk=TaskRisk.MEDIUM,
        reasons=_reasons(),
    )

    assert {reason.dimension for reason in classification.reasons} == set(
        TaskClassificationDimension
    )
    with pytest.raises(ValidationError):
        classification.risk = TaskRisk.LOW


def test_reason_code_must_belong_to_its_dimension() -> None:
    with pytest.raises(ValidationError, match="does not belong"):
        TaskClassificationReason(
            dimension=TaskClassificationDimension.RISK,
            code=TaskClassificationReasonCode.STACK_NO_MATCH,
            detail="invalid mapping",
        )


def test_reason_order_is_part_of_the_domain_contract() -> None:
    with pytest.raises(ValidationError, match="deterministic ordering"):
        TaskClassification(
            stack=TaskStack.UNKNOWN,
            intent=TaskIntent.UNKNOWN,
            artifact_target=TaskArtifactTarget.UNKNOWN,
            risk=TaskRisk.MEDIUM,
            reasons=tuple(reversed(_reasons())),
        )


def test_feature_module_and_matched_terms_are_normalized() -> None:
    reason = TaskClassificationReason(
        dimension=TaskClassificationDimension.FEATURE_MODULE,
        code=TaskClassificationReasonCode.FEATURE_MODULE_MATCH,
        detail="matched",
        matched_terms=("Orders", "customer"),
    )
    assert reason.matched_terms == ("customer", "orders")

    with pytest.raises(ValidationError, match="normalized lowercase"):
        TaskClassification(
            stack=TaskStack.UNKNOWN,
            intent=TaskIntent.UNKNOWN,
            artifact_target=TaskArtifactTarget.UNKNOWN,
            feature_module="Customer",
            risk=TaskRisk.MEDIUM,
            reasons=_reasons(),
        )
