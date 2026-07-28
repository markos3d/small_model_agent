import json
from pathlib import Path

from smc.application.classify_task import ClassifyTaskRequest, RuleFirstTaskClassifier

EXPECTED = Path(__file__).parents[1] / "fixtures/expected/phase3-task-classification-v1.json"


def test_versioned_task_classification_contract() -> None:
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    request = ClassifyTaskRequest(
        text=expected["task"],
        known_feature_modules=tuple(expected["known_feature_modules"]),
    )

    classification = RuleFirstTaskClassifier().classify(request)

    assert classification.model_dump(mode="json") == expected["classification"]
