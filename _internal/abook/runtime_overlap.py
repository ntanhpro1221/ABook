"""Memory evidence and pure chapter work; this module never opens SQLite."""
from __future__ import annotations

import os
import math
import threading
import time
from pathlib import Path
from typing import Any

import psutil

from .audio_io import assemble_chapter_atomic_with_metrics
from .resource_manager import NvidiaProbe


class ModelMemoryProbe:
    """Observe this process's RSS and device free memory over one ASR residency.

    Unknown or nonpositive deltas never authorize co-residency. These are sampled
    high-water marks, not promises about a future inference allocation.
    """

    def __init__(self, cuda: bool) -> None:
        self.cuda = cuda
        self.ram_gb = 0.0
        self.vram_mb: int | None = None if cuda else 0
        self._done = threading.Event()
        self._thread = None
        self._process = psutil.Process()
        self._gpu = NvidiaProbe()

    def start(self) -> None:
        # The CPU test runner must never probe a real accelerator.
        if os.environ.get("ABOOK_TEST_NO_MODELS") == "1":
            return
        try:
            self._rss = self._process.memory_info().rss
            self._free = self._gpu.gpu_memory()[0] if self.cuda else 0
        except (OSError, psutil.Error):
            return
        self._thread = threading.Thread(target=self._run, daemon=True, name="asr-memory-probe")
        self._thread.start()

    def _sample(self) -> None:
        self.ram_gb = max(self.ram_gb, (self._process.memory_info().rss - self._rss) / 1024**3)
        free = self._gpu.gpu_memory()[0] if self.cuda else 0
        if self._free is not None and free is not None:
            self.vram_mb = max(self.vram_mb or 0, self._free - free)

    def _run(self) -> None:
        while not self._done.wait(1.0):
            try:
                self._sample()
            except (OSError, psutil.Error):
                pass

    def stop(self) -> None:
        self._done.set()
        if self._thread is not None:
            self._thread.join()
            self._thread = None
            try:
                self._sample()
            except (OSError, psutil.Error):
                pass


def can_keep_tts(snapshot: Any, decision: Any, footprint: Any, floor: float, cuda: bool) -> bool:
    if (not decision.allow_new_gpu_batch or not decision.allow_cpu_heavy_work
            or decision.unload_idle_models or decision.critical):
        return False
    ram = getattr(footprint, "ram_gb", 0.0)
    vram = getattr(footprint, "vram_mb", None)
    if (not math.isfinite(ram) or not math.isfinite(snapshot.free_ram_gb)
            or ram <= 0 or snapshot.free_ram_gb < floor + ram):
        return False
    if cuda:
        return (vram is not None and vram > 0 and snapshot.gpu_free_mb is not None
                and snapshot.gpu_free_mb >= vram + 800)
    return True


def assemble_snapshot(wavs: list[tuple[Path, int]], output: Path, settings: dict[str, Any],
                      title: str, book_title: str, track: int, work_dir: Path):
    """Run only CPU audio work. All arguments are detached from the parent's DB."""
    started = time.monotonic()
    result = assemble_chapter_atomic_with_metrics(
        wavs, output, settings, title=title, book_title=book_title, track=track,
        work_dir=work_dir, retain_for_review=True,
    )
    return result, time.monotonic() - started
