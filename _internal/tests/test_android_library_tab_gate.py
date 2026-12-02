import copy
import json
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "mobile/android/scripts/library_tab_gate.py"
spec = importlib.util.spec_from_file_location("library_tab_gate", SCRIPT)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def sample():
    rows = [dict(page=page, validated=True, touchToFirstFrameMs=8, touchToFirstCompletedFrameMs=9,
                 touchToTargetFrameMs=9, targetFrameValidated=True,
                 frames=[dict(totalNs=8_000_000, deadlineNs=16_666_666, lostCallbacks=0)]) for page in gate.PAGES]
    gfx = "Total frames rendered: 12\nJanky frames: 0 (0.00%)\n95th percentile: 8ms\nNumber Missed Vsync: 0\n"
    return rows, gfx, {"books": 37, "pixels": False, "compositions": False, "runStartedNs": 1,
                       "targetFrameMeasurement": "rendered-tab"}


def test_ripple_before_a_delayed_target_tab_is_not_a_fast_response():
    rows, gfx, cost = sample()
    rows[0]["touchToTargetFrameMs"] = 408
    result = gate.evaluate(rows, gfx, cost)
    assert not result["passed"]
    assert any("max_target_ms" in reason for reason in result["failures"])


def test_current_producer_cannot_certify_unmeasured_target_frames():
    rows, gfx, cost = sample()
    cost.pop("targetFrameMeasurement")
    for row in rows:
        row.pop("touchToTargetFrameMs")
        row.pop("targetFrameValidated")
    assert not gate.evaluate(rows, gfx, cost)["passed"]


def test_delayed_frame_completion_is_not_ignored():
    rows, gfx, cost = sample()
    rows[0]["touchToFirstCompletedFrameMs"] = 500
    assert not gate.evaluate(rows, gfx, cost)["passed"]


def test_zero_drops_is_the_only_passing_performance_budget():
    assert gate.evaluate(*sample())["passed"]
    rows, gfx, cost = sample()
    result = gate.evaluate(rows, gfx.replace("Janky frames: 0", "Janky frames: 1"), cost)
    assert not result["passed"]
    assert result["metrics"]["janky_percent"] > 0


@pytest.mark.parametrize("change", ["missing_tap", "wrong_tab", "unvalidated", "empty_frames", "nan", "pixelcopy"])
def test_bad_or_diagnostic_evidence_cannot_pass(change):
    rows, gfx, cost = sample()
    if change == "missing_tap": rows.pop()
    if change == "wrong_tab": rows[0]["page"] = 0
    if change == "unvalidated": rows[0]["validated"] = False
    if change == "empty_frames": rows[0]["frames"] = []
    if change == "nan": rows[0]["touchToFirstFrameMs"] = float("nan")
    if change == "pixelcopy": rows[0]["contentChangeMs"] = 10
    with pytest.raises(ValueError):
        gate.evaluate(rows, gfx, cost)


def test_gpu_frame_latency_and_lost_callbacks_each_block_the_gate():
    rows, gfx, cost = sample()
    for field, value, expected in (("totalNs", 17_000_000, "frames_over_period"), ("lostCallbacks", 1, "lost_callbacks")):
        changed = copy.deepcopy(rows)
        changed[0]["frames"][0][field] = value
        result = gate.evaluate(changed, gfx, cost)
        assert not result["passed"]
        assert any(expected in why for why in result["failures"])
    rows[0]["touchToFirstFrameMs"] = 18
    assert not gate.evaluate(rows, gfx, cost)["passed"]


def test_gfxinfo_and_fixture_must_be_complete():
    rows, gfx, cost = sample()
    with pytest.raises(ValueError): gate.evaluate(rows, "", cost)
    with pytest.raises(ValueError): gate.evaluate(rows, gfx, {"books": 36})
    assert not gate.evaluate(rows, gfx.replace("95th percentile: 8ms", "95th percentile: 20ms"), cost)["passed"]
    assert not gate.evaluate(rows, gfx.replace("Number Missed Vsync: 0", "Number Missed Vsync: 1"), cost)["passed"]


def test_cli_requires_three_independent_complete_runs(tmp_path, capsys):
    prefixes = [tmp_path / str(i) for i in range(3)]
    rows, gfx, cost = sample()
    for i, prefix in enumerate(prefixes):
        Path(str(prefix) + "-frames.json").write_text(json.dumps(rows), encoding="utf-8")
        Path(str(prefix) + "-gfxinfo.txt").write_text(gfx, encoding="utf-8")
        Path(str(prefix) + "-cost.json").write_text(json.dumps(dict(cost, runStartedNs=i + 1)), encoding="utf-8")
        Path(str(prefix) + "-environment.json").write_text(json.dumps(dict(apkSha256="a" * 64, size="720x1280", density="320", sdk="35")), encoding="utf-8")
    assert gate.main(list(map(str, prefixes))) == 0
    capsys.readouterr()
    Path(str(prefixes[2]) + "-cost.json").write_text(json.dumps(cost), encoding="utf-8")
    assert gate.main(list(map(str, prefixes))) == 1
    assert "Repeated run identity" in capsys.readouterr().out
    Path(str(prefixes[2]) + "-cost.json").write_text(json.dumps(dict(cost, runStartedNs=3)), encoding="utf-8")
    Path(str(prefixes[2]) + "-environment.json").write_text(json.dumps(dict(apkSha256="b" * 64, size="720x1280", density="320", sdk="35")), encoding="utf-8")
    assert gate.main(list(map(str, prefixes))) == 1
    assert "configuration changed" in capsys.readouterr().out
    Path(str(prefixes[2]) + "-cost.json").unlink()
    assert gate.main(list(map(str, prefixes))) == 1


def test_a_frame_cannot_exceed_its_own_deadline_even_below_the_display_period():
    rows, gfx, cost = sample()
    rows[0]["frames"][0]["deadlineNs"] = 7_000_000
    result = gate.evaluate(rows, gfx, cost)
    assert not result["passed"]
    assert result["metrics"]["frames_over_deadline"] == 1


@pytest.mark.parametrize("change", ["boolean_page", "fractional_callbacks", "fractional_identity", "not_a_row", "not_a_frame", "not_cost"])
def test_malformed_metadata_is_not_accepted_as_clean_evidence(change):
    rows, gfx, cost = sample()
    if change == "boolean_page": rows[0]["page"] = True
    if change == "fractional_callbacks": rows[0]["frames"][0]["lostCallbacks"] = 0.0
    if change == "fractional_identity": cost["runStartedNs"] = 1.0
    if change == "not_a_row": rows[0] = None
    if change == "not_a_frame": rows[0]["frames"][0] = None
    if change == "not_cost": cost = []
    with pytest.raises(ValueError):
        gate.evaluate(rows, gfx, cost)


@pytest.mark.parametrize("replacement", ["Janky frames: 0.5", "Janky frames: 0 garbage", "Janky frames: 0\nJanky frames: 1"])
def test_gfxinfo_counters_cannot_be_truncated_or_ambiguous(replacement):
    rows, gfx, cost = sample()
    with pytest.raises(ValueError):
        gate.evaluate(rows, gfx.replace("Janky frames: 0 (0.00%)", replacement), cost)
