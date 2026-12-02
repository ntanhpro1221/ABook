"""B2 explicit tuple contracts and production requests with fictional answers."""
import hashlib
import json
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from abook import analysis as a, schemab_codec as b, schemab2_codec as c
from abook.config import build_settings
from abook.webui.studio_setup import PUBLISHED_MODELS
from test_schemab_codec import EXAMPLES, FIXTURES, canonical
from test_schemab_analysis import MODEL, Ollama, analyzer_for, mark_b
from test_analysis_prompt_layout import source_rows
from test_analysis_required import FakeDB


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda ex: ex["name"])
def test_examples_roundtrip_and_schema(example):
    wire = c.encode_b2(example["v5"])
    assert c.decode_b2(wire) == canonical(example["v5"])
    assert c.encode_b2(c.decode_b2(wire)) == wire
    schema = c.output_schema_b2(a._output_schema_for_batch([x["id"] for x in example["v5"]["segments"]]))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(wire)


N = [0, "narration", "neutral", 0, "normal", "normal"]
D = [0, "dialogue", "PersonA", "unknown", "unknown", "neutral", 0, "normal", "normal"]


@pytest.mark.parametrize("row", [None, {}, [], [0], N[:-1], N+[0], D[:-1], D+[0],
    *[[value, *N[1:]] for value in [-1, 1, True, 0.0, "0", None, []]],
    *[[0, value, *N[2:]] for value in ["other", [], None, 1]],
    *[[0, "dialogue", value, *D[3:]] for value in [None, 1, "", " ", "x"*121]],
    *[[*D[:index], value, *D[index+1:]] for index in [3, 4, 5, 7, 8] for value in ["invalid", [], None, 1]],
    *[[*N[:3], value, *N[4:]] for value in [-1, 4, True, 1.2, "1", None]]])
def test_each_invalid_slot_or_shape(row):
    with pytest.raises(c.SchemaBError):
        c.decode_b2({"s": [row]})


@pytest.mark.parametrize("doc", [None, [], {}, {"s": {}}, {"s": [], "x": 0},
    {"s": [], "p": {}}, {"s": [], "p": [None]}, {"s": [N, N]},
    {"s": [N, [2, *N[1:]]]}])
def test_each_invalid_root_or_id_coverage(doc):
    with pytest.raises(c.SchemaBError):
        c.decode_b2(doc)


@pytest.mark.parametrize("change", [{"u": ""}, {"f": ""}, {"u": "x"*161}, {"f": "x"*241},
    {"c": True}, {"c": -1}, {"c": 2}, {"c": float("nan")}, {"c": float("inf")},
    {"c": "0.9"}, {"reason": ""}, {"x": 1}])
def test_each_pronunciation_error(change):
    with pytest.raises(c.SchemaBError):
        c.decode_b2({"s": [], "p": [{"u": "Placeholder", "f": "…", "c": 0.9, **change}]})


@pytest.mark.parametrize("key", ["u", "f", "c"])
def test_each_missing_pronunciation_field(key):
    pron = {"u": "Placeholder", "f": "…", "c": 0.9}
    del pron[key]
    with pytest.raises(c.SchemaBError):
        c.decode_b2({"s": [], "p": [pron]})


def test_count_and_reordered_ids():
    with pytest.raises(c.SchemaBError, match="segment count"):
        c.decode_b2({"s": [N]}, expected_count=2)
    assert [x["id"] for x in c.decode_b2({"s": [[1, *D[1:]], N]})["segments"]] == ["S001", "S002"]


def test_schema_preserves_per_id_kind_emotion_and_limits():
    v5 = a._output_schema_for_batch(["S001", "S002"], hard_emotions_by_id={"S001": ("afraid",)},
                                    hard_kinds_by_id={"S002": ("thought",)})
    original = deepcopy(v5)
    schema = c.output_schema_b2(v5)
    assert v5 == original
    for branch in schema["properties"]["s"]["items"]["oneOf"]:
        slots = branch["prefixItems"]
        assert "items" not in branch  # Ollama grammar rejects boolean schemas (29-11 HTTP 400)
        assert len(slots) == branch["minItems"] == branch["maxItems"]
        assert slots[0]["minimum"] == 0 and slots[0]["maximum"] == 1
        if slots[0]["enum"] == [0]:
            assert slots[2 if len(slots) == 6 else 5]["enum"] == ["afraid"]
        else:
            assert slots[1]["enum"] == ["thought"]
    with pytest.raises(Exception):
        Draft202012Validator(schema).validate({"s": [N, [1, *D[1:]]]})


def test_enums_come_from_analysis(monkeypatch):
    monkeypatch.setattr(a, "ALLOWED_EMOTIONS", {"probe"})
    assert c.decode_b2({"s": [[0, "narration", "probe", 0, "normal", "normal"]]})["segments"][0]["emotion"] == "probe"
    with pytest.raises(c.SchemaBError):
        c.decode_b2({"s": [N]})


def test_b_request_policy_and_codec_bytes_unchanged(monkeypatch):
    baseline = json.loads((FIXTURES / "b_baseline.json").read_text("utf-8"))
    mark_b(monkeypatch)
    analyzer = analyzer_for(monkeypatch)
    sent = []
    rows = source_rows()
    monkeypatch.setattr(analyzer, "_stream_json_response", lambda req, **kw: sent.append(req) or
                        {"s": [{"i": i, "k": "narration"} for i in range(len(rows))]})
    analyzer._request(rows, original_context=a._original_neighbor_context(rows))
    assert hashlib.sha256((json.dumps(sent[0], ensure_ascii=False)+'\n').encode()).hexdigest() == baseline["request"]
    assert analyzer.analysis_policy_fingerprint == baseline["fingerprint"]
    assert hashlib.sha256(Path(b.__file__).read_bytes()).hexdigest() == baseline["codec_file"]


def test_b2_fake_ollama_retry_and_forced_critic_off(monkeypatch):
    v5_policy = analyzer_for(monkeypatch).analysis_policy_fingerprint
    monkeypatch.setitem(PUBLISHED_MODELS, MODEL, replace(PUBLISHED_MODELS[MODEL], analysis_output_schema="B2"))
    settings = build_settings()
    settings["analysis"].update(director_critic_enabled=True, director_critic_required=True)
    db = FakeDB()
    db.rows = source_rows()[:1]
    db.rows[0]["speaker"] = None
    analyzer = a.OllamaBookAnalyzer(settings, db, lambda _: None)
    analyzer._model_digest = "sha256:fake"
    monkeypatch.setattr(analyzer, "_verify_locked_model_digest", lambda _: None)
    monkeypatch.setattr(analyzer, "ensure_available", lambda: True)
    monkeypatch.setattr(analyzer, "_request_director_critic", lambda *args, **kw: pytest.fail("critic requested"))
    monkeypatch.setattr(a.time, "sleep", lambda _: None)
    analyzer.session = Ollama([{"s": [N[:-1]]}, {"s": [N]}])
    analyzer.analyze_all(lambda: False)
    assert len(analyzer.session.requests) == 2 and len(db.updated) == 1
    assert db.updated[0][1]["confidence"] == 0.9
    request = analyzer.session.requests[-1]
    assert request["system"] == a.SYSTEM_PROMPT + "\n" + c.PROMPT_B2
    assert "items" not in request["format"]["properties"]["s"]["items"]["oneOf"][0]
    assert analyzer.settings["director_critic_enabled"] is analyzer.settings["director_critic_required"] is False
    assert analyzer.analysis_policy_fingerprint != v5_policy
    resolved = build_settings(overrides={"analysis": {"director_critic_enabled": True, "director_critic_required": True}})
    assert resolved["analysis"]["director_critic_enabled"] is resolved["analysis"]["director_critic_required"] is False


def test_b2_codec_is_in_both_hashes():
    from abook.quality_policy import QUALITY_IMPLEMENTATION_FILES, ANALYSIS_CASTING_IMPLEMENTATION_FILES
    assert "schemab2_codec.py" in QUALITY_IMPLEMENTATION_FILES
    assert "schemab2_codec.py" in ANALYSIS_CASTING_IMPLEMENTATION_FILES


def test_positional_speaker_logprobs_keep_reordered_unicode_byte_spans():
    from abook.speaker_logprobs import speaker_records
    wire = {"s": [[1, "thought", "Người thử", *D[3:]], N]}
    raw = json.dumps(wire, ensure_ascii=False, separators=(",", ":"))
    tokens = [{"bytes": [byte], "logprob": -0.1} for byte in raw.encode()]
    records = speaker_records(raw, tokens, c.decode_b2(wire), schema_b2=True)
    assert set(records) == {"S002"}
    assert records["S002"]["speaker"] == "Người thử"
