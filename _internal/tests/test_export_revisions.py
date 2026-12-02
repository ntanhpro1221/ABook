from pathlib import Path

import json
import hashlib
import pytest

from abook.webui import export, export_jobs, store
from tests.test_webui_listen_and_sync import make_project


def test_export_history_survives_restart_and_retake_same_size(tmp_path):
    project = make_project(tmp_path)
    snapshot = export_jobs.audio_snapshot(project)
    export_jobs.remember_export(project, "m4b", "D:/out/book.m4b", snapshot)
    assert export_jobs.export_history(project)[0]["changed"] == []
    audio = store.chapter_audio_paths(project)[1]
    data = audio.read_bytes()
    audio.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    history = export_jobs.export_history(project)
    assert history[0]["changed"] == [1]
    assert history[0]["kind"] == "m4b"
    assert history[0]["target"] == "D:/out/book.m4b"
    # Một bản mới không làm mất cảnh báo của file cũ bạn đã chép/gửi.
    export_jobs.remember_export(project, "m4b", "D:/out/new.m4b", export_jobs.audio_snapshot(project))
    assert [item["changed"] for item in export_jobs.export_history(project)] == [[1], []]


def test_mp3_only_selected_chapters_keep_their_original_number(tmp_path, monkeypatch):
    import sqlite3
    project = make_project(tmp_path)
    audio = project / "output/chapters/00002_646.mp3"
    audio.write_bytes(b"audio-two")
    with sqlite3.connect(project / "project.sqlite3") as db:
        db.execute("UPDATE chapters SET status='completed',output_mp3=? WHERE id=2", (str(audio),))
        db.execute("UPDATE segments SET status='verified',wav_duration=2 WHERE chapter_id=2")
    calls = []
    def write(_ffmpeg, source, final, _cover, **kwargs):
        calls.append((source, final.name, kwargs["number"], kwargs["total"]))
        final.write_bytes(source.read_bytes())
    monkeypatch.setattr(export, "write_chapter", write)
    monkeypatch.setattr(export, "ffmpeg_executable", lambda: "unused")
    monkeypatch.setattr(export.mp3, "duration_ms", lambda _: 1000)
    result = export.export_book(project, tmp_path / "out", chapter_ids=[2])
    assert result["files"] == 1
    assert calls[0][0] == audio
    assert calls[0][2:] == (2, 2)
    assert export_jobs.export_history(project)[0]["changed"] == []
    assert set(export_jobs.export_history(project)[0]["chapters"]) == {"2"}


def test_newly_ready_chapters_are_changed_but_an_intentional_subset_is_not(tmp_path, monkeypatch):
    current = {"1": "a" * 64}
    monkeypatch.setattr(export_jobs, "audio_snapshot", lambda _: dict(current))
    artifacts = {}
    for key in ("1", "2"):
        (tmp_path / f"{key}.mp3").write_bytes(key.encode())
        artifacts[key] = {"file": f"{key}.mp3", "sha256": hashlib.sha256(key.encode()).hexdigest()}
    export_jobs.remember_export(tmp_path, "mp3", str(tmp_path), current, artifacts={"1": artifacts["1"]})
    current["2"] = "b" * 64
    assert export_jobs.export_history(tmp_path)[0]["changed"] == [2]
    export_jobs.remember_export(tmp_path, "mp3", str(tmp_path), {"2": current["2"]}, known_chapters=list(current), artifacts={"2": artifacts["2"]})
    assert export_jobs.export_history(tmp_path)[0]["changed"] == []
    current["3"] = "c" * 64
    assert export_jobs.export_history(tmp_path)[0]["changed"] == [3]


@pytest.mark.parametrize("damage", ["missing", "same-size", "missing-artifacts", "escape", "network"])
def test_mp3_is_unchanged_only_with_a_valid_destination_receipt(tmp_path, monkeypatch, damage):
    source = {"1": "a" * 64}
    monkeypatch.setattr(export_jobs, "audio_snapshot", lambda _: source)
    target = tmp_path / "1.mp3"
    target.write_bytes(b"audio")
    artifact = {"1": {"file": target.name, "sha256": hashlib.sha256(b"audio").hexdigest()}}
    export_jobs.remember_export(tmp_path, "mp3", str(tmp_path), source, artifacts=artifact)
    assert export_jobs.export_history(tmp_path)[0]["changed"] == []
    if damage == "missing":
        target.rename(tmp_path / "moved.mp3")
    elif damage == "same-size":
        target.write_bytes(b"other")
    else:
        records = json.loads((tmp_path / export_jobs.HISTORY).read_text(encoding="utf-8"))
        if damage == "missing-artifacts":
            records[0].pop("artifacts")
        elif damage == "escape":
            records[0]["artifacts"]["1"]["file"] = "../1.mp3"
        else:
            records[0]["target"] = "//unavailable-server/share"
        (tmp_path / export_jobs.HISTORY).write_text(json.dumps(records), encoding="utf-8")
    assert export_jobs.export_history(tmp_path)[0]["changed"] == [1]


@pytest.mark.parametrize("contents", ['{', '{}', '[null]', '[{"kind":"mp3","target":"out","chapters":{"bad":"sha"}}]'])
def test_damaged_receipts_do_not_block_a_full_export(tmp_path, contents):
    (tmp_path / export_jobs.HISTORY).write_text(contents, encoding="utf-8")
    assert export_jobs.export_history(tmp_path) == []
    export_jobs.remember_export(tmp_path, "mp3", "new", {"1": "a" * 64})
    assert json.loads((tmp_path / export_jobs.HISTORY).read_text(encoding="utf-8"))[0]["target"] == "new"


def test_receipt_without_artifacts_and_invalid_checksum_never_hide_new_audio(tmp_path, monkeypatch):
    (tmp_path / export_jobs.HISTORY).write_text(json.dumps([
        {"kind": "mp3", "target": "out", "chapters": {"1": "invalid"}}
    ]), encoding="utf-8")
    monkeypatch.setattr(export_jobs, "audio_snapshot", lambda _: {"1": "a" * 64, "2": "b" * 64})
    assert export_jobs.export_history(tmp_path)[0]["changed"] == [1, 2]
