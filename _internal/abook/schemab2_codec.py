"""Positional analyzer wire format with explicit defaults; share B's validation."""
from __future__ import annotations

import copy
from typing import Any

from . import schemab_codec as b
from .schemab_codec import SchemaBError

SPOKEN = ("i", "k", "s", "g", "a", "e", "t", "p", "v")
NARRATION = ("i", "k", "e", "t", "p", "v")


def decode_b2(doc: Any, *, expected_count: int | None = None) -> dict[str, Any]:
    """Require every positional slot, then use B's strict enums, IDs and pronunciation."""
    from .analysis import ALLOWED_KINDS

    root = b._object(doc, {"s", "p"}, {"s"}, "B2 root")
    if not isinstance(root["s"], list):
        raise SchemaBError("Schema B2 s: expected array")
    segments = []
    for row in root["s"]:
        if not isinstance(row, list) or len(row) < 2:
            raise SchemaBError("Schema B2 segment: expected positional array")
        kind = row[1]
        if not isinstance(kind, str) or kind not in ALLOWED_KINDS:
            raise SchemaBError("Schema B2 k: invalid enum")
        fields = NARRATION if kind == "narration" else SPOKEN
        if len(row) != len(fields):
            raise SchemaBError("Schema B2 segment: wrong length for kind")
        segments.append(dict(zip(fields, row)))
    wire = {"s": segments}
    if "p" in root:
        wire["p"] = root["p"]
    return b.decode(wire, expected_count=expected_count)


def encode_b2(doc: dict[str, Any]) -> dict[str, Any]:
    """Canonicalize like B while writing every value, including defaults."""
    compact = b.encode(doc)
    defaults = {b.KEYS[key]: value for key, value in b.DEFAULTS.items() if key in b.KEYS}
    out = {"s": [
        [{**defaults, **row}[key] for key in (NARRATION if row["k"] == "narration" else SPOKEN)]
        for row in compact["s"]
    ]}
    if "p" in compact:
        out["p"] = compact["p"]
    decode_b2(out)
    return out


def output_schema_b2(v5_schema: dict[str, Any] | None = None) -> dict[str, Any]:
    """Preserve B's per-ID kind/emotion constraints in fixed length tuple branches."""
    schema = b.output_schema(v5_schema)
    branches = schema["properties"]["s"]["items"]["oneOf"]
    tuples = []
    for branch in branches:
        props = branch["properties"]
        fields = NARRATION if props["k"]["enum"] == ["narration"] else SPOKEN
        tuples.append({
            "type": "array", "prefixItems": [copy.deepcopy(props[key]) for key in fields],
            "minItems": len(fields), "maxItems": len(fields),
        })
    schema["properties"]["s"]["items"] = {"oneOf": tuples}
    return schema


PROMPT_B2 = """Output format: B2. Return only a compact JSON object.
Root s is segments; optional root p is pronunciations (omit when empty).
Each segment is an array: dialogue/thought [i,k,s,g,a,e,t,p,v];
narration [i,k,e,t,p,v]. Order means index, kind, speaker, gender, age,
emotion, intensity, pace, volume. i is zero-based (S001 -> 0).
Return every index exactly once. Use full v5 enum labels from the schema.
Write ALL slots, including unknown/neutral/0/normal. Never omit a slot.
For narration the host fills NARRATOR/unknown/unknown. Segment confidence
is fixed by the host at 0.9; there is no confidence slot.
Pronunciations are objects with u=surface, f=spoken_form, c=confidence,
all required; omit reason. Input and feedback keep v5 field names.
"""
