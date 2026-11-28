"""Compact analyzer wire format; expand it before the existing v5 validation."""
from __future__ import annotations

import copy
import math
from typing import Any

DEFAULTS = {
    "gender": "unknown", "age": "unknown", "emotion": "neutral", "intensity": 0,
    "pace": "normal", "volume": "normal", "confidence": 0.9,
}
KEYS = {
    "kind": "k", "speaker": "s", "gender": "g", "age": "a", "emotion": "e",
    "intensity": "t", "pace": "p", "volume": "v",
}
PRON_KEYS = {"surface": "u", "spoken_form": "f", "confidence": "c"}


class SchemaBError(ValueError):
    """An invalid model answer, handled by the analyzer's normal retry path."""


def _object(value: Any, allowed: set[str], required: set[str], path: str) -> dict:
    if not isinstance(value, dict):
        raise SchemaBError(f"Schema B {path}: expected object")
    if set(value) - allowed:
        raise SchemaBError(f"Schema B {path}: unknown keys {sorted(set(value) - allowed)}")
    if required - set(value):
        raise SchemaBError(f"Schema B {path}: missing keys {sorted(required - set(value))}")
    return value


def _string(value: Any, limit: int, path: str) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise SchemaBError(f"Schema B {path}: expected nonempty string, max {limit}")


def decode(doc: Any, *, expected_count: int | None = None) -> dict[str, Any]:
    """Validate B strictly and fill every v5 field, including intensity=0."""
    # Lazy import keeps analysis.py the single authority for all enum values.
    from .analysis import (
        ALLOWED_AGES,
        ALLOWED_EMOTIONS,
        ALLOWED_GENDERS,
        ALLOWED_KINDS,
        ALLOWED_PACES,
        ALLOWED_VOLUMES,
    )

    enums = {
        "k": ALLOWED_KINDS, "g": ALLOWED_GENDERS, "a": ALLOWED_AGES,
        "e": ALLOWED_EMOTIONS, "p": ALLOWED_PACES, "v": ALLOWED_VOLUMES,
    }
    root = _object(doc, {"s", "p"}, {"s"}, "root")
    if not isinstance(root["s"], list):
        raise SchemaBError("Schema B s: expected array")
    count = len(root["s"]) if expected_count is None else expected_count
    if len(root["s"]) != count:
        raise SchemaBError("Schema B s: segment count differs from batch")
    by_index = {}
    for q in root["s"]:
        q = _object(q, {"i", *KEYS.values()}, {"i", "k"}, "segment")
        index = q["i"]
        if type(index) is not int or not 0 <= index < count or index in by_index:
            raise SchemaBError("Schema B i: expected unique indices covering 0..n-1")
        for key, allowed in enums.items():
            if key in q and (not isinstance(q[key], str) or q[key] not in allowed):
                raise SchemaBError(f"Schema B {key}: invalid enum")
        if q["k"] == "narration":
            if {"s", "g", "a"} & set(q):
                raise SchemaBError("Schema B narration: s/g/a are forbidden")
        else:
            if "s" not in q:
                raise SchemaBError("Schema B dialogue/thought: missing s")
            _string(q["s"], 120, "speaker")
        intensity = q.get("t", 0)
        if type(intensity) is not int or not 0 <= intensity <= 3:
            raise SchemaBError("Schema B t: expected integer in 0..3")
        item = {"id": f"S{index + 1:03d}", **DEFAULTS}
        item.update({key: q[short] for key, short in KEYS.items() if short in q})
        if q["k"] == "narration":
            item["speaker"] = "NARRATOR"
        by_index[index] = item
    if set(by_index) != set(range(count)):
        raise SchemaBError("Schema B i: missing indices")
    pronunciations = root.get("p", [])
    if not isinstance(pronunciations, list):
        raise SchemaBError("Schema B p: expected array")
    expanded_pronunciations = []
    for q in pronunciations:
        q = _object(q, set(PRON_KEYS.values()), set(PRON_KEYS.values()), "pronunciation")
        _string(q["u"], 160, "pronunciation.u")
        _string(q["f"], 240, "pronunciation.f")
        confidence = q["c"]
        if (type(confidence) not in {int, float} or not math.isfinite(confidence)
                or not 0 <= confidence <= 1):
            raise SchemaBError("Schema B pronunciation.c: expected finite number in 0..1")
        expanded_pronunciations.append({**{key: q[short] for key, short in PRON_KEYS.items()}, "reason": ""})
    return {
        "segments": [by_index[index] for index in range(count)],
        "pronunciations": expanded_pronunciations,
    }


def encode(doc: dict[str, Any]) -> dict[str, Any]:
    """Encode normalized v5 targets; segment confidence is always fixed at 0.9 in B.

    Narration identity is canonicalized and pronunciation reason is omitted.
    Non-default segment confidence cannot be represented by this wire format.
    """
    out: dict[str, Any] = {"s": []}
    for x in doc["segments"]:
        index = int(x["id"][1:]) - 1
        if x["id"] != f"S{index + 1:03d}":
            raise SchemaBError("Schema B encode: expected canonical local v5 ID")
        item = {"i": index, "k": x["kind"]}
        for key, short in KEYS.items():
            if key == "kind" or (x["kind"] == "narration" and key in {"speaker", "gender", "age"}):
                continue
            if key in x and (key not in DEFAULTS or x[key] != DEFAULTS[key]):
                item[short] = x[key]
        out["s"].append(item)
    if doc.get("pronunciations"):
        out["p"] = [{short: q[key] for key, short in PRON_KEYS.items()} for q in doc["pronunciations"]]
    decode(out)
    return out


def output_schema(v5_schema: dict[str, Any] | None = None) -> dict[str, Any]:
    """Translate the existing enum and per-ID constraint schema into the B format."""
    if v5_schema is None:
        from .analysis import OUTPUT_SCHEMA
        v5_schema = OUTPUT_SCHEMA
    source = v5_schema["properties"]["segments"]
    items = source["items"]
    sources = items.get("oneOf", [items])
    branches = []
    for item in sources:
        props = item["properties"]
        ids = props["id"].get("enum")
        for kind in props["kind"]["enum"]:
            properties = {"i": {"type": "integer", "minimum": 0}}
            if ids is not None:
                properties["i"]["enum"] = [int(value[1:]) - 1 for value in ids]
                properties["i"]["maximum"] = source.get("maxItems", max(properties["i"]["enum"]) + 1) - 1
            elif source.get("maxItems", 0) > 0:
                properties["i"]["maximum"] = source["maxItems"] - 1
            properties.update({short: copy.deepcopy(props[key]) for key, short in KEYS.items()})
            properties["k"]["enum"] = [kind]
            required = ["i", "k"]
            if kind == "narration":
                for short in ("s", "g", "a"):
                    del properties[short]
            else:
                required.append("s")
                properties["s"]["minLength"] = 1
            # Omission must never bypass a per-ID hard emotion restriction.
            if DEFAULTS["emotion"] not in properties["e"]["enum"]:
                required.append("e")
            branches.append({"type": "object", "properties": properties,
                             "required": required, "additionalProperties": False})
    segments = {key: value for key, value in source.items() if key != "items"}
    segments["items"] = {"oneOf": branches}
    pron = copy.deepcopy(v5_schema["properties"]["pronunciations"])
    props = pron["items"]["properties"]
    pron["items"] = {
        "type": "object", "properties": {short: props[key] for key, short in PRON_KEYS.items()},
        "required": list(PRON_KEYS.values()), "additionalProperties": False,
    }
    for key in ("u", "f"):
        pron["items"]["properties"][key]["minLength"] = 1
    return {"type": "object", "properties": {"s": segments, "p": pron},
            "required": ["s"], "additionalProperties": False}


PROMPT = """Output format: schema B. Return only a compact JSON object.
Root s is the segments array; optional root p is pronunciations (omit when empty).
Each segment uses i (zero-based local index: S001 -> 0, S002 -> 1), k (kind),
s (speaker), g (gender), a (age), e (emotion), t (intensity), p (pace), v (volume).
Return every index exactly once. Keep the v5 enum labels from the JSON schema.
For narration omit s/g/a: the host fills NARRATOR/unknown/unknown.
For dialogue and thought always write s, even for NARRATOR or UNKNOWN.
Omit a field only when its value equals its default: g/a=unknown, e=neutral,
t=0, p/v=normal. Always include values that differ from these defaults.
Segment confidence is fixed by the host at 0.9. Never output segment c or confidence.
Pronunciations use u=surface, f=spoken_form, c=confidence, all required; omit reason.
Other instructions and feedback use v5 field names; apply the key mapping above only
to your output. Input IDs and source/context fields keep their existing spelling.
"""
