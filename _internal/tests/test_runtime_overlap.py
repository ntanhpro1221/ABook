"""Residency and chapter overlap with fake engines and synthetic PCM only."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
import hashlib
import threading

import pytest

from abook.database import ProjectDB
from abook.io_utils import sha256_file
from abook.models import ResourceDecision, ResourceLevel
from abook.pipeline import BookPipeline, PipelineStopped
from abook.runtime_overlap import can_keep_tts
from tests.test_pipeline_mock import _asr_signal_pipeline


def snapshot(ram=100.0, vram=12000):
    return SimpleNamespace(free_ram_gb=ram, gpu_free_mb=vram, gpu_total_mb=16000)


def decision(**kwargs):
    return ResourceDecision(ResourceLevel.MAXIMUM, "test", **kwargs)


@pytest.mark.parametrize("ram,vram,footprint,cuda,allowed", [
    (12, 4000, (2, 1200), True, True),
    (5, 4000, (2, 1200), True, False),
    (12, 1900, (2, 1200), True, False),
    (12, None, (2, 1200), True, False),
    (12, 4000, (0, 1200), True, False),
    (12, 4000, (2, None), True, False),
    (12, None, (2, 0), False, True),
])
def test_residency_uses_runtime_memory_evidence(ram, vram, footprint, cuda, allowed):
    measured = SimpleNamespace(ram_gb=footprint[0], vram_mb=footprint[1])
    assert can_keep_tts(snapshot(ram, vram), decision(), measured, 3.5, cuda) is allowed


class WarmEngine:
    def __init__(self):
        self.loads = 1
        self.unloads = 0
        self.warm = True
    def unload_all(self):
        self.unloads += 1
        self.warm = False
    def synthesize(self):
        if not self.warm:
            self.loads += 1
            self.warm = True


def residency_pipeline(mode=None, ram=30):
    pipeline = object.__new__(BookPipeline)
    pipeline.settings = {"tts": {}, "resources": {"min_free_ram_gb": 3.5}}
    pipeline.tts = WarmEngine()
    pool = SimpleNamespace(closes=0)
    pool.close = lambda: setattr(pool, "closes", pool.closes + 1)
    pipeline._tts_pool = pool
    pipeline.log = lambda _: None
    pipeline.resources = SimpleNamespace(snapshot=lambda **_: snapshot(ram), decide=lambda _: mode or decision())
    return pipeline, pool


def test_engine_and_pool_stay_warm_across_candidate_rounds():
    pipeline, pool = residency_pipeline()
    verifier = SimpleNamespace(device="cuda", memory_footprint=SimpleNamespace(ram_gb=2, vram_mb=1200))
    for _ in range(4):
        pipeline._prepare_asr_phase(verifier, "candidate")
        pipeline.tts.synthesize()
    assert (pipeline.tts.loads, pipeline.tts.unloads, pool.closes) == (1, 0, 0)
    assert pipeline._tts_pool is pool


@pytest.mark.parametrize("mode,ram,known", [
    (decision(unload_idle_models=True), 30, True),
    (decision(allow_new_gpu_batch=False), 30, True),
    (decision(allow_cpu_heavy_work=False), 30, True),
    (decision(), 4, True),
    (decision(), 30, False),
])
def test_residency_releases_models_for_real_pressure_or_unknown_budget(mode, ram, known):
    pipeline, pool = residency_pipeline(mode, ram)
    verifier = SimpleNamespace(device="cuda")
    if known:
        verifier.memory_footprint = SimpleNamespace(ram_gb=2, vram_mb=1200)
    pipeline._prepare_asr_phase(verifier, "ASR")
    assert pipeline.tts.unloads == pool.closes == 1
    assert pipeline._tts_pool is None


def delivery(tmp_path, monkeypatch, ram=100):
    tmp_path.mkdir(parents=True, exist_ok=True)
    pipeline, chapter, row, _ = _asr_signal_pipeline(tmp_path, repair_rounds=0)
    pipeline.db.mark_failed(int(row["id"]), "Synthetic fixture needs review")
    monkeypatch.setattr(pipeline, "_grant_machine_acceptances", lambda _: None)
    pipeline.settings["tts"]["parallel_workers"] = 0
    pipeline.resources = SimpleNamespace(snapshot=lambda **_: snapshot(ram), decide=lambda _: decision())
    pipeline._assembly_has_next = True
    pipeline._assembly_pending = None
    pipeline._assembly_disabled = False
    return pipeline, chapter


def fake_encode(wavs, output, settings, **kwargs):
    # No RNG, codec or voice: exact deterministic bytes exercise the same parent claim.
    value = b"synthetic-mp3:" + b"".join(Path(path).read_bytes() for path, _ in wavs)
    output.write_bytes(value)
    quality = SimpleNamespace(hard_failures=(), review_flags=(), to_dict=lambda: {})
    return SimpleNamespace(checksum=hashlib.sha256(value).hexdigest(), quality=quality, timeline=())


def test_cpu_worker_overlaps_next_chapter_and_parent_alone_writes_sqlite(tmp_path, monkeypatch):
    import abook.runtime_overlap as worker
    pipeline, chapter = delivery(tmp_path, monkeypatch)
    owner = threading.get_ident()
    started, finish = threading.Event(), threading.Event()
    writes = []
    register = pipeline._register_chapter_assembly
    def claim(*args, **kwargs):
        writes.append(threading.get_ident())
        return register(*args, **kwargs)
    monkeypatch.setattr(pipeline, "_register_chapter_assembly", claim)
    def encode(*args, **kwargs):
        assert threading.get_ident() != owner
        started.set()
        assert finish.wait(10)
        return fake_encode(*args, **kwargs)
    monkeypatch.setattr(worker, "assemble_chapter_atomic_with_metrics", encode)
    with ThreadPoolExecutor(max_workers=1) as executor:
        pipeline._assembly_executor = executor
        pipeline._publish_verified_chapter(chapter)
        assert started.wait(10)
        # Next chapter recording runs while the previous encoder has not returned.
        assert not pipeline._assembly_pending["future"].done()
        assert pipeline.db.artifact_by_key("chapter_mp3:1") is None
        finish.set()
        pipeline._finish_chapter_assembly()
    assert writes == [owner]
    assert pipeline.db.list_chapters()[0]["status"] == "warning"


@pytest.mark.parametrize("mode", ["low_ram", "disabled", "pool_failed", "not_final"])
def test_unsafe_overlap_runs_sequentially(tmp_path, monkeypatch, mode):
    import abook.pipeline as module
    pipeline, chapter = delivery(tmp_path, monkeypatch, ram=4 if mode == "low_ram" else 100)
    if mode == "disabled":
        pipeline.settings["tts"]["overlap_chapter_assembly"] = False
    if mode == "pool_failed":
        pipeline._tts_pool_failed = True
    if mode == "not_final":
        with pipeline.db.transaction() as conn:
            conn.execute("UPDATE segments SET status='signal_passed'")
    monkeypatch.setattr(module, "assemble_chapter_atomic_with_metrics", fake_encode)
    with ThreadPoolExecutor(max_workers=1) as executor:
        pipeline._assembly_executor = executor
        pipeline._publish_verified_chapter(chapter)
    assert pipeline._assembly_pending is None
    assert pipeline.db.artifact_by_key("chapter_mp3:1") is not None


def test_real_encoder_sha_matches_sequential_with_synthetic_pcm(tmp_path, monkeypatch):
    sequential, ch1 = delivery(tmp_path / "serial", monkeypatch)
    sequential._publish_verified_chapter(ch1)
    expected = sha256_file(Path(ch1["output_mp3"]))
    parallel, ch2 = delivery(tmp_path / "overlap", monkeypatch)
    with ThreadPoolExecutor(max_workers=1) as executor:
        parallel._assembly_executor = executor
        parallel._publish_verified_chapter(ch2)
        assert parallel._assembly_pending is not None
        parallel._finish_chapter_assembly()
    assert sha256_file(Path(ch2["output_mp3"])) == expected
    assert parallel.db.list_chapters()[0]["status"] == sequential.db.list_chapters()[0]["status"] == "warning"
    assert parallel.db.get_segment(1)["status"] == sequential.db.get_segment(1)["status"] == "failed"


@pytest.mark.parametrize("after_encode", [False, True])
def test_stop_during_overlapping_assembly_then_reopen_matches_sequential(tmp_path, monkeypatch, after_encode):
    import abook.runtime_overlap as worker
    import abook.pipeline as module
    expected, expected_chapter = delivery(tmp_path / "expected", monkeypatch)
    monkeypatch.setattr(module, "assemble_chapter_atomic_with_metrics", fake_encode)
    expected._publish_verified_chapter(expected_chapter)
    wanted = sha256_file(Path(expected_chapter["output_mp3"]))
    pipeline, chapter = delivery(tmp_path / "stopped", monkeypatch)
    started, finish = threading.Event(), threading.Event()
    def encode(*args, **kwargs):
        started.set()
        assert finish.wait(10)
        return fake_encode(*args, **kwargs)
    monkeypatch.setattr(worker, "assemble_chapter_atomic_with_metrics", encode)
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            pipeline._assembly_executor = executor
            pipeline._publish_verified_chapter(chapter)
            assert started.wait(10)
            if after_encode:
                finish.set()
                pipeline._assembly_pending["future"].result(timeout=10)
            pipeline.stop_requested = lambda: True
            with pytest.raises(PipelineStopped):
                pipeline._finish_chapter_assembly()
            assert pipeline.db.artifact_by_key("chapter_mp3:1") is None
            finish.set()
    finally:
        finish.set()
    # Reopen SQLite, do not trust the orphan MP3 from an interrupted parent claim.
    pipeline.db = ProjectDB(pipeline.db.path)
    pipeline._assembly_pending = None
    pipeline._assembly_executor = None
    pipeline.stop_requested = lambda: False
    pipeline._publish_verified_chapter(pipeline.db.list_chapters()[0])
    assert sha256_file(Path(chapter["output_mp3"])) == wanted
    assert pipeline.db.list_chapters()[0]["status"] == "warning"
    assert pipeline.db.get_segment(1)["status"] == "failed"


def test_changed_inputs_cannot_be_claimed_by_parent(tmp_path, monkeypatch):
    import abook.runtime_overlap as worker
    pipeline, chapter = delivery(tmp_path, monkeypatch)
    monkeypatch.setattr(worker, "assemble_chapter_atomic_with_metrics", fake_encode)
    with ThreadPoolExecutor(max_workers=1) as executor:
        pipeline._assembly_executor = executor
        pipeline._publish_verified_chapter(chapter)
        pipeline._assembly_pending["future"].result(timeout=10)
        with pipeline.db.transaction() as conn:
            conn.execute("UPDATE segments SET break_ms=break_ms+1")
        pipeline._finish_chapter_assembly()
    assert pipeline.db.artifact_by_key("chapter_mp3:1") is None
    assert pipeline.db.list_chapters()[0]["status"] == "failed"


def test_pool_loss_disables_and_drains_overlap(tmp_path, monkeypatch):
    import abook.runtime_overlap as worker
    pipeline, chapter = delivery(tmp_path, monkeypatch)
    monkeypatch.setattr(worker, "assemble_chapter_atomic_with_metrics", fake_encode)
    with ThreadPoolExecutor(max_workers=1) as executor:
        pipeline._assembly_executor = executor
        pipeline._publish_verified_chapter(chapter)
        pending = pipeline._assembly_pending
        pipeline._tts_pool_failed = True
        pipeline._poll_chapter_assembly(snapshot(), decision())
    assert pipeline._assembly_pending is None
    assert pending["future"].done()


@pytest.mark.parametrize("keep", [True, False])
def test_real_candidate_loop_keeps_engine_unless_memory_requires_handoff(tmp_path, keep):
    from tests.test_pipeline_mock import (
        _short_tts_pipeline, _checkpoint_short_ceiling_incumbent,
        ScriptedShortTTS, PassingShortVerifier,
    )
    pipeline, chapter, row = _short_tts_pipeline(
        tmp_path, repair_rounds=2, source_text="Máy thử phát một câu tự viết."
    )
    endpoint = {"generation_ceiling_hit": 1.0, "generation_endpoint_active": 1.0, "trailing_rms": 0.05}
    _checkpoint_short_ceiling_incumbent(pipeline, row)
    tts = ScriptedShortTTS([endpoint, endpoint]).bind(pipeline.settings, pipeline.db)
    pipeline.tts = tts
    pipeline.resources = SimpleNamespace(snapshot=lambda **_: snapshot(30 if keep else 4),
                                         decide=lambda _: decision())
    verifier = PassingShortVerifier()
    verifier.device = "cuda"
    verifier.memory_footprint = SimpleNamespace(ram_gb=2, vram_mb=1200)
    pipeline._verify_chapter_audio(chapter, verifier)
    assert len(tts.calls) == 2
    assert pipeline.db.get_segment(int(row["id"]))["status"] == "failed"
    assert (tts.unload_calls == 0) is keep


def test_governor_releases_resident_pool_at_actual_gate(monkeypatch):
    pipeline, pool = residency_pipeline()
    pipeline._wait_pause_or_stop = lambda: 0
    pipeline.resource_updates = None
    pipeline._last_resource_level = ResourceLevel.MAXIMUM
    pipeline.emit = lambda *_: None
    pipeline.resources.decide = lambda _: decision(unload_idle_models=True)
    pipeline._resource_gate("foreground", keep_engine="tts")
    assert pool.closes == pipeline.tts.unloads == 1


@pytest.mark.parametrize("key", ["retain_candidate_engine", "overlap_chapter_assembly"])
def test_switches_require_real_booleans(key):
    from abook.config import build_settings
    with pytest.raises(ValueError, match=key):
        build_settings(overrides={"tts": {key: "false"}})
    assert build_settings(overrides={"tts": {key: False}})["tts"][key] is False


def test_loop_shutdown_waits_for_unclaimed_work_before_resume(tmp_path, monkeypatch):
    import abook.runtime_overlap as worker
    pipeline, chapter = delivery(tmp_path, monkeypatch)
    monkeypatch.setattr(worker, "assemble_chapter_atomic_with_metrics", fake_encode)
    def run(_):
        pipeline._assembly_has_next = True
        pipeline._publish_verified_chapter(chapter)
        assert pipeline._assembly_pending is not None
        raise PipelineStopped("synthetic stop during next chapter")
    monkeypatch.setattr(pipeline, "_process_all_chapters_serial_owner", run)
    with pytest.raises(PipelineStopped):
        pipeline._process_all_chapters(SimpleNamespace())
    assert pipeline._assembly_pending is None
    assert pipeline._assembly_executor is None
    assert pipeline.db.artifact_by_key("chapter_mp3:1") is None
    pipeline._publish_verified_chapter(chapter)
    assert pipeline.db.artifact_by_key("chapter_mp3:1") is not None


def test_model_load_logs_only_cold_loads_and_unload_reason(monkeypatch):
    from abook.tts import EngineAdapter
    messages = []
    class FakeEngine(EngineAdapter):
        name = "test-engine"
        def load(self):
            self.tts = object() if self.tts is None else self.tts
    engine = FakeEngine({"tts": {"sample_rate": 48000}}, messages.append)
    monkeypatch.setattr(engine, "release_inference_cache", lambda: None)
    engine.load()
    engine.load()
    engine._unload_reason = "test-governor"
    engine.unload()
    assert sum("action=load" in message for message in messages) == 1
    assert any("action=unload" in message and "test-governor" in message for message in messages)


def test_low_ram_drains_inflight_assembly_and_disables_future_overlap(tmp_path, monkeypatch):
    import abook.runtime_overlap as worker
    pipeline, chapter = delivery(tmp_path, monkeypatch)
    entered, release = threading.Event(), threading.Event()
    def encode(*args, **kwargs):
        entered.set()
        assert release.wait(10)
        return fake_encode(*args, **kwargs)
    monkeypatch.setattr(worker, "assemble_chapter_atomic_with_metrics", encode)
    with ThreadPoolExecutor(max_workers=1) as executor:
        pipeline._assembly_executor = executor
        pipeline._publish_verified_chapter(chapter)
        assert entered.wait(10)
        timer = threading.Timer(0.1, release.set)
        timer.start()
        try:
            pipeline._poll_chapter_assembly(snapshot(3.0), decision(allow_cpu_heavy_work=False))
        finally:
            release.set()
            timer.join()
    assert pipeline._assembly_disabled
    assert pipeline._assembly_pending is None


def test_asr_allocation_fault_retries_exclusively_without_spending_quality_budget():
    pipeline, pool = residency_pipeline()
    calls = []
    def decode(item, verifier, **kwargs):
        calls.append((item, kwargs))
        if len(calls) == 1:
            raise RuntimeError("CUDA out of memory")
        return {"verdict": "pass"}
    pipeline._decode_audio_candidate_impl = decode
    verifier = SimpleNamespace(unload=lambda: calls.append("unload"))
    # Track calls independently from the unload notification.
    verifier.unload = lambda: None
    args = {"confirmation": True, "repair_round": 1, "delivery_mode": "clarity"}
    assert pipeline._decode_audio_candidate({"id": 1}, verifier, **args) == {"verdict": "pass"}
    assert calls[0] == calls[1]
    assert pool.closes == pipeline.tts.unloads == 1
    assert pipeline._tts_asr_residency_failed


def test_unknown_nan_ram_never_authorizes_residency():
    assert not can_keep_tts(snapshot(float("nan")), decision(),
                            SimpleNamespace(ram_gb=2, vram_mb=1200), 3.5, True)


def test_stop_while_draining_before_pool_sizing_is_not_swallowed():
    pipeline, _ = residency_pipeline(ram=4)
    pipeline.settings["tts"]["parallel_workers"] = 3
    pipeline._tts_pool = None
    pipeline._tts_pool_failed = False
    pipeline._assembly_pending = {"synthetic": True}
    def stop():
        raise PipelineStopped("stop while draining encode")
    pipeline._finish_chapter_assembly = stop
    with pytest.raises(PipelineStopped):
        pipeline._synthesis_pool()
    assert not pipeline._tts_pool_failed
