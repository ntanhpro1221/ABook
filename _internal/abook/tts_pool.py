"""Run VieNeu synthesis in worker processes, so the GPU is not idle between segments.

VieNeu decodes autoregressively: every step is a small matmul that depends on the previous
one, so a single stream leaves the GPU at 23% no matter how fast the card is. Measured on
48 real segments, three worker processes reach 2.16x and take the GPU to 90%
(docs/THROUGHPUT.md). Threads cannot do this: _set_generation_seed seeds process-global
RNG, so two concurrent generations in one process would make a segment's audio depend on
its neighbours and destroy deterministic resume. Separate processes each own their RNG, and
the benchmark confirms byte-identical output at every pool size.

Two invariants shape the design:

- Only the parent writes SQLite. A worker is given ReadOnlyVoiceDB, which can answer the
  four questions synthesis asks and cannot do anything else. That is structural rather than
  a rule someone has to remember: there is no write method to call by mistake, and the
  connection is opened mode=ro so SQLite would refuse one anyway.
- A worker writes only its own output path. synthesize_atomic already writes through a
  temporary file and renames, so a crashed worker leaves no half-written WAV for the parent
  to mistake for a finished one.
"""

from __future__ import annotations

import multiprocessing as mp
import math
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

import psutil

from .io_utils import sqlite_read_only_uri

TTS_POOL_WORKERS_DEFAULT = 3
"""Three, from measurement rather than from the core count.

Five workers were 1.3% faster and held 7318 of 8151 MiB, leaving no room for the foreground
or for keeping Whisper resident; three hold 5484 MiB at 90% GPU. See docs/THROUGHPUT.md.
"""

TTS_POOL_MIN_BATCH = 3
"""Below this many segments the pool is pure cost, measured warm and twice.

Two segments came out at 1.03x and 1.00x - no gain at all - while holding 3291 MiB
against the single worker's 1059. Three reproduces 1.12x, four 1.22x, nine 1.29x. The
first measurement of two segments said 2.54x and was the benchmark's own cold start:
two jobs appeared to take 35.4 s while four took 18.7 s, which is the model file
reaching the OS cache, not the pool being fast.
"""

# The two points the comment above records, turned into a line: 3 workers held 5484 MiB
# and 5 held 7318, so each worker costs about 917 MiB and the pool starts from a shared
# 2733 MiB. Fitted on one 8151 MiB card, which is exactly why it must be applied to the
# card actually present rather than baked into a default. A machine with more room should
# get more workers without anyone editing a constant, and a machine with less must get
# fewer or it will not run at all.
TTS_POOL_BASE_VRAM_MB = 2733
TTS_POOL_WORKER_VRAM_MB = 917
# Each worker measures its own takes, so it loads its own word aligner: +280 MB RSS measured
# after one 8 s alignment (revwb, 2026-11-09), on top of the synthesis worker's RSS.
TTS_WORKER_ALIGNER_RAM_GB = 0.28
# speed9 round 2 sampled 3.302/3.365 GiB worker working sets. Round up to
# 4 GiB (19% over the largest sample, aligner included); RSS samples are lower
# bounds, not a proof of exclusive physical memory or a bound on future peaks.
TTS_WORKER_RAM_GB = 4.0
# Leave this in addition to the governor floor for parent growth, load scratch
# and other applications. Only one worker may load at a time.
TTS_POOL_RAM_HEADROOM_GB = 1.0
TTS_POOL_FOREGROUND_RESERVE_MB = 800
"""What the pool leaves on the card for whoever else is using the computer.

Five workers were measured 1.3% faster than three while holding 7318 of 8151 MiB, which
left nothing for the foreground and nothing for keeping Whisper resident. That 1.3% is not
worth owning the whole card, so the reserve is deliberate rather than incidental.
"""


def workers_for_vram(
    ceiling: int,
    free_vram_mb: int | None,
    total_vram_mb: int | None = None,
    *,
    reserve_mb: int = TTS_POOL_FOREGROUND_RESERVE_MB,
) -> int:
    """How many synthesis workers this card can hold, up to the configured ceiling.

    ``ceiling`` is what the settings ask for, and it stays a ceiling: measurement can only
    lower it. A machine whose VRAM cannot be read - no nvidia-smi, no NVIDIA card - gets
    the ceiling unchanged, which is what every run did before this existed.

    The reserve is taken against the card's **total**, not against what is free, and the
    first version of this got that wrong. Free VRAM already excludes whatever the desktop
    is holding, so subtracting a foreground reserve from it a second time leaves that much
    idle on top of what the foreground already has. alpha.32 showed the cost: 6,029 MiB
    free, three workers need 5,484 and fit with room to spare, and the pool took two.

    The measured-good configuration is three workers holding 5,484 of 8,151 MiB - which
    leaves 2,667 for everything else - so a rule that refuses it whenever the desktop is
    using more than about 1.9 GB is stricter than the measurement it was built from.
    """
    ceiling = max(0, int(ceiling))
    if ceiling < 2 or free_vram_mb is None or free_vram_mb <= 0:
        return ceiling
    budget = int(free_vram_mb)
    if total_vram_mb:
        budget = min(budget, int(total_vram_mb) - max(0, int(reserve_mb)))
    affordable = (budget - TTS_POOL_BASE_VRAM_MB) // TTS_POOL_WORKER_VRAM_MB
    if affordable < 2:
        # One worker in a pool is the sequential path with extra machinery around it.
        return 0
    return min(ceiling, affordable)


def workers_for_ram(
    ceiling: int,
    free_ram_gb: float,
    floor_gb: float,
    worker_ram_gb: float,
) -> int:
    """Cold admission: floor + shared headroom + N measured worker budgets.

    The parent's retained engine is already charged to available RAM. Do not
    credit it back, or credit a predecessor until its processes have exited.
    Unknown readings authorize no extra model copies. Zero means inline TTS.
    """
    ceiling = max(0, int(ceiling))
    if (not all(math.isfinite(value) for value in (free_ram_gb, floor_gb, worker_ram_gb))
            or worker_ram_gb <= 0 or free_ram_gb <= 0):
        return 0
    spare = float(free_ram_gb) - max(0.0, float(floor_gb)) - TTS_POOL_RAM_HEADROOM_GB
    affordable = int(max(0.0, spare) // float(worker_ram_gb))
    if affordable < 2:
        # One worker in a pool is the sequential path with extra machinery around it - the
        # same rule `workers_for_vram` applies, for the same reason.
        return 0
    return min(ceiling, affordable)


TTS_POOL_WORKER_THREADS = 1
"""Torch claims one thread per core by default, so N workers ask for N x cores and spend the
difference context switching. The perceptual pool measured 4 workers at 1.66x unpinned and
3.08x pinned; a pool size is only meaningful once each member is bounded."""


class ReadOnlyVoiceDB:
    """The reads synthesis needs, and nothing else.

    ProjectDB cannot be used here: its constructor runs the schema script, so merely
    building one in a worker would write to the database the parent owns.

    Every read `TTSCoordinator` makes of its database, directly or through `studio_names`,
    must exist here with ProjectDB's own statement: a missing one fails the worker and the
    voice preview, a different one reads a name another way than the parent does.
    `tests/test_voice_db_surface.py` derives that list from the source and compares the rows.
    """

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            sqlite_read_only_uri(self.path),
            uri=True,
            timeout=30.0,
        )
        connection.row_factory = sqlite3.Row
        return connection

    def voice_profile(self, profile_id: int) -> sqlite3.Row:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM voice_profiles WHERE id=?", (int(profile_id),)
            ).fetchone()
        if row is None:
            raise KeyError(profile_id)
        return row

    def voice_profile_by_key(self, voice_key: str) -> sqlite3.Row:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM voice_profiles WHERE voice_key=?", (str(voice_key),)
            ).fetchone()
        if row is None:
            raise KeyError(voice_key)
        return row

    def list_voice_profiles(self) -> list[sqlite3.Row]:
        with self._connect() as connection:
            return list(connection.execute("SELECT * FROM voice_profiles ORDER BY id"))

    def list_pronunciations(self, minimum_confidence: float = 0.0) -> list[sqlite3.Row]:
        with self._connect() as connection:
            return list(
                connection.execute(
                    """
                    SELECT * FROM pronunciations
                    WHERE locked=1 OR confidence>=?
                    ORDER BY LENGTH(surface) DESC, normalized_surface
                    """,
                    (float(minimum_confidence),),
                )
            )

    # Hai phép đọc `studio_names.chapter_texts` cần để đoán gốc cuốn (bước đọc chữ theo chữ của Studio): cùng câu lệnh với ProjectDB.
    def list_chapters(self) -> list[sqlite3.Row]:
        with self._connect() as connection:
            return list(connection.execute("SELECT * FROM chapters ORDER BY chapter_index"))

    def list_segments(self) -> list[sqlite3.Row]:
        with self._connect() as connection:
            return list(connection.execute("SELECT * FROM segments ORDER BY chapter_id,seq"))

    # Danh sách nhân vật cho tên cuốn tự chứng minh (`studio_names.book_name_readings_for_project`): cùng câu lệnh với ProjectDB.
    def list_characters(self) -> list[sqlite3.Row]:
        with self._connect() as connection:
            return list(connection.execute("SELECT * FROM characters ORDER BY importance,mention_count DESC,id"))


TTS_POOL_POLL_SECONDS = 1.0
TTS_POOL_STALL_SECONDS = 900.0
"""Longest the parent waits with no result at all before giving up on the pool.

Generous on purpose: the first result also waits for every worker to load its engines. A
worker that dies is noticed within a poll; this only catches one that hangs alive."""
TTS_POOL_JOIN_SECONDS = 60.0


def native_batch_limit(settings: dict[str, Any], snapshot: Any, *, scale: float = 1.0) -> int:
    """Bound an experimental single-model batch; unknown memory means one item.

    Allowances are configurable planning margins pending GPU measurements. Always
    reserve a cold model as well, so loading after a governor unload stays bounded.
    The existing governor and OOM recovery remain the authority on whether to run.
    """
    import math

    cfg = settings["tts"]
    ceiling = min(8, max(1, int(cfg.get("segment_batch_size", 1))))
    free_vram = getattr(snapshot, "gpu_free_mb", None)
    free_ram = getattr(snapshot, "free_ram_gb", None)
    if free_vram is None or free_vram <= 0 or free_ram is None or free_ram <= 0:
        return 1
    vram = float(free_vram)
    total = getattr(snapshot, "gpu_total_mb", None)
    if total:
        vram = min(vram, float(total) - TTS_POOL_FOREGROUND_RESERVE_MB)
    by_vram = int(max(0, vram - float(cfg.get("segment_batch_base_vram_mb", 2048)))
                  // float(cfg.get("segment_batch_item_vram_mb", 512)))
    floor = float(settings.get("resources", {}).get("min_free_ram_gb", 3.5))
    by_ram = int(max(0, float(free_ram) - floor - float(cfg.get("segment_batch_base_ram_gb", 3.0)))
                 // float(cfg.get("segment_batch_item_ram_gb", 0.25)))
    scaled = max(1, math.floor(ceiling * max(0.0, min(1.0, scale))))
    return max(1, min(ceiling, scaled, by_vram, by_ram))


class NativeSynthesis:
    """Pool-compatible inline prefetch with one coordinator and no worker processes."""

    def __init__(self, coordinator: Any, resources: Any, settings: dict[str, Any], gate: Any) -> None:
        self.coordinator, self.resources, self.settings, self.gate = coordinator, resources, settings, gate
        self.scale = 1.0

    def start(self) -> None:
        pass

    def close(self) -> None:
        pass

    def restart(self) -> None:
        self.coordinator.forget_pronunciations()

    def _before_batch(self) -> None:
        decision = self.gate()
        self.scale = float(getattr(decision, "gpu_batch_scale", 1.0))

    def synthesize_many(self, jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return self.coordinator.synthesize_many(
            jobs, before_batch=self._before_batch,
            limit=lambda: native_batch_limit(self.settings, self.resources.snapshot(), scale=self.scale),
        )


def _run_bounded(action: Any, seconds: float) -> bool:
    """Run action on a helper thread; True if it finished within the time."""
    done = threading.Event()

    def run() -> None:
        try:
            action()
        except Exception:  # noqa: BLE001 - a pool being torn down has nothing left to report
            pass
        finally:
            done.set()

    threading.Thread(target=run, daemon=True, name="tts-pool-teardown").start()
    return done.wait(seconds)


def _terminate_bounded(pool: Any) -> None:
    _run_bounded(pool.terminate, TTS_POOL_JOIN_SECONDS)


_COORDINATOR: list[Any] = []
_LIFECYCLE: list[str] = []


def _worker_init(settings: dict[str, Any], database_path: str) -> None:
    import torch

    from .tts import TTSCoordinator

    threads = max(1, int(os.environ.get("ABOOK_WORKER_THREADS", TTS_POOL_WORKER_THREADS)))
    torch.set_num_threads(threads)
    # Máy đọc ONNX (ZeroTTS, Supertonic) đọc cùng biến này cho số luồng của chúng: cùng một giới hạn mỗi worker.
    os.environ["ABOOK_WORKER_THREADS"] = str(threads)
    coordinator = TTSCoordinator(
        settings,
        ReadOnlyVoiceDB(Path(database_path)),
        lambda message: _LIFECYCLE.append(message) if "TTS_LIFECYCLE" in message else None,
    )
    # Mọi máy đọc mà giọng của cuốn cần, không chỉ VieNeu: người nghe có thể đã chọn giọng máy khác cho một nhân vật.
    coordinator.load_engines_for_book()
    _COORDINATOR.append(coordinator)


def _worker_job(payload: dict[str, Any]) -> dict[str, Any]:
    result = _worker_job_impl(payload)
    result["lifecycle"] = list(_LIFECYCLE)
    _LIFECYCLE.clear()
    return result


def _worker_job_impl(payload: dict[str, Any]) -> dict[str, Any]:
    """Synthesize one segment, or report why it could not be synthesized.

    Failures are returned rather than raised so one bad segment cannot take the pool down
    with it. The parent re-raises in its own process, where the retry, split and quality
    machinery already lives; none of that is duplicated here.
    """
    coordinator = _COORDINATOR[0]
    row = dict(payload["row"])
    try:
        checksum, metrics, seed = coordinator.synthesize_atomic(
            row,
            Path(payload["output"]),
            payload.get("seed_salt", ""),
            **payload.get("kwargs", {}),
        )
    except Exception as exc:  # noqa: BLE001 - carried to the parent verbatim
        from .audio_io import SignalRejectedTake

        if isinstance(exc, SignalRejectedTake):
            # The parent never claims a failed prefetch; it re-synthesizes this seed itself
            # and keeps its own copy. This one would only be an orphan beside the chunk.
            exc.path.unlink(missing_ok=True)
        return {"stable_id": row.get("stable_id"), "error": f"{type(exc).__name__}: {exc}"}
    return {
        "stable_id": row.get("stable_id"),
        "checksum": checksum,
        "metrics": metrics,
        "seed": int(seed),
    }


def _worker_ready() -> bool:
    """A task runs only after the process initializer has finished loading."""
    return True


def _admitted_worker_init(settings: dict[str, Any], database_path: str, permit: Any) -> None:
    # mp.Pool replaces a dead process automatically. A replacement must never
    # load another model without admission; the lost-worker detector tears it down.
    permit.acquire()
    _worker_init(settings, database_path)


def _available_ram_gb() -> float:
    return psutil.virtual_memory().available / 1024**3


class _MemoryPressure(Exception):
    """No worker fits; the caller can use its ordinary inline path."""


class PoolStartupYield(Exception):
    """Release partially loaded workers before the pipeline waits for resume."""


class _StaggeredPool:
    """One process per lane, with bounded dispatch and no overlapping loads.

    Separate one-process pools let us retire an actual process, including its
    model, without mp.Pool silently respawning it. A cancelled job is retried
    only after termination/join, with its original payload and output path.
    """

    def __init__(self, owner: SynthesisPool) -> None:
        self.owner = owner
        self.lanes: list[Any] = []
        self.retired_pids: set[int] = set()
        context = mp.get_context("spawn")
        try:
            for _ in range(owner.requested_workers):
                owner.before_load()
                free = owner.available_ram()
                need = owner.floor_gb + TTS_POOL_RAM_HEADROOM_GB + TTS_WORKER_RAM_GB
                if not math.isfinite(free) or free < need:
                    break
                lane = context.Pool(
                    processes=1, initializer=_admitted_worker_init,
                    initargs=(owner.settings, str(owner.database_path), context.Semaphore(1)),
                )
                self.lanes.append(lane)
                ready = lane.apply_async(_worker_ready)
                started = time.monotonic()
                original = list(lane._pool)
                while True:
                    owner.before_load()
                    if any(p.exitcode is not None or p not in lane._pool for p in original):
                        raise RuntimeError("TTS worker exited while loading")
                    if ready.ready():
                        ready.get()
                        break
                    if time.monotonic() - started > owner.stall_seconds:
                        raise RuntimeError("TTS worker did not become ready")
                    free = owner.available_ram()
                    if not math.isfinite(free) or free < owner.floor_gb + TTS_POOL_RAM_HEADROOM_GB:
                        self.retire(lane)
                        break
                    time.sleep(owner.poll_seconds)
                if lane not in self.lanes:
                    break
                owner.log(f"TTS_POOL_READY pid={lane._pool[0].pid} workers={len(self.lanes)} "
                          f"free_ram_gb={owner.available_ram():.3f}")
            self.rebalance()
        except BaseException:
            self.terminate()
            raise

    @property
    def _pool(self) -> list[Any]:
        return [p for lane in self.lanes for p in lane._pool]

    def retire(self, lane: Any, reason: str = "RAM") -> None:
        # Never retry a cancelled payload while its old process can write WAV.
        retired = {p.pid for p in lane._pool}
        lane.terminate()
        if not _run_bounded(lane.join, TTS_POOL_JOIN_SECONDS):
            raise RuntimeError("TTS worker termination did not complete")
        self.lanes.remove(lane)
        self.retired_pids.update(retired)
        self.owner.log(f"TTS_POOL_SHRINK workers={len(self.lanes)} reason={reason}")

    def rebalance(self) -> bool:
        changed = False
        while self.lanes:
            free = self.owner.available_ram()
            if math.isfinite(free) and free >= self.owner.floor_gb + TTS_POOL_RAM_HEADROOM_GB:
                break
            self.retire(self.lanes[-1])
            changed = True
        self.owner.workers = len(self.lanes)
        return changed

    def imap(self, _function: Any, jobs: list[dict[str, Any]]) -> _PoolJobs:
        return _PoolJobs(self, jobs)

    def close(self) -> None:
        for lane in self.lanes:
            lane.close()

    def join(self) -> None:
        for lane in self.lanes:
            lane.join()

    def terminate(self) -> None:
        for lane in list(self.lanes):
            self.retire(lane, reason="shutdown")


class _PoolJobs:
    """Poll one job per lane, retaining input order across pressure retries."""

    def __init__(self, pool: _StaggeredPool, jobs: list[dict[str, Any]]) -> None:
        self.pool = pool
        self.jobs = jobs
        self.pending = list(range(len(jobs)))
        self.active: dict[Any, tuple[int, Any]] = {}
        self.results: dict[int, dict[str, Any]] = {}
        self.index = 0

    def next(self, timeout: float) -> dict[str, Any]:
        deadline = time.monotonic() + timeout
        while True:
            # Collect finished writes before retiring lanes. Retain every completed
            # result, even if an earlier job has not finished yet.
            for lane, (index, result) in list(self.active.items()):
                if result.ready():
                    self.results[index] = result.get()
                    del self.active[lane]
            self.pool.rebalance()
            for lane, (index, _result) in list(self.active.items()):
                if lane not in self.pool.lanes:
                    self.pending.insert(0, index)
                    del self.active[lane]
            if self.index in self.results:
                result = self.results.pop(self.index)
                self.index += 1
                return result
            if not self.pool.lanes:
                raise _MemoryPressure
            for lane in self.pool.lanes:
                if lane not in self.active and self.pending:
                    index = self.pending.pop(0)
                    self.active[lane] = (index, lane.apply_async(_worker_job, (self.jobs[index],)))
            if time.monotonic() >= deadline:
                raise mp.TimeoutError
            time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))


class SynthesisPool:
    """A pool of synthesis workers, sized by measurement and restartable.

    Each worker caches pronunciations the first time it synthesizes, exactly as the inline
    coordinator does. When the parent learns a new pronunciation it must call restart(): a
    worker holding the old map would read a name one way while the parent believes it is
    read another, breaking "the same name never changes pronunciation" across a process
    boundary instead of across a chapter.
    """

    def __init__(
        self,
        settings: dict[str, Any],
        database_path: Path,
        workers: int = TTS_POOL_WORKERS_DEFAULT,
        *,
        poll_seconds: float = TTS_POOL_POLL_SECONDS,
        stall_seconds: float = TTS_POOL_STALL_SECONDS,
        available_ram: Any = _available_ram_gb,
    ) -> None:
        if int(workers) < 1:
            raise ValueError("SynthesisPool needs at least one worker")
        self.poll_seconds = float(poll_seconds)
        self.stall_seconds = float(stall_seconds)
        self.settings = settings
        self.available_ram = available_ram
        self.floor_gb = float(settings.get("resources", {}).get("min_free_ram_gb", 3.5))
        self.database_path = Path(database_path)
        self.workers = int(workers)
        self.requested_workers = int(workers)
        self.log = lambda _message: None
        self.before_load = lambda: None
        self._pool: Any = None

    def start(self) -> None:
        if self._pool is not None:
            return
        self.log(f"TTS_POOL_LIFECYCLE action=start reason=start_or_restart workers={self.workers}")
        self._pool = _StaggeredPool(self)

    def rebalance(self) -> bool:
        """Release model copies before the governor decides to stop or wait."""
        if isinstance(self._pool, _StaggeredPool):
            self.floor_gb = float(self.settings.get("resources", {}).get("min_free_ram_gb", 3.5))
            return self._pool.rebalance()
        return False

    def close(self) -> None:
        pool, self._pool = self._pool, None
        if pool is None:
            return
        self.log(f"TTS_POOL_LIFECYCLE action=unload_workers reason=close_or_restart workers={self.workers}")
        # close()+join() waits for every submitted task; a task a dead worker took with it
        # never finishes, so a plain join() would hang the caller exactly where the batch did.
        def finish() -> None:
            pool.close()
            pool.join()

        if not _run_bounded(finish, TTS_POOL_JOIN_SECONDS):
            _terminate_bounded(pool)

    def restart(self) -> None:
        self.close()
        self.start()

    def _worker_processes(self) -> list[Any]:
        return list(getattr(self._pool, "_pool", None) or [])

    def _lost_worker(self, original: list[Any]) -> bool:
        """True when a worker present at the start of the batch has died.

        mp.Pool quietly replaces a dead child, so the pool looks healthy afterwards, but the
        task the dead child was running is gone and imap never yields it. Seeing the child
        gone (or replaced by another pid) is the only signal there is.
        """
        current = {getattr(process, "pid", None) for process in self._worker_processes()}
        for process in original:
            if getattr(process, "exitcode", None) is not None or getattr(process, "pid", None) not in current:
                return True
        return False

    def _abandon(self) -> None:
        """Drop a pool that lost a task, without waiting for work that will never finish."""
        pool, self._pool = self._pool, None
        if pool is not None:
            _terminate_bounded(pool)

    def synthesize_many(self, jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Synthesize a batch and return the results in the order the jobs were given.

        Order is restored, not merely hoped for: workers finish out of order, and a caller
        that committed results in completion order would write segments to the database in
        an order that depends on timing. Resume compares what is committed against what the
        analysis says should be there, so that alone would make a resumed run diverge.
        """
        if not jobs:
            return []
        self.start()
        original = self._worker_processes()
        iterator = self._pool.imap(_worker_job, jobs)
        # A real IMapIterator can be polled; anything else (a test double) is read plainly.
        poll = getattr(iterator, "next", None)
        if poll is None:
            return list(iterator)
        results: list[dict[str, Any]] = []
        last_progress = time.monotonic()
        while len(results) < len(jobs):
            try:
                results.append(poll(timeout=self.poll_seconds))
                last_progress = time.monotonic()
                # Deliberate retirement is not a lost worker. Do not swallow an
                # unexpected death in a surviving lane when updating this list.
                if isinstance(self._pool, _StaggeredPool):
                    original = [p for p in original if p.pid not in self._pool.retired_pids]
                continue
            except _MemoryPressure:
                self.close()
                return []
            except mp.TimeoutError:
                pass
            if isinstance(self._pool, _StaggeredPool):
                # Only lanes explicitly retired for RAM may disappear safely.
                original = [p for p in original if p.pid not in self._pool.retired_pids]
            if self._lost_worker(original):
                reason = "một tiến trình TTS bị mất giữa chừng"
            elif time.monotonic() - last_progress > self.stall_seconds:
                reason = f"không có kết quả nào trong {self.stall_seconds:.0f}\u00a0giây"
            else:
                continue
            self._abandon()
            # The caller already turns any exception into "redo these sequentially with the
            # same seeds", so losing the pool costs speed and nothing else.
            raise RuntimeError(f"Pool TTS song song không trả đủ kết quả ({len(results)}/{len(jobs)}): {reason}")
        return results

    def __enter__(self) -> SynthesisPool:
        self.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()
