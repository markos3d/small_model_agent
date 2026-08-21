"""Bind suite-wide local evidence behind the one-task contextual preparation seam."""

from __future__ import annotations

from smc.application.prepare_agents_md_baseline_input import (
    DeterministicAgentsMdBaselineInputPreparer,
)
from smc.application.prepare_contextual_baseline_run_specification import (
    ContextualBaselineInputPreparationResult,
)
from smc.application.prepare_manual_files_baseline_input import (
    DeterministicManualFilesBaselineInputPreparer,
)
from smc.application.prepare_smc_context_baseline_input import (
    DeterministicSmcContextBaselineInputPreparer,
)
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.knowledge import KnowledgeItem
from smc.domain.manual_file_selection import ManualFileSelectionManifestLoadResult
from smc.domain.pattern import Pattern
from smc.domain.repository import RepositoryDescriptor
from smc.domain.scan import RepositoryScanSnapshot
from smc.domain.smc_context_baseline_plan import SmcContextBaselinePlanLoadResult


class AgentsMdBaselineInputProvider:
    def __init__(
        self,
        preparer: DeterministicAgentsMdBaselineInputPreparer,
        repository_revision: str,
    ) -> None:
        self._preparer = preparer
        self._repository_revision = repository_revision

    def prepare(
        self, task_preparation: BenchmarkTaskPreparationSuccess
    ) -> ContextualBaselineInputPreparationResult:
        return self._preparer.prepare(task_preparation, self._repository_revision)


class ManualFilesBaselineInputProvider:
    def __init__(
        self,
        preparer: DeterministicManualFilesBaselineInputPreparer,
        manifest_load: ManualFileSelectionManifestLoadResult,
        repository_revision: str,
    ) -> None:
        self._preparer = preparer
        self._manifest_load = manifest_load
        self._repository_revision = repository_revision

    def prepare(
        self, task_preparation: BenchmarkTaskPreparationSuccess
    ) -> ContextualBaselineInputPreparationResult:
        return self._preparer.prepare(
            task_preparation, self._manifest_load, self._repository_revision
        )


class SmcContextBaselineInputProvider:
    def __init__(
        self,
        preparer: DeterministicSmcContextBaselineInputPreparer,
        plan_load: SmcContextBaselinePlanLoadResult,
        repository: RepositoryDescriptor,
        scan_snapshot: RepositoryScanSnapshot,
        knowledge_inventory: tuple[KnowledgeItem, ...],
        pattern_inventory: tuple[Pattern, ...],
    ) -> None:
        self._preparer = preparer
        self._plan_load = plan_load
        self._repository = repository
        self._scan_snapshot = scan_snapshot
        self._knowledge_inventory = knowledge_inventory
        self._pattern_inventory = pattern_inventory

    def prepare(
        self, task_preparation: BenchmarkTaskPreparationSuccess
    ) -> ContextualBaselineInputPreparationResult:
        return self._preparer.prepare(
            task_preparation,
            self._plan_load,
            self._repository,
            self._scan_snapshot,
            self._knowledge_inventory,
            self._pattern_inventory,
        )
