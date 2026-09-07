"""Narrow indexed repository tools exposed exclusively through a ToolGovernor."""

from pydantic import BaseModel, ConfigDict, Field

from smc.application.plan_repository_task import PlanningSource
from smc.application.planning_evidence import retrieve_planning_evidence
from smc.application.tool_governor import ToolDefinition
from smc.domain.artifact import RepositoryArtifact
from smc.domain.knowledge import KnowledgeItem, KnowledgeStatus
from smc.domain.pattern import Pattern, PatternStatus
from smc.domain.policies import production_pattern_eligibility
from smc.domain.relationship import ArtifactRelationship
from smc.domain.tool_policy import READ_PHASES, ToolPhase


class ToolQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: str = Field(min_length=1, max_length=200, pattern=r"\S")


class FileQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    path: str = Field(min_length=1, max_length=500)
    start_line: int = Field(default=1, ge=1)
    maximum_lines: int = Field(default=90, ge=1, le=200)


class PatternComparison(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    pattern_ids: list[str] = Field(min_length=2, max_length=4)


class RepositoryTools:
    def __init__(
        self,
        source: PlanningSource,
        artifacts: tuple[RepositoryArtifact, ...],
        relationships: tuple[ArtifactRelationship, ...],
        knowledge: tuple[KnowledgeItem, ...],
        patterns: tuple[Pattern, ...],
    ) -> None:
        unsafe = {
            item.path for item in artifacts if not production_pattern_eligibility(item).eligible
        }
        self._artifacts = tuple(item for item in artifacts if item.path not in unsafe)
        self._paths = sorted({item.path for item in self._artifacts})
        self._source, self._relationships = source, relationships
        self._knowledge, self._patterns = knowledge, patterns

    def definitions(self) -> tuple[ToolDefinition, ...]:
        return (
            ToolDefinition(
                "search_code",
                "Search indexed production source.",
                READ_PHASES,
                ToolQuery,
                self._search,
            ),
            ToolDefinition(
                "read_file",
                "Read bounded lines from an indexed production file.",
                READ_PHASES,
                FileQuery,
                self._read,
            ),
            ToolDefinition(
                "find_symbol",
                "Find indexed symbol declarations.",
                READ_PHASES,
                ToolQuery,
                self._symbols,
            ),
            ToolDefinition(
                "inspect_graph",
                "Inspect indexed relationships for a symbol or path.",
                READ_PHASES,
                ToolQuery,
                self._graph,
            ),
            ToolDefinition(
                "read_knowledge",
                "Find active validated knowledge.",
                READ_PHASES,
                ToolQuery,
                self._knowledge_search,
            ),
            ToolDefinition(
                "find_pattern",
                "Find approved pattern metadata for review.",
                READ_PHASES,
                ToolQuery,
                self._patterns_search,
            ),
            ToolDefinition(
                "compare_patterns",
                "Inspect approved patterns side by side.",
                frozenset({ToolPhase.PLAN}),
                PatternComparison,
                self._compare_patterns,
            ),
            ToolDefinition(
                "estimate_change_scope",
                "Estimate indexed files matching a task.",
                frozenset({ToolPhase.PLAN}),
                ToolQuery,
                self._change_scope,
            ),
        )

    def _read(self, parameters: BaseModel) -> dict[str, object]:
        assert isinstance(parameters, FileQuery)
        if parameters.path not in self._paths:
            raise ValueError("path_not_admitted")
        lines = self._source.read(parameters.path).splitlines()
        start = parameters.start_line - 1
        return {
            "path": parameters.path,
            "start_line": parameters.start_line,
            "lines": lines[start : start + parameters.maximum_lines],
            "total_lines": len(lines),
        }

    def _search(self, parameters: BaseModel) -> dict[str, object]:
        assert isinstance(parameters, ToolQuery)
        contents = {path: self._source.read(path) for path in self._paths}
        results = retrieve_planning_evidence(contents, tuple(parameters.query.lower().split()))[:6]
        return {
            "matches": [
                {"path": item.path, "score": item.score, "excerpts": list(item.excerpts)}
                for item in results
            ]
        }

    def _symbols(self, parameters: BaseModel) -> dict[str, object]:
        assert isinstance(parameters, ToolQuery)
        query = parameters.query.casefold()
        return {
            "matches": [
                {"path": item.path, "symbols": item.symbols}
                for item in self._artifacts
                if query in item.path.casefold()
                or any(query in name.casefold() for name in item.symbols)
            ][:100]
        }

    def _graph(self, parameters: BaseModel) -> dict[str, object]:
        assert isinstance(parameters, ToolQuery)
        ids = {item.id: item for item in self._artifacts}
        query = parameters.query.casefold()
        selected = {
            item.id
            for item in self._artifacts
            if query in item.path.casefold()
            or any(query in name.casefold() for name in item.symbols)
        }
        return {
            "relationships": [
                item.model_dump(mode="json")
                for item in self._relationships
                if item.source_id in ids
                and item.target_id in ids
                and (item.source_id in selected or item.target_id in selected)
            ][:100]
        }

    def _knowledge_search(self, parameters: BaseModel) -> dict[str, object]:
        assert isinstance(parameters, ToolQuery)
        return {
            "knowledge": [
                item.model_dump(mode="json")
                for item in self._knowledge
                if item.status is KnowledgeStatus.ACTIVE
                and parameters.query.casefold() in (item.id + item.content).casefold()
            ][:12]
        }

    def _patterns_search(self, parameters: BaseModel) -> dict[str, object]:
        assert isinstance(parameters, ToolQuery)
        return {
            "patterns": [
                item.model_dump(mode="json")
                for item in self._patterns
                if item.status is PatternStatus.APPROVED
                and parameters.query.casefold() in (item.id + item.name).casefold()
            ][:12],
            "selection_status": "metadata_only; check intent and stack before copying",
        }

    def _compare_patterns(self, parameters: BaseModel) -> dict[str, object]:
        assert isinstance(parameters, PatternComparison)
        by_id = {item.id: item for item in self._patterns if item.status is PatternStatus.APPROVED}
        if len(set(parameters.pattern_ids)) != len(parameters.pattern_ids) or any(
            identifier not in by_id for identifier in parameters.pattern_ids
        ):
            raise ValueError("comparison_requires_distinct_approved_patterns")
        selected = [by_id[identifier] for identifier in parameters.pattern_ids]
        common = set(selected[0].constraints)
        for item in selected[1:]:
            common.intersection_update(item.constraints)
        return {
            "patterns": [item.model_dump(mode="json") for item in selected],
            "common_constraints": sorted(common),
            "selection_status": "comparison_only; check intent and stack before copying",
        }

    def _change_scope(self, parameters: BaseModel) -> dict[str, object]:
        assert isinstance(parameters, ToolQuery)
        terms = parameters.query.casefold().split()
        direct = {
            item.id
            for item in self._artifacts
            if any(term in (item.path + " " + " ".join(item.symbols)).casefold() for term in terms)
        }
        related = {
            endpoint
            for edge in self._relationships
            if edge.source_id in direct or edge.target_id in direct
            for endpoint in (edge.source_id, edge.target_id)
        }
        paths = sorted({item.path for item in self._artifacts if item.id in direct | related})
        return {
            "estimated_paths": paths[:100],
            "total_paths": len(paths),
            "truncated": len(paths) > 100,
            "verified_change_scope": False,
        }
