"""Native batch scheduling and crash contracts without a model or CUDA."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace, ModuleType

import numpy as np
import pytest

from abook.config import build_settings, validate_settings
from abook.pipeline import BookPipeline, PipelineStopped
from abook.tts import TTSCoordinator, VieNeuEngine, _PreparedTake
from abook.tts_pool import NativeSynthesis, native_batch_limit


class FakeEngine(VieNeuEngine):
    def __init__(self, settings):
        super().__init__(settings, lambda _message: None)
        self.batches, self.singles = [], []
        self.fail_item = None
        self.fail_batch = False

    def generate_many(self, takes):
        self.batches.append([t.spoken_row['stable_id'] for t in takes])
        if self.fail_batch:
            raise RuntimeError('synthetic batch failure')
        return [ValueError('synthetic item failure') if t.spoken_row['stable_id'] == self.fail_item
                else self.wave(t.seed) for t in takes]

    @staticmethod
    def wave(seed):
        return np.random.RandomState(seed % (2**32)).uniform(-0.1, 0.1, 24).astype(np.float32)

    def generate_one(self, row, profile, seed, **kwargs):
        self.singles.append(row['stable_id'])
        return self.wave(seed)


class Harness(TTSCoordinator):
    """Exercise the real scheduler; replace only model preparation and audio validation."""
    def __init__(self, tmp_path, size=4):
        self.settings = build_settings()
        self.settings['tts']['segment_batch_size'] = size
        self.log = lambda _message: None
        self.fake = FakeEngine(self.settings)
        self.root = tmp_path

    def release_inference_cache(self):
        pass

    def _voice_profile_for_row(self, row):
        return dict(id=row.get('voice_profile_id', 1), voice_key=row.get('voice', 'one'),
                    preset_name=row.get('voice', 'one'), engine='vieneu')

    def _prepare_take(self, row, seed_salt='', **kwargs):
        profile = self._voice_profile_for_row(row)
        return _PreparedTake(profile, self.generation_seed(row, seed_salt), dict(row), None,
                             None, {'max_new_frames': row.get('cap', 90),
                                    'temperature': row.get('temperature', .74)}, self.fake, 1.0)

    def synthesize_atomic(self, row, output, seed_salt='', *, _prepared=None,
                          _generated_audio=None, **kwargs):
        take = _prepared or self._prepare_take(row, seed_salt, **kwargs)
        wave = _generated_audio
        if wave is None:
            wave = self.fake.generate_one(row, take.profile, take.seed)
        output.write_bytes(wave.tobytes())
        return hashlib.sha256(output.read_bytes()).hexdigest(), {'id': row['stable_id']}, take.seed

    def jobs(self, rows):
        return [dict(row=dict(speaker='NARRATOR', **row), output=str(self.root / (row['stable_id']+'.wav')),
                     seed_salt='primary_0') for row in rows]


def test_group_voice_bucket_sampling_and_restore_order(tmp_path):
    h = Harness(tmp_path)
    rows = [dict(stable_id='a', text='Cốc trà mới.', voice='one'),
            dict(stable_id='b', text='Đèn bàn mới.', voice='two'),
            dict(stable_id='c', text='Bàn gỗ mới.', voice='one'),
            dict(stable_id='d', text='Một chiếc bàn để thử. '*6, voice='one'),
            dict(stable_id='e', text='Tờ giấy mới.', voice='one', temperature=.5)]
    result = h.synthesize_many(h.jobs(rows), limit=lambda: 4, before_batch=lambda: None)
    assert h.fake.batches == [['a', 'c'], ['b'], ['d'], ['e']]
    assert [item['stable_id'] for item in result] == ['a', 'b', 'c', 'd', 'e']
    for row, item in zip(rows, result):
        assert item['metrics']['id'] == row['stable_id']
        assert item['checksum'] == hashlib.sha256(h.fake.wave(item['seed']).tobytes()).hexdigest()


@pytest.mark.parametrize('whole_batch', [False, True])
def test_one_failure_retries_individually_without_losing_peers(tmp_path, whole_batch):
    h = Harness(tmp_path)
    h.fake.fail_item, h.fake.fail_batch = 'b', whole_batch
    jobs = h.jobs([dict(stable_id=s, text='Mẫu đọc thử mới.') for s in 'abc'])
    results = h.synthesize_many(jobs, limit=lambda: 4, before_batch=lambda: None)
    assert h.fake.singles == (['a', 'b', 'c'] if whole_batch else ['b'])
    assert all('error' not in result for result in results)


def test_stop_mid_batch_and_resume_only_uncommitted_items(tmp_path):
    h = Harness(tmp_path)
    jobs = h.jobs([dict(stable_id=s, text='Mẫu đọc thử mới.') for s in 'abcd'])
    # Simulate kill after one durable serial claim. Files alone are not completion.
    ledger = tmp_path / 'claims.json'
    ledger.write_text('{}', encoding='utf-8', newline='')
    original = h.synthesize_atomic
    def interrupted(row, output, *args, **kwargs):
        value = original(row, output, *args, **kwargs)
        if row['stable_id'] == 'a':
            ledger.write_text(json.dumps({'a': value[0]}), encoding='utf-8', newline='')
        elif row['stable_id'] == 'b':
            raise KeyboardInterrupt('synthetic crash before claim')
        return value
    h.synthesize_atomic = interrupted
    with pytest.raises(KeyboardInterrupt):
        h.synthesize_many(jobs, limit=lambda: 4, before_batch=lambda: None)
    assert (tmp_path / 'b.wav').exists()
    committed = json.loads(ledger.read_text(encoding='utf-8'))
    resumed = Harness(tmp_path, 2)
    result = resumed.synthesize_many([j for j in jobs if j['row']['stable_id'] not in committed],
                                   limit=lambda: 2, before_batch=lambda: None)
    assert [r['stable_id'] for r in result] == ['b', 'c', 'd']
    assert committed['a'] == hashlib.sha256((tmp_path / 'a.wav').read_bytes()).hexdigest()
    assert resumed.fake.batches == [['b', 'c'], ['d']]


def test_governor_stop_between_batches_propagates(tmp_path):
    h = Harness(tmp_path)
    calls = []
    def gate():
        calls.append(1)
        if len(calls) == 2:
            raise PipelineStopped('stop')
    jobs = h.jobs([dict(stable_id=s, text='Mẫu đọc thử mới.') for s in 'abcd'])
    with pytest.raises(PipelineStopped):
        h.synthesize_many(jobs, limit=lambda: 2, before_batch=gate)
    assert h.fake.batches == [['a', 'b']]


@pytest.mark.parametrize('bad', [None, np.array([]), np.array([float('nan')]), 'malformed'])
def test_invalid_waveform_isolated_to_its_item(tmp_path, bad):
    h = Harness(tmp_path)
    original = h.fake.generate_many
    def generate(takes):
        result = original(takes)
        result[1] = bad
        return result
    h.fake.generate_many = generate
    jobs = h.jobs([dict(stable_id=s, text='Mẫu đọc thử mới.') for s in 'abc'])
    result = h.synthesize_many(jobs, limit=lambda: 4, before_batch=lambda: None)
    assert h.fake.singles == ['b'] and all('error' not in r for r in result)


def test_seed_and_per_item_content_keys_ignore_batch_size_and_order(tmp_path):
    h = Harness(tmp_path)
    jobs = h.jobs([dict(stable_id=s, text='Mẫu đọc thử mới.') for s in 'abcd'])
    baseline = h.synthesize_many(jobs, limit=lambda: 1, before_batch=lambda: None)
    keys = {r['stable_id']: (r['seed'], r['checksum']) for r in baseline}
    for size in (2, 4, 8):
        h.settings['tts']['segment_batch_size'] = size
        results = h.synthesize_many(list(reversed(jobs)), limit=lambda: size, before_batch=lambda: None)
        assert {r['stable_id']: (r['seed'], r['checksum']) for r in results} == keys


def test_batch_one_preserves_single_item_dispatch():
    pipeline = object.__new__(BookPipeline)
    pipeline.settings = {'tts': {'segment_batch_size': 1, 'parallel_workers': 1}}
    assert pipeline._synthesis_pool() is None
    sentinel = object()
    pipeline.settings['tts']['parallel_workers'] = 3
    pipeline._tts_pool = sentinel
    assert pipeline._synthesis_pool() is sentinel


@pytest.mark.parametrize('vram,ram,scale,expected', [
    (8192, 16, 1, 8), (3072, 16, 1, 2), (8192, 7, 1, 2),
    (8192, 16, .25, 2), (None, 16, 1, 1), (8192, 0, 1, 1),
    (512, 3, 1, 1),
])
def test_resource_sizing(vram, ram, scale, expected):
    settings = build_settings()
    settings['tts']['segment_batch_size'] = 8
    snapshot = SimpleNamespace(gpu_free_mb=vram, gpu_total_mb=8192, free_ram_gb=ram)
    assert native_batch_limit(settings, snapshot, scale=scale) == expected


@pytest.mark.parametrize('key,value', [('segment_batch_size', 0), ('segment_batch_size', 9),
    ('segment_batch_item_ram_gb', float('nan')), ('segment_batch_bucket_chars', 0)])
def test_invalid_config(key, value):
    settings = build_settings()
    settings['tts'][key] = value
    with pytest.raises(ValueError):
        validate_settings(settings)


def test_row_rng_is_independent_of_order_and_never_advances_global_rng():
    import torch
    from abook.vieneu_batch import _RowRandom
    probs = torch.tensor([[.1, .2, .7], [.5, .3, .2]])
    state = torch.random.get_rng_state().clone()
    def draws(order):
        rngs = [torch.Generator(device='cpu').manual_seed(seed) for seed in order]
        sampler = _RowRandom(torch, rngs)
        p = probs if order == [13, 17] else probs.flip(0)
        return torch.cat([sampler.multinomial(p, 1) for _ in range(12)], dim=1)
    a, b = draws([13, 17]), draws([17, 13])
    assert torch.equal(a, b.flip(0))
    assert torch.equal(state, torch.random.get_rng_state())


def test_seeded_sdk_bridge_chunks_context_order_and_singleton(monkeypatch):
    import torch
    import abook.vieneu_batch as bridge
    from abook.readaloud import phoneme_policy

    seen = []
    class SDK:
        def _get_batch_engine(self):
            return SimpleNamespace(tts=SimpleNamespace(device='cpu'))
        def infer_batch(self, texts, voice, batch_size, **sampling):
            assert voice == 'one'
            flat = [chunk for text in texts for chunk in text.split('|')]
            waves = self._infer_chunks(flat, None, None, True, batch_size, sampling)
            result, cursor = [], 0
            for text in texts:
                n = len(text.split('|'))
                result.append(np.concatenate(waves[cursor:cursor+n]))
                cursor += n
            return result
    class Serving:
        def generate_batch(self, requests, **kwargs):
            seen.append([r['phonemes'] for r in requests])
            assert all(r['_abook_frame_cap'] in (40, 60) for r in requests)
            return [torch.rand(8, generator=r['_abook_rng']).numpy() for r in requests]
    sdk = ModuleType('vieneu.v3turbo')
    sdk.V3TurboVieNeuTTS = SDK
    sdk.normalize_to_chunks_v3_with_gaps = lambda text, max_chars: (text.split('|'), [])
    def phonemize(chunk):
        return chunk + ':' + phoneme_policy._case.spelling[1]
    sdk.phonemize_text_with_emotions = phonemize
    sdk.max_expected_frames = lambda ph: 100
    sdk._cap_frames = lambda sampling, cap: sampling
    package = ModuleType('vieneu')
    package.v3turbo = sdk
    monkeypatch.setitem(sys.modules, 'vieneu', package)
    monkeypatch.setattr(bridge, '_seeded_engine', lambda base: Serving())
    takes = [SimpleNamespace(spoken_row={'text': 'abc|de', '_source_text': 'A'}, seed=13, sampling={'max_new_frames': 40}),
             SimpleNamespace(spoken_row={'text': 'fghi', '_source_text': 'B'}, seed=17, sampling={'max_new_frames': 60})]
    together = bridge.infer_seeded_batch(SDK(), takes, 'one')
    assert seen[0] == ['de:A', 'abc:A']  # SDK phoneme length bucketing.
    for index, take in enumerate(takes):
        np.testing.assert_array_equal(together[index], bridge.infer_seeded_batch(SDK(), [take], 'one')[0])


def test_private_sdk_sampler_retry_ignores_draws_after_eos(monkeypatch):
    import torch
    from abook.vieneu_batch import _seeded_engine

    # A tiny SDK-shaped frame engine, exercising the real private-namespace bridge.
    acoustic = ModuleType('vieneu.v3_turbo_serve.batched_acoustic')
    acoustic.torch = torch
    exec('''
def _sample_batched(probabilities):
    return torch.multinomial(probabilities, num_samples=1)
def generate_frame_batched(probabilities):
    return _sample_batched(probabilities)
def max_expected_frames(phonemes):
    return 100
class Engine:
    use_fused = True
    def generate_batch(self, requests, **kwargs):
        return [max_expected_frames(r['phonemes']) for r in requests]
    def _generate_codes_batch(self, requests, *, use_cudagraph=False):
        assert not self.use_fused and not use_cudagraph
        return generate_frame_batched(torch.ones(len(requests), 7))
''', acoustic.__dict__)
    package = ModuleType('vieneu')
    serve = ModuleType('vieneu.v3_turbo_serve')
    serve.batched_acoustic = acoustic
    monkeypatch.setitem(sys.modules, 'vieneu', package)
    monkeypatch.setitem(sys.modules, 'vieneu.v3_turbo_serve', serve)
    original = acoustic.Engine()
    local = _seeded_engine(original)
    from abook.io_utils import stable_int
    requests = [dict(_abook_seed=seed, _abook_rng=torch.Generator().manual_seed(seed)) for seed in (13, 17)]
    expected_rng = torch.Generator().manual_seed(17)
    expected = [torch.multinomial(torch.ones(1, 7), 1, generator=expected_rng)]
    expected_rng.manual_seed(stable_int('vieneu-segment-retry-v1::17::1'))
    expected.append(torch.multinomial(torch.ones(1, 7), 1, generator=expected_rng))
    state = torch.random.get_rng_state().clone()
    first = local._generate_codes_batch(requests)
    torch.rand(200, generator=requests[1]['_abook_rng'])  # SDK samples finished rows until peers finish.
    retry = local._generate_codes_batch([requests[1]])
    assert torch.equal(first[1:], expected[0]) and torch.equal(retry, expected[1])
    assert original.use_fused is True
    assert torch.equal(state, torch.random.get_rng_state())
    assert local.generate_batch([dict(phonemes='a', _abook_frame_cap=20),
                                 dict(phonemes='b', _abook_frame_cap=60)]) == [20, 60]
    assert original.generate_batch([dict(phonemes='a')]) == [100]
    with pytest.raises(RuntimeError, match='Ambiguous'):
        local.generate_batch([dict(phonemes='a', _abook_frame_cap=20),
                              dict(phonemes='a', _abook_frame_cap=60)])


def test_same_bucket_can_share_forward_with_individual_frame_caps(tmp_path):
    h = Harness(tmp_path)
    jobs = h.jobs([dict(stable_id='a', text='Mẫu đọc thử mới.', cap=30),
                   dict(stable_id='b', text='Câu đọc thử dài hơn.', cap=90)])
    result = h.synthesize_many(jobs, limit=lambda: 4, before_batch=lambda: None)
    assert h.fake.batches == [['a', 'b']]
    assert all('error' not in r for r in result)


def test_real_sqlite_claim_crash_reopen_with_native_prefetch(tmp_path, monkeypatch):
    from abook.project import create_or_open_project
    from abook.io_utils import sha256_file
    from tests.test_pipeline_mock import _assign_locked_test_narrator, _plausible_duration
    from tests.audio_fixtures import quiet_edges

    source = tmp_path / 'input.txt'
    source.write_text('\n\n'.join([
        'Một chiếc cốc màu xanh nằm bên cạnh đèn bàn.',
        'Một chiếc hộp màu vàng nằm bên cạnh đèn bàn.',
        'Một chiếc bút màu tím nằm bên cạnh đèn bàn.',
    ]), encoding='utf-8', newline='')
    settings = build_settings(profile='balanced', overrides={'tts': {'segment_batch_size': 4},
        'analysis': {'enabled': False}, 'perceptual_qa': {'enabled': False}})
    paths, db, settings = create_or_open_project([source], tmp_path / 'out', settings, 'Batch test')
    def open_pipeline():
        pipeline = BookPipeline(paths=paths, db=db, settings=settings,
            pause_requested=lambda: False, stop_requested=lambda: False, emit=lambda *_: None)
        pipeline._resource_gate = lambda *_args, **_kwargs: SimpleNamespace(gpu_batch_scale=1)
        pipeline._progress = lambda *_args: None
        return pipeline
    pipeline = open_pipeline()
    pipeline._recover()
    pipeline._ensure_segments()
    _assign_locked_test_narrator(db)
    chapter = db.list_chapters()[0]
    rows = db.list_segments(chapter_id=int(chapter['id']))
    assert len(rows) == 3

    class RecordingEngine(FakeEngine):
        def load(self):
            self.tts, self.voices = object(), ['Xuân Vĩnh']
        def generate_many(self, takes):
            self.batches.append([t.spoken_row['stable_id'] for t in takes])
            return [self.read(t.spoken_row) for t in takes]
        def generate_one(self, row, profile, seed, **kwargs):
            self.singles.append(row['stable_id'])
            return self.read(row)
        def read(self, row):
            n = round(_plausible_duration(row['text']) * self.sample_rate)
            return quiet_edges(.06 * np.sin(np.arange(n) * (2*np.pi*220/self.sample_rate)), self.sample_rate)

    def bind(pipeline):
        coordinator = TTSCoordinator(settings, db, lambda *_: None)
        coordinator.engines['vieneu'] = RecordingEngine(settings)
        # This test exercises signal QA/atomic writes and SQLite, not the CTC model.
        original = coordinator.synthesize_atomic
        coordinator.synthesize_atomic = lambda *a, **kw: original(*a, **dict(kw, measure_word_break=False))
        pipeline.tts = coordinator
        return coordinator
    coordinator = bind(pipeline)
    prefetched = pipeline._prefetch_segment_batch(rows, seed_salt_prefix='primary',
        repair_short_utterance=False, delivery_mode='primary')
    assert len(prefetched) == 3
    pipeline._process_single_segment(rows[0], chapter, prefetched=prefetched[rows[0]['stable_id']])
    first = db.list_segments(chapter_id=int(chapter['id']))[0]
    checksum = first['wav_sha256']
    assert checksum == sha256_file(Path(first['wav_path']))
    # Kill after claiming a, leaving speculative files for b/c. Reopen the actual DB.
    from abook.database import ProjectDB
    db = ProjectDB(db.path)
    resumed = open_pipeline()
    resumed._recover()
    coordinator = bind(resumed)
    unfinished = [r for r in db.list_segments(chapter_id=int(chapter['id'])) if not r['wav_path']]
    assert [r['stable_id'] for r in unfinished] == [r['stable_id'] for r in rows[1:]]
    result = resumed._prefetch_segment_batch(unfinished, seed_salt_prefix='primary',
        repair_short_utterance=False, delivery_mode='primary')
    for row in unfinished:
        resumed._process_single_segment(row, chapter, prefetched=result[row['stable_id']])
    final = db.list_segments(chapter_id=int(chapter['id']))
    assert final[0]['wav_sha256'] == checksum
    assert all(r['wav_path'] for r in final)
    assert {s for batch in coordinator.engines['vieneu'].batches for s in batch} == {
        r['stable_id'] for r in unfinished}
