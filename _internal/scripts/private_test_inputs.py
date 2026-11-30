"""Private test inputs: durable defaults and metadata-only release preflight.

Optional exports remain opt-in. A configured missing input is always an error,
including when another input in the same optional group has not been enabled.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import subprocess
from typing import Mapping

REPO = Path(__file__).resolve().parents[2]


def corpus_root() -> Path:
    """Use the main Git checkout's private repository, independent of scratch cwd."""
    common = subprocess.run(
        ["git", "-C", str(REPO), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=30,
    ).stdout.strip()
    return Path(common).parent / "Corpus"


@dataclass(frozen=True)
class Input:
    variable: str
    relative: str
    consumers: tuple[str, ...]
    kind: str = "file"
    automatic: bool = False
    requires: str = ""
    rebuild: str = "Restore the verified private backup at this path; see docs/RELEASING.md."


ANDROID = ("android-unit", "android-snapshots")
INPUTS = (
    Input("ABOOK_ANDROID_SIGNING", "keys/android-release.properties", ANDROID, automatic=True,
          rebuild="Restore the original signing properties and keystore from the private key backup; never generate a replacement release key."),
    Input("G2PGATE_CALIBRATION_SOURCE", "g2pgate/clips.json", ("pytest",),
          rebuild="Restore all 442 original clips from the private backup; validate source_sha256 against calibration_context.json. Hashes alone cannot reconstruct text."),
    Input("G2PGATE_CALIBRATION_FIXTURE", "g2pgate/calibration_context.json", ("pytest",),
          requires="G2PGATE_CALIBRATION_SOURCE"),
    Input("ABOOK_G2P_CALIBRATION_FIXTURE", "g2pgate/calibration_parity.json", ANDROID,
          rebuild="Restore original clips/context, run scripts/generate_g2p_parity.py --private-only --private, then set ABOOK_G2P_CALIBRATION_FIXTURE=<Corpus>/g2pgate/calibration_parity.json (tests/data/g2pgate/README.md)."),
    Input("ABOOK_G2P_OCCURRENCE_FIXTURE", "g2pgate/occurrences.json", ANDROID,
          rebuild="Run scripts/generate_g2p_parity.py --private-only --occurrence-out <Corpus>/g2pgate/occurrences.json (gate generates a fresh durable copy when unset)."),
    Input("ABOOK_READING_PARITY", "reading_parity/corpus.jsonl", ANDROID,
          rebuild="Run scripts/generate_reading_parity.py --output <Corpus>/reading_parity/corpus.jsonl; use the original frozen private source population for the 691890-row contract."),
    Input("ABOOK_IMPORT_CORPUS", "import_parity/sources", ANDROID, "path-list",
          rebuild="Restore original import sources under <Corpus>/import_parity/sources; set ABOOK_IMPORT_CORPUS to the path list and ABOOK_IMPORT_DUMP to a private output directory."),
    Input("ABOOK_CORPUS", "", ("pytest", "public-fixtures"), "directory", automatic=True,
          rebuild="Restore/clone the private Corpus repository at the main checkout's Corpus directory."),
    Input("ABOOK_PQ_EVAL_ROOT", "test_inputs/speaker_pass", ("pytest",), "directory", automatic=True,
          rebuild="Restore b9lps1234 and b41s1234 project.sqlite3 snapshots using tests/fixtures/speaker_pass/real.json root_pattern/tag/chapter layout; no model run is needed."),
    Input("ABOOK_AUDIOCPP_VOICES", "test_inputs/vieneu/voices", ("pytest",), "directory",
          rebuild="Restore the pinned AudioCpp voice export with ref_codes.txt and speaker.emb.txt per voice; see test_readaloud_vieneu_gguf.py."),
    Input("ABOOK_VIENEU383_PRESETS", "test_inputs/vieneu/presets.json", ("pytest",),
          rebuild="Restore presets.json from the pinned VieNeu 3.8.3 voice package, paired with ABOOK_AUDIOCPP_VOICES."),
    Input("ABOOK_SUPERTONIC_MODEL", "test_inputs/supertonic", ("pytest", *ANDROID), "directory",
          rebuild="Restore the pinned Supertonic model package including voice_styles; use scripts/supertonic_android_fixtures.py --help for the desktop fixture builder."),
    Input("ABOOK_WORD_ALIGN_TEST_DIR", "test_inputs/word_align/package", ("pytest",), "directory", automatic=True,
          rebuild="Restore the pinned word alignment package (model/config/tokenizer) checked by abook.webui.word_timing._complete."),
    Input("ABOOK_TEST_MUSIC_ROOT", "test_inputs/music", ("pytest",), "directory", automatic=True,
          rebuild="Restore music metadata, audio and audio_incompetech from the private measurement backup; do not synthesize replacements for reference tracks."),
    Input("ABOOK_TEST_MUSIC_PACKAGE", "test_inputs/music/package", ("pytest",), "directory", automatic=True,
          rebuild="Restore the pinned abook_music_student package (onnx/torch/muq as needed); test_music_student.py and test_music_valence.py check completeness."),
)
BY_VARIABLE = {item.variable: item for item in INPUTS}


def default_path(variable: str) -> Path:
    return corpus_root() / BY_VARIABLE[variable].relative


def input_path(variable: str) -> Path:
    value = os.environ.get(variable)
    return Path(value) if value is not None else default_path(variable)


def is_public_path(path: Path) -> bool:
    resolved = path.resolve()
    corpus = corpus_root().resolve()
    # Corpus is an independently versioned, ignored private checkout even when
    # the gate is invoked from the main public checkout rather than a worktree.
    private = (corpus / ".git").exists() and resolved.is_relative_to(corpus)
    return resolved.is_relative_to(REPO.resolve()) and not private


def require_configured(variable: str, *, directory: bool = False) -> Path | None:
    """Standalone tests must not silently skip a stale explicit override."""
    value = os.environ.get(variable)
    if value is None:
        return None
    path = Path(value)
    if not path.is_absolute():
        raise ValueError(f"Private input missing or ambiguous: {variable}={value!r}. Use an absolute durable path. {BY_VARIABLE[variable].rebuild}")
    present = bool(value.strip()) and (path.is_dir() if directory else path.is_file())
    if not present:
        raise ValueError(f"Private input missing: {variable}={value!r}. {BY_VARIABLE[variable].rebuild}")
    return path


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def preflight(selected: set[str], env: Mapping[str, str] | None = None) -> list[dict]:
    """Inspect only paths/bytes; never deserialize or print private payloads."""
    env = os.environ if env is None else env
    if not any(selected.intersection(item.consumers) for item in INPUTS):
        return []
    corpus = corpus_root()
    rows = []
    for item in INPUTS:
        consumers = sorted(selected.intersection(item.consumers))
        if not consumers:
            continue
        configured = item.variable in env
        value = env.get(item.variable, str(corpus / item.relative))
        needed = configured or item.automatic or bool(item.requires and item.requires in env)
        generated = item.variable == "ABOOK_G2P_OCCURRENCE_FIXTURE" and not configured
        paths = value.split(os.pathsep) if item.kind == "path-list" else [value]
        row = dict(variable=item.variable, path=value, default=str(corpus / item.relative), consumers=consumers,
                   configured=configured, kind=item.kind, rebuild=item.rebuild, files=[])
        try:
            for raw in paths:
                path = Path(raw)
                present = bool(raw.strip()) and (path.is_file() if item.kind == "file" else path.exists())
                if item.kind == "directory":
                    present = bool(raw.strip()) and path.is_dir()
                row["files"].append(dict(path=raw, exists=present,
                                         sha256=file_sha256(path) if needed and present and path.is_file() else None))
            present = bool(paths) and all(p["exists"] for p in row["files"])
            if configured and value.strip() and any(not Path(raw).is_absolute() for raw in paths):
                row.update(status="FAIL", reason=f"Configured input missing or ambiguous: {item.variable}={value!r}. Use absolute durable paths so pytest and Gradle consume the same files. {item.rebuild}")
            elif configured and (not value.strip() or not present):
                row.update(status="FAIL", reason=f"Configured input missing: {item.variable}={value!r}. {item.rebuild}")
            elif needed and item.requires and item.requires in env and not present:
                row.update(status="FAIL", reason=f"Required companion missing: {item.variable}={value!r}. {item.rebuild}")
            elif generated:
                row.update(status="GENERATED", reason="Gate generates current desktop occurrence parity under private Corpus/g2pgate/generated before Gradle.")
            elif not needed or not present:
                row.update(status="SKIP", reason="Optional input not configured" if not needed else "Optional durable default absent")
            else:
                row.update(status="PASS", reason="Input exists; file SHA-256 recorded without payload")
        except OSError as exc:
            if needed:
                row.update(status="FAIL", reason=f"Cannot read input metadata: {item.variable}={value!r} ({type(exc).__name__}). {item.rebuild}")
            else:
                row.update(status="GENERATED" if generated else "SKIP", reason="Optional input not configured; unused default metadata unavailable")
        rows.append(row)
    # Paired integrations cannot be accidentally recorded as a successful replay.
    for left, right in (("ABOOK_AUDIOCPP_VOICES", "ABOOK_VIENEU383_PRESETS"),):
        if (left in env) != (right in env):
            for row in rows:
                if row["variable"] in (left, right):
                    row.update(status="FAIL", reason=f"Set both {left} and {right}; see docs/RELEASING.md.")
    if selected.intersection(ANDROID) and "ABOOK_IMPORT_CORPUS" in env and not env.get("ABOOK_IMPORT_DUMP", "").strip():
        next(row for row in rows if row["variable"] == "ABOOK_IMPORT_CORPUS").update(
            status="FAIL", reason="ABOOK_IMPORT_CORPUS requires ABOOK_IMPORT_DUMP (private output directory); see docs/RELEASING.md.")
    return rows
