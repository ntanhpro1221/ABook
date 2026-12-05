"""A failed model deletion must retain its pin and measurement for a later retry."""
from pathlib import Path
import time

import pytest

from abook.webui import voice_module


@pytest.fixture
def installed(tmp_path: Path):
    core = voice_module.ModuleCore("test voice", "test-removal", frozenset(), lambda: False)
    core.configure(tmp_path, None, None)
    core.write_stamp({"pins": {"voice": "pinned", "other": "retained"},
                      "benchmark": {"voice": {"rtf": 0.25}, "other": {"rtf": 0.5}}})
    directory = tmp_path / "model"
    directory.mkdir()
    (directory / "weights.bin").write_bytes(b"test model")
    return core, directory


def test_a_brief_file_reader_conflict_is_retried_before_the_pin_is_forgotten(installed, monkeypatch):
    core, directory = installed
    original = voice_module.shutil.rmtree
    calls = []
    delays = []

    def remove(path, **kwargs):
        calls.append(path)
        if len(calls) == 1:
            raise PermissionError("model reader still holds a file")
        original(path, **kwargs)

    monkeypatch.setattr(voice_module.shutil, "rmtree", remove)
    monkeypatch.setattr(time, "sleep", delays.append)
    core.remove(directory, "voice", "voice")
    assert calls == [directory, directory] and delays == [voice_module.REMOVE_RETRY_DELAY_SECONDS]
    assert not directory.exists()
    assert core.pins() == {"other": "retained"} and core.benchmarks() == {"other": {"rtf": 0.5}}


def test_a_persistent_file_lock_reports_the_error_and_preserves_the_stamp(installed, monkeypatch):
    core, directory = installed
    before = core.read_stamp()
    calls = []
    delays = []
    error = PermissionError("model is still in use")

    def remove(path, **kwargs):
        calls.append(path)
        if not kwargs.get("ignore_errors"):
            raise error

    monkeypatch.setattr(voice_module.shutil, "rmtree", remove)
    monkeypatch.setattr(time, "sleep", delays.append)
    with pytest.raises(PermissionError) as caught:
        core.remove(directory, "voice", "voice")
    assert caught.value is error
    assert len(calls) == voice_module.REMOVE_RETRY_ATTEMPTS
    assert delays == [voice_module.REMOVE_RETRY_DELAY_SECONDS] * (voice_module.REMOVE_RETRY_ATTEMPTS - 1)
    assert directory.exists() and core.read_stamp() == before


def test_an_unrelated_filesystem_error_is_reported_without_forgetting_the_pin(installed, monkeypatch):
    core, directory = installed
    before = core.read_stamp()
    error = OSError("storage failure")

    def remove(path, **kwargs):
        if not kwargs.get("ignore_errors"):
            raise error

    monkeypatch.setattr(voice_module.shutil, "rmtree", remove)
    with pytest.raises(OSError) as caught:
        core.remove(directory, "voice", "voice")
    assert caught.value is error and core.read_stamp() == before


def test_removing_a_model_whose_directory_is_already_missing_is_idempotent(installed):
    core, directory = installed
    voice_module.shutil.rmtree(directory)
    core.remove(directory, "voice", "voice")
    assert core.pins() == {"other": "retained"} and core.benchmarks() == {"other": {"rtf": 0.5}}


def test_a_missing_child_does_not_hide_a_remaining_model_directory(installed, monkeypatch):
    core, directory = installed
    before = core.read_stamp()

    def remove(path, **kwargs):
        if not kwargs.get("ignore_errors"):
            raise FileNotFoundError("a child disappeared while deleting")

    monkeypatch.setattr(voice_module.shutil, "rmtree", remove)
    with pytest.raises(FileNotFoundError):
        core.remove(directory, "voice", "voice")
    assert directory.exists() and core.read_stamp() == before
