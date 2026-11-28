"""High-quality analysis completes with one generator request per valid batch."""
from collections import Counter

import pytest

from abook.config import build_settings
from abook.database import ProjectDB
from abook.io_utils import sha256_text
from test_analysis_replay import FakeOllama, _analyzer
from test_analysis_required import analysis_item


def _project(tmp_path, texts):
    db = ProjectDB(tmp_path / "project.sqlite3")
    db.initialize_book(title="Test chapter", project_root=tmp_path, settings={},
                       settings_hash="settings", input_manifest_hash="manifest")
    chapter_id = db.ensure_chapters([{
        "chapter_index": 1, "title": "One", "input_path": tmp_path / "one.txt",
        "input_sha256": "source", "input_size": 1, "output_mp3": tmp_path / "one.mp3",
    }])[0]
    db.replace_chapter_segments(chapter_id, [{
        "stable_id": f"speed4_s{index}", "seq": index, "paragraph_index": index,
        "text": text, "text_sha256": sha256_text(text), "kind_hint": "narration",
    } for index, text in enumerate(texts)])
    return db


@pytest.mark.parametrize("critic_enabled", [False, True])
def test_complete_chapter_uses_only_the_requested_llm_passes(tmp_path, critic_enabled):
    settings = build_settings(overrides={"analysis": {
        "director_critic_enabled": critic_enabled,
        "director_critic_required": critic_enabled,
    }}) if critic_enabled else build_settings()
    db = _project(tmp_path, [f"Chiếc hộp số {index} nằm trên bàn gỗ." for index in range(11)])
    ollama = FakeOllama()
    log = []
    analyzer = _analyzer(db, settings, ollama, log)
    analyzer.analyze_all(lambda: False)

    roles = Counter(ollama.roles[request] for request in ollama.completed)
    assert roles == ({"generator": 3, "director_critic": 3} if critic_enabled else {"generator": 3})
    reopened = ProjectDB(db.path)
    rows = reopened.list_segments()
    assert len(rows) == 11
    assert all(row["status"] == "analyzed" for row in rows)
    assert all(row["speaker"] == "NARRATOR" and row["confidence"] >= 0.65 for row in rows)
    state = reopened.analysis_state()
    assert state["queue"] == []
    assert state["committed_batches"] == 3
    with reopened.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM analysis_critic_attempts").fetchone()[0] == (3 if critic_enabled else 0)
        assert conn.execute("SELECT COUNT(*) FROM analysis_candidates").fetchone()[0] == (3 if critic_enabled else 0)
    before = list(ollama.completed)
    _analyzer(reopened, settings, ollama, []).analyze_all(lambda: False)
    assert ollama.completed == before


@pytest.mark.parametrize("failure", ["confidence", "host", "schema"])
def test_high_quality_without_critic_keeps_generator_gates(tmp_path, monkeypatch, failure):
    settings = build_settings(overrides={"analysis": {"max_retries": 1}})
    text = "Lan nhớ lại vẫn đang tim đập chân run." if failure == "host" else "Chiếc hộp nằm trên bàn gỗ."
    db = _project(tmp_path, [text])
    ollama = FakeOllama()
    analyzer = _analyzer(db, settings, ollama, [])
    def invalid(group, **_kwargs):
        item = analysis_item(group[0]["stable_id"])
        if failure == "confidence":
            item["confidence"] = 0.2
        elif failure == "schema":
            item["id"] = "foreign-id"
        return {"segments": [item]}

    monkeypatch.setattr(analyzer, "_request", invalid)
    monkeypatch.setattr(analyzer, "_request_director_critic", lambda *a, **k: pytest.fail("critic is disabled"))
    monkeypatch.setattr("abook.analysis.time.sleep", lambda _seconds: None)
    with pytest.raises(RuntimeError):
        analyzer.analyze_all(lambda: False)
    assert all(row["status"] == "pending" for row in db.list_segments())
