"""Host overrides keep the full audit while only audible deltas cause retries."""
from copy import deepcopy

import pytest

from abook import analysis as a, database as d
from abook.io_utils import sha256_text
from test_analysis_required import analysis_item, director_critic_payload
from test_analysis_replay import FakeOllama, _analyzer, critic_settings


def _rows():
    return [dict(id=i + 1, stable_id=f"override-{i}", chapter_id=1, seq=i,
                 paragraph_index=0, text=text, text_sha256=sha256_text(text), kind_hint=kind)
            for i, (text, kind) in enumerate([
                ("Cô đặt chiếc hộp lên bàn.", "narration"),
                ("‘Mình nên kiểm lại lần nữa.’", "thought"),
            ])]


@pytest.mark.parametrize("affect_blocks", [False, True])
@pytest.mark.parametrize("audible_delta", [False, True])
def test_kind_override_filters_the_decision_without_erasing_unresolved_deltas(monkeypatch, affect_blocks, audible_delta):
    monkeypatch.setattr(d, "AFFECT_CUE_DISAGREEMENT_BLOCKS", affect_blocks)
    rows = _rows()
    group = rows[:1]
    context = a._original_neighbor_context(rows)
    stable_id = group[0]["stable_id"]
    validated = {stable_id: analysis_item(stable_id)}
    candidates = a._director_candidate_rows(group, validated, original_context=context)
    candidate_hash = a._director_candidate_hash(candidates)
    changes = {"kind": "thought", "intensity": 1}
    if audible_delta:
        changes["pace"] = "fast"
    payload, _ = director_critic_payload(group, validated, corrections={0: changes},
                                        candidate_rows=candidates, candidate_hash=candidate_hash)
    issues, evidence = a._adjudicate_director_critic(group, validated, payload,
                                                    candidate_hash=candidate_hash, original_context=context)
    item = evidence["segments"][0]
    unresolved = ["intensity:0->1"] + (["pace:normal->fast"] if audible_delta else [])
    assert item["host_source_kind_override"]["unresolved_field_deltas"] == unresolved
    assert item["effective_accept"] is (not affect_blocks and not audible_delta)
    assert bool(issues) is (affect_blocks or audible_delta)


def test_overridden_kind_with_inaudible_remainder_commits_and_reopens_without_retry(tmp_path, monkeypatch):
    db = d.ProjectDB(tmp_path / "project.sqlite3")
    db.initialize_book(title="Override test", project_root=tmp_path, settings={},
                       settings_hash="settings", input_manifest_hash="manifest")
    chapter = db.ensure_chapters([dict(chapter_index=1, title="One", input_path=tmp_path / "one.txt",
                                      input_sha256="source", input_size=1, output_mp3=tmp_path / "one.mp3")])[0]
    rows = _rows()
    for row in rows:
        row.pop("id")
        row.pop("chapter_id")
    db.replace_chapter_segments(chapter, rows)
    settings = critic_settings()
    log = []
    analyzer = _analyzer(db, settings, FakeOllama(), log)
    calls = []

    def generate(group, **_kwargs):
        calls.append(tuple(row["stable_id"] for row in group))
        return {"segments": [{**analysis_item(row["stable_id"]), "kind": row["kind_hint"]} for row in group],
                "pronunciations": []}

    def criticize(group, validated, **kwargs):
        return director_critic_payload(group, deepcopy(validated), corrections={0: {"kind": "thought", "intensity": 1}},
                                       candidate_rows=kwargs["candidate_rows"], candidate_hash=kwargs["candidate_hash"])

    monkeypatch.setattr(analyzer, "_request", generate)
    monkeypatch.setattr(analyzer, "_request_director_critic", criticize)
    analyzer.analyze_all(lambda: False)
    assert len(calls) == 1
    reopened = d.ProjectDB(db.path)
    assert [row["kind"] for row in reopened.list_segments()] == ["narration", "thought"]
    assert all(row["status"] == "analyzed" for row in reopened.list_segments())
    assert reopened.analysis_state()["queue"] == []
