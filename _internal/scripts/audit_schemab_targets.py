"""Audit private generator targets without emitting source text or validator values."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from abook import analysis, schemab_codec


def canonical(target):
    """Apply only the documented B normalization; retain unsupported annotations."""
    result = deepcopy(target)
    for item in result["segments"]:
        item["confidence"] = 0.9
        if item["kind"] == "narration":
            item.update(speaker="NARRATOR", gender="unknown", age="unknown")
    for item in result.get("pronunciations", []):
        item["reason"] = ""
    result.setdefault("pronunciations", [])
    return result


def audit(path: Path):
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    counts = Counter(rows=0, generator_rows=0, other_rows=0, missing_format=0,
                     roundtrip=0, format_b_valid=0, decoded_v5_valid=0,
                     annotation_rows=0, core_roundtrip=0)
    failures = []
    annotations = {"speaker_alt", "speaker_preferred", "alt_reason"}
    for number, line in enumerate(path.open(encoding="utf-8"), 1):
        counts["rows"] += 1
        reasons = []
        try:
            row = json.loads(line)
            target = json.loads(row["messages"][-1]["content"])
            if "segments" not in target:
                counts["other_rows"] += 1
                continue
            if "format" not in row:
                counts["missing_format"] += 1
                continue
            counts["generator_rows"] += 1
            expected = canonical(target)
            has_annotations = any(annotations & item.keys() for item in target["segments"])
            counts["annotation_rows"] += has_annotations
            compact = schemab_codec.encode(target)
            decoded = schemab_codec.decode(compact, expected_count=len(target["segments"]))
            if decoded == expected:
                counts["roundtrip"] += 1
            else:
                reasons.append("roundtrip_mismatch")
            core = deepcopy(expected)
            for item in core["segments"]:
                for key in annotations:
                    item.pop(key, None)
            counts["core_roundtrip"] += decoded == core
            # Same builder used by _request(), with this batch's ordered local IDs.
            app_v5 = analysis._output_schema_for_batch([item["id"] for item in target["segments"]])
            checks = (("format_b_valid", schemab_codec.output_schema(app_v5), compact),
                      ("decoded_v5_valid", row["format"], decoded))
            for name, schema, value in checks:
                errors = list(Draft202012Validator(schema).iter_errors(value))
                if errors:
                    # Validator messages, paths and instances may contain prose. Emit
                    # fixed phase names and JSON Schema keyword names only.
                    keywords = sorted({str(error.validator) for error in errors})
                    reasons.append(name + ":" + ",".join(keywords))
                else:
                    counts[name] += 1
        except (ValueError, LookupError, TypeError, AttributeError, SchemaError) as error:
            # Even str(error) can include the target. Never serialize it.
            reasons.append("exception:" + type(error).__name__)
        if reasons:
            failures.append({"id": f"{path.name}:{number}", "reasons": reasons})
    after = hashlib.sha256(path.read_bytes()).hexdigest()
    return {"sha256_before": before, "sha256_after": after, "unchanged": before == after,
            "counts": dict(counts), "failed_rows": len(failures), "failures": failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("output must differ from input")
    result = audit(args.input)
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps({key: value for key, value in result.items() if key != "failures"}))
    return int(bool(result["failed_rows"]) or not result["unchanged"])


if __name__ == "__main__":
    raise SystemExit(main())
