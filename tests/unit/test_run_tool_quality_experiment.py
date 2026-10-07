"""Quality schedules preserve frozen inputs, attempt order and failure evidence."""

import copy
import importlib.util
import json
from pathlib import Path

import pytest

from tests.unit.test_experimental_tool_experiment import experiment as experiment
from tests.unit.test_experimental_tool_experiment import module as loop
from tests.unit.test_experimental_tool_runner import Transport, completion


@pytest.fixture
def quality(tmp_path, monkeypatch, experiment):
    scripts = Path(__file__).parents[2] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location(
        "run_tool_quality_experiment", scripts / "run_tool_quality_experiment.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "repository_state", loop.repository_state)
    monkeypatch.setattr(module, "implementation", loop.implementation)
    frozen, authority, _ = experiment
    package = tmp_path / "docs"
    package.mkdir()
    loop.write_json(package / "tasks.json", [{"task_id": "invoice", "prompt": "Find Invoice"}])
    schedule = [
        {
            "attempt": index,
            "task_id": "invoice",
            "mode": mode,
            "output": f"runs/{index:02d}-invoice-{mode}",
            "max_http_requests": 1 if mode == "control" else 8,
        }
        for index, mode in enumerate(("control", "tools"), 1)
    ]
    loop.write_json(package / "schedule.json", schedule)
    source_code = tmp_path / "implementation.py"
    source_code.write_text("# frozen\n")
    files = [package / "tasks.json", package / "schedule.json", *frozen.iterdir()]
    loop.write_json(
        package / "package.json",
        {
            "frozen_directory": str(frozen),
            "files_sha256": {
                path.relative_to(tmp_path).as_posix(): loop.digest(path.read_bytes())
                for path in files
            },
            "implementation_sha256": {"implementation.py": loop.digest(source_code.read_bytes())},
        },
    )
    loop.write_json(
        package / "readiness.json",
        {
            "freeze_sha256": loop.digest((frozen / "freeze.json").read_bytes()),
            "files_sha256": {
                "docs/package.json": loop.digest((package / "package.json").read_bytes())
            },
        },
    )
    return module, package, authority


def test_offline_check_reads_real_frozen_package_without_writes(quality, tmp_path, monkeypatch):
    module, package, _ = quality
    monkeypatch.setattr(module, "run", lambda *a, **k: pytest.fail("unexpected model invocation"))
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    checked = module.preflight(package, root=tmp_path)
    assert checked["attempts"] == 2
    assert checked["maximum_http_requests"] == 9
    assert checked["new_model_requests"] == 0
    assert checked["existing_attempts"] == []
    assert before == {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}


@pytest.mark.parametrize(
    "changed", ["request", "implementation", "schedule", "readiness", "source"]
)
def test_drift_blocks_execution_before_output_or_network(quality, tmp_path, monkeypatch, changed):
    module, package, authority = quality
    if changed == "source":
        monkeypatch.setattr(module, "repository_state", lambda root: ({}, {}))
    else:
        path = {
            "request": tmp_path / "freeze/control-invoice.json",
            "implementation": tmp_path / "implementation.py",
            "schedule": package / "schedule.json",
            "readiness": package / "package.json",
        }[changed]
        path.write_text("{}")
    monkeypatch.setattr(module, "run", lambda *a, **k: pytest.fail("unexpected model invocation"))
    with pytest.raises(ValueError):
        module.execute(package, authority, root=tmp_path)
    assert not (tmp_path / "schedule-execution").exists()
    assert not (tmp_path / "runs").exists()


def test_real_runner_preserves_wire_and_schedule_and_refuses_second_run(
    quality, tmp_path, monkeypatch
):
    module, package, authority = quality
    bodies = []
    transport = Transport(
        [completion(content="Control answer"), completion(content="Tools answer")]
    )

    def capture(url, body, timeout):
        bodies.append(body)
        return transport(url, body, timeout)

    monkeypatch.setattr(module, "run", lambda *a, **k: loop.run(*a, **k, transport=capture))
    result = module.execute(package, authority, root=tmp_path)
    assert result["status"] == "executed_awaiting_quality_evaluation"
    assert [item["mode"] for item in result["attempts"]] == ["control", "tools"]
    assert result["unmeasured"] == result["incomplete_attempts"] == []
    assert bodies == [
        (tmp_path / f"freeze/{mode}-invoice.json").read_bytes() for mode in ("control", "tools")
    ]
    events = [
        json.loads(line)
        for line in (tmp_path / "schedule-execution/events.jsonl").read_text().splitlines()
    ]
    assert [item["event"] for item in events] == ["attempt_started", "attempt_finished"] * 2
    with pytest.raises(FileExistsError):
        module.execute(package, authority, root=tmp_path)
    assert len(transport.requests) == 2


@pytest.mark.parametrize("termination", ["invalid_usage", "transport_failed", "http_error"])
def test_local_failure_continues_but_transport_stops(quality, tmp_path, monkeypatch, termination):
    module, package, authority = quality
    calls = []

    def invoke(frozen, task, output, authorization, *, mode):
        calls.append(mode)
        output.mkdir(parents=True)
        result = {"termination": termination}
        loop.write_json(output / "result.json", result)
        return result

    monkeypatch.setattr(module, "run", invoke)
    result = module.execute(package, authority, root=tmp_path)
    if termination == "invalid_usage":
        assert calls == ["control", "tools"]
        assert result["unmeasured"] == []
    else:
        assert calls == ["control"]
        assert result["status"] == "stopped_transport"
        assert [item["attempt"] for item in result["unmeasured"]] == [2]


def test_interruption_retains_claim_and_never_repeats_attempt(quality, tmp_path, monkeypatch):
    module, package, authority = quality

    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(module, "run", interrupt)
    with pytest.raises(KeyboardInterrupt):
        module.execute(package, authority, root=tmp_path)
    result = module.load(tmp_path / "schedule-execution/summary.json")
    assert result["status"] == "interrupted"
    assert result["incomplete_attempts"] == [1]
    assert [item["attempt"] for item in result["unmeasured"]] == [2]
    with pytest.raises(FileExistsError):
        module.execute(package, authority, root=tmp_path)


@pytest.mark.parametrize("existing", ["schedule-execution", "runs/02-invoice-tools"])
def test_existing_attempt_including_later_cell_prevents_start(
    quality, tmp_path, monkeypatch, existing
):
    module, package, authority = quality
    (tmp_path / existing).mkdir(parents=True)
    monkeypatch.setattr(module, "run", lambda *a, **k: pytest.fail("unexpected model invocation"))
    with pytest.raises(FileExistsError):
        module.execute(package, authority, root=tmp_path)


def test_authorization_is_required_and_never_created(quality, tmp_path):
    module, package, authority = quality
    authority.write_text("{}")
    with pytest.raises(ValueError, match="authorization"):
        module.execute(package, authority, root=tmp_path)
    authority.unlink()
    with pytest.raises(FileNotFoundError):
        module.execute(package, authority, root=tmp_path)
    assert not authority.exists()
    assert not (tmp_path / "schedule-execution").exists()


@pytest.mark.parametrize("violation", ["duplicate", "reordered", "output", "limit", "reuse"])
def test_schedule_semantics_reject_scope_changes(quality, tmp_path, violation):
    module, package, _ = quality
    schedule = module.load(package / "schedule.json")
    tasks = module.load(package / "tasks.json")
    manifest = module.load(tmp_path / "freeze/freeze.json")
    if violation == "duplicate":
        schedule.append(schedule[0])
    elif violation == "reordered":
        schedule.reverse()
    elif violation == "output":
        schedule[0]["output"] = "../another-experiment"
    elif violation == "limit":
        schedule[0]["max_http_requests"] = 8
    else:
        manifest["tasks"][0]["configuration"]["reuse_read_context"] = True
    with pytest.raises(ValueError):
        module.validate_schedule(tasks, schedule, manifest)


@pytest.mark.parametrize("path", ["../escape", "C:/escape", "/escape", "a/../b", "a\\b", "a//b"])
def test_package_paths_cannot_escape_root(quality, tmp_path, path):
    module, _, _ = quality
    with pytest.raises(ValueError):
        module.contained(tmp_path, path)


def test_drift_between_attempts_stops_without_next_invocation(quality, tmp_path, monkeypatch):
    module, package, authority = quality
    calls = []

    def invoke(frozen, task, output, authorization, *, mode):
        calls.append(mode)
        output.mkdir(parents=True)
        result = {"termination": "completed"}
        loop.write_json(output / "result.json", result)
        (tmp_path / "implementation.py").write_text("# changed\n")
        return result

    monkeypatch.setattr(module, "run", invoke)
    with pytest.raises(ValueError):
        module.execute(package, authority, root=tmp_path)
    assert calls == ["control"]
    result = module.load(tmp_path / "schedule-execution/summary.json")
    assert result["status"] == "stopped_error"
    assert [item["attempt"] for item in result["unmeasured"]] == [2]


def test_second_pair_starts_with_tools(quality, tmp_path):
    module, package, _ = quality
    tasks = module.load(package / "tasks.json") + [{"task_id": "weather"}]
    manifest = module.load(tmp_path / "freeze/freeze.json")
    second = copy.deepcopy(manifest["tasks"][0])
    second["task_id"] = "weather"
    manifest["tasks"].append(second)
    schedule = module.load(package / "schedule.json") + [
        {
            "attempt": 3,
            "task_id": "weather",
            "mode": "tools",
            "output": "runs/03-weather-tools",
            "max_http_requests": 8,
        },
        {
            "attempt": 4,
            "task_id": "weather",
            "mode": "control",
            "output": "runs/04-weather-control",
            "max_http_requests": 1,
        },
    ]
    module.validate_schedule(tasks, schedule, manifest)
    schedule[2], schedule[3] = schedule[3], schedule[2]
    with pytest.raises(ValueError):
        module.validate_schedule(tasks, schedule, manifest)


def test_redirected_output_parent_is_rejected(quality, tmp_path, monkeypatch):
    module, _, _ = quality
    monkeypatch.setattr(type(tmp_path), "is_junction", lambda path: path.name == "runs")
    with pytest.raises(ValueError, match="redirected"):
        module.contained(tmp_path, "runs/01-invoice-control")


def test_unexpected_failure_keeps_summary_without_exception_payload(quality, tmp_path, monkeypatch):
    module, package, authority = quality

    def fail(*args, **kwargs):
        raise RuntimeError("private source or transport content")

    monkeypatch.setattr(module, "run", fail)
    with pytest.raises(RuntimeError):
        module.execute(package, authority, root=tmp_path)
    summary = tmp_path / "schedule-execution/summary.json"
    assert "private source" not in summary.read_text()
    assert module.load(summary)["error_type"] == "RuntimeError"
    assert module.load(summary)["incomplete_attempts"] == [1]
