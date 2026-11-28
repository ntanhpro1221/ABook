"""Model registry selection and the real generator path with a fake Ollama."""
import hashlib
import json
from copy import deepcopy
from dataclasses import replace

import pytest
from test_analysis_prompt_layout import SourceDB, source_rows
from test_analysis_required import FakeDB, FakeResponse
from test_schemab_codec import EXAMPLES, FIXTURES

from abook import analysis as a
from abook import schemab_codec as b
from abook.config import build_settings
from abook.webui.studio_setup import PUBLISHED_MODELS
from tests.fresh_slot_fakes import PrimeResponse, is_fresh_slot_prime

MODEL = "abook-analyzer:v5"


def mark_b(monkeypatch):
    monkeypatch.setitem(PUBLISHED_MODELS, MODEL, replace(PUBLISHED_MODELS[MODEL], analysis_output_schema="B"))


def analyzer_for(monkeypatch, db=None):
    analyzer = a.OllamaBookAnalyzer(build_settings(), db or SourceDB(), lambda _: None)
    monkeypatch.setattr(analyzer, "_verify_locked_model_digest", lambda _: None)
    return analyzer


def test_v5_request_matches_baseline_bytes(monkeypatch):
    analyzer = analyzer_for(monkeypatch)
    sent = []
    monkeypatch.setattr(analyzer, "_stream_json_response", lambda request, **kwargs: sent.append(request) or {})
    rows = source_rows()
    analyzer._request(rows, original_context=a._original_neighbor_context(rows))
    request_bytes = (json.dumps(sent[0], ensure_ascii=False) + "\n").encode("utf-8")
    assert hashlib.sha256(request_bytes).hexdigest() == (FIXTURES / "v5_request.sha256").read_text("utf-8").strip()
    assert analyzer.analysis_policy_fingerprint == (FIXTURES / "v5_fingerprint.txt").read_text("utf-8").strip()


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda ex: ex["name"])
def test_v5_response_stays_the_same_object_and_bytes_except_existing_id_mapping(monkeypatch, example):
    analyzer = analyzer_for(monkeypatch)
    payload = deepcopy(example["v5"])
    expected = deepcopy(payload)
    rows = source_rows()[:len(payload["segments"])]
    for row, item in zip(rows, expected["segments"]):
        item["id"] = row["stable_id"]
    monkeypatch.setattr(analyzer, "_stream_json_response", lambda *args, **kwargs: payload)
    result = analyzer._request(rows)
    assert result is payload
    assert json.dumps(result, ensure_ascii=False).encode() == json.dumps(expected, ensure_ascii=False).encode()


class Ollama:
    def __init__(self, payloads):
        self.payloads = iter(payloads)
        self.requests = []
        self.primes = []

    def post(self, _url, *, json, **kwargs):
        if is_fresh_slot_prime(json):
            self.primes.append(json)
            return PrimeResponse()
        self.requests.append(deepcopy(json))
        return FakeResponse(next(self.payloads))


def test_b_model_uses_compact_format_prompt_then_v5_validation(monkeypatch):
    mark_b(monkeypatch)
    analyzer = analyzer_for(monkeypatch)
    rows = source_rows()
    response = {"s": [{"i": i, "k": "narration"} for i in range(len(rows))]}
    fake = Ollama([response])
    analyzer.session = fake
    result = analyzer._request(rows)
    request = fake.requests[0]
    assert request["system"] == a.SYSTEM_PROMPT + "\n" + b.PROMPT
    assert set(request["format"]["properties"]) == {"s", "p"}
    assert fake.primes
    assert [item["id"] for item in result["segments"]] == [row["stable_id"] for row in rows]
    validated = a._validate(rows, result)
    assert len(validated) == len(rows)
    assert all(item["intensity"] == 0 and item["confidence"] == 0.9 for item in validated.values())


def test_b_decoding_failure_uses_the_normal_batch_retry(monkeypatch):
    mark_b(monkeypatch)
    db = FakeDB()
    db.rows = source_rows()[:1]
    db.rows[0]["speaker"] = None
    analyzer = analyzer_for(monkeypatch, db)
    analyzer._model_digest = "sha256:fake"
    logs = []
    analyzer.log = logs.append
    monkeypatch.setattr(analyzer, "ensure_available", lambda: True)
    monkeypatch.setattr(a.time, "sleep", lambda _: None)
    analyzer.session = Ollama([{"s": [{"i": 0, "k": "narration", "c": 0.9}]},
                              {"s": [{"i": 0, "k": "narration"}]}])
    analyzer.analyze_all(lambda: False)
    assert len(analyzer.session.requests) == 2
    assert any("Schema B" in line and "unknown keys" in line for line in logs)
    assert len(db.updated) == 1 and db.updated[0][1]["confidence"] == 0.9


def test_b_missing_trailing_id_is_an_error_before_existing_validation(monkeypatch):
    mark_b(monkeypatch)
    analyzer = analyzer_for(monkeypatch)
    analyzer.session = Ollama([{"s": [{"i": 0, "k": "narration"}]}])
    with pytest.raises(b.SchemaBError, match="segment count"):
        analyzer._request(source_rows())


@pytest.mark.parametrize("wire_format", ["v5", "B"])
def test_invalid_model_answers_exhaust_retries_and_report_failure(monkeypatch, wire_format):
    if wire_format == "B":
        mark_b(monkeypatch)
    db = FakeDB()
    db.rows[0].update(text="…", seq=1, paragraph_index=1)
    analyzer = analyzer_for(monkeypatch, db)
    analyzer._model_digest = "sha256:fake"
    monkeypatch.setattr(analyzer, "ensure_available", lambda: True)
    monkeypatch.setattr(a.time, "sleep", lambda _: None)

    class InvalidJSON:
        def raise_for_status(self):
            pass

        def iter_lines(self, decode_unicode=False):
            yield json.dumps({"response": "{", "done": True})

        def close(self):
            pass

    class InvalidOllama(Ollama):
        def post(self, url, *, json, **kwargs):
            if wire_format == "B" or is_fresh_slot_prime(json):
                return super().post(url, json=json, **kwargs)
            self.requests.append(deepcopy(json))
            return InvalidJSON()

    retries = int(analyzer.settings["max_retries"])
    analyzer.session = InvalidOllama([{"s": [{"i": 0, "k": "dialogue"}]}] * retries)
    with pytest.raises(RuntimeError):
        analyzer.analyze_all(lambda: False)
    assert len(analyzer.session.requests) == retries
    assert not db.updated


def test_registry_selection_and_fingerprint_are_external_to_response(monkeypatch):
    settings = build_settings()["analysis"]
    before = a._analysis_policy_fingerprint(settings, None)
    assert a._generator_output_format(MODEL) == "v5"
    assert a._generator_output_format("unregistered:model") == "v5"
    mark_b(monkeypatch)
    assert a._generator_output_format(MODEL) == "B"
    assert a._analysis_policy_fingerprint(settings, None) != before
    with pytest.raises(ValueError, match="Unsupported"):
        replace(PUBLISHED_MODELS[MODEL], analysis_output_schema="unsupported")


def test_b_codec_and_model_registry_are_in_both_quality_hashes():
    from abook.quality_policy import ANALYSIS_CASTING_IMPLEMENTATION_FILES, QUALITY_IMPLEMENTATION_FILES
    for filename in ("schemab_codec.py", "webui/studio_setup.py"):
        assert filename in QUALITY_IMPLEMENTATION_FILES
        assert filename in ANALYSIS_CASTING_IMPLEMENTATION_FILES


@pytest.mark.parametrize("schema,no_critic", [("B", False), ("v5", True), ("v5", False)])
def test_critic_capability_resolves_enabled_and_required_settings(monkeypatch, schema, no_critic):
    from abook.config import validate_settings
    entry = replace(PUBLISHED_MODELS[MODEL], analysis_output_schema=schema,
                    director_critic_supported=not no_critic)
    monkeypatch.setitem(PUBLISHED_MODELS, MODEL, entry)
    settings = build_settings(overrides={"analysis": {
        "director_critic_enabled": True, "director_critic_required": True}})
    supported = schema == "v5" and not no_critic
    assert settings["analysis"]["director_critic_enabled"] is supported
    assert settings["analysis"]["director_critic_required"] is supported
    settings["analysis"].update(director_critic_enabled=False, director_critic_required=True)
    if supported:
        with pytest.raises(ValueError, match="Required analysis director critic"):
            validate_settings(settings)
    else:
        validate_settings(settings)
        assert settings["analysis"]["director_critic_required"] is False


@pytest.mark.parametrize("schema", ["B", "v5"])
def test_no_critic_model_never_sends_critic_even_with_both_settings_enabled(monkeypatch, schema):
    monkeypatch.setitem(PUBLISHED_MODELS, MODEL, replace(
        PUBLISHED_MODELS[MODEL], analysis_output_schema=schema, director_critic_supported=False))
    settings = build_settings()
    settings["analysis"].update(director_critic_enabled=True, director_critic_required=True)
    db = FakeDB()
    db.rows = source_rows()[:1]
    db.rows[0]["speaker"] = None
    logs = []
    analyzer = a.OllamaBookAnalyzer(settings, db, logs.append)
    monkeypatch.setattr(analyzer, "_verify_locked_model_digest", lambda _: None)
    monkeypatch.setattr(analyzer, "ensure_available", lambda: True)
    monkeypatch.setattr(analyzer, "_request_director_critic", lambda *args, **kwargs: pytest.fail("critic requested"))
    analyzer._model_digest = "sha256:fake"
    compact = {"s": [{"i": 0, "k": "narration"}]}
    analyzer.session = Ollama([compact if schema == "B" else b.decode(compact)])
    analyzer.analyze_all(lambda: False)
    assert len(analyzer.session.requests) == 1 and len(db.updated) == 1
    assert analyzer.settings["director_critic_enabled"] is False
    assert analyzer.settings["director_critic_required"] is False
    assert any("chưa được huấn luyện" in line for line in logs)
    assert settings["analysis"]["director_critic_required"] is True


def test_unmarked_v5_still_calls_opted_in_critic(monkeypatch):
    from test_analysis_required import director_critic_payload

    settings = build_settings(overrides={"analysis": {
        "director_critic_enabled": True, "director_critic_required": True}})
    settings["quality_profile"] = "balanced"  # Exercise the existing non-ledger critic path.
    db = FakeDB()
    db.rows = source_rows()[:1]
    db.rows[0]["speaker"] = None
    analyzer = a.OllamaBookAnalyzer(settings, db, lambda _: None)
    analyzer._model_digest = "sha256:fake"
    monkeypatch.setattr(analyzer, "_verify_locked_model_digest", lambda _: None)
    monkeypatch.setattr(analyzer, "ensure_available", lambda: True)
    calls = []

    def critic(group, validated, **kwargs):
        calls.append(kwargs)
        return director_critic_payload(group, validated, candidate_rows=kwargs["candidate_rows"],
                                       candidate_hash=kwargs["candidate_hash"])

    monkeypatch.setattr(analyzer, "_request_director_critic", critic)
    analyzer.session = Ollama([b.decode({"s": [{"i": 0, "k": "narration"}]})])
    analyzer.analyze_all(lambda: False)
    assert len(calls) == len(db.updated) == 1


@pytest.mark.parametrize("size", [1, 3])
def test_v5_critic_request_matches_pre_schema_baseline_bytes(monkeypatch, size):
    settings = build_settings(overrides={"analysis": {
        "director_critic_enabled": True, "director_critic_required": True}})
    analyzer = a.OllamaBookAnalyzer(settings, SourceDB(), lambda _: None)
    analyzer._model_digest = "sha256:fake"
    monkeypatch.setattr(analyzer, "_verify_locked_model_digest", lambda _: None)
    sent = []
    monkeypatch.setattr(analyzer, "_stream_json_response", lambda request, **kwargs: sent.append(request) or {})
    rows = source_rows()[:size]
    target = b.decode({"s": [{"i": i, "k": "narration"} for i in range(size)]})
    for row, item in zip(rows, target["segments"]):
        item["id"] = row["stable_id"]
    validated = a._validate(rows, target)
    analyzer._request_director_critic(rows, validated, original_context=a._original_neighbor_context(rows))
    snapshots = json.loads((FIXTURES / "v5_critic_requests.sha256.json").read_text("utf-8"))
    request_bytes = (json.dumps(sent[0], ensure_ascii=False) + "\n").encode("utf-8")
    assert hashlib.sha256(request_bytes).hexdigest() == snapshots[str(size)]


@pytest.mark.parametrize("enabled,required", [(True, True), (True, False), (False, True)])
def test_b_critic_settings_have_one_effective_policy(monkeypatch, enabled, required):
    from abook.config import settings_hash
    from abook.quality_policy import build_quality_policy

    mark_b(monkeypatch)
    off = build_settings()
    requested = build_settings(overrides={"analysis": {
        "director_critic_enabled": enabled, "director_critic_required": required}})
    assert settings_hash(requested) == settings_hash(off)
    assert build_quality_policy(requested) == build_quality_policy(off)
    assert a._analysis_policy_fingerprint(requested["analysis"], None) == a._analysis_policy_fingerprint(off["analysis"], None)


def test_critic_capability_changes_v5_policy_fingerprint(monkeypatch):
    settings = build_settings()["analysis"]
    supported = a._analysis_policy_fingerprint(settings, None)
    monkeypatch.setitem(PUBLISHED_MODELS, MODEL, replace(PUBLISHED_MODELS[MODEL], director_critic_supported=False))
    assert a._analysis_policy_fingerprint(settings, None) != supported


@pytest.mark.parametrize("profile", ["balanced", "high_quality"])
def test_b_disabled_critic_completes_with_production_database(monkeypatch, tmp_path, profile):
    from test_analysis_required import production_analysis_db

    mark_b(monkeypatch)
    settings = build_settings()
    settings["quality_profile"] = profile
    settings["analysis"].update(director_critic_enabled=True, director_critic_required=True)
    db = production_analysis_db(tmp_path)
    analyzer = a.OllamaBookAnalyzer(settings, db, lambda _: None)
    analyzer._model_digest = "sha256:fake"
    monkeypatch.setattr(analyzer, "ensure_available", lambda: True)
    monkeypatch.setattr(analyzer, "_verify_locked_model_digest", lambda _: None)
    monkeypatch.setattr(analyzer, "_request_director_critic", lambda *args, **kwargs: pytest.fail("critic requested"))
    analyzer.session = Ollama([{"s": [{"i": 0, "k": "narration"}]}])
    analyzer.analyze_all(lambda: False)
    assert len(analyzer.session.requests) == 1
    assert all(row["status"] != "pending" for row in db.list_segments())
    assert analyzer.settings["director_critic_enabled"] is False
    assert analyzer.settings["director_critic_required"] is False


def test_b_ledger_keeps_original_wire_bytes_and_replay_decodes_again(monkeypatch):
    mark_b(monkeypatch)

    class Ledger(SourceDB):
        def __init__(self):
            self.responses = {}

        def analysis_response(self, request_hash):
            return self.responses.get(request_hash)

        def record_analysis_response(self, **record):
            record["usage_json"] = json.dumps(record.pop("usage"))
            self.responses[record["request_hash"]] = record

        def event(self, *args):
            pass

    ledger = Ledger()
    analyzer = analyzer_for(monkeypatch, ledger)
    rows = source_rows()
    response = {"s": [{"i": i, "k": "narration"} for i in range(len(rows))]}
    analyzer.session = Ollama([response])
    first = analyzer._request(rows)
    stored = next(iter(ledger.responses.values()))
    assert json.loads(stored["raw_response"]) == response
    resumed = analyzer_for(monkeypatch, ledger)
    resumed.session = Ollama([])
    assert resumed._request(rows) == first
    assert resumed.session.requests == resumed.session.primes == []


def test_b_speaker_logprobs_use_original_wire_bytes_even_with_reordered_indices():
    from abook.speaker_logprobs import speaker_records
    raw = json.dumps({"s": [{"i": 1, "k": "dialogue", "s": "PersonB"},
                            {"i": 0, "k": "thought", "s": "PersonA"}]})
    tokens = [{"bytes": [value], "logprob": -0.1} for value in raw.encode()]
    payload = b.decode(json.loads(raw))
    records = speaker_records(raw, tokens, payload, schema_b=True)
    assert records["S001"]["speaker"] == "PersonA"
    assert records["S002"]["speaker"] == "PersonB"
    assert all(item["p_first"] > 0.8 for item in records.values())
