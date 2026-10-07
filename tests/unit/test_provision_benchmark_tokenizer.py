import hashlib
import io

import pytest

from scripts import provision_benchmark_tokenizer as script


def _download(monkeypatch, data=b"verified artifact"):
    monkeypatch.setattr(
        script.urllib.request, "urlopen", lambda *_args, **_kwargs: io.BytesIO(data)
    )
    monkeypatch.setattr(script, "_QWEN35_27B_TOKENIZER_SHA256", hashlib.sha256(data).hexdigest())
    return data


def test_publishes_exact_verified_bytes_and_removes_temporary_file(tmp_path, monkeypatch):
    data = _download(monkeypatch)
    target = tmp_path / "tokenizer.json"
    assert script.provision(target) == hashlib.sha256(data).hexdigest()
    assert target.read_bytes() == data
    assert list(tmp_path.iterdir()) == [target]


def test_existing_destination_refused_before_network(tmp_path, monkeypatch):
    target = tmp_path / "tokenizer.json"
    target.write_bytes(b"keep")

    def forbidden(*_args, **_kwargs):
        pytest.fail("must not download when destination is occupied")

    monkeypatch.setattr(script.urllib.request, "urlopen", forbidden)
    with pytest.raises(FileExistsError):
        script.provision(target)
    assert target.read_bytes() == b"keep"


@pytest.mark.parametrize("failure", ["digest", "oversized"])
def test_invalid_artifact_never_published(tmp_path, monkeypatch, failure):
    _download(monkeypatch)
    if failure == "digest":
        monkeypatch.setattr(script, "_QWEN35_27B_TOKENIZER_SHA256", "0" * 64)
    else:
        monkeypatch.setattr(script, "MAXIMUM_BYTES", 2)
    with pytest.raises(ValueError):
        script.provision(tmp_path / "tokenizer.json")
    assert not list(tmp_path.iterdir())


def test_destination_race_preserves_competing_file_and_cleans_temp(tmp_path, monkeypatch):
    _download(monkeypatch)
    original = script.os.link

    def raced(source, destination):
        destination.write_bytes(b"concurrent writer")
        original(source, destination)

    monkeypatch.setattr(script.os, "link", raced)
    target = tmp_path / "tokenizer.json"
    with pytest.raises(FileExistsError):
        script.provision(target)
    assert target.read_bytes() == b"concurrent writer"
    assert list(tmp_path.iterdir()) == [target]


def test_download_failure_does_not_leave_partial_artifact(tmp_path, monkeypatch):
    def unavailable(*_args, **_kwargs):
        raise OSError("private transport detail")

    monkeypatch.setattr(script.urllib.request, "urlopen", unavailable)
    with pytest.raises(OSError):
        script.provision(tmp_path / "tokenizer.json")
    assert not list(tmp_path.iterdir())
