"""Retry launch and decode reuse contracts, using synthetic inputs and fake engines."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from abook import background_runner, cli
from abook.asr import WhisperVerifier
from abook.config import build_settings
from abook.database import ProjectDB
from tests.test_speed2_reuse import _exhausted


def _terminal(tmp_path):
    from unittest.mock import patch
    from tests.test_runtime_overlap import fake_encode
    pipeline, chapter, row, _, _ = _exhausted(tmp_path, source_text='Test!')
    with patch.object(pipeline, '_grant_machine_acceptances', lambda _: None), patch(
            'abook.pipeline.assemble_chapter_atomic_with_metrics', fake_encode):
        pipeline._publish_verified_chapter(chapter)
    return pipeline, row


def _retry(pipeline):
    return cli._command_retry(SimpleNamespace(project_root=pipeline.paths.root, segment=None, note='test'))


def test_noop_retry_survives_reopen_and_never_launches(tmp_path, monkeypatch, capsys):
    pipeline, row = _terminal(tmp_path)
    before = dict(pipeline.db.get_segment(int(row['id'])))
    candidates = [dict(c) for c in pipeline.db.list_segment_candidates()]
    result = _retry(pipeline)
    assert result.exit_code == cli.EXIT_NO_WORK == 5
    assert result.data == {'segment': None, 'reset': [], 'count': 0,
                           'outcome': 'noop', 'resume_required': False}
    cli._print_json_result('retry', result)
    envelope = json.loads(capsys.readouterr().out)
    assert envelope['ok'] is False and envelope['exit_code'] == 5
    pipeline.db = ProjectDB(pipeline.db.path)
    def forbidden(*args, **kwargs):
        pytest.fail('No-op created a worker or supervisor')
    monkeypatch.setattr(background_runner, '_spawn_detached_supervisor', forbidden)
    monkeypatch.setattr(cli, 'run_project_foreground', forbidden)
    for foreground in (False, True):
        result = cli._command_run(SimpleNamespace(project_root=pipeline.paths.root, foreground=foreground))
        assert result.exit_code == cli.EXIT_NO_WORK
    assert background_runner.run_supervisor(pipeline.paths.root, 'direct-noop') == 5
    with pytest.raises(background_runner.BackgroundNoWork):
        background_runner.start_background(pipeline.paths.root)
    assert dict(pipeline.db.get_segment(int(row['id']))) == before
    assert [dict(c) for c in pipeline.db.list_segment_candidates()] == candidates
    assert not background_runner.BackgroundPaths.for_project(pipeline.paths.root).state.exists()
    assert pipeline.db.book()['run_generation'] == 0


@pytest.mark.parametrize('change', ['reading', 'voice', 'settings', 'candidate', 'text', 'overrides', 'disk_settings'])
def test_new_inputs_invalidate_receipt_and_reach_launch(tmp_path, monkeypatch, change):
    pipeline, row = _terminal(tmp_path)
    assert _retry(pipeline).data['resume_required'] is False
    db = pipeline.db
    if change == 'reading':
        db.set_listener_pronunciation(surface='Synthetic', normalized_surface='synthetic',
                                     spoken_form='Changed', source='listener')
    elif change in ('disk_settings', 'overrides'):
        name = 'book_settings.json' if change == 'disk_settings' else 'overrides.json'
        with (pipeline.paths.root / name).open('w', encoding='utf-8', newline='') as handle:
            handle.write('{}')
    else:
        with db.transaction() as conn:
            if change == 'voice':
                conn.execute("UPDATE voice_profiles SET preset_name='New preset'")
            elif change == 'settings':
                settings = json.loads(db.book()['settings_json'])
                settings['tts']['max_retries'] += 1
                conn.execute('UPDATE book SET settings_json=?', (json.dumps(settings),))
            elif change == 'candidate':
                # A newly allocated row must reopen launch even with identical audio/text.
                columns = [r[1] for r in conn.execute('PRAGMA table_info(segment_candidates)') if r[1] != 'id']
                existing = dict(conn.execute('SELECT * FROM segment_candidates ORDER BY id DESC LIMIT 1').fetchone())
                existing.update(repair_round=2, repair_budget=3, state='generating',
                                wav_path=str(pipeline.paths.root / 'work/candidates/new.wav'),
                                beam_check_id=None, beam_result_json=None, greedy_check_id=None,
                                greedy_result_json=None, promoted_at=None, final_check_id=None)
                conn.execute('INSERT INTO segment_candidates (' + ','.join(columns) + ') VALUES (' +
                             ','.join('?' for _ in columns) + ')', tuple(existing[c] for c in columns))
            else:
                conn.execute("UPDATE segments SET listener_text='Changed synthetic input'")
    assert not ProjectDB.retry_noop_is_current(db.path)
    class Launched(Exception):
        pass
    def spawn(*args, **kwargs):
        raise Launched
    monkeypatch.setattr(background_runner, '_spawn_detached_supervisor', spawn)
    with pytest.raises(Launched):
        background_runner.start_background(pipeline.paths.root)


def test_unfinished_work_cannot_receive_noop_launch_receipt(tmp_path):
    pipeline, row = _terminal(tmp_path)
    with pipeline.db.transaction() as conn:
        conn.execute("UPDATE chapters SET status='pending'")
    assert _retry(pipeline).data['resume_required'] is True
    assert not ProjectDB.retry_noop_is_current(pipeline.db.path)


def test_pending_override_before_retry_still_requires_resume(tmp_path):
    pipeline, _ = _terminal(tmp_path)
    with (pipeline.paths.root / 'overrides.json').open('w', encoding='utf-8', newline='') as handle:
        json.dump({'pronunciations': {'synthetic': {'surface': 'Synthetic', 'spoken_form': 'Changed',
                                                  'requested_at': 123}}}, handle)
    assert _retry(pipeline).data['resume_required'] is True


def test_override_arriving_during_receipt_check_still_requires_resume(tmp_path, monkeypatch):
    import abook.listener_overrides as overrides_module
    pipeline, _ = _terminal(tmp_path)
    original = overrides_module.read_overrides
    def arriving(root):
        old = original(root)
        with (Path(root) / 'overrides.json').open('w', encoding='utf-8', newline='') as handle:
            json.dump({'lines': {'synthetic': {'text': 'New synthetic input', 'requested_at': 123}}}, handle)
        return old
    monkeypatch.setattr(overrides_module, 'read_overrides', arriving)
    assert _retry(pipeline).data['resume_required'] is True
    assert not ProjectDB.retry_noop_is_current(pipeline.db.path)


def test_changed_disk_settings_before_retry_cannot_be_sealed_as_noop(tmp_path):
    pipeline, _ = _terminal(tmp_path)
    with (pipeline.paths.root / 'book_settings.json').open('w', encoding='utf-8', newline='') as handle:
        handle.write('{}')
    assert _retry(pipeline).data['resume_required'] is True


def test_retry_of_completed_book_without_failures_does_not_create_work(tmp_path):
    pipeline, _ = _terminal(tmp_path)
    with pipeline.db.transaction() as conn:
        conn.execute("UPDATE segments SET status='warning'")
        conn.execute("UPDATE chapters SET status='warning'")
    pipeline.db.update_book(status='completed')
    result = _retry(pipeline)
    assert result.exit_code == 5 and result.data['resume_required'] is False
    assert pipeline.db.list_segments()[0]['status'] == 'warning'


def test_source_change_and_observability_do_not_hide_new_work(tmp_path):
    pipeline, _ = _terminal(tmp_path)
    assert _retry(pipeline).data['resume_required'] is False
    pipeline.db.event('info', 'OBSERVATION', 'Read-only observation', {})
    assert ProjectDB.retry_noop_is_current(pipeline.db.path)
    source = Path(pipeline.db.list_chapters()[0]['input_path'])
    with source.open('a', encoding='utf-8', newline='') as handle:
        handle.write('\nSynthetic source edit.')
    assert not ProjectDB.retry_noop_is_current(pipeline.db.path)


class Model:
    def __init__(self, text='Synthetic test input', impossible=False, error=None):
        self.text, self.impossible, self.error = text, impossible, error
        self.calls = []

    def transcribe(self, audio, **options):
        self.calls.append(options)
        if self.error:
            raise self.error
        return {'text': self.text, 'segments': [{'end': 1000 if self.impossible else 0.5}]}


def _verifier(tmp_path, *, text='Synthetic test input', impossible=False, engine='openai'):
    settings = build_settings(overrides={'asr': {'engine': engine, 'device': 'cpu'}})
    verifier = WhisperVerifier(settings, lambda _: None)
    verifier.model = Model(text, impossible)
    path = tmp_path / 'fake.wav'
    sf.write(path, np.linspace(-0.1, 0.1, 16000, dtype=np.float32), 16000, subtype='PCM_16')
    return verifier, path


def test_primary_confirmation_reuses_decode_but_scores_twice(tmp_path, monkeypatch):
    verifier, path = _verifier(tmp_path)
    evaluations = []
    evaluate = verifier._evaluate_transcript
    def score(*args):
        evaluations.append(1)
        return evaluate(*args)
    monkeypatch.setattr(verifier, '_evaluate_transcript', score)
    primary = verifier.verify('Synthetic test input', path)
    confirmation = verifier.verify('Synthetic test input', path, confirmation=True)
    assert len(verifier.model.calls) == 1
    assert len(evaluations) == 2
    assert primary['decode_provenance']['cache_hit'] is False
    assert confirmation['decode_provenance']['cache_hit'] is True
    assert confirmation['decode_provenance']['independent_decode'] is False
    assert primary['decode_provenance']['source_decode_id'] == confirmation['decode_provenance']['source_decode_id']
    assert {k: v for k, v in primary.items() if k != 'decode_provenance'} == {
        k: v for k, v in confirmation.items() if k != 'decode_provenance'}


@pytest.mark.parametrize('changed', ['audio', 'duration', 'mode', 'context', 'variant', 'postprocess',
                                    'model', 'model_settings', 'policy', 'text', 'compute_type', 'device', 'engine'])
def test_each_effective_key_component_invalidates(tmp_path, changed):
    verifier, path = _verifier(tmp_path)
    audio = np.zeros(16000, dtype=np.float32)
    scope = {'context': 'direct', 'variant': 'locked', 'postprocess': 'none', 'policy': 'p1', 'text': 'Synthetic'}
    verifier._decode_cache_scope = scope
    verifier._transcribe_audio(audio, 1., confirmation=False)
    model = verifier.model
    duration, confirmation = 1., False
    if changed == 'audio':
        audio[0] = 0.1
    elif changed == 'duration':
        duration = 1.1
    elif changed == 'mode':
        verifier.settings['beam_minimum_seconds'] = 0
    elif changed == 'model':
        verifier.model = Model()
    elif changed == 'model_settings':
        verifier.settings['model'] = 'different-model'
    elif changed == 'compute_type':
        verifier.settings['compute_type'] = 'int8'
    elif changed == 'device':
        verifier.device = 'fake-device'
    elif changed == 'engine':
        verifier.engine = 'faster'
        verifier._transcribe_faster = lambda *args: 'Synthetic test input'
    else:
        scope[changed] = 'changed'
    verifier._transcribe_audio(audio, duration, confirmation=confirmation)
    assert verifier._last_decode_provenance['cache_hit'] is False
    if changed not in ('model', 'engine'):
        assert len(model.calls) == 2


@pytest.mark.parametrize('text,impossible', [('Synthetic test input', False), ('Different response', False),
                                           ('Synthetic test input', True)])
def test_verdict_and_metrics_identical_with_cache_enabled_or_disabled(tmp_path, text, impossible):
    verifier, path = _verifier(tmp_path, text=text, impossible=impossible)
    outputs = []
    for enabled in (False, True):
        verifier._decode_cache.clear()
        verifier.decode_cache_enabled = enabled
        outputs.append([verifier.verify('Synthetic test input', path, confirmation=confirmation)
                        for confirmation in (False, True)])
    for output in outputs:
        for result in output:
            result.pop('decode_provenance')
    assert outputs[0] == outputs[1]


def test_beam_confirmation_remains_distinct_and_repeat_context_is_distinct(tmp_path):
    verifier, path = _verifier(tmp_path)
    verifier.settings['beam_minimum_seconds'] = 0
    verifier.verify('Synthetic test input', path)
    verifier.verify('Synthetic test input', path, confirmation=True)
    assert len(verifier.model.calls) == 2
    assert 'beam_size' in verifier.model.calls[0]
    assert 'beam_size' not in verifier.model.calls[1]
    verifier.verify_repeated_short('Synthetic', path, confirmation=True)
    assert len(verifier.model.calls) == 3


def test_exception_not_cached_and_restart_requires_fresh_decode(tmp_path):
    verifier, path = _verifier(tmp_path)
    verifier.model.error = RuntimeError('fake decode failure')
    for _ in range(2):
        with pytest.raises(RuntimeError, match='fake decode failure'):
            verifier._transcribe_audio(np.zeros(1, dtype=np.float32), 1., confirmation=False)
    assert len(verifier.model.calls) == 2 and not verifier._decode_cache
    verifier.model.error = None
    first = verifier.verify('Synthetic test input', path)
    resumed, _ = _verifier(tmp_path)
    second = resumed.verify('Synthetic test input', path, confirmation=True)
    assert first['verdict'] == second['verdict']
    assert second['decode_provenance']['cache_hit'] is False
    resumed.verify('Synthetic test input', path, confirmation=True)
    assert len(resumed.model.calls) == 1


def test_pipeline_records_honest_cache_provenance(tmp_path):
    from tests.test_pipeline_mock import _asr_signal_pipeline
    pipeline, _, row, _ = _asr_signal_pipeline(tmp_path, repair_rounds=0)
    verifier = WhisperVerifier(pipeline.settings, lambda _: None)
    verifier.engine = 'openai'
    verifier.device = 'cpu'
    verifier.model = Model(pipeline._spoken_text_and_anchors(dict(row))[0])
    verifier.settings['beam_minimum_seconds'] = 100
    results = []
    for confirmation in (False, True):
        pipeline._decode_audio_candidate(dict(row), verifier, confirmation=confirmation,
                                         repair_round=None, delivery_mode='primary', evidence_sink=results)
    assert len(verifier.model.calls) == 1
    assert [r['decode_provenance']['cache_hit'] for r in results] == [False, True]
    with pipeline.db.connect() as conn:
        stored = conn.execute("SELECT metrics_json FROM quality_checks WHERE stage='segment_asr_decode_v1' ORDER BY id").fetchall()
    assert [json.loads(r[0])['decode_provenance']['cache_hit'] for r in stored] == [False, True]


def test_faster_effective_request_reuse_and_repeat_reuse(tmp_path):
    from tests.test_asr_engine_choice import _FasterSegment, _verifier as faster_verifier
    verifier, model = faster_verifier([_FasterSegment('Synthetic', 0., 0.5)], beam_minimum_seconds=100.)
    path = tmp_path / 'repeat.wav'
    sf.write(path, np.zeros(1600, dtype=np.float32), 16000, subtype='PCM_16')
    first = verifier.verify_repeated_short('Synthetic', path)
    second = verifier.verify_repeated_short('Synthetic', path, confirmation=True)
    assert len(model.calls) == 1
    assert first['decode_provenance']['effective_options']['beam_size'] == 1
    assert second['decode_provenance']['cache_hit'] is True
    assert first['verdict'] == second['verdict']


def test_cache_is_bounded_and_unload_discards_results(tmp_path, monkeypatch):
    import abook.asr as asr_module
    verifier, _ = _verifier(tmp_path)
    for index in range(129):
        verifier._transcribe_audio(np.array([index], dtype=np.float32), 1., confirmation=False)
    assert len(verifier._decode_cache) == 128
    monkeypatch.setattr(asr_module, 'trim_process_working_set', lambda: None)
    verifier.unload()
    assert not verifier._decode_cache


def test_collapsed_repeat_evidence_retains_derived_decode_provenance(tmp_path, monkeypatch):
    import abook.pipeline as pipeline_module
    from tests.test_pipeline_mock import _asr_signal_pipeline
    pipeline, _, row, _ = _asr_signal_pipeline(tmp_path, repair_rounds=0)
    raw = {'passed': False, 'verdict': 'mismatch', 'transcript': 'Synthetic',
           'similarity': 0., 'wer': 1., 'reason': 'ASR_MISMATCH', 'repairable': False,
           'decode_provenance': {'request_sha256': 'fake-key', 'cache_hit': True,
                                 'independent_decode': False, 'source_decode_id': 'repeat-source'}}
    verifier = SimpleNamespace(verify=lambda *a, **k: copy.deepcopy(raw),
                               can_verify_repeated_short=lambda *a: True,
                               verify_repeated_short=lambda *a, **k: copy.deepcopy(raw))
    collapsed = {**raw, 'passed': True, 'verdict': 'pass', 'reason': 'ok',
                 'requested_repeat_count': 3, 'effective_repeat_count': 1}
    collapsed.pop('decode_provenance')  # The real rescoring helper constructs fresh QA metrics.
    monkeypatch.setattr(pipeline_module, 'adjudicate_collapsed_repeated_short',
                        lambda *a, **k: copy.deepcopy(collapsed))
    evidence = []
    pipeline._decode_audio_candidate(dict(row), verifier, confirmation=True, repair_round=None,
                                     delivery_mode='primary', evidence_sink=evidence)
    derived = evidence[-1]['decode_provenance']
    assert derived['cache_hit'] is True
    assert derived['source_decode_id'] == 'repeat-source'
    assert derived['independent_decode'] is False
    assert derived['derived_from_context'] == 'repeat3'


def test_sqlite_resume_between_primary_and_confirmation_keeps_qa_and_lineage(tmp_path):
    from tests.test_pipeline_mock import _asr_signal_pipeline
    pipeline, _, row, _ = _asr_signal_pipeline(tmp_path, repair_rounds=0)
    results = []
    models = []
    for confirmation in (False, True):
        # Simulate process loss after the first decode evidence was committed.
        pipeline.db = ProjectDB(pipeline.db.path)
        verifier = WhisperVerifier(pipeline.settings, lambda _: None)
        verifier.engine, verifier.device = 'openai', 'cpu'
        verifier.settings['beam_minimum_seconds'] = 100
        verifier.model = Model(pipeline._spoken_text_and_anchors(dict(row))[0])
        models.append(verifier.model)
        pipeline._decode_audio_candidate(dict(row), verifier, confirmation=confirmation,
                                         repair_round=None, delivery_mode='primary', evidence_sink=results)
    assert [len(m.calls) for m in models] == [1, 1]
    assert [r['decode_provenance']['cache_hit'] for r in results] == [False, False]
    assert results[0]['verdict'] == results[1]['verdict']
    assert results[0]['decode_provenance']['source_decode_id'] != results[1]['decode_provenance']['source_decode_id']
    with pipeline.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM quality_checks WHERE stage='segment_asr_decode_v1'").fetchone()[0] == 2
