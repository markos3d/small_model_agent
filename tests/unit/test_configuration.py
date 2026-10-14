from pathlib import Path

import pytest

from smc.adapters.configuration.model import DEFAULT_BENCHMARK_RUNNER_ENDPOINT
from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.domain.errors import ConfigurationError


def test_default_configuration_round_trips(tmp_path: Path) -> None:
    loader = YamlConfigLoader()
    config_path = tmp_path / "config.yaml"
    config_path.write_text(loader.render_default(), encoding="utf-8")

    config = loader.load(config_path)

    assert config.schema_version == 1
    assert config.storage.metadata == "sqlite"
    assert config.scan.max_file_size_bytes == 2 * 1024 * 1024
    assert config.project.root == tmp_path.resolve()
    assert config.storage.path == (tmp_path / ".smc/smc.db").resolve()
    assert config.storage.benchmark_traces_path == (tmp_path / ".smc/benchmark-traces.db").resolve()
    assert config.knowledge.company == (tmp_path / "knowledge/company").resolve()
    assert config.knowledge.project == (tmp_path / "knowledge/project").resolve()
    assert config.knowledge.stack == (tmp_path / "knowledge/stack").resolve()
    assert config.patterns == (tmp_path / "patterns").resolve()
    assert config.benchmark.runner == DEFAULT_BENCHMARK_RUNNER_ENDPOINT
    assert config.planning.excerpt_selection == "lexical"


@pytest.mark.parametrize("selection", ["lexical", "syntax"])
def test_planning_excerpt_selection_is_explicit_and_validated(
    tmp_path: Path, selection: str
) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        f"schema_version: 1\nplanning:\n  excerpt_selection: {selection}\n", encoding="utf-8"
    )
    assert YamlConfigLoader().load(config_path).planning.excerpt_selection == selection


def test_unknown_planning_excerpt_selection_is_rejected(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "schema_version: 1\nplanning:\n  excerpt_selection: guess\n", encoding="utf-8"
    )
    with pytest.raises(ConfigurationError):
        YamlConfigLoader().load(config_path)


@pytest.mark.parametrize(
    "fields",
    [
        "maximum_tokens: 8192\n  maximum_output: 8192",
        "request_retries: 3",
        "request_retries: true",
        "verify_claims: 1",
        "thinking: 1",
        "evidence_rounds: 3",
    ],
)
def test_invalid_planning_profile_is_rejected(tmp_path: Path, fields: str):
    config_path = tmp_path / "config.yaml"
    config_path.write_text("schema_version: 1\nplanning:\n  " + fields + "\n", encoding="utf-8")
    with pytest.raises(ConfigurationError):
        YamlConfigLoader().load(config_path)


def test_benchmark_trace_database_path_defaults_for_existing_configuration(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text("schema_version: 1\n", encoding="utf-8")

    config = YamlConfigLoader().load(config_path)

    assert config.schema_version == 1
    assert config.storage.benchmark_traces_path == (tmp_path / ".smc/benchmark-traces.db").resolve()


def test_relative_benchmark_trace_database_path_resolves_against_project_root(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "schema_version: 1\nstorage:\n  benchmark_traces_path: evidence/traces.db\n",
        encoding="utf-8",
    )

    config = YamlConfigLoader().load(config_path)

    assert config.storage.benchmark_traces_path == (tmp_path / "evidence/traces.db").resolve()


def test_absolute_benchmark_trace_database_path_is_preserved(tmp_path: Path) -> None:
    absolute = (tmp_path / "durable" / "traces.db").resolve()
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        f"schema_version: 1\nstorage:\n  benchmark_traces_path: {absolute.as_posix()}\n",
        encoding="utf-8",
    )

    config = YamlConfigLoader().load(config_path)

    assert config.storage.benchmark_traces_path == absolute


def test_benchmark_trace_database_path_must_differ_from_artifact_index_path(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "schema_version: 1\nstorage:\n  benchmark_traces_path: .smc/smc.db\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="must differ from the artifact"):
        YamlConfigLoader().load(config_path)


def test_resolved_equality_of_trace_and_index_paths_is_rejected(tmp_path: Path) -> None:
    absolute = (tmp_path / ".smc" / "smc.db").resolve()
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        f"schema_version: 1\nstorage:\n  benchmark_traces_path: {absolute.as_posix()}\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="must differ from the artifact"):
        YamlConfigLoader().load(config_path)


def test_benchmark_runner_endpoint_defaults_for_existing_configuration(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text("schema_version: 1\n", encoding="utf-8")

    config = YamlConfigLoader().load(config_path)

    assert config.benchmark.runner == DEFAULT_BENCHMARK_RUNNER_ENDPOINT
    assert config.benchmark.runner.base_url == "http://localhost:8000"
    assert config.benchmark.runner.served_model_id == "unsloth/Qwen3.8-27B-NVFP4"
    assert config.benchmark.runner.request_timeout_ms == 3_600_000


def test_registry_configuration_preserves_a_final_component_symlink(tmp_path: Path) -> None:
    target = tmp_path / "registry-target"
    target.write_text("registry", encoding="utf-8")
    link = tmp_path / "registry-link"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("symlinks are unavailable")
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "schema_version: 1\nbenchmark:\n"
        "  human_scorer_authentication_registry_path: registry-link\n",
        encoding="utf-8",
    )

    config = YamlConfigLoader().load(config_path)

    assert config.benchmark.human_scorer_authentication_registry_path == link
    assert config.benchmark.human_scorer_authentication_registry_path != target


def test_explicit_benchmark_runner_endpoint_values_are_loaded(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "schema_version: 1\n"
        "benchmark:\n"
        "  runner:\n"
        "    base_url: https://models.example.com/vllm\n"
        "    served_model_id: qwen-benchmark\n"
        "    request_timeout_ms: 120000\n",
        encoding="utf-8",
    )

    config = YamlConfigLoader().load(config_path)

    assert config.benchmark.runner.base_url == "https://models.example.com/vllm"
    assert config.benchmark.runner.served_model_id == "qwen-benchmark"
    assert config.benchmark.runner.request_timeout_ms == 120_000


def test_invalid_benchmark_runner_base_url_is_rejected(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        _benchmark_runner_yaml(base_url="ftp://models.example.com"),
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="invalid configuration"):
        YamlConfigLoader().load(config_path)


def test_non_positive_benchmark_runner_timeout_is_rejected(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        _benchmark_runner_yaml(request_timeout_ms="0"),
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="invalid configuration"):
        YamlConfigLoader().load(config_path)


def test_partial_benchmark_runner_mapping_is_rejected(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "schema_version: 1\nbenchmark:\n  runner:\n    base_url: http://localhost:9000\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="invalid configuration"):
        YamlConfigLoader().load(config_path)


def test_unknown_benchmark_runner_keys_are_rejected(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        _benchmark_runner_yaml(extra_line="    api_key: secret\n"),
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="invalid configuration"):
        YamlConfigLoader().load(config_path)


def _benchmark_runner_yaml(
    *,
    base_url: str = "http://localhost:8000",
    request_timeout_ms: str = "60000",
    extra_line: str = "",
) -> str:
    return (
        "schema_version: 1\n"
        "benchmark:\n"
        "  runner:\n"
        f"    base_url: {base_url}\n"
        "    served_model_id: unsloth/Qwen3.8-27B-NVFP4\n"
        f"    request_timeout_ms: {request_timeout_ms}\n"
        f"{extra_line}"
    )


def test_unknown_configuration_keys_are_rejected(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text("schema_version: 1\nunexpected: true\n", encoding="utf-8")

    with pytest.raises(ConfigurationError, match="unexpected"):
        YamlConfigLoader().load(config_path)


def test_non_mapping_configuration_is_rejected(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text("- invalid\n- structure\n", encoding="utf-8")

    with pytest.raises(ConfigurationError, match="must be a mapping"):
        YamlConfigLoader().load(config_path)


def test_malformed_yaml_is_rejected_as_configuration_error(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text("project: [\n", encoding="utf-8")

    with pytest.raises(ConfigurationError, match="invalid configuration"):
        YamlConfigLoader().load(config_path)


def test_unsupported_configuration_schema_is_rejected(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text("schema_version: 2\n", encoding="utf-8")

    with pytest.raises(ConfigurationError, match="schema_version"):
        YamlConfigLoader().load(config_path)


def test_non_utf8_configuration_is_reported_as_unreadable(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_bytes(b"\xff\xfe")

    with pytest.raises(ConfigurationError, match="cannot read configuration"):
        YamlConfigLoader().load(config_path)


def test_knowledge_locations_must_be_distinct_and_inside_project_root(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "schema_version: 1\n"
        "knowledge:\n"
        "  company: knowledge/shared\n"
        "  project: knowledge/shared\n"
        "  stack: ../external\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="inside project root"):
        YamlConfigLoader().load(config_path)

    config_path.write_text(
        "schema_version: 1\n"
        "knowledge:\n"
        "  company: knowledge\n"
        "  project: knowledge/project\n"
        "  stack: knowledge/stack\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="non-overlapping"):
        YamlConfigLoader().load(config_path)


def test_pattern_location_must_remain_inside_project_root(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "schema_version: 1\npatterns: ../external-patterns\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="pattern location must remain"):
        YamlConfigLoader().load(config_path)

    config_path.write_text(
        "schema_version: 1\npatterns: knowledge\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="pattern and knowledge locations"):
        YamlConfigLoader().load(config_path)
