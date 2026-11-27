"""Receipt regressions with synthetic PCM and a deterministic fake encoder."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from abook import background_runner, cli
from abook import pipeline as pm
from abook import runtime_overlap as overlap
from abook.database import ProjectDB
from abook.io_utils import sha256_file
from abook.models import ResourceDecision, ResourceLevel
from tests.test_runtime_overlap import fake_encode
from tests.test_speed2_reuse import _exhausted


def _fixture(tmp_path, monkeypatch, *, publish=False):
    pipeline, chapter, row, _, verifier = _exhausted(tmp_path, source_text="Test!")
    monkeypatch.setattr(pipeline, '_grant_machine_acceptances', lambda _: None)
    monkeypatch.setattr(pm, 'assemble_chapter_atomic_with_metrics', fake_encode)
    if publish:
        pipeline._publish_verified_chapter(chapter)
    return pipeline, chapter, row, verifier


def _retry(pipeline):
    return cli._command_retry(SimpleNamespace(project_root=pipeline.paths.root, segment=None, note='Synthetic retry'))


def _assert_launches(pipeline, monkeypatch):
    class Launched(Exception):
        pass

    def launch(*args, **kwargs):
        raise Launched

    monkeypatch.setattr(cli, 'run_project_foreground', launch)
    with pytest.raises(Launched):
        cli._command_run(SimpleNamespace(project_root=pipeline.paths.root, foreground=True, json=True))
    monkeypatch.setattr(background_runner, '_spawn_detached_supervisor', launch)
    with pytest.raises(Launched):
        background_runner.start_background(pipeline.paths.root)
    monkeypatch.setattr(background_runner.BackgroundPaths, 'ensure_root', launch)
    with pytest.raises(Launched):
        background_runner.run_supervisor(pipeline.paths.root, 'synthetic-resume')


@pytest.mark.parametrize('overlapping', [False, True], ids=['failed_assembly_sealed', 'overlap_failure_sealed'])
def test_failed_assembly_resumes_without_recutting_exhausted_audio(tmp_path, monkeypatch, overlapping):
    pipeline, chapter, row, verifier = _fixture(tmp_path, monkeypatch)
    if overlapping:
        pipeline._assembly_has_next = True
        pipeline._assembly_pending = None
        pipeline._assembly_disabled = False
        pipeline.resources = SimpleNamespace(
            snapshot=lambda **_: SimpleNamespace(free_ram_gb=100., gpu_free_mb=16000, gpu_total_mb=16000),
            decide=lambda _: ResourceDecision(ResourceLevel.MAXIMUM, 'Synthetic resources'))

        def fail(*args, **kwargs):
            raise pm.AudioQualityError('Synthetic encoder interruption')

        monkeypatch.setattr(overlap, 'assemble_chapter_atomic_with_metrics', fail)
        with ThreadPoolExecutor(max_workers=1) as executor:
            pipeline._assembly_executor = executor
            pipeline._publish_verified_chapter(chapter)
            assert pipeline._assembly_pending is not None
            pipeline._finish_chapter_assembly()
        pipeline._assembly_executor = None
    else:
        pipeline._record_chapter_quality_failure(chapter, pm.AudioQualityError('Synthetic encoder interruption'))
    assert pipeline.db.list_chapters()[0]['status'] == 'failed'
    assert not Path(chapter['output_mp3']).exists()
    before = dict(pipeline.db.get_segment(int(row['id'])))
    candidates = [dict(c) for c in pipeline.db.list_segment_candidates()]
    assert _retry(pipeline).data['resume_required'] is True
    assert not ProjectDB.retry_noop_is_current(pipeline.db.path)
    _assert_launches(pipeline, monkeypatch)
    # Reopen SQLite and execute the actual chapter continuation with the same fake engines.
    pipeline.db = ProjectDB(pipeline.db.path)
    calls = len(pipeline.tts.calls), verifier.calls
    pipeline._process_chapter(pipeline.db.list_chapters()[0], verifier)
    assert Path(chapter['output_mp3']).is_file()
    assert pipeline.db.list_chapters()[0]['status'] == 'warning'
    assert (len(pipeline.tts.calls), verifier.calls) == calls
    assert dict(pipeline.db.get_segment(int(row['id']))) == before
    assert [dict(c) for c in pipeline.db.list_segment_candidates()] == candidates


@pytest.mark.parametrize('changed', ['mp3_missing', 'mp3_bytes', 'wav_missing', 'wav_bytes', 'candidate_wav_bytes'])
def test_published_receipt_yields_to_recovery_after_audio_loss(tmp_path, monkeypatch, changed):
    pipeline, chapter, row, _ = _fixture(tmp_path, monkeypatch, publish=True)
    assert _retry(pipeline).data['resume_required'] is False
    assert ProjectDB.retry_noop_is_current(pipeline.db.path)
    output = Path(chapter['output_mp3'])
    original_sha = sha256_file(output)
    if changed.startswith('mp3'):
        path = output
    elif changed.startswith('candidate'):
        path = Path(pipeline.db.list_segment_candidates()[0]['wav_path'])
    else:
        path = Path(pipeline.db.get_segment(int(row['id']))['wav_path'])
    stamp = path.stat()
    if changed.endswith('missing'):
        path.rename(path.with_suffix('.saved'))
    else:
        # Keep size and timestamps: only hashing current bytes detects this mutation.
        content = bytearray(path.read_bytes())
        content[-1] ^= 1
        path.write_bytes(content)
        os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert not ProjectDB.retry_noop_is_current(pipeline.db.path)
    _assert_launches(pipeline, monkeypatch)
    if changed.startswith('mp3'):
        calls = len(pipeline.tts.calls)
        pipeline._publish_verified_chapter(chapter)
        assert sha256_file(output) == original_sha
        assert len(pipeline.tts.calls) == calls
        assert _retry(pipeline).data['resume_required'] is False


@pytest.mark.parametrize('changed', ['missing_artifact', 'unverified', 'wrong_output', 'missing_qa', 'wrong_qa_sha'])
def test_terminal_status_without_publication_evidence_cannot_seal_receipt(tmp_path, monkeypatch, changed):
    pipeline, _, _, _ = _fixture(tmp_path, monkeypatch, publish=True)
    with pipeline.db.transaction() as conn:
        if changed == 'missing_artifact':
            conn.execute("DELETE FROM artifacts WHERE kind='chapter_mp3'")
        elif changed == 'unverified':
            conn.execute("UPDATE artifacts SET verified=0 WHERE kind='chapter_mp3'")
        elif changed == 'wrong_output':
            conn.execute("UPDATE chapters SET output_mp3=output_mp3 || '.other'")
        elif changed == 'missing_qa':
            conn.execute("DELETE FROM quality_checks WHERE scope='chapter'")
        else:
            conn.execute("UPDATE quality_checks SET artifact_sha256='wrong' WHERE scope='chapter'")
    assert _retry(pipeline).data['resume_required'] is True
    assert not ProjectDB.retry_noop_is_current(pipeline.db.path)


@pytest.mark.parametrize('state', ['closed', 'open'])
def test_take_session_reservations_are_not_committed_audio_artifacts(tmp_path, monkeypatch, state):
    pipeline, _, row, _ = _fixture(tmp_path, monkeypatch, publish=True)
    # Production keeps a closed journal at the reserved chunk path with no SHA.
    # The segment's committed WAV supplies its audio evidence independently.
    pipeline._write_take_session(row, {'state': state, 'snapshot': None, 'attempts': {}})
    assert _retry(pipeline).data['resume_required'] is (state == 'open')
    assert ProjectDB.retry_noop_is_current(pipeline.db.path) is (state == 'closed')


@pytest.mark.parametrize('state', ['reserved', 'failed', 'complete'])
def test_word_break_reservations_require_only_committed_audio(tmp_path, monkeypatch, state):
    pipeline, _, row, _ = _fixture(tmp_path, monkeypatch, publish=True)
    path = pipeline.paths.work / 'synthetic-word-break.wav'
    pipeline.db.register_artifact(artifact_key='synthetic-word-break', kind='word_break_candidate',
        path=path, sha256=None, verified=False, metadata={'state': 'reserved'})
    if state == 'complete':
        path.write_bytes(Path(pipeline.db.get_segment(int(row['id']))['wav_path']).read_bytes())
        pipeline.db.finish_word_break_retry('synthetic-word-break', checksum=sha256_file(path), result={})
    elif state == 'failed':
        pipeline.db.finish_word_break_retry('synthetic-word-break', result={})
    assert _retry(pipeline).data['resume_required'] is (state == 'reserved')
    assert ProjectDB.retry_noop_is_current(pipeline.db.path) is (state != 'reserved')
    if state == 'complete':
        content = bytearray(path.read_bytes())
        content[-1] ^= 1
        path.write_bytes(content)
        assert not ProjectDB.retry_noop_is_current(pipeline.db.path)
