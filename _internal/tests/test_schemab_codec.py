"""Fictional wire-format fixtures, strict rejection, and normalized round trips."""
import json
import random
from copy import deepcopy
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from abook import analysis as a
from abook import schemab_codec as b

FIXTURES = Path(__file__).parent / "fixtures/schemab"
EXAMPLES = [json.loads(line) for line in (FIXTURES / "examples.jsonl").read_text("utf-8").splitlines()]


def canonical(doc):
    doc = deepcopy(doc)
    for item in doc["segments"]:
        item["confidence"] = 0.9
        if item["kind"] == "narration":
            item.update(speaker="NARRATOR", gender="unknown", age="unknown")
    for item in doc["pronunciations"]:
        item["reason"] = ""
    return doc


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda ex: ex["name"])
def test_six_fictional_examples_round_trip(example):
    assert b.encode(example["v5"]) == example["b"]
    assert b.decode(example["b"]) == canonical(example["v5"])
    assert b.encode(b.decode(example["b"])) == example["b"]
    v5_schema = a._output_schema_for_batch([item["id"] for item in example["v5"]["segments"]])
    schema = b.output_schema(v5_schema)
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(b.encode(example["v5"]))
    Draft202012Validator(v5_schema).validate(b.decode(example["b"]))


def test_normalized_v5_round_trip_property_covers_every_enum_and_default():
    rng = random.Random(28)
    fields = {"kind": a.ALLOWED_KINDS, "gender": a.ALLOWED_GENDERS, "age": a.ALLOWED_AGES,
              "emotion": a.ALLOWED_EMOTIONS, "pace": a.ALLOWED_PACES, "volume": a.ALLOWED_VOLUMES}
    seen = {field: set() for field in fields}
    for _ in range(500):
        doc = {"segments": [], "pronunciations": []}
        for index in range(rng.randrange(1, 12)):
            item = {field: rng.choice(sorted(values)) for field, values in fields.items()}
            for field in fields:
                seen[field].add(item[field])
            item.update(id=f"S{index + 1:03d}", speaker=rng.choice(["PersonA", "NARRATOR", "UNKNOWN"]),
                        intensity=rng.randrange(4), confidence=0.9)
            doc["segments"].append(item)
        if rng.randrange(2):
            doc["pronunciations"] = [{"surface": "Placeholder", "spoken_form": "…", "confidence": rng.random()}]
        normalized = canonical(doc)
        assert b.decode(b.encode(normalized)) == normalized
        encoded = b.encode(normalized)
        assert b.encode(b.decode(encoded)) == encoded
    assert seen == fields


INVALID_SEGMENTS = [
    ({"i": 0}, "missing keys"),
    ({"k": "narration"}, "missing keys"),
    ({"i": -1, "k": "narration"}, "unique indices"),
    ({"i": 1, "k": "narration"}, "unique indices"),
    ({"i": True, "k": "narration"}, "unique indices"),
    ({"i": 0.0, "k": "narration"}, "unique indices"),
    ({"i": "0", "k": "narration"}, "unique indices"),
    ({"i": 0, "k": "other"}, "invalid enum"),
    ({"i": 0, "k": []}, "invalid enum"),
    ({"i": 0, "k": "narration", "c": 0.9}, "unknown keys"),
    ({"i": 0, "k": "narration", "confidence": 0.9}, "unknown keys"),
    ({"i": 0, "k": "narration", "x": 1}, "unknown keys"),
    *[({"i": 0, "k": "narration", key: value}, "s/g/a are forbidden")
      for key, value in [("s", "NARRATOR"), ("g", "unknown"), ("a", "unknown")]],
    *[({"i": 0, "k": kind}, "missing s") for kind in ["dialogue", "thought"]],
    *[({"i": 0, "k": "dialogue", "s": value}, "nonempty string") for value in [None, 1, "", " ", "x" * 121]],
    *[({"i": 0, "k": "dialogue", "s": "PersonA", key: "invalid"}, "invalid enum")
      for key in ["g", "a", "e", "p", "v"]],
    *[({"i": 0, "k": "narration", "t": value}, "integer in 0..3")
      for value in [-1, 4, True, 1.2, "1", None]],
]


@pytest.mark.parametrize("segment,message", INVALID_SEGMENTS)
def test_rejects_each_segment_contract_error(segment, message):
    with pytest.raises(b.SchemaBError, match=message):
        b.decode({"s": [segment]})


@pytest.mark.parametrize("doc", [None, [], {}, {"s": {}}, {"s": [None]}, {"s": [], "version": "B"},
                                 {"s": [], "p": {}}, {"s": [], "p": [None]}])
def test_rejects_malformed_root_arrays_and_items(doc):
    with pytest.raises(b.SchemaBError):
        b.decode(doc)


def test_rejects_duplicate_missing_and_incomplete_batch_indices():
    with pytest.raises(b.SchemaBError, match="unique indices"):
        b.decode({"s": [{"i": 0, "k": "narration"}] * 2})
    with pytest.raises(b.SchemaBError, match="unique indices"):
        b.decode({"s": [{"i": 0, "k": "narration"}, {"i": 2, "k": "narration"}]})
    with pytest.raises(b.SchemaBError, match="segment count"):
        b.decode({"s": [{"i": 0, "k": "narration"}]}, expected_count=2)
    with pytest.raises(b.SchemaBError, match="segment count"):
        b.decode({"s": []}, expected_count=1)


def test_indices_restore_source_order_and_all_defaults_before_validation():
    doc = {"s": [{"i": 1, "k": "thought", "s": "NARRATOR"}, {"i": 0, "k": "narration"}]}
    payload = b.decode(doc, expected_count=2)
    assert [item["id"] for item in payload["segments"]] == ["S001", "S002"]
    for item in payload["segments"]:
        assert set(item) == set(a.OUTPUT_SCHEMA["properties"]["segments"]["items"]["required"])
        assert {key: item[key] for key in b.DEFAULTS} == b.DEFAULTS
    from test_analysis_prompt_layout import source_rows
    rows = source_rows()[:1]
    payload["segments"][0]["id"] = rows[0]["stable_id"]
    validated = a._validate(rows, {"segments": [payload["segments"][0]]})
    assert validated[rows[0]["stable_id"]]["intensity"] == 0
    assert validated[rows[0]["stable_id"]]["confidence"] == 0.9


@pytest.mark.parametrize("change", [
    {"u": ""}, {"f": ""}, {"u": "x" * 161}, {"f": "x" * 241},
    {"c": True}, {"c": -0.1}, {"c": 1.1}, {"c": float("nan")}, {"c": float("inf")}, {"c": "0.9"},
    {"reason": "…"}, {"unknown": 1},
])
def test_rejects_each_pronunciation_value_or_unknown_key(change):
    with pytest.raises(b.SchemaBError):
        b.decode({"s": [], "p": [{"u": "Placeholder", "f": "…", "c": 0.8, **change}]})


@pytest.mark.parametrize("key", ["u", "f", "c"])
def test_pronunciation_has_no_missing_field_defaults(key):
    pron = {"u": "Placeholder", "f": "…", "c": 0.8}
    del pron[key]
    with pytest.raises(b.SchemaBError, match="missing keys"):
        b.decode({"s": [], "p": [pron]})


def test_schema_uses_authoritative_enums_and_retains_per_id_constraints():
    v5 = a._output_schema_for_batch(["S001", "S002"],
                                  hard_emotions_by_id={"S001": ("afraid",)},
                                  hard_kinds_by_id={"S002": ("thought",)})
    original = deepcopy(v5)
    schema = b.output_schema(v5)
    assert v5 == original
    segments = schema["properties"]["s"]
    assert segments["minItems"] == segments["maxItems"] == 2
    branches = segments["items"]["oneOf"]
    for branch in branches:
        props = branch["properties"]
        assert not branch["additionalProperties"] and "c" not in props
        assert props["i"]["minimum"] == 0 and props["i"]["maximum"] == 1
        if props["i"]["enum"] == [0]:
            assert props["e"]["enum"] == ["afraid"] and "e" in branch["required"]
        else:
            assert props["k"]["enum"] == ["thought"]
        if props["k"]["enum"] == ["narration"]:
            assert not {"s", "g", "a"} & set(props)
        else:
            assert "s" in branch["required"]
            assert set(props["g"]["enum"]) == a.ALLOWED_GENDERS
            assert set(props["a"]["enum"]) == a.ALLOWED_AGES
        assert set(props["p"]["enum"]) == a.ALLOWED_PACES
        assert set(props["v"]["enum"]) == a.ALLOWED_VOLUMES
    assert schema["properties"]["p"]["maxItems"] == v5["properties"]["pronunciations"]["maxItems"]
    assert schema["properties"]["p"]["items"]["required"] == ["u", "f", "c"]


def test_codec_and_schema_follow_analysis_enums(monkeypatch):
    monkeypatch.setattr(a, "ALLOWED_EMOTIONS", {"probe"})
    assert b.decode({"s": [{"i": 0, "k": "narration", "e": "probe"}]})["segments"][0]["emotion"] == "probe"
    schema = deepcopy(a.OUTPUT_SCHEMA)
    schema["properties"]["segments"]["items"]["properties"]["emotion"]["enum"] = sorted(a.ALLOWED_EMOTIONS)
    assert b.output_schema(schema)["properties"]["s"]["items"]["oneOf"][0]["properties"]["e"]["enum"] == ["probe"]
