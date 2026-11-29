"""Fast metadata-only regressions: no model, private corpus text or Gradle."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from scripts import private_test_inputs as inputs
from scripts import release_gate as gate
REAL_CORPUS_ROOT = inputs.corpus_root


@pytest.fixture(autouse=True)
def isolated_inputs(tmp_path, monkeypatch):
    for item in inputs.INPUTS:
        monkeypatch.delenv(item.variable, raising=False)
    monkeypatch.delenv("ABOOK_IMPORT_DUMP", raising=False)
    monkeypatch.setattr(gate, "battery_probe", lambda: False)
    monkeypatch.setattr(gate, "power_sleep", lambda _: pytest.fail("Synthetic preflight tests must never wait for power"))
    monkeypatch.setattr(inputs, "corpus_root", lambda: tmp_path / "private")
    host = tmp_path / "host.bin"
    host.write_bytes(b"synthetic-host")
    monkeypatch.setattr(gate, "g2p_parity_env", lambda: {"ABOOK_SEA_G2P_LIB": str(host), "ABOOK_SEA_G2P_DICT": str(host)})


@pytest.mark.parametrize("variable", tuple(inputs.BY_VARIABLE))
def test_defaults_belong_to_durable_private_repository(variable):
    assert inputs.default_path(variable).is_relative_to(inputs.corpus_root())


def test_real_corpus_default_comes_from_git_common_directory(monkeypatch, tmp_path):
    import subprocess

    main = tmp_path / "main"
    worktree = tmp_path / "scratch"
    subprocess.run(["git", "init", "-q", str(main)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(main), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "-q", "--allow-empty", "-m", "Synthetic root"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(main), "worktree", "add", "--detach", str(worktree)], check=True, capture_output=True)
    monkeypatch.setattr(inputs, "REPO", worktree)
    monkeypatch.chdir(tmp_path)
    assert REAL_CORPUS_ROOT() == main / "Corpus"


@pytest.mark.parametrize("variable,check", [
    ("ABOOK_G2P_CALIBRATION_FIXTURE", "android-unit"),
    ("ABOOK_READING_PARITY", "android-snapshots"),
    ("G2PGATE_CALIBRATION_SOURCE", "pytest"),
    ("G2PGATE_CALIBRATION_FIXTURE", "pytest"),
    ("ABOOK_PQ_EVAL_ROOT", "pytest"),
    ("ABOOK_SUPERTONIC_MODEL", "android-unit"),
])
@pytest.mark.parametrize("value", ["missing", ""])
def test_configured_missing_input_stops_all_work(tmp_path, monkeypatch, variable, check, value):
    path = str(tmp_path / value) if value else ""
    monkeypatch.setenv(variable, path)
    calls = []
    rows = gate.run_gate([gate.Check("compile", ["unused"]), gate.Check(check, ["unused"])],
                         tmp_path / "gate", runner=lambda *args: calls.append(args))
    assert not calls
    assert rows[0]["check"] == "PREFLIGHT" and rows[0]["result"] == "FAIL"
    assert variable in rows[0]["detail"] and path in rows[0]["detail"]
    assert all(row["result"] == "NOT_RUN" for row in rows[1:])
    assert gate.exit_code(rows) == 1


def test_preflight_records_sha_without_payload_and_keeps_unset_optionals_skipped(tmp_path, monkeypatch):
    payload = b"synthetic-private-marker"
    fixture = tmp_path / "fixture.json"
    fixture.write_bytes(payload)
    monkeypatch.setenv("ABOOK_G2P_CALIBRATION_FIXTURE", str(fixture))
    report = gate.input_preflight([gate.Check("android-unit")])
    by_name = {row["variable"]: row for row in report["evidence"]["inputs"]}
    assert report["result"] == "PASS"
    assert by_name["ABOOK_G2P_CALIBRATION_FIXTURE"]["files"][0]["sha256"] == hashlib.sha256(payload).hexdigest()
    assert by_name["ABOOK_READING_PARITY"]["status"] == "SKIP"
    assert by_name["ABOOK_G2P_OCCURRENCE_FIXTURE"]["status"] == "GENERATED"
    assert payload.decode() not in json.dumps(report)


def test_calibration_source_requires_context_before_any_tests(tmp_path, monkeypatch):
    source = tmp_path / "clips.json"
    source.write_bytes(b"[]")
    monkeypatch.setenv("G2PGATE_CALIBRATION_SOURCE", str(source))
    row = gate.input_preflight([gate.Check("pytest")])
    assert row["result"] == "FAIL" and "G2PGATE_CALIBRATION_FIXTURE" in row["detail"]


def test_omissions_are_accounted_against_existing_skip_ceiling(tmp_path, monkeypatch):
    monkeypatch.setattr(gate, "ANDROID_MAX_SKIPPED", 0)
    row = gate.input_preflight([gate.Check("android-unit")])
    assert row["result"] == "FAIL" and "exceeds ceiling 0" in row["detail"]
    assert row["evidence"]["skipped_inputs_by_check"]["android-unit"] > 0


def test_partial_scope_checks_only_inputs_it_will_use(monkeypatch):
    monkeypatch.setenv("ABOOK_G2P_CALIBRATION_FIXTURE", "missing")
    assert gate.input_preflight([gate.Check("typecheck")]) is None
    assert not any(row["variable"] == "ABOOK_G2P_CALIBRATION_FIXTURE" for row in inputs.preflight({"pytest"}))


def test_standalone_resolver_never_skips_configured_missing_file(monkeypatch):
    monkeypatch.setenv("G2PGATE_CALIBRATION_SOURCE", "missing.json")
    with pytest.raises(ValueError, match="G2PGATE_CALIBRATION_SOURCE.*Restore all 442"):
        inputs.require_configured("G2PGATE_CALIBRATION_SOURCE")


def test_direct_android_worker_rechecks_stale_fixture_before_gradle(monkeypatch):
    monkeypatch.setenv("ABOOK_G2P_CALIBRATION_FIXTURE", "missing.json")
    monkeypatch.setattr(gate, "run_process", lambda *args, **kwargs: pytest.fail("Gradle must not run"))
    with pytest.raises(ValueError, match="ABOOK_G2P_CALIBRATION_FIXTURE"):
        gate.worker("android-unit")


def test_import_path_list_and_output_companion_are_validated(tmp_path, monkeypatch):
    monkeypatch.setenv("ABOOK_IMPORT_CORPUS", str(tmp_path))
    row = gate.input_preflight([gate.Check("android-unit")])
    assert row["result"] == "FAIL" and "ABOOK_IMPORT_DUMP" in row["detail"]
    monkeypatch.setenv("ABOOK_IMPORT_DUMP", str(tmp_path / "out"))
    assert gate.input_preflight([gate.Check("android-unit")])["result"] == "PASS"


def test_private_only_generator_does_not_rewrite_public_snapshots(monkeypatch, tmp_path):
    import sys
    from scripts import generate_g2p_parity as generator

    monkeypatch.setattr(sys, "argv", ["generate_g2p_parity.py", "--private-only", "--private"])
    monkeypatch.setattr(generator, "public_cases", lambda: pytest.fail("Must not generate public snapshots"))
    with pytest.raises(SystemExit) as error:
        generator.main()
    assert error.value.code == 2


@pytest.mark.parametrize("missing", [False, True])
def test_gate_persists_preflight_omissions_and_failures_in_json(tmp_path, monkeypatch, missing):
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "version", lambda: "9.9.9")
    monkeypatch.setattr(gate, "git", lambda *args: "head" if args[0] == "rev-parse" else "")
    monkeypatch.setattr(gate, "tree_fingerprint", lambda: "synthetic-tree")
    monkeypatch.setattr(gate, "battery_probe", lambda: False)
    if missing:
        monkeypatch.setenv("G2PGATE_CALIBRATION_SOURCE", str(tmp_path / "absent.json"))
    calls = []

    def runner(*args):
        calls.append(args)
        return gate.Execution(0, "12 passed, 1 skipped in 1s")

    assert gate.main([], runner=runner, definitions=[gate.Check("pytest", ["fake"], parser="pytest")]) == int(missing)
    report = json.loads(next((tmp_path / "runtime/release_gate").glob("*.json")).read_text(encoding="utf-8"))
    preflight = report["rows"][0]
    assert preflight["check"] == "PREFLIGHT"
    assert preflight["result"] == ("FAIL" if missing else "PASS")
    assert any(row["status"] == "SKIP" and row["reason"] for row in preflight["evidence"]["inputs"])
    assert len(calls) == int(not missing)


def test_existing_relative_override_fails_before_different_framework_workdirs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("fixture.json").write_bytes(b"{}")
    monkeypatch.setenv("ABOOK_G2P_CALIBRATION_FIXTURE", "fixture.json")
    row = gate.input_preflight([gate.Check("android-unit")])
    assert row["result"] == "FAIL" and "absolute durable paths" in row["detail"]


def test_preflight_lists_the_exact_generated_path_passed_to_android_worker(tmp_path):
    commands = []

    def runner(command, *_):
        commands.append(command)
        return gate.Execution(0, json.dumps({"status": "PASS", "counts": {"passed": 1}}))

    rows = gate.run_gate([gate.Check("android-unit", ["fake"], parser="json")], tmp_path / "run", runner)
    item = next(row for row in rows[0]["evidence"]["inputs"] if row["variable"] == "ABOOK_G2P_OCCURRENCE_FIXTURE")
    assert commands[0][-2] == "--gate-occurrence-out"
    assert commands[0][-1] == item["path"]
    assert Path(item["path"]).is_relative_to(inputs.corpus_root() / "g2pgate/generated")


def test_existing_occurrence_override_is_consumed_without_generation(tmp_path, monkeypatch):
    from scripts import generate_g2p_parity as generator

    fixture = tmp_path / "occurrences.json"
    fixture.write_bytes(b"synthetic-fixture")
    monkeypatch.setenv("ABOOK_G2P_OCCURRENCE_FIXTURE", str(fixture))
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "android_host_inputs", lambda: {})
    monkeypatch.setattr(generator, "occurrence_cases", lambda: pytest.fail("Explicit override must not be replaced"))
    monkeypatch.setattr(gate, "parse_gradle", lambda _: {"passed": 1, "failed": 0, "error": 0, "skipped": 0})
    monkeypatch.setattr(gate, "require_phoneme_suites_ran", lambda _: None)

    def run(command, cwd, timeout, extra_env, **kwargs):
        assert extra_env["ABOOK_G2P_OCCURRENCE_FIXTURE"] == str(fixture)
        return gate.Execution(0)

    monkeypatch.setattr(gate, "run_process", run)
    result = gate.worker("android-unit")
    assert result["status"] == "PASS"
    assert result["occurrence_fixture"]["sha256"] == hashlib.sha256(b"synthetic-fixture").hexdigest()


def test_private_rebuild_defaults_ignore_stale_fixture_environment(monkeypatch):
    import sys
    from scripts import generate_g2p_parity as generator

    source = inputs.default_path("G2PGATE_CALIBRATION_SOURCE")
    context = inputs.default_path("G2PGATE_CALIBRATION_FIXTURE")
    source.parent.mkdir(parents=True)
    source.write_bytes(b"[]")
    context.write_bytes(b"[]")
    monkeypatch.setenv("G2PGATE_CALIBRATION_SOURCE", "stale-source.json")
    monkeypatch.setenv("G2PGATE_CALIBRATION_FIXTURE", "stale-context.json")
    monkeypatch.setenv("ABOOK_G2P_CALIBRATION_FIXTURE", "stale-parity.json")
    monkeypatch.setattr(sys, "argv", ["generate_g2p_parity.py", "--private-only", "--private"])
    seen = []
    monkeypatch.setattr(generator, "private_cases", lambda actual_source, actual_context: seen.append((actual_source, actual_context)) or [])
    monkeypatch.setattr(generator, "write", lambda path, *args, **kwargs: seen.append(path))
    generator.main()
    assert seen == [(source, context), inputs.default_path("ABOOK_G2P_CALIBRATION_FIXTURE")]


def test_unset_optional_export_is_skipped_without_reading_its_unused_default(monkeypatch):
    fixture = inputs.default_path("ABOOK_G2P_CALIBRATION_FIXTURE")
    fixture.parent.mkdir(parents=True)
    fixture.write_bytes(b"synthetic-unused-export")
    real_hash = inputs.file_sha256

    def hash_only_consumed_files(path):
        assert path != fixture, "An unset optional export must not be read"
        return real_hash(path)

    monkeypatch.setattr(inputs, "file_sha256", hash_only_consumed_files)
    row = gate.input_preflight([gate.Check("android-unit")])
    item = next(item for item in row["evidence"]["inputs"] if item["variable"] == "ABOOK_G2P_CALIBRATION_FIXTURE")
    assert row["result"] == "PASS" and item["status"] == "SKIP"
