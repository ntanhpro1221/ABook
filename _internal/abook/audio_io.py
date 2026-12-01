from __future__ import annotations

import hashlib
import json
import math
import os
import re
from dataclasses import asdict, dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from scipy.ndimage import uniform_filter1d

from .audio_transform_contract import (
    POSTPROCESS_OUTPUT_CODEC,
    POSTPROCESS_OUTPUT_SAMPLES_FIELD,
    POSTPROCESS_SAMPLE_COUNT_RELATIVE_TOLERANCE,
    POSTPROCESS_SOURCE_SAMPLE_RATE_FIELD,
    POSTPROCESS_SOURCE_SAMPLES_FIELD,
    POSTPROCESS_TEMPO_FACTOR,
)
from .io_utils import _replace_with_retry, atomic_write_text, ffmpeg_executable, run_hidden, sha256_file
from .text_processing import (
    SYLLABLE_DURATION_OUTLIER_METRIC,
    SYLLABLE_DURATION_RATIO_METRIC,
    VIETNAMESE_UNITS,
    vietnamese_number_words,
)
from . import voice_balance


class AudioQualityError(RuntimeError):
    pass


class ChapterQualityError(AudioQualityError):
    def __init__(
        self,
        message: str,
        *,
        artifact_sha256: str | None = None,
        metrics: dict[str, Any] | None = None,
        failure_codes: Iterable[str] = (),
        review_required: bool = False,
    ) -> None:
        super().__init__(message)
        self.artifact_sha256 = str(artifact_sha256 or "").strip() or None
        self.metrics = dict(metrics or {})
        self.failure_codes = tuple(str(code) for code in failure_codes if str(code))
        self.review_required = bool(review_required)


CHAPTER_DURATION_HARD_TOLERANCE_SECONDS = 0.10
# Chọn từ bộ câu hiệu chuẩn 73 phon, trước phép thử sách: +5 dB cho khoảng 77,8 phon.
MASTER_GAIN_DB = 5.0
CHAPTER_LOUDNESS_REVIEW_TOLERANCE_LU = 0.30
LOUDNESS_REVIEW_FLAG_PREFIX = "loudness delta"


def chapter_review_flags_that_block(review_flags) -> list:
    """LUFS chỉ chẩn đoán; lỗi khoảng lặng, mối nối và đỉnh vẫn chặn như cũ.

    Các preset cân bằng phon có LUFS khác nhau. Không ép chương về cùng LUFS;
    pipeline vẫn ghi mọi cờ trong CHAPTER_QA_REVIEW_FLAGS.
    """
    return [
        flag
        for flag in review_flags
        if not str(flag).startswith(LOUDNESS_REVIEW_FLAG_PREFIX)
    ]
CHAPTER_TRUE_PEAK_HARD_MARGIN_DB = 0.50
CHAPTER_TRUE_PEAK_REVIEW_MARGIN_DB = 0.15
CHAPTER_CLIPPING_HARD_FRACTION = 0.0001
CHAPTER_DC_OFFSET_HARD = 0.05
CHAPTER_DC_OFFSET_REVIEW = 0.01
CHAPTER_MIN_RMS = 0.0001
CHAPTER_FLAT_TOP_DERIVATIVE = 0.0001
CHAPTER_FLAT_TOP_RELATIVE_LEVEL = 0.995
CHAPTER_FLAT_TOP_HARD_SECONDS = 0.010
CHAPTER_FLAT_TOP_REVIEW_SECONDS = 0.002
CHAPTER_SILENCE_FRAME_SECONDS = 0.020
CHAPTER_SILENCE_FLOOR_DBFS = -65.0
CHAPTER_DROPOUT_HARD_SECONDS = 5.0
CHAPTER_DROPOUT_REVIEW_SECONDS = 1.0
CHAPTER_EDGE_SILENCE_REVIEW_SECONDS = 2.0
# A take can open or close with dead air the assembler never asked for. It is rare and it is
# not the take's fault: identical text and identical spoken form, a different generation seed,
# and a leading ellipsis that the engine holds for twice as long. Measured over 841 takes of
# alpha.48 the leading silence is p50 0.11s, p99 0.22s, and exactly two takes exceed 0.5s.
# Those two are what pushed chapter 8 over the one-second chapter limit, on top of the 0.38s
# break and the previous take's tail.
#
# Capped rather than regenerated: alpha.46 drew a different seed for the same sentence and
# still opened with 0.51s, so a retry is not reliably a cure. Capped rather than removed: a
# line that opens on an ellipsis is meant to hesitate, and 0.35s in front of a 0.38s break
# still reads as one.
SEGMENT_EDGE_SILENCE_CAP_SECONDS = 0.35
# A pause *inside* a take, capped by what this book's own reading actually does. Measured
# over all 10,869 silences in alpha.53's 948 takes: median 0.04s, 99th percentile 0.60s,
# 99.5th 0.64s. Ten gaps in the whole book exceed 0.8s and exactly one exceeds 1.0s - the
# 1.20s after "công bằng" in chapter 10, which the owner picked out by ear as a dead spot.
#
# So this threshold is set by the distribution, not by the chapter check it happens to
# satisfy. Setting it just under CHAPTER_DROPOUT_REVIEW_SECONDS would be tuning the audio to
# silence an alarm; 0.65s says "longer than this book ever pauses on purpose" and leaves the
# other 99.5% of its prosody exactly as the voice performed it.
SEGMENT_INTERNAL_SILENCE_CAP_SECONDS = 0.65
CHAPTER_JOIN_WINDOW_SECONDS = 0.001
CHAPTER_JOIN_JUMP_HARD = 0.70
CHAPTER_JOIN_JUMP_REVIEW = 0.18


@dataclass(frozen=True, slots=True)
class ChapterQualityMetrics:
    expected_duration_seconds: float
    decoded_duration_seconds: float
    duration_error_seconds: float
    sample_rate: int
    channels: int
    mastering_input_lufs: float
    mastering_input_true_peak_db: float
    integrated_loudness_lufs: float
    true_peak_db: float
    loudness_range_lu: float
    rms: float
    peak: float
    clipping_fraction: float
    dc_offset: float
    flat_top_fraction: float
    longest_flat_top_seconds: float
    leading_silence_seconds: float
    trailing_silence_seconds: float
    longest_unexpected_silence_seconds: float
    max_join_jump: float
    max_join_jump_dbfs: float | None
    hard_failures: tuple[str, ...]
    review_flags: tuple[str, ...]
    # What the assembler trimmed off the takes' edges before joining them. Empty on almost
    # every chapter. Recorded because silently altering delivered audio and leaving no trace
    # is how a defect becomes a mystery three versions later.
    trimmed_segment_edges: tuple[str, ...] = ()
    master_gain_db: float = MASTER_GAIN_DB
    limiter_reduced_fraction: float = 0.0
    limiter_reduced_seconds: float = 0.0
    limiter_max_reduction_db: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ChapterAssemblyResult:
    checksum: str
    quality: ChapterQualityMetrics
    timeline: tuple[tuple[float, float], ...] = ()


def delivery_gain_copy(source: Path, destination: Path, delta_db: float, settings: dict[str, Any]) -> float:
    """Bù mức trên bản giao, giữ số mẫu và trần đỉnh; không sửa bản thu đã QA."""
    audio, rate = sf.read(source, dtype="float32")
    peak = float(np.max(np.abs(audio)))
    safe = float(settings["audio"].get("segment_peak_dbfs", -2))-20*np.log10(max(peak, 1e-12))
    gain = min(delta_db, max(0.0, safe))
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.with_suffix(".part.wav")
    sf.write(temp, audio*10**(gain/20), rate, subtype="PCM_16")
    os.replace(temp, destination)
    return gain


LOUDNESS_BLOCK_SECONDS = 0.4
RATE_HARD_MIN_FACTOR = 0.55
RATE_HARD_MAX_FACTOR = 1.50
# Sàn nhịp theo ÂM TIẾT mỗi giây (từ = âm tiết), đo trên 8.301 bản thu đã qua của lô 1–3
# (2026-09-10): p0.5 3,22 · p1 3,51 · p2 3,76 · p50 4,67 · p98 6,07. Lấy p2, cùng cách chọn
# sàn 12,5 chars/s; mọi nhãn pace dùng chung sàn normal. Xem
# `pace_is_outlier` cho lý do có hai thước.
PACE_SYLLABLES_PER_SECOND_FLOOR = 3.75
VIENEU_V3_CODEC_SAMPLE_RATE = 48_000
VIENEU_V3_CODEC_SAMPLES_PER_FRAME = 3_840
VIENEU_V3_FRAME_SECONDS = VIENEU_V3_CODEC_SAMPLES_PER_FRAME / VIENEU_V3_CODEC_SAMPLE_RATE
MIN_GENERATION_FRAMES = 48
MAX_GENERATION_FRAMES = 300
GENERATION_PADDING_SECONDS = 2.0
MIN_GENERATION_SECONDS = 3.0
MIN_VALIDATION_SECONDS = 5.0
VALIDATION_PADDING_SECONDS = 8.0
DEFAULT_PACE_LOWER_BOUND = 10.5
# Khoá bảng cân bằng giọng của giọng đọc đoạn này (`voice_balance.voice_key`), ghi vào hàng đoạn
# trước ngân sách sinh và trước độ to (`synthesize_atomic`). Hàng trong DB chỉ mang
# `voice_profile_id`; vắng trường này thì không biết giọng nào, và độ to hằng số không áp được.
VOICE_BALANCE_FIELD = "voice_balance_key"


def _voice_balance_key(segment: Any) -> str:
    """Khoá giọng trong hàng đoạn, rỗng khi hàng không mang nó.

    Không dùng `_segment_value`: hàng `sqlite3.Row` báo thiếu cột bằng `IndexError`, không phải
    `KeyError`, và mọi hàng đi thẳng từ DB (ghép chương, recovery) đều thiếu cột này.
    """
    if segment is None:
        return ""
    try:
        value = segment[VOICE_BALANCE_FIELD]
    except (IndexError, KeyError, TypeError):
        return ""
    return str(value or "")


SHORT_UTTERANCE_MAX_WORDS = 2
SHORT_UTTERANCE_MAX_SPEAKABLE_CHARS = 8
SHORT_UTTERANCE_MIN_GENERATION_FRAMES = 12
SHORT_UTTERANCE_MAX_GENERATION_FRAMES = 24
SEGMENT_ENDPOINT_WINDOW_SECONDS = 0.020
# A zero boundary sample can hide an abrupt take (e.g. a prior 1 ms fade).
# Measured on 3,283 verified takes: 5 ms head/tail RMS p99.9 = .00153/.02295;
# .05 flags four takes (.122%), including the .17955 onset that broke a join.
SEGMENT_EDGE_WINDOW_SECONDS = 0.005
SEGMENT_EDGE_MAX_RMS = 0.05
TTS_ACTIVE_ONSET = "TTS_ACTIVE_ONSET"
TTS_ACTIVE_OFFSET = "TTS_ACTIVE_OFFSET"
TTS_CLIPPING = "TTS_CLIPPING"
# A signal-gate refusal that still holds the whole reading. An edge pop is cosmetic: the words
# are all there and only a reseed can remove it (docs/ONSET_CLICK.md - fading 5-10 ms eats the
# first consonant). Clipping is worse - the distortion is in the waveform - but it is still
# speech. Every other refusal (empty, NaN, silent, too short/long, pace far outside the safe
# band) is fatal: nothing worth keeping, so nothing is written.
SIGNAL_EDGE_CODES = frozenset({TTS_ACTIVE_ONSET, TTS_ACTIVE_OFFSET})
SIGNAL_REJECTION_CLASS_EDGE = "edge"
SIGNAL_REJECTION_CLASS_CLIPPED = "clipped"
SIGNAL_REJECTION_CLASS_UNKNOWN = "unknown"
SIGNAL_EDGE_KEPT_FIELD = "signal_edge_kept"
SIGNAL_EDGE_ACCEPTANCE_FIELD = "signal_edge_acceptance"
TTS_SIGNAL_EDGE_KEPT = "TTS_SIGNAL_EDGE_KEPT"


class SignalRejectedTake(AudioQualityError):
    """The signal gate refused this take, but a canonical PCM_16 copy of it is on disk.

    The copy has the same format, gain and peak cap as a passing take and lives at `path`,
    never at the caller's output path. `metrics` holds every measurement a passing take
    would carry plus `signal_rejected`, `rejection_code`, `rejection_class` and
    `rejection_reason`, so a later take is ranked against real numbers, not missing ones.
    """

    def __init__(self, message: str, *, code: str, rejection_class: str, path: Path,
                 checksum: str, metrics: dict[str, Any]) -> None:
        super().__init__(message)
        self.code = code
        self.rejection_class = rejection_class
        self.path = path
        self.checksum = checksum
        self.metrics = metrics
        self.seed: int | None = None  # the engine's seed, filled in by the coordinator


def signal_rejection_code(message: str) -> str | None:
    """The retainable gate code a validator message starts with, if any."""
    head = str(message).split(":", 1)[0].strip()
    return head if head in SIGNAL_EDGE_CODES or head == TTS_CLIPPING else None


def rejected_take_path(path: Path) -> Path:
    """Where a refused take is kept: beside the requested output, never over it."""
    return path.with_name(path.stem + ".rejected" + path.suffix)


def is_edge_kept_take(signal: Any, policy_hash: str | None, wav_sha256: str | None = None) -> bool:
    """A take kept, after every attempt, only for an edge pop - under this same policy.

    Such a take is judged without the edge gate on resume: reseeding under the same policy
    would replay the same attempts and end with the same take. Another policy re-judges it.
    """
    kept = bool(
        isinstance(signal, dict)
        and signal.get(SIGNAL_EDGE_KEPT_FIELD)
        and signal.get("signal_rejected")
        and signal.get("rejection_class") == SIGNAL_REJECTION_CLASS_EDGE
        and policy_hash
        and signal.get("generation_policy_hash") == policy_hash
    )
    if not kept:
        return False
    if SIGNAL_EDGE_ACCEPTANCE_FIELD not in signal:
        return True
    receipt = signal[SIGNAL_EDGE_ACCEPTANCE_FIELD]
    return bool(
        isinstance(receipt, dict)
        and wav_sha256
        and receipt.get("wav_sha256") == wav_sha256
        and receipt.get("policy_hash") == policy_hash
        and receipt.get("code") in SIGNAL_EDGE_CODES
        and receipt.get("code") == signal_rejection_code(str(signal.get("rejection_reason") or ""))
        and receipt.get("reason") == signal.get("rejection_reason")
        and not signal.get("quality_pending")
    )


def accepted_edge_signal(
    signal: Any, policy_hash: str | None, wav_sha256: str, *, accepted: bool = False,
) -> dict[str, Any] | None:
    """Bind an explicit edge acceptance, or a committed refusal reason, to these exact bytes.

    `accepted` is supplied only for a verified/warning checkpoint. A refused attempt still
    awaiting quality checks never grants this authority. Other signal failures remain fatal.
    """
    if not isinstance(signal, dict) or signal.get("quality_pending"):
        return None
    if SIGNAL_EDGE_ACCEPTANCE_FIELD in signal:
        return dict(signal) if is_edge_kept_take(signal, policy_hash, wav_sha256) else None
    code = signal_rejection_code(str(signal.get("rejection_reason") or ""))
    if not (
        signal.get("signal_rejected")
        and code in SIGNAL_EDGE_CODES
        and signal.get("rejection_class", SIGNAL_REJECTION_CLASS_EDGE) == SIGNAL_REJECTION_CLASS_EDGE
        and policy_hash and signal.get("generation_policy_hash") == policy_hash
        and wav_sha256
        and (accepted or is_edge_kept_take(signal, policy_hash))
    ):
        return None
    return {
        **signal,
        SIGNAL_EDGE_KEPT_FIELD: True,
        "rejection_class": SIGNAL_REJECTION_CLASS_EDGE,
        "rejection_code": code,
        SIGNAL_EDGE_ACCEPTANCE_FIELD: {
            "wav_sha256": wav_sha256, "policy_hash": policy_hash,
            "code": code, "reason": signal["rejection_reason"],
        },
    }

# What one pause costs, fitted on committed segments rather than chosen. Regressing
# duration on (speakable characters, pause groups) over 4095 of them gives 0.060 s per
# character - a pure speech rate of 16.6 chars/s - and 0.276 s per pause.
#
# Groups, not marks. Three models were fitted and the flat per-mark one left the corrected
# rate still correlated with punctuation density at +0.32, over-crediting dense text; a
# three-class model weighting sentence ends above clause breaks fitted marginally better by
# R-squared and was worse still at +0.38. Counting a run of adjacent punctuation as one
# pause left +0.12, because ") :" or " - " is one silence however many characters spell it.
# R-squared was not the objective: removing the confound was, and the best-fitting model was
# the second worst at it.
#
# The figure was 0.281 while syllable hyphens still counted as pauses. Excluding them moved
# it only to 0.276, because in-word hyphens are rare across the corpus - they are
# concentrated in the few segments carrying a transliterated term, which is exactly why
# those segments and only those were failing.
PAUSE_GROUP_SECONDS = 0.276
REPEATED_UTTERANCE_METRIC = "repeated_utterance_score"
# F4: p99.9 duration ratios from the frozen four-book snapshot (repeat_design.md 3.1).
# The denominator is the preset's frozen median in voice_balance, never the current
# book. Unknown presets have no opinion. This metric only advances alias repair;
# it never fails a take or changes its frame budget.
SYLLABLE_DURATION_THRESHOLDS = ((5, 7, 1.81), (8, 12, 1.52))
# Above this, the two sides of the longest internal silence are saying the same thing.
#
# The owner heard "Mẹ kiếp!" read twice and asked why a real defect was not being fixed. The
# waveform shows it plainly - two syllables, 0.72s of silence, the same two syllables again -
# but nothing in the system saw it: ASR skips a six-character line, the pace gate skips
# anything under rate_check_min_chars, and the duration ceiling for that text is 9.30s.
#
# Duration alone cannot catch it. Measured over the book's 132 short segments, the doubled
# take ranks ninth in seconds-per-character, behind "C", "B" and "—RẦM!!", so any ceiling
# tight enough would reject single letters and sound effects. Energy envelope alone does not
# separate it either: it came 3rd by autocorrelation and outside the top 12 by half
# similarity.
#
# Comparing the MFCCs of the two halves does separate it, and cleanly. Over the 613 segments
# in this book with a long enough internal silence to split, the doubled take scores 0.441
# and ranks first; the next is 0.244 and the rest fall away. A sentence with an ordinary
# pause says different things either side, so its halves do not match. 0.35 sits in the gap
# with room on both sides and flags nothing else in the book.
REPEATED_UTTERANCE_THRESHOLD = 0.35
REPEATED_UTTERANCE_MIN_GAP_SECONDS = 0.25
REPEATED_UTTERANCE_SILENCE_DBFS = -30.0
REPEATED_UTTERANCE_HOP_SECONDS = 0.02
REPEATED_UTTERANCE_MIN_HALF_FRAMES = 4
PAUSE_GROUP_PATTERN = re.compile(r"[.!?…,;:()\[\]{}\-–—/\"'“”‘’]+")
# A hyphen joining two letters marks a syllable inside a transliterated word, not a silence.
SYLLABLE_HYPHEN_PATTERN = re.compile(r"(?<=[^\W\d_])[-–—](?=[^\W\d_])", re.UNICODE)
MIN_SPEECH_SECONDS = 0.05

# The pause budget may never claim more of a segment than this. Across the 3803 committed
# segments long enough for the rate check, the budget reached 52% of duration at the 99.9th
# percentile and 58.5% at most, so this cap is above anything real speech produced.
#
# It exists for the audio that is not real speech. Without it a segment that is mostly
# silence gets almost its whole duration subtracted, and the tiny remainder turns a slow
# reading into an enormous rate - the check would then report "far too fast" for a segment
# whose actual fault is that it is barely speaking at all.
MAX_PAUSE_FRACTION = 0.60

# Đo khoảng lặng có thật để chặn ngân sách nghỉ ở cận TRÊN. Xem `measured_silence_seconds`.
PACE_SILENCE_FRAME_SECONDS = 0.010
# Ngưỡng so với ĐỈNH của chính bản thu, không phải dBFS tuyệt đối: `atomic_write_wav` gọi
# `validate_audio_array` hai lần, một lần trước khi cân âm lượng và một lần sau, và phép đo
# phải cho cùng một câu trả lời ở cả hai lần - nếu không, cùng một bản thu sẽ đạt ở lần này
# và trượt ở lần kia. Nhân một hệ số vào toàn sóng âm không đổi tỉ số rms/đỉnh.
#
# -35 dB dưới đỉnh: đo trên 3000 đoạn đã chốt, ngưỡng này cắt ngân sách của 274 đoạn còn -30
# cắt 140 và -40 cắt 389. Ba ngưỡng cho cùng một kết luận về những câu đang bị mất (khoảng
# lặng thật 0,39-0,53 giây ở chỗ ngân sách đòi 1,20-1,34), nên chọn cái ở giữa.
PACE_SILENCE_FLOOR_BELOW_PEAK_DB = -35.0
# Ngắn hơn thế không phải một lần nghỉ mà là một khe giữa hai âm trong cùng một từ.
PACE_SILENCE_MIN_GAP_SECONDS = 0.05


def measured_silence_seconds(audio: Any, sample_rate: int) -> float:
    """Số giây giọng đọc thật sự im trong bản thu này.

    Thước thứ hai của phép kiểm nhịp, cho riêng cận TRÊN. Ngân sách nghỉ theo dấu câu là một
    phỏng đoán chỉnh chuẩn trên câu dài; ở câu thoại ngắn nó chạm trần `MAX_PAUSE_FRACTION`,
    ăn 60% thời lượng và thổi nhịp từ ~16 lên ~30 kt/s. Ba đoạn của cuốn 2 mất hẳn bản thu vì
    thế (chương 082, 131, 090), sau 11-22 lần thử đều cho cùng một con số - không phải xui mà
    là số học.

    Tổng các quãng liên tiếp nằm dưới `PACE_SILENCE_FLOOR_BELOW_PEAK_DB` so với đỉnh và dài
    hơn `PACE_SILENCE_MIN_GAP_SECONDS`. Tính cả khoảng lặng ở hai đầu: chặn chỉ được phép nới
    tay, nên đo rộng là đo an toàn.
    """
    array = np.asarray(audio, dtype=np.float32)
    if array.ndim == 2 and 1 in array.shape:
        array = array.reshape(-1)
    if array.ndim != 1 or array.size == 0 or sample_rate <= 0:
        return 0.0
    peak = float(np.max(np.abs(array)))
    if peak <= 0.0:
        return float(array.size / sample_rate)
    hop = max(1, int(round(sample_rate * PACE_SILENCE_FRAME_SECONDS)))
    usable = array.size - array.size % hop
    if usable < hop:
        return 0.0
    frames = array[:usable].reshape(-1, hop).astype(np.float64)
    rms = np.sqrt(np.maximum((frames**2).mean(axis=1), 1e-20))
    quiet = 20.0 * np.log10(rms / peak) < PACE_SILENCE_FLOOR_BELOW_PEAK_DB
    if not bool(quiet.any()):
        return 0.0
    padded = np.concatenate(([False], quiet, [False]))
    edges = np.flatnonzero(padded[1:] != padded[:-1])
    runs = edges[1::2] - edges[0::2]
    frame_seconds = hop / sample_rate
    # So bằng SỐ KHUNG, không bằng giây: 5 x 0.01 không đúng bằng 0.05 trong số thực nhị phân,
    # và một quãng đúng bằng ngưỡng thì được tính hay không sẽ tùy vào lỗi làm tròn.
    min_frames = max(1, int(round(PACE_SILENCE_MIN_GAP_SECONDS / frame_seconds)))
    return float(runs[runs >= min_frames].sum() * frame_seconds)


def pause_group_count(text: str) -> int:
    """How many separate silences the punctuation in this text asks for.

    A hyphen between two letters is not one of them. Transliterations are written with
    syllable hyphens - "Đê-phi-lê-ô-nêt" - and counting those as pauses charged this one
    name four silences it never takes: the budget for a single segment went from 0.56 s to
    1.69 s, the speech time left over collapsed, and the apparent rate rose past the
    "impossibly fast" bound. Five segments failed that way in one run, every one of them a
    Vietnamese sentence with an English term transliterated in brackets.

    A dash with space around it - like this one - is still a pause; only the in-word
    hyphen is exempt.
    """
    return len(PAUSE_GROUP_PATTERN.findall(SYLLABLE_HYPHEN_PATTERN.sub("", str(text))))

# An isolated click at the start of an utterance - a listener described it as "a drop of
# water hitting a steel bowl" - loud enough that the first syllable is lost behind it. It is
# a generation lottery, not a property of the voice: the same preset reading the same
# sentence produced a spike of 4.0x on one seed and none at all on two others, so the cure
# is to notice it and let the existing retry draw a different seed.
#
# Magnitude alone cannot find it. Across 2500 accepted segments the median onset spike is
# already 2.7x and the 90th percentile 4.1x, because a plosive (t, k, p) IS a burst of
# energy and a legitimate one. What separates them is width: a plosive carries its burst
# into aspiration and a formant transition and stays above half height for 9-14 ms, while a
# click is over in 5. So the test is tall AND narrow, and neither half is sufficient.
#
# The window is limited to the beginning of the utterance because that is where the defect
# was heard and where it does the most damage - the same word mid-sentence was judged fine.
SEGMENT_ONSET_CLICK_WINDOW_SECONDS = 0.45
SEGMENT_ONSET_CLICK_SHORT_SECONDS = 0.005
SEGMENT_ONSET_CLICK_LONG_SECONDS = 0.060
SEGMENT_ONSET_CLICK_ACTIVE_FRACTION = 0.02
SEGMENT_ONSET_CLICK_MIN_SECONDS = 0.120
# NOT a gate. An A/B listening test rejected it: the twelve segments this scored worst
# (9.8-11.7x) were judged to have no audible defect at all. The numbers are still
# recorded because they cost real measurement to obtain and may yet correlate with
# something, but nothing may fail a segment on them until a listener confirms they hear
# what it marks. See docs/ONSET_CLICK.md.
SEGMENT_ONSET_CLICK_RATIO = 4.0
SEGMENT_ONSET_CLICK_MAX_WIDTH_MS = 6.0


@dataclass(frozen=True, slots=True)
class SegmentDurationPolicy:
    generation_max_frames: int
    validation_max_seconds: float

    @property
    def generation_ceiling_seconds(self) -> float:
        return self.generation_max_frames * VIENEU_V3_FRAME_SECONDS


def _segment_value(segment: Any, key: str, default: Any) -> Any:
    try:
        value = segment[key]
    except (KeyError, TypeError):
        return default
    return default if value is None else value


_DIGIT_RUN = re.compile(r"\d+")


# Âm tiết tách nhau bằng khoảng trắng **hoặc gạch ngang**: cách đọc tiếng Anh trong dự án này
# luôn viết bằng âm tiết nối bằng gạch - `Mai-cồ`, `A-ca-đe-mi`, `I-xờ-hờ-ta-ra`.
_SYLLABLE_SPLIT = re.compile(r"[\s\-–—]+")


def _digit_run_spoken(digits: str) -> str:
    """Cách đọc một dãy chữ số, cho phép đo nhịp: cận dưới của những cách đọc có thể.

    Tới 999: đọc như một số ("22" → "hai mươi hai") - đo được ở alpha.57, giữ nguyên. Từ 1000:
    VieNeu có thể đọc như một số ("một nghìn hai trăm ba mươi tư") hoặc từng chữ số ("một hai
    ba bốn") - "123456" trong một mật khẩu và "2024" trong một năm không đọc giống nhau, và chưa
    đo nó chọn cách nào. Lấy cách NGẮN HƠN theo âm tiết: đếm thiếu chỉ giữ cờ, đếm thừa mới tha
    nhầm. Chương 106 của lô 4 mất vì "123456" đếm là một âm tiết và sáu ký tự.
    """
    value = int(digits)
    if value <= 999:
        return vietnamese_number_words(value)
    by_digit = " ".join(VIETNAMESE_UNITS[int(digit)] for digit in digits)
    try:
        as_number = vietnamese_number_words(value)
    except (ValueError, OverflowError):
        return by_digit
    return min((as_number, by_digit), key=lambda form: len(form.split()))


def _spoken_form(text: str) -> str:
    """Văn bản như giọng đọc phát ra: mọi dãy chữ số nở thành chữ, tách khỏi chữ đứng cạnh."""
    return _DIGIT_RUN.sub(lambda match: f" {_digit_run_spoken(match.group())} ", text)


def spoken_syllables(text: str) -> int:
    """Số âm tiết đọc ra: tiếng Việt đơn âm, nên mỗi âm tiết là một cụm chữ giữa hai dấu tách.

    Tách ở **cả gạch ngang lẫn khoảng trắng**. Bản đầu chỉ tách khoảng trắng, và mọi cách đọc
    tên nước ngoài thành một âm tiết - `I-xờ-hờ-ta-ra` đếm 1 thay vì 5. Chương 084 của lô 3 mất
    vì đúng điều đó, bốn tiếng sau khi bộ đếm ấy vào cây: câu
    `Chúng tôi đang đến Thành phố I-xờ-hờ-ta-ra (I-xờ-hờ-ta-ra Xi-ti).` đếm 9 âm tiết thay vì
    18, ra 2,44 âm tiết/giây thay vì 4,88, và bị chặn dưới sàn 3,75 dù đọc hoàn toàn bình
    thường.

    Docstring cũ gọi việc đếm thiếu là "chiều sai an toàn" vì nó chỉ giữ nguyên cờ chứ không
    tha thêm. Câu ấy đúng mà thiếu: an toàn trước việc **tha nhầm**, không an toàn trước việc
    **chặn nhầm** - và chặn nhầm thì mất cả chương. Một sai số một chiều vẫn là sai số.

    Chữ số đếm như đọc ra (`22` là ba âm tiết; từ 1000 lấy cận dưới của hai cách đọc - xem
    `_digit_run_spoken`). Còn đếm thiếu ở tên chưa có cách đọc trong sổ ("password" là một):
    đo được, và chỉ giữ cờ chứ không tha thêm.
    """
    return sum(
        1
        for token in _SYLLABLE_SPLIT.split(_spoken_form(text))
        if any(char.isalnum() for char in token)
    )


def pace_is_outlier(
    rate: float,
    syllable_rate: float,
    bounds: "tuple[float, float] | list[float]",
    fast_rate: float | None = None,
    *,
    floor_scale: float = 1.0,
) -> bool:
    """Chậm chỉ khi chậm theo CẢ chữ lẫn âm tiết; nhanh vẫn xét theo chữ như cũ.

    `floor_scale` là nhịp chung của bảng cân bằng (`voice_balance.pace_gate_scale`): cả hai sàn nhân
    với nó, cận trên thì không. Mặc định 1,0 - mọi chỗ gọi cũ ra đúng câu trả lời cũ.

    Chương 075 của lô 3 mất câu "Và chú Anh in vé tím để mẹ đi xem hội." sau 10/10 lần thử ở
    10,64–11,80 chars/s, sàn 12,5. Câu ấy có 2,25 chữ mỗi từ (trung vị kho: 3,33): cùng một
    tốc độ đọc thì câu toàn từ ngắn cho ra ít chữ mỗi giây hơn, và thước "chars/s" gọi nó là
    chậm. Đo theo âm tiết: 4,48/giây, gần trung vị kho (4,67). Bản thu không chậm; thước chậm.

    Cùng họ với `spoken_speakable_chars` (chữ số): thước chữ đếm sai cái nó nhận là đếm, và
    cách sửa là thêm phép đếm thứ hai rồi chỉ kết tội khi cả hai cùng nói. Thay đổi một chiều:
    chỉ bớt cờ, không thêm; bản thu được tha thêm phải có nhịp âm tiết trong dải bình thường
    (`PACE_SYLLABLES_PER_SECOND_FLOOR`). Cận trên giữ nguyên theo chữ - chưa có ca nào đòi hơn.
    """
    lower_bound = float(bounds[0]) * float(floor_scale)
    upper_bound = float(bounds[1])
    syllable_floor = PACE_SYLLABLES_PER_SECOND_FLOOR * float(floor_scale)
    too_slow = rate < lower_bound and syllable_rate < syllable_floor
    # Cận trên xét bằng nhịp đo với khoảng lặng CÓ THẬT khi chỗ gọi đưa nó tới. Cùng một hình
    # với phép đếm âm tiết ở trên: thước thứ hai chỉ được bớt lời kết tội, không được thêm -
    # `fast_rate` luôn nhỏ hơn hoặc bằng `rate`, nên "nhanh" giờ đòi cả hai thước đồng ý.
    too_fast = (rate if fast_rate is None else fast_rate) > upper_bound
    return bool(too_slow or too_fast)


def spoken_speakable_chars(text: str) -> int:
    """Ký tự đọc được, đếm như **giọng đọc phát ra**, không phải như chữ viết.

    VieNeu đọc `22` thành "hai mươi hai": hai ký tự viết, mười một ký tự nói. Đếm chuỗi viết
    làm mọi văn bản có chữ số trông chậm hơn thực tế, và phép kiểm nhịp thì so với một sàn
    tính trên văn bản không có số.

    alpha.57 mất tiêu đề chương 023 vì đúng chuyện đó: `Chương 22 - 22: Ấn tượng đầu tiên` là
    24 ký tự viết và 40 ký tự đọc, nên ở 2,25 giây nó đo ra 10,68 kt/s (dưới sàn 12,5) trong
    khi tai người nghe 17,78 kt/s (giữa dải). Mười một lần thử, mười một lần cùng con số -
    không phải xui mà là số học. Chương mất tiêu đề thì không xuất bản được.

    `asr.py` đã gọi `vietnamese_number_words` từ lâu, vì so bản ghi với văn bản cũng đòi nở số
    ra chữ trước. Đây là cùng một sự thật, áp cho phép đo nhịp.

    Từ 1000 trở lên: bản đầu để nguyên chữ viết ("cố ý không lấp bằng phỏng đoán"), và chương
    106 của lô 4 mất vì "123456" đếm sáu ký tự trong khi giọng đọc phát ra ít nhất mười bảy.
    Giờ nở bằng ngữ pháp số đếm (`vietnamese_number_words` tới dưới 10^12) và lấy cận dưới của
    hai cách đọc có thể - xem `_digit_run_spoken`. Không phải hệ số ước.
    """
    return sum(char.isalnum() for char in _spoken_form(text))


def is_short_utterance(text: str) -> bool:
    words = re.findall(r"[^\W_]+(?:-[^\W_]+)*", text, re.UNICODE)
    speakable_chars = sum(char.isalnum() for char in text)
    if not words or speakable_chars > SHORT_UTTERANCE_MAX_SPEAKABLE_CHARS:
        return False
    return len(words) <= SHORT_UTTERANCE_MAX_WORDS


def segment_duration_policy(
    text: str,
    settings: dict[str, Any] | None,
    segment: Any | None = None,
) -> SegmentDurationPolicy:
    tts = (settings or {}).get("tts", {})
    bounds = tts.get("pace_chars_per_second", (DEFAULT_PACE_LOWER_BOUND,))
    lower_bound = float(bounds[0])
    # Sàn của NHỊP THÔ: tốc độ của giọng (`tempo = x * r_v`) chỉ được áp SAU khi sinh, nên bản thu
    # thô chậm hơn bản nghe `tempo` lần. Cấp khung theo sàn chung thì câu dài của Đức Trí (11,39
    # kt/s thô) chạm trần và bị cắt cụt. Sàn cổng là `pace_floor_scale * x`, chia cho tempo còn
    # `pace_floor_scale / r_v`: `x` triệt tiêu. Hàng không mang giọng (chỉ soi, không sinh) thì
    # giữ sàn chung.
    balance_key = _voice_balance_key(segment)
    if balance_key:
        lower_bound *= voice_balance.raw_pace_floor_scale(voice_balance.constants_for_key(balance_key))
    else:
        lower_bound *= voice_balance.pace_floor_scale()
    speakable_chars = max(1, spoken_speakable_chars(text))
    generation_seconds = max(
        MIN_GENERATION_SECONDS,
        speakable_chars / max(1.0, lower_bound) + GENERATION_PADDING_SECONDS,
    )
    chars = max(1, len(text.strip()))
    max_seconds_per_100_chars = float(tts.get("max_seconds_per_100_chars", 13.0))
    validation_seconds = max(
        MIN_VALIDATION_SECONDS,
        chars / 100 * max_seconds_per_100_chars + VALIDATION_PADDING_SECONDS,
    )

    requested_frames = math.ceil(generation_seconds / VIENEU_V3_FRAME_SECONDS)
    safe_frames = math.floor(
        (validation_seconds - VIENEU_V3_FRAME_SECONDS) / VIENEU_V3_FRAME_SECONDS
    )
    if is_short_utterance(text):
        max_frames = max(
            SHORT_UTTERANCE_MIN_GENERATION_FRAMES,
            min(SHORT_UTTERANCE_MAX_GENERATION_FRAMES, requested_frames, safe_frames),
        )
    else:
        max_frames = max(
            MIN_GENERATION_FRAMES,
            min(MAX_GENERATION_FRAMES, requested_frames, safe_frames),
        )
    policy = SegmentDurationPolicy(
        generation_max_frames=max_frames,
        validation_max_seconds=validation_seconds,
    )
    if policy.generation_ceiling_seconds >= policy.validation_max_seconds:
        raise ValueError("VieNeu generation budget must stay below the audio validation limit")
    return policy


def vieneu_generation_reached_frame_ceiling(
    audio: Any,
    policy: SegmentDurationPolicy,
) -> bool:
    """Report that VieNeu returned every allowed codec frame; validation decides whether audio is usable."""
    generated_samples = np.asarray(audio).size
    ceiling_samples = policy.generation_max_frames * VIENEU_V3_CODEC_SAMPLES_PER_FRAME
    return generated_samples >= ceiling_samples


def onset_click_metrics(audio: np.ndarray, sample_rate: int) -> tuple[float, float]:
    """Measure the sharpest energy spike near the start of speech.

    Returns (ratio, width_ms) for the strongest candidate: how far a 5 ms window rises above
    its 60 ms surroundings, and how long it stays above half that height. See
    SEGMENT_ONSET_CLICK_RATIO for why both numbers are needed.
    """
    array = np.asarray(audio, dtype=np.float64).reshape(-1)
    if array.size < int(sample_rate * SEGMENT_ONSET_CLICK_MIN_SECONDS):
        return (0.0, 0.0)
    short_size = max(1, int(sample_rate * SEGMENT_ONSET_CLICK_SHORT_SECONDS))
    long_size = max(1, int(sample_rate * SEGMENT_ONSET_CLICK_LONG_SECONDS))
    power = np.square(array)
    # A running boxcar mean preserves the centered, zero-padded measurement,
    # including even window alignment, without sample-count * window-size work.
    short = uniform_filter1d(power, short_size, mode="constant", cval=0.0)
    long = uniform_filter1d(power, long_size, mode="constant", cval=0.0)
    peak = float(long.max())
    if peak <= 0.0:
        return (0.0, 0.0)
    voiced = np.flatnonzero(long > SEGMENT_ONSET_CLICK_ACTIVE_FRACTION * peak)
    if voiced.size == 0:
        return (0.0, 0.0)
    onset = int(voiced[0])
    end = min(array.size, onset + int(sample_rate * SEGMENT_ONSET_CLICK_WINDOW_SECONDS))
    ratios = short[onset:end] / np.maximum(long[onset:end], 1e-12)
    if ratios.size == 0:
        return (0.0, 0.0)
    index = int(np.argmax(ratios))
    ratio = float(ratios[index])
    half = ratio * 0.5
    left = index
    while left > 0 and ratios[left] > half:
        left -= 1
    right = index
    while right < ratios.size - 1 and ratios[right] > half:
        right += 1
    return (ratio, 1000.0 * float(right - left) / sample_rate)


# Increment when the stored measurement format changes. The implementation digest and
# measurement constants also invalidate entries automatically when the algorithm changes.
SIGNAL_METRICS_CACHE_VERSION = 1


def signal_metrics_cache_version() -> str:
    parameters = {
        name: value for name, value in globals().items()
        if name.startswith("SEGMENT_ONSET_CLICK_")
        or name in {"SEGMENT_ENDPOINT_WINDOW_SECONDS", "SEGMENT_EDGE_WINDOW_SECONDS"}
    }
    payload = json.dumps(
        [SIGNAL_METRICS_CACHE_VERSION, sha256_file(Path(__file__)), parameters,
         np.__version__, sf.__version__, sf.__libsndfile_version__],
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def signal_metrics(audio: np.ndarray, sample_rate: int) -> dict[str, float]:
    array = np.asarray(audio, dtype=np.float32)
    if array.ndim == 2 and 1 in array.shape:
        array = array.reshape(-1)
    if array.ndim != 1:
        raise AudioQualityError(f"audio must be mono, got shape {array.shape}")
    if array.size == 0:
        return {
            "duration": 0.0,
            "rms": 0.0,
            "peak": 0.0,
            "clipping_fraction": 0.0,
            "trailing_rms": 0.0,
            "onset_rms": 0.0,
            "offset_rms": 0.0,
            "onset_click_ratio": 0.0,
            "onset_click_width_ms": 0.0,
        }
    endpoint_samples = min(
        array.size,
        max(1, int(round(sample_rate * SEGMENT_ENDPOINT_WINDOW_SECONDS))),
    )
    trailing = array[-endpoint_samples:].astype(np.float64)
    edge_samples = min(array.size, max(1, int(round(sample_rate * SEGMENT_EDGE_WINDOW_SECONDS))))
    head = array[:edge_samples].astype(np.float64)
    tail = array[-edge_samples:].astype(np.float64)
    onset_ratio, onset_width = onset_click_metrics(array, sample_rate)
    return {
        "duration": float(array.size / sample_rate),
        "rms": float(math.sqrt(float(np.mean(np.square(array.astype(np.float64)))))) if array.size else 0.0,
        "peak": float(np.max(np.abs(array))),
        "clipping_fraction": float(np.mean(np.abs(array) >= 0.999)),
        "trailing_rms": float(math.sqrt(float(np.mean(np.square(trailing))))),
        "onset_rms": float(np.sqrt(np.mean(head ** 2))),
        "offset_rms": float(np.sqrt(np.mean(tail ** 2))),
        "onset_click_ratio": onset_ratio,
        "onset_click_width_ms": onset_width,
    }


def _active_rms(audio: np.ndarray, sample_rate: int, floor_dbfs: float) -> float:
    frame_size = max(1, int(sample_rate * 0.02))
    usable_size = audio.size - (audio.size % frame_size)
    if usable_size <= 0:
        return 0.0
    frames = audio[:usable_size].astype(np.float64).reshape(-1, frame_size)
    frame_rms = np.sqrt(np.mean(np.square(frames), axis=1))
    active = frame_rms[frame_rms >= 10 ** (floor_dbfs / 20.0)]
    return float(math.sqrt(float(np.mean(np.square(active))))) if active.size else 0.0


@lru_cache(maxsize=4)
def _loudness_meter(sample_rate: int) -> pyln.Meter:
    return pyln.Meter(sample_rate, block_size=LOUDNESS_BLOCK_SECONDS)


def integrated_loudness_lufs(audio: np.ndarray, sample_rate: int) -> float | None:
    array = np.asarray(audio, dtype=np.float64).reshape(-1)
    if sample_rate <= 0 or array.size < int(round(sample_rate * LOUDNESS_BLOCK_SECONDS)):
        return None
    try:
        loudness = float(_loudness_meter(sample_rate).integrated_loudness(array))
    except (ValueError, ZeroDivisionError):
        return None
    return loudness if math.isfinite(loudness) else None


def segment_gain_db(segment: Any, settings: dict[str, Any]) -> float:
    """Gain HẰNG SỐ (dB) áp lên bản thô của giọng, không đo gì ở câu này.

        gain_dB = L + o_v - ref_lufs_v

    `L` là mức chung, `o_v` là độ lệch riêng của giọng (đo ở x = 1, sau tempo),
    và `ref_lufs_v` là LUFS trung bình đã đo của bản thô của
    giọng: bản thô trung bình được kéo về `L + o_v`, các giọng gặp nhau ở một trục. Hai câu cùng giọng
    ra cùng gain bất kể câu nào to nhỏ hơn - dao động trong một giọng là của cảm xúc, không phải
    của phép đo.

    Thiếu khoá giọng trong hàng đoạn, hoặc giọng chưa có trong bảng: LỖI (`VoiceBalanceError`).
    """
    key = _voice_balance_key(segment)
    if not key:
        raise voice_balance.VoiceBalanceError(
            "đoạn không mang giọng nào (thiếu voice_balance_key) nên không biết áp độ to hằng số nào"
        )
    constants = voice_balance.constants_for_key(key)
    return (
        voice_balance.level_lufs()
        + constants.o_db
        - constants.ref_lufs
    )


def level_segment(
    audio: np.ndarray,
    sample_rate: int,
    segment: Any,
    settings: dict[str, Any],
    *,
    already_leveled: bool = False,
) -> tuple[np.ndarray, dict[str, float]]:
    """Đưa bản thu về mức của giọng. Trả (âm thanh, số đo): `level_gain_db` đã áp và `peak_limited_db`.

    Gain là `segment_gain_db`, hằng số; không đo LUFS câu rồi
    kéo về đích. Trần đỉnh `segment_peak_dbfs` giữ làm chốt an toàn: đỉnh vượt thì hạ cho vừa, phần hạ
    thêm ghi ở `peak_limited_db` (dB, >= 0). `already_leveled` dành cho bản ghép từ các phần đã áp gain:
    áp lần nữa là gấp đôi gain, nên chỉ còn trần đỉnh.

    """
    array = np.asarray(audio, dtype=np.float32).reshape(-1)
    info = {"level_gain_db": 0.0, "peak_limited_db": 0.0}
    if not array.size:
        return array, info
    audio_cfg = settings["audio"]
    active_rms = _active_rms(
        array,
        sample_rate,
        float(audio_cfg.get("segment_active_floor_dbfs", -45.0)),
    )
    if active_rms <= 0:
        return array, info
    desired_db = 0.0 if already_leveled else segment_gain_db(segment, settings)
    peak = float(np.max(np.abs(array)))
    peak_limit_db = float(audio_cfg.get("segment_peak_dbfs", -2.0))
    peak_safe_db = peak_limit_db - 20.0 * math.log10(peak)
    gain_db = min(desired_db, peak_safe_db)
    info["level_gain_db"] = float(gain_db)
    info["peak_limited_db"] = float(max(0.0, desired_db - peak_safe_db))
    if not already_leveled:
        constants = voice_balance.constants_for_key(_voice_balance_key(segment))
        info["applied_level_offset_db"] = (
            constants.o_db - info["peak_limited_db"]
        )
        info["level_speech_seconds"] = max(
            0.0, len(array) / sample_rate - measured_silence_seconds(array, sample_rate)
        )
    return np.asarray(array * (10 ** (gain_db / 20.0)), dtype=np.float32), info


def normalize_segment_level(
    audio: np.ndarray,
    sample_rate: int,
    segment: Any,
    settings: dict[str, Any],
) -> np.ndarray:
    return level_segment(audio, sample_rate, segment, settings)[0]


def validate_audio_array(
    audio: Any,
    text: str,
    settings: dict[str, Any],
    sample_rate: int,
    segment: Any | None = None,
    *,
    check_edges: bool = True,
    check_clipping: bool = True,
    signal_measurements: dict[str, float] | None = None,
) -> tuple[np.ndarray, dict[str, float]]:
    if sample_rate <= 0:
        raise AudioQualityError(f"invalid sample rate: {sample_rate}")
    expected_sample_rate = int(settings["tts"]["sample_rate"])
    if sample_rate != expected_sample_rate:
        raise AudioQualityError(
            f"audio sample rate mismatch: {sample_rate} Hz, expected {expected_sample_rate} Hz"
        )
    array = np.asarray(audio, dtype=np.float32)
    if array.ndim == 2 and 1 in array.shape:
        array = array.reshape(-1)
    if array.ndim != 1:
        raise AudioQualityError(f"audio must be mono, got shape {array.shape}")
    if array.size == 0:
        raise AudioQualityError("model returned empty audio")
    if not np.isfinite(array).all():
        raise AudioQualityError("audio contains NaN or infinity")
    # The optional dictionary contains only waveform measurements, never a verdict or
    # text/voice-dependent metrics. Populate it even if a later validation gate fails.
    if signal_measurements is not None:
        if not signal_measurements:
            signal_measurements.update(signal_metrics(array, sample_rate))
        metrics = dict(signal_measurements)
    else:
        metrics = signal_metrics(array, sample_rate)
    loudness = integrated_loudness_lufs(array, sample_rate)
    if loudness is not None:
        metrics["loudness_lufs"] = loudness
    chars = max(1, len(text.strip()))
    min_duration = max(0.20, chars / 100 * float(settings["tts"]["min_seconds_per_100_chars"]))
    max_duration = segment_duration_policy(text, settings, segment).validation_max_seconds
    if metrics["duration"] < min_duration:
        raise AudioQualityError(f"audio too short: {metrics['duration']:.2f}s < {min_duration:.2f}s")
    if metrics["duration"] > max_duration:
        raise AudioQualityError(f"audio unusually long: {metrics['duration']:.2f}s > {max_duration:.2f}s")
    if metrics["rms"] < float(settings["tts"]["min_rms"]):
        raise AudioQualityError(f"audio RMS too low: {metrics['rms']:.6f}")
    if check_clipping and metrics["clipping_fraction"] > float(settings["tts"]["max_clipping_fraction"]):
        raise AudioQualityError(f"{TTS_CLIPPING}: audio clipping {metrics['clipping_fraction']:.4%}")
    for metric, code in (("onset_rms", TTS_ACTIVE_ONSET), ("offset_rms", TTS_ACTIVE_OFFSET)):
        if check_edges and metrics[metric] > SEGMENT_EDGE_MAX_RMS:
            raise AudioQualityError(
                f"{code}: first/last {SEGMENT_EDGE_WINDOW_SECONDS * 1000:g} ms "
                f"RMS {metrics[metric]:.6f} > {SEGMENT_EDGE_MAX_RMS:g}"
            )
    speakable_chars = spoken_speakable_chars(text)
    if (
        segment is not None
        and speakable_chars >= int(settings["tts"].get("rate_check_min_chars", 24))
    ):
        bounds = settings["tts"]["pace_chars_per_second"]
        # Charge the pauses punctuation forces to the pauses, not to the speaker. Dividing
        # characters by wall-clock time measures punctuation density as much as speed: over
        # 3781 real segments the two correlate at -0.62, and a segment in the densest tenth
        # was 260 times likelier to be called too slow than one in the lightest - 26.1%
        # against 0.1% - for reading its punctuation properly.
        pause_seconds = min(
            PAUSE_GROUP_SECONDS * pause_group_count(text),
            metrics["duration"] * MAX_PAUSE_FRACTION,
        )
        speech_seconds = max(metrics["duration"] - pause_seconds, MIN_SPEECH_SECONDS)
        rate = speakable_chars / speech_seconds
        # Ngân sách trên là một phỏng đoán, và ở câu thoại ngắn nó đòi nhiều hơn số giây giọng
        # thật sự im: đo trên 12 bản thu thật của câu chương 082 - câu đã mất sau 22 lần thử -
        # ngân sách đòi 1,20-1,34 giây ở chỗ chỉ có 0,39-0,53 giây khoảng lặng, và nhịp bị thổi
        # từ 14-16 lên 29-32 kt/s. Nên cận TRÊN xét thêm bằng khoảng lặng đo được.
        #
        # `heard_rate` luôn nhỏ hơn hoặc bằng `rate`, nên đây là thay đổi MỘT CHIỀU: chỉ bớt
        # lời kết tội "đọc quá nhanh", không thêm được lời nào. Cận DƯỚI giữ nguyên thước cũ,
        # vì ngân sách sinh ra để bảo vệ đúng chỗ ấy - đo trên 3000 đoạn đã chốt, chặn cả hai
        # cận sẽ biến 2 đoạn đang đạt thành ngoài băng ở cận dưới.
        silence_seconds = measured_silence_seconds(array, sample_rate)
        heard_pause_seconds = min(pause_seconds, silence_seconds)
        heard_speech_seconds = max(metrics["duration"] - heard_pause_seconds, MIN_SPEECH_SECONDS)
        heard_rate = speakable_chars / heard_speech_seconds
        metrics["pause_group_count"] = float(pause_group_count(text))
        metrics["measured_silence_seconds"] = float(silence_seconds)
        lower_bound = float(bounds[0])
        upper_bound = float(bounds[1])
        hard_lower = lower_bound * RATE_HARD_MIN_FACTOR
        hard_upper = upper_bound * RATE_HARD_MAX_FACTOR
        if rate < hard_lower or heard_rate > hard_upper:
            raise AudioQualityError(
                f"speech rate far outside safety range: {rate:.2f} chars/s "
                f"({heard_rate:.2f} với khoảng lặng đo được) not in "
                f"[{hard_lower:.2f}, {hard_upper:.2f}]"
            )
        syllable_rate = spoken_syllables(text) / speech_seconds
        metrics["chars_per_second"] = float(rate)
        metrics["chars_per_second_heard"] = float(heard_rate)
        metrics["syllables_per_second"] = float(syllable_rate)
        pace_scale = voice_balance.pace_gate_scale(_voice_balance_key(segment))
        metrics["pace_scale"] = float(pace_scale)
        metrics["pace_outlier"] = float(
            pace_is_outlier(
                rate,
                syllable_rate,
                bounds,
                fast_rate=heard_rate,
                floor_scale=pace_scale,
            )
        )
    score = repeated_utterance_score(array, sample_rate)
    if score is not None:
        metrics[REPEATED_UTTERANCE_METRIC] = float(score)
    key = _voice_balance_key(segment)
    reference = voice_balance.constants_for_key(key).seconds_per_syllable if key else None
    if reference is not None:
        syllables = spoken_syllables(text)
        for low, high, threshold in SYLLABLE_DURATION_THRESHOLDS:
            if low <= syllables <= high:
                ratio = metrics["duration"] / (syllables * reference / voice_balance.x())
                metrics[SYLLABLE_DURATION_RATIO_METRIC] = float(ratio)
                metrics[SYLLABLE_DURATION_OUTLIER_METRIC] = float(ratio > threshold)
    return array, metrics


def repeated_utterance_score(audio: Any, sample_rate: int) -> float | None:
    """How alike the two sides of the longest internal silence sound.

    VieNeu occasionally says a short line twice. Nothing else in the pipeline can see it:
    the transcript check skips text this short, the pace gate skips it too, and the duration
    ceiling for a six-character line is nine seconds. See REPEATED_UTTERANCE_THRESHOLD for
    what was measured and what was ruled out.

    Returns None when there is no internal silence long enough to split on, which is most
    audio, and the caller records nothing.
    """
    try:
        import librosa
    except ImportError:  # pragma: no cover - librosa ships with the runtime
        return None
    array = np.asarray(audio, dtype=np.float32).reshape(-1)
    hop = max(1, int(sample_rate * REPEATED_UTTERANCE_HOP_SECONDS))
    if array.size < hop * 8:
        return None
    rms = librosa.feature.rms(y=array, frame_length=hop * 2, hop_length=hop)[0]
    peak = float(rms.max())
    if peak <= 0.0:
        return None
    quiet = 20.0 * np.log10(rms / peak + 1e-12) < REPEATED_UTTERANCE_SILENCE_DBFS

    # The longest quiet run that is not at either edge - leading and trailing silence say
    # nothing about repetition.
    longest, span, index = 0, None, 0
    while index < len(quiet):
        if not quiet[index]:
            index += 1
            continue
        end = index
        while end < len(quiet) and quiet[end]:
            end += 1
        if index > 2 and end < len(quiet) - 2 and (end - index) > longest:
            longest, span = end - index, (index, end)
        index = end
    if span is None or longest * REPEATED_UTTERANCE_HOP_SECONDS < REPEATED_UTTERANCE_MIN_GAP_SECONDS:
        return None

    coefficients = librosa.feature.mfcc(y=array, sr=sample_rate, n_mfcc=13, hop_length=hop)
    left, right = coefficients[:, : span[0]], coefficients[:, span[1] :]
    if left.shape[1] < REPEATED_UTTERANCE_MIN_HALF_FRAMES:
        return None
    if right.shape[1] < REPEATED_UTTERANCE_MIN_HALF_FRAMES:
        return None

    # Stretched to a common length: the two readings are the same words, not the same
    # duration, so comparing them frame for frame would miss on tempo alone.
    width = min(left.shape[1], right.shape[1])

    def resample(matrix: Any) -> Any:
        source = np.linspace(0.0, 1.0, matrix.shape[1])
        target = np.linspace(0.0, 1.0, width)
        return np.stack([np.interp(target, source, matrix[row]) for row in range(matrix.shape[0])])

    def standardize(matrix: Any) -> Any:
        return (matrix - matrix.mean(axis=1, keepdims=True)) / (
            matrix.std(axis=1, keepdims=True) + 1e-9
        )

    left, right = standardize(resample(left)), standardize(resample(right))
    return float(np.mean(np.sum(left * right, axis=1) / width))


def resample_audio(audio: Any, sample_rate: int, target_rate: int) -> np.ndarray:
    """Đổi tần số mẫu bằng lọc đa pha (scipy `resample_poly`, tỉ số nguyên rút gọn). Cùng tần số thì trả nguyên mảng."""
    from scipy.signal import resample_poly

    array = np.asarray(audio, dtype=np.float32).reshape(-1)
    if int(sample_rate) == int(target_rate) or array.size == 0:
        return array
    divisor = math.gcd(int(sample_rate), int(target_rate))
    return resample_poly(array, int(target_rate) // divisor, int(sample_rate) // divisor).astype(np.float32, copy=False)


def inspect_wav(
    path: Path,
    text: str,
    settings: dict[str, Any],
    segment: Any | None = None,
    *,
    check_edges: bool = True,
    signal_measurements: dict[str, float] | None = None,
) -> tuple[bool, dict[str, float], str]:
    """Decode and validate a take against the current text and policy.

    An optional measurement dictionary is filled on a miss. Its owner must bind it to
    the WAV content hash and signal_metrics_cache_version before reusing it.
    """
    try:
        audio, sample_rate = sf.read(path, dtype="float32", always_2d=False)
        _, metrics = validate_audio_array(
            audio, text, settings, sample_rate, segment=segment, check_edges=check_edges,
            signal_measurements=signal_measurements,
        )
        return True, metrics, "ok"
    except Exception as exc:  # noqa: BLE001
        return False, {}, str(exc)


def atomic_write_wav(
    path: Path,
    audio: Any,
    sample_rate: int,
    text: str,
    settings: dict[str, Any],
    segment: Any | None = None,
    already_leveled: bool = False,
    *,
    keep_rejected: bool = False,
) -> tuple[str, dict[str, float]]:
    """Level, validate and atomically write one take as PCM_16.

    With `keep_rejected`, a take the signal gate refuses only for its edges or for clipping
    is still leveled and written exactly as a passing take would be - to
    `rejected_take_path(path)`, with every measurement taken first - and the refusal is
    raised as `SignalRejectedTake`. Fatal refusals write nothing.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.stem + ".part" + path.suffix)
    temp.unlink(missing_ok=True)
    # Edge thresholds were measured on stored (leveled) takes. Check format,
    # clipping and duration first; judge boundary amplitude after the locked gain.
    rejection: AudioQualityError | None = None
    try:
        array, _ = validate_audio_array(
            audio, text, settings, sample_rate, segment=segment, check_edges=False,
        )
    except AudioQualityError as exc:
        if not keep_rejected or signal_rejection_code(str(exc)) != TTS_CLIPPING:
            raise
        rejection = exc
        # Clipping is in the waveform already; every other gate must still pass.
        array, _ = validate_audio_array(
            audio, text, settings, sample_rate, segment=segment, check_edges=False, check_clipping=False,
        )
    level_info: dict[str, float] = {}
    if segment is not None:
        array, level_info = level_segment(
            array, sample_rate, segment, settings, already_leveled=already_leveled
        )
    if rejection is None:
        try:
            array, _ = validate_audio_array(array, text, settings, sample_rate, segment=segment)
        except AudioQualityError as exc:
            if not keep_rejected or signal_rejection_code(str(exc)) not in SIGNAL_EDGE_CODES:
                raise
            rejection = exc
    if rejection is not None:
        raise _write_rejected_take(
            rejected_take_path(path), array, sample_rate, text, settings, segment, level_info, rejection,
        )
    sf.write(temp, array, sample_rate, subtype="PCM_16")
    # Windows rejects fsync on a read-only descriptor (WinError 9).
    with temp.open("rb+") as handle:
        os.fsync(handle.fileno())
    try:
        stored, stored_rate = sf.read(temp, dtype="float32", always_2d=False)
        _, metrics = validate_audio_array(stored, text, settings, stored_rate, segment=segment)
    except AudioQualityError as exc:
        temp.unlink(missing_ok=True)
        # Quantization can move an edge just over its threshold even when the float
        # samples passed. This is still the same retainable signal verdict.
        if keep_rejected and signal_rejection_code(str(exc)) in SIGNAL_EDGE_CODES:
            raise _write_rejected_take(
                rejected_take_path(path), array, sample_rate, text, settings, segment, level_info, exc,
            )
        raise AudioQualityError(f"temporary WAV failed validation: {exc}")
    checksum = sha256_file(temp)
    _replace_with_retry(temp, path)
    metrics.update(level_info)
    return checksum, metrics


def _write_rejected_take(
    path: Path,
    array: np.ndarray,
    sample_rate: int,
    text: str,
    settings: dict[str, Any],
    segment: Any | None,
    level_info: dict[str, float],
    rejection: AudioQualityError,
) -> AudioQualityError:
    """Write a retainable refused take like a passing one; return the error to raise."""
    code = signal_rejection_code(str(rejection)) or ""
    rejection_class = (SIGNAL_REJECTION_CLASS_EDGE if code in SIGNAL_EDGE_CODES
                       else SIGNAL_REJECTION_CLASS_CLIPPED)
    # Every non-retainable gate, on the leveled samples exactly as stored. A fatal one here
    # (the gain pushed RMS under the floor, say) keeps nothing.
    try:
        validate_audio_array(
            array, text, settings, sample_rate, segment=segment, check_edges=False, check_clipping=False,
        )
    except AudioQualityError as exc:
        return AudioQualityError(f"{rejection}; {exc}")
    temp = path.with_name(path.stem + ".part" + path.suffix)
    temp.unlink(missing_ok=True)
    # Same quantizer as a passing take; the clip only matters for a clipped one.
    sf.write(temp, np.clip(array, -1.0, 32767.0 / 32768.0), sample_rate, subtype="PCM_16")
    with temp.open("rb+") as handle:
        os.fsync(handle.fileno())
    try:
        stored, stored_rate = sf.read(temp, dtype="float32", always_2d=False)
        _, metrics = validate_audio_array(
            stored, text, settings, stored_rate, segment=segment, check_edges=False, check_clipping=False,
        )
    except AudioQualityError as exc:
        temp.unlink(missing_ok=True)
        return AudioQualityError(f"{rejection}; retained WAV failed validation: {exc}")
    checksum = sha256_file(temp)
    _replace_with_retry(temp, path)
    metrics.update(level_info)
    metrics.update(
        signal_rejected=True,
        rejection_code=code,
        rejection_class=rejection_class,
        rejection_reason=str(rejection),
    )
    return SignalRejectedTake(
        str(rejection), code=code, rejection_class=rejection_class, path=path, checksum=checksum, metrics=metrics,
    )


def _inspect_pcm16_mono_wav(path: Path) -> tuple[np.ndarray, int, dict[str, float]]:
    try:
        info = sf.info(path)
        audio, sample_rate = sf.read(path, dtype="float32", always_2d=False)
    except (OSError, RuntimeError, sf.LibsndfileError) as exc:
        raise AudioQualityError(f"cannot decode WAV: {path}") from exc
    if info.format != "WAV":
        raise AudioQualityError(f"audio transform requires WAV input, got {info.format or 'unknown'}")
    if info.subtype != "PCM_16":
        raise AudioQualityError(
            f"audio transform requires PCM_16 input, got {info.subtype or 'unknown'}"
        )
    if info.channels != 1:
        raise AudioQualityError(f"audio transform requires mono input, got {info.channels} channels")
    if sample_rate <= 0:
        raise AudioQualityError(f"audio transform has invalid sample rate: {sample_rate}")
    array = np.asarray(audio, dtype=np.float32)
    if array.ndim != 1:
        raise AudioQualityError(f"audio transform requires mono input, got shape {array.shape}")
    if array.size == 0:
        raise AudioQualityError("audio transform input is empty")
    if not np.isfinite(array).all():
        raise AudioQualityError("audio transform input contains NaN or infinity")
    metrics = signal_metrics(array, int(sample_rate))
    if metrics["rms"] <= 0:
        raise AudioQualityError("audio transform input has no audible signal")
    return array, int(sample_rate), metrics


def tempo_stretch_wav_atomic(
    source: Path,
    destination: Path,
) -> tuple[str, dict[str, float | int]]:
    """Apply the locked 0.94 atempo profile without modifying the source WAV."""
    source = source.resolve()
    destination = destination.resolve()
    if source == destination:
        raise AudioQualityError("audio transform source and destination must differ")
    if destination.suffix.casefold() != ".wav":
        raise AudioQualityError("audio transform destination must use the .wav extension")
    source_audio, source_sample_rate, _ = _inspect_pcm16_mono_wav(source)
    source_samples = int(source_audio.size)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.with_name(destination.stem + ".part" + destination.suffix)
    temp.unlink(missing_ok=True)
    ffmpeg = ffmpeg_executable()
    command = [
        ffmpeg,
        "-hide_banner",
        "-nostats",
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        "-i",
        str(source),
        "-map",
        "0:a:0",
        "-vn",
        "-af",
        f"atempo={_ffmpeg_number(POSTPROCESS_TEMPO_FACTOR)}",
        "-ac",
        "1",
        "-ar",
        str(source_sample_rate),
        "-c:a",
        POSTPROCESS_OUTPUT_CODEC,
        str(temp),
    ]
    try:
        result = run_hidden(command, timeout=3600, check=False)
        if result.returncode != 0:
            raise AudioQualityError(f"FFmpeg tempo transform failed: {result.stderr[-3000:]}")
        if not temp.exists():
            raise AudioQualityError("FFmpeg tempo transform did not produce a WAV")
        output_audio, output_sample_rate, output_metrics = _inspect_pcm16_mono_wav(temp)
        if output_sample_rate != source_sample_rate:
            raise AudioQualityError(
                "FFmpeg tempo transform changed the sample rate: "
                f"{output_sample_rate} Hz != {source_sample_rate} Hz"
            )
        output_samples = int(output_audio.size)
        expected_samples = source_samples / POSTPROCESS_TEMPO_FACTOR
        relative_error = abs(output_samples - expected_samples) / expected_samples
        if relative_error > POSTPROCESS_SAMPLE_COUNT_RELATIVE_TOLERANCE:
            raise AudioQualityError(
                "FFmpeg tempo transform returned an unexpected sample count: "
                f"{output_samples} != approximately {expected_samples:.0f}"
            )
        with temp.open("rb+") as handle:
            os.fsync(handle.fileno())
        checksum = sha256_file(temp)
        os.replace(temp, destination)
        return checksum, {
            POSTPROCESS_SOURCE_SAMPLE_RATE_FIELD: source_sample_rate,
            POSTPROCESS_SOURCE_SAMPLES_FIELD: source_samples,
            POSTPROCESS_OUTPUT_SAMPLES_FIELD: output_samples,
            **output_metrics,
        }
    finally:
        temp.unlink(missing_ok=True)


def merge_wav_parts_atomic(
    parts: list[Path],
    destination: Path,
    text: str,
    settings: dict[str, Any],
    pause_seconds: float = 0.12,
    segment: Any | None = None,
) -> tuple[str, dict[str, float]]:
    if not parts:
        raise AudioQualityError("no WAV parts to merge")
    arrays: list[np.ndarray] = []
    sample_rate: int | None = None
    for index, part in enumerate(parts):
        audio, sr = sf.read(part, dtype="float32", always_2d=False)
        if np.asarray(audio).ndim != 1:
            raise AudioQualityError(f"WAV part is not mono: {part}")
        if sample_rate is None:
            sample_rate = int(sr)
        elif int(sr) != sample_rate:
            raise AudioQualityError("WAV parts have different sample rates")
        arrays.append(np.asarray(audio, dtype=np.float32))
        if index + 1 < len(parts):
            arrays.append(np.zeros(int(sample_rate * pause_seconds), dtype=np.float32))
    assert sample_rate is not None
    merged = np.concatenate(arrays)
    # Các phần đã được áp gain của giọng lúc chúng được thu; ghép xong chỉ còn trần đỉnh.
    return atomic_write_wav(
        destination, merged, sample_rate, text, settings, segment=segment, already_leveled=True
    )


def verify_mp3(path: Path) -> tuple[bool, str]:
    if not path.exists() or path.stat().st_size < 4096:
        return False, "MP3 missing or too small"
    ffmpeg = ffmpeg_executable()
    try:
        result = run_hidden(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(path), "-f", "null", "-"],
            timeout=3600,
            check=False,
        )
        if result.returncode != 0:
            return False, result.stderr[-3000:]
        return True, "ok"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def _concat_line(path: Path) -> str:
    escaped = path.resolve().as_posix().replace("'", "'\\''")
    return f"file '{escaped}'"


def _silence_file(work_dir: Path, milliseconds: int, sample_rate: int) -> Path:
    milliseconds = max(0, int(milliseconds))
    work_dir.mkdir(parents=True, exist_ok=True)
    path = work_dir / f"silence_{milliseconds:04d}ms_{sample_rate}.wav"
    if path.exists() and path.stat().st_size > 128:
        return path
    samples = np.zeros(int(sample_rate * milliseconds / 1000), dtype=np.float32)
    temp = path.with_name(path.stem + ".part" + path.suffix)
    temp.unlink(missing_ok=True)
    sf.write(temp, samples, sample_rate, subtype="PCM_16")
    with temp.open("rb+") as handle:
        os.fsync(handle.fileno())
    os.replace(temp, path)
    return path


def _ffmpeg_number(value: float) -> str:
    if not math.isfinite(value):
        raise AudioQualityError(f"FFmpeg metric is not finite: {value}")
    return format(value, ".10g")


def _parse_loudnorm_metrics(stderr: str) -> dict[str, float]:
    matches = re.findall(r'\{\s*"input_i".*?\}', stderr, flags=re.DOTALL)
    if not matches:
        raise AudioQualityError(f"FFmpeg loudnorm did not return JSON metrics: {stderr[-3000:]}")
    try:
        raw = json.loads(matches[-1])
        metrics = {
            key: float(raw[key])
            for key in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")
        }
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise AudioQualityError("FFmpeg loudnorm returned invalid metrics") from exc
    if not all(math.isfinite(value) for value in metrics.values()):
        raise AudioQualityError(f"FFmpeg loudnorm returned non-finite metrics: {metrics}")
    return metrics


def _measure_loudness(
    input_args: list[str],
    audio_cfg: dict[str, Any],
    *,
    timeout: float = 7200,
) -> dict[str, float]:
    ffmpeg = ffmpeg_executable()
    loudnorm = (
        f"loudnorm=I={_ffmpeg_number(float(audio_cfg['loudness_lufs']))}:"
        f"TP={_ffmpeg_number(float(audio_cfg['true_peak_db']))}:"
        f"LRA={_ffmpeg_number(float(audio_cfg['lra']))}:print_format=json"
    )
    command = [
        ffmpeg,
        "-hide_banner",
        "-nostats",
        "-loglevel",
        "info",
        "-nostdin",
        *input_args,
        "-map",
        "0:a:0",
        "-af",
        loudnorm,
        "-f",
        "null",
        "-",
    ]
    result = run_hidden(command, timeout=timeout, check=False)
    if result.returncode != 0:
        raise AudioQualityError(f"FFmpeg loudness measurement failed: {result.stderr[-3000:]}")
    return _parse_loudnorm_metrics(result.stderr)


def _master_chapter_pcm(concat_input: list[str], destination: Path,
                        audio_cfg: dict[str, Any], sample_rate: int) -> dict[str, float]:
    """Kênh hằng nhỏ đo chính envelope limiter, không suy gain từ MP3 mất dữ liệu."""
    ceiling = 10 ** (float(audio_cfg['true_peak_db']) / 20)
    # Limiter liên kết hai kênh; kênh 0 là audio, kênh 1 chỉ là đồng hồ gain.
    carrier = min(0.001, ceiling / 100)
    filters = (f"volume={MASTER_GAIN_DB}dB,aresample={sample_rate * 4},"
               f"aeval=exprs='val(0)|{carrier:.12g}':channel_layout=stereo,"
               f"alimiter=limit={ceiling:.12f}:level=false:latency=true,"
               f"aresample={sample_rate}")
    result = run_hidden([ffmpeg_executable(), '-hide_banner', '-nostats', '-loglevel', 'error',
                         '-nostdin', '-y', *concat_input, '-af', filters,
                         '-c:a', 'pcm_f32le', str(destination)], timeout=7200, check=False)
    if result.returncode:
        raise AudioQualityError(f"FFmpeg peak limiter failed: {result.stderr[-3000:]}")
    count = reduced = 0
    minimum = 1.0
    with sf.SoundFile(destination) as stream:
        for block in stream.blocks(blocksize=sample_rate, dtype='float64', always_2d=True):
            gain = block[:, 1] / carrier
            count += len(gain)
            # Sai số float/resample dưới 0,001 dB không được tính là limiter hoạt động.
            reduced += int(np.count_nonzero(gain < 1 - 1e-4))
            minimum = min(minimum, float(np.min(gain)))
    return {'limiter_reduced_fraction': reduced / count if count else 0.0,
            'limiter_reduced_seconds': reduced / sample_rate,
            'limiter_max_reduction_db': -20 * math.log10(max(minimum, 1e-12))}


def _source_timeline(
    entries: list[tuple[Path, int]],
    sample_rate: int,
) -> tuple[float, list[tuple[float, float]], list[float]]:
    elapsed = 0.0
    break_ranges: list[tuple[float, float]] = []
    join_times: list[float] = []
    for index, (path, break_ms) in enumerate(entries):
        try:
            info = sf.info(path)
        except Exception as exc:  # noqa: BLE001
            raise AudioQualityError(f"cannot inspect WAV: {path}: {exc}") from exc
        if info.channels != 1:
            raise AudioQualityError(f"chapter WAV is not mono: {path}")
        if info.samplerate != sample_rate:
            raise AudioQualityError(
                f"chapter WAV sample rate mismatch: {path}: {info.samplerate} != {sample_rate}"
            )
        if info.frames <= 0:
            raise AudioQualityError(f"chapter WAV is empty: {path}")
        elapsed += info.frames / sample_rate
        if index + 1 >= len(entries):
            continue
        join_times.append(elapsed)
        if break_ms <= 0:
            continue
        pause_seconds = break_ms / 1000.0
        break_ranges.append((elapsed, elapsed + pause_seconds))
        elapsed += pause_seconds
        join_times.append(elapsed)
    return elapsed, break_ranges, join_times


def _decode_mp3_candidate(candidate: Path, decoded_wav: Path) -> tuple[np.ndarray, int, int]:
    decoded_wav.unlink(missing_ok=True)
    command = [
        ffmpeg_executable(),
        "-hide_banner",
        "-nostats",
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        "-i",
        str(candidate),
        "-map",
        "0:a:0",
        "-codec:a",
        "pcm_f32le",
        str(decoded_wav),
    ]
    result = run_hidden(command, timeout=3600, check=False)
    if result.returncode != 0:
        raise AudioQualityError(f"temporary MP3 failed full decode: {result.stderr[-3000:]}")
    try:
        audio, sample_rate = sf.read(decoded_wav, dtype="float32", always_2d=True)
    except Exception as exc:  # noqa: BLE001
        raise AudioQualityError(f"cannot inspect decoded candidate: {exc}") from exc
    array = np.asarray(audio, dtype=np.float32)
    if array.ndim != 2 or array.shape[0] == 0:
        raise AudioQualityError(f"decoded candidate has invalid shape: {array.shape}")
    if not np.isfinite(array).all():
        raise AudioQualityError("decoded candidate contains NaN or infinity")
    return array, int(sample_rate), int(array.shape[1])


def _longest_true_run(mask: np.ndarray) -> int:
    values = np.asarray(mask, dtype=np.bool_)
    if not values.size or not values.any():
        return 0
    padded = np.concatenate((np.array([False]), values, np.array([False])))
    edges = np.flatnonzero(padded[1:] != padded[:-1])
    return int(np.max(edges[1::2] - edges[::2]))


def _flat_top_metrics(audio: np.ndarray, sample_rate: int) -> tuple[float, float]:
    if audio.size < 2:
        return 0.0, 0.0
    absolute = np.abs(audio.astype(np.float64))
    peak = float(np.max(absolute))
    if peak <= 0:
        return 0.0, 0.0
    high = absolute >= peak * CHAPTER_FLAT_TOP_RELATIVE_LEVEL
    derivative = np.abs(np.diff(audio.astype(np.float64), prepend=float(audio[0])))
    flat = high & (derivative <= CHAPTER_FLAT_TOP_DERIVATIVE)
    return float(np.mean(flat)), float(_longest_true_run(flat) / sample_rate)


def _silence_metrics(
    audio: np.ndarray,
    sample_rate: int,
    expected_breaks: list[tuple[float, float]],
) -> tuple[float, float, float]:
    frame_size = max(1, int(round(sample_rate * CHAPTER_SILENCE_FRAME_SECONDS)))
    frame_count = audio.size // frame_size
    if frame_count <= 0:
        return 0.0, 0.0, 0.0
    frames = audio[: frame_count * frame_size].astype(np.float64).reshape(frame_count, frame_size)
    rms = np.sqrt(np.mean(np.square(frames), axis=1))
    silent = rms <= 10 ** (CHAPTER_SILENCE_FLOOR_DBFS / 20.0)
    leading_frames = 0
    for value in silent:
        if not value:
            break
        leading_frames += 1
    trailing_frames = 0
    for value in silent[::-1]:
        if not value:
            break
        trailing_frames += 1
    centers = (np.arange(frame_count, dtype=np.float64) + 0.5) * frame_size / sample_rate
    expected = np.zeros(frame_count, dtype=np.bool_)
    for start, end in expected_breaks:
        expected |= (centers >= start) & (centers <= end)
    unexpected = silent & ~expected
    return (
        leading_frames * frame_size / sample_rate,
        trailing_frames * frame_size / sample_rate,
        _longest_true_run(unexpected) * frame_size / sample_rate,
    )


def _edge_silence_seconds(audio: np.ndarray, sample_rate: int) -> tuple[float, float]:
    """(leading, trailing) dead air, by the same floor the chapter check uses."""
    frame_size = max(1, int(round(sample_rate * CHAPTER_SILENCE_FRAME_SECONDS)))
    frame_count = audio.size // frame_size
    if frame_count <= 0:
        return 0.0, 0.0
    frames = audio[: frame_count * frame_size].astype(np.float64).reshape(frame_count, frame_size)
    rms = np.sqrt(np.mean(np.square(frames), axis=1))
    silent = rms <= 10 ** (CHAPTER_SILENCE_FLOOR_DBFS / 20.0)
    leading = 0
    for value in silent:
        if not value:
            break
        leading += 1
    trailing = 0
    for value in silent[::-1]:
        if not value:
            break
        trailing += 1
    if leading >= frame_count:
        return 0.0, 0.0  # nothing but silence: not this function's problem to solve
    return leading * frame_size / sample_rate, trailing * frame_size / sample_rate


def _internal_silence_runs(
    audio: np.ndarray,
    sample_rate: int,
) -> list[tuple[int, int]]:
    """(start_frame, end_frame) of every silent run that is not at either edge.

    Same floor as the edge measure and the chapter check, so all three agree on what silence
    is. Runs touching either end are excluded: those belong to `_edge_silence_seconds`, which
    caps them differently and for a different reason.
    """
    frame_size = max(1, int(round(sample_rate * CHAPTER_SILENCE_FRAME_SECONDS)))
    frame_count = audio.size // frame_size
    if frame_count <= 0:
        return []
    frames = audio[: frame_count * frame_size].astype(np.float64).reshape(
        frame_count, frame_size
    )
    rms = np.sqrt(np.mean(np.square(frames), axis=1))
    silent = rms <= 10 ** (CHAPTER_SILENCE_FLOOR_DBFS / 20.0)
    runs: list[tuple[int, int]] = []
    start: int | None = None
    for index, value in enumerate(silent):
        if value and start is None:
            start = index
        elif not value and start is not None:
            runs.append((start, index))
            start = None
    if start is not None:
        runs.append((start, len(silent)))
    return [run for run in runs if run[0] > 0 and run[1] < frame_count]


def _cap_internal_silence(
    audio: np.ndarray,
    sample_rate: int,
) -> tuple[np.ndarray, float]:
    """Shorten every over-long pause inside a take. Returns (audio, seconds removed).

    The pause is shortened, never removed: what is left is still the longest pause this book
    performs on purpose. A voice that stops for a second and a quarter mid-paragraph is not
    doing prosody, and the reader hears a dropout - but the sentence break itself is real and
    has to survive.
    """
    frame_size = max(1, int(round(sample_rate * CHAPTER_SILENCE_FRAME_SECONDS)))
    keep_frames = int(round(SEGMENT_INTERNAL_SILENCE_CAP_SECONDS / CHAPTER_SILENCE_FRAME_SECONDS))
    drop: list[tuple[int, int]] = []
    for start, end in _internal_silence_runs(audio, sample_rate):
        if end - start <= keep_frames:
            continue
        drop.append(((start + keep_frames) * frame_size, end * frame_size))
    if not drop:
        return audio, 0.0
    kept: list[np.ndarray] = []
    cursor = 0
    removed = 0
    for start, end in drop:
        kept.append(audio[cursor:start])
        removed += end - start
        cursor = end
    kept.append(audio[cursor:])
    return np.concatenate(kept), removed / sample_rate


def _cap_segment_edge_silence(
    entries: list[tuple[Path, int]],
    sample_rate: int,
    work_dir: Path,
) -> tuple[list[tuple[Path, int]], list[dict[str, Any]]]:
    """Substitute a trimmed copy for any take that opens or closes on too much dead air.

    The take on disk is never touched. It is the artifact every QA stage ruled on, its
    checksum is the key half the evidence in this project is filed under, and the silence is
    not a reason to re-judge the reading. What changes is only how much of that silence the
    assembler carries into the chapter.
    """
    capped: list[tuple[Path, int]] = []
    trimmed: list[dict[str, Any]] = []
    for index, (path, break_ms) in enumerate(entries):
        try:
            info = sf.info(str(path))
            audio, rate = sf.read(path, dtype="float32", always_2d=False)
        except Exception as exc:  # noqa: BLE001
            raise AudioQualityError(f"cannot read WAV: {path}: {exc}") from exc
        if rate != sample_rate or info.channels != 1:
            raise AudioQualityError(
                f"take is {rate} Hz x{info.channels}, the chapter is {sample_rate} Hz mono: {path}"
            )
        # FFmpeg's concat demuxer takes the first file's sample format for every file, so one
        # float take (a signal-rejected take kept for review is written as FLOAT) among 16-bit
        # ones is decoded as noise: 12-11 a chapter measured an infinite true peak and three more
        # ran 5-35 s long. Every take therefore reaches the joiner as the same 16-bit PCM.
        canonical = info.subtype == "PCM_16"
        samples = np.asarray(audio)
        leading, trailing = _edge_silence_seconds(samples, rate)
        start = int(round(max(0.0, leading - SEGMENT_EDGE_SILENCE_CAP_SECONDS) * rate))
        end = len(samples) - int(
            round(max(0.0, trailing - SEGMENT_EDGE_SILENCE_CAP_SECONDS) * rate)
        )
        edged = samples[start:end]
        removed_edges = (len(samples) - len(edged)) / rate
        # And the pauses inside it. A take can be perfectly framed and still stop dead in the
        # middle of a sentence, which is what chapter 10 of alpha.53 did after "công bằng" -
        # the single longest silence in 10,869 across the whole book, and the one the owner
        # picked out by ear.
        inner, removed_inner = _cap_internal_silence(edged, rate)
        if removed_edges <= 0.0 and removed_inner <= 0.0 and canonical:
            capped.append((path, break_ms))
            continue
        work_dir.mkdir(parents=True, exist_ok=True)
        target = work_dir / f"trimmed_{index:05d}_{path.stem}.wav"
        # Clip before the 16-bit write: libsndfile wraps out-of-range floats instead of clipping.
        sf.write(target, np.clip(inner, -1.0, 32767 / 32768), rate, subtype="PCM_16")
        capped.append((target, break_ms))
        if removed_edges <= 0.0 and removed_inner <= 0.0:
            continue  # Only the sample format changed; no silence was removed.
        trimmed.append(
            {
                "source": str(path),
                "leading_silence_seconds": round(leading, 3),
                "trailing_silence_seconds": round(trailing, 3),
                "internal_removed_seconds": round(removed_inner, 3),
                "removed_seconds": round(removed_edges + removed_inner, 3),
            }
        )
    return capped, trimmed


def _max_join_jump(audio: np.ndarray, sample_rate: int, join_times: list[float]) -> float:
    if audio.size < 2 or not join_times:
        return 0.0
    differences = np.abs(np.diff(audio.astype(np.float64)))
    radius = max(1, int(round(sample_rate * CHAPTER_JOIN_WINDOW_SECONDS)))
    maximum = 0.0
    for join_time in join_times:
        center = int(round(join_time * sample_rate)) - 1
        start = max(0, center - radius)
        end = min(differences.size, center + radius + 1)
        if end > start:
            maximum = max(maximum, float(np.max(differences[start:end])))
    return maximum


def _evaluate_chapter_quality(
    decoded: np.ndarray,
    sample_rate: int,
    channels: int,
    expected_duration: float,
    expected_breaks: list[tuple[float, float]],
    join_times: list[float],
    audio_cfg: dict[str, Any],
    mastering_input: dict[str, float],
    mastered_output: dict[str, float],
) -> ChapterQualityMetrics:
    mono = decoded[:, 0] if channels == 1 else np.mean(decoded, axis=1)
    raw_metrics = signal_metrics(mono, sample_rate)
    duration = raw_metrics["duration"]
    duration_error = duration - expected_duration
    dc_offset = float(np.mean(mono.astype(np.float64)))
    flat_top_fraction, longest_flat_top = _flat_top_metrics(mono, sample_rate)
    leading_silence, trailing_silence, unexpected_silence = _silence_metrics(
        mono,
        sample_rate,
        expected_breaks,
    )
    join_jump = _max_join_jump(mono, sample_rate, join_times)
    join_jump_dbfs = 20.0 * math.log10(join_jump) if join_jump > 0 else None
    target_lufs = float(audio_cfg["loudness_lufs"])
    target_peak = float(audio_cfg["true_peak_db"])
    output_lufs = mastered_output["input_i"]
    output_peak = mastered_output["input_tp"]
    loudness_delta = abs(output_lufs - target_lufs)

    hard_failures: list[str] = []
    if channels != 1:
        hard_failures.append(f"channels={channels}, expected mono")
    expected_sample_rate = int(audio_cfg["_expected_sample_rate"])
    if sample_rate != expected_sample_rate:
        hard_failures.append(f"sample_rate={sample_rate}, expected {expected_sample_rate}")
    if abs(duration_error) > CHAPTER_DURATION_HARD_TOLERANCE_SECONDS:
        hard_failures.append(f"duration error {duration_error:+.3f}s")
    if raw_metrics["rms"] < CHAPTER_MIN_RMS:
        hard_failures.append(f"RMS too low: {raw_metrics['rms']:.6f}")
    # LUFS là chẩn đoán: các giọng cân bằng phon không có cùng LUFS.
    if output_peak > target_peak + CHAPTER_TRUE_PEAK_HARD_MARGIN_DB:
        hard_failures.append(f"true peak too high: {output_peak:.2f} dBTP")
    if raw_metrics["clipping_fraction"] > CHAPTER_CLIPPING_HARD_FRACTION:
        hard_failures.append(f"clipping fraction {raw_metrics['clipping_fraction']:.4%}")
    if abs(dc_offset) > CHAPTER_DC_OFFSET_HARD:
        hard_failures.append(f"DC offset too high: {dc_offset:+.4f}")
    if longest_flat_top > CHAPTER_FLAT_TOP_HARD_SECONDS:
        hard_failures.append(f"flat top lasts {longest_flat_top:.3f}s")
    if unexpected_silence > CHAPTER_DROPOUT_HARD_SECONDS:
        hard_failures.append(f"unexpected silence lasts {unexpected_silence:.2f}s")
    if join_jump > CHAPTER_JOIN_JUMP_HARD:
        hard_failures.append(f"join discontinuity {join_jump:.3f}")

    review_flags: list[str] = []
    if loudness_delta > CHAPTER_LOUDNESS_REVIEW_TOLERANCE_LU:
        review_flags.append(f"loudness delta {loudness_delta:.2f} LU")
    if output_peak > target_peak + CHAPTER_TRUE_PEAK_REVIEW_MARGIN_DB:
        review_flags.append(f"true peak margin {output_peak - target_peak:+.2f} dB")
    if 0 < raw_metrics["clipping_fraction"] <= CHAPTER_CLIPPING_HARD_FRACTION:
        review_flags.append(f"nonzero clipping fraction {raw_metrics['clipping_fraction']:.4%}")
    if abs(dc_offset) > CHAPTER_DC_OFFSET_REVIEW:
        review_flags.append(f"DC offset {dc_offset:+.4f}")
    if longest_flat_top > CHAPTER_FLAT_TOP_REVIEW_SECONDS:
        review_flags.append(f"flat top {longest_flat_top:.3f}s")
    if unexpected_silence > CHAPTER_DROPOUT_REVIEW_SECONDS:
        review_flags.append(f"unexpected silence {unexpected_silence:.2f}s")
    if leading_silence > CHAPTER_EDGE_SILENCE_REVIEW_SECONDS:
        review_flags.append(f"leading silence {leading_silence:.2f}s")
    if trailing_silence > CHAPTER_EDGE_SILENCE_REVIEW_SECONDS:
        review_flags.append(f"trailing silence {trailing_silence:.2f}s")
    if join_jump > CHAPTER_JOIN_JUMP_REVIEW:
        review_flags.append(f"join discontinuity {join_jump:.3f}")

    return ChapterQualityMetrics(
        expected_duration_seconds=float(expected_duration),
        decoded_duration_seconds=float(duration),
        duration_error_seconds=float(duration_error),
        sample_rate=sample_rate,
        channels=channels,
        mastering_input_lufs=float(mastering_input["input_i"]),
        mastering_input_true_peak_db=float(mastering_input["input_tp"]),
        integrated_loudness_lufs=float(output_lufs),
        true_peak_db=float(output_peak),
        loudness_range_lu=float(mastered_output["input_lra"]),
        rms=float(raw_metrics["rms"]),
        peak=float(raw_metrics["peak"]),
        clipping_fraction=float(raw_metrics["clipping_fraction"]),
        dc_offset=dc_offset,
        flat_top_fraction=flat_top_fraction,
        longest_flat_top_seconds=longest_flat_top,
        leading_silence_seconds=leading_silence,
        trailing_silence_seconds=trailing_silence,
        longest_unexpected_silence_seconds=unexpected_silence,
        max_join_jump=join_jump,
        max_join_jump_dbfs=join_jump_dbfs,
        hard_failures=tuple(hard_failures),
        review_flags=tuple(review_flags),
    )


def chapter_assembly_manifest(
    wavs: Iterable[Path | tuple[Path, int]],
    settings: dict[str, Any],
    *, title: str, book_title: str, track: int,
) -> dict[str, Any]:
    """Hash actual ordered inputs, including breaks and encoder/mastering settings."""
    entries = []
    for item in wavs:
        path, pause = item if isinstance(item, tuple) else (item, 0)
        entries.append({"sha256": sha256_file(Path(path)), "break_ms": max(0, int(pause))})
    return {
        "version": 1,
        "wavs": entries,
        "settings": json.loads(json.dumps(settings, ensure_ascii=False, sort_keys=True)),
        "title": title, "book_title": book_title, "track": int(track),
    }


def assemble_chapter_atomic_with_metrics(
    wavs: Iterable[Path | tuple[Path, int]],
    output: Path,
    settings: dict[str, Any],
    *,
    title: str,
    book_title: str,
    track: int,
    work_dir: Path | None = None,
    retain_for_review: bool = False,
) -> ChapterAssemblyResult:
    entries: list[tuple[Path, int]] = []
    for item in wavs:
        if isinstance(item, tuple):
            path, break_ms = item
            entries.append((Path(path), max(0, int(break_ms))))
        else:
            entries.append((Path(item), 0))
    if not entries:
        raise AudioQualityError("chapter has no WAV files")
    for path, _ in entries:
        if not path.exists():
            raise AudioQualityError(f"missing WAV: {path}")

    output.parent.mkdir(parents=True, exist_ok=True)
    concat = output.with_suffix(".concat.part.txt")
    temp = output.with_name(output.stem + ".part" + output.suffix)
    decoded_temp = output.with_name(output.stem + ".qa.part.wav")
    limited_temp = output.with_name(output.stem + ".limited.part.wav")
    sample_rate = int(settings["tts"]["sample_rate"])
    silence_dir = work_dir or output.parent / ".silence_cache"
    # Cap dead air at the take's edges before the timeline is measured, so the expected
    # duration and the break ranges describe what is actually going into the chapter.
    entries, trimmed_edges = _cap_segment_edge_silence(entries, sample_rate, silence_dir)
    expected_duration, expected_breaks, join_times = _source_timeline(entries, sample_rate)
    temp.unlink(missing_ok=True)
    decoded_temp.unlink(missing_ok=True)
    candidate_checksum: str | None = None
    # Gain master cố định; LUFS chỉ chẩn đoán theo settings đã khóa.
    audio = dict(settings['audio'])
    ffmpeg = ffmpeg_executable()
    concat_input = ["-f", "concat", "-safe", "0", "-i", str(concat)]
    try:
        concat_paths: list[Path] = []
        for index, (path, break_ms) in enumerate(entries):
            concat_paths.append(path)
            if index + 1 < len(entries) and break_ms > 0:
                concat_paths.append(_silence_file(silence_dir, break_ms, sample_rate))
        atomic_write_text(concat, "\n".join(_concat_line(path) for path in concat_paths) + "\n")

        mastering_input = _measure_loudness(concat_input, audio)
        limiter_metrics = _master_chapter_pcm(concat_input, limited_temp, audio, sample_rate)
        command = [
            ffmpeg,
            "-hide_banner",
            "-nostats",
            "-loglevel",
            "error",
            "-nostdin",
            "-y",
            '-i', str(limited_temp),
            "-map",
            "0:a:0",
            "-af",
            'pan=mono|c0=c0',
            "-ar",
            str(sample_rate),
            "-ac",
            "1",
            "-codec:a",
            "libmp3lame",
            "-b:a",
            str(audio["mp3_bitrate"]),
            "-threads",
            "1",
            "-fflags",
            "+bitexact",
            "-flags:a",
            "+bitexact",
            "-map_metadata",
            "-1",
            "-id3v2_version",
            "3",
            "-write_id3v1",
            "0",
            "-metadata",
            f"album={book_title}",
            "-metadata",
            f"title={title}",
            "-metadata",
            f"track={track}",
            str(temp),
        ]
        result = run_hidden(command, timeout=7200, check=False)
        if result.returncode != 0:
            raise AudioQualityError(f"FFmpeg chapter assembly failed: {result.stderr[-3000:]}")
        if not temp.exists() or temp.stat().st_size < 4096:
            raise AudioQualityError("FFmpeg chapter assembly produced a missing or undersized MP3")
        candidate_checksum = sha256_file(temp)
        mastered_output = _measure_loudness(["-i", str(temp)], audio, timeout=3600)
        decoded, decoded_sample_rate, channels = _decode_mp3_candidate(temp, decoded_temp)
        quality_audio_cfg = {**audio, "_expected_sample_rate": sample_rate}
        quality = _evaluate_chapter_quality(
            decoded,
            decoded_sample_rate,
            channels,
            expected_duration,
            expected_breaks,
            join_times,
            quality_audio_cfg,
            mastering_input,
            mastered_output,
        )
        quality = replace(quality, **limiter_metrics)
        # Pipeline giữ chương giải mã được để nghe lại; phán quyết lỗi vẫn đi cùng metrics.
        if quality.hard_failures and not retain_for_review:
            raise ChapterQualityError(
                "temporary MP3 failed chapter QA: " + "; ".join(quality.hard_failures),
                artifact_sha256=candidate_checksum,
                metrics=quality.to_dict(),
                failure_codes=("CHAPTER_QA_HARD_FAILURE",),
            )
        if trimmed_edges:
            # Attached before the review check, not after it. A chapter that fails is the one
            # somebody has to diagnose, and leaving this out of its metrics says the edges
            # were never trimmed when they were - which is exactly the wrong turn it caused
            # on alpha.53 chapter 10, where the real cause was silence *inside* a take and
            # the empty list pointed at the edge cap instead.
            quality = replace(
                quality,
                trimmed_segment_edges=tuple(
                    f"{Path(item['source']).name}: đầu {item['leading_silence_seconds']}s "
                    f"cuối {item['trailing_silence_seconds']}s, cắt bớt "
                    f"{item['removed_seconds']}s"
                    for item in trimmed_edges
                ),
            )
        blocking_review_flags = chapter_review_flags_that_block(quality.review_flags)
        if settings.get("quality_profile") == "high_quality" and blocking_review_flags and not retain_for_review:
            raise ChapterQualityError(
                "temporary MP3 requires review under high-quality policy: "
                + "; ".join(blocking_review_flags),
                artifact_sha256=candidate_checksum,
                metrics=quality.to_dict(),
                failure_codes=("CHAPTER_QA_REVIEW_REQUIRED",),
                review_required=True,
            )
        with temp.open("rb+") as handle:
            os.fsync(handle.fileno())
        os.replace(temp, output)
        # Mốc lấy SAU cắt lặng, theo đúng thứ tự file được master; gain không đổi số mẫu.
        spans = []
        at = 0.0
        for index, (path, pause) in enumerate(entries):
            duration = sf.info(path).duration
            spans.append((at, at+duration))
            at += duration + (pause/1000 if index+1 < len(entries) else 0)
        scale = quality.decoded_duration_seconds/at if at else 1.0
        return ChapterAssemblyResult(checksum=candidate_checksum, quality=quality,
                                    timeline=tuple((a*scale, b*scale) for a, b in spans))
    except ChapterQualityError:
        raise
    except AudioQualityError as exc:
        raise ChapterQualityError(
            str(exc),
            artifact_sha256=candidate_checksum,
            metrics={"assembly_error": str(exc)},
            failure_codes=("CHAPTER_ASSEMBLY_FAILED",),
        ) from exc
    finally:
        concat.unlink(missing_ok=True)
        decoded_temp.unlink(missing_ok=True)
        limited_temp.unlink(missing_ok=True)
        if temp.exists() and temp != output:
            temp.unlink(missing_ok=True)


def assemble_chapter_atomic(
    wavs: Iterable[Path | tuple[Path, int]],
    output: Path,
    settings: dict[str, Any],
    *,
    title: str,
    book_title: str,
    track: int,
    work_dir: Path | None = None,
) -> str:
    """Backward-compatible checksum-only wrapper for the pipeline currently in production."""
    result = assemble_chapter_atomic_with_metrics(
        wavs,
        output,
        settings,
        title=title,
        book_title=book_title,
        track=track,
        work_dir=work_dir,
    )
    return result.checksum


def write_playlist_atomic(chapter_files: list[Path], output: Path) -> None:
    rows = ["#EXTM3U"] + [f"chapters/{path.name}" for path in chapter_files]
    atomic_write_text(output, "\n".join(rows) + "\n")


def export_json_atomic(path: Path, payload: Any) -> None:
    from .io_utils import atomic_write_json

    atomic_write_json(path, payload)
