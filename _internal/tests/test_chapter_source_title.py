import hashlib
import sqlite3
import json

from abook.webui import book_edits, listen_view, packages, store
from tests.test_webui_listen_and_sync import make_project


def test_project_source_title_survives_rename_revert_and_reopen_without_audio_changes(tmp_path):
    project = make_project(tmp_path)
    audio = store.chapter_audio_paths(project)[1]
    checksum = hashlib.sha256(audio.read_bytes()).hexdigest()
    with sqlite3.connect(project / store.DB_NAME) as connection:
        original = connection.execute("SELECT title FROM chapters WHERE id=1").fetchone()[0]
    store.set_chapter_title(project, 1, "Renamed chapter", "")
    chapter = listen_view.chapters(project)[0]
    assert chapter["sourceTitle"] == original
    assert chapter["fullTitle"] == "Renamed chapter"
    store.set_chapter_title(project, 1, None)
    assert listen_view.chapters(project)[0]["sourceTitle"] == original
    assert hashlib.sha256(audio.read_bytes()).hexdigest() == checksum


def test_packaged_chapter_keeps_its_source_title_after_reopen(tmp_path):
    original = {"id": 1, "title": "Chapter 1", "subtitle": "Opening", "fullTitle": "Chapter 1 - Opening"}
    (tmp_path / packages.MANIFEST).write_text(json.dumps({"title": "Example", "chapters": [original]}), encoding="utf-8")
    edits = book_edits.empty()
    edits["chapters"] = {"1": {"title": "My title", "subtitle": ""}}
    (tmp_path / book_edits.EDITS_FILE).write_text(json.dumps(edits), encoding="utf-8")
    renamed = packages.edited_manifest(tmp_path)["chapters"][0]
    assert renamed["sourceTitle"] == original["fullTitle"]
    assert renamed["title"] == "My title"
    assert original["title"] == "Chapter 1"
    assert packages.manifest(tmp_path)["chapters"][0] == original
