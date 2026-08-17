from pathlib import Path

import pytest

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
