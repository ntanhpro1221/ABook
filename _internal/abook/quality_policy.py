from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import Any

from . import book_paths
from .audio_transform_contract import (
    POSTPROCESS_ALGORITHM,
    POSTPROCESS_OUTPUT_CODEC,
    POSTPROCESS_PROFILE_TEMPO,
    POSTPROCESS_TEMPO_DENOMINATOR,
    POSTPROCESS_TEMPO_NUMERATOR,
)
from .config import canonical_json, settings_hash
from .speaker_pass import ALGORITHM as SPEAKER_PASS_ALGORITHM
from .runtime_contract import (
    TIMM_CACHE_REVISION,
    WAV2VEC2_CACHE_REVISION,
    installed_dependency_provenance,
    relocated_model_path,
)


QUALITY_POLICY_VERSION = 2
LISTENER_CAST_OPERATIONS = "atomic_cast_receipt_v1"
HASH_CHUNK_BYTES = 1024 * 1024
# One name for the stage, defined where the rows are written. Two spellings of the same
# string means the writer and the reader can be bumped apart, and a chapter would then
# be checked against evidence recorded under a stage nobody looks up.
from .database import (  # noqa: E402,F401 - re-exported under this module's name
    CHAPTER_POST_ENCODE_QUALITY_STAGE as CHAPTER_QUALITY_STAGE,
)
SEGMENT_CONTENT_STAGE = "segment_asr_content_v1"
TEXT_SEGMENTATION_STAGE = "text_segmentation_v1"
ANALYSIS_CASTING_STAGE = "analysis_casting_v27"
TEXT_SEGMENTATION_IMPLEMENTATION_FILES = (
    "text_processing.py",
    # Lớp chữ hoa/thường mà luật tách đoạn dùng (vd. chủ ngữ tên riêng "Ánh đã...").
    "vietnamese_letters.py",
)
ANALYSIS_CASTING_IMPLEMENTATION_FILES = (
    "speaker_labels.py",
    "analysis.py",
    "schemab_codec.py",
    "schemab2_codec.py",
    "webui/studio_setup.py",
    "studio_names.py",
    "readaloud/english_policy.py",
    "readaloud/english_policy.json",
    "readaloud/japanese_policy.py",
    "readaloud/japanese_policy.json",
    "readaloud/japanese_lexicon.txt.gz",
    "romanization.py",
    "readaloud/names.py",
    "readaloud/stutter.py",  # chữ nói lắp không gửi đi phiên âm như tên (analysis._name_candidate_contexts)
    "character_registry.py",
    "models.py",
    "name_snap.py",
    "vietnamese_letters.py",
    "speaker_pass.py",
    "voice_balance.py",
    "assets/voice_balance.json",
    "assets/voice_rank.json",
    "voice_catalog.py",
)
QUALITY_IMPLEMENTATION_FILES = (
    "speaker_labels.py",
    "book_paths.py",
    "analysis.py",
    "schemab_codec.py",
    "schemab2_codec.py",
    "webui/studio_setup.py",
    "asr.py",
    "asr_contract.py",
    "audio_io.py",
    "book_levels.py",
    "_vendor/zwicker/loudness_zwst.py",
    "_vendor/zwicker/_main_loudness.py",
    "_vendor/zwicker/_calc_slopes.py",
    "_vendor/zwicker/_get_rns_index.py",
    "_vendor/zwicker/noct_spectrum.py",
    "_vendor/zwicker/_filter_bandwidth.py",
    "_vendor/zwicker/_n_oct_time_filter.py",
    "_vendor/zwicker/_center_freq.py",
    "_vendor/zwicker/_nominal_frequency.py",
    "_vendor/zwicker/amp2db.py",
    "audio_transform_contract.py",
    "character_registry.py",
    "config.py",
    "database.py",
    "english_vi.py",
    "listener_overrides.py",
    "cast_operations.py",
    "cast_contract.py",
    "aliases.py",
    "models.py",
    "name_snap.py",
    "pipeline.py",
    "perceptual_qa.py",
    "perceptual_contract.py",
    "quality_policy.py",
    "speaker_pass.py",
    "readaloud/names.py",
    "readaloud/english_policy.py",
    "readaloud/english_policy.json",
    "readaloud/japanese_policy.py",
    "readaloud/japanese_policy.json",
    "readaloud/japanese_lexicon.txt.gz",
    "readaloud/abbreviations.py",
    "readaloud/japanese_delivery.py",
    "readaloud/japanese_audio.py",
    "readaloud/readings.py",
    "readaloud/shouts.py",
    "readaloud/stutter.py",
    "readaloud/sound_policy.json",
    "readaloud/studio_tn.py",
    "readaloud/symbols.py",
    "readaloud/vieneu.py",
    "readaloud/phoneme_policy.py",
    "readaloud/shared_words.json",
    "readaloud/shared_rulings.py",
    "readaloud/name_sounds.json",
    "webui/word_timing.py",
    "webui/store.py",
    "readaloud/english_words.txt",
    "assets/english_phones.txt.gz",
    "recovery.py",
    "romanization.py",
    "runtime_contract.py",
    "studio_names.py",
    "text_processing.py",
    "tts.py",
    "vieneu_limits.py",
    "vieneu_input_policy.json",
    "readaloud/vieneu_input.py",
    "tts_pool.py",
    "runtime_overlap.py",
    "vieneu_batch.py",
    "teller_voice.py",
    "tts_contract.py",
    "voice_balance.py",
    "assets/voice_balance.json",
    "assets/voice_rank.json",
    "voice_catalog.py",
    "vietnamese_syllable.py",
    "vietnamese_letters.py",
    "word_break.py",
    "assets/word_break_tokenizer.json.gz",
    "assets/word_break_duc_tri.json",
    "../pyproject.toml",
    "../uv.lock",
)


# Số phiên bản của CHÍNH app (dòng `version` của pyproject) đổi ở mỗi bản phát hành mà không đổi một mẫu âm thanh nào. Băm
# nguyên byte thì mỗi lần cập nhật app xoá bằng chứng QA của mọi cuốn cũ: lần "Áp dụng thay đổi" hay "Làm tiếp" đầu tiên
# sau đó ASR lại cả cuốn và dựng lại mọi MP3 (29-09: 0.4.3, 0.4.4, 0.4.5 trong cùng một ngày). Thư viện phụ thuộc - thứ
# thật sự đổi âm thanh - vẫn nằm trong hash như cũ.
PROJECT_VERSION_LINE = re.compile(rb'(?m)^version\s*=\s*"[^"\r\n]*"')
# uv.lock ghi lại đúng con số ấy ở mục của chính gói (`name = "abook"` ngay trên `version`); bản phát hành nâng cả hai (11-10:
# lock còn 0.4.48 khi pyproject đã 0.4.49 -> `uv lock --check` đỏ). Chỉ mục ấy - phiên bản của phụ thuộc vẫn vào hash.
LOCK_OWN_VERSION = re.compile(rb'(?m)^(name = "abook"\r?\nversion = )"[^"\r\n]*"')


def _hashed_bytes(filename: str, data: bytes) -> bytes:
    if filename == "../pyproject.toml":
        return PROJECT_VERSION_LINE.sub(b'version = "*"', data, count=1)
    if filename == "../uv.lock":
        return LOCK_OWN_VERSION.sub(rb'\1"*"', data, count=1)
    return data


def implementation_files_hash(filenames: tuple[str, ...]) -> str:
    package_root = Path(__file__).resolve().parent
    digest = hashlib.sha256()
    for filename in filenames:
        path = (package_root / filename).resolve()
        digest.update(filename.encode("utf-8"))
        digest.update(b"\0")
        digest.update(_hashed_bytes(filename, path.read_bytes()))
        digest.update(b"\0")
    return digest.hexdigest()


def quality_implementation_hash() -> str:
    return implementation_files_hash(QUALITY_IMPLEMENTATION_FILES)


def text_segmentation_implementation_hash() -> str:
    return implementation_files_hash(TEXT_SEGMENTATION_IMPLEMENTATION_FILES)


def analysis_casting_implementation_hash() -> str:
    return implementation_files_hash(ANALYSIS_CASTING_IMPLEMENTATION_FILES)


def external_file_hash(path_value: str, *, trusted_root: Path | None = None) -> str:
    root = trusted_root if trusted_root is not None else Path(os.environ.get("ABOOK_RUNTIME", "runtime")).absolute()
    path = book_paths.safe_inside(root, path_value)
    if path is None or not path.is_file():
        return "MISSING"
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(HASH_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def voice_preview_assets_hash() -> str:
    preview_root = Path(__file__).resolve().parent / "assets" / "voice_previews"
    digest = hashlib.sha256()
    previews = sorted(preview_root.glob("*.wav"), key=lambda path: path.name.casefold())
    if not previews:
        return "MISSING"
    for preview in previews:
        digest.update(preview.name.encode("utf-8"))
        digest.update(b"\0")
        with preview.open("rb") as handle:
            while chunk := handle.read(HASH_CHUNK_BYTES):
                digest.update(chunk)
        digest.update(b"\0")
    return digest.hexdigest()


def build_quality_policy(settings: dict[str, Any]) -> dict[str, Any]:
    from .webui import word_timing

    aligner_folder = word_timing.model_dir()
    return {
        "policy_version": QUALITY_POLICY_VERSION,
        "word_break_aligner": {
            name: external_file_hash(str(aligner_folder / name), trusted_root=aligner_folder)
            if aligner_folder is not None else "MISSING"
            for name in word_timing.MODEL_FILES
        },
        "implementation_hash": quality_implementation_hash(),
        "stage_fingerprints": {
            TEXT_SEGMENTATION_STAGE: text_segmentation_implementation_hash(),
            ANALYSIS_CASTING_STAGE: analysis_casting_implementation_hash(),
        },
        "settings_hash": settings_hash(settings),
        "runtime_dependencies": installed_dependency_provenance(),
        "algorithms": {
            "listener_cast_operations": LISTENER_CAST_OPERATIONS,
            "text_parser": "spoken_token_invariant_v2",
            "casting": "canonical_identity_host_semantic_lock_director_ledger_v28",
            "speaker_pass": SPEAKER_PASS_ALGORITHM,
            "segment_signal": "signal_gate_vocalization_delivery_v4",
            "candidate_postprocess": POSTPROCESS_ALGORITHM,
            "asr_content": "evidence_gated_name_pronunciation_delivery_v10",
            "perceptual_naturalness": (
                "utmosv2_relative_voice_baseline_candidate_requirement_v2"
            ),
            "chapter_mastering": "constant_5db_oversampled_true_peak_limiter_full_decode_v1",
        },
        "settings": {
            "quality_profile": settings["quality_profile"],
            "candidate_postprocess": {
                "profile": POSTPROCESS_PROFILE_TEMPO,
                "tempo_numerator": POSTPROCESS_TEMPO_NUMERATOR,
                "tempo_denominator": POSTPROCESS_TEMPO_DENOMINATOR,
                "codec": POSTPROCESS_OUTPUT_CODEC,
            },
            "tts": {
                "sample_rate": settings["tts"]["sample_rate"],
                "min_rms": settings["tts"]["min_rms"],
                "max_clipping_fraction": settings["tts"]["max_clipping_fraction"],
            },
            "asr": {
                "model": settings["asr"]["model"],
                "required": settings["asr"]["required"],
                "beam_size": settings["asr"]["beam_size"],
                "min_similarity": settings["asr"]["min_similarity"],
                "max_wer": settings["asr"]["max_wer"],
                "repair_rounds": settings["asr"]["repair_rounds"],
                "failure_policy": settings["asr"]["failure_policy"],
            },
            "perceptual_qa": {
                "enabled": settings["perceptual_qa"]["enabled"],
                "failure_policy": settings["perceptual_qa"]["failure_policy"],
                "checkpoint_path": settings["perceptual_qa"]["checkpoint_path"],
                "checkpoint_sha256": external_file_hash(
                    str(relocated_model_path(settings["perceptual_qa"]["checkpoint_path"]))
                ),
                "wav2vec2_revision": WAV2VEC2_CACHE_REVISION,
                "timm_backbone_revision": TIMM_CACHE_REVISION,
                "voice_previews_sha256": voice_preview_assets_hash(),
                "model_config": settings["perceptual_qa"]["model_config"],
                "fold": settings["perceptual_qa"]["fold"],
                "model_seed": settings["perceptual_qa"]["model_seed"],
                "device": settings["perceptual_qa"]["device"],
                "predict_dataset": settings["perceptual_qa"]["predict_dataset"],
                "review_delta": settings["perceptual_qa"]["review_delta"],
                "minimum_duration_seconds": settings["perceptual_qa"][
                    "minimum_duration_seconds"
                ],
                "num_repetitions": settings["perceptual_qa"]["num_repetitions"],
                "repair_rounds": settings["perceptual_qa"]["repair_rounds"],
                "inference_seed": settings["perceptual_qa"]["inference_seed"],
                "remove_silent_section": settings["perceptual_qa"][
                    "remove_silent_section"
                ],
            },
            "audio": {
                "mp3_bitrate": settings["audio"]["mp3_bitrate"],
                "loudness_lufs": settings["audio"]["loudness_lufs"],
                "true_peak_db": settings["audio"]["true_peak_db"],
                "lra": settings["audio"]["lra"],
            },
        },
    }


def quality_policy_hash(policy: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(policy).encode("utf-8")).hexdigest()
