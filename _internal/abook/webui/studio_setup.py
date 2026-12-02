"""Cài Studio (phần làm sách nói) từ trong app Windows đóng gói - docs/PACKAGING.md bước 5.

App đóng gói chỉ mang phần nghe (Python nhúng, ~30 MB). Studio - thư viện của dây chuyền, model, Ollama, ~20-25 GB -
chỉ tải khi người dùng bấm "Cài Studio". Mọi thứ nằm trong MỘT thư mục (`%LOCALAPPDATA%\\ABook\\Studio`): không đụng
PATH, không cài gì toàn máy; mỗi công cụ tải về là một bản ghim cứng (URL + SHA-256), thư viện là đúng danh sách của
runtime đã làm ra sách (`shell/python/studio-requirements.txt`). Từng bước có dấu hoàn tất: mất mạng hay tắt máy giữa
chừng thì bấm lại là làm tiếp từ bước dở (file tải dở giữ ở `.part`, tải tiếp bằng Range).

Chạy ở một luồng nền của host (webui/host.py); giao diện hỏi `status()`. Không hỏi gì giữa chừng (AGENTS.md).
"""
from __future__ import annotations

import argparse
import filecmp
import hashlib
import http.client
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .install_lock import InstallLock, kill_tree
from ..speaker_pass import (
    SPEAKER_MODEL,
    TOKENIZER_FILE,
    TOKENIZER_FOLDER,
    TOKENIZER_SHA256,
    TOKENIZER_SIZE,
    TOKENIZER_URL,
    paired_speaker_model,
)

STUDIO_FOLDER = "Studio"
# Trong thư mục dự án: bản mã nào đã bắt đầu cuốn này (StudioSetup.code_for).
CODE_PIN_FILE = "studio_code.json"
CREATE_NO_WINDOW = 0x08000000
# Every `uv pip install -r <hashed manifest>`: the manifest carries --extra-index-url and a pin may exist only there.
UV_INDEX_STRATEGY = ("--index-strategy", "unsafe-best-match")
# Revisions present in the measured local Studio cache; ONNX also matches vieneu_module._CODEC.
MOSS_REVISIONS = {
    "OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano": "6aa02b01e445cc585582cf0ba480bc3ea6c8dd68",
    "OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX": "ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae",
}
FASTER_WHISPER_REPO = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
FASTER_WHISPER_REVISION = "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf"
# Thư viện ~6 GB, model ~14 GB (hai model Q8 4,3 GB: phân tích + người nói), Ollama ~1,5 GB, cộng chỗ cho bản tải dở và cache.
MIN_FREE_BYTES = 35 * 1024**3
PYTHON_VERSION = "3.11"
# Ollama RIÊNG của Studio (chủ sách 28-09: phụ thuộc nằm trọn trong app, gỡ là gỡ hết): bản trong Studio\tools\ollama,
# model trong Studio\models\ollama, "home" (khoá định danh) trong Studio\ollama-home, cổng riêng - không bao giờ dùng
# hay đụng Ollama cài sẵn trên máy (máy có sẵn Ollama ở 11434 vẫn chạy song song được).
OLLAMA_PORT = 11439
OLLAMA_ADDRESS = f"http://127.0.0.1:{OLLAMA_PORT}"


@dataclass(frozen=True)
class Download:
    name: str
    url: str
    sha256: str
    size: int


# Nâng: đổi URL + băm (GitHub cho sẵn `digest` của từng tệp: gh api repos/<repo>/releases/latest), thử cài lại.
UV = Download("uv", "https://github.com/astral-sh/uv/releases/download/0.13.5/uv-x86_64-pc-windows-msvc.zip",
              "a38b8d1902b7cfbc76b423ba1bb456f623f42064cdc72628b6075b89afd1019a", 15_264_056)
# runtime_contract đòi UTMOSv2 cài từ git (vcs_info.commit_id) - MinGit là bản Git nhúng chính thức của Git for Windows.
MINGIT = Download("git", "https://github.com/git-for-windows/git/releases/download/v2.56.0.windows.3/"
                  "MinGit-2.56.0.3-64-bit.zip",
                  "2e5619966e588fde5f8122c5557cad50c0fbafcaed736689f40ec1dfb1d78ea7", 39_854_943)
# Ollama: ĐÚNG bản dây chuyền đã được đo và kiểm (máy dev 0.33.2 - mọi lượt đo model, mọi cuốn đã làm), không phải bản
# mới nhất. Thử thật 28-09 với 0.34.4: cùng prompt, qwen3:8b sinh 360 token thay vì 61 (bản mới cho model "suy nghĩ" trước
# khi trả JSON) -> hết ngân sách đầu ra, cuốn thử hỏng ở khâu phân tích. Nâng Ollama là một phiên bản dây chuyền: đo lại
# trên bộ LN rồi mới đổi ghim (Studio đã cài tự biết phải cập nhật - `outdated`).
OLLAMA = Download("ollama", "https://github.com/ollama/ollama/releases/download/v0.33.2/ollama-windows-amd64.zip",
                  "2439cbea65310b1aadf7d8fc41d7faf5d033f920d42e00a476c58bf9bff6950e", 1_460_134_793)

# Dữ liệu chỉ Studio dùng, bộ cài chỉ-nghe KHÔNG mang (~21 MB chưa nén, chiếm hơn nửa mã app): từ điển phát âm tiếng Anh
# của khâu phân tích (analysis.CMUDICT_PATH) và 21 giọng nghe thử (voice_catalog, perceptual_qa, "Nghe thử giọng"). Tên
# tương đối với `abook/assets`. Mã khoá chất lượng đọc chúng ở `<thư mục abook>/assets/...` (đường cố định trong file khoá)
# nên Studio đặt đúng chỗ ấy (`place_assets`) - cả ở mã của app lẫn mỗi bản chép mã. scripts/build_windows_app.ps1 loại đúng
# các tên này khỏi bộ cài (test_studio_assets kiểm hai danh sách trùng nhau); scripts/pack_studio_assets.py đóng gói.
ASSET_PATHS = ("cmudict.dict", "voice_previews")
# Gói zip của scripts/pack_studio_assets.py (đúng các ASSET_PATHS, giữ nguyên byte của abook/assets). Nâng: đóng gói lại,
# đăng lên nơi chứa, đổi URL (ghim theo commit) + băm + cỡ ở đây. QUY ƯỚC: URL còn chữ PIN_REVISION nghĩa là chưa đăng -
# scripts/release.py từ chối dựng bản phát hành.
# Gói 2 (04-10): thêm giọng nghe thử ZeroTTS (voice_previews/zerotts_*.wav) và Supertonic (supertonic_*.wav). Gói 1 =
# 234640f0…/studio-assets-1.zip, 3e7d31b5…, 14 561 173.
STUDIO_ASSETS = Download("studio-assets", "https://huggingface.co/NGDtuanh/abook-analyzer/resolve/9f35bf23b2326ead7fa660e34a08076dba1d9895/"
                         "studio-assets/studio-assets-3.zip", "262add0c494a08ec2572f2c6c6d18c11a67450b0c733b41ee7150278dab87235", 21_103_743)

# Model căn từng chữ khi nghe (webui/word_timing.py, docs/LISTEN_ANYTHING.md "Word timings"): wav2vec2 CTC tiếng Việt
# `dragonSwing/wav2vec2-base-vietnamese` (Apache-2.0) xuất ONNX int8 (122 MB) + từ điển ký tự. Chỉ Studio dùng (căn lúc đóng gói
# sách), nên nằm trong Studio chứ không trong bộ cài chỉ-nghe. Studio đặt vào `runtime\models\wordalign` (word_timing.model_dir đọc
# ABOOK_RUNTIME). scripts/pack_word_align_model.py dựng đúng ba file này; băm + cỡ là của file thật. Nâng: dựng lại, đăng lên
# nơi chứa, đổi PIN_REVISION trong URL (ghim theo commit) + băm + cỡ. QUY ƯỚC như STUDIO_ASSETS: còn chữ PIN_REVISION nghĩa là chưa
# đăng - scripts/release.py từ chối dựng bản phát hành.
WORD_ALIGN_FOLDER = "wordalign"
WORD_ALIGN_MODEL = "wav2vec2-vi-int8.onnx"
WORD_ALIGN_BASE = "https://huggingface.co/NGDtuanh/abook-analyzer/resolve/9f35bf23b2326ead7fa660e34a08076dba1d9895/word-align/"
WORD_ALIGN_FILES = (
    Download(WORD_ALIGN_MODEL, WORD_ALIGN_BASE + WORD_ALIGN_MODEL,
             "ec91b6e298067ee7004388c52db8cc7b0635331dc25e03f32bd3473859c7970d", 121_984_263),
    Download("vocab.json", WORD_ALIGN_BASE + "vocab.json",
             "fafcf551cbf1637bfa545efa919d9f8f8a4dbdea917d245417da1448a5aef914", 997),
    Download("preprocessor_config.json", WORD_ALIGN_BASE + "preprocessor_config.json",
             "1d6c9dff32fabde9f50b3878d49278ebb94acd1ac2a2dbe0ddd0b69499f5a096", 227),
)


def word_align_pin() -> str:
    """Mã ghim của model căn chữ: đổi khi bất kỳ băm nào đổi (Studio đã cài thấy bước này "cũ" và tải lại)."""
    return hashlib.sha256("\n".join(f"{item.name} {item.sha256}" for item in WORD_ALIGN_FILES).encode()).hexdigest()


@dataclass(frozen=True)
class PublishedModel:
    """Model phân tích tự huấn luyện, đăng trên Hugging Face (chủ sách 28-09: đăng công khai để Studio tải về;
    scripts/publish_model.py). Đường tải ghim theo commit. `parts`: thường một file; nhiều phần thì ghép theo thứ tự (nơi
    đăng giới hạn cỡ mỗi tệp). `sha256` là băm của CẢ file, cũng là digest lớp model trong Ollama: Ollama kiểm lại khi
    nhận, và model tạo từ đúng file ấy trùng từng byte bản đã đo trên máy dev (thử 28-09: /api/create chỉ với `files` cho
    cùng lớp cấu hình và lớp model như `ollama create` của serve_lora.py).

    `template` + `parameters`: lớp khuôn chat và tham số của bản đã đo, khi GGUF một mình không đủ. Nền Qwen3-8B là một ca
    như thế: tạo chỉ từ file, Ollama lấy khuôn Jinja thô trong GGUF (4.673 ký tự) chứ không phải khuôn qwen3 của nó (1.715
    ký tự, lượt đo dùng) và không có `stop` - đo 29-09. Khuôn là một file trong `model_templates/` đi cùng app, ghim bằng
    `template_sha256` (cũng là digest lớp khuôn trong Ollama); tham số là đúng JSON lớp tham số.
    """

    name: str
    parts: tuple[Download, ...]
    sha256: str
    size: int
    template: str = ""
    template_sha256: str = ""
    parameters: str = ""
    analysis_output_schema: str = "v5"
    director_critic_supported: bool = True

    def __post_init__(self) -> None:
        if self.analysis_output_schema not in {"v5", "B", "B2"}:
            raise ValueError("Unsupported analyzer output schema")
        if type(self.director_critic_supported) is not bool:
            raise ValueError("director_critic_supported must be boolean")
        if self.analysis_output_schema in {"B", "B2"}:
            object.__setattr__(self, "director_critic_supported", False)


# Tên model trong cài đặt phân tích (config.py) -> nơi tải. Model không có ở đây kéo từ kho Ollama như cũ.
# Khuôn chat của model đã đăng (PublishedModel.template), đi cùng app - scripts/publish_model.py ghi ra khi model có lớp khuôn.
MODEL_TEMPLATES = Path(__file__).with_name("model_templates")

PUBLISHED_MODELS: dict[str, PublishedModel] = {
    # docs/models/abook-analyzer-v3.md - Qwen3-4B-Instruct-2507 + LoRA trên đáp án của dự án, GGUF Q8_0 (lora28v3-4b).
    "abook-analyzer:v3": PublishedModel(
        "abook-analyzer:v3",
        (Download("abook-analyzer-v3.Q8_0.gguf",
                  "https://huggingface.co/NGDtuanh/abook-analyzer/resolve/9f35bf23b2326ead7fa660e34a08076dba1d9895/"
                  "abook-analyzer-v3.Q8_0.gguf",
                  "9545ce0bf921f3b771a796272b736d043dc4082cb14d1a51fcc93c55e4c53778", 4_280_403_328),),
        "9545ce0bf921f3b771a796272b736d043dc4082cb14d1a51fcc93c55e4c53778",
        4_280_403_328,
    ),
    # docs/models/abook-analyzer-v4.md - Qwen3-4B-Instruct-2507 + LoRA (lora29v8-4b), GGUF Q8_0; mặc định từ 0.4.28.
    "abook-analyzer:v4": PublishedModel(
        "abook-analyzer:v4",
        (Download("abook-analyzer-v4.Q8_0.gguf",
                  "https://huggingface.co/NGDtuanh/abook-analyzer/resolve/9f35bf23b2326ead7fa660e34a08076dba1d9895/"
                  "abook-analyzer-v4.Q8_0.gguf",
                  "1ecd40a6b6839fc986f1095001110ebbfd9043608d0e69b30be762a85673feeb", 4_280_403_328),),
        "1ecd40a6b6839fc986f1095001110ebbfd9043608d0e69b30be762a85673feeb",
        4_280_403_328,
    ),
    # docs/models/abook-analyzer-v5.md - Qwen3-4B-Instruct-2507 + LoRA (lora-b9-s1234-4b = B9), GGUF Q8_0; mặc định từ 0.4.116,
    # đi cặp với abook-speaker:v2 (v1 đăng 21-10, v2 thay từ 28-10).
    "abook-analyzer:v5": PublishedModel(
        "abook-analyzer:v5",
        (Download("abook-analyzer-v5.Q8_0.gguf",
                  "https://huggingface.co/NGDtuanh/abook-analyzer/resolve/9f35bf23b2326ead7fa660e34a08076dba1d9895/"
                  "abook-analyzer-v5.Q8_0.gguf",
                  "b366713f0e5ac9c5500f0abd7738c18867f738b6a1171ce89d7347b1e9da543b", 4_280_403_424),),
        "b366713f0e5ac9c5500f0abd7738c18867f738b6a1171ce89d7347b1e9da543b",
        4_280_403_424,
    ),
    # docs/models/abook-speaker-v2.md - Qwen3-4B-Instruct-2507 + súp trọng số 3 lần học B48-CAL (lora-b48calsoup3-s1234-4b), GGUF
    # Q8_0: lượt "người nói từng câu" (abook/speaker_pass.py) chạy sau model phân tích abook-analyzer:v5. Băm + cỡ là của file thật
    # (scripts/publish_model.py, 28-10, đăng cùng repo Hugging Face NGDtuanh/abook-analyzer).
    SPEAKER_MODEL: PublishedModel(
        SPEAKER_MODEL,
        (Download("abook-speaker-v2.Q8_0.gguf",
                  "https://huggingface.co/NGDtuanh/abook-analyzer/resolve/9f35bf23b2326ead7fa660e34a08076dba1d9895/"
                  "abook-speaker-v2.Q8_0.gguf",
                  "813031b68a16c04032cc776341b0369dbec7adef66a28c2488b37fcdd376520a", 4_280_403_424),),
        "813031b68a16c04032cc776341b0369dbec7adef66a28c2488b37fcdd376520a",
        4_280_403_424,
    ),
}

# Bộ đếm token của lượt người nói (tokenizer.json của Qwen3-4B-Instruct-2507, ghim commit + băm ở speaker_pass): cắt khối đúng như
# lúc đo. Studio đặt vào `runtime\models\speaker-tokenizer`; lượt tự tải đúng bản này khi policy cho phép (speaker_pass).
def analyzer_supports_critic(model: str) -> bool:
    """Unmarked models retain the existing optional critic behavior."""
    published = PUBLISHED_MODELS.get(model)
    return published.director_critic_supported if published is not None else True


def apply_analyzer_capabilities(analysis: dict[str, Any]) -> None:
    """Resolve effective settings before validation, locking or analyzer requests."""
    if not analyzer_supports_critic(str(analysis.get("model", ""))):
        analysis["director_critic_enabled"] = False
        analysis["director_critic_required"] = False


SPEAKER_TOKENIZER = Download(TOKENIZER_FILE, TOKENIZER_URL, TOKENIZER_SHA256, TOKENIZER_SIZE)

# (mã, nhãn cho người dùng, ước lượng cho người dùng)
STEPS: tuple[tuple[str, str, str], ...] = (
    ("check", "Kiểm tra máy", "card NVIDIA, chỗ trống trên ổ đĩa"),
    ("assets", "Từ điển phát âm và giọng nghe thử", "15\u00a0MB"),
    ("uv", "Công cụ cài đặt", "18\u00a0MB"),
    ("git", "Git nhúng", "39\u00a0MB"),
    ("python", "Python 3.11", "30\u00a0MB"),
    ("vcruntime", "Thư viện C++ của Microsoft", "2\u00a0MB - đi kèm bộ cài"),
    ("packages", "Thư viện làm sách", "~6\u00a0GB - bước lâu nhất"),
    ("ollama", "Ollama", "1,5\u00a0GB - bản riêng của Studio"),
    ("llm", "Model phân tích truyện và model xác định người nói", "~9\u00a0GB"),
    ("voice", "Model giọng đọc", "~1\u00a0GB"),
    ("asr", "Model nghe lại (Whisper)", "~3\u00a0GB"),
    ("qa", "Model chấm chất lượng", "~1\u00a0GB"),
    ("wordalign", "Model căn từng chữ khi nghe", "122\u00a0MB"),
    ("verify", "Kiểm tra lần cuối", "thử nạp mọi thứ"),
)


class SetupError(Exception):
    """Lỗi đọc được cho người dùng: vì sao dừng, làm gì tiếp."""


class RangeUnavailable(SetupError):
    """Máy chủ/proxy không trả đúng phần yêu cầu; giữ phần tải dở để thử lại."""


class Cancelled(Exception):
    pass


# Chừa chỗ cho Windows và chính app khi tải một file (như điện thoại, DownloadSpace.MARGIN).
SPACE_MARGIN = 100 * 1024 * 1024


class NoSpace(SetupError):
    """Ổ đĩa không đủ chỗ cho phần còn phải tải: báo TRƯỚC khi tải byte nào (`need` = phần còn thiếu + SPACE_MARGIN, `free` = chỗ trống), không để tải nửa chừng rồi hỏng khi ghi."""

    def __init__(self, name: str, need: int, free: int) -> None:
        super().__init__(f"Thiếu chỗ tải {name} (cần {_megabytes(need)}, còn {_megabytes(free)}) — bạn dọn ổ rồi bấm Cài tiếp.")
        self.need, self.free = need, free


def _megabytes(size: int) -> str:
    return f"{(max(size, 0) + (1 << 20) - 1) >> 20}\u00a0MB"


# Lần tải không tới được máy chủ (không phân giải tên máy, hết giờ, kết nối bị ngắt) - cùng câu với điện thoại (PinnedFiles.NETWORK_FAILURE).
NETWORK_FAILURE = "Không kết nối được tới máy chủ tải. Kiểm tra mạng rồi bấm {retry}."


# Lỗi đường truyền đáng thử lại. `ssl.SSLError` là OSError chứ không phải ConnectionError: TLS đứt giữa chừng (UNEXPECTED_EOF_WHILE_READING) trước đây
# lọt khỏi vòng thử lại và hiện thành "không ghi được vào ổ đĩa".
TRANSPORT_ERRORS = (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError, ssl.SSLError)


def _network(error: BaseException) -> bool:
    """Lỗi của đường mạng, không phải của file hay của máy (HTTPError: máy chủ có trả lời - không tính)."""
    if isinstance(error, urllib.error.HTTPError):
        return False
    return isinstance(error, TRANSPORT_ERRORS)


def technical(error: BaseException) -> str:
    """Nguyên văn lỗi, đủ ngắn cho phần "Chi tiết" thu gọn."""
    return f"{type(error).__name__}: {error}".rstrip(": ")[:300]


def download_failure(noun: str, error: BaseException, retry: str = "Thử lại") -> tuple[str, str]:
    """(câu cho người dùng - đặt cạnh nút `retry`, chi tiết kỹ thuật cho "Chi tiết" - rỗng khi câu đã đủ) của một lần tải `noun` ("giọng VieNeu")
    hỏng. Lỗi mạng -> NETWORK_FAILURE; file hỏng / ổ đầy -> nói thẳng; lỗi khác -> câu chung, nguyên văn thu vào chi tiết (soát a66: lời lỗi
    tiếng Anh thô). Cùng luật với điện thoại (PinnedFiles.failure)."""
    if isinstance(error, RangeUnavailable):
        return str(error), ""
    if isinstance(error, NoSpace):
        return f"Thiếu chỗ tải {noun} (cần {_megabytes(error.need)}, còn {_megabytes(error.free)}) — bạn dọn ổ rồi bấm {retry}.", ""
    wrapped = isinstance(error, SetupError) and error.__cause__ is not None  # download() bọc lỗi đường truyền sau 5 lần thử
    cause = error.__cause__ if wrapped else error
    if _network(cause) or (wrapped and not isinstance(cause, urllib.error.HTTPError)):
        return NETWORK_FAILURE.format(retry=retry), technical(cause)
    if isinstance(error, SetupError) and not wrapped:  # download(): sai băm, file đã xoá
        return f"{noun} tải về sai bản, đã xoá — bạn bấm {retry} để tải lại.", ""
    if isinstance(error, (zipfile.BadZipFile, KeyError)):
        return f"Không tải được {noun}: gói tải về bị hỏng - bấm {retry} để tải lại.", technical(error)
    if isinstance(error, OSError):
        return f"Không tải được {noun}: không ghi được vào ổ đĩa - kiểm tra chỗ trống rồi bấm {retry}.", technical(error)
    return f"Chưa tải được {noun} — bạn bấm {retry} hoặc xem Chi tiết để nhờ hỗ trợ.", technical(cause)


def default_root() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "ABook" / STUDIO_FOLDER


def nvidia_gpu() -> dict[str, Any] | None:
    """Card NVIDIA đầu tiên qua NVML (nvml.dll đi cùng driver) - không cần torch hay nvidia-smi trong PATH."""
    try:
        import ctypes

        nvml = ctypes.WinDLL("nvml.dll") if os.name == "nt" else ctypes.CDLL("libnvidia-ml.so.1")
        if nvml.nvmlInit_v2() != 0:
            return None
        try:
            count = ctypes.c_uint()
            if nvml.nvmlDeviceGetCount_v2(ctypes.byref(count)) != 0 or count.value == 0:
                return None
            handle = ctypes.c_void_p()
            if nvml.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(handle)) != 0:
                return None
            name = ctypes.create_string_buffer(96)
            nvml.nvmlDeviceGetName(handle, name, 96)

            class Memory(ctypes.Structure):
                _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong), ("used", ctypes.c_ulonglong)]

            memory = Memory()
            nvml.nvmlDeviceGetMemoryInfo(handle, ctypes.byref(memory))
            return {"name": name.value.decode("utf-8", "replace"), "memory": int(memory.total)}
        finally:
            nvml.nvmlShutdown()
    except (OSError, AttributeError):
        return None


# Băm của file đã kiểm, theo (đường dẫn, cỡ, giờ sửa): `matches` không băm lại file cỡ trăm MB mỗi lần thẻ mô-đun hỏi "còn phải tải bao nhiêu".
_hashed: dict[tuple[str, int, int], str] = {}
_hashed_lock = threading.Lock()

# Luồng đang tải mà mạng vừa hỏng, đang chờ để thử lại (`download`): thẻ mô-đun nói "Mạng chập chờn - đang thử lại…" thay vì đứng ở
# "Đang tải 62%" suốt ~30 giây chờ rồi mới báo lỗi (soát a64).
_retrying: set[int] = set()


def retrying(thread: threading.Thread | None) -> bool:
    """Luồng tải `thread` đang chờ thử lại sau lỗi mạng."""
    return thread is not None and thread.ident in _retrying


def _stamp(path: Path) -> tuple[str, int, int] | None:
    try:
        info = path.stat()
    except OSError:
        return None
    return str(path), info.st_size, info.st_mtime_ns


def matches(target: Path, item: Download) -> bool:
    """`target` đã là đúng file `item` (cùng cỡ, cùng SHA-256): tải bỏ qua nó. Băm mỗi file một lần cho tới khi nó đổi."""
    stamp = _stamp(target)
    if stamp is None or stamp[1] != item.size:
        return False
    with _hashed_lock:
        known = _hashed.get(stamp)
    if known is None:
        known = _digest(target)
        with _hashed_lock:
            _hashed[stamp] = known
    return known == item.sha256


def _digest(path: Path) -> str:
    """SHA-256 qua bảng dấu đã lưu ra đĩa của audio_revision: mở lại app không băm lại ~0,9 GB model ngay lượt hỏi trạng thái đầu tiên."""
    from . import audio_revision
    return audio_revision.describe(path)["sha256"]


def intact(folder: Path | None, files: Any) -> bool:
    """Mọi file của `files` (các `Download`) nằm ở `folder` ĐÚNG bản đã ghim (cùng cỡ, cùng SHA-256). Chỉ có tên file thì file cắt cụt /
    hỏng vẫn được tính là "đã tải" - mô-đun báo sẵn sàng rồi lỗi lúc nạp, và nút tải không có việc để sửa (soát a96 V2). `matches` kiểm cỡ
    trước và băm mỗi file MỘT lần cho tới khi dấu stat của nó đổi, nên hỏi trạng thái liên tục không băm lại model."""
    return folder is not None and all(matches(folder / item.name, item) for item in files)


def left(item: Download, target: Path) -> int:
    """Byte của `item` còn phải tải về `target`: 0 khi file đúng đã nằm đó, không thì phần chưa có trong `.part` (tải tiếp bằng Range) - cỡ nút "Tải" / "Cập nhật"."""
    if matches(target, item):
        return 0
    part = target.with_name(target.name + ".part")
    have = part.stat().st_size if part.is_file() else 0
    return item.size - min(have, item.size)


def remote_size(url: str) -> int:
    """Cỡ file ở `url` (HEAD): cỡ chưa ghim sẵn trong app thì hỏi máy chủ, rồi vẫn kiểm băm đã ghim."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60) as response:
            size = int(response.headers.get("Content-Length") or 0)
    except (*TRANSPORT_ERRORS, ValueError) as error:
        message = NETWORK_FAILURE.format(retry="Cài tiếp") if _network(error) else f"Không hỏi được cỡ file ({error}) - bấm Cài tiếp để thử lại."
        raise SetupError(message) from error
    if size <= 0:
        raise SetupError("Máy chủ tải không cho biết cỡ file - bấm Cài tiếp để thử lại.")
    return size


def download(item: Download, target: Path, progress: Callable[[int, int], None], cancelled: Callable[[], bool],
             *, byte_range: tuple[int, int] | None = None) -> Path:
    """Tải `.part`, nối tiếp, kiểm SHA-256 rồi đổi tên. `byte_range=(offset, cỡ ZIP)` chỉ lấy phần đã ghim, bắt buộc 206."""
    if matches(target, item):
        progress(item.size, item.size)  # đã có sẵn: tính vào "đã tải" ngay, thanh tổng không tụt rồi nhảy
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    have = part.stat().st_size if part.is_file() else 0
    if have:
        progress(min(have, item.size), item.size)  # tải tiếp sau Huỷ / mất mạng: phần .part đã có tính ngay từ đầu (trước đây thanh về 0 rồi mới nhảy)
    need = item.size - min(have, item.size) + SPACE_MARGIN
    try:
        free = shutil.disk_usage(target.parent).free
    except OSError:
        free = None  # không hỏi được ổ: cứ tải, lỗi ghi sẽ nói sau
    if free is not None and free < need:
        raise NoSpace(item.name, need, free)
    try:
        for attempt in range(5):
            if cancelled():
                raise Cancelled()  # bấm Huỷ lúc đang chờ thử lại / chưa có byte nào về
            have = part.stat().st_size if part.is_file() else 0
            if have >= item.size:
                break  # đủ cỡ (hay thừa): để băm quyết
            headers = {"Range": f"bytes={have}-"} if have else {}
            if byte_range is not None:
                start, whole = byte_range
                headers = {"Range": f"bytes={start + have}-{start + item.size - 1}"}
            request = urllib.request.Request(item.url, headers=headers)
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    if byte_range is not None and (
                        response.status != 206
                        or response.headers.get("Content-Range") != f"bytes {start + have}-{start + item.size - 1}/{whole}"
                    ):
                        raise RangeUnavailable("Máy chủ không hỗ trợ tải riêng FFmpeg (HTTP Range). Thử lại sau.")
                    if have and response.status != 206:
                        have = 0  # máy chủ không nhận Range: tải lại từ đầu
                    with part.open("ab" if have else "wb") as handle:
                        done = have
                        while chunk := response.read(1 << 16):  # khúc nhỏ: mạng nhỏ giọt thì bấm Huỷ vẫn được nghe sau chừng ấy byte, không phải 1 MiB
                            if cancelled():
                                raise Cancelled()
                            if done + len(chunk) > item.size:
                                raise OverflowError("download exceeds pinned size")
                            handle.write(chunk)
                            done += len(chunk)
                            _retrying.discard(threading.get_ident())  # byte lại về: hết "đang thử lại"
                            progress(done, item.size)
                if done < item.size:
                    # Kết nối đứt giữa chừng mà không báo lỗi: giữ .part, tải tiếp bằng Range ở lượt sau.
                    raise ConnectionError(f"mạng ngắt khi mới tải {done * 100 // item.size}%")
                break
            except TRANSPORT_ERRORS as error:
                if attempt == 4:
                    message = NETWORK_FAILURE.format(retry="Cài tiếp") if _network(error) else f"Không tải được {item.name} ({error}) - bấm Cài tiếp để thử lại."
                    raise SetupError(message) from error
                _retrying.add(threading.get_ident())
                for _ in range(12 * (attempt + 1)):  # 3 * (attempt + 1) giây, nhưng nhả ra ngay khi bấm Huỷ
                    if cancelled():
                        raise Cancelled()
                    time.sleep(0.25)
    except OverflowError as error:
        part.unlink(missing_ok=True)
        raise SetupError(f"{item.name} lớn hơn cỡ đã ghim. Bạn hãy bấm Cài tiếp để tải lại.") from error
    finally:
        _retrying.discard(threading.get_ident())
    actual = _sha256(part)
    if actual != item.sha256:
        part.unlink(missing_ok=True)
        raise SetupError(f"{item.name} tải về sai bản, đã xoá — bạn bấm Cài tiếp để tải lại.")
    os.replace(part, target)
    stamp = _stamp(target)
    if stamp is not None:
        with _hashed_lock:
            _hashed[stamp] = actual  # vừa băm xong: `matches` không phải băm lại
    return target


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def _same_bytes(first: Path, second: Path) -> bool:
    try:
        return filecmp.cmp(first, second, shallow=False)
    except OSError:
        return False


def place_assets(store: Path, target: Path) -> None:
    """Đặt mọi file của kho dữ liệu Studio (`store`) vào `target` (= `<thư mục abook>/assets`), cùng đường tương đối.
    Chép (không liên kết cứng: sửa nhầm một bản sẽ sửa luôn kho). File đã có y hệt thì để yên."""
    for path in sorted(store.rglob("*")):
        destination = target / path.relative_to(store)
        if not path.is_file() or _same_bytes(path, destination):
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)


def withdraw_assets(store: Path, target: Path) -> None:
    """Ngược lại của `place_assets`: bỏ khỏi `target` những file y hệt file trong kho (file khác - không do Studio đặt - giữ)."""
    for path in sorted(store.rglob("*")):
        destination = target / path.relative_to(store)
        if path.is_file() and _same_bytes(path, destination):
            destination.unlink(missing_ok=True)
    for name in ASSET_PATHS:
        try:
            (target / name).rmdir()
        except OSError:
            pass


def _unzip(archive: Path, folder: Path) -> None:
    temporary = folder.with_name(folder.name + ".part")
    shutil.rmtree(temporary, ignore_errors=True)
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(temporary)
    shutil.rmtree(folder, ignore_errors=True)
    os.replace(temporary, folder)


# ---- đoạn mã chạy trong venv của Studio: hằng số lấy từ runtime_contract (một nguồn sự thật) ----------------------

# Model giọng ghim đúng revision của runtime_contract (bản dev không ghim lúc cài - setup_windows.ps1 nạp VieNeu trực
# tuyến, ai cài sau khi upstream đổi thì hợp đồng hỏng). Bộ mã hoá âm MOSS tải trước, rồi nạp thử OFFLINE đúng như
# worker (_apply_model_network_policy): lần nạp không được tự kéo revision mới và đẩy refs/main khỏi bản ghim.
# Nạp thử cần GPU: VieNeu v3 Turbo gọi torch.cuda.is_bf16_supported() vô điều kiện, không nạp được trên CPU (thử 28-09).
# Lúc cài Studio chưa có cuốn nào chạy (chưa có Studio để chạy) nên không tranh GPU với sách. ABOOK_STUDIO_SKIP_GPU_LOAD=1
# chỉ để thử trình cài trên máy dev khi hàng GPU đang bận - bỏ nạp thử, giữ mọi phép kiểm file.
VOICE_SCRIPT = r"""
import os, sys
from pathlib import Path
from huggingface_hub import snapshot_download
from abook import runtime_contract as c
hub = Path(os.environ["HF_HUB_CACHE"])
for extra, revision in __MOSS_REVISIONS__.items():
    snapshot_download(repo_id=extra, revision=revision, cache_dir=str(hub))
    ref = hub / ("models--" + extra.replace("/", "--")) / "refs" / "main"
    ref.parent.mkdir(parents=True, exist_ok=True)
    ref.write_text(revision, encoding="utf-8")
repo = c.VIENEU_CACHE_REPOSITORY.removeprefix("models--").replace("--", "/", 1)
snapshot_download(repo_id=repo, revision=c.VIENEU_CACHE_REVISION, cache_dir=str(hub))
ref = hub / c.VIENEU_CACHE_REPOSITORY / "refs" / "main"
ref.parent.mkdir(parents=True, exist_ok=True)
ref.write_text(c.VIENEU_CACHE_REVISION, encoding="utf-8")
result = c.voice_model_check(Path(os.environ["ABOOK_RUNTIME"]))
assert result["ok"], result["detail"]
if os.environ.get("ABOOK_STUDIO_SKIP_GPU_LOAD") != "1":
    for name in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE"):
        os.environ[name] = "1"
    sys.modules["huggingface_hub.constants"].HF_HUB_OFFLINE = True
    from abook.character_registry import VIENEU_PRESETS
    from abook.config import build_settings
    from abook.tts import VieNeuEngine
    engine = VieNeuEngine(build_settings(), print)
    engine.load()
    missing = {preset["name"] for preset in VIENEU_PRESETS} - set(engine.voices)
    assert not missing, f"VieNeu thiếu giọng: {sorted(missing)}"
    engine.unload()
    print("VieNeu nạp được,", len(VIENEU_PRESETS), "giọng")
print("VieNeu", c.VIENEU_CACHE_REVISION[:12], "ok")
""".replace("__MOSS_REVISIONS__", repr(MOSS_REVISIONS))

# Cả hai bộ nhận dạng: asr.engine chọn được một trong hai (setup_windows.ps1 cũng cài cả hai).
ASR_SCRIPT = r"""
import os
from pathlib import Path
import abook  # cài cách nối TCP đua IPv6/IPv4 (abook.netconnect) TRƯỚC mọi lần tải
import whisper
from faster_whisper import WhisperModel
from huggingface_hub import snapshot_download
root = Path(os.environ["ABOOK_RUNTIME"]) / "models" / "whisper"
# Checkpoint đã được app tải (Range + kiểm băm, StudioSetup._fetch_whisper_checkpoint): nạp từ đường dẫn, không để whisper tự tải lại từ đầu.
checkpoint = root / os.path.basename(whisper._MODELS["turbo"])
model = whisper.load_model(str(checkpoint), device="cpu")
del model
snapshot = snapshot_download(repo_id=__FASTER_REPO__, revision=__FASTER_REVISION__, cache_dir=os.environ["HF_HUB_CACHE"])
ref = Path(os.environ["HF_HUB_CACHE"]) / ("models--" + __FASTER_REPO__.replace("/", "--")) / "refs" / "main"
ref.parent.mkdir(parents=True, exist_ok=True)
ref.write_text(__FASTER_REVISION__, encoding="utf-8")
model = WhisperModel(str(snapshot), device="cpu", compute_type="int8")
del model
print("Whisper turbo + faster-whisper turbo ok")
""".replace("__FASTER_REPO__", repr(FASTER_WHISPER_REPO)).replace("__FASTER_REVISION__", repr(FASTER_WHISPER_REVISION))

# Đường tải checkpoint "turbo" mà openai-whisper (bản ghim) dùng: đọc từ chính gói đã cài, không chép tay URL/băm.
WHISPER_PIN_SCRIPT = r"""
import json, whisper
print(json.dumps({"turbo": whisper._MODELS["turbo"]}))
"""

QA_SCRIPT = r"""
import datetime, hashlib, json, os
from pathlib import Path
from huggingface_hub import hf_hub_download, snapshot_download
from abook import runtime_contract as c
runtime = Path(os.environ["ABOOK_RUNTIME"])
hub = Path(os.environ["HF_HUB_CACHE"])
root = runtime / "models" / "utmosv2"
root.mkdir(parents=True, exist_ok=True)
marker = root / c.PERCEPTUAL_CACHE_MARKER_FILENAME
marker.unlink(missing_ok=True)
checkpoint = Path(hf_hub_download(repo_id="sarulab-speech/UTMOSv2", filename=c.UTMOS_CHECKPOINT_FILENAME,
                                  revision=c.UTMOS_CHECKPOINT_REVISION, local_dir=str(root)))
with checkpoint.open("rb") as handle:
    assert hashlib.file_digest(handle, "sha256").hexdigest() == c.UTMOS_CHECKPOINT_SHA256, "UTMOSv2 checkpoint sha256"
snapshot_download(repo_id="facebook/wav2vec2-base", revision=c.WAV2VEC2_CACHE_REVISION, cache_dir=str(hub),
                  allow_patterns=["config.json", "preprocessor_config.json", "pytorch_model.bin"])
snapshot_download(repo_id="timm/tf_efficientnetv2_s.in21k_ft_in1k", revision=c.TIMM_CACHE_REVISION, cache_dir=str(hub),
                  allow_patterns=["model.safetensors"])
for repository, revision in ((c.WAV2VEC2_CACHE_REPOSITORY, c.WAV2VEC2_CACHE_REVISION),
                             (c.TIMM_CACHE_REPOSITORY, c.TIMM_CACHE_REVISION)):
    ref = hub / repository / "refs" / "main"
    ref.parent.mkdir(parents=True, exist_ok=True)
    ref.write_text(revision, encoding="utf-8")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
from utmosv2 import create_model
model = create_model(pretrained=True, config=c.UTMOS_MODEL_CONFIG, fold=c.UTMOS_MODEL_FOLD, checkpoint_path=str(checkpoint),
                     seed=c.UTMOS_MODEL_SEED, device="cpu")
del model
payload = {
    "schema_version": c.PERCEPTUAL_CACHE_SCHEMA_VERSION,
    "completed_at": datetime.datetime.now().astimezone().isoformat(),
    "checkpoint_revision": c.UTMOS_CHECKPOINT_REVISION,
    "checkpoint_sha256": c.UTMOS_CHECKPOINT_SHA256.upper(),
    "wav2vec2_revision": c.WAV2VEC2_CACHE_REVISION,
    "timm_backbone_revision": c.TIMM_CACHE_REVISION,
    "checkpoint_path": str(checkpoint),
    "model_config": c.UTMOS_MODEL_CONFIG,
    "fold": c.UTMOS_MODEL_FOLD,
    "seed": c.UTMOS_MODEL_SEED,
    "hf_home": os.environ["HF_HOME"],
}
temporary = marker.with_name(marker.name + ".part")
temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
os.replace(temporary, marker)
result = c.perceptual_cache_check(runtime)
assert result["ok"], result["detail"]
print("UTMOSv2 ok")
"""

VERIFY_SCRIPT = r"""
import os
from pathlib import Path
import torch
assert torch.cuda.is_available(), "PyTorch không thấy card NVIDIA (CUDA)"
from abook.runtime_contract import runtime_contract_errors
errors = runtime_contract_errors(Path(os.environ["ABOOK_RUNTIME"]))
errors = [error for error in errors if not error.startswith("setup_marker:")]
assert not errors, "; ".join(errors)
if os.environ.get("ABOOK_STUDIO_SKIP_GPU_LOAD") != "1":
    print("GPU:", torch.cuda.get_device_name(0))
print("hợp đồng runtime ok")
"""

PACKAGE_CHECK_SCRIPT = r"""
import importlib.metadata as metadata, json, re, sys
from pathlib import Path
missing = []
for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    match = re.match(r"^([\w.-]+)==([^\s;]+)", line.strip())
    git = re.match(r"^([\w.-]+)\s+@\s+git\+.*@([a-f0-9]{40})$", line.strip())
    if not match and not git:
        continue
    name, expected = (match or git).groups()
    try:
        distribution = metadata.distribution(name)
        if match and distribution.version != expected:
            missing.append(name)
        if git and json.loads(distribution.read_text("direct_url.json") or "{}").get("vcs_info", {}).get("commit_id") != expected:
            missing.append(name)
        if distribution.files and not all(distribution.locate_file(f).is_file() for f in distribution.files if str(f).endswith((".py", ".pyd", ".dll"))):
            missing.append(name)
    except (metadata.PackageNotFoundError, OSError, ValueError):
        missing.append(name)
print(json.dumps(missing))
"""



def _code_stamp(package: Path) -> str:
    """Dấu của mã app (đường dẫn, cỡ, giờ sửa từng file; bỏ __pycache__) - đổi khi app lên bản mới, rẻ hơn băm nội dung."""
    digest = hashlib.sha256()
    for path in sorted(package.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            stat = path.stat()
            digest.update(f"{path.relative_to(package).as_posix()}|{stat.st_size}|{stat.st_mtime_ns};".encode("utf-8"))
    return digest.hexdigest()[:16]


class StudioSetup:
    """Cài / kiểm Studio trong `root`. `app_root` là thư mục chứa `abook` và `studio-requirements.txt` (thư
    mục `app` của bản cài). Các hàm bên ngoài (tải, chạy lệnh, dò GPU) truyền vào được để thử không cần mạng."""

    def __init__(
        self,
        root: Path,
        app_root: Path,
        *,
        fetch: Callable[..., Path] = download,
        gpu: Callable[[], dict[str, Any] | None] = nvidia_gpu,
        size_of: Callable[[str], int] = remote_size,
        analysis_model: str = "qwen3:8b",
        ollama_address: str = OLLAMA_ADDRESS,
    ) -> None:
        self.root = root
        self.app_root = app_root
        self.fetch = fetch
        self.gpu = gpu
        self.size_of = size_of
        self.analysis_model = analysis_model
        self.ollama_address = ollama_address
        self.runtime = root / "runtime"
        self.venv = self.runtime / ".venv"
        self.tools = root / "tools"
        self.assets = root / "assets"
        self.word_align = self.runtime / "models" / WORD_ALIGN_FOLDER
        self.speaker_tokenizer = self.runtime / "models" / TOKENIZER_FOLDER / TOKENIZER_FILE
        self.state_path = root / "setup.json"
        self._lock = threading.Lock()
        # Khoá cài giữa các tiến trình (install_lock.py): host chết mà tiến trình con của lượt cài còn chạy thì lần mở sau không cài chồng.
        self._install_lock = InstallLock(root)
        self._thread: threading.Thread | None = None
        self._cancel = threading.Event()
        self._process: subprocess.Popen[str] | None = None
        self._step: str | None = None
        self._progress: tuple[int, int] | None = None
        self._detail = ""
        self._optional_thread: threading.Thread | None = None  # model tuỳ chọn đang tải (`pull_optional`)
        self._optional_progress: tuple[int, int] | None = None
        self._optional_error: str | None = None
        self._probed: tuple[dict[str, Any] | None] | None = None  # card NVIDIA dò sẵn (`detected_gpu`), một lần mỗi phiên
        self.busy: Callable[[], Path | None] = lambda: None
        self._memory_error: str | None = None
        self._package_probe: tuple[float, list[str]] | None = None
        self._tags_probe: tuple[float, frozenset[str] | None] | None = None  # model Ollama đang có (None: Ollama không trả lời)

    # ---- trạng thái -------------------------------------------------------------------------------------------

    @property
    def python(self) -> Path:
        return self.venv / "Scripts" / "python.exe"

    @property
    def pythonw(self) -> Path:
        return self.venv / "Scripts" / "pythonw.exe"

    def installed(self) -> bool:
        return ((self.runtime / ".setup_complete").is_file() and self.pythonw.is_file()
                and "verify" in set(self._state().get("done") or []))

    def _state(self) -> dict[str, Any]:
        # Windows: đọc đúng lúc luồng cài đang os.replace file này thì PermissionError - thử lại, đừng coi là "chưa cài gì"
        # (trả {} ở đây thì _save ghép thay đổi lên {} và XOÁ cả danh sách bước đã xong).
        for _ in range(20):
            try:
                state = json.loads(self.state_path.read_text(encoding="utf-8"))
                return state if isinstance(state, dict) else {}
            except PermissionError:
                time.sleep(0.05)
            except (OSError, ValueError):
                return {}
        return {}

    def _save(self, **changes: Any) -> None:
        state = {**self._state(), **changes, "updated": time.time()}
        self.root.mkdir(parents=True, exist_ok=True)
        temporary = self.state_path.with_name(self.state_path.name + ".part")
        temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        for attempt in range(20):  # người đọc (status()) đang mở file đích thì Windows từ chối thay - đợi họ đọc xong
            try:
                os.replace(temporary, self.state_path)
                return
            except PermissionError:
                if attempt == 19:
                    raise
                time.sleep(0.05)

    def _pins(self) -> dict[str, str]:
        """Bản ghim của các bước tải công cụ/model. App lên bản mới đổi ghim (nâng uv, Git, Ollama, đổi model phân tích)
        thì bước ấy phải chạy lại trên Studio đã cài - không thì Studio cứ chạy bản cũ mà app không hề biết."""
        from ..runtime_contract import VIENEU_CACHE_REVISION
        return {"uv": UV.sha256, "git": MINGIT.sha256, "ollama": OLLAMA.sha256, "llm": self._llm_pin(),
                "assets": STUDIO_ASSETS.sha256, "wordalign": word_align_pin(), "packages": self._packages_pin(),
                "voice": hashlib.sha256((VOICE_SCRIPT + VIENEU_CACHE_REVISION).encode()).hexdigest(),
                "asr": hashlib.sha256(ASR_SCRIPT.encode()).hexdigest()}

    def _packages_pin(self) -> str:
        try:
            requirement = self._requirements()
            lock = self.app_root / "uv.lock"
            return hashlib.sha256(requirement.read_bytes() + (lock.read_bytes() if lock.is_file() else b"missing lock")).hexdigest()
        except SetupError:
            return "missing"

    def _probe_packages(self) -> list[str]:
        if self._package_probe is not None and time.monotonic() - self._package_probe[0] < 30:
            return self._package_probe[1]
        try:
            result = subprocess.run([str(self.python), "-c", PACKAGE_CHECK_SCRIPT, str(self._requirements())],
                                    capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
                                    env={**os.environ, **self.environment()},
                                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            missing = json.loads(result.stdout) if result.returncode == 0 else ["runtime"]
            if not isinstance(missing, list):
                missing = ["runtime"]
        except (OSError, ValueError, subprocess.SubprocessError, SetupError):
            missing = ["runtime"]
        self._package_probe = (time.monotonic(), missing)
        return missing

    def _llm_pin(self) -> str:
        """Ghim của bước "llm": model phân tích, và (nếu có cặp) model người nói + bộ đếm token của nó - đổi bản nào cũng phải tải lại."""
        speaker = self._speaker_model()
        if speaker is None:
            return self.analysis_model
        return f"{self.analysis_model}+{speaker.name}@{speaker.sha256}+{SPEAKER_TOKENIZER.sha256}"

    def damaged(self) -> list[str]:
        """Bước đã hoàn tất nhưng thiếu Ollama hoặc dependency; repair dùng lại venv và model."""
        if not self.installed():
            return []
        done = set(self._state().get("done") or [])
        damaged = ["ollama"] if "ollama" in done and not self.ollama_executable.is_file() else []
        if "packages" in done and self._probe_packages():
            damaged.append("packages")
        # Model là thứ phần mềm dọn đĩa hay người dùng hay xoá nhất: đối chiếu file/model còn thật với sổ "đã xong".
        if "llm" in done and self._llm_missing():
            damaged.append("llm")
        if "asr" in done and not self._whisper_present():
            damaged.append("asr")
        if "wordalign" in done and not self._word_align_present():
            damaged.append("wordalign")
        return damaged

    def _whisper_present(self) -> bool:
        """Checkpoint Whisper còn nguyên: đúng tên + cỡ ghi lúc cài; Studio cài từ bản cũ chưa ghi thì cần có file .pt nào đó."""
        folder = self.runtime / "models" / "whisper"
        recorded = (self._state().get("outputs") or {}).get("whisper")
        if isinstance(recorded, dict) and recorded.get("name"):
            path = folder / str(recorded["name"])
            try:
                return path.is_file() and path.stat().st_size == int(recorded.get("size") or 0)
            except (OSError, ValueError):
                return False
        return folder.is_dir() and any(path.is_file() for path in folder.glob("*.pt"))

    def _word_align_present(self) -> bool:
        try:
            return all((self.word_align / item.name).is_file() and (self.word_align / item.name).stat().st_size > 0
                       for item in WORD_ALIGN_FILES)
        except OSError:
            return False

    def _llm_missing(self) -> bool:
        """Model phân tích (và model người nói, bộ đếm token đi cặp) đã mất khỏi Studio. Hỏi Ollama của Studio qua HTTP
        (/api/tags - không gọi CLI `ollama`, khi máy chủ tắt nó tự mở app khay): Ollama không trả lời thì chưa biết, KHÔNG coi là
        mất (`start()` bật Ollama lên rồi hỏi lại)."""
        speaker = self._speaker_model()
        if speaker is not None and not self._speaker_tokenizer_present():
            return True
        models = self._ollama_models()
        if models is None:
            return False
        wanted = [self.analysis_model] + ([speaker.name] if speaker is not None else [])
        return any(not self._listed(name, models) for name in wanted)

    def _speaker_tokenizer_present(self) -> bool:
        try:
            return self.speaker_tokenizer.is_file() and self.speaker_tokenizer.stat().st_size == SPEAKER_TOKENIZER.size
        except OSError:
            return False

    @staticmethod
    def _listed(name: str, models: frozenset[str]) -> bool:
        return name in models or (":" not in name and f"{name}:latest" in models)

    def _ollama_models(self, *, fresh: bool = False) -> frozenset[str] | None:
        """Tên các model Ollama của Studio đang có, hay None khi Ollama không trả lời. Nhớ 10 giây: trang hỏi trạng thái liên tục."""
        if not fresh and self._tags_probe is not None and time.monotonic() - self._tags_probe[0] < 10:
            return self._tags_probe[1]
        try:
            with urllib.request.urlopen(f"{self.ollama_address}/api/tags", timeout=3) as response:
                entries = json.loads(response.read().decode("utf-8")).get("models") or []
            found: frozenset[str] | None = frozenset(str(value) for entry in entries if isinstance(entry, dict)
                                                     for value in (entry.get("name"), entry.get("model")) if value)
        except (urllib.error.URLError, OSError, ValueError, AttributeError):
            found = None
        self._tags_probe = (time.monotonic(), found)
        return found

    @property
    def ollama_executable(self) -> Path:
        return self.tools / "ollama" / "ollama.exe"

    def outdated(self) -> list[str]:
        """Bước đã xong nhưng bằng bản ghim khác bản app này mang, hay bước app này có mà Studio cài từ bản app cũ hơn chưa
        từng làm, hay bước mà file đã mất (`damaged`) - cả ba đều cần chạy lại bước ấy (`_run_all`)."""
        state = self._state()
        done = set(state.get("done") or [])
        pins = state.get("pins") or {}
        installed = self.installed()
        damaged = set(self.damaged())
        return [step for step, pin in self._pins().items()
                if (step in done and pins.get(step) != pin) or (step not in done and installed) or step in damaged]

    def detected_gpu(self) -> dict[str, Any] | None:
        """Card NVIDIA của máy (tên, bộ nhớ) dò NGAY khi màn Studio / Cài đặt hỏi, cùng cách bước Kiểm tra máy dò (NVML, không tải gì):
        người dùng biết máy có đủ để làm sách nói TRƯỚC khi bấm Cài (soát a64). Dò một lần mỗi phiên; bước Kiểm tra máy dò lại thật."""
        if self._probed is None:
            self._probed = (self.gpu(),)
        return self._probed[0]

    def status(self) -> dict[str, Any]:
        state = self._state()
        outdated = set(self.outdated())
        damaged = set(self.damaged())
        done = set(state.get("done") or []) - outdated
        running = self._thread is not None and self._thread.is_alive()
        progress = self._progress if running else None
        return {
            "installed": self.installed(),
            "outdated": [label for step, label, _hint in STEPS if step in outdated],
            "damaged": [label for step, label, _hint in STEPS if step in damaged],
            "damagedSteps": [step for step, _label, _hint in STEPS if step in damaged],
            "running": running,
            "step": self._step if running else None,
            "steps": [{"id": step, "label": label, "hint": hint, "done": step in done} for step, label, hint in STEPS],
            "progress": {"done": progress[0], "total": progress[1]} if progress else None,
            "detail": self._detail if running else "",
            "error": None if running else self._memory_error or state.get("error"),
            "gpu": state.get("gpu") or self.detected_gpu(),
            "root": str(self.root),
            # Lượt cài của lần mở app trước (hay app khác) còn chạy: pid, từ lúc nào, và tiến trình mồ côi hay host còn sống.
            "leftover": None if running else self._install_lock.holder(),
        }

    # ---- điều khiển -------------------------------------------------------------------------------------------

    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @staticmethod
    def _leftover_message(other: dict[str, Any]) -> str:
        when = time.strftime("%H:%M", time.localtime(other["since"])) if other.get("since") else "trước"
        if other.get("orphan"):
            return ("Lượt cài cũ còn chạy — bạn chờ hoặc bấm Dừng lượt cũ để làm tiếp từ chỗ dở.")
        return "ABook khác đang cài Studio — bạn chờ xong hoặc đóng cửa sổ đó rồi bấm Cài tiếp."

    def start(self) -> dict[str, Any]:
        with self._lock:
            self._require_idle()
            if not (self._thread is not None and self._thread.is_alive()) and (
                    not self.installed() or self.outdated() or self._models_unchecked()):
                self._memory_error = None
                other = self._install_lock.acquire("cài Studio")
                if other is not None:
                    self._record_error(self._leftover_message(other))
                    return self.status()
                try:
                    self._save(error=None)  # Check mkdir/write/replace before accepting a background job.
                except OSError as error:
                    self._install_lock.release()
                    self._record_error(self._write_failure(error))
                    return self.status()
                self._cancel.clear()
                self._thread = threading.Thread(target=self._run_all, name="studio-setup", daemon=True)
                self._thread.start()
        return self.status()

    def _models_unchecked(self) -> bool:
        """Studio đã cài, model phân tích có trong sổ nhưng Ollama chưa trả lời: bấm "Sửa Studio" phải đi xem thật."""
        return (self.installed() and "llm" in set(self._state().get("done") or [])
                and self._ollama_models(fresh=True) is None)

    def _require_idle(self) -> None:
        if self.busy() is not None:
            raise SetupError("Bạn chờ sách đang chạy, khởi động hoặc tạm dừng xong rồi cập nhật Studio.")

    def stop(self) -> None:
        """Bảo lượt cài đang chạy dừng NGAY: tiến trình con của nó (cả cây) bị giết, các bước tải thấy cờ và thoát. Không đụng
        tiến trình nào ngoài lượt này. Rẻ, không dò trạng thái (đường đóng app dùng - `status()` có thể chạy lệnh dò thư viện)."""
        self._cancel.set()
        process = self._process
        if process is not None and process.poll() is None:
            try:
                import psutil

                kill_tree(psutil.Process(process.pid))
            except Exception:  # noqa: BLE001 - dừng không được làm hỏng đường gọi
                pass
            if process.poll() is None:
                process.kill()

    def cancel(self) -> dict[str, Any]:
        self.stop()
        if not self.running():
            self._install_lock.stop_leftover()  # lượt cài mồ côi của lần mở trước: dừng đúng cây tiến trình của nó
        return self.status()

    def remove(self) -> dict[str, Any]:
        """Gỡ Studio: dừng mọi tiến trình chạy từ thư mục Studio (Ollama riêng, worker) rồi xoá cả thư mục - thư viện,
        model (kể cả model Ollama), công cụ, bản mã của sách dở. Sách đã làm, chỗ nghe, dữ liệu app nằm chỗ khác - giữ
        nguyên. Ollama cài sẵn của người dùng (nếu có) không bao giờ bị đụng."""
        self.cancel()
        self.wait(30)
        self.stop_processes()
        withdraw_assets(self.assets, self.app_root / "abook" / "assets")  # bộ cài trở lại như bản chỉ-nghe

        def writable(function: Callable[..., Any], path: str, _error: Any) -> None:
            os.chmod(path, 0o700)  # MinGit có file chỉ-đọc
            function(path)

        if self.root.exists():
            if sys.version_info >= (3, 12):
                shutil.rmtree(self.root, onexc=writable)
            else:  # Python dev 3.11 (Python nhúng của app là 3.14)
                shutil.rmtree(self.root, onerror=writable)
        return self.status()

    def stop_processes(self, folder: Path | None = None) -> list[int]:
        """Dừng các tiến trình chạy từ thư mục Studio - hay một thư mục con của nó (`folder`) - theo đường dẫn file chạy,
        không theo tên: pythonw.exe của người dùng không bị đụng. Trả mã các tiến trình đã dừng."""
        import psutil

        root = str((folder or self.root).resolve()).casefold()
        stopped: list[int] = []
        for process in psutil.process_iter(["pid", "exe"]):
            executable = str(process.info.get("exe") or "").casefold()
            if executable.startswith(root + os.sep) and process.info["pid"] != os.getpid():
                try:
                    process.kill()
                    stopped.append(int(process.info["pid"]))
                except psutil.Error:
                    continue
        psutil.wait_procs([psutil.Process(pid) for pid in stopped if psutil.pid_exists(pid)], timeout=10)
        return stopped

    def wait(self, timeout: float | None = None) -> None:
        """Chờ các luồng cài xong, TỔNG cộng không quá `timeout` giây (một hạn chung cho cả hai luồng)."""
        deadline = None if timeout is None else time.monotonic() + timeout
        for thread in (self._thread, self._optional_thread):
            if thread is not None:
                thread.join(None if deadline is None else max(0.0, deadline - time.monotonic()))

    def code_for(self, project_root: Path) -> Path:
        """Thư mục mã chạy cuốn này. Đổi một file khoá chất lượng là cuốn đang làm dở không làm tiếp được (AGENTS.md), mà
        app tự cập nhật. Lần chạy đầu ghi hash chất lượng vào dự án (`CODE_PIN_FILE`); về sau:
        - hash của app vẫn trùng: chạy MÃ CỦA APP - có mọi sửa mới ở file không khoá (từ 0.4.6 nâng phiên bản không đổi
          hash, nên một bản chép theo hash đứng yên từ bản đầu tiên có hash ấy - soát QA 29-09) - và làm mới bản chép
          `Studio\\code\\<hash>` dành cho lúc app lên bản khác hash;
        - đã khác: chạy bản chép của hash đã ghim, file khoá y hệt lúc cuốn bắt đầu."""
        pin = project_root / CODE_PIN_FILE
        code_id, current = self._pinned_code_id(project_root)
        if not code_id:
            code_id = current
            payload = {"code": code_id, "since": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
            temporary_pin = pin.with_name(pin.name + ".part")
            temporary_pin.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            os.replace(temporary_pin, pin)
        if code_id == current:
            self.ensure_assets()  # app vừa cập nhật thì thư mục mã mới chưa có dữ liệu của Studio
            self._snapshot(current)
        return self._code_folder(code_id, current)

    def peek_code(self, project_root: Path) -> tuple[str, Path]:
        """(mã bản mã, thư mục mã) mà `code_for` sẽ trả cho cuốn này - KHÔNG ghi gì: không ghim, không chép bản mã. Cuốn
        chưa chạy lần nào sẽ được ghim vào bản mã hiện tại của app, nên đó cũng là câu trả lời ở đây (nghe thử một cách đọc
        tên trước khi cuốn bắt đầu - reading_preview.py)."""
        code_id, current = self._pinned_code_id(project_root)
        code_id = code_id or current
        return code_id, self._code_folder(code_id, current)

    @staticmethod
    def _pinned_code_id(project_root: Path) -> tuple[str, str]:
        """(mã đã ghim trong dự án hoặc "", mã bản mã hiện tại của app)."""
        try:
            code_id = str(json.loads((project_root / CODE_PIN_FILE).read_text(encoding="utf-8"))["code"])
        except (OSError, ValueError, KeyError, TypeError):
            code_id = ""
        from ..quality_policy import quality_implementation_hash

        return code_id, quality_implementation_hash()[:16]

    def _code_folder(self, code_id: str, current: str) -> Path:
        if code_id == current:
            return self.app_root
        folder = self.root / "code" / code_id
        if not (folder / "abook").is_dir():
            raise SetupError(f"Mất bản mã đã làm cuốn này ({folder}) - cuốn này phải làm lại bằng bản hiện tại.")
        return folder

    def _snapshot(self, code_id: str) -> None:
        """Chép mã của app vào `Studio\\code\\<hash>`; bản chép cũ hơn mã app (cùng hash: file khoá y hệt, chỉ khác file
        thường) thì làm mới. Có cuốn đang chạy TỪ bản chép ấy (app từng lùi bản) thì Windows không cho thay thư mục - giữ
        bản cũ, không sao: nó chạy được."""
        folder = self.root / "code" / code_id
        stamp = _code_stamp(self.app_root / "abook")
        marker = "app_code.json"
        try:
            if json.loads((folder / marker).read_text(encoding="utf-8")).get("stamp") == stamp:
                return
        except (OSError, ValueError, AttributeError):
            pass
        temporary = folder.with_name(folder.name + ".part")
        stale = folder.with_name(folder.name + ".old")
        shutil.rmtree(temporary, ignore_errors=True)
        shutil.copytree(self.app_root / "abook", temporary / "abook",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        for name in ("pyproject.toml", "uv.lock"):  # nằm trong hash chất lượng
            if (self.app_root / name).is_file():
                shutil.copy2(self.app_root / name, temporary / name)
        (temporary / marker).write_text(json.dumps({"stamp": stamp}), encoding="utf-8")
        try:
            if folder.exists():
                shutil.rmtree(stale, ignore_errors=True)
                os.replace(folder, stale)
            os.replace(temporary, folder)
        except OSError:
            if not folder.exists() and stale.exists():
                os.replace(stale, folder)
        finally:
            shutil.rmtree(temporary, ignore_errors=True)
            shutil.rmtree(stale, ignore_errors=True)

    def environment(self, code: Path | None = None) -> dict[str, str]:
        """Biến môi trường cho worker và các lệnh cài: runtime của Studio, mã (của cuốn đang chạy - `code_for`; mặc định
        mã của app), Ollama + Git của Studio trong PATH (dây chuyền tìm `ollama` bằng shutil.which) - Ollama ấy nghe cổng
        riêng và giữ model trong Studio, kể cả khi dây chuyền tự khởi động lại nó."""
        models = self.runtime / "models"
        path = [str(self.tools / "ollama"), str(self.tools / "git" / "cmd")]
        return {
            "OLLAMA_HOST": f"127.0.0.1:{self.ollama_address.rsplit(':', 1)[-1]}",
            "OLLAMA_MODELS": str(models / "ollama"),
            # llama-server trong Ollama giữ bộ đệm prompt trong RAM và khôi phục KV của request trước sau mồi slot sạch
            # (`OllamaBookAnalyzer._prime_fresh_slot`) -> câu trả lời đổi theo request đứng trước. Tắt nó để cùng
            # request ra cùng câu trả lời, kể cả khi dừng rồi làm tiếp.
            "LLAMA_ARG_CACHE_RAM": "0",
            "ABOOK_RUNTIME": str(self.runtime),
            "PYTHONPATH": str(code or self.app_root),
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
            "HF_HOME": str(models / "huggingface"),
            "HF_HUB_CACHE": str(models / "huggingface" / "hub"),
            "HF_HUB_DISABLE_XET": "1",
            # Windows không bật Developer Mode không cho tạo symlink. huggingface_hub 1.29 tự dò và chuyển sang chép
            # file, nhưng dò có tranh chấp: nó ghi tạm "được" trước khi thử, luồng tải song song đọc trúng giá trị tạm
            # và tạo symlink -> WinError 1314 (thử cài thật 28-09). Luôn chép file.
            "HF_HUB_DISABLE_SYMLINKS": "1",
            "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
            "TORCH_HOME": str(models / "torch"),
            "UV_CACHE_DIR": str(self.root / "cache" / "uv"),
            "UV_PYTHON_INSTALL_DIR": str(self.root / "python"),
            # Python riêng của Studio, không bám vào Python cài sẵn trên máy (gỡ Python ấy là Studio hỏng).
            "UV_PYTHON_PREFERENCE": "only-managed",
            # Bộ nhớ đệm biên dịch JIT của CUDA (mặc định %APPDATA%\NVIDIA\ComputeCache): thử thật 28-09, một cuốn chạy
            # bằng Studio ghi 21 mục vào đó - thứ bộ gỡ không dọn được. Trỏ vào Studio (biến chuẩn của driver CUDA).
            "CUDA_CACHE_PATH": str(self.root / "cache" / "nvidia"),
            "PATH": os.pathsep.join(path + [os.environ.get("PATH", "")]),
        }

    # ---- các bước -----------------------------------------------------------------------------------------------

    @staticmethod
    def _write_failure(error: OSError) -> str:
        return f"Bạn hãy kiểm tra chỗ trống và quyền ghi thư mục Studio rồi bấm Cài tiếp. ({technical(error)})"

    def _record_error(self, message: str) -> None:
        self._memory_error = message
        try:
            self._save(error=message)
        except OSError:
            pass  # Disk failure must still be visible in status().

    def _run_all(self) -> None:
        try:
            self._memory_error = None
            self._save(error=None)
            self._look_for_missing_models()
            outdated = set(self.outdated())
            ran = False
            for step, _label, _hint in STEPS:
                fresh = step in set(self._state().get("done") or []) and step not in outdated
                if fresh and not (step == "verify" and (ran or not self.installed())):
                    continue
                if not ran:
                    (self.runtime / ".setup_complete").unlink(missing_ok=True)
                    self._save(done=sorted(set(self._state().get("done") or []) - {"verify"}))
                ran = True
                self._step, self._progress, self._detail = step, None, ""
                self._require_idle()
                getattr(self, f"_step_{step}")()
                state, pins = self._state(), self._pins()
                self._save(done=sorted(set(state.get("done") or []) | {step}),
                           pins={**(state.get("pins") or {}), **({step: pins[step]} if step in pins else {})})
            self._write_marker()
        except Cancelled:
            self._record_error("Đã dừng - bấm Cài tiếp để làm tiếp từ bước dở.")
        except SetupError as error:
            self._record_error(str(error))
        except OSError as error:
            self._record_error(self._write_failure(error))
        except Exception as error:  # noqa: BLE001 - lỗi lạ không được làm sập host
            self._record_error(f"Lỗi ở bước {self._step}: {type(error).__name__}: {error}")
        finally:
            self._step, self._progress, self._process = None, None, None
            self._tags_probe = None  # model vừa kéo/xoá: lần hỏi sau đừng dùng câu trả lời nhớ
            self._install_lock.release()

    def _look_for_missing_models(self) -> None:
        """Studio đã cài mà Ollama chưa chạy thì chưa biết model phân tích còn không (`_llm_missing`): bật Ollama riêng của
        Studio lên rồi hỏi lại, để "Sửa Studio" thật sự kiểm model chứ không chỉ tin sổ "đã xong". Ollama không lên được thì
        thôi - `damaged` đã báo thiếu Ollama nếu file mất."""
        if self.installed() and "llm" in set(self._state().get("done") or []) and self.ollama_executable.is_file():
            try:
                self.ensure_ollama()
            except (SetupError, OSError):
                pass
        self._tags_probe = None

    def _cancelled(self) -> bool:
        return self._cancel.is_set()

    def _set_progress(self, done: int, total: int) -> None:
        self._progress = (done, total)

    def _get(self, item: Download) -> Path:
        return self.fetch(item, self.root / "downloads" / item.url.rsplit("/", 1)[-1], self._set_progress, self._cancelled)

    def _install_archive(self, item: Download, folder: Path) -> None:
        archive = self._get(item)
        self._require_idle()
        self.stop_processes(folder)  # cập nhật: bản cũ đang chạy (Ollama riêng) thì không thay file được
        _unzip(archive, folder)
        archive.unlink(missing_ok=True)  # gói nén của Ollama 1,5 GB: không giữ hai bản

    def _run(self, command: list[str], what: str) -> str:
        """Chạy một lệnh không hiện cửa sổ, ghi mọi dòng vào nhật ký, giữ dòng cuối làm chi tiết cho giao diện."""
        log = self.root / "logs" / "setup.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        environment = {**os.environ, **self.environment()}
        lines: list[str] = []
        from ..bounded_logs import BoundedLog

        with BoundedLog(log) as handle:
            handle.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} {what}: {' '.join(command)}\n")
            self._process = subprocess.Popen(
                command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                env=environment, cwd=str(self.root), creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            assert self._process.stdout is not None
            self._install_lock.note_child(self._process.pid)
            for line in self._process.stdout:
                handle.write(line)
                text = line.strip()
                if text:
                    lines.append(text)
                    self._detail = text[-160:]
            code = self._process.wait()
        self._install_lock.note_child(None)
        if self._cancelled():
            raise Cancelled()
        if code != 0:
            tail = " | ".join(lines[-3:])
            raise SetupError(f"{what} không xong (mã {code}): {tail[-400:]} - chi tiết ở {log}")
        return "\n".join(lines)

    def _step_check(self) -> None:
        gpu = self.gpu()
        self._probed = (gpu,)
        if gpu is None:
            raise SetupError("Studio cần card đồ hoạ NVIDIA đã cài trình điều khiển; bạn vẫn nghe sách được.")
        self._save(gpu=gpu)
        self.root.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(self.root).free
        if free < MIN_FREE_BYTES:
            raise SetupError(f"Ổ đĩa của {self.root} còn {free / 1024**3:.0f}\u00a0GB - Studio cần khoảng 35\u00a0GB trống.")

    def ensure_assets(self) -> None:
        """Dữ liệu của Studio (ASSET_PATHS) có mặt trong mã của app: lúc cài xong, mỗi lần bắt đầu một cuốn, mỗi lần host mở -
        app cập nhật thay cả thư mục mã nên dữ liệu phải đặt lại (kho `Studio\\assets` còn nguyên). Rẻ: file đã đặt thì bỏ qua."""
        package = self.app_root / "abook"
        if not self.assets.is_dir() or not package.is_dir():
            return
        try:
            place_assets(self.assets, package / "assets")
        except OSError as error:
            raise SetupError("Chưa cài được từ điển và giọng nghe thử — bạn bấm Cài tiếp để thử lại.") from error

    def _step_assets(self) -> None:
        """Tải gói dữ liệu ghim, giải vào kho `Studio\\assets`, rồi đặt vào mã của app."""
        archive = self._get(STUDIO_ASSETS)
        _unzip(archive, self.assets)
        archive.unlink(missing_ok=True)
        missing = [name for name in ASSET_PATHS if not (self.assets / name).exists()]
        if missing:
            shutil.rmtree(self.assets, ignore_errors=True)
            raise SetupError(f"Gói dữ liệu của Studio thiếu {', '.join(missing)} - bấm Cài tiếp để tải lại.")
        self.ensure_assets()

    def _step_uv(self) -> None:
        self._install_archive(UV, self.tools / "uv")

    def _step_git(self) -> None:
        self._install_archive(MINGIT, self.tools / "git")

    def _uv(self) -> str:
        return str(self.tools / "uv" / "uv.exe")

    def _step_python(self) -> None:
        if not self.python.is_file():
            # Không --seed: pip/setuptools/wheel đi theo danh sách thư viện, đúng bản của runtime đã làm sách (torch
            # đòi setuptools<82; --seed cài bản mới nhất).
            self._run([self._uv(), "venv", "--python", PYTHON_VERSION, str(self.venv)], "Tạo Python 3.11")

    def _base_python(self) -> Path | None:
        """Thư mục Python gốc của venv (dòng `home` trong pyvenv.cfg) - thư mục ỨNG DỤNG của tiến trình Python thật (file
        python.exe trong venv chỉ là trình chuyển tiếp), nơi Windows tìm DLL trước System32."""
        try:
            for line in (self.venv / "pyvenv.cfg").read_text(encoding="utf-8").splitlines():
                key, _, value = line.partition("=")
                if key.strip().lower() == "home" and value.strip():
                    return Path(value.strip())
        except OSError:
            return None
        return None

    def _step_vcruntime(self) -> None:
        """VC++ runtime app-local: đo 28-09 trên Studio cài thật, torch/onnxruntime... nạp msvcp140.dll, msvcp140_1.dll từ
        System32 - tức cần VC++ Redistributable mà Windows sạch không có. Bộ cài mang sẵn đúng các file Microsoft cho phân
        phối lại (`app\\vcruntime`, scripts/build_windows_app.ps1); chép vào thư mục Python gốc - nơi được tìm TRƯỚC
        System32 - nên mọi thư viện dùng bản của Studio, máy có hay không có gói Redistributable cũng vậy. Không đè file
        Python đã mang sẵn (vcruntime140.dll của chính bản dựng Python). Bản dev (không có thư mục ấy): bỏ qua."""
        source = self.app_root / "vcruntime"
        base = self._base_python()
        if not source.is_dir() or base is None:
            return
        for dll in sorted(source.glob("*.dll")):
            target = base / dll.name
            if not target.exists():
                shutil.copy2(dll, target)

    def _requirements(self) -> Path:
        for candidate in (self.app_root / "studio-requirements.txt",
                          self.app_root / "shell" / "python" / "studio-requirements.txt"):
            if candidate.is_file():
                return candidate
        raise SetupError("Bản cài thiếu danh sách thư viện Studio — bạn cài lại ABook.")

    def _step_packages(self) -> None:
        from .studio_dependencies import locked_requirements
        from ..io_utils import atomic_write_text

        try:
            hashed, git = locked_requirements(self._requirements(), self.app_root / "uv.lock")
        except (OSError, ValueError) as error:
            raise SetupError(f"Bản cài thiếu ghim thư viện tin cậy. Bạn hãy cài lại app. ({error})") from error
        manifest = self.root / "requirements-verified.txt"
        atomic_write_text(manifest, hashed)
        # Bootstrap the backend for source-only openai-whisper from a hashed wheel.
        if "setuptools" in self._probe_packages():
            backend = [line for line in hashed.splitlines() if line.startswith(("--extra-index-url ", "setuptools=="))]
            if any(line.startswith("setuptools==") for line in backend):
                bootstrap = self.root / "requirements-build.txt"
                atomic_write_text(bootstrap, "\n".join(backend) + "\n")
                # The pinned setuptools may live on the extra index only: uv's default strategy stops at the first
                # index that has the name and refuses the pin (fresh install of 0.4.177 failed here).
                self._run([self._uv(), "pip", "install", "--python", str(self.python), "--no-deps", "--only-binary", ":all:",
                           "--require-hashes", *UV_INDEX_STRATEGY, "-r", str(bootstrap)], "Chuẩn bị thư viện")
        self._run([self._uv(), "pip", "install", "--python", str(self.python), "--no-deps",
                   "--require-hashes", "--no-build-isolation", *UV_INDEX_STRATEGY, "-r", str(manifest)], "Cài thư viện")
        # Git has no distribution hash: the app's lock pins its complete source commit.
        for requirement in git:
            self._run([self._uv(), "pip", "install", "--python", str(self.python), "--no-deps", "--no-build-isolation", requirement],
                      "Cài thư viện từ commit đã ghim")
        self._package_probe = None
        # Chỉ ghi nhật ký, không chặn: runtime làm ra sách cũng có xung đột khai báo vô hại (datasets khai fsspec cũ
        # hơn bản đang dùng). Cửa chặn thật là bước "Kiểm tra lần cuối" - hợp đồng runtime nạp thật từng thư viện.
        try:
            self._run([self._uv(), "pip", "check", "--python", str(self.python)], "Kiểm thư viện (chỉ ghi nhật ký)")
        except SetupError:
            pass

    def settings_overrides(self) -> dict[str, Any]:
        """Cài đặt riêng cho sách tạo trong app đóng gói: khâu phân tích nói chuyện với Ollama riêng của Studio."""
        return {"analysis": {"base_url": self.ollama_address}}

    def _step_ollama(self) -> None:
        self._install_archive(OLLAMA, self.tools / "ollama")

    def _step_llm(self) -> None:
        """Kéo model phân tích qua API của Ollama (không gọi CLI `ollama`: khi máy chủ tắt nó tự mở app khay). Model của
        dự án (PUBLISHED_MODELS) không có trong kho Ollama: tải từ Hugging Face rồi nạp vào Ollama riêng."""
        self.ensure_ollama()
        published = PUBLISHED_MODELS.get(self.analysis_model)
        if published is not None:
            self._install_published(published)
        else:
            self._pull(self.analysis_model, self._set_progress, self._set_detail)
        self._install_speaker_model()

    def _speaker_model(self) -> PublishedModel | None:
        """Model người nói đi cặp với model phân tích đang cài (speaker_pass.PAIRED_SPEAKER_MODELS); None khi không có cặp."""
        return PUBLISHED_MODELS.get(paired_speaker_model(self.analysis_model))

    def _install_speaker_model(self) -> None:
        """Lượt "người nói từng câu" cần hai thứ: model người nói trong Ollama và bộ đếm token để cắt khối. Cài cùng lúc với model
        phân tích - lượt chạy giữa chừng một cuốn không được tự tải (policy), nên máy phải có sẵn."""
        speaker = self._speaker_model()
        if speaker is None:
            return
        self._detail = "Model xác định người nói"
        self._install_published(speaker)
        self._install_speaker_tokenizer()

    def _install_speaker_tokenizer(self) -> None:
        self._detail = "Bộ đếm token của model người nói"
        self.fetch(SPEAKER_TOKENIZER, self.speaker_tokenizer, self._set_progress, self._cancelled)

    def _set_detail(self, text: str) -> None:
        self._detail = text

    def _pull(self, model: str, progress: Callable[[int, int], None], detail: Callable[[str], None]) -> None:
        """Kéo một model từ kho Ollama qua `/api/pull` (theo dõi tiến độ từng dòng). Dùng chung cho model phân tích (bước cài
        bắt buộc) và model tuỳ chọn (`pull_optional`)."""
        request = urllib.request.Request(f"{self.ollama_address}/api/pull", method="POST",
                                         data=json.dumps({"model": model, "stream": True}).encode("utf-8"),
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                for raw in response:
                    if self._cancelled():
                        raise Cancelled()
                    event = json.loads(raw.decode("utf-8"))
                    if event.get("error"):
                        raise SetupError(f"Ollama không tải được {model}: {event['error']}")
                    if event.get("total"):
                        progress(int(event.get("completed") or 0), int(event["total"]))
                    detail(str(event.get("status") or ""))
        except urllib.error.URLError as error:
            raise SetupError(f"Không nói chuyện được với Ollama ({error}) - bấm Cài tiếp để thử lại.") from error

    # ---- model tuỳ chọn: chỉ tải khi người dùng bấm (không nằm trong các bước cài bắt buộc) ------------------------------

    def optional_status(self, model: str) -> dict[str, Any]:
        """{installed, downloading, progress, error} của một model tuỳ chọn. Ollama của Studio chưa chạy thì khởi động nó
        (rẻ: không nạp model nào) để biết model đã có chưa; Studio chưa cài thì chưa có."""
        downloading = self._optional_thread is not None and self._optional_thread.is_alive()
        installed = False
        if not downloading and self.installed():
            try:
                self.ensure_ollama()
                installed = self._ollama_has(model) or self._ollama_has(f"{model}:latest")
            except (SetupError, OSError):
                pass
        progress = self._optional_progress if downloading else None
        return {"installed": installed, "downloading": downloading,
                "progress": {"done": progress[0], "total": progress[1]} if progress else None,
                "error": None if downloading else self._optional_error}

    def pull_optional(self, model: str) -> dict[str, Any]:
        """Bắt đầu tải một model tuỳ chọn ở luồng nền (như các bước cài, có tiến độ); đang tải thì không làm gì. Cài Studio
        đang chạy hay Studio chưa cài thì từ chối - bước cài bắt buộc đi trước."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                raise SetupError("Studio đang được cài - chờ cài xong rồi tải tiếp.")
            if not self.installed():
                raise SetupError("Chưa cài Studio - cài Studio trước rồi mới tải được model này.")
            if self._optional_thread is None or not self._optional_thread.is_alive():
                other = self._install_lock.acquire(f"tải {model}")
                if other is not None:
                    self._optional_progress, self._optional_error = None, self._leftover_message(other)
                    return self.optional_status(model)
                self._cancel.clear()
                self._optional_progress, self._optional_error = None, None
                self._optional_thread = threading.Thread(target=self._run_optional, args=(model,),
                                                         name="studio-optional-model", daemon=True)
                self._optional_thread.start()
        return self.optional_status(model)

    def _run_optional(self, model: str) -> None:
        try:
            self.ensure_ollama()
            self._pull(model, lambda done, total: setattr(self, "_optional_progress", (done, total)), lambda _text: None)
        except Cancelled:
            self._optional_error = "Đã dừng - bấm Tải để tải tiếp."
        except SetupError as error:
            self._optional_error = str(error)
        except Exception as error:  # noqa: BLE001 - lỗi lạ không được làm sập host
            self._optional_error = f"Lỗi khi tải {model}: {type(error).__name__}: {error}"
        finally:
            self._install_lock.release()

    def _install_published(self, model: PublishedModel) -> None:
        """Tải từng phần (kiểm băm từng phần, tải tiếp được), đẩy CẢ file vào Ollama bằng /api/blobs - ghép ngay trên
        đường truyền, không ghi file ghép 4 GB ra đĩa - rồi /api/create. Cài tiếp sau khi hỏng giữa chừng: model đã có
        thì thôi, blob đã có thì chỉ còn tạo."""
        if self._ollama_has(model.name):
            return
        digest = f"sha256:{model.sha256}"
        if not self._ollama_blob(digest):
            parts: list[Path] = []
            before = 0
            for index, part in enumerate(model.parts, start=1):
                self._detail = f"Tải phần {index}/{len(model.parts)}"
                parts.append(self.fetch(part, self.root / "downloads" / part.name,
                                        lambda done, _total, base=before: self._set_progress(base + done, model.size),
                                        self._cancelled))
                before += part.size
            self._detail = "Nạp model vào Ollama"
            sent = 0

            def body():
                nonlocal sent
                for path in parts:
                    with path.open("rb") as handle:
                        while chunk := handle.read(1 << 20):
                            if self._cancelled():
                                raise Cancelled()
                            sent += len(chunk)
                            self._set_progress(sent, model.size)
                            yield chunk

            request = urllib.request.Request(f"{self.ollama_address}/api/blobs/{digest}", data=body(), method="POST",
                                             headers={"Content-Length": str(model.size),
                                                      "Content-Type": "application/octet-stream"})
            try:
                with urllib.request.urlopen(request, timeout=600):
                    pass
            except urllib.error.HTTPError as error:
                raise SetupError(f"Ollama không nhận model {model.name} (HTTP {error.code}) - bấm Cài tiếp để tải lại.") from error
            except urllib.error.URLError as error:
                raise SetupError(f"Không nói chuyện được với Ollama ({error}) - bấm Cài tiếp để thử lại.") from error
            for path in parts:
                path.unlink(missing_ok=True)  # Ollama đã giữ bản của nó: không để hai bản 4 GB trên đĩa
        self._detail = "Tạo model trong Ollama"
        file = re.sub(r"[^A-Za-z0-9._-]+", "-", model.name) + ".gguf"
        body: dict[str, Any] = {"model": model.name, "files": {file: digest}, "stream": False}
        if model.template:
            text = (MODEL_TEMPLATES / model.template).read_bytes()
            if hashlib.sha256(text).hexdigest() != model.template_sha256:
                raise SetupError(f"Khuôn chat của {model.name} không khớp bản đã đo - cài lại ABook rồi bấm Cài tiếp.")
            body["template"] = text.decode("utf-8")
        if model.parameters:
            body["parameters"] = json.loads(model.parameters)
        request = urllib.request.Request(
            f"{self.ollama_address}/api/create", method="POST", headers={"Content-Type": "application/json"},
            data=json.dumps(body).encode("utf-8"))
        try:
            with urllib.request.urlopen(request, timeout=600) as response:
                reply = json.loads(response.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as error:
            raise SetupError(f"Ollama không tạo được model {model.name} (HTTP {error.code}).") from error
        except urllib.error.URLError as error:
            raise SetupError(f"Không nói chuyện được với Ollama ({error}) - bấm Cài tiếp để thử lại.") from error
        if reply.get("status") != "success":
            raise SetupError(f"Ollama không tạo được model {model.name}: {reply.get('error') or reply}")

    def _ollama_has(self, name: str) -> bool:
        models = self._ollama_models(fresh=True)
        return models is not None and name in models

    def _ollama_blob(self, digest: str) -> bool:
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{self.ollama_address}/api/blobs/{digest}", method="HEAD"),
                                        timeout=10):
                return True
        except (urllib.error.URLError, ValueError):
            return False

    def ensure_ollama(self) -> None:
        """Ollama riêng của Studio đang nghe cổng riêng; chưa thì khởi động nó ẩn. "Home" của nó (USERPROFILE: khoá định
        danh, thư mục mặc định) đặt trong Studio, để gỡ Studio là không sót gì ở ~/.ollama - nơi có thể là Ollama của
        chính người dùng (không bao giờ đụng)."""
        if self._ollama_alive():
            return
        executable = self.ollama_executable
        if not executable.is_file():
            raise SetupError("Studio thiếu Ollama — bạn bấm “Sửa Studio” ở Dự án.")
        home = self.root / "ollama-home"
        home.mkdir(parents=True, exist_ok=True)
        log = self.root / "logs" / "ollama.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        environment = {**os.environ, **self.environment(), "USERPROFILE": str(home), "HOME": str(home)}
        from ..bounded_logs import start_logged_process

        process = start_logged_process([str(executable), "serve"], log, env=environment, cwd=str(home))
        try:
            for _ in range(60):
                if self._ollama_alive():
                    return
                if process.poll() is not None:
                    break
                time.sleep(0.5)
        except BaseException:
            process.kill()
            process.wait(timeout=5)
            raise
        process.kill()
        process.wait(timeout=5)
        raise SetupError(f"Ollama không khởi động được - xem {log}.")

    def _ollama_alive(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.ollama_address}/api/tags", timeout=3):
                return True
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            return False

    def _step_voice(self) -> None:
        self._run([str(self.python), "-c", VOICE_SCRIPT], "Tải model giọng")

    def _whisper_pin(self) -> str:
        """URL checkpoint "turbo" của openai-whisper đã cài trong Studio (băm SHA-256 là đoạn áp chót của URL)."""
        try:
            result = subprocess.run([str(self.python), "-c", WHISPER_PIN_SCRIPT], capture_output=True, text=True, encoding="utf-8", errors="replace",
                                    timeout=120, env={**os.environ, **self.environment()},
                                    creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0)
            lines = [line for line in result.stdout.splitlines() if line.startswith("{")]
            url = str(json.loads(lines[-1])["turbo"]) if result.returncode == 0 and lines else ""
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            raise SetupError("Chưa đọc được đường tải Whisper — bạn bấm Cài tiếp để thử lại.") from error
        digest = url.rstrip("/").split("/")[-2] if url.count("/") >= 2 else ""
        if not url.startswith("https://") or not re.fullmatch(r"[0-9a-f]{64}", digest) or not url.endswith(".pt"):
            raise SetupError("Thư viện Whisper đã cài khai đường tải không như mong đợi - cài lại Studio.")
        return url

    def _fetch_whisper_checkpoint(self) -> Path:
        """Tải checkpoint Whisper bằng downloader của Studio (Range, kiểm SHA-256 của openai-whisper) vào đúng chỗ whisper tìm.
        `whisper.load_model(tên)` tự tải bằng `_download`: file dở sai băm thì mở lại bằng `wb`, không Range - mất mạng giữa chừng là
        tải lại cả 1,5 GB (soát a92 V3)."""
        url = self._whisper_pin()
        item = Download(url.rsplit("/", 1)[-1], url, url.rstrip("/").split("/")[-2], self.size_of(url))
        target = self.runtime / "models" / "whisper" / item.name
        part = target.with_name(target.name + ".part")
        # Lượt cài cũ để lại file dở dưới tên cuối (đó là cách whisper ghi): nhận nó làm phần đã tải.
        if target.is_file() and not part.exists() and 0 < target.stat().st_size < item.size:
            os.replace(target, part)
        self._detail = item.name
        return self.fetch(item, target, self._set_progress, self._cancelled)

    def _step_asr(self) -> None:
        checkpoint = self._fetch_whisper_checkpoint()
        outputs = dict(self._state().get("outputs") or {})
        outputs["whisper"] = {"name": checkpoint.name, "size": checkpoint.stat().st_size}  # để lần sau biết file còn nguyên
        self._save(outputs=outputs)
        self._run([str(self.python), "-c", ASR_SCRIPT], "Tải Whisper")

    def _step_qa(self) -> None:
        self._run([str(self.python), "-c", QA_SCRIPT], "Tải model chấm chất lượng")

    def _step_wordalign(self) -> None:
        """Tải model căn chữ (ghim từng file), đặt vào `runtime\\models\\wordalign` một lần: đủ cả ba file mới đổi tên, nên
        word_timing không bao giờ thấy một model dở."""
        staging = self.word_align.with_name(self.word_align.name + ".part")
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir(parents=True)
        total = sum(item.size for item in WORD_ALIGN_FILES)
        before = 0
        for item in WORD_ALIGN_FILES:
            self._detail = item.name
            downloaded = self.fetch(item, self.root / "downloads" / item.name,
                                    lambda done, _total, base=before: self._set_progress(base + done, total), self._cancelled)
            shutil.move(str(downloaded), staging / item.name)
            before += item.size
        shutil.rmtree(self.word_align, ignore_errors=True)
        os.replace(staging, self.word_align)

    def _step_verify(self) -> None:
        # The completion marker is published by _run_all only after verification and its checkpoint.
        self._run([str(self.python), "-c", VERIFY_SCRIPT], "Kiểm tra lần cuối")

    def install_published_model(self, name: str, report: Callable[[str], None] = print) -> None:
        """Nạp một model của dự án (PUBLISHED_MODELS) vào Ollama ở `ollama_address` - máy dev dùng đúng đường Studio dùng."""
        model = PUBLISHED_MODELS.get(name)
        if model is None:
            raise SetupError(f"{name} không phải model của dự án ({', '.join(PUBLISHED_MODELS)})")
        last = [-1]

        def progress(done: int, total: int) -> None:
            step = int(done * 20 / max(1, total))
            if step != last[0]:
                last[0] = step
                report(f"  {self._detail or name}: {done / 1e9:.2f}/{total / 1e9:.2f}\u00a0GB")

        self._set_progress = progress  # type: ignore[method-assign]
        self._install_published(model)

    def _write_marker(self) -> None:
        from ..runtime_contract import PERCEPTUAL_CACHE_MARKER_FILENAME, SETUP_SCHEMA_VERSION

        marker = self.runtime / ".setup_complete"
        payload = {
            "schema_version": SETUP_SCHEMA_VERSION,
            "completed_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "python": str(self.python),
            "internal_root": str(self.app_root),
            "perceptual_ready_marker": str(self.runtime / "models" / "utmosv2" / PERCEPTUAL_CACHE_MARKER_FILENAME),
            "installed_by": "studio_setup",
        }
        self.runtime.mkdir(parents=True, exist_ok=True)
        temporary = marker.with_name(marker.name + ".part")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary, marker)


def main(argv: list[str] | None = None) -> int:
    """Máy dev (scripts/setup_windows.ps1): `python -m abook.webui.studio_setup --install-model abook-analyzer:v5`."""
    import tempfile

    parser = argparse.ArgumentParser(description="Nạp model phân tích của dự án vào Ollama.")
    parser.add_argument("--install-model", required=True, help="tên trong PUBLISHED_MODELS, vd abook-analyzer:v4")
    parser.add_argument("--ollama", default="http://127.0.0.1:11434")
    parser.add_argument("--downloads", type=Path, default=Path(tempfile.gettempdir()) / "abook-model-install")
    args = parser.parse_args(argv)
    setup = StudioSetup(args.downloads, Path(__file__).resolve().parents[2], ollama_address=args.ollama, gpu=lambda: None)
    try:
        setup.install_published_model(args.install_model)
        if args.install_model == SPEAKER_MODEL:
            runtime = Path(os.environ.get("ABOOK_RUNTIME") or setup.app_root / "runtime")
            setup.speaker_tokenizer = runtime / "models" / TOKENIZER_FOLDER / TOKENIZER_FILE
            setup._install_speaker_tokenizer()
    except SetupError as error:
        print(error)
        return 2
    print(f"Ollama ở {args.ollama} đã có {args.install_model}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
