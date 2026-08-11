from __future__ import annotations

import hashlib
import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace

import smc.adapters.qwen35_context_json_token_estimator as json_estimator_module
from smc.adapters.git.repository_metadata import GitRepositoryMetadata
from smc.adapters.persistence.sqlite_artifact_index import SQLiteArtifactIndex
from smc.adapters.qwen35_context_json_token_estimator import (
    QWEN35_27B_CONTEXT_JSON_TOKEN_ESTIMATOR_V1,
)
from smc.adapters.repository_context_token_estimator import (
    UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1,
)
from smc.bootstrap import run_context_json_use_case
from smc.domain.artifact import RepositoryArtifact
from smc.domain.context_json_accounting import ContextJsonTokenAccounting
from smc.domain.context_patterns import ProjectStackVersion
from smc.domain.scan import ScanRecord, ScanStatus

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures"


def test_production_runtime_reaches_existing_json_use_case_with_latest_scan_and_local_sources(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project_root = tmp_path / "project"
    shutil.copytree(FIXTURE_ROOT / "angular_spring_repository", project_root)
    shutil.copytree(
        FIXTURE_ROOT / "knowledge_repository" / "knowledge",
        project_root / "knowledge",
    )
    shutil.copytree(
        FIXTURE_ROOT / "pattern_repository" / "patterns",
        project_root / "patterns",
    )
    smc_root = project_root / ".smc"
    smc_root.mkdir()
    (smc_root / "config.yaml").write_text(
        """schema_version: 1
project:
  name: fixture-project
  root: .
  stacks: [angular, spring, postgres]
storage:
  metadata: sqlite
  path: .smc/smc.db
scan:
  max_file_size_bytes: 2097152
  allow_internal_symlinks: true
knowledge:
  company: knowledge/company
  project: knowledge/project
  stack: knowledge/stack
patterns: patterns
""",
        encoding="utf-8",
    )

    candidate_fixture = json.loads(
        (FIXTURE_ROOT / "expected" / "phase3-lexical-candidate-generation-v1.json").read_text(
            encoding="utf-8"
        )
    )
    artifacts = tuple(
        RepositoryArtifact.model_validate(item) for item in candidate_fixture["artifacts"]
    )
    repository_id = GitRepositoryMetadata().describe(project_root).id
    index = SQLiteArtifactIndex(smc_root / "smc.db")
    index.initialize()
    completed_at = datetime(2026, 8, 11, 10, tzinfo=UTC)
    index.store_completed_scan(
        _completed_scan("older", repository_id, completed_at - timedelta(minutes=1)),
        artifacts[0:1],
        (),
    )
    index.store_completed_scan(
        _completed_scan("latest", repository_id, completed_at),
        artifacts,
        (),
    )

    tokenizer_path = tmp_path / "tokenizer.json"
    tokenizer = Tokenizer(WordLevel(vocab={"[UNK]": 0}, unk_token="[UNK]"))
    tokenizer.pre_tokenizer = Whitespace()
    tokenizer_bytes = tokenizer.to_str().encode("utf-8")
    tokenizer_path.write_bytes(tokenizer_bytes)
    monkeypatch.setattr(
        json_estimator_module,
        "_QWEN35_27B_TOKENIZER_SHA256",
        hashlib.sha256(tokenizer_bytes).hexdigest(),
    )

    result = run_context_json_use_case(
        project_root,
        task_text=candidate_fixture["task"],
        tokenizer_json_path=tokenizer_path,
        task_intents=("add_filtering",),
        project_stack_versions=(ProjectStackVersion(stack="angular", version="21"),),
        maximum_included_candidates=5,
        maximum_tokens=10_000,
        model_output_reserve_tokens=1_000,
        known_feature_modules=tuple(candidate_fixture["known_feature_modules"]),
    )

    assert isinstance(result, ContextJsonTokenAccounting)
    assert result.estimator_identity is QWEN35_27B_CONTEXT_JSON_TOKEN_ESTIMATOR_V1
    assert result.maximum_context_tokens == 9_000
    sections = result.source_rendered_context.source_context_sections.sections
    assert [item.id for item in sections[1].items] == ["company-spring-security"]
    assert [item.id for item in sections[2].items] == ["project-customer-boundary"]
    assert [item.id for item in sections[3].items] == ["angular-table-filtering-v1"]
    repository_section = sections[4]
    assert repository_section.estimator_identity is UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1
    assert repository_section.items[0].candidate_identity.value == "artifact-component"
    assert repository_section.items[0].content == (
        project_root / "src/app/customer/customer-table.component.ts"
    ).read_text(encoding="utf-8")


def _completed_scan(scan_id: str, repository_id: str, completed_at: datetime) -> ScanRecord:
    return ScanRecord(
        id=scan_id,
        repository_id=repository_id,
        started_at=completed_at - timedelta(seconds=1),
        completed_at=completed_at,
        status=ScanStatus.COMPLETED,
        schema_version=1,
    )
