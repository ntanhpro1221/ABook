from __future__ import annotations

import copy
from concurrent.futures import ThreadPoolExecutor
import hashlib
import inspect
import json
import logging
import math
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterator

import numpy as np
import soundfile as sf

from .analysis import AnalysisRequestStopped, OllamaBookAnalyzer
from .speaker_pass import SpeakerPass
from .asr import (
    ASR_INCONCLUSIVE,
    ASR_LOCKED_NAME_ANCHOR_MISMATCH,
    ASR_MISMATCH,
    ASR_PASS,
    ASR_TRANSCRIPT_RATE_IMPOSSIBLE,
    ASR_TRANSCRIPT_TIMELINE_IMPOSSIBLE,
    ASR_UNVERIFIABLE_SHORT_TEXT,
    LOCKED_NAME_ANCHOR_METRICS_KEY,
    LOCKED_NAME_ANCHOR_METRICS_VERSION,
    SHORT_CONTEXT_REPEAT_COUNT,
    ASR_REPEATED_CONTENT_KEY,
    WhisperVerifier,
    adjudicate_collapsed_repeated_short,
    adjudicate_locked_name_anchors,
    asr_answer_is_about_other_audio,
    asr_verdict_is_unverifiable,
)
from .asr_contract import (
    COLLAPSED_SHORT_CONTEXT_EFFECTIVE_REPEAT_COUNT,
    COLLAPSED_SHORT_CONTEXT_MODE,
)
from . import book_paths
from .audio_io import (
    REPEATED_UTTERANCE_METRIC,
    REPEATED_UTTERANCE_THRESHOLD,
    SIGNAL_EDGE_KEPT_FIELD,
    SIGNAL_EDGE_ACCEPTANCE_FIELD,
    SIGNAL_REJECTION_CLASS_CLIPPED,
    SIGNAL_REJECTION_CLASS_EDGE,
    SIGNAL_REJECTION_CLASS_UNKNOWN,
    TTS_SIGNAL_EDGE_KEPT,
    AudioQualityError,
    SignalRejectedTake,
    _segment_value,
    ChapterQualityError,
    ChapterAssemblyResult,
    ChapterQualityMetrics,
    assemble_chapter_atomic_with_metrics,
    chapter_assembly_manifest,
    chapter_review_flags_that_block,
    export_json_atomic,
    inspect_wav,
    is_edge_kept_take,
    rejected_take_path,
    is_short_utterance,
    merge_wav_parts_atomic,
    tempo_stretch_wav_atomic,
    validate_audio_array,
    verify_mp3,
    write_playlist_atomic,
)
from .audio_transform_contract import (
    POSTPROCESS_PROFILE_FIELD,
    POSTPROCESS_PROFILE_NONE,
    POSTPROCESS_PROFILE_TEMPO,
    POSTPROCESS_PROVENANCE_FIELDS,
    POSTPROCESS_SOURCE_CANDIDATE_ID_FIELD,
    POSTPROCESS_SOURCE_SHA256_FIELD,
)
from .asr_contract import (
    ASR_LOCKED_NAME_ANCHOR_REVIEW,
    LOCKED_NAME_ANCHOR_UNMATCHED_STATUSES,
)
from .character_registry import build_registry_and_cast
from .database import _asr_only_failure_codes
from .database import (
    GENERATION_STRATEGY_DIRECT,
    KEEP_LOCKED_READING_ACTION,
    LISTENER_PRONUNCIATION_SOURCE,
    LOCKED_NAME_ANCHOR_CODES,
    GENERATION_STRATEGY_SPLIT,
    QUALITY_SCOPE_CHAPTER,
    QUALITY_SCOPE_SEGMENT,
    QUALITY_VERDICT_PASS,
    SEGMENT_ASR_DECODE_QUALITY_STAGE,
    SEGMENT_AUDIO_QUALITY_STAGE,
    SEGMENT_CANDIDATE_DUAL_FAILED,
    SEGMENT_CANDIDATE_DUAL_PASSED,
    SEGMENT_CANDIDATE_GENERATING,
    SEGMENT_CANDIDATE_PROMOTED,
    SEGMENT_PERCEPTUAL_QUALITY_STAGE,
    ProjectDB,
    segment_candidate_split_seed_salt,
    thought_reads_as_narrator,
)
from .io_utils import sha256_file
from .listener_overrides import (
    pronunciation_problem,
    pronunciation_requests,
    read_overrides,
    line_requests,
    retake_requests,
    speaker_requests,
    surface_key,
    voice_requests,
)
from .models import BookStatus, ChapterStatus, ProjectPaths, ResourceLevel, SegmentStatus
from .notifier import WindowsNotifier
from .perceptual_qa import (
    DEFAULT_PERCEPTUAL_WORKER_THREADS,
    PERCEPTUAL_INCONCLUSIVE,
    PERCEPTUAL_WORKER_RAM_GB,
    PERCEPTUAL_OK,
    PERCEPTUAL_REVIEW,
    PerceptualQAUnavailable,
    PerceptualScorePool,
    UTMOSNaturalnessVerifier,
)
from .perceptual_contract import (
    NATURALNESS_IMPROVEMENT_REQUIREMENT,
    NATURALNESS_REPAIR_ACTION,
    PERCEPTUAL_NATURALNESS_REVIEW_CODE,
    PERCEPTUAL_SHORT_AUDIO_REASON,
    STANDARD_CANDIDATE_GATE_REQUIREMENT,
)
from .text_processing import (
    CLAUSE_SPLIT_STRATEGY,
    REPEAT_ALIAS_SPLIT_MAX_CHARS,
    REPEAT_ALIAS_SPLIT_STRATEGY,
    SENTENCE_SPLIT_STRATEGY,
    SPLIT_MAX_CHARS_FIELD,
    SPLIT_REPEAT_NGRAM_FIELD,
    SPLIT_STRATEGY_FIELD,
    SYLLABLE_DURATION_OUTLIER_METRIC,
    SYLLABLE_DURATION_RATIO_METRIC,
    has_spoken_content,
    is_standalone_ha_gasp,
    load_and_segment_chapter,
    split_text_at_repeated_phrase,
    split_text_for_strategy,
)
from .recovery import SignalMetricsCache, recover_project
from .resource_manager import AdaptiveResourceManager
from .quality_policy import (
    ANALYSIS_CASTING_STAGE,
    CHAPTER_QUALITY_STAGE,
    QUALITY_POLICY_VERSION,
    TEXT_SEGMENTATION_STAGE,
    build_quality_policy,
    quality_policy_hash,
)
from .tts import (
    DELIVERY_CLARITY,
    DELIVERY_PRIMARY,
    GENERATION_CEILING_METRIC,
    GENERATION_CEILING_WARNING,
    GENERATION_ENDPOINT_ACTIVE_METRIC,
    PRONUNCIATION_DELIVERY_LOCKED,
    PRONUNCIATION_DELIVERY_SOURCE,
    TTSCoordinator,
    is_fatal_tts_error,
    is_transient_tts_memory_error,
    short_utterance_repair_frame_cap,
)
from .tts_contract import (
    HA_VOCALIZATION_MAX_NEW_FRAMES,
    HA_VOCALIZATION_PROVENANCE_FIELDS,
)
from .tts_pool import PoolStartupYield, TTS_POOL_BASE_VRAM_MB, TTS_POOL_MIN_BATCH, TTS_WORKER_RAM_GB
from .word_break import ALIGNER_MISSING as WORD_BREAK_ALIGNER_MISSING


CRITICAL_RAM_RECOVERY_WAIT_SECONDS = 2.0
# How long a run waits for memory that another program is holding before it gives up.
# alpha.26 stopped at 357 of 948 segments on "available RAM 1.1 GB" while three Unity
# editors and an IDE held about five and a half gigabytes. The run was not the cause: it
# had already unloaded its own models, and the measurement went 1.4 -> 1.1 GB anyway. A
# run of several hours throwing away its afternoon because somebody opened an editor is a
# worse outcome than idling through it, and every gigabyte of the shortage comes back by
# itself when that program closes. Waiting is safe precisely because everything this
# process holds has already been released: the machine belongs to whatever needs it.
CRITICAL_RAM_WAIT_TIMEOUT_SECONDS = 1800.0
CRITICAL_RAM_WAIT_POLL_SECONDS = 15.0
CRITICAL_RAM_WAIT_LOG_SECONDS = 120.0
"""Four takes at the relaxed band, not the full budget.

The seed does not depend on pace, so these replay the same takes the direct attempts already
produced and judge them against the normal floor instead. If none of the first four clears
it, the ones after will not either for a different reason - they are the same audio. Bounded
so a doomed segment cannot spend the whole raised max_retries twice.
"""


HIGH_QUALITY_ALLOWED_SEGMENT_WARNINGS = frozenset(
    {
        "TTS_SPLIT_RECOVERY",
        GENERATION_CEILING_WARNING,
        # A locked-name anchor reports review evidence, not proof of a bad take: Whisper
        # writes a correctly pronounced Vietnamese name back in Latin spelling. Letting
        # that block the chapter would undo the segment-level decision entirely - the
        # segment publishes and the chapter still refuses it. The name is listed in the
        # quality report for a human to listen to.
        ASR_LOCKED_NAME_ANCHOR_REVIEW,
        # Same shape of decision, different reason nobody can answer: below
        # ASR_MIN_VERIFIABLE_CHARS there is not enough audio for Whisper to transcribe at
        # all, so its verdict carries no information about the take. Listed for a human in
        # the quality report rather than treated as proof of a bad reading.
        ASR_UNVERIFIABLE_SHORT_TEXT,
        # And a third: the transcript's own timestamps run past the end of the file, so
        # the decoder has wandered off the audio into something it was trained on. "Mẹ
        # kiếp! A a a! Khốn nạn!" came back as "Cảm ơn các bạn đã theo dõi và hẹn gặp
        # lại" from two separately generated takes. That is evidence about Whisper, not
        # about the reading.
        ASR_TRANSCRIPT_TIMELINE_IMPOSSIBLE,
        # And a fourth, which is the third one's sibling rather than a new idea: the
        # transcript holds more words than the duration can contain. Batch 2 charged two
        # chapters for it and both segments were laughter - Whisper loops on non-lexical
        # vocalisation, and a loop is longer than the audio. Same verdict
        # (`ASR_INCONCLUSIVE`), same `repairable: False`, same `severe: False`; it was simply
        # left out when the timeline code was promoted from a bare string into this list.
        ASR_TRANSCRIPT_RATE_IMPOSSIBLE,
        # An edge pop that ten reseeds and a split could not remove. The words are all
        # there and ASR checked them; blocking the chapter would ask the owner to grade
        # audio, which they never do. The line stays in the review queue ("signal").
        TTS_SIGNAL_EDGE_KEPT,
    }
)
MACHINE_ACCEPTABLE_SEGMENT_WARNINGS = frozenset(
    {
        "ASR_MISMATCH_UNRESOLVED",
        ASR_LOCKED_NAME_ANCHOR_MISMATCH,
        ASR_LOCKED_NAME_ANCHOR_REVIEW,
        ASR_UNVERIFIABLE_SHORT_TEXT,
        ASR_TRANSCRIPT_TIMELINE_IMPOSSIBLE,
        ASR_TRANSCRIPT_RATE_IMPOSSIBLE,
    }
)
"""Mã cảnh báo mà **không phép kiểm nào nói bản thu HỎNG**, nên máy được phép tự cho qua.

Danh sách này toàn `ASR_*`, và đó là toàn bộ lý lẽ. Đo trên tám đoạn chặn của alpha.60:
sáu đoạn không mang **một tín hiệu nào** từ bộ sinh nói bản thu hỏng - chỉ ASR không đọc
được, và đọc kỹ thì thấy vì sao nó không đọc được:

    "Gia tộc Remis,"              -> "Gia tộc dây mít"      (sim 0,94; d/r lẫn nhau)
    "Golem Silian"                -> "go lem xí lên"        (sim 0,89; s/x đồng âm)
    "Selene Valkryn"              -> "Selenva L. Green"     (tên bịa, Whisper đánh vần Latin)
    "Kalbi kathub 'ala ramal."    -> "cao bê coa thúc..."   (tiếng Ả Rập chuyển tự)

Không phép kiểm nào khác phàn nàn về bốn bản thu ấy. Chúng là lỗi **phiên âm**, không phải
lỗi **đọc**, và năm vòng thu lại không đổi được gì vì chẳng có gì để đổi.

Cố ý **không** có ở đây: `PERCEPTUAL_NATURALNESS_REVIEW` (một máy chấm khác, độc lập với
ASR), `TTS_PACE_OUTLIER` (đo trên chính sóng âm), `SEGMENT_FAILED` (không có bản thu để
ship), và `TTS_GENERATION_CEILING_REACHED` (bộ sinh tự khai nó chạy hết khung).

"""
EDGE_FADE_SECONDS = 0.001
EDGE_FADE_MIN_AMPLITUDE = 0.001
"""Vuốt 1ms hai mép mỗi đoạn trước khi ghép, nhưng chỉ khi mép thật sự không ở gần 0.

Lô 1 mất hai chương vì `join discontinuity` (chương 003: 0,219; chương 016: 0,216). Chuỗi đo
đầy đủ ở docs/ONSET_CLICK.md; tóm tắt:

  - Phép kiểm **đúng**: cùng thống kê ấy đo tại 360 vị trí ngẫu nhiên cho trung vị 0,004 và
    cực đại 0,071, không giá trị nào chạm ngưỡng review 0,18.
  - Đứt gãy **không đến từ đoạn**: mép lớn nhất trong cả 121 đoạn của chương 003 là 0,052.
    Nó sinh ra ở khâu master, khi đoạn ở −25 LUFS được `loudnorm` kéo lên −20.
  - Nên **sinh lại seed là vô ích** — khác hẳn tiếng "tóp" đầu câu, thứ nằm trong đầu ra thô
    của model.

Vì mọi ranh giới đều có khoảng lặng chèn vào, bước nhảy tại chỗ nối **chính là** biên độ mẫu
mép. Vuốt mép về 0 thì bước nhảy về 0 — đúng theo định nghĩa, không cần đo để tin.

`EDGE_FADE_MIN_AMPLITUDE` **không phải một ngưỡng phán xử**. Vuốt một mép vốn đã bằng 0 thì
không đổi gì cả, nên nó chỉ quyết định *có bõ công chép file ra không*. Đo trên năm chương đầu
lô 1: trung vị mép là 0,0000 ở mọi chương, bốn chương sạch có cực đại 0,0011–0,0076, chương
hỏng có 0,0519. Với 0,001 thì gần như mọi đoạn vẫn đi đường tắt không chép.

1ms là 48 mẫu ở 48 kHz. Âm tiết mở đầu rộng từ 10ms, và xung "tóp" đo được rộng 5–22ms, nên
1ms không chạm tới cái nào.
"""


def fade_edges(audio, sample_rate: int):
    """Vuốt tuyến tính `EDGE_FADE_SECONDS` ở đầu và cuối. Trả về chính mảng đã sửa tại chỗ."""
    length = int(round(sample_rate * EDGE_FADE_SECONDS))
    if length < 1 or audio.size < 2 * length:
        return audio
    ramp = np.linspace(0.0, 1.0, length, endpoint=False, dtype=np.float32)
    audio[:length] *= ramp
    audio[-length:] *= ramp[::-1]
    return audio


def edge_amplitude(audio) -> float:
    if audio.size < 1:
        return 0.0
    return float(max(abs(float(audio[0])), abs(float(audio[-1]))))


CHAPTER_REVIEW_STATUS = "warning"
QUALITY_VERDICT_FAIL = "fail"
CHAPTER_AUDIO_PIPELINE_FAILURE_CODE = "CHAPTER_AUDIO_PIPELINE_FAILED"
CHAPTER_QUALITY_REPAIR_ACTION = "retry_after_quality_or_policy_change"
ACTIVE_CEILING_ENDPOINT_REPAIR_REASON = "TTS_ACTIVE_ENDPOINT_AT_FRAME_CEILING"
ASR_CLARITY_REPAIR_ROUND_METRIC = "asr_clarity_repair_round"
QUALITY_VERDICT_REPAIR = "repair"
# Một cái tên cho lời của phép kiểm chuỗi nói, vì hai chỗ khác phải NHẬN RA nó: `_spoken_text_drifted`
# ở dưới, và `scripts/resync_spoken_text.py`. Một bản sao chuỗi ký tự ở mỗi chỗ là ba chỗ để lệch.
SPOKEN_TEXT_DRIFT_MESSAGE = (
    "spoken-text checksum drifted before candidate or final verification"
)
SEGMENT_CANDIDATE_DIRECTORY = "candidates"
TTS_SIGNAL_PROVENANCE_FIELDS = (
    "signal_rejected",
    "rejection_code",
    "rejection_class",
    "rejection_reason",
    SIGNAL_EDGE_KEPT_FIELD,
    SIGNAL_EDGE_ACCEPTANCE_FIELD,
    "word_break_gate",
    "tts_delivery_mode",
    ASR_CLARITY_REPAIR_ROUND_METRIC,
    "spoken_text_sha256",
    "pronunciation_delivery_variant",
    "voice_profile_id",


    GENERATION_CEILING_METRIC,
    GENERATION_ENDPOINT_ACTIVE_METRIC,
    "split_checkpoint_seed",
    "split_seed_salt_prefix",
    SPLIT_STRATEGY_FIELD,
    SPLIT_MAX_CHARS_FIELD,
    SPLIT_REPEAT_NGRAM_FIELD,
    "split_parts",
    "applied_level_offset_db",
    "level_speech_seconds",
    "level_gain_db",
    "peak_limited_db",
    *HA_VOCALIZATION_PROVENANCE_FIELDS,
)
SEGMENTATION_CHECKPOINT_FIELDS = (
    "stable_id",
    "seq",
    "paragraph_index",
    "break_ms",
    "scene_break",
    "text",
    "text_sha256",
    "kind_hint",
)


def unresolved_asr_is_fatal(result: dict[str, Any], failure_policy: str) -> bool:
    verdict = str(result.get("verdict", ""))
    if verdict:
        return verdict != ASR_PASS
    return not bool(result.get("passed", False)) or bool(result.get("severe", False)) or failure_policy == "fail"


def _asr_verdict(result: dict[str, Any]) -> str:
    verdict = str(result.get("verdict", ""))
    if verdict in {ASR_PASS, ASR_MISMATCH, ASR_INCONCLUSIVE}:
        return verdict
    if bool(result.get("passed", False)):
        return ASR_PASS
    return ASR_MISMATCH if str(result.get("reason", "")) == "ASR_MISMATCH" else ASR_INCONCLUSIVE


def _candidate_budget_exhausted_on_perceptual_review(
    attempts: list[dict[str, Any]],
) -> bool:
    for attempt in attempts:
        beam_result = attempt.get("beam_result")
        greedy_result = attempt.get("greedy_result")
        perceptual_result = attempt.get("perceptual_result")
        if (
            str(attempt.get("state") or "") == SEGMENT_CANDIDATE_DUAL_FAILED
            and isinstance(beam_result, dict)
            and isinstance(greedy_result, dict)
            and _asr_verdict(beam_result) == ASR_PASS
            and _asr_verdict(greedy_result) == ASR_PASS
            and isinstance(perceptual_result, dict)
            and str(perceptual_result.get("verdict") or "") == PERCEPTUAL_REVIEW
            and perceptual_result.get("review_required") is True
        ):
            return True
    return False


class PipelineStopped(RuntimeError):
    pass


class CriticalResourceStop(RuntimeError):
    pass


# Same-seed reruns of a word-break retry before the environment is declared broken.
WORD_BREAK_RETRY_ENVIRONMENT_ATTEMPTS = 3
# Same-seed reruns after an out-of-memory error before the shortage is declared lasting.
# A budget of its own: the machine's load never spends one of the take's quality attempts.
TTS_MEMORY_RECOVERY_ATTEMPTS = 3
TAKE_SESSION_KIND = "take_session"


# A fault of the machine rather than of this line: it ends when the machine recovers, so a
# take that keeps meeting it stops the run for a replay instead of being filed as a verdict.
MACHINE_FAULT_MARKERS = (
    "cuda error",
    "cuda_error",
    "out of memory",
    "device-side",
    "device lost",
    "connection reset",
    "connection refused",
    "connection aborted",
    "broken pipe",
)


def _exception_chain(error: BaseException) -> Iterator[BaseException]:
    """Visit both exception links, including suppressed contexts, once per exception."""
    seen: set[int] = set()
    pending = [error]
    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        yield current
        pending.extend(link for link in (current.__cause__, current.__context__) if link is not None)


def _is_machine_fault(error: BaseException) -> bool:
    """Machine failures remain machine failures through either exception link."""
    for current in _exception_chain(error):
        if isinstance(current, (OSError, MemoryError)):
            return True
        if isinstance(current, sf.LibsndfileError) and current.code == 2:  # SF_ERR_SYSTEM
            return True
        message = str(current).casefold()
        if any(marker in message for marker in MACHINE_FAULT_MARKERS):
            return True
    return False


def _is_memory_pressure(error: BaseException) -> bool:
    """Somebody else's memory, raised directly or wrapped by the engine."""
    for current in _exception_chain(error):
        if isinstance(current, MemoryError) or is_transient_tts_memory_error(current):
            return True
    return False


class RetainedTakeRejected(RuntimeError):
    """The retained take is one the signal gate refused; it is not promoted while attempts remain."""


def _has_fatal_synthesis_cause(error: BaseException) -> bool:
    """Programming and broken-engine faults stay fatal through either exception link."""
    return any(isinstance(item, (TypeError, KeyError, AttributeError, NameError, AssertionError,
                                 book_paths.UnsafeBookPath)) or is_fatal_tts_error(item)
               for item in _exception_chain(error))


def _is_fatal_synthesis_error(error: BaseException) -> bool:
    """Only explicit audio/TTS refusals can judge a seed; bugs never do."""
    if _has_fatal_synthesis_cause(error):
        return True
    return not isinstance(error, (AudioQualityError, RetainedTakeRejected)) and not _is_machine_fault(error)


class BookPipeline:
    _signal_cache: SignalMetricsCache | None = None  # per-WAV waveform measurements, filled on first inspection
    _word_break_aligner_reported = False

    def __init__(
        self,
        *,
        paths: ProjectPaths,
        db: ProjectDB,
        settings: dict[str, Any],
        pause_requested: Callable[[], bool],
        stop_requested: Callable[[], bool],
        emit: Callable[[str, dict[str, Any]], None],
        resource_updates: Callable[[], dict[str, Any] | None] | None = None,
        after_analysis: Callable[[str], None] | None = None,
        before_synthesis: Callable[[str, Callable[[], bool], bool], None] | None = None,
    ) -> None:
        self.paths = paths
        self.db = db
        self.settings = settings
        self.pause_requested = pause_requested
        self.stop_requested = stop_requested
        self.emit = emit
        self.resource_updates = resource_updates
        # Việc phụ sau khi pha phân tích XONG (không phải resume vào cuốn đã phân tích): nhận base_url của Ollama, chạy khi model
        # phân tích đã dỡ khỏi VRAM nhưng Ollama còn sống (nhạc nền: webui/music_moods.py). Lỗi chỉ ghi nhật ký.
        self.after_analysis = after_analysis
        # Việc phải xong trước pha tổng hợp, MỖI lần chạy tới đó (tầng hai chữ trùng Việt / Anh: worker.settle_shared_rulings): nhận
        # base_url, hàm khởi động Ollama (cuốn đã phân tích xong thì lần resume chưa khởi động nó) và lần này có phân tích đoạn nào
        # không. Dừng/lỗi ném ra, không nuốt.
        self.before_synthesis = before_synthesis
        self.resources = AdaptiveResourceManager(settings, paths.root)
        self.notifier = WindowsNotifier()
        self.tts = TTSCoordinator(settings, db, self.log)
        # Built on first use and dropped for good if it ever fails, so a machine that
        # cannot spawn workers still finishes the book on the sequential path.
        self._tts_pool: Any = None
        self._tts_pool_failed = False
        self.perceptual_qa = UTMOSNaturalnessVerifier(settings, self.log)
        self._perceptual_prefetch: dict[str, Any] | None = None
        self._last_resource_level: ResourceLevel | None = None
        self._completed_noop = False
        # Yêu cầu của người nghe không áp được đã báo một lần trong lần chạy này; không báo lại ở mọi ranh giới chương.
        self._rejected_listener_overrides: set[tuple[str, str]] = set()
        self._last_tts_failure_signature: str | None = None
        self._tts_failure_streak = 0
        self.quality_policy = build_quality_policy(settings)
        self.quality_policy_hash = quality_policy_hash(self.quality_policy)

    def log(self, message: str) -> None:
        self.db.event("info", "LOG", message)
        self.emit("log", {"text": message})

    def _reset_tts_failure_streak(self) -> None:
        self._last_tts_failure_signature = None
        self._tts_failure_streak = 0

    def _record_tts_failure(self, error: str) -> int:
        signature = " ".join(error.casefold().split())[:240]
        if signature == self._last_tts_failure_signature:
            self._tts_failure_streak += 1
        else:
            self._last_tts_failure_signature = signature
            self._tts_failure_streak = 1
        return self._tts_failure_streak

    def _state(self, state: str, text: str) -> None:
        self.emit("state", {"state": state, "text": text})

    def _progress(
        self,
        label: str,
        done: int | None = None,
        total: int | None = None,
    ) -> None:
        self.emit("work_progress", {"label": label, "done": done, "total": total})

    def _wait_pause_or_stop(self) -> float:
        """Đứng yên khi được bảo tạm dừng (nút Tạm dừng, máy rút sạc - power_source.py). Trả về số giây đã đứng, để các
        vòng chờ có hạn giờ (RAM, VRAM) không tính thời gian tạm dừng vào hạn của chúng: tạm dừng một giờ giữa lúc chờ RAM
        từng thành "dừng khẩn cấp" ngay khi làm tiếp (soát QA 29-09)."""
        announced = False
        paused_at = 0.0
        resume_status: str | None = None
        resume_stage: str | None = None
        while self.pause_requested():
            if self.stop_requested():
                raise PipelineStopped("Stop requested")
            if not announced:
                self._release_tts("pause_or_battery")
                verifier = getattr(self, "_active_verifier", None)
                if verifier is not None:
                    verifier.unload()
                paused_at = time.monotonic()
                book = self.db.book()
                resume_status = str(book["status"])
                resume_stage = str(book["stage"])
                self.db.update_book(status=BookStatus.PAUSED.value, stage="paused")
                self._state("paused", "Đã tạm dừng.")
                announced = True
            time.sleep(0.25)
        paused_for = time.monotonic() - paused_at if announced else 0.0
        if announced:
            self.db.update_book(status=resume_status, stage=resume_stage)
            self._state("running", "Đang tiếp tục từ checkpoint.")
        if self.stop_requested():
            raise PipelineStopped("Stop requested")
        return paused_for

    def _resource_gate(
        self,
        checkpoint: str,
        *,
        keep_engine: str | None = None,
        release_active: Callable[[], None] | None = None,
        require_gpu: bool = True,
        require_cpu_io: bool = False,
    ):
        while True:
            self._wait_pause_or_stop()
            if self.resource_updates is not None:
                updated_resources = self.resource_updates()
                if updated_resources is not None:
                    self.settings["resources"] = updated_resources
                    self.resources.update_settings(updated_resources)
                    self.log(
                        "Đã áp dụng setting tài nguyên global: "
                        f"mode={updated_resources['mode']}, "
                        f"GPU tối đa={updated_resources['max_gpu_temp_c']}°C."
                    )
            pool_shrank = self._rebalance_synthesis_pool()
            snapshot = self.resources.snapshot(force=True) if pool_shrank else self.resources.snapshot()
            decision = self.resources.decide(snapshot)
            if decision.critical and self.resources.is_ram_only_critical(snapshot):
                before_ram_gb = snapshot.free_ram_gb
                self.log(
                    f"RAM khả dụng chỉ còn {before_ram_gb:.1f}\u00a0GB; "
                    "đang giải phóng model và cache trước khi quyết định dừng."
                )
                if release_active is not None:
                    try:
                        release_active()
                    except Exception as exc:  # noqa: BLE001
                        self.log(f"Thu hồi model đang hoạt động gặp lỗi: {exc}")
                try:
                    self._release_tts(f"critical RAM at {checkpoint}")
                except Exception as exc:  # noqa: BLE001
                    self.log(f"Thu hồi model TTS/cache gặp lỗi: {exc}")
                time.sleep(CRITICAL_RAM_RECOVERY_WAIT_SECONDS)
                snapshot = self.resources.snapshot(force=True)
                decision = self.resources.decide(snapshot)
                self.log(
                    f"Đã đo lại RAM sau thu hồi: {before_ram_gb:.1f} → "
                    f"{snapshot.free_ram_gb:.1f}\u00a0GB khả dụng."
                )
                if decision.critical and self.resources.is_ram_only_critical(snapshot):
                    snapshot, decision = self._wait_for_foreign_ram(
                        snapshot, decision, checkpoint
                    )
            if decision.level != self._last_resource_level:
                self._last_resource_level = decision.level
                self.emit(
                    "resource",
                    {
                        "level": decision.level.value,
                        "reason": decision.reason,
                        "gpu_scale": decision.gpu_batch_scale,
                    },
                )
                self.log(f"Resource mode: {decision.level.value} — {decision.reason}")
                if "disk free" in decision.reason:
                    self.notifier.notify(
                        "ABook đang chờ tài nguyên",
                        f"{decision.reason}. Pipeline đã dừng cấp tác vụ mới tại checkpoint an toàn.",
                        project_path=self.paths.root,
                    )
            if decision.critical:
                book = self.db.book()
                self.db.update_book(status=BookStatus.STOPPED.value, stage="critical_stop", error=decision.reason)
                self.db.event(
                    "critical",
                    "CRITICAL_RESOURCE_STOP",
                    decision.reason,
                    {"checkpoint": checkpoint},
                )
                if self.settings["safety"].get("notify_on_critical_stop", True):
                    self.notifier.critical_stop(
                        str(book["title"]), decision.reason, self.paths.root, checkpoint
                    )
                raise CriticalResourceStop(decision.reason)
            if decision.unload_idle_models:
                self.log(f"TTS_GOVERNOR checkpoint={checkpoint} reason={decision.reason}")
                self._release_tts(f"governor at {checkpoint}: {decision.reason}")
                active_resource_blocked = (
                    (require_gpu and not decision.allow_new_gpu_batch)
                    or (require_cpu_io and not decision.allow_cpu_heavy_work)
                )
                if active_resource_blocked and release_active is not None:
                    release_active()
            self._poll_chapter_assembly(snapshot, decision)
            gpu_ok = (not require_gpu) or decision.allow_new_gpu_batch
            cpu_ok = (not require_cpu_io) or decision.allow_cpu_heavy_work
            if gpu_ok and cpu_ok:
                return decision
            time.sleep(2.0)

    def _wait_for_foreign_ram(
        self,
        snapshot: Any,
        decision: Any,
        checkpoint: str,
    ) -> tuple[Any, Any]:
        """Idle until memory another program is holding comes back, or give up trying.

        Reached only after this process has released everything it holds and the machine
        is still short, which means the shortage is somebody else's and will end when they
        end. Stopping here throws away every hour the run has already spent; waiting costs
        nothing, because there is nothing left running to cost anything. If the memory does
        not come back within the timeout the run stops exactly as it did before - the
        caller sees a critical decision and raises.

        A stop or pause request is honoured on every poll, so this never outlives the
        user's patience the way a plain sleep would.
        """
        started = time.monotonic()
        announced = False
        last_logged = 0.0
        while time.monotonic() - started < CRITICAL_RAM_WAIT_TIMEOUT_SECONDS:
            if not announced:
                announced = True
                self.log(
                    f"Đang chờ RAM tại checkpoint an toàn ({checkpoint}): còn "
                    f"{snapshot.free_ram_gb:.1f}\u00a0GB, cần trên "
                    f"{float(self.settings['resources']['critical_free_ram_gb']):.1f}\u00a0GB. "
                    "Model đã nhả hết; sẽ tự chạy tiếp khi chương trình khác trả lại bộ nhớ."
                )
                self.emit(
                    "resource",
                    {
                        "level": ResourceLevel.PAUSE_NEW_WORK.value,
                        "reason": f"chờ RAM: {snapshot.free_ram_gb:.1f}\u00a0GB khả dụng",
                        "gpu_scale": 0.0,
                    },
                )
                if self.settings["safety"].get("notify_on_critical_stop", True):
                    self.notifier.notify(
                        "ABook đang chờ RAM",
                        f"Chỉ còn {snapshot.free_ram_gb:.1f}\u00a0GB khả dụng. Pipeline đã nhả "
                        "hết model và sẽ tự chạy tiếp khi có bộ nhớ.",
                        project_path=self.paths.root,
                    )
            started += self._wait_pause_or_stop()
            time.sleep(CRITICAL_RAM_WAIT_POLL_SECONDS)
            snapshot = self.resources.snapshot(force=True)
            decision = self.resources.decide(snapshot)
            if not decision.critical:
                self.log(
                    f"RAM đã hồi phục lên {snapshot.free_ram_gb:.1f}\u00a0GB sau "
                    f"{time.monotonic() - started:.0f}s chờ; chạy tiếp."
                )
                return snapshot, decision
            if not self.resources.is_ram_only_critical(snapshot):
                # Disk or temperature became critical while waiting: a different problem,
                # and not one that waiting for memory solves.
                return snapshot, decision
            waited = time.monotonic() - started
            if waited - last_logged >= CRITICAL_RAM_WAIT_LOG_SECONDS:
                last_logged = waited
                self.log(
                    f"Vẫn đang chờ RAM: {snapshot.free_ram_gb:.1f}\u00a0GB khả dụng sau "
                    f"{waited / 60:.0f}\u00a0phút."
                )
        self.log(
            f"Đã chờ RAM {CRITICAL_RAM_WAIT_TIMEOUT_SECONDS / 60:.0f}\u00a0phút mà không hồi "
            "phục; dừng tại checkpoint an toàn."
        )
        return snapshot, decision

    def _recover_from_memory_pressure(self, where: str, error: str) -> bool:
        """Give the memory back, wait for somebody else's to come back, say whether to retry.

        The owner reported that opening Unity, Rider or Photoshop mid-run made the book fail
        "for no reason". It was not without reason: the other program took the memory,
        VieNeu raised an out-of-memory error, and that was classified as a fatal engine
        failure - so an hours-long run stopped rather than waiting a few minutes for a
        shortage that ends by itself.

        This releases every model this process holds, so what remains is genuinely somebody
        else's, then polls until the card has room again. Bounded by the same half-hour
        ceiling as the RAM wait, and it honours a stop request on every poll, so it can
        never outlast the user's patience.

        Returns True when there is room to try again, False when the wait ran out.
        """
        self._release_tts(f"memory recovery at {where}")
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:  # noqa: BLE001 - freeing is best effort, never a new failure
            pass

        started = time.monotonic()
        snapshot = self.resources.snapshot(force=True)
        needed = TTS_POOL_BASE_VRAM_MB
        self.log(
            f"Hết bộ nhớ khi {where}: {error[:120]}. Đã nhả hết model; VRAM trống "
            f"{snapshot.gpu_free_mb} MiB, cần khoảng {needed} MiB. Đang chờ chương trình "
            "khác trả lại bộ nhớ rồi thử lại."
        )
        self.emit(
            "resource",
            {
                "level": ResourceLevel.PAUSE_NEW_WORK.value,
                "reason": f"chờ VRAM: {snapshot.gpu_free_mb} MiB khả dụng",
                "gpu_scale": 0.0,
            },
        )
        last_logged = 0.0
        while time.monotonic() - started < CRITICAL_RAM_WAIT_TIMEOUT_SECONDS:
            started += self._wait_pause_or_stop()
            time.sleep(CRITICAL_RAM_WAIT_POLL_SECONDS)
            snapshot = self.resources.snapshot(force=True)
            if int(snapshot.gpu_free_mb or 0) >= needed:
                self.log(
                    f"VRAM đã hồi phục lên {snapshot.gpu_free_mb} MiB sau "
                    f"{time.monotonic() - started:.0f}s chờ; thử lại."
                )
                return True
            waited = time.monotonic() - started
            if waited - last_logged >= CRITICAL_RAM_WAIT_LOG_SECONDS:
                last_logged = waited
                self.log(
                    f"Vẫn đang chờ VRAM: {snapshot.gpu_free_mb} MiB khả dụng sau "
                    f"{waited / 60:.0f}\u00a0phút."
                )
        self.log(
            f"Đã chờ VRAM {CRITICAL_RAM_WAIT_TIMEOUT_SECONDS / 60:.0f}\u00a0phút mà không hồi "
            "phục; coi như lỗi engine."
        )
        return False

    def _ensure_segments(self) -> None:
        max_chars = int(self.settings["tts"]["max_segment_chars"])
        chapters = self.db.list_chapters()
        self._progress("Chuẩn bị và chia văn bản", 0, len(chapters))
        for index, chapter in enumerate(chapters, 1):
            self._validate_chapter_source(chapter)
            if int(chapter["total_segments"]) > 0:
                self._progress("Chuẩn bị và chia văn bản", index, len(chapters))
                continue
            self._wait_pause_or_stop()
            # segment_chapter_text recovers from a source that never closes a quote instead
            # of refusing the chapter, and that recovery may read a stretch as dialogue that
            # was narration - a chapter cast slightly wrong rather than a chapter that does
            # not exist. Cheap, and worth it, but only if somebody is told: a mis-cast
            # stretch nobody recorded is exactly the defect that reaches the finished book
            # unnoticed. Eight of this source's 478 chapters recover.
            segmentation_warnings: list[str] = []
            rows = load_and_segment_chapter(
                dict(chapter),
                max_chars=max_chars,
                project_root=self.paths.root,
                warnings=segmentation_warnings,
                drop_credits=self._drop_credit_lines(),
                drop_tail_credits=self._drop_credit_lines("drop_tail_credit_lines"),
            )
            if not rows:
                raise RuntimeError(f"Chapter has no readable content: {chapter['input_path']}")
            self.db.replace_chapter_segments(int(chapter["id"]), rows)
            for warning in segmentation_warnings:
                self.log(f"NGUỒN HỎNG, ĐÃ TỰ PHỤC HỒI — {warning}")
                self.db.event(
                    "warning",
                    "SOURCE_QUOTE_RECOVERED",
                    warning,
                    {
                        "chapter_id": int(chapter["id"]),
                        "chapter_index": int(chapter["chapter_index"]),
                        "chapter_title": str(chapter["title"]),
                        "input_path": str(chapter["input_path"]),
                    },
                )
            self.log(f"Đã chia {chapter['title']} thành {len(rows):,} segment và checkpoint vào SQLite.")
            self._progress("Chuẩn bị và chia văn bản", index, len(chapters))

    def _chapter_delivery_wavs(
        self, chapter: Any, rows: list[Any],
    ) -> list[tuple[Path, int]]:
        """Bản giao chỉ vuốt mép, giữ gain preset và khoảng nghỉ cấu trúc."""
        delivery_root = self.paths.work / "delivery" / f"chapter_{int(chapter['chapter_index']):05d}"
        rendered = []
        for row in rows:
            source = self._book_file(row['wav_path'])
            audio, rate = sf.read(source, dtype='float32', always_2d=False)
            audio = np.asarray(audio, dtype=np.float32).reshape(-1)
            if edge_amplitude(audio) > EDGE_FADE_MIN_AMPLITUDE:
                delivery_root.mkdir(parents=True, exist_ok=True)
                destination = delivery_root / f"{int(row['seq']):07d}.wav"
                temp = destination.with_suffix('.part.wav')
                sf.write(temp, fade_edges(audio, int(rate)), int(rate), subtype='PCM_16')
                os.replace(temp, destination)
                source = destination
            rendered.append((source, int(row['break_ms'])))
        return rendered

    def _book_file(self, value: Any) -> Path:
        """File của cuốn sách theo một cột đường dẫn của sổ (`wav_path`, `output_mp3`, `artifacts.path`): chỉ khi nó nằm trong thư mục
        sách (book_paths, kiểm theo chữ trước mọi I/O). Sổ có thể đến từ file dự án người khác gửi - không đọc / ghi đè file ở chỗ khác.
        Trả đúng đường như sổ ghi (so khớp chuỗi với sổ vẫn đúng)."""
        try:
            book_paths.inside(self.paths.root, value)
        except book_paths.UnsafeBookPath as exc:
            raise RuntimeError(f"Đường dẫn trong sổ dự án nằm ngoài thư mục sách: {value}") from exc
        return Path(str(value))

    def _optional_book_file(self, value: Any) -> Path | None:
        """Ignore unsafe optional evidence, without probing or deleting its target."""
        try:
            return self._book_file(value)
        except RuntimeError as exc:
            if any(isinstance(item, book_paths.UnsafeBookPath) for item in _exception_chain(exc)):
                return None
            raise

    @staticmethod
    def _raise_non_quality_failure(error: BaseException) -> None:
        """Failures outside the synthesis retry boundary must not spend a quality attempt."""
        if _is_fatal_synthesis_error(error) or _is_machine_fault(error):
            raise CriticalResourceStop(f"Fatal synthesis failure: {error}") from error

    def _validate_chapter_source(self, chapter: Any) -> None:
        if book_paths.safe_source(self.paths.root, chapter["input_path"]) is None:
            raise RuntimeError(f"Source chapter path is not allowed outside the book folder: {chapter['input_path']}")
        if not self.settings["safety"].get("stop_book_on_source_change", True):
            return
        source = Path(str(chapter["input_path"]))
        if not source.is_file():
            raise RuntimeError(f"Source chapter is missing: {source}")
        if source.stat().st_size != int(chapter["input_size"]):
            raise RuntimeError(f"Source chapter size changed during the job: {source}")
        if sha256_file(source) != str(chapter["input_sha256"]):
            raise RuntimeError(f"Source chapter content changed during the job: {source}")

    def _recover(self) -> None:
        self._validate_resume_stage_fingerprints()
        self.db.set_current_quality_policy(
            policy_hash=self.quality_policy_hash,
            policy_version=QUALITY_POLICY_VERSION,
            policy=self.quality_policy,
        )
        # Trước recovery: câu bị đặt lại vì cách đọc mới làm chương "xong" thành cần dựng lại, nên một sách đã xong
        # không đi đường tắt của recovery mà bỏ quên yêu cầu của người nghe.
        self._apply_listener_overrides()
        report = recover_project(
            self.paths,
            self.db,
            self.settings,
            spoken_text_drifted=self._spoken_text_drifted,
            spoken_text_for_segment=lambda row: self._spoken_text_and_anchors(row)[0],
        )
        self._completed_noop = report.completed_verified
        if (
            report.reset_in_progress
            or report.reset_missing_or_corrupt
            or report.reset_spoken_text_drift
            or report.removed_part_files
        ):
            self.log(
                "Recovery: "
                f"giữ {report.recovered_verified} đoạn; "
                f"reset {report.reset_in_progress + report.reset_missing_or_corrupt} đoạn; "
                f"đặt lại {report.reset_spoken_text_drift} đoạn lệch chuỗi nói; "
                f"xóa {report.removed_part_files} file tạm."
            )
            if self.settings["safety"].get("notify_on_recovery", True):
                self.notifier.recovery_notice(
                    str(self.db.book()["title"]),
                    self.paths.root,
                    report.recovered_verified,
                    report.reset_in_progress + report.reset_missing_or_corrupt,
                )

    def _validate_resume_stage_fingerprints(self) -> None:
        rows = self.db.list_segments()
        if not rows:
            return
        previous = self.db.current_quality_policy()
        if previous is None:
            raise RuntimeError(
                "Existing segments have no parser/casting fingerprint; create a clean project "
                "instead of resuming checkpoints produced by an unknown implementation"
            )
        try:
            previous_policy = json.loads(str(previous["policy_json"]))
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                "Existing quality policy is unreadable; create a clean project before resuming"
            ) from exc
        previous_stages = (
            previous_policy.get("stage_fingerprints", {})
            if isinstance(previous_policy, dict)
            else {}
        )
        current_stages = self.quality_policy.get("stage_fingerprints", {})
        if not isinstance(previous_stages, dict) or not isinstance(current_stages, dict):
            raise RuntimeError(
                "Existing parser/casting fingerprints are invalid; create a clean project before resuming"
            )
        if previous_stages.get(TEXT_SEGMENTATION_STAGE) != current_stages.get(
            TEXT_SEGMENTATION_STAGE
        ):
            mismatch = self._segmentation_checkpoint_mismatch()
            if mismatch is not None:
                raise RuntimeError(
                    "Text segmentation implementation changed after segments were "
                    "checkpointed and the current parser does not reproduce the "
                    f"checkpoint exactly: {mismatch}"
                )
            self.log(
                "Text segmentation fingerprint changed, but the current parser "
                "reproduced every checkpointed segment exactly; safe resume allowed."
            )
        analysis_candidates_exist = getattr(self.db, "has_analysis_candidates", None)
        analysis_started = (
            self.db.casting_is_finalized()
            or (
                callable(analysis_candidates_exist)
                and bool(analysis_candidates_exist())
            )
            or any(str(row["status"]) != SegmentStatus.PENDING.value for row in rows)
        )
        if analysis_started and previous_stages.get(ANALYSIS_CASTING_STAGE) != current_stages.get(
            ANALYSIS_CASTING_STAGE
        ):
            raise RuntimeError(
                "Analysis/casting implementation changed after analysis started; create a clean project "
                "so stale speaker and voice assignments cannot be republished"
            )

    def _drop_credit_lines(self, key: str = "drop_credit_lines") -> bool:
        # Bỏ dòng ghi công người dịch ("*Edit: Lắc", "TL : NicK") khi tách câu - CHỈ khi người dùng đã đồng ý đề xuất ấy lúc
        # tạo sách (app không bao giờ tự sửa nội dung). Sách không có khoá này - mọi sách khác, kể cả sách tạo trước 29-09 -
        # tách như cũ, nên resume dựng lại đúng từng đoạn đã lưu (AGENTS.md: đổi cách tách = đổi quyển sách).
        # `key` "drop_tail_credit_lines": dòng xin ủng hộ / quảng cáo ở CUỐI chương, đồng ý riêng.
        text = self.settings.get("text")
        return bool(text.get(key)) if isinstance(text, dict) else False

    def _segmentation_checkpoint_mismatch(self) -> str | None:
        max_chars = int(self.settings["tts"]["max_segment_chars"])
        for chapter in self.db.list_chapters():
            self._validate_chapter_source(chapter)
            expected_rows = load_and_segment_chapter(
                dict(chapter),
                max_chars=max_chars,
                project_root=self.paths.root,
                drop_credits=self._drop_credit_lines(),
                drop_tail_credits=self._drop_credit_lines("drop_tail_credit_lines"),
            )
            checkpoint_rows = self.db.list_segments(chapter_id=int(chapter["id"]))
            if len(expected_rows) != len(checkpoint_rows):
                return (
                    f"chapter {int(chapter['chapter_index'])} has "
                    f"{len(checkpoint_rows)} checkpointed segments instead of "
                    f"{len(expected_rows)}"
                )
            for expected, checkpoint in zip(expected_rows, checkpoint_rows):
                for field in SEGMENTATION_CHECKPOINT_FIELDS:
                    if expected[field] != checkpoint[field]:
                        return (
                            f"chapter {int(chapter['chapter_index'])} segment "
                            f"{int(checkpoint['seq'])} field {field} differs"
                        )
        return None

    def prepare_recovery(self) -> bool:
        self._recover()
        return self._completed_noop

    def run(self, *, recovery_already_run: bool = False) -> None:
        if not recovery_already_run:
            self._recover()
        if self._completed_noop:
            self._check_finished_book_levels(self.db.list_chapters())
            self._safe_export_reports(incremental=False)
            self._export_book_file(only_if_missing=True)
            self._state("completed", "Project đã hoàn tất; artifact đã được xác minh.")
            return
        self.db.begin_run_generation()
        self._ensure_segments()
        self.db.update_book(status=BookStatus.ANALYZING.value, stage="full_book_analysis")
        self._state("running", "Đang phân tích toàn bộ book trước khi tạo audio.")

        analyzer = OllamaBookAnalyzer(
            self.settings,
            self.db,
            self.log,
            quality_policy_hash=self.quality_policy_hash,
        )
        analysis_completed = False
        had_pending = any(row["status"] == "pending" for row in self.db.list_segments())
        try:
            analyzer.analyze_all(
                self.stop_requested,
                progress=lambda done, total: self.emit(
                    "analysis_progress", {"done": done, "total": total}
                ),
                before_batch=lambda index: self._resource_gate(
                    f"analysis batch {index}", release_active=analyzer.release_model
                ),
            )
            self._wait_pause_or_stop()
            if self.db.casting_is_finalized():
                self.log("Voice casting đã khóa từ lần chạy trước; giữ nguyên mapping khi resume.")
            else:
                self._state("running", "Đang khóa nhân vật theo tên và phân vai.")
                self._state("running", "Đang chuẩn hóa cách đọc tên tiếng Anh.")
                if not self.db.speaker_pass_is_reconciled():
                    # Before names are locked: a speaker the analysis could only describe may
                    # turn out to be a character the text names later in the same chapter.
                    self._state("running", "Đang phân giải danh tính nhân vật chỉ được mô tả.")
                    reconciled = analyzer.reconcile_local_speaker_identities(
                        before_batch=lambda index: self._resource_gate(
                            f"local identity batch {index}",
                            release_active=analyzer.release_model,
                        ),
                        stop_requested=self.stop_requested,
                    )
                    if reconciled is None:
                        raise RuntimeError("Chưa hoàn tất hoà giải danh tính cục bộ; hãy làm tiếp khi model sẵn sàng.")
                    analyzer.reconcile_name_pronunciations(
                        before_batch=lambda index: self._resource_gate(
                            f"name pronunciation batch {index}",
                            release_active=analyzer.release_model,
                        ),
                        stop_requested=self.stop_requested,
                    )
                    if self.settings.get("analysis", {}).get("speaker_model"):
                        self.db.mark_speaker_pass_reconciled()
                # Sau hai lượt hoà giải, ngay trước phân vai - đúng thứ tự lượt đo B41 (dự án B9 đã xong cả hai lượt rồi mới hỏi):
                # nhãn người nói của từng câu thoại/nội tâm do model người nói trả (speaker_pass.py) là nguồn speaker cuối của câu
                # nói; hoà giải nhãn cục bộ KHÔNG chạy lại trên nhãn ấy (lượt đo không có bước đó).
                self._run_speaker_pass(analyzer)
                build_registry_and_cast(self.db, self.settings, self.log)
                self.db.finalize_casting()
            self.db.update_book(status=BookStatus.CASTING.value, stage="voice_cast_locked")
            analysis_completed = True
        except AnalysisRequestStopped as exc:
            raise PipelineStopped("Stop requested during Ollama analysis") from exc
        finally:
            try:
                if analysis_completed and had_pending and self.after_analysis is not None:
                    analyzer.release_model()  # dỡ model phân tích trước; Ollama vẫn sống vì unload() chưa chạy
                    try:
                        self.after_analysis(analyzer.base_url)
                    except Exception as exc:  # không bao giờ làm hỏng pha phân tích
                        self.log(f"Bỏ qua cảm xúc nhạc bằng LLM: {exc}")
                        self.emit("music_moods_skipped", {"reason": str(exc)})
                if analysis_completed and self.before_synthesis is not None:
                    analyzer.release_model()
                    self.before_synthesis(analyzer.base_url, analyzer.ensure_server, had_pending)
            finally:
                analyzer.unload()
                self._safe_export_reports(incremental=True)

        self._state("running", "Đang xác minh các giọng đã khóa.")
        self._resource_gate("xác minh preset VieNeu", keep_engine="vieneu")
        self.tts.prepare_voice_presets()
        self.db.update_book(status=BookStatus.SYNTHESIZING.value, stage="chapter_synthesis")

        verifier = WhisperVerifier(self.settings, self.log)
        try:
            self._process_all_chapters(verifier)
        finally:
            verifier.unload()
            self.perceptual_qa.unload()
            self._release_tts("book_teardown")
            self._safe_export_reports(incremental=True)

        self._finalize_book()
        self._progress("Xuất báo cáo", 0, 1)
        self._export_reports()
        self._progress("Xuất báo cáo", 1, 1)
        self._export_book_file()

    def _run_speaker_pass(self, analyzer: OllamaBookAnalyzer) -> None:
        """Lượt "người nói từng câu" (speaker_pass.py): mỗi chương một giao dịch, nên Dừng/tạm dừng/crash ở đâu cũng làm tiếp được từ
        chương dở. Sách không có model người nói (khoá lúc tạo) thì bước này không làm gì."""
        speaker_pass = SpeakerPass(analyzer, self.db, self.settings, self.log)
        if not speaker_pass.pending():
            return
        self.db.update_book(status=BookStatus.ANALYZING.value, stage="speaker_pass")
        self._state("running", "Đang xác định người nói của từng câu thoại.")
        label = "Xác định người nói từng câu"

        def progress(done: int, total: int, lines_done: int, lines: int) -> None:
            self.emit("speaker_pass_progress", {"done": done, "total": total, "lines_done": lines_done, "lines": lines})
            self._progress(label, done, total)

        analyzer.release_model()  # dỡ model phân tích; model người nói nạp một lần cho cả lượt, nhả khi xong
        try:
            speaker_pass.run(
                self.stop_requested,
                progress=progress,
                before_chapter=lambda index: self._resource_gate(
                    f"speaker pass chapter {index}", release_active=speaker_pass.release_model
                ),
            )
        finally:
            speaker_pass.release_model()
        self.db.update_book(status=BookStatus.ANALYZING.value, stage="full_book_analysis")

    def _export_book_file(self, *, only_if_missing: bool = False) -> None:
        """Đầu ra của máy sản xuất (chủ sách 27-09): cuốn đã XONG thành một file của app (webui/bookfile.py) trong
        `output/` - bìa, chữ có tag, audio, nhân vật - mở bằng app ở máy khác.

        Không bao giờ làm hỏng cuốn sách: audio, MP3 chương và báo cáo đã commit trước bước này, và file làm lại được bất
        cứ lúc nào từ Studio. Lỗi đóng gói chỉ thành một sự kiện. Sách xong từ trước khi có bước này thì nhận file ở lần
        chạy kế tiếp (`only_if_missing`, đường tắt của sách đã xong)."""
        try:
            book = self.db.book()
            if (str(book["status"]) != BookStatus.COMPLETED.value
                    and str(_segment_value(book, "stage", "")) != "completed_with_errors"):
                return
            from .webui.bookfile import BookFile, default_name, listener_package_problems, pack

            target = self.paths.output / default_name(str(book["title"]))
            if only_if_missing and target.exists():
                from .webui.bookfile import BookFileError
                from .webui.audio_coverage import expected_source
                levels = getattr(self, '_book_levels', None)
                # Có thể bị ngắt sau xuất MP3 nhưng trước đóng gói: file đang có phải mang đúng MP3,
                # báo cáo và độ phủ hiện hành, không chỉ đúng tên.
                try:
                    with BookFile(target) as existing:
                        existing.verify()
                        covered = existing.book.get("audioCoverage", {}).get("expected") == expected_source(self.paths.root)
                        # Gói còn mang trạng thái QA / dấu nội bộ (gói làm trước khi bộ đóng gói chặn chúng - Hello có tên phụ
                        # "Cần nghe lại", `levelQa`): không bao giờ là gói đúng, đóng lại từ dự án thì sạch.
                        leaked, internal = listener_package_problems(existing.book, existing.content, existing.read)
                        current = not leaked and not internal
                        if levels is not None:
                            prints = existing.chapter_prints
                            packaged = {str(ch['id']): prints[ch['file']]['sha256']
                                        for ch in existing.book['chapters'] if ch.get('file')}
                            # Báo cáo QA (levelQa) ở lại dự án, không vào gói: gói đúng khi MP3 trùng mã băm báo cáo đã đo.
                            current = current and packaged == levels.get('audio_sha256')
                        if covered and current:
                            return
                except (BookFileError, KeyError):
                    self.log("File sách cũ không đủ bằng chứng; đóng gói lại từ dự án.")
            path = pack(self.paths.root, target)
            self.log(f"Đã xuất file sách: {path}")
            self.db.event(
                "info",
                "BOOK_FILE_EXPORTED",
                f"Đã xuất file sách {path.name}",
                {"path": str(path), "size": path.stat().st_size},
            )
        except Exception as exc:  # noqa: BLE001 - xem docstring
            try:
                self.db.event("warning", "BOOK_FILE_EXPORT_FAILED", f"Không đóng gói được file sách: {exc}")
            except Exception:  # noqa: BLE001 - sổ sự kiện hỏng cũng không được làm hỏng cuốn sách
                self.log(f"Không đóng gói được file sách: {exc}")

    def _process_all_chapters(self, verifier: WhisperVerifier) -> None:
        # One helper thread performs CPU/file work; only this calling thread owns DB writes.
        self._assembly_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="chapter-assembly")
        self._assembly_pending = None
        self._assembly_disabled = False
        self._active_verifier = verifier
        try:
            self._process_all_chapters_serial_owner(verifier)
            self._finish_chapter_assembly()
        finally:
            # Stop leaves an unclaimed MP3, never a falsely committed chapter. Waiting
            # here prevents a late worker from racing recovery in the next invocation.
            self._assembly_executor.shutdown(wait=True, cancel_futures=True)
            self._assembly_pending = None
            self._assembly_executor = None
            self._assembly_has_next = False
            self._active_verifier = None
            self._close_synthesis_pool("chapter_loop_teardown")

    def _process_all_chapters_serial_owner(self, verifier: WhisperVerifier) -> None:
        chapters = self.db.list_chapters()
        while chapters:
            # Chương đã qua ở vòng này (hay ở lần chạy trước) mà một cách đọc mới vừa đặt lại câu của nó.
            revisit: set[int] = set()
            for chapter_no, chapter in enumerate(chapters, 1):
                self._wait_pause_or_stop()
                # Ranh giới chương: không câu nào đang bay, nên cách đọc người nghe vừa sửa áp được ở đây - cho chương
                # này trở đi; chương đã thu có từ ấy thì được đặt lại và thu lại ở vòng sau.
                changed = self._apply_listener_overrides()
                if changed:
                    ahead = {int(row["id"]) for row in chapters[chapter_no - 1:]}
                    revisit |= changed - ahead
                    chapter = next(
                        row for row in self.db.list_chapters() if int(row["id"]) == int(chapter["id"])
                    )
                try:
                    self._assembly_has_next = chapter_no < len(chapters)
                    self._process_chapter(chapter, verifier)
                except AudioQualityError as exc:
                    self._record_chapter_quality_failure(chapter, exc)
                finally:
                    self.perceptual_qa.unload()
                self.emit(
                    "chapter_progress",
                    {"done": chapter_no, "total": len(chapters), "chapter_id": int(chapter["id"])},
                )
                self._safe_export_reports(incremental=True)
            # Ranh giới kết thúc: yêu cầu lưu trong lúc thu chương cuối chưa ai đọc (chỉ đọc TRƯỚC mỗi chương). Áp ở đây, rồi
            # chương bị đặt lại thu lại ở vòng sau - sách không chốt hoàn tất khi còn yêu cầu đã nằm đó chưa áp.
            self._finish_chapter_assembly()
            revisit |= self._apply_listener_overrides()
            chapters = [row for row in self.db.list_chapters() if int(row["id"]) in revisit]

    def _apply_listener_overrides(self) -> set[int]:
        from .listener_overrides import edit_turn

        with edit_turn(self.paths.root):
            return self._apply_listener_overrides_locked()

    def _apply_listener_overrides_locked(self) -> set[int]:
        """Áp những gì người nghe sửa trong Studio (`overrides.json`, xem listener_overrides.py): cách đọc tên, ai nói câu
        nào, giọng và giới của một nhân vật.

        Chỉ khi phân vai đã khoá: trước đó cách đọc là ĐẦU VÀO của phân tích và của bước chuẩn hoá tên, người nói là thứ
        phân tích đang quyết, và đổi chúng giữa pha phân tích là đổi quyển sách (AGENTS.md); giọng để gán thì chưa có.
        Yêu cầu đến sớm nằm chờ trong file tới ranh giới đầu tiên sau khi phân vai khoá. Trả các chương có câu đã thu vừa
        bị đặt lại; tập rỗng khi không có gì đổi.
        """
        if not self.db.casting_is_finalized():
            return set()
        overrides = read_overrides(self.paths.root)
        pending = getattr(self, "_assembly_pending", None)
        if pending is not None and overrides != pending["overrides"]:
            # Under edit_turn: no changed reading/voice may mutate a worker's inputs.
            self._finish_chapter_assembly()
        # Biên nhận (database.listener_receipts): lần quét đầu bật việc đếm "chờ áp dụng" theo biên nhận thay vì theo mốc thời gian.
        self.db.mark_listener_sweep()
        receipts = self.db.listener_receipts()
        if overrides:
            # Trước mọi lần đặt lại: chương đã xong giữ chữ đọc theo khớp MP3 cũ - chương chờ thu lại vẫn đọc theo được.
            from .webui.store import keep_heard_scripts

            try:
                keep_heard_scripts(self.paths.root)
            except OSError as exc:
                self.log(f"Không chụp được chữ đọc theo của các chương đã xong: {exc}")
        changed = False
        reset_chapters: set[int] = set()
        for request in self._acknowledging(
            "pronunciations", pronunciation_requests(overrides), lambda item: surface_key(item["surface"]), overrides, receipts):
            surface, spoken = request["surface"], request["spoken_form"]
            problem = pronunciation_problem(surface, spoken)
            if problem is not None:
                self._report_rejected_override(
                    (surface, spoken),
                    f"Không áp được cách đọc {spoken!r} cho {surface!r} ({problem}).",
                    {"surface": surface, "spoken_form": spoken, "problem": problem},
                )
                continue
            result = self.db.apply_listener_pronunciation(
                surface=surface,
                normalized_surface=surface_key(surface),
                spoken_form=spoken,
                source=LISTENER_PRONUNCIATION_SOURCE,
            )
            if result is None:
                continue
            changed = True
            reset_chapters.update(int(chapter_id) for chapter_id in result["chapters"])
            self.log(
                f"Người nghe đổi cách đọc {surface}: {result['previous_spoken_form'] or '(chưa có)'} -> {spoken}; "
                f"thu lại {result['reset_segments']} câu ở {len(result['chapters'])} chương."
            )
        if changed:
            forget = getattr(self.tts, "forget_pronunciations", None)
            if callable(forget):
                forget()
        # Loại đoạn / cảm xúc của một câu - TRƯỚC "ai nói câu này": câu vừa từ lời kể thành lời thoại thì mới gán người
        # nói được.
        for request in self._acknowledging("lines", line_requests(overrides), lambda item: item["stable_id"], overrides, receipts):
            result = self.db.apply_listener_line(
                stable_id=request["stable_id"],
                text_sha256=request["text_sha256"],
                kind=request["kind"],
                emotion=request["emotion"],
                intensity=request["intensity"],
                spoken=request["spoken"],
            )
            if result is None:
                continue
            if "problem" in result:
                self._report_rejected_override(
                    (request["stable_id"],
                     f"line:{request['kind']}:{request['emotion']}:{request['intensity']}:{request['spoken']}"),
                    f"Không đổi được cách đọc câu {request['stable_id']} ({result['problem']}).",
                    {**request, "problem": result["problem"]},
                )
                continue
            if result["reset"]:
                reset_chapters.add(int(result["chapter_id"]))
            self.log(
                f"Người nghe đổi câu {request['stable_id']}: {result['kind']}, {result['emotion']} {result['intensity']}"
                + (f", đọc là {result['listener_text']!r}" if result.get("listener_text") else "")
                + ("; thu lại." if result["reset"] else ".")
            )
        from .cast_operations import apply_pending

        if overrides.get("cast_operations"):
            reset_chapters.update(apply_pending(self.db, self.paths.root, getattr(self, "settings", {}).get("voices", {})))
        # Undo may have restored an older wish. Always acknowledge the current journal.
        overrides = read_overrides(self.paths.root)
        individual_speakers = [request for request in speaker_requests(overrides)
                               if not overrides["speakers"][request["stable_id"]].get("operation_id")]
        for request in self._acknowledging("speakers", individual_speakers, lambda item: item["stable_id"], overrides, receipts):
            stable_id, speaker = request["stable_id"], request["speaker"]
            result = self.db.apply_listener_speaker(
                stable_id=stable_id,
                text_sha256=request["text_sha256"],
                speaker=speaker,
                new_gender=request.get("new_gender", ""),
                # Chỉ người nghe TẠO người nói mới mới cần cấu hình giọng (để chọn giọng như bước phân vai).
                voices=self.settings["voices"] if request.get("new_gender") else None,
            )
            if result is None:
                continue
            if "problem" in result:
                self._report_rejected_override(
                    (stable_id, speaker),
                    f"Không gán được câu {stable_id} cho {speaker!r} ({result['problem']}).",
                    {"stable_id": stable_id, "speaker": speaker, "problem": result["problem"]},
                )
                continue
            if result["reset"]:
                reset_chapters.add(int(result["chapter_id"]))
            self.log(
                f"Người nghe gán câu {stable_id} cho {result['speaker']} (trước là {result['previous_speaker']})"
                + ("; thu lại bằng giọng mới." if result["reset"] else ".")
            )
        # Giọng và giới của một nhân vật - SAU "ai nói câu nào": câu vừa được gán cho người ấy cũng sang giọng mới.
        for request in self._acknowledging("voices", voice_requests(overrides), lambda item: item["character"], overrides, receipts):
            result = self.db.apply_listener_voice(
                character=request["character"],
                voices=self.settings["voices"],
                preset=request["preset"],
                gender=request["gender"],
                avoid=request["avoid"],
            )
            if result is None:
                continue
            if "problem" in result:
                self._report_rejected_override(
                    (request["character"], f"voice:{request['preset']}:{request['gender']}:{request['avoid']}"),
                    f"Không đổi được giọng của {request['character']!r} ({result['problem']}).",
                    {**request, "problem": result["problem"]},
                )
                continue
            reset_chapters.update(int(chapter_id) for chapter_id in result["chapters"])
            self.log(
                f"Người nghe đặt {result['character']}: giới {result['gender']}, giọng {result['voice_key']}"
                f" (trước là {result['previous_voice_key']}); thu lại {result['reset_segments']} câu."
            )
        # Thu lại nguyên câu (tab "Cần nghe lại": "Cần thu lại") - SAU mọi thứ khác: câu vừa đổi cách đọc/người nói cũng
        # thu bằng hạt giống mới nếu người nghe đã chê bản thu của nó.
        for request in self._acknowledging("retakes", retake_requests(overrides), lambda item: item["stable_id"], overrides, receipts):
            result = self.db.apply_listener_retake(
                stable_id=request["stable_id"],
                text_sha256=request["text_sha256"],
                requested_at=request["requested_at"],
            )
            if result is None:
                continue
            if "problem" in result:
                self._report_rejected_override(
                    (request["stable_id"], f"retake:{request['requested_at']}"),
                    f"Không thu lại được câu {request['stable_id']!r} ({result['problem']}).",
                    {**request, "problem": result["problem"]},
                )
                continue
            if result["reset"]:
                reset_chapters.add(int(result["chapter_id"]))
            self.log(f"Người nghe yêu cầu thu lại câu {result['stable_id']} (lần {result['retakes']}).")
        # Mục không đọc được thành yêu cầu (thiếu chữ, mã băm...) cũng là đã xét - không thì nút "Áp dụng" đếm chúng mãi.
        for section in ("pronunciations", "speakers", "lines", "voices", "retakes", "cast_undos"):
            entries = overrides.get(section)
            for key in (entries if isinstance(entries, dict) else ()):
                self._acknowledge(section, str(key), overrides, receipts)
        self._applied_listener_overrides = copy.deepcopy(overrides)
        return reset_chapters

    def _acknowledging(self, section: str, requests: list[Any], key_of: Callable[[Any], str],
                       overrides: dict[str, Any], receipts: dict[tuple[str, str], tuple[float, str]]) -> Iterator[Any]:
        """Đưa từng yêu cầu ra cho vòng áp, và ghi biên nhận của nó khi vòng quay lại lấy yêu cầu kế (hay hết) - kể cả khi thân
        vòng `continue` (không có gì để đổi, hay bị từ chối: đều là đã xét). Thân vòng nổ lỗi thì không biên nhận: yêu cầu còn
        chờ. Chết giữa commit và biên nhận thì lần chạy sau áp lại - mọi `apply_listener_*` so với sổ nên áp lại là không làm gì."""
        for request in requests:
            yield request
            self._acknowledge(section, key_of(request), overrides, receipts)

    def _acknowledge(self, section: str, key: str, overrides: dict[str, Any],
                     receipts: dict[tuple[str, str], tuple[float, str]]) -> None:
        from .webui.store import receipt_stamp

        entries = overrides.get(section)
        entry = entries.get(key) if isinstance(entries, dict) else None
        if not isinstance(entry, dict):
            return
        stamp = receipt_stamp(entry)
        if receipts.get((section, key)) == stamp:
            return
        self.db.record_listener_receipt(section, key, stamp[0], stamp[1])
        receipts[(section, key)] = stamp

    def _report_rejected_override(self, key: tuple[str, str], message: str, details: dict[str, Any]) -> None:
        """Một lần mỗi lần chạy: file yêu cầu được đọc lại ở MỌI ranh giới chương."""
        if key in self._rejected_listener_overrides:
            return
        self._rejected_listener_overrides.add(key)
        self.db.event("warning", "LISTENER_OVERRIDE_REJECTED", message, details)

    def _next_chapter_quality_attempt(self, chapter_id: int) -> int:
        latest = self.db.latest_quality_check(
            scope=QUALITY_SCOPE_CHAPTER,
            stage=CHAPTER_QUALITY_STAGE,
            chapter_id=chapter_id,
        )
        return int(latest["attempt"]) + 1 if latest is not None else 1

    def _next_segment_quality_attempt(
        self,
        segment_id: int,
        stage: str = SEGMENT_AUDIO_QUALITY_STAGE,
    ) -> int:
        latest = self.db.latest_quality_check(
            scope=QUALITY_SCOPE_SEGMENT,
            stage=stage,
            segment_id=segment_id,
        )
        return int(latest["attempt"]) + 1 if latest is not None else 1

    def _record_segment_audio_pass(
        self,
        item: dict[str, Any],
        result: dict[str, Any],
        *,
        confirmation: bool,
        decode_evidence: list[dict[str, Any]] | None = None,
    ) -> int:
        return self._record_segment_audio_gate(
            item,
            result,
            verdict=QUALITY_VERDICT_PASS,
            confirmation=confirmation,
            decode_evidence=decode_evidence,
        )

    def _validated_segment_wav_identity(
        self,
        item: dict[str, Any],
    ) -> tuple[Path, str]:
        wav_path = self._book_file(item["wav_path"]) if item["wav_path"] else Path("")  # chưa có WAV: như trước, không phải file
        artifact_sha256 = str(item["wav_sha256"] or "").strip()
        if (
            not artifact_sha256
            or not wav_path.is_file()
            or sha256_file(wav_path) != artifact_sha256
        ):
            raise AudioQualityError(
                f"WAV changed before the ASR quality checkpoint for {item['stable_id']}"
            )
        return wav_path, artifact_sha256

    @staticmethod
    def _segment_signal_provenance(item: dict[str, Any]) -> dict[str, Any]:
        try:
            decoded = json.loads(str(item.get("signal_json") or "{}"))
        except (TypeError, json.JSONDecodeError):
            return {}
        if not isinstance(decoded, dict):
            return {}
        ProjectDB._require_vocalization_provenance(
            decoded,
            required=is_standalone_ha_gasp(str(item.get("text") or "")),
        )
        return decoded

    @staticmethod
    def _signal_warning_codes(
        signal: dict[str, Any],
        *,
        split_recovery: bool = False,
    ) -> tuple[str, ...]:
        warnings: list[str] = []
        if split_recovery:
            warnings.append("TTS_SPLIT_RECOVERY")
        if signal.get("pace_outlier"):
            warnings.append("TTS_PACE_OUTLIER")
        if signal.get(GENERATION_CEILING_METRIC):
            warnings.append(GENERATION_CEILING_WARNING)
        if signal.get(SIGNAL_EDGE_KEPT_FIELD):
            warnings.append(TTS_SIGNAL_EDGE_KEPT)
        return tuple(warnings)

    @staticmethod
    def _context_repeat_count_provenance(
        result: dict[str, Any],
        context_mode: str,
    ) -> tuple[int | None, int | None]:
        requested_repeat_count = result.get("requested_repeat_count")
        effective_repeat_count = result.get("effective_repeat_count")
        if context_mode == COLLAPSED_SHORT_CONTEXT_MODE:
            if (
                isinstance(requested_repeat_count, bool)
                or requested_repeat_count != SHORT_CONTEXT_REPEAT_COUNT
                or isinstance(effective_repeat_count, bool)
                or effective_repeat_count
                != COLLAPSED_SHORT_CONTEXT_EFFECTIVE_REPEAT_COUNT
            ):
                raise RuntimeError(
                    "collapsed repeated-short result violates its repeat-count contract"
                )
            return (
                SHORT_CONTEXT_REPEAT_COUNT,
                COLLAPSED_SHORT_CONTEXT_EFFECTIVE_REPEAT_COUNT,
            )
        if requested_repeat_count is not None or effective_repeat_count is not None:
            raise RuntimeError(
                "repeated-short collapse counts require the collapsed context mode"
            )
        return None, None

    def _record_segment_asr_decode_evidence(
        self,
        item: dict[str, Any],
        result: dict[str, Any],
        *,
        confirmation: bool,
        context_mode: str,
        selected: bool,
        repair_round: int | None,
        delivery_mode: str,
    ) -> dict[str, Any]:
        segment_id = int(item["id"])
        _wav_path, artifact_sha256 = self._validated_segment_wav_identity(item)
        asr_verdict = _asr_verdict(result)
        evidence_verdict = (
            QUALITY_VERDICT_PASS
            if asr_verdict == ASR_PASS
            else ASR_INCONCLUSIVE
            if asr_verdict == ASR_INCONCLUSIVE
            else QUALITY_VERDICT_FAIL
        )
        signal = self._segment_signal_provenance(item)
        voice_provider = getattr(self.tts, "locked_voice_provenance", None)
        locked_voice = (
            dict(voice_provider(item))
            if callable(voice_provider)
            else {
                "voice_profile_id": item.get("voice_profile_id"),

            }
        )
        spoken_text_sha256 = str(signal.get("spoken_text_sha256") or "")
        pronunciation_delivery_variant = str(
            signal.get("pronunciation_delivery_variant")
            or PRONUNCIATION_DELIVERY_LOCKED
        )
        if not spoken_text_sha256:
            spoken_text, _anchors = self._spoken_text_with_pronunciation_variant(
                item,
                pronunciation_delivery_variant,
            )
            spoken_text_sha256 = hashlib.sha256(
                spoken_text.encode("utf-8")
            ).hexdigest()
        decode_mode = (
            "greedy"
            if confirmation
            else f"beam{int(self.settings.get('asr', {}).get('beam_size', 5))}"
        )
        normalized_context_mode = str(context_mode)
        requested_repeat_count, effective_repeat_count = (
            self._context_repeat_count_provenance(
                result,
                normalized_context_mode,
            )
        )
        anchor_metrics = result.get(LOCKED_NAME_ANCHOR_METRICS_KEY)
        anchor_failure_codes = (
            [
                str(code)
                for code in anchor_metrics.get("failure_codes", [])
                if str(code).strip()
            ]
            if isinstance(anchor_metrics, dict)
            else []
        )
        metrics = {
            "verdict": asr_verdict,
            "passed": asr_verdict == ASR_PASS,
            "reason": str(result.get("reason", "ASR_INCONCLUSIVE")),
            "transcript": str(result.get("transcript", "")),
            "similarity": float(result.get("similarity", 0.0)),
            "wer": float(result.get("wer", 1.0)),
            ASR_REPEATED_CONTENT_KEY: result.get(ASR_REPEATED_CONTENT_KEY),
            "repairable": bool(result.get("repairable", False)),
            "severe": bool(result.get("severe", False)),
            "decode_mode": decode_mode,
            "decode_provenance": result.get("decode_provenance"),
            "context_mode": normalized_context_mode,
            "requested_repeat_count": requested_repeat_count,
            "effective_repeat_count": effective_repeat_count,
            "selected": bool(selected),
            "repair_round": repair_round,
            "delivery_mode": str(delivery_mode),
            "generation_seed": (
                int(item["generation_seed"])
                if item.get("generation_seed") is not None
                else None
            ),
            "spoken_text_sha256": spoken_text_sha256,
            "pronunciation_delivery_variant": pronunciation_delivery_variant,
            "voice_profile_id": signal.get(
                "voice_profile_id",
                locked_voice.get("voice_profile_id"),
            ),


            GENERATION_CEILING_METRIC: signal.get(GENERATION_CEILING_METRIC),
            GENERATION_ENDPOINT_ACTIVE_METRIC: signal.get(
                GENERATION_ENDPOINT_ACTIVE_METRIC
            ),
            "segment_candidate_id": item.get("segment_candidate_id"),
            "generation_kind": (
                "split" if signal.get("split_parts") else "direct"
            ),
            "split_checkpoint_seed": signal.get("split_checkpoint_seed"),
            "split_seed_salt_prefix": signal.get("split_seed_salt_prefix"),
            SPLIT_STRATEGY_FIELD: signal.get(SPLIT_STRATEGY_FIELD),
            SPLIT_MAX_CHARS_FIELD: signal.get(SPLIT_MAX_CHARS_FIELD),
            SPLIT_REPEAT_NGRAM_FIELD: signal.get(SPLIT_REPEAT_NGRAM_FIELD),
            # F4: chép sang check để bằng chứng kích hoạt tách alias nằm cùng chỗ với
            # `repeated_content`, gắn với checksum bản thu (ProjectDB._repeat_alias_split_evidence_conn).
            SYLLABLE_DURATION_RATIO_METRIC: signal.get(SYLLABLE_DURATION_RATIO_METRIC),
            SYLLABLE_DURATION_OUTLIER_METRIC: signal.get(SYLLABLE_DURATION_OUTLIER_METRIC),
            "split_parts": signal.get("split_parts", []),
            LOCKED_NAME_ANCHOR_METRICS_KEY: anchor_metrics,
            "spelling_alias_evidence": result.get("spelling_alias_evidence"),
            "failure_codes": anchor_failure_codes,
        }
        for field in HA_VOCALIZATION_PROVENANCE_FIELDS:
            metrics[field] = signal.get(field)
        for field in POSTPROCESS_PROVENANCE_FIELDS:
            metrics[field] = signal.get(field)
        evidence_failure_codes = list(anchor_failure_codes)
        if evidence_verdict != QUALITY_VERDICT_PASS:
            reason = str(metrics["reason"])
            if reason not in evidence_failure_codes:
                evidence_failure_codes.append(reason)
        metrics["failure_codes"] = list(evidence_failure_codes)
        check_id = self.db.record_quality_check(
            scope=QUALITY_SCOPE_SEGMENT,
            stage=SEGMENT_ASR_DECODE_QUALITY_STAGE,
            segment_id=segment_id,
            artifact_sha256=artifact_sha256,
            policy_hash=self.quality_policy_hash,
            policy_version=QUALITY_POLICY_VERSION,
            verdict=evidence_verdict,
            metrics=metrics,
            failure_codes=tuple(evidence_failure_codes),
            attempt=self._next_segment_quality_attempt(
                segment_id,
                SEGMENT_ASR_DECODE_QUALITY_STAGE,
            ),
        )
        return {
            "quality_check_id": check_id,
            "artifact_sha256": artifact_sha256,
            **metrics,
        }

    def _record_segment_audio_gate(
        self,
        item: dict[str, Any],
        result: dict[str, Any],
        *,
        verdict: str,
        confirmation: bool,
        decode_evidence: list[dict[str, Any]] | None = None,
        repair_action: str | None = None,
    ) -> int:
        segment_id = int(item["id"])
        _wav_path, artifact_sha256 = self._validated_segment_wav_identity(item)
        signal = self._segment_signal_provenance(item)
        reason = str(result.get("reason", "ok"))
        selected_context_mode = str(result.get("selected_context_mode", "direct"))
        requested_repeat_count, effective_repeat_count = (
            self._context_repeat_count_provenance(
                result,
                selected_context_mode,
            )
        )
        anchor_metrics = result.get(LOCKED_NAME_ANCHOR_METRICS_KEY)
        result_failure_codes: list[str] = []
        for code in result.get("failure_codes", []):
            normalized_code = str(code).strip()
            if normalized_code and normalized_code not in result_failure_codes:
                result_failure_codes.append(normalized_code)
        if isinstance(anchor_metrics, dict):
            for code in anchor_metrics.get("failure_codes", []):
                normalized_code = str(code).strip()
                if normalized_code and normalized_code not in result_failure_codes:
                    result_failure_codes.append(normalized_code)
        if verdict == QUALITY_VERDICT_PASS:
            result_failure_codes = []
        elif reason not in result_failure_codes:
            result_failure_codes.append(reason)
        return self.db.record_quality_check(
            scope=QUALITY_SCOPE_SEGMENT,
            stage=SEGMENT_AUDIO_QUALITY_STAGE,
            segment_id=segment_id,
            artifact_sha256=artifact_sha256,
            policy_hash=self.quality_policy_hash,
            policy_version=QUALITY_POLICY_VERSION,
            verdict=verdict,
            metrics={
                "verdict": _asr_verdict(result),
                "reason": reason,
                "transcript": str(result.get("transcript", "")),
                "similarity": float(result.get("similarity", 0.0)),
                "wer": float(result.get("wer", 0.0)),
                ASR_REPEATED_CONTENT_KEY: result.get(ASR_REPEATED_CONTENT_KEY),
                "confirmation_decode": bool(confirmation),
                "selected_context_mode": selected_context_mode,
                "requested_repeat_count": requested_repeat_count,
                "effective_repeat_count": effective_repeat_count,
                "dual_decode_required": bool(result.get("dual_decode_required", False)),
                "dual_decode_passed": bool(result.get("dual_decode_passed", False)),
                "confirmation_verdicts": list(
                    result.get("confirmation_verdicts", [])
                ),
                "tts_error": str(result.get("tts_error", "")),
                "decode_failure_reasons": list(
                    result.get("decode_failure_reasons", [])
                ),
                "decode_evidence": list(decode_evidence or []),
                "pronunciation_delivery_variant": str(
                    signal.get("pronunciation_delivery_variant")
                    or PRONUNCIATION_DELIVERY_LOCKED
                ),
                "spoken_text_sha256": str(signal.get("spoken_text_sha256") or ""),
                LOCKED_NAME_ANCHOR_METRICS_KEY: anchor_metrics,
                "repeated_short_context": (
                    selected_context_mode
                    in {"repeat3", COLLAPSED_SHORT_CONTEXT_MODE}
                    or str(result.get("reason", "")) == "ASR_REPEATED_SHORT_PASS"
                ),
            },
            failure_codes=tuple(result_failure_codes),
            repair_action=repair_action,
            attempt=self._next_segment_quality_attempt(segment_id),
        )

    def _perceptual_qa_enabled(self) -> bool:
        return bool(self.settings.get("perceptual_qa", {}).get("enabled", False))

    def _perceptual_qa_uses_gpu(self) -> bool:
        device = str(self.settings.get("perceptual_qa", {}).get("device", "cpu"))
        return device.strip().casefold().startswith("cuda")

    def _segment_has_current_content_qa(self, row: Any) -> bool:
        artifact_sha256 = str(row["wav_sha256"] or "").strip()
        return self.db.segment_audio_is_current_qa_verified(
            int(row["id"]),
            artifact_sha256,
            SEGMENT_AUDIO_QUALITY_STAGE,
        )

    def _segment_has_current_audio_qa(self, row: Any) -> bool:
        if not self._segment_has_current_content_qa(row):
            return False
        artifact_sha256 = str(row["wav_sha256"] or "").strip()
        return not self._perceptual_qa_enabled() or self.db.segment_audio_is_current_qa_verified(
            int(row["id"]),
            artifact_sha256,
            SEGMENT_PERCEPTUAL_QUALITY_STAGE,
        )

    def _listener_ruled_on_this_take(self, row: Any) -> bool:
        """Has a person already listened to *this exact recording* and let it stand?

        `accept` exists because some segments cannot be settled by any amount of machinery -
        alpha.32's blocked takes had their Vietnamese transcribed perfectly and only a
        transliterated English name coming back as letters, and five repair rounds changed
        nothing. A listener rules, the chapter publishes.

        But the acceptance lived only in `listener_audio_acceptances`, and the resume scan
        below reads `quality_checks`, so the next resume re-failed the very segment somebody
        had just cleared. alpha.46 showed it end to end: seven verdicts were carried into the
        project, `what_blocks_publication` reported chapters 3, 9 and 10 unblocked, and the
        resume marked all three ASR_CONTENT_GATE_FAILED again - against the same
        wav_sha256 the acceptance names. The gate that `accept` was written to remove came
        back one resume later.

        Bound to the checksum, like every other use of an acceptance: re-cutting the take
        voids it, because the person agreed to a recording rather than to a row.
        """
        artifact_sha256 = str(row["wav_sha256"] or "").strip()
        if not artifact_sha256:
            return False
        accepted = self.db.ruled_segment_warnings()
        return bool(accepted.get((str(row["stable_id"]), artifact_sha256)))

    def _segment_has_current_asr_failure(self, row: Any) -> bool:
        if str(row["status"]) in {SegmentStatus.ANALYZED.value, SegmentStatus.PENDING.value}:
            return False
        artifact_sha256 = str(row["wav_sha256"] or "").strip()
        if not artifact_sha256:
            return False
        if self._listener_ruled_on_this_take(row):
            return False
        check = self.db.latest_quality_check(
            scope=QUALITY_SCOPE_SEGMENT,
            stage=SEGMENT_AUDIO_QUALITY_STAGE,
            segment_id=int(row["id"]),
        )
        return bool(
            check is not None
            and str(check["artifact_sha256"] or "") == artifact_sha256
            and str(check["verdict"]) in {QUALITY_VERDICT_FAIL, ASR_INCONCLUSIVE}
        )

    def _chapter_has_current_segment_audio_qa(self, chapter_id: int) -> bool:
        if not self.db.chapter_segments_have_current_audio_qa(
            chapter_id,
            SEGMENT_AUDIO_QUALITY_STAGE,
        ):
            return False
        return not self._perceptual_qa_enabled() or self.db.chapter_segments_have_current_audio_qa(
            chapter_id,
            SEGMENT_PERCEPTUAL_QUALITY_STAGE,
        )

    def _record_segment_perceptual_evidence(
        self,
        item: Any,
        result: dict[str, Any],
        *,
        verdict: str,
        failure_codes: tuple[str, ...] = (),
        repair_action: str | None = None,
    ) -> int:
        segment_id = int(item["id"])
        artifact_sha256 = str(item["wav_sha256"] or "").strip()
        wav_path = self._book_file(item["wav_path"]) if item["wav_path"] else Path("")  # chưa có WAV: như trước, không phải file
        if (
            not artifact_sha256
            or not wav_path.is_file()
            or sha256_file(wav_path) != artifact_sha256
        ):
            raise AudioQualityError(
                f"WAV changed before perceptual QA evidence for {item['stable_id']}"
            )
        return self.db.record_quality_check(
            scope=QUALITY_SCOPE_SEGMENT,
            stage=SEGMENT_PERCEPTUAL_QUALITY_STAGE,
            segment_id=segment_id,
            artifact_sha256=artifact_sha256,
            policy_hash=self.quality_policy_hash,
            policy_version=QUALITY_POLICY_VERSION,
            verdict=verdict,
            metrics=result,
            failure_codes=failure_codes,
            repair_action=repair_action,
            attempt=self._next_segment_quality_attempt(
                segment_id,
                SEGMENT_PERCEPTUAL_QUALITY_STAGE,
            ),
        )

    def _effective_perceptual_profile(self, row: Any) -> Any:
        # A thought is read in the thinker's own voice, so its baseline is that voice's
        # preview - taking the narrator's would compare a character against a reference
        # that never spoke the line. Only an unattributed thought reads as the narrator.
        if thought_reads_as_narrator(row["kind"], row["speaker"], row["voice_profile_id"]):
            profile = self.db.voice_profile_by_key("narrator")
        else:
            profile = self.db.voice_profile(int(row["voice_profile_id"]))
        # The graded artifact is always the raw take, so the baseline is the preset's own
        # untouched preview.
        return profile

    def _evaluate_perceptual_audio_item(
        self,
        row: Any,
        *,
        gate_label: str,
        prefetched_score: float | None = None,
    ) -> dict[str, Any]:
        perceptual_uses_gpu = self._perceptual_qa_uses_gpu()
        if perceptual_uses_gpu:
            self._release_tts("perceptual_GPU_memory_unprofiled")
        self._resource_gate(
            gate_label,
            release_active=self.perceptual_qa.unload,
            require_gpu=perceptual_uses_gpu,
            require_cpu_io=not perceptual_uses_gpu,
        )
        profile = self._effective_perceptual_profile(row)
        preset_name = str(profile["preset_name"] or "").strip()
        result = self.perceptual_qa.verify(
            self._book_file(row["wav_path"]),
            preset_name,

            prefetched_score=prefetched_score,
        )
        perceptual_verdict = str(result.get("verdict", PERCEPTUAL_INCONCLUSIVE))
        reason = str(result.get("reason", "PERCEPTUAL_EVIDENCE_ERROR"))
        short_audio_exemption = (
            perceptual_verdict == PERCEPTUAL_INCONCLUSIVE
            and reason == PERCEPTUAL_SHORT_AUDIO_REASON
        )
        return {
            **result,

            "policy_exemption": "short_audio" if short_audio_exemption else None,
        }

    @staticmethod
    def _classify_perceptual_result(
        result: dict[str, Any],
        *,
        allow_short_audio_exemption: bool = True,
    ) -> tuple[str, tuple[str, ...]]:
        perceptual_verdict = str(result.get("verdict", PERCEPTUAL_INCONCLUSIVE))
        if perceptual_verdict == PERCEPTUAL_OK or (
            allow_short_audio_exemption
            and result.get("policy_exemption") == "short_audio"
        ):
            return QUALITY_VERDICT_PASS, ()
        reason = str(result.get("reason", "PERCEPTUAL_EVIDENCE_ERROR"))
        warning_code = (
            PERCEPTUAL_NATURALNESS_REVIEW_CODE
            if perceptual_verdict == PERCEPTUAL_REVIEW
            else reason
        )
        return "inconclusive", (warning_code,)

    def _verify_segment_candidate_perceptual(
        self,
        segment: Any,
        candidate: Any,
        chapter: Any,
    ) -> Any:
        candidate_item = self._segment_candidate_item(segment, candidate)
        candidate_repair_requirement = str(
            candidate["candidate_repair_requirement"]
        )
        require_naturalness_improvement = (
            candidate_repair_requirement == NATURALNESS_IMPROVEMENT_REQUIREMENT
        )
        require_strict_short_audio_gate = (
            require_naturalness_improvement
            or str(candidate["postprocess_profile"]) == POSTPROCESS_PROFILE_TEMPO
        )
        candidate_signal = json.loads(str(candidate["signal_json"] or "{}"))
        if not isinstance(candidate_signal, dict):
            raise RuntimeError("candidate perceptual signal provenance is invalid")
        try:
            result = self._evaluate_perceptual_audio_item(
                candidate_item,
                gate_label=(
                    f"UTMOSv2 candidate chapter {chapter['chapter_index']} "
                    f"segment {segment['seq']}"
                ),
            )
            result = {
                **result,
                "candidate_repair_requirement": candidate_repair_requirement,
            }
            for field in POSTPROCESS_PROVENANCE_FIELDS:
                result[field] = candidate_signal.get(field)
        except (PerceptualQAUnavailable, KeyError, TypeError, ValueError) as exc:
            reason = (
                exc.reason
                if isinstance(exc, PerceptualQAUnavailable)
                else "PERCEPTUAL_EVIDENCE_ERROR"
            )
            result = {
                "verdict": PERCEPTUAL_INCONCLUSIVE,
                "reason": reason,
                "review_required": True,

                "candidate_repair_requirement": candidate_repair_requirement,
                "error": str(exc),
            }
            for field in POSTPROCESS_PROVENANCE_FIELDS:
                result[field] = candidate_signal.get(field)
            self._record_segment_perceptual_evidence(
                candidate_item,
                result,
                verdict=QUALITY_VERDICT_FAIL,
                failure_codes=(reason,),
            )
            raise ChapterQualityError(
                f"Mandatory perceptual QA is unavailable for {segment['stable_id']}: {exc}",
                metrics={
                    "segment_id": int(segment["id"]),
                    "candidate_id": int(candidate["id"]),
                    **result,
                },
                failure_codes=(reason,),
                review_required=True,
            ) from exc

        evidence_verdict, failure_codes = self._classify_perceptual_result(
            result,
            allow_short_audio_exemption=not require_strict_short_audio_gate,
        )
        quality_check_id = self._record_segment_perceptual_evidence(
            candidate_item,
            result,
            verdict=evidence_verdict,
            failure_codes=failure_codes,
        )
        perceptual_verdict = str(result.get("verdict", PERCEPTUAL_INCONCLUSIVE))
        strict_short_audio = (
            require_strict_short_audio_gate
            and str(result.get("reason") or "") == PERCEPTUAL_SHORT_AUDIO_REASON
        )
        if (
            evidence_verdict != QUALITY_VERDICT_PASS
            and perceptual_verdict != PERCEPTUAL_REVIEW
            and not strict_short_audio
        ):
            reason = str(result.get("reason", "PERCEPTUAL_EVIDENCE_ERROR"))
            raise ChapterQualityError(
                f"Perceptual QA is inconclusive for {segment['stable_id']}: {reason}",
                metrics={
                    "segment_id": int(segment["id"]),
                    "candidate_id": int(candidate["id"]),
                    **result,
                },
                failure_codes=failure_codes,
                review_required=True,
            )
        return self.db.checkpoint_segment_candidate_perceptual(
            int(candidate["id"]),
            quality_check_id=quality_check_id,
        )

    def _perceptual_pending_rows(self, chapter_id: int) -> list[Any]:
        """Segments of this chapter whose current audio has no perceptual evidence yet."""
        return [
            row
            for row in self.db.list_segments(chapter_id=chapter_id)
            if str(row["status"]) != SegmentStatus.FAILED.value
            and row["wav_path"]
            and not self.db.segment_audio_is_current_qa_verified(
                int(row["id"]),
                str(row["wav_sha256"] or ""),
                SEGMENT_PERCEPTUAL_QUALITY_STAGE,
            )
        ]

    def _start_perceptual_prefetch(self, chapter: Any) -> None:
        """Score this chapter on the CPU while Whisper reads it on the GPU.

        Measured on alpha.25, ASR is the most expensive stage of a run - 3,870 seconds
        against TTS's 2,055 - and perceptual scoring is 2,538 seconds that ran after it,
        on the CPU, while the GPU had nothing left to do. In nine of ten chapters the ASR
        time was longer than the scoring time, so nearly all of the scoring fits inside it.

        Nothing about a verdict moves. The parent still judges every segment itself, in the
        same order, against the same thresholds; only the arithmetic that produces a number
        from a file happens sooner. A score is filed under the checksum of the audio it
        heard, so a take that ASR repair replaces afterwards cannot pick up the old score -
        the lookup simply misses and the parent scores the new take itself.

        This is called once Whisper is resident, not before: the worker count comes from a
        free-RAM snapshot, and a snapshot taken while the model was still unloaded would
        promise the pool memory that the model is about to want.
        """
        if self._perceptual_prefetch is not None:
            return
        if not self._perceptual_qa_enabled() or self._perceptual_qa_uses_gpu():
            return
        chapter_id = int(chapter["id"])
        pending = self._perceptual_pending_rows(chapter_id)
        if len(pending) < 2:
            return
        # A non-blocking read of the same decision the gate blocks on. The gate itself
        # loops until the machine is ready, and looping here would stall the ASR that this
        # is supposed to hide behind; a busy machine simply keeps today's behaviour.
        snapshot = self.resources.snapshot()
        decision = self.resources.decide(snapshot)
        if decision.critical or not decision.allow_cpu_heavy_work:
            self.log(
                "Bỏ qua chấm sẵn perceptual song song với ASR: máy đang bận "
                f"({decision.reason}). Sẽ chấm sau khi ASR xong, như trước đây."
            )
            return
        pool = PerceptualScorePool(
            self.settings,
            self.log,
            workers=self._perceptual_pool_workers(),
            threads=self._perceptual_worker_threads(),
        )
        wav_paths = [str(row["wav_path"]) for row in pending]
        free_ram_gb = float(snapshot.free_ram_gb)
        # The synthesis pool starts moments after this one and takes RAM this snapshot still
        # counts as free. usable_for has taken a reserve for exactly that since it was
        # written - "RAM this pool would otherwise take from the model about to want it" -
        # and nothing has ever passed one, so the perceptual pool sized itself as though it
        # were alone. On alpha.47 that meant 8 scoring workers plus 3 synthesis workers,
        # 24.2 GB of 31.3, and a run in yield_heavy at 2.0 GB free.
        workers = pool.usable_for(
            len(wav_paths), free_ram_gb, reserve_ram_gb=self._synthesis_pool_ram_reserve()
        )
        if workers < 2:
            # Silence here would be the worst outcome to debug: the run behaves exactly as
            # it did before the overlap existed, saves none of the ~2,500 seconds it was
            # built for, and leaves nothing in the log to say why. Roughly four gigabytes
            # free is where this starts paying.
            self.log(
                f"Bỏ qua chấm sẵn perceptual song song với ASR: chỉ {free_ram_gb:.1f}\u00a0GB "
                f"RAM trống cho {len(wav_paths)} đoạn, không đủ cho hai tiến trình."
            )
            return
        # The pool logs from the worker thread, so its lines are collected and replayed on
        # the main thread when the scores are collected. Interleaving them with the ASR
        # progress of a different stage would make the log lie about the order of events.
        messages: list[str] = []
        handle: dict[str, Any] = {
            "chapter_id": chapter_id,
            "scores": {},
            "messages": messages,
            "requested": len(wav_paths),
            "workers": workers,
        }

        def run() -> None:
            try:
                handle["scores"] = pool.score_many(wav_paths, free_ram_gb=free_ram_gb)
            except Exception as exc:  # noqa: BLE001
                # Never a quality problem: an empty map means the parent scores everything.
                messages.append(f"Chấm sẵn perceptual song song thất bại ({exc}).")
                handle["scores"] = {}

        pool.log = messages.append
        thread = threading.Thread(
            target=run,
            name=f"perceptual-prefetch-ch{chapter_id}",
            daemon=True,
        )
        handle["thread"] = thread
        self._perceptual_prefetch = handle
        thread.start()
        self.log(
            f"Chấm sẵn perceptual chapter {chapter['chapter_index']} song song với ASR: "
            f"{len(wav_paths)} đoạn trên {workers} tiến trình."
        )

    def _collect_perceptual_prefetch(self, chapter_id: int) -> dict[str, float]:
        """Take the scores the background pool produced, or nothing if it was not started."""
        handle = self._perceptual_prefetch
        self._perceptual_prefetch = None
        if handle is None or int(handle["chapter_id"]) != chapter_id:
            return {}
        handle["thread"].join()
        for message in handle["messages"]:
            self.log(message)
        scores = dict(handle["scores"])
        if scores:
            self.log(
                f"Chấm sẵn song song xong: {len(scores)}/{handle['requested']} đoạn "
                "có điểm trước khi ASR kết thúc."
            )
        return scores

    def _synthesis_pool_ram_reserve(self) -> float:
        """RAM the synthesis pool is about to want, which no snapshot can see yet.

        Sized from the configured ceiling rather than from what the pool will actually
        build, because the pool has not decided yet and asking later is too late - the
        scoring workers are already resident by then. Reserving for a pool that turns out
        smaller costs one scoring worker; not reserving cost alpha.47 the whole throttle.

        A synthesis worker measured 2.33 GB resident on alpha.47, the same order as a
        scoring one, so the scoring constant stands in for both rather than inventing a
        second number nobody re-measures.
        """
        if self._tts_pool_failed:
            return 0.0
        ceiling = int(self.settings.get("tts", {}).get("parallel_workers", 0))
        if ceiling < 2:
            return 0.0
        from .tts_pool import TTS_POOL_RAM_HEADROOM_GB

        return float(ceiling) * TTS_WORKER_RAM_GB + TTS_POOL_RAM_HEADROOM_GB

    def _prefetch_perceptual_scores(
        self,
        pending: list[Any],
        gate_label: str,
        *,
        reserve_ram_gb: float = 0.0,
    ) -> dict[str, float]:
        """Score this chapter's pending takes across processes before judging any of them.

        Scoring is a pure read - a file in, a number out - so spreading it over the idle
        cores costs nothing the gates depend on. The verdicts below are untouched: they run
        in this process, in the same order, against the same thresholds. A file the pool
        did not return simply is not in the map, and the parent scores it itself.

        Scores come back keyed by the checksum of the audio each one heard, so a take that
        ASR repair replaced after this ran cannot be looked up by the row that replaced it.
        """
        if not pending or self._perceptual_qa_uses_gpu():
            return {}
        pool = PerceptualScorePool(
            self.settings,
            self.log,
            workers=self._perceptual_pool_workers(),
            threads=self._perceptual_worker_threads(),
        )
        wav_paths = [str(row["wav_path"]) for row in pending]
        snapshot = self.resources.snapshot()
        workers = pool.usable_for(
            len(wav_paths), float(snapshot.free_ram_gb), reserve_ram_gb=reserve_ram_gb
        )
        if workers < 2:
            return {}
        # The gate runs once for the batch rather than once per file: the pool holds the
        # CPU for its whole duration, so a mid-batch yield would have nothing to release.
        self._resource_gate(
            f"{gate_label} ({workers} tiến trình)",
            release_active=self.perceptual_qa.unload,
            require_gpu=False,
            require_cpu_io=True,
        )
        scores = pool.score_many(
            wav_paths,
            free_ram_gb=float(snapshot.free_ram_gb),
            reserve_ram_gb=reserve_ram_gb,
        )
        if scores:
            self.log(
                f"{gate_label}: chấm sẵn {len(scores)}/{len(wav_paths)} đoạn "
                f"trên {workers} tiến trình."
            )
        return scores

    def _perceptual_pool_workers(self) -> int:
        return int(self.settings.get("perceptual_qa", {}).get("parallel_workers", 0))

    def _perceptual_worker_threads(self) -> int:
        return int(
            self.settings.get("perceptual_qa", {}).get(
                "worker_threads", DEFAULT_PERCEPTUAL_WORKER_THREADS
            )
        )

    def _verify_chapter_perceptual_audio(self, chapter: Any) -> list[dict[str, Any]]:
        if not self._perceptual_qa_enabled():
            return []
        chapter_id = int(chapter["id"])
        rows = self.db.list_segments(chapter_id=chapter_id)
        pending = [
            row
            for row in rows
            if str(row["status"]) != SegmentStatus.FAILED.value
            and not self.db.segment_audio_is_current_qa_verified(
                int(row["id"]),
                str(row["wav_sha256"] or ""),
                SEGMENT_PERCEPTUAL_QUALITY_STAGE,
            )
        ]
        label = f"Perceptual QA chapter {chapter['chapter_index']}"
        review_candidates: list[dict[str, Any]] = []
        self._progress(label, 0, len(pending))
        prefetched_scores = self._collect_perceptual_prefetch(chapter_id)
        if not prefetched_scores:
            prefetched_scores = self._prefetch_perceptual_scores(pending, label)
        accepted_takes = self.db.ruled_segment_takes()
        for index, row in enumerate(pending, 1):
            # The sixth gate to overrule a listener, and it only became reachable because the
            # five before it were fixed: the segment now keeps `warning` instead of being
            # marked failed, so the run walks on to here instead of stopping earlier.
            #
            # An acceptance deliberately leaves the machine's ASR verdict at `fail` - a person
            # overruled it rather than it changing its mind - so demanding a passing ASR check
            # before scoring refuses exactly the takes an acceptance exists to release, and
            # the chapter dies with PERCEPTUAL_ASR_EVIDENCE_MISSING. alpha.50 chapter 3 hit
            # it on c00003_s0000029, whose verdict was given on 2026-09-04 and whose audio is
            # byte-identical to what was heard.
            #
            # Keyed by artifact like every other use, so a re-cut take is judged on its own.
            heard = (str(row["stable_id"]), str(row["wav_sha256"] or "")) in accepted_takes
            if not heard and not self.db.segment_audio_is_current_qa_verified(
                int(row["id"]),
                str(row["wav_sha256"] or ""),
                SEGMENT_AUDIO_QUALITY_STAGE,
            ):
                raise ChapterQualityError(
                    f"Perceptual QA requires current ASR evidence for {row['stable_id']}",
                    metrics={"segment_id": int(row["id"])},
                    failure_codes=("PERCEPTUAL_ASR_EVIDENCE_MISSING",),
                    review_required=True,
                )
            try:
                result = self._evaluate_perceptual_audio_item(
                    row,
                    gate_label=(
                        f"UTMOSv2 chapter {chapter['chapter_index']} segment {row['seq']}"
                    ),
                    prefetched_score=prefetched_scores.get(str(row["wav_sha256"] or "")),
                )
            except (PerceptualQAUnavailable, KeyError, TypeError, ValueError) as exc:
                reason = (
                    exc.reason
                    if isinstance(exc, PerceptualQAUnavailable)
                    else "PERCEPTUAL_EVIDENCE_ERROR"
                )
                result = {
                    "verdict": PERCEPTUAL_INCONCLUSIVE,
                    "reason": reason,
                    "review_required": True,

                    "error": str(exc),
                }
                self._record_segment_perceptual_evidence(
                    row,
                    result,
                    verdict=QUALITY_VERDICT_FAIL,
                    failure_codes=(reason,),
                )
                self.db.mark_perceptual_result(int(row["id"]), warning_code=reason)
                raise ChapterQualityError(
                    f"Mandatory perceptual QA is unavailable for {row['stable_id']}: {exc}",
                    metrics={"segment_id": int(row["id"]), **result},
                    failure_codes=(reason,),
                    review_required=True,
                ) from exc

            perceptual_verdict = str(result.get("verdict", PERCEPTUAL_INCONCLUSIVE))
            evidence_verdict, failure_codes = self._classify_perceptual_result(result)
            if evidence_verdict == QUALITY_VERDICT_PASS:
                self._record_segment_perceptual_evidence(
                    row,
                    result,
                    verdict=QUALITY_VERDICT_PASS,
                )
                self.db.mark_perceptual_result(int(row["id"]))
            else:
                warning_code = failure_codes[0]
                quality_check_id = self._record_segment_perceptual_evidence(
                    row,
                    result,
                    verdict=evidence_verdict,
                    failure_codes=failure_codes,
                    repair_action=(
                        NATURALNESS_REPAIR_ACTION
                        if perceptual_verdict == PERCEPTUAL_REVIEW
                        else None
                    ),
                )
                self.db.mark_perceptual_result(
                    int(row["id"]),
                    warning_code=warning_code,
                )
                if perceptual_verdict == PERCEPTUAL_REVIEW:
                    review_item = dict(row)
                    review_item["perceptual_repair_trigger_check_id"] = (
                        quality_check_id
                    )
                    review_candidates.append(review_item)
            self._progress(label, index, len(pending))
        return review_candidates

    def _repair_chapter_perceptual_candidates(
        self,
        chapter: Any,
        verifier: WhisperVerifier,
        review_candidates: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        repair_rounds = int(
            self.settings.get("perceptual_qa", {}).get("repair_rounds", 0)
        )
        if repair_rounds <= 0:
            return review_candidates
        repair_targets = {
            int(item["id"]): dict(item)
            for item in review_candidates
        }
        chapter_segments = {
            int(item["id"]): dict(item)
            for item in self.db.list_segments(chapter_id=int(chapter["id"]))
        }
        durable_candidates: dict[int, list[Any]] = {}
        for candidate in self.db.list_segment_candidates(
            policy_hash=self.quality_policy_hash
        ):
            segment_id = int(candidate["segment_id"])
            if segment_id in chapter_segments:
                durable_candidates.setdefault(segment_id, []).append(candidate)
        for segment_id, candidates in durable_candidates.items():
            naturalness_candidates = [
                candidate
                for candidate in candidates
                if str(candidate["candidate_repair_requirement"])
                == NATURALNESS_IMPROVEMENT_REQUIREMENT
            ]
            if not naturalness_candidates:
                continue
            trigger_check_ids = {
                int(candidate["repair_trigger_check_id"])
                for candidate in naturalness_candidates
                if candidate["repair_trigger_check_id"] is not None
            }
            if (
                len(naturalness_candidates) != len(candidates)
                or len(trigger_check_ids) != 1
            ):
                raise RuntimeError(
                    "durable perceptual candidate ledger has mixed repair bindings"
                )
            repair_item = repair_targets.get(
                segment_id,
                dict(chapter_segments[segment_id]),
            )
            repair_item["perceptual_repair_trigger_check_id"] = next(
                iter(trigger_check_ids)
            )
            repair_targets[segment_id] = repair_item
        if not repair_targets:
            return review_candidates
        unresolved: list[dict[str, Any]] = []
        maximum_state_iterations = max(8, repair_rounds * 6 + 8)
        for _state_iteration in range(maximum_state_iterations):
            if not repair_targets:
                break
            self.db.reconcile_segment_candidate_artifacts(self.quality_policy_hash)
            generation_jobs: list[tuple[dict[str, Any], Any]] = []
            beam_jobs: list[tuple[dict[str, Any], Any]] = []
            greedy_jobs: list[tuple[dict[str, Any], Any]] = []
            perceptual_jobs: list[tuple[dict[str, Any], Any]] = []
            promotion_jobs: list[tuple[dict[str, Any], Any]] = []
            completed_ids: list[int] = []
            progressed = False

            for segment_id, repair_context in list(repair_targets.items()):
                segment = dict(self.db.get_segment(segment_id))
                # segment_candidates is UNIQUE(segment_id, policy_hash, repair_round), so
                # the two repair tracks share one round-number space and a segment belongs
                # to whichever claimed it first. Its rounds therefore carry that track's
                # budget - asr.repair_rounds is 5, perceptual_qa.repair_rounds is 2 - and
                # asserting this loop's budget over a segment the ASR loop already claimed
                # raised "stored candidate repair budget differs from the active repair
                # context" and ended alpha.32 a second time.
                #
                # A budget is only this loop's to set when nothing has been allocated yet.
                # Otherwise the segment's own rounds decide, and a segment that spent them
                # on ASR repairs plans "exhausted" - which is the honest answer rather than
                # a crash.
                existing_candidates = self.db.list_segment_candidates(
                    segment_id=segment_id,
                    policy_hash=self.quality_policy_hash,
                )
                # And a segment already belongs to one repair track. Its rounds must share
                # a requirement and a trigger - allocate_segment_candidate refuses
                # "same-policy candidate rounds cannot mix repair trigger bindings" - so a
                # naturalness candidate cannot join a segment the ASR loop claimed, even
                # though the plan will happily propose one. Following that proposal is the
                # fourth crash of this family, and the budget fix above is what made it
                # reachable.
                #
                # There is nothing this loop can do for such a segment. The review stays a
                # PERCEPTUAL_NATURALNESS_REVIEW warning, which is what `accept` is for.
                claimed_by_other_track = any(
                    str(row["candidate_repair_requirement"])
                    != NATURALNESS_IMPROVEMENT_REQUIREMENT
                    for row in existing_candidates
                )
                if claimed_by_other_track:
                    self.log(
                        f"Segment {segment['stable_id']} đã thuộc đường sửa ASR; "
                        "review naturalness của nó ở lại dạng cảnh báo."
                    )
                    unresolved.append(segment)
                    completed_ids.append(segment_id)
                    progressed = True
                    continue
                plan = self.db.segment_candidate_resume_plan(
                    segment_id,
                    self.quality_policy_hash,
                    None if existing_candidates else repair_rounds,
                )
                action = str(plan["action"])
                if action == "allocate":
                    candidate_repair_requirement = str(
                        plan.get(
                            "candidate_repair_requirement",
                            NATURALNESS_IMPROVEMENT_REQUIREMENT,
                        )
                    )
                    repair_trigger_check_id = plan.get(
                        "repair_trigger_check_id",
                        repair_context.get(
                            "perceptual_repair_trigger_check_id"
                        ),
                    )
                    if (
                        candidate_repair_requirement
                        != NATURALNESS_IMPROVEMENT_REQUIREMENT
                        or repair_trigger_check_id is None
                    ):
                        raise RuntimeError(
                            "perceptual candidate resume lacks its durable naturalness trigger"
                        )
                    candidate = self._allocate_segment_candidate(
                        segment,
                        int(plan["repair_round"]),
                        repair_rounds,
                        candidate_repair_requirement=(
                            candidate_repair_requirement
                        ),
                        repair_trigger_check_id=int(
                            repair_trigger_check_id
                        ),
                    )
                    generation_jobs.append((segment, candidate))
                    progressed = True
                elif action == "generate":
                    generation_jobs.append(
                        (
                            segment,
                            self.db.get_segment_candidate(int(plan["candidate_id"])),
                        )
                    )
                elif action == "decode_beam":
                    beam_jobs.append(
                        (segment, self.db.get_segment_candidate(int(plan["candidate_id"])))
                    )
                elif action == "decode_greedy":
                    greedy_jobs.append(
                        (segment, self.db.get_segment_candidate(int(plan["candidate_id"])))
                    )
                elif action == "verify_perceptual":
                    perceptual_jobs.append(
                        (segment, self.db.get_segment_candidate(int(plan["candidate_id"])))
                    )
                elif action == "promote":
                    promotion_jobs.append(
                        (segment, self.db.get_segment_candidate(int(plan["candidate_id"])))
                    )
                elif action == "exhausted":
                    unresolved.append(segment)
                    completed_ids.append(segment_id)
                    progressed = True
                elif action == "complete":
                    completed_ids.append(segment_id)
                    progressed = True
                elif action in {"stale_policy", "stale_incumbent"}:
                    raise RuntimeError(
                        f"perceptual candidate resume refused {action} for segment {segment_id}"
                    )
                else:
                    raise RuntimeError(
                        f"unsupported perceptual candidate resume action: {action}"
                    )

            for segment_id in completed_ids:
                repair_targets.pop(segment_id, None)

            if generation_jobs:
                verifier.unload()
                self.perceptual_qa.unload()
                label = f"Tạo candidate perceptual chapter {chapter['chapter_index']}"
                self._progress(label, 0, len(generation_jobs))
                # The clarity repair loop has prefetched its candidates since the pool was
                # introduced; this one, doing the same work for a perceptual review, was
                # left synthesizing them one at a time beside an idle pool.
                prefetched_candidates = self._prefetch_candidate_batch(generation_jobs)
                for index, (segment, candidate) in enumerate(generation_jobs, 1):
                    self._resource_gate(
                        f"candidate perceptual chapter {chapter['chapter_index']} "
                        f"segment {segment['seq']}",
                        keep_engine="tts",
                    )
                    self._process_segment_candidate(
                        segment,
                        candidate,
                        chapter,
                        prefetched=prefetched_candidates.pop(
                            str(segment["stable_id"]), None
                        ),
                    )
                    self._progress(label, index, len(generation_jobs))
                # Each worker holds a VieNeu copy and the scoring that follows needs the
                # VRAM, the same reason the clarity loop closes the pool here.
                self._prepare_asr_phase(verifier, "candidate verification")
                progressed = True
                continue

            if beam_jobs or greedy_jobs:
                self._prepare_asr_phase(verifier, "candidate decode")
                decode_jobs = [
                    *[(False, item, candidate) for item, candidate in beam_jobs],
                    *[(True, item, candidate) for item, candidate in greedy_jobs],
                ]
                label = f"Whisper candidate perceptual chapter {chapter['chapter_index']}"
                self._progress(label, 0, len(decode_jobs))
                for index, (confirmation, segment, candidate) in enumerate(decode_jobs, 1):
                    candidate_item = self._segment_candidate_item(segment, candidate)
                    self._resource_gate(
                        f"Whisper candidate perceptual chapter {chapter['chapter_index']} "
                        f"segment {segment['seq']}",
                        release_active=verifier.unload,
                    )
                    result = self._decode_audio_candidate(
                        candidate_item,
                        verifier,
                        confirmation=confirmation,
                        repair_round=int(candidate["repair_round"]),
                        delivery_mode=DELIVERY_CLARITY,
                    )
                    self.db.checkpoint_segment_candidate_decode(
                        int(candidate["id"]),
                        quality_check_id=int(result["selected_quality_check_id"]),
                        confirmation=confirmation,
                    )
                    self._progress(label, index, len(decode_jobs))
                progressed = True
                continue

            if perceptual_jobs:
                verifier.unload()
                label = f"UTMOSv2 candidate perceptual chapter {chapter['chapter_index']}"
                self._progress(label, 0, len(perceptual_jobs))
                for index, (segment, candidate) in enumerate(perceptual_jobs, 1):
                    self._verify_segment_candidate_perceptual(
                        segment,
                        candidate,
                        chapter,
                    )
                    self._progress(label, index, len(perceptual_jobs))
                progressed = True
                continue

            if promotion_jobs:
                for segment, candidate in promotion_jobs:
                    candidate_item = self._segment_candidate_item(segment, candidate)
                    signal_valid, _signal_metrics = self._inspect_existing_segment(
                        candidate_item
                    )
                    if not signal_valid:
                        self.db.mark_segment_candidate_invalid(
                            int(candidate["id"]),
                            expected_wav_sha256=str(candidate["wav_sha256"]),
                            reason=(
                                "perceptual candidate failed signal validation immediately "
                                "before promotion"
                            ),
                        )
                        progressed = True
                        continue
                    signal = self._segment_signal_provenance(candidate_item)
                    warning_code = "|".join(
                        self._signal_warning_codes(
                            signal,
                            split_recovery=bool(signal.get("split_parts")),
                        )
                    ) or None
                    promoted = self.db.promote_segment_candidate(
                        int(candidate["id"]),
                        validated_wav_sha256=str(candidate["wav_sha256"]),
                        repair_action="promote_perceptual_repair_candidate",
                        attempt=self._next_segment_quality_attempt(int(segment["id"])),
                        warning_code=warning_code,
                    )
                    if str(promoted["state"]) == SEGMENT_CANDIDATE_PROMOTED:
                        repair_targets.pop(int(segment["id"]), None)
                        self.db.event(
                            "info",
                            "PERCEPTUAL_CANDIDATE_PROMOTED",
                            f"Immutable perceptual candidate promoted for {segment['stable_id']}",
                            {
                                "candidate_id": int(candidate["id"]),
                                "repair_round": int(candidate["repair_round"]),
                                "wav_sha256": str(candidate["wav_sha256"]),
                            },
                        )
                    progressed = True
                continue

            if not progressed:
                raise RuntimeError("perceptual candidate state machine made no progress")
        else:
            raise RuntimeError(
                "perceptual candidate state machine exceeded its finite transition budget"
            )
        if repair_targets:
            raise RuntimeError("perceptual candidate state machine stopped with unfinished repairs")
        return unresolved

    def _chapter_audio_evidence_sha256(self, chapter_id: int) -> str:
        digest = hashlib.sha256()
        digest.update(f"policy={self.quality_policy_hash}\nchapter={chapter_id}\n".encode("utf-8"))
        for row in self.db.list_segments(chapter_id=chapter_id):
            digest.update(
                (
                    f"{row['stable_id']}\t{row['wav_sha256'] or ''}\t"
                    f"{int(row['break_ms'])}\n"
                ).encode("utf-8")
            )
        return digest.hexdigest()

    def _keep_the_locked_reading(self, item: Any) -> bool:
        """Giữ cách đọc ghim nếu được, và **không bao giờ** làm hỏng chương nếu không được.

        Đường này là một CẢI THIỆN đặt giữa vòng sửa ASR: nếu nó không làm được việc của nó thì
        vòng sửa phải đi tiếp y như trước khi có nó. Vậy mọi ngoại lệ ở đây là "thôi không giữ",
        không phải "chương hỏng" - `_segment_candidate_item` ném thật khi checksum văn bản đọc
        trôi (`pronunciation variant or spoken-text checksum drifted`, chuyện đã xảy ra ở
        alpha.47 khi một cách đọc được ghim giữa lượt chạy), và một ngoại lệ thoát ra từ đây sẽ
        giết chương đang phiên - đổi một cơ hội nhất quán tên riêng lấy cả một chương.

        Cùng hình dạng với `restore_shipped_state` của `scripts/keep_the_locked_reading.py`:
        khi một lượt cải thiện thất bại, trạng thái đúng là "y như trước", không phải "hỏng".
        """
        try:
            return self._keep_the_locked_reading_if_it_wins(item)
        except Exception as exc:  # noqa: BLE001 - xem docstring
            self.log(f"Segment {item['stable_id']}: không giữ được cách đọc ghim - {exc}")
            return False

    def _keep_the_locked_reading_if_it_wins(self, item: Any) -> bool:
        """Đề cử bản đọc-ghim đã trượt **chỉ** bài chính tả neo tên, thay vì đổi cách đọc.

        Đo 2026-09-11 trên sách 92 chương: 348/716 đoạn được sửa (48%) đọc tên theo chữ viết,
        và cả 348 bản đọc-ghim thua chỉ vì `ASR_LOCKED_NAME_ANCHOR_MISMATCH` - Jake 79 lần,
        Michael 35, Spirit 31. Người nghe nghe `Giếch` ở đoạn này và `Jake` ở đoạn kế, tuỳ
        Whisper trượt ở đâu. Neo tên là bài chính tả, không phải bằng chứng bản thu hỏng
        (docs/LOCKED_NAME_ANCHOR_IS_A_SPELLING_TEST.md); đổi cách đọc để đậu nó là đổi thứ
        người nghe nghe.

        Gọi ở vòng sửa ASR, **trước** khi cấp phát ứng viên vòng lẻ - vòng mà biến thể đọc theo
        chữ viết được yêu cầu. Năm điều kiện nằm ở `database`; đây chỉ đề nghị. Phán quyết máy
        ghi cho từng mã neo tên, với lý do, để báo cáo không im lặng về nó.
        """
        segment_id = int(item["id"])
        candidate = self.db.find_locked_reading_that_lost_only_the_spelling_test(
            segment_id,
            self.quality_policy_hash,
        )
        if candidate is None:
            return False
        segment = dict(self.db.get_segment(segment_id))
        candidate_item = self._segment_candidate_item(segment, candidate)
        signal_valid, _metrics = self._inspect_existing_segment(candidate_item)
        if not signal_valid:
            self.db.mark_segment_candidate_invalid(
                int(candidate["id"]),
                expected_wav_sha256=str(candidate["wav_sha256"]),
                reason="candidate failed signal validation immediately before keeping its reading",
            )
            return False
        signal = self._segment_signal_provenance(candidate_item)
        codes = list(
            self._signal_warning_codes(
                signal,
                split_recovery=bool(signal.get("split_parts")),
            )
        )
        anchor_codes = sorted(
            LOCKED_NAME_ANCHOR_CODES
            & set(str(c) for c in _asr_only_failure_codes(str(candidate["failure_reason"] or "")) or ())
        ) or ["ASR_LOCKED_NAME_ANCHOR_MISMATCH"]
        for code in anchor_codes:
            if code not in codes:
                codes.append(code)
        promoted = self.db.promote_segment_candidate(
            int(candidate["id"]),
            validated_wav_sha256=str(candidate["wav_sha256"]),
            repair_action=KEEP_LOCKED_READING_ACTION,
            attempt=self._next_segment_quality_attempt(segment_id),
            warning_code="|".join(codes) or None,
            keeping_the_locked_reading=True,
        )
        if str(promoted["state"]) != SEGMENT_CANDIDATE_PROMOTED:
            return False
        reason = (
            "neo tên là bài chính tả; giữ cách đọc ghim để nhất quán toàn sách. "
            f"bản thu vòng {candidate['repair_round']} chỉ trượt {', '.join(anchor_codes)}"
        )
        for code in anchor_codes:
            self.db.accept_segment_audio_as_machine(
                segment_stable_id=str(item["stable_id"]),
                wav_sha256=str(candidate["wav_sha256"]),
                warning_code=code,
                reason=reason,
            )
        self.log(
            f"Giữ cách đọc ghim cho {item['stable_id']}: đề cử bản thu vòng "
            f"{candidate['repair_round']} thay vì đổi sang đọc theo chữ viết "
            f"({', '.join(anchor_codes)} - đã ghi phán quyết máy)."
        )
        return True

    def _promote_a_finished_take_over_a_cut_off_one(
        self,
        item: Any,
        segment_id: int,
        chapter_title: str,
    ) -> bool:
        """Thay nếu được, và **không bao giờ** làm hỏng chương nếu không được.

        Đây là một CẢI THIỆN ở điểm cạn ứng viên: nếu nó không làm được việc của nó thì đường
        ống phải chốt lại đoạn này y như trước khi có nó. `_segment_candidate_item` ném thật khi
        checksum văn bản đọc trôi (alpha.47: ghim một cách đọc giữa lượt chạy), và một ngoại lệ
        thoát ra từ đây giết chương đang phiên - đổi một bản thu cứu được lấy cả một chương.

        Đường này chạy được lần đầu từ lô 6 (CAS trạng thái ứng viên vừa được sửa trong
        `patch_keep_the_locked_reading`), nên lớp bọc này không phải đề phòng lý thuyết: trước
        đó mọi lần gọi đều chết ở CAS và cuộn lại, sau đó thì không.
        """
        try:
            return self._promote_a_finished_take_if_it_wins(item, segment_id, chapter_title)
        except Exception as exc:  # noqa: BLE001 - xem docstring
            self.log(
                f"Segment {item['stable_id']}: không thay được bản thu bị cắt - {exc}"
            )
            return False

    def _promote_a_finished_take_if_it_wins(
        self,
        item: Any,
        segment_id: int,
        chapter_title: str,
    ) -> bool:
        """Thay một bản thu bị cắt giữa câu bằng một ứng viên đã nói xong. True nếu thay.

        Chỉ chạy ở điểm **cạn ứng viên**, tức khi mọi vòng thu lại đã tiêu và đường ống sắp chốt
        lại đoạn này là hỏng. Ba ca trong 50.196 đoạn đã lưu rơi vào đây, và cả ba cùng một
        hình: đương nhiệm dài đúng 1,92 giây (12 khung x 160 ms) với `generation_ceiling_hit`,
        văn bản dưới ngưỡng ASR phán xử được, và trong số ứng viên bị vứt có bản **tự kết thúc**.

        Bốn điều kiện nằm ở `database`, không ở đây, và hàm tìm không ném. Đường ống chỉ **đề
        nghị**; tầng dữ liệu mới là nơi phán, và nó phán lại một lần nữa lúc thăng hạng.

        Mã cảnh báo ghi ra là `ASR_UNVERIFIABLE_SHORT_TEXT` - đó là sự thật về bản thu mới: nó
        hoàn chỉnh, sóng âm sạch, và **không ai xác minh được**. Mã ấy nằm trong
        `HIGH_QUALITY_ALLOWED_SEGMENT_WARNINGS` nên nó không chặn chương, còn việc thay được ghi
        riêng vào `machine_take_substitutions` để báo cáo không im lặng về nó.
        """
        candidate = self.db.find_finished_take_over_a_cut_off_incumbent(
            segment_id,
            self.quality_policy_hash,
        )
        if candidate is None:
            return False
        segment = dict(self.db.get_segment(segment_id))
        candidate_item = self._segment_candidate_item(segment, candidate)
        signal_valid, _metrics = self._inspect_existing_segment(candidate_item)
        if not signal_valid:
            self.db.mark_segment_candidate_invalid(
                int(candidate["id"]),
                expected_wav_sha256=str(candidate["wav_sha256"]),
                reason="candidate failed signal validation immediately before substitution",
            )
            return False
        signal = self._segment_signal_provenance(candidate_item)
        codes = list(
            self._signal_warning_codes(
                signal,
                split_recovery=bool(signal.get("split_parts")),
            )
        )
        if ASR_UNVERIFIABLE_SHORT_TEXT not in codes:
            codes.append(ASR_UNVERIFIABLE_SHORT_TEXT)
        promoted = self.db.promote_segment_candidate(
            int(candidate["id"]),
            validated_wav_sha256=str(candidate["wav_sha256"]),
            repair_action="promote_finished_take_over_cut_off_incumbent",
            attempt=self._next_segment_quality_attempt(segment_id),
            warning_code="|".join(codes) or None,
            over_a_cut_off_incumbent=True,
        )
        if str(promoted["state"]) != SEGMENT_CANDIDATE_PROMOTED:
            return False
        self.log(
            f"Thay bản thu bị cắt của {item['stable_id']} bằng ứng viên vòng "
            f"{candidate['repair_round']} ({candidate['wav_duration']}s tự kết thúc); "
            "ASR không phán xử được văn bản này nên nó không xếp hạng được hai bản."
        )
        self.db.event(
            "warning",
            "SEGMENT_TAKE_SUBSTITUTED",
            f"Cut-off take replaced by a finished candidate for {item['stable_id']}",
            {
                "chapter": chapter_title,
                "segment_id": segment_id,
                "candidate_id": int(candidate["id"]),
                "repair_round": int(candidate["repair_round"]),
                "incumbent_duration": segment["wav_duration"],
                "candidate_duration": candidate["wav_duration"],
            },
        )
        return True

    def _segment_has_non_asr_failure_evidence(self, item: Any) -> bool:
        """Whether anything other than ASR already says this take is wrong.

        Short text excuses only the transcriber. If the generator itself reported that it
        ran out of frames or ended while still speaking, the audio may simply be cut off -
        which is visible without transcribing a word, so a short reference is no defence.
        """
        try:
            raw = item["signal_json"]
        except (KeyError, IndexError, TypeError):
            raw = None
        try:
            signal = json.loads(str(raw or "{}"))
        except (TypeError, json.JSONDecodeError):
            return True  # unreadable evidence is not an excuse
        if not isinstance(signal, dict):
            return True
        return bool(
            float(signal.get(GENERATION_CEILING_METRIC, 0.0) or 0.0)
            or float(signal.get(GENERATION_ENDPOINT_ACTIVE_METRIC, 0.0) or 0.0)
        )

    def _high_quality_blocking_segment_warnings(
        self,
        rows: list[Any],
    ) -> list[dict[str, Any]]:
        if self.settings.get("quality_profile") != "high_quality":
            return []
        blocking: list[dict[str, Any]] = []
        # A listener who has heard the take can accept it. Without this the gate is a wall:
        # the perceptual verifier asks for review, the repair loop re-cuts and sometimes
        # cannot do better, and then nothing on any side can clear the warning, so the
        # chapter never publishes. The acceptance is tied to the audio that was heard, so a
        # later re-cut is judged on its own.
        # `ruled_`, không phải `accepted_`: cổng hỏi "đã có ai phán xử bản thu này chưa",
        # và câu trả lời gồm cả người nghe lẫn máy. Phân biệt nguồn là việc của báo cáo.
        accepted = self.db.ruled_segment_warnings()
        for row in rows:
            warning_codes = {
                value
                for value in str(row["warning_code"] or "").split("|")
                if value
            }
            heard = accepted.get(
                (str(row["stable_id"]), str(row["wav_sha256"] or "")), frozenset()
            )
            blocked_codes = sorted(
                warning_codes - HIGH_QUALITY_ALLOWED_SEGMENT_WARNINGS - set(heard)
            )
            if blocked_codes:
                blocking.append(
                    {
                        "segment_id": int(row["id"]),
                        "stable_id": str(row["stable_id"]),
                        "warning_codes": blocked_codes,
                    }
                )
        return blocking

    def _grant_machine_acceptances(self, chapter: Any) -> list[dict[str, Any]]:
        """Cho những đoạn mà **chỉ ASR** phàn nàn đi tiếp, vì không còn ai để hỏi.

        Chủ sách ra lệnh 2026-09-07: *"tôi không muốn phải tự nghe, project phải hoạt động
        toàn bộ cho ra sản phẩm"*. Trước lệnh ấy, một đoạn mà ASR không đọc nổi sẽ chặn
        chương của nó **vĩnh viễn**: vòng sửa đã cạn, cảnh báo không ai gỡ được, và cái duy
        nhất còn mở là `accept` - đòi một người ngồi nghe. Đó là bức tường, không phải cái
        cổng.

        Ba ràng buộc, và chúng là phần đáng giá hơn cả cơ chế:

        1. **Chỉ khi ASR là nhân chứng duy nhất.** Xem
           `MACHINE_ACCEPTABLE_SEGMENT_WARNINGS`. Thêm một lớp nữa ở đây: nếu bộ sinh tự
           khai chạm trần khung thì từ chối, kể cả khi mã cảnh báo không nói ra điều đó -
           `generation_ceiling_hit` là lời khai về BẢN THU, độc lập với ASR.

           Đã thử một tiêu chí thứ ba và **bỏ** vì đo thấy sai: nhịp đọc. Ý tưởng là
           `"Tiếp theo."` dài 1,92 giây tức 4,7 ký tự/giây, quá chậm, nên chắc chạy loạn.
           Nhưng đo trên 205 đoạn ngắn `verified` của alpha.60 thì `"Tiếp theo!"` sạch nằm ở
           4,76 ký tự/giây, p5 của cả nhóm là 4,76, và thấp nhất là 1,56 (`"À!"`, 0,64s).
           Hai phân bố chồng lên nhau hoàn toàn. Một ngưỡng ở đấy chỉ là con số tôi bịa.

        2. **Chỉ sau khi hết ngân sách sửa.** Bảo đảm bằng vị trí gọi: hàm này chạy sau
           `_verify_chapter_audio` và sau `_repair_chapter_perceptual_candidates`, tức là
           sau khi mọi đường thu lại đã đi hết. Cấp phép sớm hơn là bỏ qua những vòng còn
           cứu được - đo được là vòng 2 trở đi cứu 106/641 đoạn (16,5%).

        3. **Không im lặng.** Mỗi lần cấp ghi một dòng log, một `db.event`, và một hàng có
           lý do lẫn mốc thời gian trong `machine_audio_acceptances`. Bản thu **giữ nguyên**
           trạng thái `failed` và mã cảnh báo - máy không đổi ý điều gì, y như khi một người
           nghe đè lên nó.
        """
        if not self.settings.get("asr", {}).get("ship_without_a_listener", True):
            return []
        if self.settings.get("quality_profile") != "high_quality":
            return []
        chapter_id = int(chapter["id"])
        granted: list[dict[str, Any]] = []
        already = self.db.ruled_segment_warnings()
        for row in self.db.list_segments(chapter_id=chapter_id):
            checksum = str(row["wav_sha256"] or "").strip()
            if not checksum:
                # Không có bản thu thì không có gì để ship. Cho qua ở đây là xuất bản một
                # chương thiếu hẳn một câu, và mất chữ thì không phép kiểm nào bắt lại được.
                continue
            codes = {
                value for value in str(row["warning_code"] or "").split("|") if value
            }
            outstanding = codes - already.get((str(row["stable_id"]), checksum), set())
            if not outstanding:
                continue
            if str(row["status"]) not in {
                SegmentStatus.FAILED.value,
                SegmentStatus.WARNING.value,
            }:
                continue
            # Chỉ cấp cho đoạn **thật sự đang chặn**. Bỏ qua câu này thì cơ chế chạy đúng
            # nhưng báo cáo hoá thành kêu sói giả: chạy thử trên alpha.60 nó cấp 13 lượt,
            # trong đó 7 là đoạn `warning` mang mã nằm sẵn trong
            # HIGH_QUALITY_ALLOWED_SEGMENT_WARNINGS - tức là những đoạn vẫn xuất bản bình
            # thường từ trước. Chương 007 và 009 đang qua được mọi cổng sẽ bỗng mang nhãn
            # "3 đoạn chưa ai nghe", và một con số kêu ở chỗ không có gì sai thì lần sau
            # chẳng ai đọc nó nữa. Còn 6 lượt sau khi thêm câu này, đúng 6 đoạn chặn thật.
            blocks_its_chapter = (
                str(row["status"]) == SegmentStatus.FAILED.value
                or bool(outstanding - HIGH_QUALITY_ALLOWED_SEGMENT_WARNINGS)
            )
            if not blocks_its_chapter:
                continue
            if not outstanding <= MACHINE_ACCEPTABLE_SEGMENT_WARNINGS:
                continue
            if self._segment_generation_hit_ceiling(row):
                self.log(
                    f"Segment {row['stable_id']}: không tự cho qua - bộ sinh khai chạm "
                    "trần khung, tức có nhân chứng ngoài ASR nói bản thu hỏng."
                )
                continue
            reason = (
                "ASR là nhân chứng duy nhất; vòng sửa đã cạn; bộ sinh không báo lỗi nào. "
                f"nghe ra: {str(row['asr_text'] or '')[:160]!r}"
            )
            for code in sorted(outstanding):
                self.db.accept_segment_audio_as_machine(
                    segment_stable_id=str(row["stable_id"]),
                    wav_sha256=checksum,
                    warning_code=code,
                    reason=reason,
                )
            granted.append(
                {
                    "stable_id": str(row["stable_id"]),
                    "wav_sha256": checksum,
                    "warning_codes": sorted(outstanding),
                    "text": str(row["text"] or "")[:200],
                    "asr_text": str(row["asr_text"] or "")[:200],
                }
            )
            self.log(
                f"Máy tự cho qua {row['stable_id']} ({','.join(sorted(outstanding))}): "
                "chưa ai nghe bản thu này."
            )
            self.db.event(
                "warning",
                "MACHINE_ACCEPTED_WITHOUT_LISTENER",
                f"{row['stable_id']} {','.join(sorted(outstanding))}",
                {
                    "chapter_id": chapter_id,
                    "chapter_index": int(chapter["chapter_index"]),
                    "wav_sha256": checksum,
                    "text": str(row["text"] or "")[:200],
                    "asr_text": str(row["asr_text"] or "")[:200],
                },
            )
        return granted

    def _record_chapter_quality_failure(self, chapter: Any, error: AudioQualityError) -> None:
        chapter_id = int(chapter["id"])
        structured = error if isinstance(error, ChapterQualityError) else None
        candidate_checksum = structured.artifact_sha256 if structured is not None else None
        metrics = dict(structured.metrics) if structured is not None else {}
        metrics.setdefault("error", str(error))
        metrics["review_required"] = bool(structured and structured.review_required)
        metrics["evidence_kind"] = "encoded_candidate" if candidate_checksum else "chapter_wav_set"
        artifact_sha256 = candidate_checksum or self._chapter_audio_evidence_sha256(chapter_id)
        failure_codes = (
            structured.failure_codes
            if structured is not None and structured.failure_codes
            else (CHAPTER_AUDIO_PIPELINE_FAILURE_CODE,)
        )
        attempt = self._next_chapter_quality_attempt(chapter_id)
        self.db.record_quality_check(
            scope=QUALITY_SCOPE_CHAPTER,
            stage=CHAPTER_QUALITY_STAGE,
            chapter_id=chapter_id,
            artifact_sha256=artifact_sha256,
            policy_hash=self.quality_policy_hash,
            policy_version=QUALITY_POLICY_VERSION,
            verdict=QUALITY_VERDICT_FAIL,
            metrics=metrics,
            failure_codes=failure_codes,
            repair_action=CHAPTER_QUALITY_REPAIR_ACTION,
            attempt=attempt,
        )
        error_text = str(error)[-8000:]
        self.db.update_chapter_status(chapter_id, ChapterStatus.FAILED.value, error_text)
        event_code = (
            "CHAPTER_QA_REVIEW_REQUIRED"
            if structured is not None and structured.review_required
            else "CHAPTER_QA_FAILED"
        )
        self.db.event(
            "error",
            event_code,
            f"Chapter {chapter['title']} was not published: {error_text}",
            {
                "chapter_id": chapter_id,
                "chapter_index": int(chapter["chapter_index"]),
                "artifact_sha256": artifact_sha256,
                "failure_codes": list(failure_codes),
                "attempt": attempt,
                "metrics": metrics,
            },
        )
        self.emit(
            "chapter_failed",
            {
                "chapter_id": chapter_id,
                "title": str(chapter["title"]),
                "error": error_text,
                "review_required": bool(structured and structured.review_required),
            },
        )
        self.log(
            f"Không xuất chapter {chapter['title']} do QA audio: {error_text}. "
            "Pipeline sẽ tiếp tục chapter kế tiếp."
        )

    def _finalize_book(self) -> None:
        completed = [row for row in self.db.list_chapters() if row["status"] == ChapterStatus.COMPLETED.value]
        all_chapters = self.db.list_chapters()
        if completed and len(completed) == len(all_chapters):
            self._check_finished_book_levels(completed)
            chapter_files = [self._book_file(row["output_mp3"]) for row in completed]
            if self.settings["audio"].get("create_m3u8", True):
                write_playlist_atomic(chapter_files, self.paths.output / "playlist.m3u8")
            self.db.update_book(status=BookStatus.COMPLETED.value, stage="completed", error=None)
            self._state("completed", "Đã hoàn tất toàn bộ audiobook.")
            self.notifier.notify(
                "ABook đã hoàn tất",
                f"Book: {self.db.book()['title']}",
                project_path=self.paths.root,
            )
        else:
            failed = len([row for row in all_chapters if row["status"] == ChapterStatus.FAILED.value])
            review = [row for row in all_chapters if str(row["status"]) == "warning"
                      and str(row["last_error"] or "").startswith("Cần nghe lại:")]
            missing = len(all_chapters) - len(completed) - len(review)
            error_text = f"Đã xử lý xong: {len(review)} chương cần nghe lại; {missing} chương thiếu audio."
            if not missing and self.settings["audio"].get("create_m3u8", True):
                write_playlist_atomic([self._book_file(row["output_mp3"]) for row in all_chapters], self.paths.output / "playlist.m3u8")
            self.db.update_book(
                status=BookStatus.ERROR.value,
                stage="completed_with_errors",
                error=error_text,
            )
            self.db.event(
                "error",
                "BOOK_COMPLETED_WITH_ERRORS",
                error_text,
                {"failed_chapters": failed},
            )
            self._state("error", error_text)
            if self.settings["safety"].get("notify_on_critical_stop", True):
                self.notifier.critical_stop(
                    str(self.db.book()["title"]),
                    error_text,
                    self.paths.root,
                    "kết thúc pipeline",
                )

    def _check_finished_book_levels(self, chapters: list[Any]) -> None:
        """Đo MP3 cuối một lần, chỉ cảnh báo; không sửa audio hay gọi model."""
        from .book_levels import METER, measure_finished_book
        from .webui.store import chapter_script
        from .voice_balance import voice_key_for_profile
        import time

        path = self.paths.reports / 'levelQa.json'
        try:
            profiles = {int(p['id']): voice_key_for_profile(p) for p in self.db.list_voice_profiles()}
            rows = {int(r['id']): r for r in self.db.list_segments()}
            inputs = []
            for chapter in chapters:
                script = chapter_script(self.paths.root, int(chapter['id']))
                if not script or not script.get('timed'):
                    raise ValueError('Không có mốc câu của MP3 cuối')
                segments = []
                for segment in script['segments']:
                    row = rows[int(segment['id'])]
                    segments.append({'voice': profiles.get(int(row['voice_profile_id'] or 0)),
                        'stable_id': row['stable_id'], 'start': segment['start'], 'end': segment['end']})
                inputs.append({'id': int(chapter['id']), 'file': self._book_file(chapter['output_mp3']), 'segments': segments})
            identity = {str(ch['id']): sha256_file(ch['file']) for ch in inputs}
            sampling = hashlib.sha256(json.dumps([ch['segments'] for ch in inputs],
                sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            saved = {}
            try:
                saved = json.loads(path.read_text(encoding='utf8'))
            except (OSError, ValueError):
                pass
            if (saved.get('algorithm') == 'finished_book_detector_v1' and saved.get('meter') == METER
                    and saved.get('audio_sha256') == identity and saved.get('sampling_sha256') == sampling):
                result = saved
            else:
                started = time.perf_counter()
                result = measure_finished_book(inputs)
                result.update(algorithm='finished_book_detector_v1', audio_sha256=identity,
                              sampling_sha256=sampling, detector_seconds=time.perf_counter()-started)
        except Exception as exc:  # noqa: BLE001 - phép đo không chặn sách đã hoàn tất
            result = {'verdict': 'warning', 'flags': ['BOOK_LEVEL_MEASUREMENT_FAILED'], 'error': str(exc)}
        self._book_levels = result
        try:
            export_json_atomic(path, result)
            self.db.register_artifact(artifact_key='level_qa', kind='book_qa', path=path,
                sha256=sha256_file(path), verified=True, metadata={'verdict': result['verdict']})
            self.db.event('info' if result['verdict'] == 'pass' else 'warning', 'BOOK_LEVEL_QA',
                'Kiểm mức nghe trên MP3 cuối; chỉ cảnh báo', result)
        except Exception as exc:  # noqa: BLE001 - báo cáo lỗi cũng không chặn sách
            self.log(f'Không lưu được kiểm mức nghe của sách: {exc}')

    def _inspect_existing_segment(self, row: Any) -> tuple[bool, dict[str, float]]:
        wav_text = str(row["wav_path"] or "")
        if not wav_text:
            return False, {}
        wav = self._book_file(wav_text)
        if not wav.exists():
            return False, {}
        wav_sha256 = str(row["wav_sha256"] or "").strip()
        if not wav_sha256 or sha256_file(wav) != wav_sha256:
            return False, {}
        expected_text, _anchors = self._spoken_text_and_anchors(dict(row))
        if self._signal_cache is None:
            self._signal_cache = SignalMetricsCache(self.db)
        measurements = self._signal_cache.measurements_for(wav_sha256)
        valid, metrics, _ = inspect_wav(
            wav,
            expected_text,
            self.settings,
            segment=row,
            # Kept after every attempt for an edge pop: the same policy would replay the
            # same attempts and keep the same take, so only the edge gate is waived.
            check_edges=not is_edge_kept_take(
                self._segment_signal_provenance(dict(row)), self.quality_policy_hash, wav_sha256,
            ),
            signal_measurements=measurements,
        )
        self._signal_cache.remember(wav_sha256, measurements)
        return valid, metrics if valid else {}

    def _existing_segment_is_safe(self, row: Any) -> bool:
        if str(row["status"]) not in {SegmentStatus.VERIFIED.value, SegmentStatus.WARNING.value}:
            return False
        valid, _ = self._inspect_existing_segment(row)
        if not valid:
            return False
        return self._segment_has_current_content_qa(row)

    def _recheckpoint_segment_for_current_audio_qa(
        self,
        row: Any,
        metrics: dict[str, float],
    ) -> None:
        checkpoint_metrics: dict[str, Any] = dict(metrics)
        existing_signal = self._segment_signal_provenance(dict(row))
        for field in TTS_SIGNAL_PROVENANCE_FIELDS:
            if field in existing_signal:
                checkpoint_metrics[field] = existing_signal[field]
        generation_seed = (
            int(row["generation_seed"])
            if row["generation_seed"] is not None
            else self.tts.generation_seed(row, "qa_recheck")
        )
        self.db.mark_generating(int(row["id"]), generation_seed)
        self.db.mark_signal_passed(
            int(row["id"]),
            wav_path=self._book_file(row["wav_path"]),
            wav_sha256=str(row["wav_sha256"]),
            duration=float(checkpoint_metrics["duration"]),
            signal=checkpoint_metrics,
            generation_seed=generation_seed,
            warning_codes=self._signal_warning_codes(
                checkpoint_metrics,
                split_recovery=bool(checkpoint_metrics.get("split_parts")),
            ),
        )

    def _process_chapter(self, chapter: Any, verifier: WhisperVerifier) -> None:
        chapter_id = int(chapter["id"])
        self._validate_chapter_source(chapter)
        output = self._book_file(chapter["output_mp3"])
        if chapter["status"] == ChapterStatus.COMPLETED.value:
            completed_rows = self.db.list_segments(chapter_id=chapter_id)
            segment_quality_verified = self._chapter_has_current_segment_audio_qa(chapter_id)
            if segment_quality_verified and completed_rows and all(self._has_real_audio(row) for row in completed_rows):
                manifest = self._chapter_assembly_manifest(chapter, self._chapter_delivery_wavs(chapter, completed_rows))
                cached = self._cached_chapter_assembly(chapter, manifest)
                if cached is not None:
                    self._register_chapter_assembly(chapter, cached, completed_rows, assembly_manifest=manifest)
                    self.log(f"Bỏ qua chapter đã hoàn tất: {chapter['title']}")
                    return
            # An output without a bound manifest still takes the decode check below.
            valid, reason = verify_mp3(output)
            if not valid:
                self.log(f"MP3 cần ghép lại: {reason}")
            self.log(
                f"Chapter {chapter['title']} có MP3 legacy hoặc policy QA cũ; "
                "không bỏ qua chỉ dựa trên khả năng giải mã."
            )

        self.db.update_chapter_status(chapter_id, ChapterStatus.SYNTHESIZING.value)
        self.log(f"Tạo audio chapter {chapter['chapter_index']}: {chapter['title']}")
        rows = self.db.list_segments(chapter_id=chapter_id)
        for row in rows:
            if str(row["status"]) in {
                SegmentStatus.SIGNAL_PASSED.value,
                SegmentStatus.ASR_PASSED.value,
            } and not row["wav_path"]:
                self.db.reset_segment_pending(int(row["id"]), "Recovered unfinished stage before chapter processing")

        # Stage 1: synthesize sequentially with a stable seed so each checkpoint is reproducible.
        current_rows = self.db.list_segments(chapter_id=chapter_id)
        tts_label = f"Tạo audio chapter {chapter['chapter_index']}: {chapter['title']}"
        self._progress(tts_label, 0, len(current_rows))
        prefetched_takes: dict[str, dict[str, Any]] = {}
        for index, row in enumerate(current_rows, 1):
            self._progress(tts_label, index - 1, len(current_rows))
            status = str(row["status"])
            owed = self._owed_take_session(row) if row["voice_profile_id"] is not None else None
            if (status == SegmentStatus.FAILED.value and owed is None
                    and self.db.segment_retry_is_exhausted(int(row["id"]))
                    and self._has_real_audio(row)):
                # A spent deterministic schedule remains a failed take, including after
                # reopen. Do not re-checkpoint it into another decode of the same audio.
                continue
            if (status == SegmentStatus.FAILED.value
                    and self._segment_signal_provenance(dict(row)).get("quality_pending")
                    and self._has_real_audio(row)
                    and owed is None):
                continue
            signal_valid, signal_metrics = self._inspect_existing_segment(row)
            signal_valid = signal_valid and owed is None
            if signal_valid and self._segment_has_current_asr_failure(row):
                if status != SegmentStatus.FAILED.value:
                    self.db.mark_failed(
                        int(row["id"]),
                        "Current-policy ASR content gate already failed before worker interruption",
                        warning_code="ASR_CONTENT_GATE_FAILED",
                    )
                continue
            if (
                status in {SegmentStatus.VERIFIED.value, SegmentStatus.WARNING.value}
                and signal_valid
                and self._segment_has_current_content_qa(row)
            ):
                continue
            if signal_valid and status in {
                SegmentStatus.SIGNAL_PASSED.value,
                SegmentStatus.ASR_PASSED.value,
                SegmentStatus.VERIFIED.value,
                SegmentStatus.WARNING.value,
                SegmentStatus.FAILED.value,
            }:
                if status != SegmentStatus.SIGNAL_PASSED.value:
                    self._recheckpoint_segment_for_current_audio_qa(row, signal_metrics)
                continue
            if not has_spoken_content(str(row["text"])):
                self.db.mark_failed(
                    int(row["id"]),
                    "Legacy punctuation-only segment must be rebuilt by the corrected text parser",
                    warning_code="NON_SPEAKABLE_SEGMENT",
                )
                continue
            if row["voice_profile_id"] is None:
                self.db.mark_failed(int(row["id"]), "No locked voice profile")
                continue
            if owed is not None:
                # An interrupted call replays as the call it was, whatever the row now says.
                interrupted_clarity = owed["call"]["delivery_mode"] == DELIVERY_CLARITY
            else:
                interrupted_clarity = self._is_interrupted_clarity_repair(row, status)
            if interrupted_clarity:
                if owed is not None:
                    next_round = int(owed["call"]["asr_repair_round"])
                else:
                    stored_round = int(row["generation_repair_round"])
                    next_round = stored_round + 1 if status == SegmentStatus.FAILED.value else stored_round
                repair_rounds = int(self.settings["asr"].get("repair_rounds", 2))
                if next_round >= repair_rounds:
                    self.db.mark_failed(
                        int(row["id"]),
                        "ASR clarity repair budget was exhausted across worker restarts",
                        warning_code="ASR_CLARITY_REPAIR_BUDGET_EXHAUSTED",
                    )
                    continue
                self._resource_gate(
                    f"resume ASR clarity chapter {chapter['chapter_index']} segment {row['seq']}",
                    keep_engine="vieneu",
                )
                repair_item = self._checkpoint_short_ceiling_repair(row)
                self._process_single_segment(
                    repair_item,
                    chapter,
                    seed_salt_prefix=f"asr_clarity_repair_{next_round}",
                    repair_short_utterance=True,
                    delivery_mode=DELIVERY_CLARITY,
                    asr_repair_round=next_round,
                )
                continue
            self._resource_gate(
                f"chapter {chapter['chapter_index']} segment {row['seq']}",
                keep_engine="vieneu",
            )
            stable_id = str(row["stable_id"])
            if stable_id not in prefetched_takes:
                # Refill only when the current segment is not already covered, so the
                # resource gate above still runs between batches and a stop request waits
                # for one batch rather than for the rest of the chapter.
                prefetched_takes = self._prefetch_segment_batch(
                    self._next_plain_tts_rows(current_rows, index - 1),
                    seed_salt_prefix="primary",
                    repair_short_utterance=False,
                    delivery_mode=DELIVERY_PRIMARY,
                )
            self._process_single_segment(
                row,
                chapter,
                prefetched=prefetched_takes.pop(stable_id, None),
            )
        self._progress(tts_label, len(current_rows), len(current_rows))

        # Stage 2: release TTS VRAM before loading Whisper, then verify the whole chapter.
        # The pool holds a VieNeu copy per worker, so it must go too - otherwise Whisper
        # would be loading alongside three models this stage has finished with.
        self._prepare_asr_phase(verifier, "chapter verification")
        self.db.update_chapter_status(chapter_id, ChapterStatus.VERIFYING.value)
        self._verify_chapter_audio(
            chapter,
            verifier,
            on_model_resident=lambda: self._start_perceptual_prefetch(chapter),
        )
        verifier.unload()
        perceptual_reviews = self._verify_chapter_perceptual_audio(chapter)
        perceptual_reviews = self._repair_chapter_perceptual_candidates(
            chapter,
            verifier,
            perceptual_reviews,
        )

        self._publish_verified_chapter(chapter)

    def _publish_verified_chapter(self, chapter: Any) -> None:
        """Đuôi của `_process_chapter`, sau mọi đường thu lại: cấp phép máy, ba cổng chặn, ghép
        MP3, ghi sổ chất lượng chương, đăng ký artifact, đánh dấu hoàn thành.

        Tách ra thành một hàm vì có hai người gọi. Đường ống gọi nó ở cuối `_process_chapter`.
        `scripts/keep_the_locked_reading.py` gọi nó để ghép lại một chương ĐÃ LÊN SÁCH sau khi
        đề cử lại bản đọc-ghim cho các đoạn của chương ấy - không thu lại đoạn nào, không
        nạp model nào. Chạy lại cả `_process_chapter` cho việc ấy là không được: một chương
        đã hoàn thành vẫn có thể mang đoạn `failed` được máy cấp phép (084: `Selene Valkryn.`
        thua neo tên qua năm vòng), và bước tổng hợp coi đoạn ấy là chưa có bằng chứng hiện
        hành, đặt lại thành `signal_passed` rồi gọi Whisper - đo 18:25 2026-09-11. Cùng một
        thân hàm, không chép: cổng nào thêm sau này thì cả hai người gọi cùng đi qua.
        """
        self._finish_chapter_assembly()
        chapter_id = int(chapter["id"])
        output = self._book_file(chapter["output_mp3"])
        # Sau mọi đường thu lại, trước mọi cổng chặn: đây là chỗ duy nhất "hết ngân sách
        # sửa" là đúng theo cấu trúc chứ không phải theo một biến đếm ai đó phải nhớ tăng.
        self._grant_machine_acceptances(chapter)

        rows = self.db.list_segments(chapter_id=chapter_id)
        missing_audio = [str(row["stable_id"]) for row in rows if not self._has_real_audio(row)]
        if missing_audio or not rows:
            self.db.update_chapter_status(
                chapter_id, ChapterStatus.FAILED.value,
                "Thiếu audio dòng: " + ", ".join(missing_audio or ["chương rỗng"]),
            )
            return
        self._validate_chapter_source(chapter)

        wavs = self._chapter_delivery_wavs(chapter, rows)
        manifest = self._chapter_assembly_manifest(chapter, wavs)
        assembly = self._cached_chapter_assembly(chapter, manifest)
        if assembly is not None:
            self.log(f"Dùng lại bản ghép đã kiểm checksum: {output.name}")
            self._register_chapter_assembly(chapter, assembly, rows, assembly_manifest=manifest)
            return
        self._resource_gate(
            f"FFmpeg chapter {chapter['chapter_index']}",
            require_cpu_io=True,
        )
        assembly_label = f"Ghép và kiểm tra MP3 chapter {chapter['chapter_index']}"
        self._progress(assembly_label)
        if self._queue_chapter_assembly(chapter, rows, wavs, manifest):
            return
        assembly = assemble_chapter_atomic_with_metrics(
            wavs,
            output,
            self.settings,
            title=str(chapter["title"]),
            book_title=str(self.db.book()["title"]),
            track=int(chapter["chapter_index"]),
            work_dir=self.paths.work / "silence" / f"chapter_{chapter_id:05d}",
            retain_for_review=True,
        )
        # Never attach a cache key to an output if an input changed during assembly.
        after = self._chapter_assembly_manifest(chapter, wavs)
        self._register_chapter_assembly(
            chapter, assembly, rows, assembly_manifest=manifest if after == manifest else None,
        )

    def _queue_chapter_assembly(self, chapter, rows, wavs, manifest) -> bool:
        if (getattr(self, "_assembly_executor", None) is None
                or not getattr(self, "_assembly_has_next", False)
                or getattr(self, "_assembly_disabled", False)
                or getattr(self, "_tts_pool_failed", False)
                or not self.settings.get("tts", {}).get("overlap_chapter_assembly", True)):
            return False
        terminal = {SegmentStatus.VERIFIED.value, SegmentStatus.WARNING.value, SegmentStatus.FAILED.value}
        if any(row["status"] not in terminal or self._owed_take_session(row) is not None for row in rows):
            return False
        for row in rows:
            if any(candidate["state"] in {"generating", "signal_passed", "beam_recorded", "dual_passed"}
                   for candidate in self.db.list_segment_candidates(segment_id=int(row["id"]))):
                return False
        snapshot = self.resources.snapshot(force=True)
        decision = self.resources.decide(snapshot)
        floor = float(self.settings["resources"]["min_free_ram_gb"])
        # Audio QA materializes PCM and limiter work arrays. Reserve 24 float32
        # buffers plus 512 MiB for Python/FFmpeg; a planning bound, not a benchmark.
        frames = sum(sf.info(path).frames + max(0, pause) * int(self.settings["tts"]["sample_rate"]) / 1000
                     for path, pause in wavs)
        reserve = 0.5 + frames * 4 * 24 / 1024**3
        ceiling = int(self.settings["tts"].get("parallel_workers", 0))
        if getattr(self, "_tts_pool", None) is None:
            if int(self.settings["tts"].get("segment_batch_size", 1)) > 1 or ceiling < 2:
                reserve += float(self.settings["tts"].get("segment_batch_base_ram_gb", 3.0))
            else:
                reserve += ceiling * TTS_WORKER_RAM_GB
        if (not decision.allow_cpu_heavy_work or not decision.allow_new_gpu_batch
                or decision.critical or not math.isfinite(snapshot.free_ram_gb)
                or snapshot.free_ram_gb < floor + reserve):
            self.log(f"CHAPTER_OVERLAP disabled reason=RAM_or_governor free_gb={snapshot.free_ram_gb} reserve_gb={reserve:.3f}")
            return False
        from .runtime_overlap import assemble_snapshot

        chapter = dict(chapter)
        future = self._assembly_executor.submit(
            assemble_snapshot, list(wavs), self._book_file(chapter["output_mp3"]), copy.deepcopy(self.settings),
            str(chapter["title"]), str(self.db.book()["title"]), int(chapter["chapter_index"]),
            self.paths.work / "silence" / f"chapter_{int(chapter['id']):05d}",
        )
        self._assembly_pending = dict(future=future, chapter=chapter, rows=[dict(row) for row in rows],
                                      wavs=list(wavs), manifest=manifest,
                                      overrides=copy.deepcopy(getattr(self, "_applied_listener_overrides", {})))
        self.log(f"CHAPTER_OVERLAP started chapter={chapter['chapter_index']} reserve_gb={reserve:.3f}")
        return True

    def _poll_chapter_assembly(self, snapshot, decision) -> None:
        pending = getattr(self, "_assembly_pending", None)
        if pending is None:
            return
        floor = float(self.settings["resources"]["min_free_ram_gb"])
        if (pending["future"].done() or snapshot.free_ram_gb <= floor
                or not decision.allow_cpu_heavy_work or getattr(self, "_tts_pool_failed", False)):
            if not pending["future"].done():
                self._assembly_disabled = True
                self.log("CHAPTER_OVERLAP draining reason=RAM_or_governor_or_pool_failure")
            self._finish_chapter_assembly()

    def _finish_chapter_assembly(self) -> None:
        pending = getattr(self, "_assembly_pending", None)
        if pending is None:
            return
        while not pending["future"].done():
            self._wait_pause_or_stop()
            time.sleep(0.1)
        self._wait_pause_or_stop()
        self._assembly_pending = None
        chapter = pending["chapter"]
        try:
            assembly, seconds = pending["future"].result()
            rows = self.db.list_segments(chapter_id=int(chapter["id"]))
            after = self._chapter_assembly_manifest(chapter, pending["wavs"])
            if after != pending["manifest"] or [dict(row) for row in rows] != pending["rows"]:
                raise AudioQualityError("chapter inputs changed during overlapping assembly")
            if sha256_file(self._book_file(chapter["output_mp3"])) != assembly.checksum:
                raise AudioQualityError("chapter output changed before assembly claim")
            self._register_chapter_assembly(chapter, assembly, rows, assembly_manifest=after)
            self.log(f"CHAPTER_OVERLAP completed chapter={chapter['chapter_index']} seconds={seconds:.6f}")
        except AudioQualityError as exc:
            self._record_chapter_quality_failure(chapter, exc)

    def _chapter_assembly_manifest(self, chapter: Any, wavs: list[tuple[Path, int]]) -> dict[str, Any]:
        manifest = chapter_assembly_manifest(
            wavs, self.settings, title=str(chapter["title"]),
            book_title=str(self.db.book()["title"]), track=int(chapter["chapter_index"]),
        )
        manifest["policy_hash"] = self.quality_policy_hash
        return manifest

    def _cached_chapter_assembly(self, chapter: Any, manifest: dict[str, Any]) -> ChapterAssemblyResult | None:
        artifact = self.db.artifact_by_key(f"chapter_mp3:{chapter['chapter_index']}")
        if artifact is None or not bool(artifact["verified"]):
            return None
        output = self._book_file(chapter["output_mp3"])
        if str(artifact["path"]) != str(output):
            return None
        check = self.db.latest_quality_check(
            scope=QUALITY_SCOPE_CHAPTER, stage=CHAPTER_QUALITY_STAGE, chapter_id=int(chapter["id"]),
        )
        if check is None or str(check["artifact_sha256"]) != str(artifact["sha256"]):
            return None
        try:
            metadata = json.loads(artifact["metadata_json"])
            if not isinstance(metadata, dict) or metadata.get("assembly_manifest") != manifest:
                return None
            if not output.is_file() or sha256_file(output) != str(artifact["sha256"]):
                return None
            quality = dict(metadata["assembly_quality"])
            evidence = json.loads(check["metrics_json"])
            if not isinstance(evidence, dict) or any(evidence.get(key) != value for key, value in quality.items()):
                return None
            for field in ("hard_failures", "review_flags", "trimmed_segment_edges"):
                quality[field] = tuple(quality[field])
            timeline = tuple(tuple(float(value) for value in span) for span in metadata["assembly_timeline"])
            if len(timeline) != len(manifest["wavs"]) or any(len(span) != 2 for span in timeline):
                return None
            return ChapterAssemblyResult(str(artifact["sha256"]), ChapterQualityMetrics(**quality), timeline)
        except (OSError, KeyError, TypeError, ValueError):
            # Missing, interrupted or malformed cache evidence is a normal cache miss.
            return None

    def _register_chapter_assembly(self, chapter: Any, assembly: Any,
                                   rows: list[Any], *, assembly_manifest: dict[str, Any] | None = None) -> None:
        chapter_id = int(chapter['id'])
        output = self._book_file(chapter['output_mp3'])
        assembly_label = f"Ghép và kiểm tra MP3 chapter {chapter['chapter_index']}"
        blocking_warnings = self._high_quality_blocking_segment_warnings(rows)
        failed_lines = [str(row["stable_id"]) for row in rows if row["status"] == SegmentStatus.FAILED.value]
        needs_review = bool(blocking_warnings or failed_lines
                            or not self._chapter_has_current_segment_audio_qa(chapter_id)
                            or not self.db.chapter_is_publishable(chapter_id))
        if assembly.timeline:
            export_json_atomic(output.with_suffix(output.suffix+'.levels.json'), {
                'audio_sha256': assembly.checksum,
                'spans': {str(r['id']): list(span) for r, span in zip(rows, assembly.timeline)},
            })
        checksum = assembly.checksum
        quality_metrics = assembly.quality.to_dict()
        needs_review = needs_review or bool(assembly.quality.hard_failures or
                                            chapter_review_flags_that_block(assembly.quality.review_flags))
        quality_metrics["failed_lines"] = failed_lines
        quality_metrics["blocking_segment_warnings"] = blocking_warnings
        quality_metrics["review_required"] = needs_review
        quality_metadata = self.db.quality_metadata_for_current_policy()
        self.db.record_quality_check(
            scope=QUALITY_SCOPE_CHAPTER,
            stage=CHAPTER_QUALITY_STAGE,
            chapter_id=chapter_id,
            artifact_sha256=checksum,
            policy_hash=self.quality_policy_hash,
            policy_version=QUALITY_POLICY_VERSION,
            verdict=QUALITY_VERDICT_FAIL if needs_review else QUALITY_VERDICT_PASS,
            metrics=quality_metrics,
            attempt=self._next_chapter_quality_attempt(chapter_id),
        )
        self.db.register_artifact(
            artifact_key=f"chapter_mp3:{chapter['chapter_index']}",
            kind="chapter_mp3",
            path=output,
            sha256=checksum,
            verified=True,
            metadata={
                "chapter_id": chapter_id,
                "title": str(chapter["title"]),
                "quality": quality_metadata,
                "quality_metrics": quality_metrics,
                "assembly_manifest": assembly_manifest,
                "assembly_quality": assembly.quality.to_dict(),
                "assembly_timeline": assembly.timeline,
            },
        )
        if assembly.quality.review_flags or assembly.quality.hard_failures:
            self.db.event(
                "warning",
                "CHAPTER_QA_REVIEW_FLAGS",
                f"Chapter {chapter['title']} retained with quality warnings",
                {
                    "chapter_id": chapter_id,
                    "flags": list(assembly.quality.review_flags),
                    "metrics": quality_metrics,
                },
            )
        self.db.update_chapter_status(
            chapter_id, "warning" if needs_review else ChapterStatus.COMPLETED.value,
            ("Cần nghe lại: " + ", ".join(failed_lines or [item["stable_id"] for item in blocking_warnings]
                                             or ["QA chương"])
             + ("; " + "; ".join(assembly.quality.hard_failures + assembly.quality.review_flags)
                if assembly.quality.hard_failures or assembly.quality.review_flags else "")
             + "; audio đầy đủ") if needs_review else None,
        )
        self._progress(assembly_label, 1, 1)
        self.log(f"Chapter MP3 đã hoàn tất và giải mã kiểm tra thành công: {output.name}")
        self.emit(
            "chapter_completed",
            {"chapter_id": chapter_id, "path": str(output), "title": str(chapter["title"])},
        )

    def _chunk_path(self, row: Any) -> Path:
        return self.paths.chunks / f"chapter_{int(row['chapter_id']):05d}" / f"{int(row['seq']):07d}.wav"

    @staticmethod
    def _segment_generation_hit_ceiling(row: Any) -> bool:
        """Bộ sinh có tự khai là nó chạy hết khung mà chưa dừng không?

        Khác `_ceiling_endpoint_requires_repair` ở đúng một chỗ, và chỗ ấy quan trọng: hàm kia
        đòi **cả** chạm trần **lẫn** endpoint còn to. Một bản lảm nhảm cho tới hết khung rồi
        tắt tiếng êm thì endpoint bằng 0, và nó lọt qua. Hàm này chỉ hỏi vế thứ nhất.
        """
        try:
            warning_value = row["warning_code"]
        except (IndexError, KeyError, TypeError):
            warning_value = None
        if GENERATION_CEILING_WARNING in str(warning_value or "").split("|"):
            return True
        try:
            raw_metrics = row["signal_json"]
        except (IndexError, KeyError, TypeError):
            return False
        try:
            metrics = json.loads(str(raw_metrics or "{}"))
        except (TypeError, json.JSONDecodeError):
            return False
        return isinstance(metrics, dict) and bool(metrics.get(GENERATION_CEILING_METRIC))

    @staticmethod
    def _ceiling_endpoint_requires_repair(row: Any) -> bool:
        try:
            warning_value = row["warning_code"]
        except (IndexError, KeyError, TypeError):
            warning_value = None
        has_ceiling_warning = GENERATION_CEILING_WARNING in str(warning_value or "").split("|")
        try:
            raw_metrics = row["signal_json"]
        except (IndexError, KeyError, TypeError):
            raw_metrics = None
        if not str(raw_metrics or "").strip():
            return has_ceiling_warning
        try:
            metrics = json.loads(str(raw_metrics))
        except (TypeError, json.JSONDecodeError):
            return has_ceiling_warning
        if not isinstance(metrics, dict):
            return has_ceiling_warning
        has_ceiling_evidence = bool(metrics.get(GENERATION_CEILING_METRIC))
        return (has_ceiling_evidence or has_ceiling_warning) and bool(
            metrics.get(GENERATION_ENDPOINT_ACTIVE_METRIC, True)
        )

    def _checkpoint_short_ceiling_repair(self, row: Any) -> dict[str, Any]:
        warning_codes = str(row["warning_code"] or "").split("|")
        persisted_cap = int(row["generation_frame_cap"] or 0)
        if GENERATION_CEILING_WARNING not in warning_codes and persisted_cap <= 0:
            return dict(row)
        frame_cap = (
            HA_VOCALIZATION_MAX_NEW_FRAMES
            if is_standalone_ha_gasp(str(row["text"]))
            else short_utterance_repair_frame_cap(self.tts.spoken_text(row))
        )
        if frame_cap is None:
            return dict(row)
        if persisted_cap != frame_cap:
            self.db.set_segment_generation_frame_cap(int(row["id"]), frame_cap)
        return dict(self.db.get_segment(int(row["id"])))

    def _segment_candidate_root(self) -> Path:
        return self.paths.work / SEGMENT_CANDIDATE_DIRECTORY

    def _segment_candidate_path(self, row: Any, repair_round: int) -> Path:
        policy_key = self.quality_policy_hash[:16]
        return (
            self._segment_candidate_root()
            / f"chapter_{int(row['chapter_id']):05d}"
            / f"segment_{int(row['id']):08d}"
            / policy_key
            / f"round_{int(repair_round):03d}.wav"
        )

    @staticmethod
    def _accepts_keyword(provider: Callable[..., Any], name: str) -> bool:
        try:
            parameters = inspect.signature(provider).parameters.values()
        except (TypeError, ValueError):
            return False
        return any(parameter.name == name or parameter.kind == inspect.Parameter.VAR_KEYWORD
                   for parameter in parameters)

    @staticmethod
    def _supports_pronunciation_delivery_variant(provider: Callable[..., Any]) -> bool:
        try:
            parameters = inspect.signature(provider).parameters.values()
        except (TypeError, ValueError):
            return False
        return any(
            parameter.name == "pronunciation_delivery_variant"
            or parameter.kind == inspect.Parameter.VAR_KEYWORD
            for parameter in parameters
        )

    def _spoken_text_with_pronunciation_variant(
        self,
        row: Any,
        pronunciation_delivery_variant: str,
    ) -> tuple[str, list[dict[str, Any]]]:
        provider = getattr(self.tts, "spoken_text_with_anchors", None)
        if callable(provider):
            if self._supports_pronunciation_delivery_variant(provider):
                spoken_text, raw_anchors = provider(
                    row,
                    pronunciation_delivery_variant=pronunciation_delivery_variant,
                )
            elif pronunciation_delivery_variant == PRONUNCIATION_DELIVERY_LOCKED:
                spoken_text, raw_anchors = provider(row)
            else:
                raise RuntimeError(
                    "TTS provider cannot reconstruct the allocated pronunciation variant"
                )
            anchors = [dict(anchor) for anchor in raw_anchors if isinstance(anchor, dict)]
            return str(spoken_text), anchors
        if pronunciation_delivery_variant != PRONUNCIATION_DELIVERY_LOCKED:
            raise RuntimeError(
                "TTS provider cannot materialize a source-spelling pronunciation variant"
            )
        return str(self.tts.spoken_text(row)), []

    def _synthesize_atomic_with_pronunciation_variant(
        self,
        row: Any,
        output: Path,
        *,
        pronunciation_delivery_variant: str,
        **kwargs: Any,
    ) -> tuple[str, dict[str, Any], int]:
        self._prepare_inline_tts(row)
        provider = self.tts.synthesize_atomic
        if self._supports_pronunciation_delivery_variant(provider):
            return provider(
                row,
                output,
                pronunciation_delivery_variant=pronunciation_delivery_variant,
                **kwargs,
            )
        if pronunciation_delivery_variant != PRONUNCIATION_DELIVERY_LOCKED:
            raise RuntimeError(
                "TTS provider cannot synthesize the allocated source-spelling variant"
            )
        checksum, metrics, seed = provider(row, output, **kwargs)
        metrics["pronunciation_delivery_variant"] = PRONUNCIATION_DELIVERY_LOCKED
        return checksum, metrics, seed

    def _segment_candidate_pronunciation_delivery(
        self,
        row: Any,
        repair_round: int,
        *,
        required_variant: str | None = None,
        source_variant_requested: bool = False,
    ) -> tuple[str, str, list[dict[str, Any]]]:
        if required_variant not in {
            None,
            PRONUNCIATION_DELIVERY_LOCKED,
            PRONUNCIATION_DELIVERY_SOURCE,
        }:
            raise RuntimeError("candidate has an unsupported pronunciation variant")
        locked_text, locked_anchors = self._spoken_text_with_pronunciation_variant(
            row,
            PRONUNCIATION_DELIVERY_LOCKED,
        )
        if required_variant == PRONUNCIATION_DELIVERY_LOCKED:
            return PRONUNCIATION_DELIVERY_LOCKED, locked_text, locked_anchors
        variant = PRONUNCIATION_DELIVERY_LOCKED
        spoken_text = locked_text
        anchors = locked_anchors
        provider = getattr(self.tts, "spoken_text_with_anchors", None)
        should_materialize_source = (
            required_variant == PRONUNCIATION_DELIVERY_SOURCE
            or required_variant is None
            and source_variant_requested
        )
        source_variant_available = (
            should_materialize_source
            and locked_anchors
            and callable(provider)
            and self._supports_pronunciation_delivery_variant(provider)
            and self._supports_pronunciation_delivery_variant(
                self.tts.synthesize_atomic
            )
        )
        if source_variant_available:
            source_text, source_anchors = self._spoken_text_with_pronunciation_variant(
                row,
                PRONUNCIATION_DELIVERY_SOURCE,
            )
            if source_text != locked_text:
                locked_identity = [
                    (
                        int(anchor.get("order", -1)),
                        int(anchor.get("pronunciation_id", -1)),
                        int(anchor.get("occurrence", -1)),
                        int(anchor.get("source_start", -1)),
                        int(anchor.get("source_end", -1)),
                        str(anchor.get("surface") or ""),
                        str(anchor.get("normalized_surface") or ""),
                        str(anchor.get("matched_surface") or ""),
                        str(anchor.get("source") or ""),
                        str(
                            anchor.get("canonical_spoken_form")
                            or anchor.get("spoken_form")
                            or ""
                        ),
                    )
                    for anchor in locked_anchors
                ]
                source_identity = [
                    (
                        int(anchor.get("order", -1)),
                        int(anchor.get("pronunciation_id", -1)),
                        int(anchor.get("occurrence", -1)),
                        int(anchor.get("source_start", -1)),
                        int(anchor.get("source_end", -1)),
                        str(anchor.get("surface") or ""),
                        str(anchor.get("normalized_surface") or ""),
                        str(anchor.get("matched_surface") or ""),
                        str(anchor.get("source") or ""),
                        str(anchor.get("canonical_spoken_form") or ""),
                    )
                    for anchor in source_anchors
                ]
                source_anchors_are_bound = all(
                    str(anchor.get("pronunciation_delivery_variant") or "")
                    == PRONUNCIATION_DELIVERY_SOURCE
                    and (
                        str(anchor.get("spoken_form") or "")
                        == str(
                            locked_anchor.get("spoken_form")
                            if anchor.get("asr_alias_only")
                            else anchor.get("matched_surface")
                        )
                    )
                    for locked_anchor, anchor in zip(locked_anchors, source_anchors)
                )
                if (
                    source_identity != locked_identity
                    or not source_anchors_are_bound
                ):
                    raise RuntimeError(
                        "source-spelling pronunciation anchors drifted from locked anchors"
                    )
                variant = PRONUNCIATION_DELIVERY_SOURCE
                spoken_text = source_text
                anchors = source_anchors
        if required_variant == PRONUNCIATION_DELIVERY_SOURCE and (
            variant != PRONUNCIATION_DELIVERY_SOURCE
        ):
            raise RuntimeError(
                "stored source-spelling candidate cannot be reconstructed safely"
            )
        return variant, spoken_text, anchors

    @staticmethod
    def _decode_requests_source_pronunciation(
        result: dict[str, Any],
    ) -> bool:
        failure_code = ASR_LOCKED_NAME_ANCHOR_MISMATCH
        result_failure_codes = result.get("failure_codes", [])
        if not isinstance(result_failure_codes, list) or any(
            not isinstance(code, str) or not code.strip()
            for code in result_failure_codes
        ):
            raise RuntimeError(
                "candidate ASR result has malformed failure-code evidence"
            )
        anchor_metrics = result.get(LOCKED_NAME_ANCHOR_METRICS_KEY)
        result_claims_failure = (
            str(result.get("reason") or "") == failure_code
            or failure_code in result_failure_codes
        )
        if anchor_metrics is None:
            if result_claims_failure:
                raise RuntimeError(
                    "candidate ASR locked-name failure lacks structured anchor evidence"
                )
            return False
        if not isinstance(anchor_metrics, dict):
            raise RuntimeError(
                "candidate ASR locked-name anchor evidence must be an object"
            )
        anchor_failure_codes = anchor_metrics.get("failure_codes", [])
        if not isinstance(anchor_failure_codes, list) or any(
            not isinstance(code, str) or not code.strip()
            for code in anchor_failure_codes
        ):
            raise RuntimeError(
                "candidate ASR locked-name anchor failure codes are malformed"
            )
        anchor_claims_failure = (
            anchor_metrics.get("passed") is False
            or str(anchor_metrics.get("status") or "") == "fail"
            or failure_code in anchor_failure_codes
        )
        if not result_claims_failure and not anchor_claims_failure:
            valid_nonfailure_state = (
                anchor_metrics.get("adjudicated") is True
                and anchor_metrics.get("passed") is True
                and str(anchor_metrics.get("status") or "") == "pass"
                and not anchor_failure_codes
            ) or (
                anchor_metrics.get("adjudicated") is False
                and anchor_metrics.get("passed") is None
                and str(anchor_metrics.get("status") or "")
                == "skipped_inconclusive"
                and not anchor_failure_codes
            )
            if not valid_nonfailure_state:
                raise RuntimeError(
                    "candidate ASR locked-name anchor evidence is internally inconsistent"
                )
            return False

        count_fields = (
            "repeat_count",
            "anchor_count",
            "required_occurrence_count",
            "matched_occurrence_count",
        )
        if any(
            isinstance(anchor_metrics.get(field), bool)
            or not isinstance(anchor_metrics.get(field), int)
            for field in count_fields
        ):
            raise RuntimeError(
                "candidate ASR locked-name failure has malformed occurrence counts"
            )
        repeat_count = int(anchor_metrics["repeat_count"])
        anchor_count = int(anchor_metrics["anchor_count"])
        required_count = int(anchor_metrics["required_occurrence_count"])
        matched_count = int(anchor_metrics["matched_occurrence_count"])
        failure_is_consistent = (
            str(result.get("verdict") or "") == ASR_MISMATCH
            and result.get("passed") is False
            and str(result.get("reason") or "") == failure_code
            and result_failure_codes == [failure_code]
            and result.get("repairable") is True
            and anchor_metrics.get("version")
            == LOCKED_NAME_ANCHOR_METRICS_VERSION
            and anchor_metrics.get("adjudicated") is True
            and anchor_metrics.get("passed") is False
            and str(anchor_metrics.get("status") or "")
            in LOCKED_NAME_ANCHOR_UNMATCHED_STATUSES
            and anchor_failure_codes == [failure_code]
            and repeat_count >= 1
            and anchor_count >= 1
            and required_count == repeat_count * anchor_count
            and 0 <= matched_count < required_count
        )
        if not failure_is_consistent:
            raise RuntimeError(
                "candidate ASR locked-name failure evidence is internally inconsistent"
            )
        return True

    @classmethod
    def _prior_decodes_request_source_pronunciation(
        cls,
        evidence: list[dict[str, Any]],
    ) -> bool:
        requests = [
            cls._decode_requests_source_pronunciation(result)
            for result in evidence
        ]
        return len(requests) == 2 and all(requests)

    @staticmethod
    def _decode_is_complete_locked_name_pass(result: dict[str, Any]) -> bool:
        if str(result.get("verdict") or "") != ASR_PASS:
            return False
        anchor_metrics = result.get(LOCKED_NAME_ANCHOR_METRICS_KEY)
        result_failure_codes = result.get("failure_codes", [])
        if not isinstance(anchor_metrics, dict) or not isinstance(
            result_failure_codes,
            list,
        ):
            raise RuntimeError("candidate ASR pass lacks structured anchor evidence")
        count_fields = (
            "repeat_count",
            "anchor_count",
            "required_occurrence_count",
            "matched_occurrence_count",
        )
        if any(
            isinstance(anchor_metrics.get(field), bool)
            or not isinstance(anchor_metrics.get(field), int)
            for field in count_fields
        ):
            raise RuntimeError("candidate ASR pass has malformed anchor occurrence counts")
        repeat_count = int(anchor_metrics["repeat_count"])
        anchor_count = int(anchor_metrics["anchor_count"])
        required_count = int(anchor_metrics["required_occurrence_count"])
        matched_count = int(anchor_metrics["matched_occurrence_count"])
        pass_is_consistent = (
            result.get("passed") is True
            and isinstance(result.get("repairable"), bool)
            and not result_failure_codes
            and anchor_metrics.get("version") == LOCKED_NAME_ANCHOR_METRICS_VERSION
            and anchor_metrics.get("adjudicated") is True
            and anchor_metrics.get("passed") is True
            and str(anchor_metrics.get("status") or "") == "pass"
            and anchor_metrics.get("failure_codes") == []
            and repeat_count >= 1
            and anchor_count >= 1
            and required_count == repeat_count * anchor_count
            and matched_count == required_count
        )
        if not pass_is_consistent:
            raise RuntimeError("candidate ASR pass anchor evidence is internally inconsistent")
        return True

    @classmethod
    def _prior_source_candidate_requests_final_retry(
        cls,
        evidence: list[dict[str, Any]],
    ) -> bool:
        if len(evidence) != 2:
            return False
        variants = [
            str(result.get("pronunciation_delivery_variant") or "")
            for result in evidence
        ]
        if any(
            variant not in {
                PRONUNCIATION_DELIVERY_LOCKED,
                PRONUNCIATION_DELIVERY_SOURCE,
            }
            for variant in variants
        ):
            raise RuntimeError(
                "candidate ASR evidence has an unsupported pronunciation variant"
            )
        if any(variant != variants[0] for variant in variants):
            raise RuntimeError("candidate ASR evidence mixes pronunciation variants")
        if variants[0] != PRONUNCIATION_DELIVERY_SOURCE:
            return False
        requests = [
            cls._decode_requests_source_pronunciation(result)
            for result in evidence
        ]
        complete_passes = [
            cls._decode_is_complete_locked_name_pass(result)
            for result in evidence
        ]
        return (
            requests.count(True) == 1
            and complete_passes.count(True) == 1
            and all(
                request != complete_pass
                for request, complete_pass in zip(requests, complete_passes)
            )
        )

    @classmethod
    def _prior_source_candidate_requests_final_split(
        cls,
        evidence: list[dict[str, Any]],
    ) -> bool:
        if len(evidence) != 2:
            return False
        variants = [
            str(result.get("pronunciation_delivery_variant") or "")
            for result in evidence
        ]
        if any(
            variant not in {
                PRONUNCIATION_DELIVERY_LOCKED,
                PRONUNCIATION_DELIVERY_SOURCE,
            }
            for variant in variants
        ):
            raise RuntimeError(
                "candidate ASR evidence has an unsupported pronunciation variant"
            )
        if any(variant != variants[0] for variant in variants):
            raise RuntimeError("candidate ASR evidence mixes pronunciation variants")
        return (
            variants[0] == PRONUNCIATION_DELIVERY_SOURCE
            and all(
                cls._decode_requests_source_pronunciation(result)
                for result in evidence
            )
        )

    @staticmethod
    def _segment_candidate_split_seed_salt(
        repair_round: int,
        pronunciation_delivery_variant: str,
    ) -> str:
        return segment_candidate_split_seed_salt(
            repair_round,
            pronunciation_delivery_variant,
        )

    def _require_segment_candidate_pronunciation_delivery(
        self,
        row: Any,
        candidate: Any,
    ) -> tuple[str, str, list[dict[str, Any]]]:
        stored_variant = str(candidate["pronunciation_delivery_variant"])
        variant, spoken_text, anchors = (
            self._segment_candidate_pronunciation_delivery(
                row,
                int(candidate["repair_round"]),
                required_variant=stored_variant,
            )
        )
        spoken_text_sha256 = hashlib.sha256(spoken_text.encode("utf-8")).hexdigest()
        if (
            str(candidate["pronunciation_delivery_variant"]) != variant
            or str(candidate["expected_spoken_text_sha256"]) != spoken_text_sha256
        ):
            raise RuntimeError(
                "segment candidate pronunciation variant or spoken-text checksum drifted"
            )
        return variant, spoken_text, anchors

    @staticmethod
    def _segment_candidate_seed_salt(
        repair_round: int,
        tts_attempt: int,
        pronunciation_delivery_variant: str = PRONUNCIATION_DELIVERY_LOCKED,
        *, word_break: bool = False,
    ) -> str:
        if word_break:
            return f"word_break_candidate_{int(repair_round)}_{int(tts_attempt)}"
        prefix = f"asr_clarity_candidate_{int(repair_round)}"
        if pronunciation_delivery_variant == PRONUNCIATION_DELIVERY_LOCKED:
            return f"{prefix}_{int(tts_attempt)}"
        return f"{prefix}_{pronunciation_delivery_variant}_{int(tts_attempt)}"

    @staticmethod
    def _segment_candidate_split_strategy(candidate: Any) -> str:
        is_final_source_candidate = (
            int(candidate["repair_round"]) + 1 == int(candidate["repair_budget"])
            and str(candidate["pronunciation_delivery_variant"])
            == PRONUNCIATION_DELIVERY_SOURCE
        )
        return (
            CLAUSE_SPLIT_STRATEGY
            if is_final_source_candidate
            else SENTENCE_SPLIT_STRATEGY
        )

    def _repeat_alias_split_ngram(
        self,
        row: Any,
        repair_round: int,
        spoken_text: str,
        incumbent_sha256: str,
    ) -> str | None:
        """Cụm ASR (hay "") mà ứng viên vòng này tách alias theo, hoặc None nếu không tách alias.

        Hàm thuần của bằng chứng đã lưu (`ProjectDB.repeat_alias_split_evidence`) và chuỗi nói,
        nên lúc cấp phát và lúc sinh (cả sau resume) ra cùng một câu trả lời. Không bao giờ chạm
        câu <= 2 từ (bất biến AGENTS: câu cảm thán ngắn không được split), và chỉ tách khi văn bản
        thật có một cụm >= 2 từ xuất hiện >= 2 lần với dấu câu giữa hai lần.
        """
        if is_short_utterance(spoken_text):
            return None
        evidence = self.db.repeat_alias_split_evidence(
            segment_id=int(row["id"]),
            policy_hash=self.quality_policy_hash,
            repair_round=int(repair_round),
            incumbent_sha256=str(incumbent_sha256 or ""),
        )
        if evidence is None:
            return None
        ngram = str(evidence["ngram"])
        if len(self._repeat_alias_pieces(spoken_text, ngram)) < 2:
            return None
        return ngram

    @staticmethod
    def _repeat_alias_pieces(spoken_text: str, ngram: str) -> list[str]:
        """Only duration evidence (empty ngram) may choose the text's own longest repeat."""
        return split_text_at_repeated_phrase(spoken_text, ngram or None)

    def _allocate_segment_candidate(
        self,
        row: Any,
        repair_round: int,
        max_repair_rounds: int,
        *,
        candidate_repair_requirement: str = STANDARD_CANDIDATE_GATE_REQUIREMENT,
        repair_trigger_check_id: int | None = None,
        word_break_source: tuple[str, dict[str, Any], int, dict[str, Any]] | None = None,
        word_break_parent: Any = None,
    ) -> Any:
        if word_break_source is not None:
            checksum, metrics, source_seed, context = word_break_source
            key = self._word_break_candidate_key(row, metrics)
            if self.db.artifact_by_key(key) is not None:
                return None
            salt = self._segment_candidate_seed_salt(0, 0, word_break=True)
            if word_break_parent is not None:
                salt = self._segment_candidate_seed_salt(int(word_break_parent["repair_round"]),
                    int(word_break_parent["tts_attempt"]), word_break=True)
            candidate_path = self._segment_candidate_root() / (hashlib.sha256(key.encode()).hexdigest()+".word_break.wav")
            # Everything a replay needs: the retry is a pure function of this record.
            metadata = dict(state="reserved", retry_count=1, seed_salt=salt,
                            parent_candidate_id=int(word_break_parent["id"]) if word_break_parent is not None else None,
                            generation_seed=self.tts.generation_seed(row, salt), source_seed=source_seed,
                            source_sha256=checksum, source_metrics=metrics, context=context,
                            before=metrics["word_break_gate"],
                            spoken_text_sha256=metrics["spoken_text_sha256"], voice_profile_id=metrics["voice_profile_id"],
                            generation_policy_hash=self.quality_policy_hash)
            reserved = self.db.reserve_word_break_retry(
                artifact_key=key, segment_id=int(row["id"]),
                incumbent_sha256=str(self.db.get_segment(int(row["id"]))["wav_sha256"]) if word_break_parent is not None else checksum,
                output=candidate_path, metadata=metadata,
                parent_candidate_id=int(word_break_parent["id"]) if word_break_parent is not None else None,
            )
            return None if reserved is None else dict(reserved, key=key, wav_path=candidate_path)
        source_variant_requested = False
        force_clause_split = False
        prior_decode_evidence: list[dict[str, Any]] = []
        should_inspect_prior_evidence = int(repair_round) > 0 and (
            int(repair_round) % 2 == 1
            or int(repair_round) + 1 == int(max_repair_rounds)
        )
        if should_inspect_prior_evidence:
            prior_decode_evidence = (
                self.db.previous_segment_candidate_decode_evidence(
                    segment_id=int(row["id"]),
                    policy_hash=self.quality_policy_hash,
                    repair_round=int(repair_round),
                )
            )
            if int(repair_round) % 2 == 1:
                source_variant_requested = (
                    self._prior_decodes_request_source_pronunciation(
                        prior_decode_evidence
                    )
                )
            else:
                source_variant_requested = (
                    self._prior_source_candidate_requests_final_retry(
                        prior_decode_evidence
                    )
                )
                force_clause_split = (
                    not source_variant_requested
                    and self._prior_source_candidate_requests_final_split(
                        prior_decode_evidence
                    )
                )
                source_variant_requested = (
                    source_variant_requested or force_clause_split
                )
        pronunciation_variant, spoken_text, _anchors = (
            self._segment_candidate_pronunciation_delivery(
                row,
                repair_round,
                source_variant_requested=source_variant_requested,
            )
        )
        if (
            force_clause_split
            and self._clause_split_is_unavailable(spoken_text)
        ):
            force_clause_split = False
            pronunciation_variant, spoken_text, _anchors = (
                self._segment_candidate_pronunciation_delivery(
                    row,
                    repair_round,
                )
            )
        spoken_text_sha256 = hashlib.sha256(spoken_text.encode("utf-8")).hexdigest()
        # F1: hai bản thu cùng lặp một cụm (hay bản đầu dài bất thường, F4) thì hạt mới không
        # cứu được - cấp phát thẳng một ứng viên tách, không qua các lượt direct. Thay chỗ cho
        # tách mệnh đề nếu cả hai cùng đến: tách alias nhắm đúng nguyên nhân.
        repeat_alias = (
            self._repeat_alias_split_ngram(
                row, repair_round, spoken_text, str(row["wav_sha256"] or "")
            )
            is not None
        )
        split_from_start = force_clause_split or repeat_alias
        tts_attempt = (
            int(self.settings["tts"]["max_retries"])
            if split_from_start
            else 0
        )
        seed_salt = (
            self._segment_candidate_split_seed_salt(
                repair_round,
                pronunciation_variant,
            )
            if split_from_start
            else self._segment_candidate_seed_salt(
                repair_round,
                tts_attempt,
                pronunciation_variant,
            )
        )
        return self.db.allocate_segment_candidate(
            segment_id=int(row["id"]),
            policy_hash=self.quality_policy_hash,
            repair_round=int(repair_round),
            max_repair_rounds=int(max_repair_rounds),
            incumbent_sha256=str(row["wav_sha256"] or ""),
            generation_seed=self.tts.generation_seed(row, seed_salt),
            wav_path=self._segment_candidate_path(row, repair_round),
            candidates_root=self._segment_candidate_root(),
            pronunciation_delivery_variant=pronunciation_variant,
            expected_spoken_text_sha256=spoken_text_sha256,
            tts_attempt=tts_attempt,
            generation_strategy=(
                GENERATION_STRATEGY_SPLIT
                if split_from_start
                else GENERATION_STRATEGY_DIRECT
            ),
            perceptual_required=self._perceptual_qa_enabled(),
            candidate_repair_requirement=candidate_repair_requirement,
            repair_trigger_check_id=repair_trigger_check_id,
        )

    def _allocate_tempo_rescue_candidate(
        self,
        row: Any,
        source_candidate: Any,
        max_repair_rounds: int,
    ) -> Any:
        source = self.db.get_segment_candidate(int(source_candidate["id"]))
        if (
            str(source["postprocess_profile"]) != POSTPROCESS_PROFILE_NONE
            or int(source["repair_round"]) + 1 != int(source["repair_budget"])
        ):
            raise RuntimeError("tempo rescue source is not the final ordinary candidate")
        return self.db.allocate_segment_candidate(
            segment_id=int(row["id"]),
            policy_hash=self.quality_policy_hash,
            repair_round=int(max_repair_rounds),
            max_repair_rounds=int(max_repair_rounds),
            incumbent_sha256=str(row["wav_sha256"] or ""),
            generation_seed=int(source["generation_seed"]),
            wav_path=self._segment_candidate_path(row, max_repair_rounds),
            candidates_root=self._segment_candidate_root(),
            pronunciation_delivery_variant=str(
                source["pronunciation_delivery_variant"]
            ),
            expected_spoken_text_sha256=str(
                source["expected_spoken_text_sha256"]
            ),
            tts_attempt=int(source["tts_attempt"]),
            generation_strategy=str(source["generation_strategy"]),
            postprocess_profile=POSTPROCESS_PROFILE_TEMPO,
            postprocess_source_candidate_id=int(source["id"]),
            postprocess_source_sha256=str(source["wav_sha256"]),
            perceptual_required=bool(source["perceptual_required"]),
            candidate_repair_requirement=str(
                source["candidate_repair_requirement"]
            ),
            repair_trigger_check_id=(
                int(source["repair_trigger_check_id"])
                if source["repair_trigger_check_id"] is not None
                else None
            ),
        )

    @staticmethod
    def _clause_split_is_unavailable(spoken_text: str) -> bool:
        try:
            parts, _max_chars = split_text_for_strategy(
                spoken_text,
                CLAUSE_SPLIT_STRATEGY,
            )
        except ValueError:
            return True
        return len(parts) < 2

    def _segment_candidate_item(self, segment: Any, candidate: Any) -> dict[str, Any]:
        variant, _spoken_text, _anchors = (
            self._require_segment_candidate_pronunciation_delivery(segment, candidate)
        )
        item = dict(segment)
        candidate_signal_item = dict(segment)
        candidate_signal_item["signal_json"] = candidate["signal_json"]
        signal = self._segment_signal_provenance(candidate_signal_item)
        split_recovery = bool(signal.get("split_parts"))
        item.update(
            {
                "status": SegmentStatus.SIGNAL_PASSED.value,
                "wav_path": str(candidate["wav_path"]),
                "wav_sha256": str(candidate["wav_sha256"] or ""),
                "wav_duration": candidate["wav_duration"],
                "signal_json": candidate["signal_json"],
                "generation_seed": int(candidate["generation_seed"]),
                "generation_delivery_mode": DELIVERY_CLARITY,
                "generation_repair_round": int(candidate["repair_round"]),
                "generation_policy_hash": str(candidate["policy_hash"]),
                "segment_candidate_id": int(candidate["id"]),
                "pronunciation_delivery_variant": variant,
                "expected_spoken_text_sha256": str(
                    candidate["expected_spoken_text_sha256"]
                ),
                "warning_code": "|".join(
                    self._signal_warning_codes(
                        signal,
                        split_recovery=split_recovery,
                    )
                ),
            }
        )
        return item

    def _checkpoint_segment_candidate_signal(
        self,
        candidate: Any,
        output: Path,
        checksum: str,
        metrics: dict[str, Any],
        generation_seed: int,
    ) -> Any:
        repair_round = int(candidate["repair_round"])
        expected_variant = str(candidate["pronunciation_delivery_variant"])
        expected_spoken_sha256 = str(candidate["expected_spoken_text_sha256"])
        if (
            str(metrics.get("pronunciation_delivery_variant") or "")
            != expected_variant
            or str(metrics.get("spoken_text_sha256") or "")
            != expected_spoken_sha256
        ):
            raise RuntimeError(
                "TTS candidate signal differs from its allocated pronunciation delivery"
            )
        metrics["tts_delivery_mode"] = DELIVERY_CLARITY
        metrics[ASR_CLARITY_REPAIR_ROUND_METRIC] = repair_round
        return self.db.checkpoint_segment_candidate_signal(
            int(candidate["id"]),
            expected_generation_seed=int(generation_seed),
            wav_path=output,
            wav_sha256=checksum,
            duration=float(metrics["duration"]),
            signal=metrics,
        )

    def _process_tempo_rescue_candidate(
        self,
        row: Any,
        candidate: Any,
        chapter: Any,
    ) -> Any:
        source_candidate_id = candidate["postprocess_source_candidate_id"]
        source_sha256 = str(candidate["postprocess_source_sha256"] or "")
        if source_candidate_id is None or not source_sha256:
            raise RuntimeError("tempo rescue candidate lacks a locked source binding")
        source = self.db.get_segment_candidate(int(source_candidate_id))
        source_path = self._book_file(source["wav_path"])
        if (
            str(source["wav_sha256"] or "").casefold() != source_sha256.casefold()
            or not source_path.is_file()
            or sha256_file(source_path).casefold() != source_sha256.casefold()
        ):
            raise RuntimeError("tempo rescue source WAV no longer matches its checkpoint")
        try:
            source_signal = json.loads(str(source["signal_json"] or "{}"))
        except (TypeError, json.JSONDecodeError) as exc:
            raise RuntimeError("tempo rescue source signal metrics are invalid") from exc
        if not isinstance(source_signal, dict):
            raise RuntimeError("tempo rescue source signal metrics must be an object")
        _variant, spoken_text, _anchors = (
            self._require_segment_candidate_pronunciation_delivery(row, candidate)
        )
        output = self._book_file(candidate["wav_path"])
        try:
            checksum, transform_metrics = tempo_stretch_wav_atomic(source_path, output)
            valid, metrics, reason = inspect_wav(
                output,
                spoken_text,
                self.settings,
                segment=row,
            )
            if not valid:
                raise AudioQualityError(reason)
            for field in (
                "spoken_text_sha256",
                "pronunciation_delivery_variant",
                "voice_profile_id",


            ):
                if field not in source_signal:
                    raise RuntimeError(
                        "tempo rescue source lacks locked signal provenance: " + field
                    )
                metrics[field] = source_signal[field]
            for field in (
                GENERATION_CEILING_METRIC,
                GENERATION_ENDPOINT_ACTIVE_METRIC,
            ):
                metrics[field] = source_signal.get(field, 0.0)
            if "applied_level_offset_db" in source_signal:
                metrics["applied_level_offset_db"] = source_signal["applied_level_offset_db"]
                metrics["level_speech_seconds"] = max(0.0, float(metrics["duration"])-float(metrics.get("measured_silence_seconds", 0)))
            metrics.update(transform_metrics)
            metrics.update(
                {
                    POSTPROCESS_PROFILE_FIELD: POSTPROCESS_PROFILE_TEMPO,
                    POSTPROCESS_SOURCE_CANDIDATE_ID_FIELD: int(source["id"]),
                    POSTPROCESS_SOURCE_SHA256_FIELD: source_sha256,
                }
            )
            return self._checkpoint_segment_candidate_signal(
                candidate,
                output,
                checksum,
                metrics,
                int(candidate["generation_seed"]),
            )
        except (PipelineStopped, CriticalResourceStop):
            raise
        except Exception as exc:  # noqa: BLE001
            self._raise_non_quality_failure(exc)
            failed = self.db.mark_segment_candidate_tts_failed(
                int(candidate["id"]),
                expected_generation_seed=int(candidate["generation_seed"]),
                error=f"tempo rescue failed: {exc}",
            )
            self.log(
                f"Tempo rescue candidate {row['stable_id']} failed: {exc}"
            )
            self.db.event(
                "error",
                "SEGMENT_CANDIDATE_TEMPO_RESCUE_FAILED",
                f"Immutable tempo rescue failed for {row['stable_id']}",
                {
                    "candidate_id": int(candidate["id"]),
                    "source_candidate_id": int(source["id"]),
                    "repair_round": int(candidate["repair_round"]),
                    "error": str(exc),
                    "chapter": str(chapter["title"]),
                },
            )
            return failed

    def _process_segment_candidate(
        self,
        row: Any,
        candidate: Any,
        chapter: Any,
        *,
        repair_short_utterance: bool = True,
        prefetched: dict[str, Any] | None = None,
    ) -> Any:
        candidate = self.db.get_segment_candidate(int(candidate["id"]))
        if str(candidate["state"]) != SEGMENT_CANDIDATE_GENERATING:
            return candidate
        postprocess_profile = str(candidate["postprocess_profile"])
        if postprocess_profile == POSTPROCESS_PROFILE_TEMPO:
            return self._process_tempo_rescue_candidate(row, candidate, chapter)
        if postprocess_profile != POSTPROCESS_PROFILE_NONE:
            raise RuntimeError("segment candidate has an unsupported postprocess profile")
        repair_round = int(candidate["repair_round"])
        pronunciation_variant, spoken_text, _anchors = (
            self._require_segment_candidate_pronunciation_delivery(row, candidate)
        )
        output = self._book_file(candidate["wav_path"])
        retries = int(self.settings["tts"]["max_retries"])
        current_attempt = int(candidate["tts_attempt"])
        # What this candidate *is* comes from the row, not from arithmetic on a settings
        # value. A clause-split candidate is generated once and never retried directly;
        # that used to be encoded as tts_attempt == max_retries so that the range below
        # came out empty. Encoding a state in a configuration constant means changing the
        # constant changes the state: raising max_retries from 4 to 10 turned every stored
        # split candidate into "attempt 4 of 10" and handed it six direct attempts it was
        # never meant to have. alpha.32 holds 85 such rows.
        is_split = str(candidate["generation_strategy"]) == GENERATION_STRATEGY_SPLIT
        if not is_split and current_attempt > retries:
            raise RuntimeError("segment candidate TTS attempt exceeds the finite retry schedule")
        last_error = ""

        winner = self._restarted_candidate_word_break_winner(row, candidate)
        if winner is not None:
            # A crash between committing the retry's seed and its checkpoint: no attempt is left to run.
            source, checksum, metrics = winner
            self._install_word_break_winner(source, output, checksum)
            checkpoint = self._checkpoint_segment_candidate_signal(
                candidate, output, checksum, metrics, int(candidate["generation_seed"]),
            )
            self._reset_tts_failure_streak()
            return checkpoint

        attempt = current_attempt
        while not is_split and attempt < retries:
            self._wait_pause_or_stop()
            seed_salt = self._segment_candidate_seed_salt(
                repair_round,
                attempt,
                pronunciation_variant,
            )
            expected_seed = self.tts.generation_seed(row, seed_salt)
            if int(candidate["generation_seed"]) != expected_seed:
                raise RuntimeError("segment candidate generation seed differs from its deterministic salt")
            try:
                # Only the first attempt can have been prefetched: a later one exists
                # because the take before it was wrong, and guessing at that would mean
                # synthesizing for a repair nobody has chosen. _claim_prefetched_segment
                # re-derives the seed from this salt and declines anything that does not
                # match, so a wrong salt costs a regeneration rather than wrong audio.
                claimed = self._claim_prefetched_segment(
                    prefetched if attempt == current_attempt else None,
                    row,
                    output,
                    seed_salt,
                )
                if claimed is not None:
                    checksum, metrics, seed = claimed
                else:
                    checksum, metrics, seed = self._through_machine_faults(
                        f"sinh candidate {row['stable_id']}",
                        lambda: self._synthesize_atomic_with_pronunciation_variant(
                            row,
                            output,
                            pronunciation_delivery_variant=pronunciation_variant,
                            seed_salt=seed_salt,
                            repair_short_utterance=repair_short_utterance,
                            delivery_mode=DELIVERY_CLARITY,
                        ),
                    )
                if int(seed) != expected_seed:
                    raise RuntimeError("TTS returned a seed that differs from the candidate ledger")
                self._archive_usable_take(row, output, checksum, metrics, seed)
                selected, checksum, metrics, seed = self._select_candidate_word_break_take(
                    row, candidate, output, checksum, metrics, seed,
                    repair_short_utterance=repair_short_utterance,
                )
                self._archive_usable_take(row, selected, checksum, metrics, seed)
                if (
                    self.settings.get("quality_profile") == "high_quality"
                    and metrics.get("pace_outlier")
                ):
                    raise AudioQualityError(
                        "high-quality TTS retry required: speech pace "
                        f"{metrics.get('chars_per_second', 0.0):.2f} chars/s"
                    )
                if selected != output:
                    self._install_word_break_winner(selected, output, checksum)
                    candidate = self.db.restart_segment_candidate_generation(
                        int(candidate["id"]), expected_generation_seed=int(candidate["generation_seed"]),
                        generation_seed=seed, tts_attempt=int(candidate["tts_attempt"])+1,
                    )
                checkpoint = self._checkpoint_segment_candidate_signal(
                    candidate,
                    output,
                    checksum,
                    metrics,
                    seed,
                )
                self._reset_tts_failure_streak()
                return checkpoint
            except (PipelineStopped, CriticalResourceStop):
                raise
            except Exception as exc:  # noqa: BLE001
                self._raise_non_quality_failure(exc)
                if isinstance(exc, SignalRejectedTake):
                    # A repair candidate is never kept refused: the segment keeps its own take.
                    rejected = self._optional_book_file(exc.path)
                    if rejected is not None:
                        rejected.unlink(missing_ok=True)
                last_error = str(exc)
                self.log(
                    f"TTS candidate {row['stable_id']} round {repair_round + 1} "
                    f"failed attempt {attempt + 1}/{retries}: {last_error}"
                )
                next_attempt = int(candidate["tts_attempt"]) + 1
                if next_attempt < retries:
                    next_salt = self._segment_candidate_seed_salt(
                        repair_round,
                        next_attempt,
                        pronunciation_variant,
                    )
                    candidate = self.db.restart_segment_candidate_generation(
                        int(candidate["id"]),
                        expected_generation_seed=int(candidate["generation_seed"]),
                        generation_seed=self.tts.generation_seed(row, next_salt),
                        tts_attempt=next_attempt,
                    )
                    time.sleep(min(8, 2**attempt))
                    attempt = next_attempt
                else:
                    break

        if is_short_utterance(spoken_text):
            last_error = f"{last_error}; split=short utterance is not splittable"
        else:
            split_attempt = retries
            repeat_ngram = self._repeat_alias_split_ngram(
                row, repair_round, spoken_text, str(candidate["incumbent_sha256"])
            )
            if repeat_ngram is not None:
                split_strategy = REPEAT_ALIAS_SPLIT_STRATEGY
                split_max_chars = REPEAT_ALIAS_SPLIT_MAX_CHARS
            else:
                split_strategy = self._segment_candidate_split_strategy(candidate)
                try:
                    _split_parts, split_max_chars = split_text_for_strategy(
                        spoken_text,
                        split_strategy,
                    )
                except ValueError:
                    split_strategy = SENTENCE_SPLIT_STRATEGY
                    _split_parts, split_max_chars = split_text_for_strategy(
                        spoken_text,
                        split_strategy,
                    )
            split_seed_salt = self._segment_candidate_split_seed_salt(
                repair_round,
                pronunciation_variant,
            )
            split_seed = self.tts.generation_seed(row, split_seed_salt)
            if not is_split:
                candidate = self.db.restart_segment_candidate_generation(
                    int(candidate["id"]),
                    expected_generation_seed=int(candidate["generation_seed"]),
                    generation_seed=split_seed,
                    tts_attempt=split_attempt,
                    generation_strategy=GENERATION_STRATEGY_SPLIT,
                )
                is_split = True
            elif int(candidate["generation_seed"]) != split_seed:
                # The seed still has to match: it is what ties this row to the audio it
                # claims. tts_attempt is no longer compared, because a project resumed
                # after max_retries changed carries the old number legitimately, and
                # raising on that would turn a settings edit into a crash.
                raise RuntimeError("segment candidate split checkpoint differs from its retry schedule")
            try:
                split_provenance = (
                    self._through_machine_faults(f"chia nhỏ candidate {row['stable_id']}", lambda: self._synthesize_split(
                        row,
                        output,
                        delivery_mode=DELIVERY_CLARITY,
                        seed_salt_prefix=split_seed_salt,
                        pronunciation_delivery_variant=pronunciation_variant,
                        split_strategy=split_strategy,
                        repeat_ngram=repeat_ngram,
                    ))
                    or []
                )
                valid, metrics, reason = inspect_wav(
                    output,
                    spoken_text,
                    self.settings,
                    segment=row,
                )
                if not valid:
                    raise AudioQualityError(reason)
                metrics["spoken_text_sha256"] = hashlib.sha256(
                    spoken_text.encode("utf-8")
                ).hexdigest()
                metrics["pronunciation_delivery_variant"] = pronunciation_variant
                metrics["split_checkpoint_seed"] = split_seed
                metrics["split_seed_salt_prefix"] = split_seed_salt
                metrics[SPLIT_STRATEGY_FIELD] = split_strategy
                metrics[SPLIT_MAX_CHARS_FIELD] = split_max_chars
                if repeat_ngram is not None:
                    metrics[SPLIT_REPEAT_NGRAM_FIELD] = repeat_ngram
                metrics["split_parts"] = split_provenance
                if split_provenance:
                    first_part = split_provenance[0]
                    metrics["voice_profile_id"] = first_part.get("voice_profile_id")
                    metrics[GENERATION_CEILING_METRIC] = float(
                        any(part.get(GENERATION_CEILING_METRIC) for part in split_provenance)
                    )
                    metrics[GENERATION_ENDPOINT_ACTIVE_METRIC] = float(
                        any(
                            part.get(GENERATION_CEILING_METRIC)
                            and part.get(GENERATION_ENDPOINT_ACTIVE_METRIC)
                            for part in split_provenance
                        )
                    )
                checkpoint = self._checkpoint_segment_candidate_signal(
                    candidate,
                    output,
                    sha256_file(output),
                    metrics,
                    split_seed,
                )
                self._reset_tts_failure_streak()
                return checkpoint
            except (PipelineStopped, CriticalResourceStop):
                raise
            except Exception as exc:  # noqa: BLE001
                self._raise_non_quality_failure(exc)
                last_error = f"{last_error}; split={exc}"

        failed = self.db.mark_segment_candidate_tts_failed(
            int(candidate["id"]),
            expected_generation_seed=int(candidate["generation_seed"]),
            error=last_error or "candidate TTS failed without a diagnostic",
        )
        self.log(
            f"TTS candidate {row['stable_id']} round {repair_round + 1} failed: {last_error}"
        )
        self.db.event(
            "error",
            "SEGMENT_CANDIDATE_TTS_FAILED",
            f"Immutable clarity candidate failed for {row['stable_id']}",
            {
                "candidate_id": int(candidate["id"]),
                "repair_round": repair_round,
                "error": last_error,
                "chapter": str(chapter["title"]),
            },
        )
        failure_streak = self._record_tts_failure(last_error)
        failure_limit = int(self.settings["tts"].get("fatal_failure_streak", 3))
        if failure_streak >= failure_limit:
            raise RuntimeError(
                f"TTS circuit breaker opened after {failure_limit} identical failures: {last_error}"
            )
        return failed

    def _is_interrupted_clarity_repair(self, row: Any, status: str) -> bool:
        """A clarity repair that was cut off mid-generation and must resume as a repair.

        Extracted so the committing loop and the prefetch predicate cannot drift apart.
        Three separate bugs in this project have been one fact written in two places, and a
        prefetch that disagreed with the loop about this would synthesize a primary take for
        a segment the loop then repairs, wasting the work and leaving a stray WAV.
        """
        if status == SegmentStatus.ANALYZED.value and _segment_value(row, "wav_path", None):
            return False
        return (
            str(row["generation_delivery_mode"] or "") == DELIVERY_CLARITY
            and str(row["generation_policy_hash"] or "") == self.quality_policy_hash
            and row["generation_repair_round"] is not None
            and status
            in {
                SegmentStatus.PENDING.value,
                SegmentStatus.ANALYZED.value,
                SegmentStatus.GENERATING.value,
                SegmentStatus.FAILED.value,
            }
        )

    def _segment_takes_plain_tts_path(self, row: Any) -> bool:
        """Whether this segment will reach the ordinary single-take branch of the loop.

        Deliberately conservative. Every branch that skips or repairs a segment first
        requires valid existing audio, so a segment with none can only be skipped for having
        no speakable text, no voice profile, or an interrupted clarity repair. Being wrong
        in the cautious direction costs a prefetch that goes unused; being wrong the other
        way would leave a stray WAV beside a segment the loop decided to treat differently.
        """
        # Bể thu ghi đường chuẩn; câu từng có bản thu phải đi đường file thử riêng.
        if str(_segment_value(row, "wav_path", "") or ""):
            return False
        signal_valid, _metrics = self._inspect_existing_segment(row)
        if signal_valid:
            return False
        if not has_spoken_content(str(row["text"])):
            return False
        if row["voice_profile_id"] is None:
            return False
        return not self._is_interrupted_clarity_repair(row, str(row["status"]))

    def _next_plain_tts_rows(self, rows: list[Any], start: int) -> list[Any]:
        """The next batch of segments that will each need one ordinary take.

        Scanning stops at the first segment that will not - a repair, a skip, a failure -
        rather than stepping over it. Past that point the loop may change what a later
        segment needs, and a batch built on the far side of such a decision would be
        speculating rather than reading ahead.
        """
        limit = max(
            TTS_POOL_MIN_BATCH,
            int(self.settings["tts"].get("parallel_batch_size", 9)),
        )
        batch: list[Any] = []
        for row in rows[start:]:
            if not self._segment_takes_plain_tts_path(row):
                break
            batch.append(row)
            if len(batch) >= limit:
                break
        return batch

    def _synthesis_pool(self) -> Any:
        """The synthesis pool, built on first use and reused for the rest of the run.

        Returns None when parallel synthesis is off or unavailable, and the caller then
        synthesizes inline. Failing to build a pool must never fail a book: it is a speed
        feature, and the sequential path it replaces is the one everything else was proven
        against.
        """
        if int(self.settings["tts"].get("segment_batch_size", 1)) > 1:
            # One resident model; never combine native batching with process copies.
            from .tts_pool import NativeSynthesis

            if self._tts_pool_failed:
                return None
            if self._tts_pool is None:
                self._tts_pool = NativeSynthesis(
                    self.tts, self.resources, self.settings,
                    lambda: self._resource_gate("native TTS batch", keep_engine="vieneu"),
                )
            return self._tts_pool
        ceiling = int(self.settings["tts"].get("parallel_workers", 0))
        if ceiling < 2:
            return None
        if self._tts_pool is not None:
            self._rebalance_synthesis_pool()
            if self._tts_pool is None:
                return None
            return self._tts_pool
        if self._tts_pool_failed:
            return None
        # Bound before the try: the handler reports it, and an import or a resource probe
        # that raises would otherwise make the except block itself raise UnboundLocalError -
        # turning "the pool could not be built" into a failed book, which is the one thing
        # this method's docstring promises cannot happen.
        workers = 0
        try:
            from .tts_pool import SynthesisPool, workers_for_ram, workers_for_vram

            # Sized against the card that is actually here. The measurement behind the
            # default was taken on one 8151 MiB card; a smaller one cannot hold that many
            # workers and would fail where it could have run more slowly instead.
            snapshot = self.resources.snapshot(force=True)
            if getattr(self, "_assembly_pending", None) is not None and workers_for_ram(
                ceiling, float(snapshot.free_ram_gb),
                float(self.settings["resources"]["min_free_ram_gb"]), TTS_WORKER_RAM_GB,
            ) < ceiling:
                self._assembly_disabled = True
                self.log("CHAPTER_OVERLAP draining reason=preserve_TTS_workers")
                self._finish_chapter_assembly()
                snapshot = self.resources.snapshot(force=True)
            workers = workers_for_vram(
                ceiling, snapshot.gpu_free_mb, snapshot.gpu_total_mb
            )
            # And against the machine, not only the card. `_synthesis_pool_ram_reserve`
            # already knows what a synthesis worker costs in RAM - it hands that number to
            # the *perceptual* pool so scoring leaves room for this one. Nothing pointed it
            # the other way, so this pool could take the machine below the throttle's floor
            # and then be stopped by the throttle it had just tripped.
            #
            # The floor is the throttle's own, read from settings rather than chosen here.
            #
            # Available RAM already charges retained parent engines and any predecessor
            # still exiting. Never add their estimated RSS back to this reading. Each
            # worker load rechecks current RAM after its predecessor reports ready.
            floor_ram_gb = float(
                self.settings.get("resources", {}).get("min_free_ram_gb", 3.5)
            )
            by_ram = workers_for_ram(
                ceiling,
                float(snapshot.free_ram_gb),
                floor_ram_gb,
                TTS_WORKER_RAM_GB,
            )
            if by_ram < workers:
                self.log(
                    f"Pool TTS thu còn {by_ram}/{workers} worker: RAM trống "
                    f"{snapshot.free_ram_gb:.1f}\u00a0GB, sàn {floor_ram_gb:.1f}\u00a0GB, "
                    f"mỗi worker ~{TTS_WORKER_RAM_GB:.1f}\u00a0GB."
                )
                workers = by_ram
            if workers < 2:
                # Not latched, unlike the exception path below. Free VRAM is a reading of
                # this instant, and the instant this is taken is a chapter boundary, where
                # the previous chapter's models may not have finished releasing. alpha.44
                # sampled 4,467 MiB once, right after chapter 2 - enough for one worker,
                # not two - and synthesized chapters 3 to 10 serially because of it, about
                # 2,037 seconds. The next chapter deserves to be asked again; a transient
                # shortage is not a broken pool.
                # Nói đúng cái đang thiếu. Bản trước luôn đổ cho VRAM, và từ khi RAM cũng
                # có thể là ràng buộc thì một dòng log sai lý do sẽ gửi người đọc đi tìm
                # nhầm chỗ - đúng chỗ mà chương 007 của lô vá đã làm tôi mất nửa giờ.
                short = "RAM" if by_ram < 2 else "VRAM"
                self.log(
                    f"{short} không đủ cho pool TTS ({ceiling} worker mong muốn): "
                    f"VRAM còn {snapshot.gpu_free_mb} MiB, RAM trống "
                    f"{snapshot.free_ram_gb:.1f}\u00a0GB trên sàn {floor_ram_gb:.1f}\u00a0GB; "
                    "tổng hợp tuần tự chương này."
                )
                return None
            if workers < ceiling:
                self.log(
                    f"Pool TTS thu còn {workers}/{ceiling} worker cho "
                    f"{snapshot.gpu_free_mb} MiB VRAM trống."
                )

            pool = SynthesisPool(self.settings, self.db.path, workers=workers)
            pool.log = self.log
            pool.before_load = self._synthesis_pool_checkpoint
            pool.start()
            workers = pool.workers
            if workers < 2:
                pool.close()
                self.log("TTS_POOL_ADMISSION reason=RAM_changed_during_start fallback=inline")
                return None
        except PoolStartupYield:
            # Startup has terminated/joined its partial lanes before yielding.
            # They are not yet published in self._tts_pool, so release them before
            # entering the ordinary pause loop, including battery pauses.
            self._wait_pause_or_stop()
            return None
        except (PipelineStopped, CriticalResourceStop):
            raise
        except Exception as exc:  # noqa: BLE001
            self._tts_pool_failed = True
            self.log(f"Không dựng được pool TTS song song, chuyển sang tuần tự: {exc!r}")
            self.db.event(
                "warning",
                "TTS_POOL_UNAVAILABLE",
                f"Không dựng được pool TTS song song: {exc!r}",
                {"workers": workers},
            )
            return None
        self._tts_pool = pool
        self.log(f"TTS_POOL_LIFECYCLE action=start reason=prefetch workers={workers}")
        self.log(f"Pool TTS song song: {workers} tiến trình.")
        return pool

    def _synthesis_pool_checkpoint(self) -> None:
        if self.stop_requested():
            raise PipelineStopped("Stop requested")
        if self.pause_requested():
            raise PoolStartupYield

    def _rebalance_synthesis_pool(self) -> bool:
        from .tts_pool import SynthesisPool

        pool = getattr(self, "_tts_pool", None)
        if not isinstance(pool, SynthesisPool):
            return False
        changed = pool.rebalance()
        if pool.workers < 2:
            self._close_synthesis_pool("RAM pressure: use inline TTS")
            changed = True
        return changed

    def _prepare_inline_tts(self, row: Any) -> None:
        from .tts_pool import SynthesisPool

        if (not isinstance(getattr(self, "_tts_pool", None), SynthesisPool)
                or not isinstance(self.tts, TTSCoordinator)):
            return
        profile = self.db.voice_profile(int(row["voice_profile_id"]))
        if self.tts.engine_for_profile(profile).tts is None:
            # A cold parent is not included in the current resident working set.
            # Release the process copies before inline fallback loads its model;
            # never assume the shared 1 GiB scratch reserve can hold another engine.
            self._close_synthesis_pool("reserve RAM for cold inline TTS engine")
        else:
            self._rebalance_synthesis_pool()

    def _release_tts(self, reason: str) -> None:
        self.log(f"TTS_RELEASE reason={reason}")
        self._close_synthesis_pool(reason)
        # Test/third-party coordinators retain the original no-argument surface.
        if isinstance(self.tts, TTSCoordinator):
            self.tts.unload_all(reason=reason)
        else:
            self.tts.unload_all()

    def _prepare_asr_phase(self, verifier: WhisperVerifier, reason: str) -> None:
        from .runtime_overlap import can_keep_tts

        keep = False
        if (self.settings.get("tts", {}).get("retain_candidate_engine", True)
                and not getattr(self, "_tts_asr_residency_failed", False)
                and str(getattr(verifier, "device", "cuda")) in {"cpu", "cuda", "cuda:0"}
                and hasattr(self, "resources")):
            snapshot = self.resources.snapshot(force=True)
            decision = self.resources.decide(snapshot)
            keep = can_keep_tts(
                snapshot, decision, getattr(verifier, "memory_footprint", None),
                float(self.settings.get("resources", {}).get("min_free_ram_gb", 3.5)),
                str(getattr(verifier, "device", "cuda")).startswith("cuda"),
            )
            self.log(f"TTS_RESIDENCY reason={reason} keep={keep} ram_gb={snapshot.free_ram_gb} "
                     f"free_vram_mb={snapshot.gpu_free_mb} governor={decision.reason}")
        if not keep:
            self._release_tts(f"{reason}: memory_unknown_or_insufficient_or_yield")

    def _close_synthesis_pool(self, reason: str = "pipeline_teardown_or_invalidation") -> None:
        pool, self._tts_pool = self._tts_pool, None
        if pool is not None:
            self.log(f"TTS_POOL_LIFECYCLE action=close reason={reason}")
            pool.close()

    def _prefetch_candidate_batch(
        self,
        pairs: list[tuple[Any, Any]],
    ) -> dict[str, dict[str, Any]]:
        """Synthesize a batch of candidate first attempts in parallel, keyed by segment.

        The repair loop was the most expensive phase of a run - 4,707s on alpha.32 against
        2,658s for ordinary synthesis - and the only one that never used the pool. It is
        the same prefetch shape the main path uses: the pool does pure TTS, the committing
        loop stays serial and keeps every database write, and anything it declines is
        synthesized inline.

        The salt is per job, which is the whole difficulty. A candidate's seed salt carries
        its repair round *and* its pronunciation variant, and a batch mixes both - alpha.32
        used locked_spoken 526 times and source_spelling 357. _prefetch_segment_batch sends
        one prefix for the whole batch, and reusing it here would compute the wrong seed for
        most of the jobs; _claim_prefetched_segment would then decline every result and the
        pool would cost its VRAM and return nothing, which reads as "pooling did not help"
        rather than as a bug. Hence the explicit per-candidate salt below.

        Only tts_attempt 0 is offered, for the reason _prefetch_segment_batch gives: a later
        attempt exists because something was wrong. On alpha.32 that still covers 786 of 883
        candidates.
        """
        eligible = [
            (row, candidate)
            for row, candidate in pairs
            if int(candidate["tts_attempt"]) == 0
            and str(candidate["generation_strategy"]) != GENERATION_STRATEGY_SPLIT
            and str(candidate["postprocess_profile"]) == POSTPROCESS_PROFILE_NONE
        ]
        if len(eligible) < TTS_POOL_MIN_BATCH and int(self.settings["tts"].get("segment_batch_size", 1)) == 1:
            return {}
        pool = self._synthesis_pool()
        if pool is None:
            return {}
        jobs = []
        for row, candidate in eligible:
            variant = str(candidate["pronunciation_delivery_variant"])
            jobs.append(
                {
                    "row": {key: row[key] for key in row.keys()},
                    "output": str(candidate["wav_path"]),
                    "seed_salt": self._segment_candidate_seed_salt(
                        int(candidate["repair_round"]), 0, variant
                    ),
                    "kwargs": {
                        # _process_segment_candidate synthesizes with repair_short_utterance
                        # True, and the claim can only check the seed, the file and its
                        # checksum - never the generation parameters. Omitting this here let
                        # a worker build a take under a different frame cap that the loop
                        # would then accept as its own. It has never happened: the flag only
                        # bites when a short utterance also carries
                        # TTS_GENERATION_CEILING_REACHED, which is 0 of 1,604 attempt-0
                        # candidates across alpha.43 to alpha.49. Passed anyway, because
                        # "the two paths agree" is a property worth having by construction
                        # rather than by luck.
                        "repair_short_utterance": True,
                        "delivery_mode": DELIVERY_CLARITY,
                        "pronunciation_delivery_variant": variant,
                    },
                }
            )
        try:
            results = pool.synthesize_many(jobs)
            for result in results:
                for message in result.get("lifecycle", []):
                    self.log(message)
        except (PipelineStopped, CriticalResourceStop):
            raise
        except Exception as exc:  # noqa: BLE001
            self._tts_pool_failed = True
            self._assembly_disabled = True
            self._finish_chapter_assembly()
            self._close_synthesis_pool("lost_worker_or_pool_failure")
            self.log(f"Pool TTS song song hỏng khi sinh candidate, chuyển sang tuần tự: {exc!r}")
            self.db.event(
                "warning",
                "TTS_POOL_FAILED",
                f"Pool TTS song song hỏng giữa chừng khi sinh candidate: {exc!r}",
                {"segments": len(jobs)},
            )
            return {}
        return {
            str(item["stable_id"]): item
            for item in results
            if item.get("stable_id") and not item.get("error")
        }

    def _prefetch_segment_batch(
        self,
        rows: list[Any],
        *,
        seed_salt_prefix: str,
        repair_short_utterance: bool,
        delivery_mode: str,
    ) -> dict[str, dict[str, Any]]:
        """Synthesize a batch of first attempts in parallel, keyed by segment.

        Only attempt 0 is prefetched. A later attempt exists because something was wrong
        with the audio, and deciding what to do about that is the committing loop's job -
        speculating on it here would mean generating audio for a repair strategy nobody has
        chosen yet.
        """
        if len(rows) < TTS_POOL_MIN_BATCH and int(self.settings["tts"].get("segment_batch_size", 1)) == 1:
            # Spawning three workers to share two segments buys nothing and holds
            # three times the VRAM; see TTS_POOL_MIN_BATCH.
            return {}
        pool = self._synthesis_pool()
        if pool is None:
            return {}
        jobs = [
            {
                "row": {key: row[key] for key in row.keys()},
                "output": str(self._chunk_path(row)),
                "seed_salt": f"{seed_salt_prefix}_0",
                "kwargs": {
                    "repair_short_utterance": repair_short_utterance,
                    "delivery_mode": delivery_mode,
                },
            }
            for row in rows
        ]
        try:
            results = pool.synthesize_many(jobs)
            for result in results:
                for message in result.get("lifecycle", []):
                    self.log(message)
        except (PipelineStopped, CriticalResourceStop):
            raise
        except Exception as exc:  # noqa: BLE001
            # A broken pool must not break the book. Drop it, record why, and let the
            # committing loop synthesize this batch inline as it always could.
            self._tts_pool_failed = True
            self._assembly_disabled = True
            self._finish_chapter_assembly()
            self._close_synthesis_pool("lost_worker_or_pool_failure")
            self.log(f"Pool TTS song song hỏng, chuyển sang tuần tự: {exc!r}")
            self.db.event(
                "warning",
                "TTS_POOL_FAILED",
                f"Pool TTS song song hỏng giữa chừng: {exc!r}",
                {"segments": len(jobs)},
            )
            return {}
        return {
            str(item["stable_id"]): item
            for item in results
            if item.get("stable_id") and not item.get("error")
        }

    def _claim_prefetched_segment(
        self,
        prefetched: dict[str, Any] | None,
        row: Any,
        output: Path,
        seed_salt: str,
    ) -> tuple[str, dict[str, Any], int] | None:
        """Accept a worker's synthesis for this attempt, or decline and let it be redone.

        Every reason to decline is a silent-corruption risk rather than a slow path, so each
        is checked instead of assumed: a result belonging to a different segment, a seed that
        is not the one this attempt would have used, a missing file, or a file whose contents
        do not match the checksum the worker reported. Declining costs one regeneration;
        accepting a mismatched result would commit audio the ledger describes wrongly.
        """
        if not prefetched or prefetched.get("error"):
            return None
        if str(prefetched.get("stable_id") or "") != str(row["stable_id"]):
            return None
        seed = int(prefetched.get("seed", -1))
        if seed != int(self.tts.generation_seed(row, seed_salt)):
            return None
        checksum = str(prefetched.get("checksum") or "")
        metrics = prefetched.get("metrics")
        if not checksum or not isinstance(metrics, dict):
            return None
        if not output.is_file() or sha256_file(output) != checksum:
            return None
        return checksum, dict(metrics), seed

    def _process_single_segment(
        self,
        row: Any,
        chapter: Any,
        seed_salt_prefix: str = "primary",
        *,
        repair_short_utterance: bool = False,
        delivery_mode: str = DELIVERY_PRIMARY,
        asr_repair_round: int | None = None,
        prefetched: dict[str, Any] | None = None,
    ) -> None:
        # One ledger for the whole call: a crash, a stop or a memory shortage anywhere in it
        # resumes by replaying the call, so the book gets the take the unbroken run gets.
        session = self._begin_take_session(row, dict(
            seed_salt_prefix=seed_salt_prefix, repair_short_utterance=bool(repair_short_utterance),
            delivery_mode=delivery_mode, asr_repair_round=asr_repair_round,
        ))
        selected = self._resume_word_break_retry(
            row, seed_salt_prefix=seed_salt_prefix, delivery_mode=delivery_mode, asr_repair_round=asr_repair_round,
        )
        if selected is not None:
            try:
                self._require_high_quality_take(selected)
                self._accept_retained_take(row, None)
                self._finish_accepted_take(row, selected)
                self._close_take_session(row, session)
                return
            except (PipelineStopped, CriticalResourceStop):
                raise
            except Exception as exc:  # noqa: BLE001
                # The attempts below replay to this same refusal, then go on as the unbroken run did.
                self._raise_non_quality_failure(exc)
                self.log(f"TTS segment {row['stable_id']} chưa đạt khi resume: {exc}")
        base_output = self._chunk_path(row)
        output = base_output
        last_error = ""
        retries = int(self.settings["tts"]["max_retries"])
        for attempt in range(retries):
            self._wait_pause_or_stop()
            synthesized = False
            try:
                seed_salt = f"{seed_salt_prefix}_{attempt}"
                # Mỗi lần thử ghi file riêng: crash không được ghi đè bản đang có trong sổ.
                output = self._session_attempt_path(row, session, seed_salt, base_output.with_name(
                    base_output.stem + f".{seed_salt}.{time.time_ns()}.wav"))
                self.db.mark_generating(
                    int(row["id"]),
                    self.tts.generation_seed(row, seed_salt),
                    delivery_mode=delivery_mode,
                    repair_round=asr_repair_round,
                    policy_hash=self.quality_policy_hash,
                )

                def synthesize(attempt: int = attempt, seed_salt: str = seed_salt,
                               output: Path = output) -> tuple[Path, str, dict[str, Any], int]:
                    claimed = self._claim_prefetched_segment(
                        prefetched if attempt == 0 else None,
                        row,
                        base_output,
                        seed_salt,
                    )
                    if claimed is not None:
                        return (base_output, *claimed)
                    self._prepare_inline_tts(row)
                    return (output, *self.tts.synthesize_atomic(
                        row,
                        output,
                        seed_salt=seed_salt,
                        repair_short_utterance=repair_short_utterance,
                        delivery_mode=delivery_mode,
                        # This take session ranks a refused take and cleans it up when it closes.
                        **({"keep_rejected": True} if self._accepts_keyword(
                            self.tts.synthesize_atomic, "keep_rejected") else {}),
                    ))

                output, checksum, metrics, seed = self._session_synthesis(row, session, seed_salt, synthesize)
                synthesized = True
                metrics["tts_delivery_mode"] = delivery_mode
                if asr_repair_round is not None:
                    metrics[ASR_CLARITY_REPAIR_ROUND_METRIC] = int(asr_repair_round)
                self._keep_usable_take(row, output, checksum, metrics, seed)
                self._retry_word_break_once(
                    row, checksum, metrics, seed,
                    context=self._word_break_context(metrics, seed_salt_prefix, repair_short_utterance,
                                                     delivery_mode, asr_repair_round),
                )
                checked = checksum
                if (metrics.get("word_break_gate") or {}).get("fired"):
                    current = self.db.get_segment(int(row["id"]))
                    metrics = json.loads(str(current["signal_json"]))
                    checked = str(current["wav_sha256"])
                self._require_high_quality_take(metrics)
                self._accept_retained_take(row, checked)
                self._finish_accepted_take(row, metrics)
                self._close_take_session(row, session)
                return
            except (PipelineStopped, CriticalResourceStop):
                raise
            except Exception as exc:  # noqa: BLE001
                self._raise_non_quality_failure(exc)
                if not synthesized:
                    # Only a refusal from synthesis itself; a take the later checks refused
                    # was already ranked as what it is, not as a signal refusal.
                    self._retain_rejected_output(row, output, exc, seed_salt, delivery_mode, asr_repair_round)
                last_error = str(exc)
                if isinstance(exc, AudioQualityError):
                    self.log(
                        f"TTS segment {row['stable_id']} chưa đạt lần {attempt + 1}/{retries}; "
                        f"đang tạo lại: {last_error}"
                    )
                else:
                    self.log(
                        f"TTS segment {row['stable_id']} lỗi lần {attempt + 1}/{retries}: {last_error}"
                    )
                time.sleep(min(8, 2 ** attempt))

        spoken_text = self.tts.spoken_text(row)
        if is_short_utterance(spoken_text):
            last_error = f"{last_error}; split=short utterance is not splittable"
            self.log(
                f"TTS segment {row['stable_id']} đã lỗi {retries}/{retries}; "
                "không chia câu cảm thán ngắn vì sẽ làm sai nội dung."
            )
        else:
            self.log(
                f"TTS segment {row['stable_id']} đã lỗi {retries}/{retries}; "
                "đang thử chia nhỏ để cứu."
            )
            try:
                split_strategy = SENTENCE_SPLIT_STRATEGY
                _split_parts, split_max_chars = split_text_for_strategy(
                    spoken_text,
                    split_strategy,
                )
                split_seed_salt = f"{seed_salt_prefix}_split"
                output = self._session_attempt_path(row, session, split_seed_salt, base_output.with_name(
                    base_output.stem + f".{split_seed_salt}.{time.time_ns()}.wav"))
                split_seed = self.tts.generation_seed(row, split_seed_salt)
                self.db.mark_generating(
                    int(row["id"]),
                    split_seed,
                    delivery_mode=delivery_mode,
                    repair_round=asr_repair_round,
                    policy_hash=self.quality_policy_hash,
                )
                def synthesize_split():
                    split_provenance = self._synthesize_split(
                        row, output, delivery_mode=delivery_mode,
                        seed_salt_prefix=split_seed_salt, split_strategy=split_strategy,
                    ) or []
                    valid, metrics, reason = inspect_wav(
                        output,
                        spoken_text,
                        self.settings,
                        segment=row,
                    )
                    if not valid:
                        raise AudioQualityError(reason)
                    metrics["tts_delivery_mode"] = delivery_mode
                    if asr_repair_round is not None:
                        metrics[ASR_CLARITY_REPAIR_ROUND_METRIC] = int(asr_repair_round)
                    metrics["spoken_text_sha256"] = hashlib.sha256(
                        spoken_text.encode("utf-8")
                    ).hexdigest()
                    metrics["split_checkpoint_seed"] = split_seed
                    metrics["split_seed_salt_prefix"] = split_seed_salt
                    metrics[SPLIT_STRATEGY_FIELD] = split_strategy
                    metrics[SPLIT_MAX_CHARS_FIELD] = split_max_chars
                    metrics["split_parts"] = split_provenance
                    if split_provenance:
                        first_part = split_provenance[0]
                        metrics["voice_profile_id"] = first_part.get("voice_profile_id")
                        metrics[GENERATION_CEILING_METRIC] = float(
                            any(part.get(GENERATION_CEILING_METRIC) for part in split_provenance)
                        )
                        metrics[GENERATION_ENDPOINT_ACTIVE_METRIC] = float(
                            any(
                                part.get(GENERATION_CEILING_METRIC)
                                and part.get(GENERATION_ENDPOINT_ACTIVE_METRIC)
                                for part in split_provenance
                            )
                        )
                    checksum = sha256_file(output)
                    return output, checksum, metrics, split_seed

                output, checksum, metrics, split_seed = self._session_synthesis(
                    row, session, split_seed_salt, synthesize_split,
                )
                self._keep_usable_take(row, output, checksum, metrics, split_seed)
                if self.settings.get("quality_profile") == "high_quality" and (
                    metrics.get("pace_outlier") or float(metrics.get(REPEATED_UTTERANCE_METRIC, 0.0) or 0.0) > REPEATED_UTTERANCE_THRESHOLD
                ):
                    raise AudioQualityError("split take still requires quality review")
                self._accept_retained_take(row, checksum)
                self._reset_tts_failure_streak()
                self._close_take_session(row, session)
                self.log(f"Đã cứu TTS segment {row['stable_id']} bằng cách chia nhỏ.")
                return
            except (PipelineStopped, CriticalResourceStop):
                raise
            except Exception as exc:  # noqa: BLE001
                self._raise_non_quality_failure(exc)
                # Nothing from a failed split is kept: a part is not the line, and the merged
                # take failed the whole-line gate. The take retained above stays.
                last_error = f"{last_error}; split={exc}"

        if self._keep_edge_rejected_take(row, chapter, last_error):
            self._close_take_session(row, session)
            return
        self.db.mark_failed(int(row["id"]), last_error, warning_code=self._exhausted_warning_code(row))
        self._close_take_session(row, session)
        self.log(f"TTS segment {row['stable_id']} thất bại hoàn toàn: {last_error}")
        self.db.event(
            "error",
            "SEGMENT_TTS_FAILED",
            f"Segment {row['stable_id']} failed after all non-silent strategies",
            {"error": last_error, "chapter": str(chapter["title"]), "text": str(row["text"])},
        )
        retained = self.db.get_segment(int(row["id"]))
        if retained["wav_path"] and retained["wav_sha256"]:
            # Còn lời đọc để ghép và nghe lại: không mở cầu dao vì một cờ chất lượng mềm.
            self._reset_tts_failure_streak()
            return
        failure_streak = self._record_tts_failure(last_error)
        failure_limit = int(self.settings["tts"].get("fatal_failure_streak", 3))
        if failure_streak >= failure_limit:
            raise RuntimeError(
                f"TTS circuit breaker opened after {failure_limit} identical failures: {last_error}"
            )

    def _has_real_audio(self, row: Any) -> bool:
        try:
            path = self._book_file(row["wav_path"])
            audio, rate = sf.read(path, dtype="float32", always_2d=True)
            return bool(audio.size and rate > 0 and np.isfinite(audio).all() and np.any(audio)
                        and row["wav_sha256"] and sha256_file(path) == row["wav_sha256"])
        except (OSError, RuntimeError, ValueError):
            return False

    @staticmethod
    def _signal_rejection_tier(metrics: dict[str, Any]) -> int:
        """0 passed the signal gate, 1 refused only at an edge, 2 clipped or refused for a reason unknown."""
        if not metrics.get("signal_rejected"):
            return 0
        return 1 if metrics.get("rejection_class") == SIGNAL_REJECTION_CLASS_EDGE else 2

    @staticmethod
    def _high_quality_refusal(metrics: dict[str, Any]) -> bool:
        """What `_require_high_quality_take` refuses: a pace outlier or a doubled reading."""
        repeated = float(metrics.get(REPEATED_UTTERANCE_METRIC, 0.0) or 0.0)
        return bool(metrics.get("pace_outlier")) or repeated > REPEATED_UTTERANCE_THRESHOLD

    def _take_rank(self, metrics: dict[str, Any], *, qa_failed: bool = False) -> tuple[int, int, int, float, float, float]:
        """`_usable_take_rank` under this book's quality profile."""
        return self._usable_take_rank(metrics, qa_failed=qa_failed,
                                      high_quality=self.settings.get("quality_profile") == "high_quality")

    @staticmethod
    def _usable_take_rank(metrics: dict[str, Any], *, qa_failed: bool = False,
                          high_quality: bool = False) -> tuple[int, int, int, float, float, float]:
        """Signal pass first, as a tier of its own; then fewer known flags, less repetition; ties keep the earlier take.

        The tier comes before every flag because a refused take's soft measurements say nothing
        about the refusal: a pass with a pace or word-break flag still beats any refused take.
        Under high_quality what that profile's gate refuses (`_require_high_quality_take`) is
        the next tier: a take the gate accepts always beats one it refuses, so the kept take is
        never one the gate then fails while an acceptable take is thrown away.
        """
        repeated = float(metrics.get(REPEATED_UTTERANCE_METRIC, 0.0) or 0.0)
        tier = BookPipeline._signal_rejection_tier(metrics)
        hq_refused = int(high_quality and BookPipeline._high_quality_refusal(metrics))
        flags = sum(bool(metrics.get(key)) for key in (
            "pace_outlier",  GENERATION_CEILING_METRIC,
        )) + int(repeated > REPEATED_UTTERANCE_THRESHOLD) + int(qa_failed)
        gate = metrics.get("word_break_gate") or {}
        inconclusive = gate.get("status") == "inconclusive"
        flags += int(bool(gate.get("fired")) or inconclusive)
        if inconclusive:
            return tier, hq_refused, flags, repeated, float("inf"), float("inf")
        if not gate.get("fired"):
            return tier, hq_refused, flags, repeated, 0., 0.
        # Only flagged boundaries: a long natural closure elsewhere says nothing about this take's breaks.
        flagged_gaps = [float(item["gap_ms"]) for item in gate.get("boundaries") or () if item.get("flagged")]
        return tier, hq_refused, flags, repeated, float(gate.get("flagged_words", 0)), max(flagged_gaps, default=0.)

    def _require_high_quality_take(self, metrics: dict[str, Any]) -> None:
        if self.settings.get("quality_profile") != "high_quality":
            return
        retry_reasons = []
        if metrics.get("pace_outlier"):
            retry_reasons.append(
                f"speech pace {metrics.get('chars_per_second', 0.0):.2f} chars/s"
            )
        # A doubled reading is regenerated rather than reported: the next
        # attempt has a different seed and the engine does not usually repeat
        # twice running. Asking a person to listen would be the wrong gate -
        # there is nothing for them to decide, the take is simply wrong.
        repeated = float(metrics.get(REPEATED_UTTERANCE_METRIC, 0.0) or 0.0)
        if repeated > REPEATED_UTTERANCE_THRESHOLD:
            retry_reasons.append(
                f"đọc lặp nội dung (giống hai nửa {repeated:.2f} > "
                f"{REPEATED_UTTERANCE_THRESHOLD})"
            )
        if retry_reasons:
            raise AudioQualityError(
                "high-quality TTS retry required: " + "; ".join(retry_reasons)
            )

    def _finish_accepted_take(self, row: Any, metrics: dict[str, Any]) -> None:
        self._reset_tts_failure_streak()
        if metrics.get("pace_outlier"):
            self.log(
                f"TTS segment {row['stable_id']} lệch tốc độ mục tiêu "
                f"({metrics['chars_per_second']:.2f} chars/s) nhưng vẫn trong giới hạn an toàn; "
                "chuyển sang Whisper kiểm tra."
            )
        if metrics.get(GENERATION_CEILING_METRIC):
            self.log(
                f"TTS segment {row['stable_id']} dùng hết ngân sách frame; "
                "giữ waveform để kiểm tra tín hiệu và Whisper thay vì tự kết luận audio sai."
            )

    def _word_break_candidate_key(self, row: Any, metrics: dict[str, Any]) -> str:
        identity = [int(row["id"]), self.quality_policy_hash, metrics.get("spoken_text_sha256"),
                    metrics.get("voice_profile_id"), int(_segment_value(row, "listener_retakes", 0) or 0)]
        return "word_break_retry:" + hashlib.sha256(json.dumps(identity).encode()).hexdigest()

    @staticmethod
    def _word_break_context(metrics: dict[str, Any], seed_salt_prefix: str, repair_short_utterance: bool,
                            delivery_mode: str, asr_repair_round: int | None) -> dict[str, Any]:
        return dict(seed_salt_prefix=seed_salt_prefix, repair_short_utterance=bool(repair_short_utterance),
                    delivery_mode=delivery_mode, asr_repair_round=asr_repair_round,
                    pronunciation_delivery_variant=metrics.get("pronunciation_delivery_variant", PRONUNCIATION_DELIVERY_LOCKED))

    def _note_word_break_gate(self, gate: dict[str, Any]) -> None:
        if gate.get("reason") != WORD_BREAK_ALIGNER_MISSING or self._word_break_aligner_reported:
            return
        self._word_break_aligner_reported = True
        message = "Máy này thiếu thước căn chỉnh từ, nên cổng ngắt trong từ không đo được và không sinh lại câu nào."
        self.log(message)
        self.db.event("warning", "WORD_BREAK_ALIGNER_MISSING", message)

    def _without_memory_pressure(self, where: str, synthesize: Callable[[], Any]) -> Any:
        """Run one synthesis; another program's memory may delay it but never change its seed.

        Every synthesis path goes through here, so an out-of-memory error reruns the same
        take instead of moving on to the next seed: which take a book gets must not depend
        on what else the machine was doing. The budget is separate from the quality
        attempts; when it runs out the run stops at a checkpoint and the next run replays
        this same seed.
        """
        failures = 0
        while True:
            try:
                return synthesize()
            except (PipelineStopped, CriticalResourceStop):
                raise
            except Exception as exc:  # noqa: BLE001
                if _is_fatal_synthesis_error(exc):
                    raise CriticalResourceStop(f"Fatal synthesis failure when {where}: {exc}") from exc
                if not _is_memory_pressure(exc):
                    raise
                failures += 1
                if failures < TTS_MEMORY_RECOVERY_ATTEMPTS and self._recover_from_memory_pressure(where, str(exc)):
                    continue
                raise CriticalResourceStop(f"Hết bộ nhớ kéo dài khi {where}: {exc}") from exc

    def _through_machine_faults(self, where: str, synthesize: Callable[[], Any]) -> Any:
        """Run one synthesis; the machine's state may delay it but never spend an attempt.

        Explicit audio refusals judge the take. Wrapped engine refusals retry the same seed
        first. Machine failures retry without spending a quality attempt; programming errors,
        unsafe paths and unclassified exceptions stop at the checkpoint without a verdict.
        """
        failures = 0
        while True:
            try:
                return self._without_memory_pressure(where, synthesize)
            except (PipelineStopped, CriticalResourceStop):
                raise
            except Exception as exc:  # noqa: BLE001
                if _is_fatal_synthesis_error(exc):
                    raise CriticalResourceStop(f"Fatal synthesis failure when {where}: {exc}") from exc
                if (isinstance(exc, AudioQualityError) and exc.__cause__ is None
                        and not _is_machine_fault(exc)):
                    raise
                failures += 1
                if failures < WORD_BREAK_RETRY_ENVIRONMENT_ATTEMPTS:
                    time.sleep(min(8, 2**failures))
                    continue
                if _is_machine_fault(exc):
                    # The machine's state never spends this seed: the reservation stays open.
                    raise CriticalResourceStop(f"Không {where} được vì môi trường máy: {exc}") from exc
                raise AudioQualityError(str(exc)) from exc

    def _take_session_key(self, row: Any) -> str:
        return f"{TAKE_SESSION_KIND}:{int(row['id'])}"

    def _take_session_identity(self, row: Any) -> dict[str, Any]:
        spoken, _ = self._spoken_text_with_pronunciation_variant(row, PRONUNCIATION_DELIVERY_LOCKED)
        return dict(policy_hash=self.quality_policy_hash, spoken_text_sha256=hashlib.sha256(spoken.encode()).hexdigest(),
                    voice_profile_id=int(self.tts.locked_voice_provenance(row)["voice_profile_id"]),
                    listener_retakes=int(_segment_value(row, "listener_retakes", 0) or 0))

    def _owed_take_session(self, row: Any) -> dict[str, Any] | None:
        """The synthesis call a dead or stopped process left open on this segment, if any.

        Recovery files its retained take as failed + quality_pending, which the chapter loop
        would otherwise keep: the book would have a take the unbroken run went on to check,
        retry or accept. The call is owed a replay instead, wherever it stopped.
        """
        artifact = self.db.artifact_by_key(self._take_session_key(row))
        if artifact is None:
            return None
        session = json.loads(str(artifact["metadata_json"]))
        if session["state"] != "open" or session["identity"] != self._take_session_identity(row):
            # Source, voice or listener edits make it another book's call, not this one's.
            return None
        return session

    def _write_take_session(self, row: Any, session: dict[str, Any]) -> None:
        self.db.register_artifact(artifact_key=self._take_session_key(row), kind=TAKE_SESSION_KIND,
                                  path=self._chunk_path(row), sha256=None, verified=False, metadata=session)

    def _begin_take_session(self, row: Any, call: dict[str, Any]) -> dict[str, Any]:
        owed = self._owed_take_session(row)
        if owed is not None and owed["call"] == call:
            # Back to where the call started, then the same steps: takes it already made
            # are read from the ledger, the one it was making is synthesized again.
            self.db.restore_segment_take(int(row["id"]), owed["snapshot"])
            self.log(f"Làm tiếp lượt tổng hợp dở của {row['stable_id']} từ đầu, theo sổ các lần thử.")
            return owed
        session = dict(state="open", call=call, identity=self._take_session_identity(row),
                       snapshot=self.db.segment_take_snapshot(int(row["id"])), attempts={})
        self._write_take_session(row, session)
        return session

    def _close_take_session(self, row: Any, session: dict[str, Any]) -> None:
        current = self.db.get_segment(int(row["id"]))
        kept = self._optional_book_file(current["wav_path"]) if current["wav_path"] else None
        kept = kept.resolve() if kept is not None else None
        losers: set[Path] = set()
        for record in session["attempts"].values():
            values = [record.get("path"), record.get("rejected_path"), (record.get("rejected") or {}).get("path")]
            for value in filter(None, values):
                path = self._optional_book_file(value)
                if path is not None:
                    losers.add(path.resolve())
            if record.get("path"):
                path = self._optional_book_file(record["path"])
                if path is not None:
                    rejected = self._optional_book_file(rejected_take_path(path))
                    if rejected is not None:
                        losers.add(rejected.resolve())
        referenced = set()
        if losers:
            paths = tuple(map(str, losers))
            placeholders = ",".join("?" for _ in paths)
            # Do not resolve every artifact path in the whole book for every line.
            with self.db.connect() as conn:
                referenced = {path.resolve() for item in conn.execute(
                    f"SELECT path FROM artifacts WHERE path IN ({placeholders}) "
                    f"UNION SELECT wav_path FROM segment_candidates WHERE wav_path IN ({placeholders}) "
                    f"UNION SELECT wav_path FROM segments WHERE wav_path IN ({placeholders})",
                    paths * 3,
                ) if (path := self._optional_book_file(item[0])) is not None}
        session.update(state="closed", snapshot=None, attempts={})
        self._write_take_session(row, session)
        # Closed first: a closed call never replays, so its losing takes are nobody's evidence.
        for path in losers - {kept} - referenced:
            try:
                path.unlink(missing_ok=True)
            except OSError as exc:
                self.log(f"Không dọn được bản thử thua {path.name}: {exc}")

    def _session_attempt_path(self, row: Any, session: dict[str, Any], seed_salt: str, fresh: Path) -> Path:
        """Reserve this attempt's file and seed before synthesizing, so a replay writes the same file."""
        record = session["attempts"].get(seed_salt)
        if record is not None:
            path = self._optional_book_file(record["path"])
            if path is not None:
                return path
        fresh = self._book_file(fresh)
        session["attempts"][seed_salt] = dict(path=str(fresh), seed=int(self.tts.generation_seed(row, seed_salt)))
        self._write_take_session(row, session)
        return fresh

    def _session_synthesis(self, row: Any, session: dict[str, Any], seed_salt: str,
                           synthesize: Callable[[], tuple[Path, str, dict[str, Any], int]],
                           ) -> tuple[Path, str, dict[str, Any], int]:
        """One attempt's take: from the ledger when this call already made it, else synthesized."""
        record = session["attempts"][seed_salt]
        rejected = record.get("rejected")
        if rejected is not None:
            path = self._optional_book_file(rejected["path"])
            if path is not None and path.is_file() and sha256_file(path) == rejected["sha256"]:
                # A refused take the ledger kept: replay the refusal with its audio.
                replay = SignalRejectedTake(
                    record["error"], code=rejected["code"], rejection_class=rejected["class"], path=path,
                    checksum=rejected["sha256"], metrics=copy.deepcopy(rejected["metrics"]))
                replay.seed = int(rejected["seed"])
                raise replay
            # The kept copy is gone: synthesize the same seed again.
            for key in ("error", "quality", "rejected", "rejected_path"):
                record.pop(key, None)
        if "error" in record:
            # The engine's verdict on this seed is part of the book, like its audio.
            error_type = AudioQualityError if record["quality"] else RuntimeError
            raise error_type(record["error"])
        if "sha256" in record:
            path = self._optional_book_file(record["path"])
            if path is not None and path.is_file() and sha256_file(path) == record["sha256"]:
                return path, record["sha256"], copy.deepcopy(record["metrics"]), int(record["seed"])
        try:
            output, checksum, metrics, seed = self._through_machine_faults(f"tổng hợp {row['stable_id']}", synthesize)
            output = self._book_file(output)
        except (PipelineStopped, CriticalResourceStop):
            raise
        except AudioQualityError as exc:
            self._raise_non_quality_failure(exc)
            record.update(error=str(exc), quality=True)
            if isinstance(exc, SignalRejectedTake):
                path = self._optional_book_file(exc.path)
                if path is not None:
                    record.update(rejected_path=str(exc.path), rejected=dict(
                        path=str(exc.path), sha256=exc.checksum, metrics=copy.deepcopy(exc.metrics),
                        seed=int(exc.seed if exc.seed is not None else self.tts.generation_seed(row, seed_salt)),
                        code=exc.code, **{"class": exc.rejection_class}))
            self._write_take_session(row, session)
            raise
        record.update(path=str(output), sha256=checksum, metrics=copy.deepcopy(metrics), seed=int(seed))
        self._write_take_session(row, session)
        return output, checksum, metrics, seed

    def _word_break_retake(self, row: Any, path: Path, metadata: dict[str, Any]) -> tuple[str, dict[str, Any], int]:
        """Synthesize the reserved seed; what the machine does to it must not change the book."""
        context = metadata["context"]
        # Memory shortages and machine faults are ridden out by the same rule as every other take.
        return self._through_machine_faults(
            f"sinh lại {row['stable_id']}",
            lambda: self._synthesize_atomic_with_pronunciation_variant(
                row, path, pronunciation_delivery_variant=context["pronunciation_delivery_variant"],
                seed_salt=metadata["seed_salt"], repair_short_utterance=context["repair_short_utterance"],
                delivery_mode=context["delivery_mode"],
            ),
        )

    def _settle_word_break_retry(self, row: Any, key: str) -> dict[str, Any]:
        """Bring one reservation to its terminal state, by the same code from any entry point."""
        artifact = self.db.artifact_by_key(key)
        metadata = json.loads(str(artifact["metadata_json"]))
        path = self._book_file(artifact["path"])
        if metadata["state"] == "complete" and not (path.is_file() and sha256_file(path) == artifact["sha256"]):
            metadata = self.db.reopen_word_break_retry(key)
        if metadata["state"] != "reserved":
            return metadata
        context = metadata["context"]
        source = metadata["source_metrics"]
        summary: dict[str, Any] = dict(retry_count=1, triggered=True, before=metadata["before"], candidate_key=key)
        try:
            checksum, measured, retry_seed = self._word_break_retake(row, path, metadata)
            if retry_seed != metadata["generation_seed"] or retry_seed == metadata["source_seed"]:
                raise AudioQualityError("word-break retry did not use its reserved new seed")
            for field in ("spoken_text_sha256", "voice_profile_id", "pronunciation_delivery_variant"):
                if measured.get(field) != source.get(field):
                    raise AudioQualityError("word-break retry changed engine input provenance: " + field)
            self._require_audible_take(path, checksum)
        except AudioQualityError as exc:
            self._raise_non_quality_failure(exc)
            if isinstance(exc, SignalRejectedTake):
                # The retry ledger records failure, never this refused audio.
                rejected = self._optional_book_file(exc.path)
                if rejected is not None:
                    rejected.unlink(missing_ok=True)
            summary.update(retry_state="failed", error=str(exc))
            self.log(f"Sinh lại vì ngắt trong từ {row['stable_id']} chưa đạt: {exc}")
            self.db.finish_word_break_retry(key, result=dict(summary=summary))
        else:
            measured["tts_delivery_mode"] = context["delivery_mode"]
            if context["asr_repair_round"] is not None:
                measured[ASR_CLARITY_REPAIR_ROUND_METRIC] = int(context["asr_repair_round"])
            summary.update(retry_state="complete", retry_seed=retry_seed,
                           after=json.loads(json.dumps(measured.get("word_break_gate"))))
            measured["word_break_gate"].update(summary)
            self.db.finish_word_break_retry(key, checksum=checksum, result=dict(summary=summary, metrics=measured))
        return json.loads(str(self.db.artifact_by_key(key)["metadata_json"]))

    def _apply_word_break_retry(self, row: Any, key: str) -> dict[str, Any]:
        metadata = self._settle_word_break_retry(row, key)
        if metadata["state"] == "complete":
            artifact = self.db.artifact_by_key(key)
            self._keep_usable_take(row, self._book_file(artifact["path"]), str(artifact["sha256"]),
                                   metadata["result"]["metrics"], int(metadata["generation_seed"]))
        current = self.db.get_segment(int(row["id"]))
        self.db.annotate_word_break_retry(int(row["id"]), str(current["wav_sha256"]), metadata["result"]["summary"])
        return metadata

    def _resume_word_break_retry(self, row: Any, *, seed_salt_prefix: str = "primary",
                                 delivery_mode: str = DELIVERY_PRIMARY,
                                 asr_repair_round: int | None = None) -> dict[str, Any] | None:
        """The retained take's metrics when this call's retry is already decided, else None."""
        current = self.db.get_segment(int(row["id"]))
        if not self._has_real_audio(current):
            return None
        signal = json.loads(str(current["signal_json"] or "{}"))
        gate = signal.get("word_break_gate") or {}
        if not gate.get("retry_count"):
            return None
        # Source/voice edits and explicit listener retakes get another identity.
        spoken, _ = self._spoken_text_with_pronunciation_variant(row, PRONUNCIATION_DELIVERY_LOCKED)
        if signal.get("spoken_text_sha256") != hashlib.sha256(spoken.encode()).hexdigest():
            return None
        if int(signal.get("voice_profile_id", -1)) != int(self.tts.locked_voice_provenance(row)["voice_profile_id"]):
            return None
        key = self._word_break_candidate_key(row, signal)
        artifact = self.db.artifact_by_key(key)
        if artifact is None:
            return None
        metadata = json.loads(str(artifact["metadata_json"]))
        if metadata.get("parent_candidate_id") is not None:
            # ASR candidates must still pass their own beam/greedy/perceptual
            # promotion transaction. This ledger only owns their retry budget.
            return None
        self._apply_word_break_retry(row, key)
        context = metadata["context"]
        if (context["seed_salt_prefix"], context["delivery_mode"], context["asr_repair_round"]) != (
                seed_salt_prefix, delivery_mode, asr_repair_round):
            # A later repair of this segment, not the call that spent the retry: it still synthesizes.
            return None
        return json.loads(str(self.db.get_segment(int(row["id"]))["signal_json"]))

    def _retry_word_break_once(self, row: Any, checksum: str, metrics: dict[str, Any], seed: int, *,
                               context: dict[str, Any]) -> None:
        gate = metrics.get("word_break_gate") or {}
        self._note_word_break_gate(gate)
        if not gate.get("fired"):
            return
        current = self.db.get_segment(int(row["id"]))
        # The existing selector may already be retaining a cleaner take.
        if str(current["wav_sha256"]) != checksum:
            return
        key = self._word_break_candidate_key(row, metrics)
        artifact = self.db.artifact_by_key(key)
        if artifact is None:
            self._allocate_segment_candidate(row, 0, 1, word_break_source=(checksum, metrics, seed, context))
        else:
            metadata = json.loads(str(artifact["metadata_json"]))
            # Only the take that reserved the retry may finish it; any other finds the budget spent.
            if metadata.get("parent_candidate_id") is not None or int(metadata["source_seed"]) != int(seed):
                return
        self._apply_word_break_retry(row, key)

    def _select_candidate_word_break_take(self, row: Any, candidate: Any, output: Path, checksum: str,
                                          metrics: dict[str, Any], seed: int, *,
                                          repair_short_utterance: bool) -> tuple[Path, str, dict[str, Any], int]:
        """The candidate's take after its one retry, ranked as the single-take path ranks them."""
        gate = metrics.get("word_break_gate") or {}
        self._note_word_break_gate(gate)
        if not gate.get("fired"):
            return output, checksum, metrics, seed
        key = self._word_break_candidate_key(row, metrics)
        artifact = self.db.artifact_by_key(key)
        if artifact is None:
            self._allocate_segment_candidate(row, 0, 1, word_break_parent=candidate, word_break_source=(
                checksum, metrics, seed,
                self._word_break_context(metrics, "candidate", repair_short_utterance, DELIVERY_CLARITY, None),
            ))
        else:
            metadata = json.loads(str(artifact["metadata_json"]))
            if metadata.get("parent_candidate_id") != int(candidate["id"]) or int(metadata["source_seed"]) != int(seed):
                return output, checksum, metrics, seed
        metadata = self._settle_word_break_retry(row, key)
        if metadata["state"] == "complete":
            retry = metadata["result"]["metrics"]
            if self._take_rank(retry) < self._take_rank(metrics):
                artifact = self.db.artifact_by_key(key)
                return self._book_file(artifact["path"]), str(artifact["sha256"]), retry, int(metadata["generation_seed"])
        metrics["word_break_gate"].update(metadata["result"]["summary"])
        return output, checksum, metrics, seed

    def _restarted_candidate_word_break_winner(self, row: Any, candidate: Any) -> tuple[Path, str, dict[str, Any]] | None:
        key = self._word_break_candidate_key(row, dict(
            spoken_text_sha256=candidate["expected_spoken_text_sha256"],
            voice_profile_id=int(candidate["expected_voice_profile_id"]),
        ))
        artifact = self.db.artifact_by_key(key)
        if artifact is None:
            return None
        metadata = json.loads(str(artifact["metadata_json"]))
        if (metadata["state"] != "complete" or metadata.get("parent_candidate_id") != int(candidate["id"])
                or int(metadata["generation_seed"]) != int(candidate["generation_seed"])):
            return None
        metadata = self._settle_word_break_retry(row, key)
        artifact = self.db.artifact_by_key(key)
        return self._book_file(artifact["path"]), str(artifact["sha256"]), metadata["result"]["metrics"]

    @staticmethod
    def _install_word_break_winner(source: Path, output: Path, checksum: str) -> None:
        import shutil
        if output.is_file() and sha256_file(output) == checksum:
            return
        staged = output.with_name(output.name + f".{time.time_ns()}.part")
        shutil.copyfile(source, staged)
        with staged.open("rb+") as handle:
            os.fsync(handle.fileno())
        if sha256_file(staged) != checksum:
            raise AudioQualityError("word-break retry changed before install")
        os.replace(staged, output)

    def _archive_usable_take(self, row: Any, output: Path, checksum: str,
                             metrics: dict[str, Any], seed: int) -> None:
        # Đường ứng viên có thể được thử lại; bản giữ riêng không bị lượt sau ghi đè.
        import shutil
        key = f"usable_take:{int(row['id'])}"
        old = self.db.artifact_by_key(key)
        if old:
            metadata = json.loads(str(old["metadata_json"] or "{}"))
            if (self._book_file(old["path"]).is_file()
                    and sha256_file(self._book_file(old["path"])) == old["sha256"]
                    and all(metadata["signal"].get(field) == metrics.get(field) for field in (
                        "spoken_text_sha256", "voice_profile_id", "pronunciation_delivery_variant"))
                    and self._take_rank(metadata["signal"]) <= self._take_rank(metrics)):
                return
        kept = output.with_name(output.stem + f".retained.{checksum[:16]}.wav")
        staged = kept.with_name(kept.name + f".{time.time_ns()}.part")
        shutil.copyfile(output, staged)
        with staged.open("rb+") as handle:
            os.fsync(handle.fileno())
        if sha256_file(staged) != checksum:
            raise AudioQualityError("retained candidate checksum mismatch")
        os.replace(staged, kept)
        self.db.register_artifact(
            artifact_key=key, kind="usable_take", path=kept, sha256=checksum, verified=False,
            metadata={"signal": metrics, "generation_seed": seed, "quality_passed": False},
        )

    @staticmethod
    def _require_audible_take(output: Path, checksum: str) -> None:
        # Phải có mẫu âm thật, hữu hạn và băm đúng; không lấy im lặng thay lời bị mất.
        audio, rate = sf.read(output, dtype="float32", always_2d=True)
        if rate <= 0 or not audio.size or not np.isfinite(audio).all() or not np.any(audio):
            raise AudioQualityError("take has no finite audible samples")
        if sha256_file(output) != checksum:
            raise AudioQualityError("usable take checksum mismatch")

    def _keep_usable_take(self, row: Any, output: Path, checksum: str,
                          metrics: dict[str, Any], seed: int) -> bool:
        output = self._optional_book_file(output)
        if output is None:
            return False
        self._require_audible_take(output, checksum)
        metrics["generation_policy_hash"] = self.quality_policy_hash
        current = self.db.get_segment(int(row["id"]))
        previous = self._optional_book_file(current["wav_path"]) if current["wav_path"] else None
        if current["wav_sha256"] and previous is not None and previous.is_file() and sha256_file(previous) == current["wav_sha256"]:
            try:
                old_metrics = json.loads(str(current["signal_json"] or "{}"))
            except (ValueError, TypeError):
                old_metrics = None
            check = self.db.latest_quality_check(
                scope=QUALITY_SCOPE_SEGMENT, stage=SEGMENT_AUDIO_QUALITY_STAGE, segment_id=int(row["id"]),
            )
            qa_failed = bool(check and str(check["artifact_sha256"]) == current["wav_sha256"]
                             and str(check["policy_hash"]) == self.quality_policy_hash
                             and str(check["verdict"]) != QUALITY_VERDICT_PASS)
            if (isinstance(old_metrics, dict) and all(old_metrics.get(key) == metrics.get(key) for key in (
                    "spoken_text_sha256", "voice_profile_id", "pronunciation_delivery_variant"))
                    and self._take_rank(old_metrics, qa_failed=qa_failed) <= self._take_rank(
                        metrics, qa_failed=qa_failed and checksum == current["wav_sha256"])):
                return False
        self.db.checkpoint_usable_take(
            int(row["id"]), wav_path=output, wav_sha256=checksum,
            duration=float(metrics["duration"]), signal=metrics, generation_seed=seed,
            warning_codes=self._signal_warning_codes(metrics, split_recovery=SPLIT_STRATEGY_FIELD in metrics),
        )
        return True

    def _accept_retained_take(self, row: Any, checked_sha256: str | None, *, exhausted: bool = False) -> None:
        """Grant the signal pass to the retained take - the one just checked, never another.

        `checked_sha256` is the take the caller's quality checks looked at. If the queue kept
        a different (earlier) take, that one is checked here instead of inheriting a verdict
        about other audio. A take the signal gate refused is never promoted while attempts
        remain; once they are exhausted only an edge refusal is, as TTS_SIGNAL_EDGE_KEPT.
        """
        current = self.db.get_segment(int(row["id"]))
        signal = json.loads(str(current["signal_json"]))
        if signal.get("signal_rejected"):
            if not exhausted or signal.get("rejection_class") != SIGNAL_REJECTION_CLASS_EDGE:
                raise RetainedTakeRejected(
                    f"retained take was refused by the signal gate: {signal.get('rejection_reason') or 'unknown'}"
                )
            signal[SIGNAL_EDGE_KEPT_FIELD] = True
        if checked_sha256 is None or str(current["wav_sha256"]) != checked_sha256:
            self._require_high_quality_take(signal)
        signal.pop("quality_pending", None)
        checkpoint = dict(wav_path=self._book_file(current["wav_path"]), wav_sha256=str(current["wav_sha256"]),
                          duration=float(current["wav_duration"]), generation_seed=current["generation_seed"])
        self.db.mark_signal_passed(
            int(row["id"]), **checkpoint, signal=signal,
            warning_codes=self._signal_warning_codes(signal, split_recovery=SPLIT_STRATEGY_FIELD in signal),
        )

    def _keep_edge_rejected_take(self, row: Any, chapter: Any, last_error: str) -> bool:
        """Every attempt and the split are spent: publish an edge-refused take as a warning.

        The words are all there - only the first or last 5 ms pop - and reseeding was the only
        cure. It goes on to ASR like any take and ends `warning` / TTS_SIGNAL_EDGE_KEPT, never
        `verified`; the chapter is not blocked and the line is listed for review.
        """
        current = self.db.get_segment(int(row["id"]))
        signal = self._segment_signal_provenance(dict(current))
        if (self._signal_rejection_tier(signal) != 1 or not self._has_real_audio(current)
                or signal.get("generation_policy_hash") != self.quality_policy_hash):
            return False
        try:
            self._accept_retained_take(row, None, exhausted=True)
        except (PipelineStopped, CriticalResourceStop):
            raise
        except Exception as exc:  # noqa: BLE001
            self._raise_non_quality_failure(exc)
            self.log(f"Không giữ được bản bị chặn ở mép của {row['stable_id']}: {exc}")
            return False
        self._reset_tts_failure_streak()
        self.log(f"TTS segment {row['stable_id']} giữ bản bị chặn ở mép sau khi cạn lượt; sẽ qua Whisper và ra cảnh báo.")
        self.db.event(
            "warning", "SEGMENT_SIGNAL_EDGE_KEPT",
            f"Segment {row['stable_id']} kept an edge-refused take after all attempts",
            {"error": last_error, "chapter": str(chapter["title"]), "reason": signal.get("rejection_reason")},
        )
        return True

    def _exhausted_warning_code(self, row: Any) -> str:
        signal = self._segment_signal_provenance(dict(self.db.get_segment(int(row["id"]))))
        if not signal.get("signal_rejected"):
            return "SEGMENT_FAILED"
        if signal.get("rejection_class") == SIGNAL_REJECTION_CLASS_CLIPPED:
            return "SEGMENT_FAILED|TTS_SIGNAL_CLIPPED"
        return "SEGMENT_FAILED|TTS_SIGNAL_REJECTED"

    def _retain_rejected_output(self, row: Any, output: Path, exc: BaseException, salt: str,
                                delivery: str, repair_round: int | None) -> None:
        """Keep a refused take's audio when it is still the whole reading; never pass it.

        Only the signal gate's own retainable refusals (SignalRejectedTake: edge, clipping)
        and a provider that wrote a canonical PCM_16 take before refusing it are kept. Pace,
        repetition, engine and machine errors are not signal refusals and keep nothing.
        """
        self._raise_non_quality_failure(exc)
        if isinstance(exc, SignalRejectedTake):
            path = self._optional_book_file(exc.path)
        else:
            path = self._optional_book_file(output)
        if path is None:
            return
        try:
            if isinstance(exc, SignalRejectedTake):
                checksum, metrics = exc.checksum, dict(exc.metrics)
                if not path.is_file() or sha256_file(path) != checksum:
                    return
                seed = int(exc.seed) if exc.seed is not None else self.tts.generation_seed(row, salt)
            elif type(exc) is AudioQualityError and exc.__cause__ is None and path.is_file():
                checksum = sha256_file(path)
                metrics = self._provider_rejected_metrics(row, path, str(exc))
                if metrics is None:
                    return
                seed = self.tts.generation_seed(row, salt)
            else:
                return
            if self.db.get_segment(int(row["id"]))["wav_sha256"] == checksum:
                return
            metrics["tts_delivery_mode"] = delivery
            if repair_round is not None:
                metrics[ASR_CLARITY_REPAIR_ROUND_METRIC] = repair_round
            self._keep_usable_take(row, path, checksum, metrics, seed)
        except (OSError, RuntimeError, ValueError, KeyError, TypeError) as error:
            self._raise_non_quality_failure(error)
            self.log(f"Không giữ được WAV chưa đạt của {row['stable_id']}: {error}")

    def _provider_rejected_metrics(self, row: Any, output: Path, reason: str) -> dict[str, Any] | None:
        """Measurements of a take a provider wrote and then refused, if it is canonical speech."""
        try:
            info = sf.info(output)
            if (info.format != "WAV" or info.subtype != "PCM_16" or info.channels != 1
                    or int(info.samplerate) != int(self.settings["tts"]["sample_rate"])):
                return None
            audio, rate = sf.read(output, dtype="float32", always_2d=False)
        except sf.LibsndfileError as error:
            # libsndfile: unknown format, malformed file, unsupported encoding. The provider
            # already refused this audio; unreadable bytes just cannot be retained. Code 2
            # is a system fault, and an OSError context remains a machine fault at any code.
            if (error.code in {1, 3, 4} and not _is_machine_fault(error)
                    and not _has_fatal_synthesis_cause(error)):
                return None
            raise
        text = self.tts.spoken_text(row)
        try:
            _, metrics = validate_audio_array(audio, text, self.settings, rate, segment=row,
                                              check_edges=False, check_clipping=False)
        except AudioQualityError:
            return None
        metrics.update(
            signal_rejected=True, rejection_code="", rejection_class=SIGNAL_REJECTION_CLASS_UNKNOWN,
            rejection_reason=reason,
            spoken_text_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
            voice_profile_id=_segment_value(row, "voice_profile_id", None),
            pronunciation_delivery_variant=PRONUNCIATION_DELIVERY_LOCKED,
        )
        return metrics

    def _synthesize_split(
        self,
        row: Any,
        output: Path,
        *,
        delivery_mode: str = DELIVERY_PRIMARY,
        seed_salt_prefix: str = "split",
        pronunciation_delivery_variant: str = PRONUNCIATION_DELIVERY_LOCKED,
        split_strategy: str = SENTENCE_SPLIT_STRATEGY,
        repeat_ngram: str | None = None,
    ) -> list[dict[str, Any]]:
        text, anchors = self._spoken_text_with_pronunciation_variant(
            row,
            pronunciation_delivery_variant,
        )
        if split_strategy == REPEAT_ALIAS_SPLIT_STRATEGY:
            # Không có sàn 100 ký tự: "Tắt bếp! ×3" có 24. Nhưng câu <= 2 từ thì không bao giờ
            # (bất biến AGENTS), và mảnh nối lại phải đúng từng ký tự (kiểm ngay dưới).
            if repeat_ngram is None or is_short_utterance(text):
                raise AudioQualityError("repeat-alias split needs its phrase and a non-short line")
            pieces = self._repeat_alias_pieces(text, repeat_ngram)
        else:
            if len(text) < 100:
                raise AudioQualityError("segment too short to split safely")
            pieces, _split_max_chars = split_text_for_strategy(text, split_strategy)
        if len(pieces) < 2:
            raise AudioQualityError("split produced fewer than two pieces")
        if " ".join(pieces) != text:
            raise RuntimeError("configured split changed the spoken text")
        # Ranh giới tự nhiên chỉ hợp lệ khi không cắt đôi span phát âm nguồn.
        mapped: list[tuple[str, int, int]] = []
        start = 0
        for piece in pieces:
            end = start + len(piece)
            if mapped and any(int(a["spoken_start"]) < start < int(a["spoken_end"]) for a in anchors):
                previous, previous_start, _previous_end = mapped.pop()
                mapped.append((previous + " " + piece, previous_start, end))
            else:
                mapped.append((piece, start, end))
            start = end + 1
        if len(mapped) < 2:
            raise AudioQualityError("no natural boundary outside pronunciation spans")
        part_paths: list[Path] = []
        part_provenance: list[dict[str, Any]] = []
        try:
            for index, (piece, start, end) in enumerate(mapped):
                part_row = dict(row)
                part_row["text"] = piece
                part_row["stable_id"] = f"{row['stable_id']}_part{index:02d}"
                part_anchors = [
                    {**a, "spoken_start": int(a["spoken_start"]) - start,
                     "spoken_end": int(a["spoken_end"]) - start}
                    for a in anchors
                    if start <= int(a["spoken_start"]) and int(a["spoken_end"]) <= end
                ]
                part_row["_materialized_spoken"] = (
                    pronunciation_delivery_variant, piece, part_anchors,
                )
                expected_part_text = piece
                expected_part_sha256 = hashlib.sha256(
                    expected_part_text.encode("utf-8")
                ).hexdigest()
                part_path = output.with_name(output.stem + f".split{index:02d}.wav")
                part_paths.append(part_path)
                part_seed_salt = f"{seed_salt_prefix}_part_{index}"
                expected_part_seed = self.tts.generation_seed(
                    part_row,
                    part_seed_salt,
                )
                _checksum, part_metrics, part_seed = (
                    self._synthesize_atomic_with_pronunciation_variant(
                        part_row,
                        part_path,
                        pronunciation_delivery_variant=(
                            pronunciation_delivery_variant
                        ),
                        seed_salt=part_seed_salt,
                        delivery_mode=delivery_mode,
                    )
                )
                if (
                    isinstance(part_seed, bool)
                    or not isinstance(part_seed, int)
                    or part_seed != expected_part_seed
                ):
                    raise RuntimeError(
                        "split part generation seed differs from its deterministic salt"
                    )
                if (
                    str(
                        part_metrics.get("pronunciation_delivery_variant") or ""
                    )
                    != pronunciation_delivery_variant
                    or str(part_metrics.get("spoken_text_sha256") or "")
                    != expected_part_sha256
                ):
                    raise RuntimeError(
                        "split part TTS provenance differs from its pronunciation materialization"
                    )
                part_provenance.append(
                    {
                        "index": index,
                        "source_spans": part_anchors,
                        "applied_level_offset_db": part_metrics.get("applied_level_offset_db"),
                        "level_speech_seconds": part_metrics.get("level_speech_seconds"),
                        "generation_seed": part_seed,
                        "spoken_text_sha256": part_metrics.get("spoken_text_sha256"),
                        "pronunciation_delivery_variant": part_metrics.get(
                            "pronunciation_delivery_variant",
                            pronunciation_delivery_variant,
                        ),
                        "voice_profile_id": part_metrics.get("voice_profile_id"),


                        GENERATION_CEILING_METRIC: part_metrics.get(
                            GENERATION_CEILING_METRIC,
                            0.0,
                        ),
                        GENERATION_ENDPOINT_ACTIVE_METRIC: part_metrics.get(
                            GENERATION_ENDPOINT_ACTIVE_METRIC,
                            0.0,
                        ),
                        "delivery_mode": part_metrics.get(
                            "tts_delivery_mode",
                            delivery_mode,
                        ),
                    }
                )
            merge_wav_parts_atomic(part_paths, output, text, self.settings, segment=row)
            return part_provenance
        finally:
            for path in part_paths:
                for value in (path, rejected_take_path(path)):
                    safe = self._optional_book_file(value)
                    if safe is not None:
                        safe.unlink(missing_ok=True)

    def _spoken_text_and_anchors(
        self,
        item: dict[str, Any],
    ) -> tuple[str, list[dict[str, Any]]]:
        signal = self._segment_signal_provenance(item)
        variant = str(
            item.get("pronunciation_delivery_variant")
            or signal.get("pronunciation_delivery_variant")
            or PRONUNCIATION_DELIVERY_LOCKED
        )
        spoken_text, anchors = self._spoken_text_with_pronunciation_variant(
            item,
            variant,
        )
        spoken_text_sha256 = hashlib.sha256(spoken_text.encode("utf-8")).hexdigest()
        expected_sha256 = str(
            item.get("expected_spoken_text_sha256")
            or signal.get("spoken_text_sha256")
            or ""
        )
        if expected_sha256 and spoken_text_sha256 != expected_sha256:
            raise RuntimeError(SPOKEN_TEXT_DRIFT_MESSAGE)
        return spoken_text, anchors

    def _spoken_text_drifted(self, row: Any) -> bool:
        """Bản thu của đoạn này có còn là bản thu của CHUỖI NÓI hiện tại không?

        Cùng một câu hỏi mà recovery đã hỏi ba lần (WAV còn đó, checksum còn khớp, QA còn hiệu
        lực), và recovery gọi hàm này để hỏi lần thứ tư - xem `recover_project`. Nó gọi thẳng
        `_spoken_text_and_anchors`, tức đúng phép dẫn chuỗi mà đường ống dùng: một bản sao của
        luật băm ở tầng recovery sẽ lệch khỏi bản thật đúng vào ngày có bản vá kế tiếp.

        Lỗi KHÁC thì trả `False` và ghi sổ. Một cách đọc thiếu hay một dữ liệu lạ không được phép
        làm cả lô không khởi động được; đường ống vẫn xử lý nó từng đoạn như trước.
        """
        item = dict(row)
        try:
            self._spoken_text_and_anchors(item)
        except RuntimeError as exc:
            if SPOKEN_TEXT_DRIFT_MESSAGE in str(exc):
                return True
            self._report_spoken_text_check_error(item, exc)
        except Exception as exc:  # noqa: BLE001 - xem docstring: không được nổ ở đây
            self._report_spoken_text_check_error(item, exc)
        return False

    def _report_spoken_text_check_error(self, item: dict[str, Any], exc: Exception) -> None:
        self.db.event(
            "warning",
            "SPOKEN_TEXT_DRIFT_CHECK_FAILED",
            "Recovery could not derive the spoken text for this segment; left it untouched",
            {
                "stable_id": str(item.get("stable_id") or ""),
                "error": f"{type(exc).__name__}: {exc}",
            },
        )

    def _decode_audio_candidate(self, item, verifier, **kwargs):
        try:
            return self._decode_audio_candidate_impl(item, verifier, **kwargs)
        except Exception as exc:
            if not is_transient_tts_memory_error(exc):
                raise
            # A sampled footprint can miss a future peak. Retry the same decode with
            # exclusive ownership; never turn a resource fault into a quality verdict.
            self._tts_asr_residency_failed = True
            self._release_tts("ASR_allocation_failed_exclusive_retry")
            verifier.unload()
            return self._decode_audio_candidate_impl(item, verifier, **kwargs)

    def _decode_audio_candidate_impl(
        self,
        item: dict[str, Any],
        verifier: WhisperVerifier,
        *,
        confirmation: bool,
        repair_round: int | None,
        delivery_mode: str,
        evidence_sink: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        expected_text, locked_name_anchors = self._spoken_text_and_anchors(item)
        voice_region = self.tts.voice_region_for_row(item) if hasattr(self.tts, "voice_region_for_row") else ""
        wav_path = self._book_file(item["wav_path"]) if item["wav_path"] else Path("")  # chưa có WAV: như trước, không phải file
        if isinstance(verifier, WhisperVerifier):
            voice_provider = getattr(self.tts, "locked_voice_provenance", None)
            verifier._decode_cache_scope = {
                "policy_hash": self.quality_policy_hash,
                "signal": self._segment_signal_provenance(item),
                "variant": item.get("pronunciation_delivery_variant"),
                "voice_profile_id": item.get("voice_profile_id"),
                "locked_voice": dict(voice_provider(item)) if callable(voice_provider) else None,
                "anchors": locked_name_anchors, "voice_region": voice_region,
                "generation_seed": item.get("generation_seed"),
                "candidate_id": item.get("segment_candidate_id"),
                "delivery_mode": delivery_mode,
            }
        direct = verifier.verify(
            expected_text,
            wav_path,
            confirmation=confirmation,
        )
        direct = adjudicate_locked_name_anchors(
            expected_text,
            direct,
            locked_name_anchors,
            min_similarity=float(self.settings["asr"]["min_similarity"]),
            max_wer=float(self.settings["asr"]["max_wer"]),
            voice_region=voice_region,
        )
        repeated: dict[str, Any] | None = None
        collapsed_repeated: dict[str, Any] | None = None
        selected = direct
        selected_context = "direct"
        if _asr_verdict(direct) != ASR_PASS and verifier.can_verify_repeated_short(
            expected_text
        ):
            repeated_raw = verifier.verify_repeated_short(
                expected_text,
                wav_path,
                confirmation=confirmation,
            )
            repeated = adjudicate_locked_name_anchors(
                expected_text,
                repeated_raw,
                locked_name_anchors,
                repeat_count=SHORT_CONTEXT_REPEAT_COUNT,
                min_similarity=float(self.settings["asr"]["min_similarity"]),
                max_wer=float(self.settings["asr"]["max_wer"]),
                voice_region=voice_region,
            )
            if _asr_verdict(repeated) == ASR_PASS:
                selected = repeated
                selected_context = "repeat3"
            else:
                collapsed_repeated = adjudicate_collapsed_repeated_short(
                    expected_text,
                    repeated_raw,
                    locked_name_anchors,
                    requested_repeat_count=SHORT_CONTEXT_REPEAT_COUNT,
                    min_similarity=float(self.settings["asr"]["min_similarity"]),
                    max_wer=float(self.settings["asr"]["max_wer"]),
                    voice_region=voice_region,
                )
                if collapsed_repeated is not None and repeated_raw.get("decode_provenance"):
                    collapsed_repeated["decode_provenance"] = {
                        **repeated_raw["decode_provenance"],
                        "independent_decode": False,
                        "derived_from_context": "repeat3",
                    }
                if (
                    collapsed_repeated is not None
                    and _asr_verdict(collapsed_repeated) == ASR_PASS
                ):
                    selected = collapsed_repeated
                    selected_context = COLLAPSED_SHORT_CONTEXT_MODE

        candidates = [("direct", direct)]
        if repeated is not None:
            candidates.append(("repeat3", repeated))
        if collapsed_repeated is not None:
            candidates.append((COLLAPSED_SHORT_CONTEXT_MODE, collapsed_repeated))
        selected_evidence: dict[str, Any] | None = None
        for context_mode, candidate in candidates:
            evidence = self._record_segment_asr_decode_evidence(
                item,
                candidate,
                confirmation=confirmation,
                context_mode=context_mode,
                selected=context_mode == selected_context,
                repair_round=repair_round,
                delivery_mode=delivery_mode,
            )
            if evidence_sink is not None:
                evidence_sink.append(evidence)
            if context_mode == selected_context:
                selected_evidence = evidence
        if selected_evidence is None:
            raise RuntimeError("selected ASR decode evidence was not recorded")
        return {
            **selected,
            "selected_context_mode": selected_context,
            "confirmation_decode": confirmation,
            "selected_quality_check_id": int(selected_evidence["quality_check_id"]),
        }

    def _verify_chapter_audio(
        self,
        chapter: Any,
        verifier: WhisperVerifier,
        *,
        on_model_resident: Callable[[], None] | None = None,
    ) -> None:
        """Read back every segment of the chapter and judge what was actually said.

        ``on_model_resident`` fires once, after the first decode returns, which is the
        first moment Whisper is loaded and the machine's free memory is what it will be
        for the rest of this stage. Anything sized from a snapshot before that point is
        sized against memory the model has not claimed yet.
        """
        model_resident_announced = False
        chapter_id = int(chapter["id"])
        rows = self.db.list_segments(chapter_id=chapter_id)
        pending: list[dict[str, Any]] = []
        last_results: dict[int, dict[str, Any]] = {}
        decode_histories: dict[tuple[int, str], list[dict[str, Any]]] = {}
        for row in rows:
            if str(row["status"]) == SegmentStatus.FAILED.value:
                continue
            if self._existing_segment_is_safe(row):
                continue
            if str(row["status"]) != SegmentStatus.SIGNAL_PASSED.value or not row["wav_path"]:
                self.db.mark_failed(int(row["id"]), "No signal-validated WAV available for ASR")
                continue
            pending.append(dict(row))

        def artifact_history(item: dict[str, Any]) -> list[dict[str, Any]]:
            key = (int(item["id"]), str(item.get("wav_sha256") or ""))
            return decode_histories.setdefault(key, [])

        def delivery_mode_for(item: dict[str, Any]) -> str:
            signal = self._segment_signal_provenance(item)
            mode = str(signal.get("tts_delivery_mode") or DELIVERY_PRIMARY).strip().casefold()
            return DELIVERY_CLARITY if mode == DELIVERY_CLARITY else DELIVERY_PRIMARY

        def completed_clarity_round(item: dict[str, Any]) -> int:
            signal = self._segment_signal_provenance(item)
            try:
                return max(-1, int(signal.get(ASR_CLARITY_REPAIR_ROUND_METRIC, -1)))
            except (TypeError, ValueError):
                return -1

        def aggregate_decode_failures(
            results: list[dict[str, Any]],
        ) -> dict[str, Any]:
            failed = [result for result in results if _asr_verdict(result) != ASR_PASS]
            if not failed:
                return dict(results[-1])
            anchor_failed = [
                result
                for result in failed
                if isinstance(result.get(LOCKED_NAME_ANCHOR_METRICS_KEY), dict)
                and result[LOCKED_NAME_ANCHOR_METRICS_KEY].get("passed") is False
            ]
            mismatches = [
                result for result in failed if _asr_verdict(result) == ASR_MISMATCH
            ]
            endpoint_failed = [
                result for result in failed if bool(result.get("endpoint_repair"))
            ]
            selected = (
                endpoint_failed[-1]
                if endpoint_failed
                else anchor_failed[-1]
                if anchor_failed
                else mismatches[-1]
                if mismatches
                else failed[-1]
            )
            failure_codes: list[str] = []
            failure_reasons: list[str] = []
            for result in failed:
                reason = str(result.get("reason", "ASR_INCONCLUSIVE"))
                if reason not in failure_reasons:
                    failure_reasons.append(reason)
                for code in result.get("failure_codes", []):
                    normalized_code = str(code).strip()
                    if normalized_code and normalized_code not in failure_codes:
                        failure_codes.append(normalized_code)
                anchor_metrics = result.get(LOCKED_NAME_ANCHOR_METRICS_KEY)
                if isinstance(anchor_metrics, dict):
                    for code in anchor_metrics.get("failure_codes", []):
                        normalized_code = str(code).strip()
                        if normalized_code and normalized_code not in failure_codes:
                            failure_codes.append(normalized_code)
                if reason not in failure_codes:
                    failure_codes.append(reason)
            combined = {
                **selected,
                "failure_codes": failure_codes,
                "decode_failure_reasons": failure_reasons,
                "endpoint_repair": bool(endpoint_failed),
            }
            if anchor_failed:
                combined[LOCKED_NAME_ANCHOR_METRICS_KEY] = anchor_failed[-1][
                    LOCKED_NAME_ANCHOR_METRICS_KEY
                ]
            return combined

        def decode_candidate(
            item: dict[str, Any],
            *,
            confirmation: bool,
            repair_round: int | None,
            delivery_mode: str,
        ) -> dict[str, Any]:
            return self._decode_audio_candidate(
                item,
                verifier,
                confirmation=confirmation,
                repair_round=repair_round,
                delivery_mode=delivery_mode,
                evidence_sink=artifact_history(item),
            )

        def require_endpoint_repair(
            item: dict[str, Any],
            result: dict[str, Any],
        ) -> dict[str, Any]:
            if not self._ceiling_endpoint_requires_repair(item):
                return result
            self.log(
                f"TTS segment {item['stable_id']} đã qua Whisper nhưng chạm trần khi "
                "endpoint còn hoạt động; bắt buộc tạo lại để tránh audio bị cắt."
            )
            return {
                **result,
                "passed": False,
                "verdict": ASR_MISMATCH,
                "reason": ACTIVE_CEILING_ENDPOINT_REPAIR_REASON,
                "repairable": True,
                "severe": False,
                "endpoint_repair": True,
            }

        def commit_pass(
            item: dict[str, Any],
            result: dict[str, Any],
            *,
            confirmation: bool,
        ) -> None:
            segment_id = int(item["id"])
            existing_warning = str(item.get("warning_code") or "") or None
            self.db.mark_asr_result(
                segment_id,
                passed=True,
                transcript=str(result["transcript"]),
                similarity=float(result["similarity"]),
                wer=float(result["wer"]),
            )
            self._record_segment_audio_pass(
                item,
                result,
                confirmation=confirmation,
                decode_evidence=artifact_history(item),
            )
            self.db.mark_verified(segment_id, warning_code=existing_warning)

        def verify_rows(
            items: list[dict[str, Any]],
            label: str,
            *,
            confirmation: bool = False,
            repair_round: int | None = None,
        ) -> list[dict[str, Any]]:
            nonlocal model_resident_announced
            issues: list[dict[str, Any]] = []
            self._progress(label, 0, len(items))
            for index, item in enumerate(items, 1):
                self._resource_gate(
                    f"Whisper chapter {chapter['chapter_index']} segment {item['seq']}",
                    release_active=verifier.unload,
                )
                result = decode_candidate(
                    item,
                    confirmation=confirmation,
                    repair_round=repair_round,
                    delivery_mode=delivery_mode_for(item),
                )
                if on_model_resident is not None and not model_resident_announced:
                    model_resident_announced = True
                    on_model_resident()
                result = require_endpoint_repair(item, result)
                last_results[int(item["id"])] = result
                if _asr_verdict(result) == ASR_PASS:
                    commit_pass(item, result, confirmation=confirmation)
                else:
                    issues.append(item)
                self._progress(label, index, len(items))
            return issues

        def confirm_repair_candidates(
            candidates: list[dict[str, Any]],
            label: str,
        ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
            needs_confirmation: list[dict[str, Any]] = []
            rejected: list[dict[str, Any]] = []
            confirmed: list[dict[str, Any]] = []
            initial_results: dict[int, dict[str, Any]] = {}
            for item in candidates:
                result = last_results.get(int(item["id"]), {})
                if bool(result.get("endpoint_repair")):
                    confirmed.append(item)
                elif _asr_verdict(result) in {ASR_MISMATCH, ASR_INCONCLUSIVE}:
                    needs_confirmation.append(item)
                    initial_results[int(item["id"])] = dict(result)
                else:
                    rejected.append(item)
            confirmed_issues = (
                verify_rows(needs_confirmation, label, confirmation=True)
                if needs_confirmation
                else []
            )
            for item in confirmed_issues:
                segment_id = int(item["id"])
                first_result = initial_results.get(segment_id, {})
                result = last_results.get(segment_id, {})
                first_verdict = _asr_verdict(first_result)
                second_verdict = _asr_verdict(result)
                if bool(result.get("endpoint_repair")):
                    confirmed.append(item)
                elif ASR_MISMATCH in {first_verdict, second_verdict}:
                    mismatch_result = aggregate_decode_failures(
                        [first_result, result]
                    )
                    last_results[segment_id] = {
                        **mismatch_result,
                        "passed": False,
                        "verdict": ASR_MISMATCH,
                        "repairable": True,
                        "confirmation_verdicts": [first_verdict, second_verdict],
                    }
                    confirmed.append(item)
                else:
                    inconclusive_result = aggregate_decode_failures(
                        [first_result, result]
                    )
                    # "Không phán xử được" thường có nghĩa là bản thu ổn mà ASR mù - câu quá
                    # ngắn, tiếng thốt - và thu lại thì cũng thế, nên không sửa là đúng.
                    #
                    # Trừ khi bộ sinh đã tự khai là nó hỏng. `generation_ceiling_hit` nghĩa là
                    # mô hình sinh cho tới khi hết khung mà chưa tự dừng, và đó là bằng chứng
                    # về BẢN THU, không phải về ASR - độc lập hoàn toàn với việc ASR có đọc
                    # được hay không.
                    #
                    # alpha.60 mất chương 026 vì đúng chỗ này. `"Gì cơ?"` - hai từ, 4 ký tự
                    # đọc - ra 1,92 giây, tức 2,1 ký tự/giây khi bình thường là ~16. Nó chạm
                    # trần, tắt tiếng êm nên `generation_endpoint_active` bằng 0, và
                    # `_ceiling_endpoint_requires_repair` đòi cả hai nên cũng bỏ qua. Phép
                    # kiểm nhịp thì không chạy vì 4 ký tự dưới ngưỡng `rate_check_min_chars`
                    # là 24. Một bản lảm nhảm 1,9 giây lọt qua mọi lưới và **không được thu
                    # lại lần nào** - `segment_candidates` rỗng.
                    #
                    # Thu lại gần như chắc chắn cứu được: `scripts/probe_frame_cap.py` sinh
                    # lại chính câu ấy ở năm trần khác nhau và bốn lần cho bản sạch 0,64-0,80
                    # giây tự kết thúc, endpoint tắt, không chạm trần. Đây là lỗi ngẫu nhiên
                    # theo seed, và gieo lại là đúng thuốc.
                    hit_ceiling = self._segment_generation_hit_ceiling(item)
                    last_results[segment_id] = {
                        **inconclusive_result,
                        "passed": False,
                        "verdict": ASR_INCONCLUSIVE,
                        "repairable": hit_ceiling,
                        "confirmation_verdicts": [first_verdict, second_verdict],
                    }
                    if hit_ceiling:
                        self.log(
                            f"Segment {item['stable_id']}: ASR không phán xử được, nhưng bản "
                            "thu chạm trần khung sinh - thu lại thay vì bỏ qua."
                        )
                        confirmed.append(item)
                    else:
                        rejected.append(item)
            return confirmed, rejected

        def verify_clarity_rows(
            items: list[dict[str, Any]],
            label: str,
            *,
            repair_round: int | None,
        ) -> list[dict[str, Any]]:
            remaining: list[dict[str, Any]] = []
            self._progress(label, 0, len(items))
            for index, item in enumerate(items, 1):
                artifact_history(item).clear()
                item_repair_round = (
                    completed_clarity_round(item)
                    if repair_round is None
                    else repair_round
                )
                self._resource_gate(
                    f"Whisper clarity chapter {chapter['chapter_index']} segment {item['seq']}",
                    release_active=verifier.unload,
                )
                beam_result = decode_candidate(
                    item,
                    confirmation=False,
                    repair_round=item_repair_round,
                    delivery_mode=DELIVERY_CLARITY,
                )
                greedy_result = decode_candidate(
                    item,
                    confirmation=True,
                    repair_round=item_repair_round,
                    delivery_mode=DELIVERY_CLARITY,
                )
                beam_verdict = _asr_verdict(beam_result)
                greedy_verdict = _asr_verdict(greedy_result)
                if self._ceiling_endpoint_requires_repair(item):
                    result = {
                        **aggregate_decode_failures(
                            [
                                beam_result,
                                require_endpoint_repair(item, greedy_result),
                            ]
                        ),
                        "dual_decode_required": True,
                        "dual_decode_passed": False,
                        "confirmation_verdicts": [beam_verdict, greedy_verdict],
                    }
                elif beam_verdict == ASR_PASS and greedy_verdict == ASR_PASS:
                    result = {
                        **greedy_result,
                        "dual_decode_required": True,
                        "dual_decode_passed": True,
                        "confirmation_verdicts": [beam_verdict, greedy_verdict],
                    }
                    last_results[int(item["id"])] = result
                    commit_pass(item, result, confirmation=True)
                    self._progress(label, index, len(items))
                    continue
                else:
                    selected_failure = aggregate_decode_failures(
                        [beam_result, greedy_result]
                    )
                    result = {
                        **selected_failure,
                        "passed": False,
                        "dual_decode_required": True,
                        "dual_decode_passed": False,
                        "confirmation_verdicts": [beam_verdict, greedy_verdict],
                    }
                last_results[int(item["id"])] = result
                remaining.append(item)
                self._progress(label, index, len(items))
            return remaining

        def current_repair_trigger(item: dict[str, Any]) -> Any | None:
            check = self.db.latest_quality_check(
                scope=QUALITY_SCOPE_SEGMENT,
                stage=SEGMENT_AUDIO_QUALITY_STAGE,
                segment_id=int(item["id"]),
            )
            if not (
                check is not None
                and str(check["artifact_sha256"] or "") == str(item.get("wav_sha256") or "")
                and str(check["policy_hash"]) == self.quality_policy_hash
                and str(check["verdict"]) == QUALITY_VERDICT_REPAIR
            ):
                return None
            return check

        def trigger_result(check: Any) -> dict[str, Any]:
            try:
                metrics = json.loads(str(check["metrics_json"] or "{}"))
            except (TypeError, json.JSONDecodeError) as exc:
                raise RuntimeError("ASR repair trigger metrics are corrupt") from exc
            if not isinstance(metrics, dict):
                raise RuntimeError("ASR repair trigger metrics must be an object")
            return metrics

        verification_label = f"Kiểm tra phát âm chapter {chapter['chapter_index']}"
        repair_targets: dict[int, dict[str, Any]] = {}
        primary_pending: list[dict[str, Any]] = []
        legacy_clarity_pending: list[dict[str, Any]] = []
        for item in pending:
            trigger = current_repair_trigger(item)
            if trigger is not None:
                result = trigger_result(trigger)
                segment_id = int(item["id"])
                last_results[segment_id] = result
                stored_evidence = result.get("decode_evidence", [])
                if isinstance(stored_evidence, list):
                    artifact_history(item).extend(
                        evidence for evidence in stored_evidence if isinstance(evidence, dict)
                    )
                repair_targets[segment_id] = {
                    "item": item,
                    "trigger_quality_check_id": int(trigger["id"]),
                }
            elif delivery_mode_for(item) == DELIVERY_CLARITY:
                legacy_clarity_pending.append(item)
            else:
                primary_pending.append(item)

        issues = verify_rows(primary_pending, verification_label)
        legacy_clarity_mismatches = verify_clarity_rows(
            legacy_clarity_pending,
            f"Xác nhận clarity legacy chapter {chapter['chapter_index']}",
            repair_round=None,
        )
        mismatches, unrepairable = confirm_repair_candidates(
            issues,
            f"Xác nhận lệch nội dung chapter {chapter['chapter_index']}",
        )
        final_mismatches: list[dict[str, Any]] = list(unrepairable)
        for item in [*mismatches, *legacy_clarity_mismatches]:
            segment_id = int(item["id"])
            result = last_results.get(segment_id, {})
            trigger_id = self._record_segment_audio_gate(
                item,
                result,
                verdict=QUALITY_VERDICT_REPAIR,
                confirmation=bool(result.get("confirmation_decode", True)),
                decode_evidence=artifact_history(item),
                repair_action="generate_immutable_clarity_candidate",
            )
            repair_targets[segment_id] = {
                "item": item,
                "trigger_quality_check_id": trigger_id,
            }

        repair_rounds = int(self.settings["asr"].get("repair_rounds", 2))
        maximum_state_iterations = max(8, repair_rounds * 6 + 8)
        for _state_iteration in range(maximum_state_iterations):
            if not repair_targets:
                break
            self.db.reconcile_segment_candidate_artifacts(self.quality_policy_hash)
            generation_jobs: list[tuple[dict[str, Any], Any]] = []
            beam_jobs: list[tuple[dict[str, Any], Any]] = []
            greedy_jobs: list[tuple[dict[str, Any], Any]] = []
            perceptual_jobs: list[tuple[dict[str, Any], Any]] = []
            promotion_jobs: list[tuple[dict[str, Any], Any]] = []
            completed_ids: list[int] = []
            progressed = False

            for segment_id, context in list(repair_targets.items()):
                item = dict(self.db.get_segment(segment_id))
                context["item"] = item
                plan = self.db.segment_candidate_resume_plan(
                    segment_id,
                    self.quality_policy_hash,
                    repair_rounds,
                )
                action = str(plan["action"])
                if action == "allocate":
                    # Vòng lẻ là vòng biến thể đọc-theo-chữ-viết được yêu cầu. Trước khi cấp
                    # phát nó: nếu bản đọc-ghim vừa trượt CHỈ vì bài chính tả neo tên, giữ nó.
                    if int(plan["repair_round"]) % 2 == 1 and self._keep_the_locked_reading(item):
                        completed_ids.append(segment_id)
                        progressed = True
                        continue
                    repair_item = self._checkpoint_short_ceiling_repair(item)
                    # The plan says which kind of candidate the segment is owed. This loop
                    # ignored it and always asked for the standard gate, so a segment whose
                    # outstanding trigger was a naturalness review got a candidate with no
                    # trigger bound to it - which the database then refused, marked invalid,
                    # and the next round allocated another one exactly the same way. Five
                    # rounds of that ended a ten-chapter run.
                    candidate = self._allocate_segment_candidate(
                        repair_item,
                        int(plan["repair_round"]),
                        repair_rounds,
                        candidate_repair_requirement=str(
                            plan.get(
                                "candidate_repair_requirement",
                                STANDARD_CANDIDATE_GATE_REQUIREMENT,
                            )
                        ),
                        repair_trigger_check_id=(
                            int(plan["repair_trigger_check_id"])
                            if plan.get("repair_trigger_check_id") is not None
                            else None
                        ),
                    )
                    generation_jobs.append((repair_item, candidate))
                    progressed = True
                elif action == "allocate_postprocess":
                    source_candidate = self.db.get_segment_candidate(
                        int(plan[POSTPROCESS_SOURCE_CANDIDATE_ID_FIELD])
                    )
                    candidate = self._allocate_tempo_rescue_candidate(
                        item,
                        source_candidate,
                        repair_rounds,
                    )
                    generation_jobs.append((item, candidate))
                    progressed = True
                elif action == "generate":
                    repair_item = self._checkpoint_short_ceiling_repair(item)
                    generation_jobs.append(
                        (
                            repair_item,
                            self.db.get_segment_candidate(int(plan["candidate_id"])),
                        )
                    )
                elif action == "decode_beam":
                    beam_jobs.append(
                        (item, self.db.get_segment_candidate(int(plan["candidate_id"])))
                    )
                elif action == "decode_greedy":
                    greedy_jobs.append(
                        (item, self.db.get_segment_candidate(int(plan["candidate_id"])))
                    )
                elif action == "verify_perceptual":
                    perceptual_jobs.append(
                        (item, self.db.get_segment_candidate(int(plan["candidate_id"])))
                    )
                elif action == "promote":
                    promotion_jobs.append(
                        (item, self.db.get_segment_candidate(int(plan["candidate_id"])))
                    )
                elif action == "exhausted":
                    # Trước khi chốt đoạn này là hỏng: có ứng viên nào bộ sinh đã **nói xong**
                    # không? Nhánh bên dưới lý luận đúng rằng trần khung là bằng chứng thật về
                    # đương nhiệm và văn bản ngắn không bào chữa được cho nó - nhưng nó không
                    # bao giờ hỏi câu ngược lại. Bốn điều kiện ở `database`; đây chỉ là một lần
                    # hỏi, và một lần hỏi ở đúng chỗ ba ca trong 50.196 đoạn đã dừng lại.
                    if self._promote_a_finished_take_over_a_cut_off_one(
                        item,
                        segment_id,
                        str(chapter["title"]),
                    ):
                        repair_targets.pop(segment_id, None)
                        progressed = True
                        continue
                    candidate_attempts = self.db.segment_candidate_attempt_summary(
                        segment_id,
                        self.quality_policy_hash,
                    )
                    result = last_results.get(segment_id, {})
                    verdict = _asr_verdict(result)
                    reason = str(result.get("reason", "ASR_MISMATCH"))
                    perceptual_review_exhausted = (
                        _candidate_budget_exhausted_on_perceptual_review(
                            candidate_attempts
                        )
                    )
                    # Only an ASR verdict can be forgiven for being unobtainable. A
                    # frame-ceiling endpoint is evidence from the generator itself -
                    # the take may simply be cut off - and short text says nothing
                    # about that.
                    #
                    # The anchor is excluded for the same reason it exists: on a segment
                    # with real content, Whisper writing the wrong name is evidence about
                    # the name. But a segment that is NOTHING BUT a short name has no such
                    # content, and then the exclusion closes the only two doors at once -
                    # locked_name_review below needs ordinary content that passed its
                    # canonical thresholds, and there is none. `"Juli!"`, 0.56 seconds and
                    # four letters, could reach neither and blocked its chapter forever.
                    #
                    # So the anchor is excluded unless the reference is below
                    # ASR_MIN_VERIFIABLE_CHARS, where by this project's own established
                    # rule no ASR verdict carries information - the anchor's included.
                    # Measured on that take: six recordings, each decoded six ways, and the
                    # three context modes returned three different answers for the same
                    # file ("Đi" / "Thường đi x3" / "Từng đi x3"). A test with three answers
                    # has none.
                    #
                    # This does not soften the anchor where it works. The 20-second skill
                    # list that really is misread carries far more than ten characters and
                    # still blocks.
                    anchor_reference_too_short = (
                        reason == ASR_LOCKED_NAME_ANCHOR_MISMATCH
                        and asr_verdict_is_unverifiable(str(item["text"]))
                    )
                    asr_only_failure = (
                        reason
                        not in {
                            ACTIVE_CEILING_ENDPOINT_REPAIR_REASON,
                            ASR_LOCKED_NAME_ANCHOR_MISMATCH,
                        }
                        or anchor_reference_too_short
                    ) and not self._segment_has_non_asr_failure_evidence(item)
                    locked_name_review = bool(
                        result.get("locked_name_review_eligible")
                    ) and reason == ASR_LOCKED_NAME_ANCHOR_MISMATCH
                    if locked_name_review:
                        # Whisper kept spelling a correctly pronounced foreign name in
                        # Latin script. That is review evidence, not proof of a bad
                        # take, so the segment publishes carrying the warning instead
                        # of blocking its chapter forever.
                        warning = ASR_LOCKED_NAME_ANCHOR_REVIEW
                        error = (
                            "Locked-name pronunciation needs a listen; ordinary "
                            "content passed its canonical thresholds"
                        )
                        final_verdict = QUALITY_VERDICT_PASS
                        failure_codes = ()
                    elif perceptual_review_exhausted:
                        warning = PERCEPTUAL_NATURALNESS_REVIEW_CODE
                        error = (
                            "Perceptual naturalness review remained after all "
                            "immutable repair candidates"
                        )
                        final_verdict = QUALITY_VERDICT_FAIL
                        failure_codes = (PERCEPTUAL_NATURALNESS_REVIEW_CODE,)
                    elif asr_only_failure and asr_answer_is_about_other_audio(
                        str(reason)
                    ):
                        # Whisper's answer is not about this audio and carries no verdict
                        # either way - either its own timestamps ran past the end of the
                        # file, or the transcript holds more words than the duration can.
                        # Another repair round cannot help: the same transcript came back
                        # from two separately generated takes with different seeds.
                        #
                        # Label it with **the reason that actually fired**, not with one of
                        # the two hardcoded. `_evaluate_transcript_core` puts the code itself
                        # in `reason`, so this stays correct when a third member joins the
                        # family - and a report that blamed the timestamps for a rate failure
                        # would send the next reader to the wrong check.
                        warning = str(reason).strip()
                        error = (
                            "ASR transcribed something other than this audio; needs a "
                            "listen rather than another repair round"
                        )
                        final_verdict = QUALITY_VERDICT_PASS
                        failure_codes = ()
                    elif asr_only_failure and asr_verdict_is_unverifiable(
                        str(item["text"])
                    ):
                        # Same reasoning as in the first-pass gate: below
                        # ASR_MIN_VERIFIABLE_CHARS there is not enough audio for Whisper to
                        # transcribe, so repeating the repair rounds cannot rescue a verdict
                        # that was never available. Ranked after the perceptual branch on
                        # purpose - naturalness scoring works fine on two syllables, so a
                        # real perceptual failure still wins.
                        warning = ASR_UNVERIFIABLE_SHORT_TEXT
                        error = (
                            "Too little text for ASR to judge; needs a listen rather "
                            "than another repair round"
                        )
                        final_verdict = QUALITY_VERDICT_PASS
                        failure_codes = ()
                    else:
                        warning = (
                            reason
                            if verdict == ASR_INCONCLUSIVE
                            or reason
                            in {
                                ACTIVE_CEILING_ENDPOINT_REPAIR_REASON,
                                ASR_LOCKED_NAME_ANCHOR_MISMATCH,
                            }
                            else "ASR_MISMATCH_UNRESOLVED"
                        )
                        error = (
                            "ASR could not produce a trustworthy verdict after "
                            "immutable repairs"
                            if verdict == ASR_INCONCLUSIVE
                            else "ASR mismatch remained after all immutable repair candidates"
                        )
                        final_verdict = (
                            ASR_INCONCLUSIVE
                            if verdict == ASR_INCONCLUSIVE
                            else QUALITY_VERDICT_FAIL
                        )
                        failure_codes = tuple(
                            str(code)
                            for code in result.get("failure_codes", [])
                            if str(code).strip()
                        )
                    self.db.finalize_segment_candidate_exhaustion(
                        segment_id=segment_id,
                        policy_hash=self.quality_policy_hash,
                        max_repair_rounds=repair_rounds,
                        incumbent_sha256=str(item["wav_sha256"]),
                        trigger_quality_check_id=int(context["trigger_quality_check_id"]),
                        error=error,
                        warning_code=warning,
                        final_verdict=final_verdict,
                        failure_codes=failure_codes,
                        # Derived from the verdict rather than named again per branch. Any
                        # branch that judged the take acceptable publishes it for review;
                        # naming the branches instead means every new one has to remember
                        # to be added here, and the first that forgets fails silently.
                        publish_with_review=(final_verdict == QUALITY_VERDICT_PASS),
                    )
                    self.db.event(
                        "warning" if final_verdict == QUALITY_VERDICT_PASS else "error",
                        warning,
                        f"Immutable clarity repair budget exhausted for {item['stable_id']}",
                        {
                            "chapter": str(chapter["title"]),
                            "segment_id": segment_id,
                            "incumbent_sha256": str(item["wav_sha256"]),
                            "candidate_attempts": candidate_attempts,
                        },
                    )
                    completed_ids.append(segment_id)
                    progressed = True
                elif action == "complete":
                    completed_ids.append(segment_id)
                    progressed = True
                elif action in {"stale_policy", "stale_incumbent"}:
                    raise RuntimeError(
                        f"segment candidate resume refused {action} for segment {segment_id}"
                    )
                else:
                    raise RuntimeError(f"unsupported segment candidate resume action: {action}")

            for segment_id in completed_ids:
                repair_targets.pop(segment_id, None)

            if generation_jobs:
                verifier.unload()
                self.perceptual_qa.unload()
                repair_label = f"Tạo candidate clarity chapter {chapter['chapter_index']}"
                self._progress(repair_label, 0, len(generation_jobs))
                prefetched_candidates = self._prefetch_candidate_batch(generation_jobs)
                for index, (item, candidate) in enumerate(generation_jobs, 1):
                    self._resource_gate(
                        f"candidate clarity chapter {chapter['chapter_index']} segment {item['seq']}",
                        keep_engine="tts",
                    )
                    self._process_segment_candidate(
                        item,
                        candidate,
                        chapter,
                        prefetched=prefetched_candidates.pop(str(item["stable_id"]), None),
                    )
                    self._progress(repair_label, index, len(generation_jobs))
                # Each worker holds a VieNeu copy, and the decode phase that follows needs
                # the VRAM for Whisper - the same reason the main synthesis path closes it.
                self._prepare_asr_phase(verifier, "candidate verification")
                progressed = True
                continue

            if beam_jobs or greedy_jobs:
                self._prepare_asr_phase(verifier, "candidate decode")
                decode_jobs = [
                    *[(False, item, candidate) for item, candidate in beam_jobs],
                    *[(True, item, candidate) for item, candidate in greedy_jobs],
                ]
                decode_label = f"Kiểm tra candidate clarity chapter {chapter['chapter_index']}"
                self._progress(decode_label, 0, len(decode_jobs))
                for index, (confirmation, segment, candidate) in enumerate(decode_jobs, 1):
                    candidate_item = self._segment_candidate_item(segment, candidate)
                    self._resource_gate(
                        f"Whisper candidate chapter {chapter['chapter_index']} segment {segment['seq']}",
                        release_active=verifier.unload,
                    )
                    result = decode_candidate(
                        candidate_item,
                        confirmation=confirmation,
                        repair_round=int(candidate["repair_round"]),
                        delivery_mode=DELIVERY_CLARITY,
                    )
                    checkpoint = self.db.checkpoint_segment_candidate_decode(
                        int(candidate["id"]),
                        quality_check_id=int(result["selected_quality_check_id"]),
                        confirmation=confirmation,
                    )
                    segment_id = int(segment["id"])
                    if confirmation:
                        beam_result = json.loads(str(checkpoint["beam_result_json"] or "{}"))
                        beam_verdict = _asr_verdict(beam_result)
                        greedy_verdict = _asr_verdict(result)
                        if str(checkpoint["state"]) == SEGMENT_CANDIDATE_DUAL_PASSED:
                            combined_result = {
                                **result,
                                "dual_decode_required": True,
                                "dual_decode_passed": True,
                                "confirmation_verdicts": [beam_verdict, greedy_verdict],
                            }
                        else:
                            combined_result = {
                                **aggregate_decode_failures([beam_result, result]),
                                "passed": False,
                                "dual_decode_required": True,
                                "dual_decode_passed": False,
                                "confirmation_verdicts": [beam_verdict, greedy_verdict],
                            }
                        last_results[segment_id] = combined_result
                    else:
                        last_results[segment_id] = result
                    self._progress(decode_label, index, len(decode_jobs))
                progressed = True
                continue

            if perceptual_jobs:
                verifier.unload()
                perceptual_label = (
                    f"Perceptual QA candidate clarity chapter {chapter['chapter_index']}"
                )
                self._progress(perceptual_label, 0, len(perceptual_jobs))
                for index, (segment, candidate) in enumerate(perceptual_jobs, 1):
                    self._verify_segment_candidate_perceptual(
                        segment,
                        candidate,
                        chapter,
                    )
                    self._progress(perceptual_label, index, len(perceptual_jobs))
                progressed = True
                continue

            if promotion_jobs:
                for segment, candidate in promotion_jobs:
                    candidate_item = self._segment_candidate_item(segment, candidate)
                    signal_valid, _signal_metrics = self._inspect_existing_segment(candidate_item)
                    if not signal_valid:
                        self.db.mark_segment_candidate_invalid(
                            int(candidate["id"]),
                            expected_wav_sha256=str(candidate["wav_sha256"]),
                            reason="candidate failed signal validation immediately before promotion",
                        )
                        progressed = True
                        continue
                    signal = self._segment_signal_provenance(candidate_item)
                    warning_code = "|".join(
                        self._signal_warning_codes(
                            signal,
                            split_recovery=bool(signal.get("split_parts")),
                        )
                    ) or None
                    promoted = self.db.promote_segment_candidate(
                        int(candidate["id"]),
                        validated_wav_sha256=str(candidate["wav_sha256"]),
                        repair_action="promote_dual_decode_clarity_candidate",
                        attempt=self._next_segment_quality_attempt(int(segment["id"])),
                        warning_code=warning_code,
                    )
                    if str(promoted["state"]) == SEGMENT_CANDIDATE_PROMOTED:
                        repair_targets.pop(int(segment["id"]), None)
                        self.db.event(
                            "info",
                            "SEGMENT_CANDIDATE_PROMOTED",
                            f"Immutable clarity candidate promoted for {segment['stable_id']}",
                            {
                                "candidate_id": int(candidate["id"]),
                                "repair_round": int(candidate["repair_round"]),
                                "wav_sha256": str(candidate["wav_sha256"]),
                            },
                        )
                    progressed = True
                continue

            if not progressed:
                raise RuntimeError("segment candidate state machine made no progress")
        else:
            raise RuntimeError("segment candidate state machine exceeded its finite transition budget")

        if repair_targets:
            raise RuntimeError("segment candidate state machine stopped with unfinished repairs")
        for item in sorted(final_mismatches, key=lambda row: int(row["seq"])):
            result = last_results.get(int(item["id"]), {})
            verdict = _asr_verdict(result)
            reason = str(result.get("reason", "ASR_INCONCLUSIVE"))
            if (
                reason == ASR_LOCKED_NAME_ANCHOR_MISMATCH
                and bool(result.get("locked_name_review_eligible"))
            ):
                # The repair budget is spent and the name still does not match the
                # transcript's spelling, but the canonical sentence metrics - measured
                # with the name spans removed - are inside their thresholds. Whisper's
                # choice of spelling for a foreign name read with Vietnamese phonemes
                # is not proof of mispronunciation, so this publishes with review
                # evidence rather than blocking the chapter forever.
                segment_id = int(item["id"])
                self.db.mark_asr_result(
                    segment_id,
                    passed=True,
                    transcript=str(result.get("transcript", "")),
                    similarity=float(result.get("similarity", 0.0)),
                    wer=float(result.get("wer", 1.0)),
                    warning_code=ASR_LOCKED_NAME_ANCHOR_REVIEW,
                )
                self._record_segment_audio_gate(
                    item,
                    result,
                    verdict=QUALITY_VERDICT_PASS,
                    confirmation=bool(result.get("confirmation_decode", False)),
                    decode_evidence=artifact_history(item),
                )
                self.db.mark_verified(
                    segment_id,
                    warning_code=ASR_LOCKED_NAME_ANCHOR_REVIEW,
                )
                self.db.event(
                    "warning",
                    ASR_LOCKED_NAME_ANCHOR_REVIEW,
                    f"Locked-name pronunciation needs a listen for {item['stable_id']}",
                    {
                        "segment_id": segment_id,
                        "similarity": float(result.get("similarity", 0.0)),
                        "wer": float(result.get("wer", 1.0)),
                        "transcript": str(result.get("transcript", ""))[:400],
                        "anchors": [
                            {
                                "surface": anchor.get("matched_surface"),
                                "spoken_form": anchor.get("canonical_spoken_form"),
                                "heard": anchor.get("aligned_tokens"),
                            }
                            for anchor in (
                                result.get(LOCKED_NAME_ANCHOR_METRICS_KEY) or {}
                            ).get("anchors", [])
                            if not anchor.get("matched")
                        ],
                    },
                )
                continue
            if (
                reason
                not in {
                    ACTIVE_CEILING_ENDPOINT_REPAIR_REASON,
                    ASR_LOCKED_NAME_ANCHOR_MISMATCH,
                }
                and not self._segment_has_non_asr_failure_evidence(item)
                and (
                    asr_verdict_is_unverifiable(str(item["text"]))
                    or asr_answer_is_about_other_audio(str(reason))
                )
            ):
                # Cùng lý do như chỗ trên: mã thật nằm trong `reason`, nên đừng cứng hoá
                # một trong hai. Nhánh còn lại vẫn phải là hằng số, vì ở đó `reason` nói về
                # một chuyện khác - văn bản quá ngắn để Whisper phán xử, không phải phiên bản
                # bất khả.
                unanswerable_warning = (
                    str(reason).strip()
                    if asr_answer_is_about_other_audio(str(reason))
                    else ASR_UNVERIFIABLE_SHORT_TEXT
                )
                # Whisper was asked a question it has no way to answer. Measured over 4528
                # committed segments, a reference under ASR_MIN_VERIFIABLE_CHARS gets a
                # median similarity of 0.27 against 0.94 for a normal sentence, fails the
                # threshold 75% of the time against 0.2%, and returns a transcript more than
                # three times too long in 30% of cases - the rank label "SSS" came back as a
                # request to subscribe to a YouTube channel, which is what Whisper was
                # trained on. One engine produced every one of those segments, so that gap
                # is the verifier failing, not the reading.
                #
                # Treated exactly like a locked-name anchor: the gate records a pass, the
                # segment carries a warning, and the quality report asks a human to listen.
                # Failing instead would keep a chapter unpublished because a question was
                # unanswerable - and would do it to every rank label, heading and gasp in
                # the book.
                self._record_segment_audio_gate(
                    item,
                    result,
                    verdict=QUALITY_VERDICT_PASS,
                    confirmation=bool(result.get("confirmation_decode", False)),
                    decode_evidence=artifact_history(item),
                )
                self.db.mark_asr_result(
                    int(item["id"]),
                    passed=True,
                    transcript=str(result.get("transcript", "")),
                    similarity=float(result.get("similarity", 0.0)),
                    wer=float(result.get("wer", 1.0)),
                    warning_code=unanswerable_warning,
                )
                self.db.mark_verified(
                    int(item["id"]),
                    warning_code=unanswerable_warning,
                )
                self.db.event(
                    "warning",
                    ASR_UNVERIFIABLE_SHORT_TEXT,
                    f"Too little text for ASR to judge {item['stable_id']}; needs a listen",
                    {
                        "segment_id": int(item["id"]),
                        "text": str(item["text"]),
                        "transcript": str(result.get("transcript", ""))[:400],
                        "similarity": float(result.get("similarity", 0.0)),
                    },
                )
                continue
            warning = (
                reason
                if verdict == ASR_INCONCLUSIVE
                or reason
                in {
                    ACTIVE_CEILING_ENDPOINT_REPAIR_REASON,
                    ASR_LOCKED_NAME_ANCHOR_MISMATCH,
                }
                else "ASR_MISMATCH_UNRESOLVED"
            )
            severe = bool(result.get("severe", False))
            if severe:
                warning = "ASR_SEVERE_MISMATCH"
            if bool(result.get("artifact_valid_for_asr_gate", True)):
                self._record_segment_audio_gate(
                    item,
                    result,
                    verdict=(
                        ASR_INCONCLUSIVE
                        if verdict == ASR_INCONCLUSIVE
                        else QUALITY_VERDICT_FAIL
                    ),
                    confirmation=bool(result.get("confirmation_decode", False)),
                    decode_evidence=artifact_history(item),
                )
            self.db.mark_asr_result(
                int(item["id"]), passed=False, transcript=str(result.get("transcript", "")),
                similarity=float(result.get("similarity", 0.0)), wer=float(result.get("wer", 1.0)),
                warning_code=warning,
            )
            if self._listener_ruled_on_this_take(item):
                # The third gate with the same blindness, and the one that survived the
                # first two fixes. A person listened to this exact recording and let it
                # stand; the verifier then re-derives its own verdict from the transcript
                # and overrules them, because nothing here has ever consulted the
                # acceptance table. alpha.47 showed it after the other two were fixed:
                # chapter 3 was cleared, the resume ran, and c00003_s0000029 came back
                # failed with "Locked-name pronunciation remained mismatched after all
                # repair rounds" - which is true, and is exactly what the listener already
                # heard and accepted.
                #
                # The warning stays on the row and the failed ASR result is still recorded,
                # because the machine did not change its mind. Only the status is left
                # alone, which is what an acceptance means everywhere else.
                self.log(
                    f"Segment {item['stable_id']} vẫn lệch ASR, nhưng chủ sách đã nghe "
                    "đúng bản thu này và chấp nhận; giữ nguyên trạng thái."
                )
                continue
            self.db.mark_failed(
                int(item["id"]),
                (
                    "ASR could not produce a trustworthy verdict; refusing to publish"
                    if verdict == ASR_INCONCLUSIVE
                    else (
                        "Active endpoint remained at the TTS frame ceiling after all repair rounds"
                        if reason == ACTIVE_CEILING_ENDPOINT_REPAIR_REASON
                        else (
                            "Locked-name pronunciation remained mismatched after all repair rounds"
                            if reason == ASR_LOCKED_NAME_ANCHOR_MISMATCH
                            else "ASR mismatch remained after all configured repair rounds"
                        )
                    )
                ),
                warning_code=warning,
            )
            self.db.event(
                "error",
                warning,
                f"Mandatory content QA blocks publication for {item['stable_id']}",
                {
                    "chapter": str(chapter["title"]),
                    "text": str(item["text"]),
                    "transcript": str(result.get("transcript", "")),
                    "similarity": float(result.get("similarity", 0.0)),
                    "wer": float(result.get("wer", 1.0)),
                    "verdict": verdict,
                },
            )

    def _safe_export_reports(self, *, incremental: bool) -> None:
        try:
            self._export_reports(incremental=incremental)
        except Exception as exc:  # noqa: BLE001
            try:
                self.db.event(
                    "warning",
                    "QUALITY_REPORT_EXPORT_FAILED",
                    f"Could not export the incremental quality report: {exc}",
                )
            except Exception:  # noqa: BLE001
                logging.exception("Could not record quality report export failure")

    def refresh_terminal_reports(self) -> None:
        """Refresh JSON snapshots after the terminal DB state and event are committed.

        This deliberately uses only the report exporter. The worker owns the
        unrecoverable-error transition and must isolate any write failure so the
        original pipeline exception remains authoritative.
        """
        self._export_reports(incremental=True)

    @classmethod
    def refresh_terminal_reports_without_runtime(
        cls,
        *,
        paths: ProjectPaths,
        db: ProjectDB,
        settings: dict[str, Any],
    ) -> None:
        """Refresh reports before a normal pipeline instance can be constructed.

        The reporting view intentionally bypasses ``__init__`` so startup-error
        reporting cannot construct resource managers, TTS, perceptual QA, or model
        backends. ``_export_reports`` needs only these report-specific attributes.
        """
        reporter = object.__new__(cls)
        reporter.paths = paths
        reporter.db = db
        reporter.settings = settings
        reporter.quality_policy = build_quality_policy(settings)
        reporter.quality_policy_hash = quality_policy_hash(reporter.quality_policy)
        reporter._export_reports(incremental=True)

    def _export_reports(self, *, incremental: bool = False) -> None:
        book_levels = getattr(self, "_book_levels", None)
        if book_levels is None:
            try:
                book_levels = json.loads((self.paths.reports / "levelQa.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
        segments = [dict(row) for row in self.db.list_segments()]
        chapters = self.db.list_chapters()
        segments_by_chapter: dict[int, list[dict[str, Any]]] = {}
        for segment in segments:
            segments_by_chapter.setdefault(int(segment["chapter_id"]), []).append(segment)
        chapter_quality: list[dict[str, Any]] = []
        for chapter in chapters:
            artifact = self.db.artifact_by_key(f"chapter_mp3:{chapter['chapter_index']}")
            metadata: dict[str, Any] = {}
            if artifact is not None:
                try:
                    decoded_metadata = json.loads(str(artifact["metadata_json"] or "{}"))
                except json.JSONDecodeError:
                    decoded_metadata = {}
                if isinstance(decoded_metadata, dict):
                    metadata = decoded_metadata

            latest_check = self.db.latest_quality_check(
                scope=QUALITY_SCOPE_CHAPTER,
                stage=CHAPTER_QUALITY_STAGE,
                chapter_id=int(chapter["id"]),
            )
            latest_quality_check: dict[str, Any] | None = None
            if latest_check is not None:
                try:
                    check_metrics = json.loads(str(latest_check["metrics_json"] or "{}"))
                except json.JSONDecodeError:
                    check_metrics = {}
                if not isinstance(check_metrics, dict):
                    check_metrics = {}
                try:
                    failure_codes = json.loads(str(latest_check["failure_codes_json"] or "[]"))
                except json.JSONDecodeError:
                    failure_codes = []
                if not isinstance(failure_codes, list):
                    failure_codes = []
                latest_quality_check = {
                    "verdict": str(latest_check["verdict"]),
                    "artifact_sha256": str(latest_check["artifact_sha256"]),
                    "policy_hash": str(latest_check["policy_hash"]),
                    "policy_version": int(latest_check["policy_version"]),
                    "attempt": int(latest_check["attempt"]),
                    "metrics": check_metrics,
                    "failure_codes": failure_codes,
                    "repair_action": str(latest_check["repair_action"] or ""),
                    "created_at": float(latest_check["created_at"]),
                }

            chapter_segments = segments_by_chapter.get(int(chapter["id"]), [])
            similarities = [
                float(row["asr_similarity"])
                for row in chapter_segments
                if row["asr_similarity"] is not None
            ]
            word_error_rates = [
                float(row["asr_wer"])
                for row in chapter_segments
                if row["asr_wer"] is not None
            ]
            blocking_segment_warnings = self._high_quality_blocking_segment_warnings(
                chapter_segments
            )
            # Ràng buộc thứ ba của cơ chế tự cho qua: **không im lặng**. Chủ sách ra lệnh
            # không phải nghe, chứ không ra lệnh không được biết - và một chương xuất bản
            # mang bản thu chưa ai xác nhận mà không nói ra thì con số `passed` ở đầu báo
            # cáo đang nói quá về chính nó.
            #
            # Đếm ở đây chứ không ở lúc cấp phép, vì con số phải đúng **lúc đọc báo cáo**:
            # một người nghe sau đó và chấp nhận thì đoạn ấy hết là "chưa ai nghe", còn một
            # bản thu bị cắt lại thì chấp nhận cũ vô hiệu và nó cũng hết được tính.
            heard_by_a_person = set(self.db.accepted_segment_warnings())
            accepted_by_machine = set(self.db.machine_accepted_segment_warnings())
            unheard = sorted(
                str(row["stable_id"])
                for row in chapter_segments
                if (str(row["stable_id"]), str(row["wav_sha256"] or "")) in accepted_by_machine
                and (str(row["stable_id"]), str(row["wav_sha256"] or "")) not in heard_by_a_person
            )
            chapter_quality.append(
                {
                    "chapter_id": int(chapter["id"]),
                    "chapter_index": int(chapter["chapter_index"]),
                    "title": str(chapter["title"]),
                    "status": str(chapter["status"]),
                    "last_error": str(chapter["last_error"] or ""),
                    "path": str(artifact["path"] if artifact is not None else chapter["output_mp3"]),
                    "sha256": str(artifact["sha256"] or "") if artifact is not None else "",
                    "artifact_verified": bool(artifact["verified"]) if artifact is not None else False,
                    "current_policy_verified": self.db.chapter_artifact_is_current_qa_verified(
                        int(chapter["chapter_index"])
                    ),
                    "segment_audio_qa_complete": self._chapter_has_current_segment_audio_qa(
                        int(chapter["id"])
                    ),
                    "publishable": self.db.chapter_is_publishable(int(chapter["id"]))
                    and not blocking_segment_warnings,
                    "segment_summary": {
                        "total": len(chapter_segments),
                        "failed": sum(
                            str(row["status"]) == SegmentStatus.FAILED.value
                            for row in chapter_segments
                        ),
                        "warning": sum(
                            bool(row["warning_code"])
                            or str(row["status"]) == SegmentStatus.WARNING.value
                            for row in chapter_segments
                        ),
                        "min_asr_similarity": min(similarities) if similarities else None,
                        "max_asr_wer": max(word_error_rates) if word_error_rates else None,
                        "blocking_warnings": blocking_segment_warnings,
                        # Những đoạn vào sách vì máy tự cho qua và tới giờ vẫn chưa ai
                        # nghe. `scripts/machine_acceptances.py` in ra chúng kèm mốc thời
                        # gian trong MP3, để nghe *nếu muốn* - không có gì đứng chờ.
                        "unheard_segments": unheard,
                    },
                    "quality": metadata.get("quality", {}),
                    "metrics": metadata.get("quality_metrics", {}),
                    "latest_quality_check": latest_quality_check,
                }
            )
        content_checks = self.db.latest_segment_quality_checks(
            SEGMENT_AUDIO_QUALITY_STAGE
        )
        perceptual_checks = self.db.latest_segment_quality_checks(
            SEGMENT_PERCEPTUAL_QUALITY_STAGE
        )
        chapter_indexes = {
            int(chapter["id"]): int(chapter["chapter_index"])
            for chapter in chapters
        }
        content_evidence: list[dict[str, Any]] = []
        for row in segments:
            segment_id = int(row["id"])
            check = content_checks.get(segment_id)
            metrics: dict[str, Any] = {}
            failure_codes: list[Any] = []
            if check is not None:
                try:
                    decoded_metrics = json.loads(str(check["metrics_json"] or "{}"))
                except (TypeError, json.JSONDecodeError):
                    decoded_metrics = {}
                if isinstance(decoded_metrics, dict):
                    metrics = decoded_metrics
                try:
                    decoded_failure_codes = json.loads(
                        str(check["failure_codes_json"] or "[]")
                    )
                except (TypeError, json.JSONDecodeError):
                    decoded_failure_codes = []
                if isinstance(decoded_failure_codes, list):
                    failure_codes = decoded_failure_codes
            wav_sha256 = str(row["wav_sha256"] or "")
            evidence_sha256 = (
                str(check["artifact_sha256"] or "") if check is not None else ""
            )
            verdict = str(check["verdict"]) if check is not None else "missing"
            current_artifact = bool(evidence_sha256 and evidence_sha256 == wav_sha256)
            content_evidence.append(
                {
                    "segment_id": segment_id,
                    "stable_id": str(row["stable_id"]),
                    "chapter_id": int(row["chapter_id"]),
                    "chapter_index": chapter_indexes.get(int(row["chapter_id"])),
                    "seq": int(row["seq"]),
                    "wav_path": str(row["wav_path"] or ""),
                    "wav_sha256": wav_sha256,
                    "evidence_present": check is not None,
                    "evidence_artifact_sha256": evidence_sha256,
                    "current_artifact": current_artifact,
                    "current_policy_verified": (
                        current_artifact and verdict == QUALITY_VERDICT_PASS
                    ),
                    "verdict": verdict,
                    "reason": metrics.get("reason"),
                    "transcript": metrics.get("transcript"),
                    "similarity": metrics.get("similarity"),
                    "wer": metrics.get("wer"),
                    "confirmation_decode": metrics.get("confirmation_decode"),
                    "dual_decode_required": metrics.get("dual_decode_required"),
                    "dual_decode_passed": metrics.get("dual_decode_passed"),
                    "confirmation_verdicts": metrics.get(
                        "confirmation_verdicts",
                        [],
                    ),
                    "decode_failure_reasons": metrics.get(
                        "decode_failure_reasons",
                        [],
                    ),
                    LOCKED_NAME_ANCHOR_METRICS_KEY: metrics.get(
                        LOCKED_NAME_ANCHOR_METRICS_KEY
                    ),
                    "decode_evidence": metrics.get("decode_evidence", []),
                    "pronunciation_delivery_variant": metrics.get(
                        "pronunciation_delivery_variant"
                    ),
                    "spoken_text_sha256": metrics.get("spoken_text_sha256"),
                    "expected_spoken_text_sha256": metrics.get(
                        "expected_spoken_text_sha256"
                    ),
                    "failure_codes": failure_codes,
                    "attempt": int(check["attempt"]) if check is not None else None,
                    "policy_hash": str(check["policy_hash"]) if check is not None else None,
                    "policy_version": (
                        int(check["policy_version"]) if check is not None else None
                    ),
                }
            )
        perceptual_evidence: list[dict[str, Any]] = []
        if self._perceptual_qa_enabled():
            for row in segments:
                segment_id = int(row["id"])
                check = perceptual_checks.get(segment_id)
                metrics: dict[str, Any] = {}
                failure_codes: list[Any] = []
                if check is not None:
                    try:
                        decoded_metrics = json.loads(str(check["metrics_json"] or "{}"))
                    except (TypeError, json.JSONDecodeError):
                        decoded_metrics = {}
                    if isinstance(decoded_metrics, dict):
                        metrics = decoded_metrics
                    try:
                        decoded_failure_codes = json.loads(
                            str(check["failure_codes_json"] or "[]")
                        )
                    except (TypeError, json.JSONDecodeError):
                        decoded_failure_codes = []
                    if isinstance(decoded_failure_codes, list):
                        failure_codes = decoded_failure_codes
                wav_sha256 = str(row["wav_sha256"] or "")
                evidence_sha256 = (
                    str(check["artifact_sha256"] or "") if check is not None else ""
                )
                verdict = str(check["verdict"]) if check is not None else "missing"
                current_artifact = bool(evidence_sha256 and evidence_sha256 == wav_sha256)
                perceptual_evidence.append(
                    {
                        "segment_id": segment_id,
                        "stable_id": str(row["stable_id"]),
                        "chapter_id": int(row["chapter_id"]),
                        "chapter_index": chapter_indexes.get(int(row["chapter_id"])),
                        "seq": int(row["seq"]),
                        "wav_path": str(row["wav_path"] or ""),
                        "wav_sha256": wav_sha256,
                        "evidence_present": check is not None,
                        "evidence_artifact_sha256": evidence_sha256,
                        "current_artifact": current_artifact,
                        "current_policy_verified": (
                            current_artifact and verdict == QUALITY_VERDICT_PASS
                        ),
                        "verdict": verdict,
                        "reason": metrics.get("reason"),
                        "score": metrics.get("score"),
                        "baseline_score": metrics.get("baseline_score"),
                        "baseline_delta": metrics.get("baseline_delta"),

                        "duration_seconds": metrics.get("duration_seconds"),
                        "policy_exemption": metrics.get("policy_exemption"),
                        "review_required": bool(metrics.get("review_required", False)),
                        "failure_codes": failure_codes,
                        "attempt": int(check["attempt"]) if check is not None else None,
                        "policy_hash": str(check["policy_hash"]) if check is not None else None,
                        "policy_version": (
                            int(check["policy_version"]) if check is not None else None
                        ),
                    }
                )
        segments_by_id = {int(row["id"]): row for row in segments}
        candidate_policy_pairs = sorted(
            {
                (int(candidate["segment_id"]), str(candidate["policy_hash"]))
                for candidate in self.db.list_segment_candidates()
            }
        )
        repair_candidate_evidence: list[dict[str, Any]] = []
        for segment_id, policy_hash in candidate_policy_pairs:
            segment = segments_by_id.get(segment_id)
            if segment is None:
                continue
            attempts = self.db.segment_candidate_attempt_summary(
                segment_id,
                policy_hash,
            )
            repair_candidate_evidence.append(
                {
                    "segment_id": segment_id,
                    "stable_id": str(segment["stable_id"]),
                    "chapter_id": int(segment["chapter_id"]),
                    "chapter_index": chapter_indexes.get(int(segment["chapter_id"])),
                    "seq": int(segment["seq"]),
                    "policy_hash": policy_hash,
                    "current_policy": policy_hash == self.quality_policy_hash,
                    "current_wav_path": str(segment["wav_path"] or ""),
                    "current_wav_sha256": str(segment["wav_sha256"] or ""),
                    "promoted": any(
                        str(attempt.get("state")) == SEGMENT_CANDIDATE_PROMOTED
                        for attempt in attempts
                    ),
                    "attempts": attempts,
                }
            )
        warnings = [
            {
                "stable_id": row["stable_id"],
                "chapter_id": row["chapter_id"],
                "seq": row["seq"],
                "text": row["text"],
                "warning_code": row["warning_code"],
                "error": row["error"],
                "asr_text": row["asr_text"],
                "asr_similarity": row["asr_similarity"],
                "asr_wer": row["asr_wer"],
            }
            for row in segments
            if row["status"] in {SegmentStatus.WARNING.value, SegmentStatus.FAILED.value}
            or row["warning_code"]
        ]
        if not incremental:
            export_json_atomic(
                self.paths.output / "characters.json",
                [dict(row) for row in self.db.list_characters()],
            )
            export_json_atomic(
                self.paths.output / "pronunciations.json",
                [dict(row) for row in self.db.list_pronunciations()],
            )
            if self.settings["audio"].get("export_metadata", True):
                export_json_atomic(self.paths.output / "transcript_metadata.json", segments)
        export_json_atomic(self.paths.reports / "review_required.json", warnings)
        export_json_atomic(self.paths.reports / "chapter_quality.json", chapter_quality)
        book = dict(self.db.book())
        quality_passed_count = sum(
            row["status"] == ChapterStatus.COMPLETED.value
            and row["current_policy_verified"]
            and row["segment_audio_qa_complete"]
            and row["publishable"]
            for row in chapter_quality
        )
        failed_count = sum(row["status"] == ChapterStatus.FAILED.value for row in chapter_quality)
        review_count = sum(
            row["status"] != ChapterStatus.FAILED.value
            and not (
                row["status"] == ChapterStatus.COMPLETED.value
                and row["current_policy_verified"]
                and row["segment_audio_qa_complete"]
                and row["publishable"]
            )
            and (
                row["status"] in {
                    ChapterStatus.COMPLETED.value,
                    CHAPTER_REVIEW_STATUS,
                }
                or bool(
                    row.get("latest_quality_check")
                    and row["latest_quality_check"]["verdict"] != QUALITY_VERDICT_PASS
                )
            )
            for row in chapter_quality
        )
        pending_count = len(chapter_quality) - quality_passed_count - failed_count - review_count
        overall_verdict = (
            QUALITY_VERDICT_PASS
            if chapter_quality
            and quality_passed_count == len(chapter_quality)
            else "fail"
            if failed_count
            else "review"
        )
        export_json_atomic(
            self.paths.reports / "audiobook_quality_report.json",
            {
                "schema_version": 1,
                "policy": {
                    "policy_hash": self.quality_policy_hash,
                    "policy_version": QUALITY_POLICY_VERSION,
                    "definition": self.quality_policy,
                },
                "book": {
                    "title": str(book["title"]),
                    "status": str(book["status"]),
                    "stage": str(book["stage"]),
                    "overall_verdict": overall_verdict,
                    "chapters_total": len(chapter_quality),
                    "passed": quality_passed_count,
                    "review": review_count,
                    "failed": failed_count,
                    "pending": max(0, pending_count),
                },
                "global_gates": {
                    "casting_finalized": self.db.casting_is_finalized(),
                    "segment_audio_qa_complete": bool(chapter_quality)
                    and all(row["segment_audio_qa_complete"] for row in chapter_quality),
                    "all_chapters_publishable": bool(chapter_quality)
                    and all(row["publishable"] for row in chapter_quality),
                    "text_segmentation_fingerprint": self.quality_policy[
                        "stage_fingerprints"
                    ][TEXT_SEGMENTATION_STAGE],
                    "analysis_casting_fingerprint": self.quality_policy[
                        "stage_fingerprints"
                    ][ANALYSIS_CASTING_STAGE],
                },
                "review_required": {
                    "chapters": [
                        row
                        for row in chapter_quality
                        if row["status"] != ChapterStatus.COMPLETED.value
                        or not row["current_policy_verified"]
                        or not row["segment_audio_qa_complete"]
                        or not row["publishable"]
                    ],
                    "segments": warnings,
                },
                "segment_content_evidence": content_evidence,
                "segment_perceptual_evidence": perceptual_evidence,
                "segment_repair_candidates": repair_candidate_evidence,
                "chapters": chapter_quality,
                "book_levels": book_levels,
            },
        )
        export_json_atomic(
            self.paths.reports / "runtime_events.json",
            [dict(row) for row in self.db.list_events()],
        )
