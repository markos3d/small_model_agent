"""Task-input preparation seam used by contextual suite orchestration."""

from typing import Protocol

from smc.application.prepare_contextual_baseline_run_specification import (
    ContextualBaselineInputPreparationResult,
)
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess


class ContextualBaselineInputPreparationPort(Protocol):
    def prepare(
        self,
        task_preparation: BenchmarkTaskPreparationSuccess,
    ) -> ContextualBaselineInputPreparationResult: ...
