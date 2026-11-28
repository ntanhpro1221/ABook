"""The private-data auditor reports every row without copying target values."""
import json
from copy import deepcopy

from test_schemab_codec import EXAMPLES

from abook import analysis
from scripts.audit_schemab_targets import audit


def test_audit_counts_annotations_instead_of_excluding_them(tmp_path):
    target = deepcopy(EXAMPLES[0]["v5"])
    annotated = deepcopy(target)
    annotated["segments"][0].update(speaker_alt="PersonB", speaker_preferred="PersonA", alt_reason="PRIVATE_SENTINEL")
    schema = analysis._output_schema_for_batch([item["id"] for item in target["segments"]])
    rows = [{"messages": [{"content": json.dumps(value)}], "format": schema} for value in (target, annotated)]
    path = tmp_path / "targets.jsonl"
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("\n".join(json.dumps(row) for row in rows) + "\n")
    before = path.read_bytes()
    result = audit(path)
    assert result["counts"]["generator_rows"] == 2
    assert result["counts"]["roundtrip"] == 1
    assert result["counts"]["core_roundtrip"] == 2
    assert result["counts"]["annotation_rows"] == 1
    assert result["counts"]["format_b_valid"] == result["counts"]["decoded_v5_valid"] == 2
    assert result["failures"] == [{"id": "targets.jsonl:2", "reasons": ["roundtrip_mismatch"]}]
    assert "PRIVATE_SENTINEL" not in json.dumps(result)
    assert path.read_bytes() == before and result["unchanged"]


def test_audit_continues_after_errors_without_serializing_exception_values(tmp_path):
    target = deepcopy(EXAMPLES[0]["v5"])
    target["segments"][0]["intensity"] = "PRIVATE_SENTINEL"
    row = {"messages": [{"content": json.dumps(target)}], "format": analysis.OUTPUT_SCHEMA}
    path = tmp_path / "targets.jsonl"
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("PRIVATE_SENTINEL\n" + json.dumps(row) + "\n")
    result = audit(path)
    assert result["failed_rows"] == 2
    assert [failure["id"] for failure in result["failures"]] == ["targets.jsonl:1", "targets.jsonl:2"]
    assert result["counts"]["generator_rows"] == 1
    assert "PRIVATE_SENTINEL" not in json.dumps(result)
