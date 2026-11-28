"""RAM admission and retirement with synthetic engines, payloads and memory."""
from types import SimpleNamespace
from pathlib import Path

import pytest

from abook import tts_pool as module
from abook.tts_pool import SynthesisPool, TTS_WORKER_RAM_GB, workers_for_ram


class RAM:
    def __init__(self, free):
        self.free = free

    def __call__(self):
        return self.free


class Result:
    def __init__(self, value, ready=True):
        self.value, self.done = value, ready

    def ready(self):
        return self.done

    def get(self):
        assert self.done
        return self.value


class Context:
    def __init__(self, ram):
        self.ram = ram
        self.events = []
        self.lanes = []
        self.payloads = []
        self.drop_once = False
        self.startup_drop = False

    def Semaphore(self, count):
        return SimpleNamespace(acquire=lambda: None)

    def Pool(self, **kwargs):
        assert kwargs['processes'] == 1
        if self.lanes:
            previous = self.lanes[-1]
            assert previous.ready_seen or previous._pool[0].exitcode is not None, 'overlapping model loads'
        lane = Lane(self, len(self.lanes))
        self.lanes.append(lane)
        return lane


class Lane:
    def __init__(self, context, index):
        self.context, self.index = context, index
        self.ready_seen = False
        self._pool = [SimpleNamespace(pid=index+100, exitcode=None)]
        self.context.ram.free -= TTS_WORKER_RAM_GB
        self.context.events.append(('load', index))

    def apply_async(self, function, args=()):
        if function is module._worker_ready:
            self.ready_seen = True
            self.context.events.append(('ready', self.index))
            if self.context.startup_drop:
                self.context.ram.free -= 6
                self.context.startup_drop = False
            return Result(True)
        payload = args[0]
        self.context.payloads.append((self.index, payload))
        self.context.events.append(('job', self.index, payload['row']['stable_id']))
        if self.context.drop_once and self.index == 2:
            self.context.drop_once = False
            self.context.ram.free = 3
            return Result(None, ready=False)
        return Result({'stable_id': payload['row']['stable_id'], 'seed': payload['seed'],
                       'salt': payload['seed_salt'], 'kwargs': payload['kwargs']})

    def terminate(self):
        self.context.events.append(('terminate', self.index))
        self.context.ram.free += TTS_WORKER_RAM_GB
        for process in self._pool:
            process.exitcode = -15

    def close(self):
        self.terminate()

    def join(self):
        self.context.events.append(('join', self.index))


def make_pool(monkeypatch, free=24, workers=3):
    ram = RAM(free)
    context = Context(ram)
    monkeypatch.setattr(module.mp, 'get_context', lambda _method: context)
    pool = SynthesisPool({'resources': {'min_free_ram_gb': 3.5}}, Path('synthetic.sqlite'),
                         workers=workers, available_ram=ram, poll_seconds=0.01)
    return pool, ram, context


@pytest.mark.parametrize('total,available,expected', [
    (8, 4.5, 0), (8, 6, 0), (16, 9.1, 0), (16, 9.6, 0),
    (16, 12, 0), (16, 12.5, 2), (32, 15, 2), (32, 16.5, 3), (32, 24, 3),
])
def test_available_ram_table(total, available, expected):
    # Total capacity is descriptive; available RAM already includes the retained parent.
    assert available <= total
    assert workers_for_ram(3, available, 3.5, TTS_WORKER_RAM_GB) == expected


@pytest.mark.parametrize('free', [0, -1, float('nan'), float('inf')])
def test_unknown_ram_does_not_authorize_model_copies(free):
    assert workers_for_ram(3, free, 3.5, TTS_WORKER_RAM_GB) == 0


def test_loads_wait_for_ready_and_fresh_memory(monkeypatch):
    pool, ram, context = make_pool(monkeypatch, free=15)
    try:
        pool.start()
        assert pool.workers == 2
        assert context.events == [('load', 0), ('ready', 0), ('load', 1), ('ready', 1)]
        assert ram.free == 7
    finally:
        pool.close()


def test_memory_changed_after_first_ready_prevents_second_load(monkeypatch):
    pool, ram, context = make_pool(monkeypatch, free=15)
    context.startup_drop = True
    try:
        pool.start()
        assert len(context.lanes) == 1
        assert pool.workers == 1
        assert ram.free == 5
    finally:
        pool.close()


def test_restart_remeasures_retained_parent_and_external_allocations(monkeypatch):
    pool, ram, context = make_pool(monkeypatch)
    pool.start()
    assert pool.workers == 3
    pool.close()
    ram.free = 13  # Includes memory still owned by the parent/candidate engine.
    pool.start()
    assert pool.workers == 2
    pool.close()
    ram.free = 9.6
    pool.start()
    assert pool.workers == 1  # Production pipeline closes this and uses inline TTS.
    pool.close()


def test_ram_drop_in_flight_retires_process_and_replays_identical_payload(monkeypatch):
    pool, ram, context = make_pool(monkeypatch)
    jobs = [{'row': {'stable_id': name}, 'output': f'synthetic-{name}.wav',
             'seed': 500 + index, 'seed_salt': f'candidate-{index}',
             'kwargs': {'pronunciation_delivery_variant': f'variant-{index}'}}
            for index, name in enumerate(('c', 'a', 'b', 'e', 'd'))]
    context.drop_once = True
    try:
        result = pool.synthesize_many(jobs)
        assert pool.workers == 2
        assert ram.free == 7
        assert [r['stable_id'] for r in result] == ['c', 'a', 'b', 'e', 'd']
        assert [r['seed'] for r in result] == [job['seed'] for job in jobs]
        assert [r['salt'] for r in result] == [job['seed_salt'] for job in jobs]
        assert [r['kwargs'] for r in result] == [job['kwargs'] for job in jobs]
        cancelled = [payload for _, payload in context.payloads if payload is jobs[2]]
        assert len(cancelled) == 2
        assert ('terminate', 2) in context.events
        assert context.events.index(('terminate', 2)) < context.events.index(('join', 2))
        replay = [event for event in context.events if event[0] == 'job' and event[2] == 'b']
        assert len(replay) == 2 and replay[0][1] == 2 and replay[1][1] != 2
        assert context.events.index(('join', 2)) < context.events.index(replay[1])
    finally:
        pool.close()


def test_checkpoint_releases_workers_before_critical_governor(monkeypatch):
    from abook.pipeline import BookPipeline
    pool, ram, context = make_pool(monkeypatch)
    pool.start()
    pipeline = object.__new__(BookPipeline)
    pipeline._tts_pool = pool
    pipeline.log = lambda _message: None
    ram.free = 1
    assert pipeline._rebalance_synthesis_pool()
    assert pool.workers == 2
    assert ram.free == 5
    pool.close()


def test_all_workers_can_yield_without_latching_failure(monkeypatch):
    from abook.pipeline import BookPipeline
    pool, ram, context = make_pool(monkeypatch, free=15)
    pool.start()
    pipeline = object.__new__(BookPipeline)
    pipeline._tts_pool = pool
    pipeline._tts_pool_failed = False
    pipeline.log = lambda _message: None
    ram.free = -4  # Synthetic external allocation consumes more than all spare RAM.
    assert pipeline._rebalance_synthesis_pool()
    assert pipeline._tts_pool is None
    assert not pipeline._tts_pool_failed


def test_candidate_pool_recreation_counts_retained_engine_and_can_recover(monkeypatch):
    from abook.pipeline import BookPipeline
    _unused, ram, context = make_pool(monkeypatch, free=15)
    monkeypatch.setattr(module.psutil, 'virtual_memory',
                        lambda: SimpleNamespace(available=ram.free * 1024**3))
    pipeline = object.__new__(BookPipeline)
    pipeline.settings = {'tts': {'parallel_workers': 3, 'retain_candidate_engine': True},
                         'resources': {'min_free_ram_gb': 3.5}}
    pipeline.resources = SimpleNamespace(snapshot=lambda **_kwargs: SimpleNamespace(
        free_ram_gb=ram.free, gpu_free_mb=8000, gpu_total_mb=8151))
    pipeline._tts_pool = None
    pipeline._tts_pool_failed = False
    pipeline._wait_pause_or_stop = lambda: None
    pipeline.stop_requested = lambda: False
    pipeline.pause_requested = lambda: False
    pipeline.log = lambda _message: None
    pipeline.db = SimpleNamespace(path=Path('synthetic.sqlite'), event=lambda *_args: None)
    assert pipeline._synthesis_pool().workers == 2
    pipeline._close_synthesis_pool('candidate boundary')
    ram.free = 9.6
    assert pipeline._synthesis_pool() is None
    assert not pipeline._tts_pool_failed
    ram.free = 20
    assert pipeline._synthesis_pool().workers == 3
    pipeline._close_synthesis_pool('done')


def test_governor_uses_recovered_snapshot_before_critical_decision(monkeypatch):
    from abook.pipeline import BookPipeline
    pool, ram, context = make_pool(monkeypatch)
    pool.start()
    pipeline = object.__new__(BookPipeline)
    pipeline._tts_pool = pool
    pipeline._wait_pause_or_stop = lambda: None
    pipeline.resource_updates = None
    pipeline._last_resource_level = 'safe'
    pipeline._poll_chapter_assembly = lambda *_args: None
    pipeline.log = lambda _message: None
    readings = []
    def decide(snapshot):
        readings.append(snapshot.free_ram_gb)
        assert snapshot.free_ram_gb >= 4.5, 'critical decision happened before shrink'
        return SimpleNamespace(level='safe', critical=False, unload_idle_models=False,
                               allow_new_gpu_batch=True, allow_cpu_heavy_work=True)
    pipeline.resources = SimpleNamespace(
        snapshot=lambda **_kwargs: SimpleNamespace(free_ram_gb=ram.free), decide=decide)
    ram.free = 1
    pipeline._resource_gate('synthetic candidate')
    assert readings == [5]
    assert pool.workers == 2
    pool.close()


def test_stop_during_load_releases_every_started_process(monkeypatch):
    from abook.pipeline import PipelineStopped
    pool, ram, context = make_pool(monkeypatch)
    calls = 0
    def stop():
        nonlocal calls
        calls += 1
        if calls == 3:
            raise PipelineStopped('synthetic stop')
    pool.before_load = stop
    with pytest.raises(PipelineStopped):
        pool.start()
    assert ram.free == 24
    assert pool._pool is None
    assert ('join', 0) in context.events


@pytest.mark.parametrize('warm', [False, True])
def test_cold_inline_fallback_releases_copies_but_warm_engine_is_retained(monkeypatch, warm):
    from abook.pipeline import BookPipeline
    from abook.tts import TTSCoordinator
    pool, ram, context = make_pool(monkeypatch)
    pool.start()
    pipeline = object.__new__(BookPipeline)
    pipeline._tts_pool = pool
    pipeline.tts = object.__new__(TTSCoordinator)
    pipeline.tts.engine_for_profile = lambda _profile: SimpleNamespace(tts=object() if warm else None)
    pipeline.db = SimpleNamespace(voice_profile=lambda _id: {})
    pipeline.log = lambda _message: None
    pipeline._prepare_inline_tts({'voice_profile_id': 1})
    assert (pipeline._tts_pool is pool) is warm
    assert ram.free == (12 if warm else 24)
    pool.close()


def test_pause_during_startup_releases_partial_pool_before_waiting(monkeypatch):
    from abook.pipeline import BookPipeline
    _unused, ram, context = make_pool(monkeypatch, free=24)
    monkeypatch.setattr(module.psutil, 'virtual_memory',
                        lambda: SimpleNamespace(available=ram.free * 1024**3))
    pipeline = object.__new__(BookPipeline)
    pipeline.settings = {'tts': {'parallel_workers': 3}, 'resources': {'min_free_ram_gb': 3.5}}
    pipeline.resources = SimpleNamespace(snapshot=lambda **_kwargs: SimpleNamespace(
        free_ram_gb=ram.free, gpu_free_mb=8000, gpu_total_mb=8151))
    pipeline._tts_pool = None
    pipeline._tts_pool_failed = False
    pipeline.stop_requested = lambda: False
    state = {'resume': False}
    pipeline.pause_requested = lambda: bool(context.lanes) and not state['resume']
    def wait():
        assert ram.free == 24
        assert all(p.exitcode is not None for lane in context.lanes for p in lane._pool)
        state['resume'] = True
    pipeline._wait_pause_or_stop = wait
    pipeline.log = lambda _message: None
    pipeline.db = SimpleNamespace(path=Path('synthetic.sqlite'), event=lambda *_args: None)
    assert pipeline._synthesis_pool() is None
    assert not pipeline._tts_pool_failed
    assert state['resume']
    assert pipeline._synthesis_pool().workers == 3
    pipeline._close_synthesis_pool('done')


@pytest.mark.parametrize('total,cold_free,expected_unloads', [(8, 5.5, 4), (16, 9.6, 0)])
def test_small_machine_inline_progresses_with_real_governor(
        tmp_path, monkeypatch, total, cold_free, expected_unloads):
    from abook import pipeline as pipeline_module
    from abook.config import build_settings
    from abook.pipeline import BookPipeline
    from abook.resource_manager import AdaptiveResourceManager
    from tests.test_resource_manager import snapshot

    assert cold_free < total
    ram = RAM(cold_free)
    state = {'warm': False, 'unloads': 0, 'snapshots': 0}
    pipeline = object.__new__(BookPipeline)
    pipeline.settings = build_settings(overrides={'tts': {'parallel_workers': 3}})
    pipeline.resources = AdaptiveResourceManager(pipeline.settings, tmp_path)
    def measured(**_kwargs):
        state['snapshots'] += 1
        assert state['snapshots'] < 30, 'inline governor did not resume'
        return snapshot(free_ram_gb=ram.free, gpu_free_mb=8000)
    pipeline.resources.snapshot = measured
    pipeline._tts_pool = None
    pipeline._tts_pool_failed = False
    pipeline._wait_pause_or_stop = lambda: None
    pipeline.resource_updates = None
    pipeline._last_resource_level = None
    pipeline.emit = lambda *_args: None
    pipeline.log = lambda _message: None
    pipeline._poll_chapter_assembly = lambda *_args: None
    def release(_reason):
        if state['warm']:
            ram.free += 3.1
            state['warm'] = False
            state['unloads'] += 1
    pipeline._release_tts = release
    monkeypatch.setattr(pipeline_module.time, 'sleep', lambda _seconds: None)
    output = []
    jobs = [('synthetic-' + str(index), 100 + index) for index in range(5)]
    for stable_id, seed in jobs:
        decision = pipeline._resource_gate('synthetic inline')
        assert decision.allow_new_gpu_batch and not decision.critical
        assert pipeline._synthesis_pool() is None
        if not state['warm']:
            ram.free -= 3.1
            state['warm'] = True
        assert ram.free > pipeline.settings['resources']['critical_free_ram_gb']
        output.append((stable_id, seed))
    assert output == jobs
    assert state['unloads'] == expected_unloads
    assert not pipeline._tts_pool_failed
