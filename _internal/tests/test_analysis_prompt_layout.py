"""Offline checks for prompt fidelity, lossless references and context admission."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from abook import analysis as a, speaker_pass as sp
from abook.config import build_settings


class SourceDB:
    def list_characters(self):
        return []

    def list_segments(self, **kwargs):
        return []

    def list_chapters(self):
        return [{"id": 1, "chapter_index": 1, "title": "…"}]


def source_rows():
    return [dict(id=i, stable_id=f"r{i}", chapter_id=1, seq=i, paragraph_index=i,
                 kind_hint="narration", text="…" * i, text_sha256=a.sha256_text("…" * i), status="pending")
            for i in range(1, 4)]


def captured_request(monkeypatch, *, layout=False, feedback=None, known=None):
    settings = build_settings(overrides={"analysis": {"prompt_layout_v1": layout}})
    analyzer = a.OllamaBookAnalyzer(settings, SourceDB(), lambda _: None)
    if known is not None:
        monkeypatch.setattr(analyzer, "_known_summary", lambda: known)
    monkeypatch.setattr(analyzer, "_verify_locked_model_digest", lambda _: None)
    sent = []
    monkeypatch.setattr(analyzer, "_stream_json_response", lambda request, **kwargs: sent.append(request) or {})
    group = source_rows()
    context = a._original_neighbor_context(group)
    analyzer._request(group, original_context=context, validation_feedback=feedback)
    return analyzer, sent[0], group, context


def test_default_prompt_is_the_original_byte_layout(monkeypatch):
    analyzer, request, group, context = captured_request(monkeypatch)
    rows = [dict(id=f"S{i:03}", paragraph=i, hint="narration", previous_text=context[r["stable_id"]]["previous_text"],
                 text=r["text"], next_text=context[r["stable_id"]]["next_text"])
            for i, r in enumerate(group, 1)]
    expected = (
        "Các chương hiện tại: …\n\nNhân vật đã biết từ các phần trước:\n(Chưa có nhân vật đã biết)\n\n"
        "Các đoạn liên tiếp:\n" + json.dumps(rows, ensure_ascii=False, indent=2)
        + "\n\nRàng buộc confidence của profile high_quality bắt buộc: mọi đoạn nội "
        "dung không phải tiêu đề chương cấu trúc phải trả confidence tối thiểu "
        f"{analyzer.settings['low_confidence_threshold']:.2f}. Tiêu đề cấu trúc được host khóa "
        "confidence riêng sau khi lưu proposal thô để audit."
    )
    assert request["system"].encode() == a.SYSTEM_PROMPT.encode()
    assert request["prompt"].encode() == expected.encode()


def test_opt_in_preserves_all_source_context_and_schema(monkeypatch):
    _, baseline, _, _ = captured_request(monkeypatch)
    _, changed, _, _ = captured_request(monkeypatch, layout=True)
    original = json.JSONDecoder().raw_decode(baseline["prompt"].split("Các đoạn liên tiếp:\n", 1)[1])[0]
    compact = json.loads(changed["prompt"].split("Các đoạn liên tiếp:\n", 1)[1])
    lookup = {r["id"]: r["text"] for r in compact}
    restored = []
    for row in compact:
        row = dict(row)
        for key in ("previous_text", "next_text"):
            if key + "_ref" in row:
                row[key] = lookup[row.pop(key + "_ref")]
        restored.append(row)
    assert restored == original
    assert changed["format"] == baseline["format"]
    assert changed["system"] == baseline["system"]
    assert changed["options"] == baseline["options"]
    assert changed["prompt"].index("Ràng buộc confidence") < changed["prompt"].index("Các chương hiện tại")


def test_partial_and_empty_context_are_not_deduplicated():
    rows = [dict(id="S001", text="…" * 600, previous_text="", next_text="…" * 500)]
    before = deepcopy(rows)
    assert a._deduplicated_context_rows(rows) == before
    assert rows == before


def test_opt_in_stable_instructions_precede_changing_character_state(monkeypatch):
    _, first, _, _ = captured_request(monkeypatch, layout=True, known="…")
    _, second, _, _ = captured_request(monkeypatch, layout=True, known="……")
    marker = "Nhân vật đã biết từ các phần trước:\n"
    prefix = first["prompt"].split(marker, 1)[0] + marker
    assert second["prompt"].startswith(prefix)
    assert prefix.startswith(a.GENERATOR_CONTEXT_REFERENCES)
    assert "Ràng buộc confidence" in prefix


@pytest.mark.parametrize("key", ["right_size_context", "prompt_layout_v1"])
def test_layout_and_context_options_are_locked_booleans(key):
    with pytest.raises(ValueError, match=key):
        build_settings(overrides={"analysis": {key: "false"}})


def test_layout_and_context_choices_change_policy_fingerprint():
    settings = build_settings()["analysis"]
    base = a._analysis_policy_fingerprint(settings, None)
    for key in ("right_size_context", "prompt_layout_v1"):
        changed = {**settings, key: not settings[key]}
        assert a._analysis_policy_fingerprint(changed, None) != base


class Count:
    def __init__(self, tokens):
        self.tokens = tokens

    def count(self, system, user):
        return self.tokens


@pytest.mark.parametrize("prompt,reserved", [(1, 512), (2911, 512), (2764, 1472), (9000, 6144), (80000, 512)])
def test_context_admits_full_prompt_and_preserves_reserved_output(prompt, reserved):
    window = sp.request_context_window(Count(prompt), "…", "…", reserved, 7168)
    assert window >= prompt + reserved + max(256, (prompt + 9) // 10)
    assert window % 1024 == 0


def test_missing_tokenizer_never_shrinks_and_uses_byte_upper_bound():
    user = "…" * 10000
    window = sp.request_context_window(None, "…", user, 6144, 16384)
    assert window >= 16384
    assert window > len(sp._template("…", user).encode()) + 6144


def test_context_is_counted_before_prime_and_real_request(monkeypatch):
    from test_analysis_fresh_slot import RecordingSession

    analyzer = a.OllamaBookAnalyzer(build_settings(), SourceDB(), lambda _: None)
    analyzer._context_counter = Count(9000)
    analyzer.session = RecordingSession()
    request = dict(model=analyzer.model, system="…", prompt="…", options=dict(num_ctx=7168, num_predict=1472))
    analyzer._stream_json_response(request)
    prime, real = [c["json"] for c in analyzer.session.calls]
    assert prime["options"]["num_ctx"] == real["options"]["num_ctx"] >= 9000 + 1472
    assert real["system"] == real["prompt"] == "…"
    assert real["options"]["num_predict"] == 1472


@pytest.mark.parametrize("disabled,model", [(True, "abook-analyzer:v5"), (False, "other:model")])
def test_context_opt_out_and_unknown_models_preserve_request(disabled, model):
    settings = build_settings()
    settings["analysis"]["right_size_context"] = not disabled
    analyzer = a.OllamaBookAnalyzer(settings, SourceDB(), lambda _: None)
    request = dict(model=model, system="…", prompt="…", options=dict(num_ctx=7168, num_predict=1472))
    original = deepcopy(request)
    analyzer._size_request_context(request)
    assert request == original
    assert not hasattr(analyzer, "_context_counter")


def test_real_tokenizer_keeps_consecutive_speaker_prefixes_and_prompt_bytes():
    path = sp.find_tokenizer(Path(__file__).resolve().parents[1] / "runtime")
    if path is None:
        pytest.skip("pinned local tokenizer unavailable")
    counter = sp.TokenCounter(path)
    first = sp.chat_payload(sp.SPEAKER_MODEL, "…")
    second = sp.chat_payload(sp.SPEAKER_MODEL, "……")
    original = deepcopy(first)
    for request in (first, second):
        user = request["messages"][1]["content"]
        request["options"]["num_ctx"] = sp.request_context_window(counter, sp.SYSTEM_PQ, user, 512, 16384)
        assert request["options"]["num_ctx"] >= counter.count(sp.SYSTEM_PQ, user) + 512
    assert first["messages"] == original["messages"]
    assert first["format"] == original["format"]
    ids = [counter._tok.encode(sp._template(sp.SYSTEM_PQ, r["messages"][1]["content"]), add_special_tokens=False).ids
           for r in (first, second)]
    stable = counter._tok.encode(sp._template(sp.SYSTEM_PQ, "").split("<|im_start|>user")[0], add_special_tokens=False).ids
    assert ids[0][:len(stable)] == ids[1][:len(stable)] == stable
