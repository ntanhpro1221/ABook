"""Exercise real spawned lanes with a tiny deterministic CPU stand-in."""
import hashlib
import multiprocessing as mp
import os
import queue
from pathlib import Path

import pytest

from abook import tts_pool as module


class SyntheticCoordinator:
    def synthesize_atomic(self, row, output, seed_salt, **kwargs):
        if row['stable_id'] == 'synthetic-crash':
            os._exit(71)
        seed = int.from_bytes(hashlib.sha256(seed_salt.encode()).digest()[:4], 'big')
        data = b'synthetic-payload:' + seed.to_bytes(4, 'big')
        output.write_bytes(data)
        return hashlib.sha256(data).hexdigest(), {'synthetic': True}, seed


def synthetic_init(settings, database_path, permit):
    permit.acquire()
    events = settings['events']
    events.put(('load', os.getpid()))
    module._COORDINATOR[:] = [SyntheticCoordinator()]
    events.put(('ready', os.getpid()))


def synthetic_context(monkeypatch):
    context = mp.get_context('spawn')
    class Context:
        Semaphore = staticmethod(context.Semaphore)
        def Pool(self, **kwargs):
            assert kwargs['initializer'] is module._admitted_worker_init
            kwargs['initializer'] = synthetic_init
            return context.Pool(**kwargs)
    monkeypatch.setattr(module.mp, 'get_context', lambda _method: Context())
    return context


def test_real_spawn_reports_ready_in_order_and_keeps_payload_bytes(tmp_path, monkeypatch):
    context = synthetic_context(monkeypatch)
    events = context.Queue()
    jobs = [{'row': {'stable_id': name}, 'output': str(tmp_path/f'{index}.wav'),
             'seed_salt': f'synthetic-candidate-{index}'}
            for index, name in enumerate(('c', 'a', 'b', 'd'))]
    pool = module.SynthesisPool({'events': events}, tmp_path/'unused.sqlite', workers=3,
                                available_ram=lambda: 100, poll_seconds=0.05, stall_seconds=30)
    try:
        results = pool.synthesize_many(jobs)
        assert [r['stable_id'] for r in results] == ['c', 'a', 'b', 'd']
        observed = [events.get(timeout=5) for _ in range(6)]
        assert [event[0] for event in observed] == ['load', 'ready'] * 3
        for index in range(0, 6, 2):
            assert observed[index][1] == observed[index+1][1]
        for result, job in zip(results, jobs):
            seed = int.from_bytes(hashlib.sha256(job['seed_salt'].encode()).digest()[:4], 'big')
            assert result['seed'] == seed
            expected = b'synthetic-payload:' + seed.to_bytes(4, 'big')
            assert Path(job['output']).read_bytes() == expected
    finally:
        pool.close()
        events.close()
        events.join_thread()


def test_automatic_replacement_cannot_load_without_another_permit(tmp_path, monkeypatch):
    context = synthetic_context(monkeypatch)
    events = context.Queue()
    pool = module.SynthesisPool({'events': events}, tmp_path/'unused.sqlite', workers=1,
                                available_ram=lambda: 100, poll_seconds=0.05, stall_seconds=30)
    try:
        pool.start()
        assert events.get(timeout=5)[0] == 'load'
        assert events.get(timeout=5)[0] == 'ready'
        with pytest.raises(RuntimeError, match='0/1'):
            pool.synthesize_many([{'row': {'stable_id': 'synthetic-crash'},
                                   'output': str(tmp_path/'unused.wav'), 'seed_salt': 'synthetic'}])
        with pytest.raises(queue.Empty):
            events.get(timeout=0.2)
        assert pool._pool is None
    finally:
        pool.close()
        events.close()
        events.join_thread()
