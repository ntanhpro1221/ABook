"""Đếm xem bộ test ngồi chờ bao lâu — và **không** bỏ chờ, vì bỏ chờ làm nó chậm đi.

`docs/OPTIMISATION_QUEUE.md` đề xuất một fixture `autouse` monkeypatch `time.sleep` thành
no-op, với lý do đường ống lùi dần bằng `time.sleep(min(8, 2**attempt))` và mỗi giây ấy là một
giây thật của người phát triển. Tôi đã làm đúng thế, rồi đo, và **đề xuất ấy sai**:

```
test_successful_confirmation_decode_clears_initial_asr_false_negative
   ngủ thật     5,09 giây
   ngủ giả     89,65 giây      <- chậm gấp 17 lần
   49.598.670 lần gọi time.sleep trong một module
```

Vì `pipeline._wait_for_resources` **chờ một điều kiện theo thời gian**: nó ngủ 2 giây rồi hỏi
lại bộ điều tiết, và bộ điều tiết chỉ nhả khi `stable_for` vượt `idle_seconds_before_ramp`
(20 giây) tính bằng `time.monotonic()`. Bỏ ngủ không rút ngắn 20 giây ấy — nó chỉ biến một
vòng **chờ** thành một vòng **quay tít**, đốt trọn một lõi CPU để tới cùng một mốc thời gian.

Bài học rộng hơn cái test này: `time.sleep` trong bộ test không phải lúc nào cũng là lãng phí.
Chỗ nào ngủ để *nhường lượt*, bỏ đi thì nhanh hơn; chỗ nào ngủ để *đợi đồng hồ*, bỏ đi thì chậm
hơn và ồn hơn. Nhìn từ ngoài hai chỗ giống hệt nhau.

Nên fixture này chỉ **đếm rồi ngủ thật**. Cái nó mua không phải tốc độ mà là **khả năng nhìn**:
ngày 2026-09-08 tôi giết hai lượt chạy vì tưởng bộ test treo — `time.sleep` không tốn CPU nên
CPU phẳng trông y hệt deadlock. Một dòng tổng kết nói bộ test đã ngồi chờ bao lâu phân biệt được
hai thứ ấy mà không phải đoán, và một con số nhảy vọt là dấu hiệu ai đó vừa thêm một vòng chờ.

Số thật, đo trên cả bộ ngày 2026-09-09:

```
2.521 test xanh trong 519 giây;  ngồi chờ 246 giây trong 102 lần time.sleep   (47%)
```

**Đừng nhầm với con số của chế độ bỏ ngủ**: ở đó nó ra 826 giây trong 11.724 lần, gấp trăm lần
số lượt gọi. Chênh lệch ấy không phải sai số đo — nó **chính là** bằng chứng cho kết luận ở
trên: khi `sleep` là no-op, vòng `_wait_for_resources` quay tít và gọi `sleep` hàng nghìn lần
để tới cùng một mốc đồng hồ mà một lần ngủ thật 2 giây đã tới.

Đặt `EBOOK_TESTS_REAL_SLEEP_OFF=1` để thật sự bỏ ngủ — chỉ dùng khi muốn đo lại kết luận trên,
đừng dùng để chạy bộ test nhanh hơn, vì nó không nhanh hơn.
"""
from __future__ import annotations

import os
import sys
import time
from collections import namedtuple
from collections.abc import Iterator

import pytest

_REAL_SLEEP = time.sleep
_TOTAL_SECONDS = 0.0
_CALLS = 0
# Giây ngủ theo test đang chạy (kể cả lời gọi từ luồng nền của test ấy): tổng chỉ báo "có vòng chờ mới", bảng này chỉ ra ở đâu.
_BY_TEST: dict[str, float] = {}
_CURRENT_TEST = ""

# Paths and explicit integration inputs belong to the test runner. Application
# switches belong to each test and must not inherit a developer's Studio setup.
_RUNNER_ENV = {
    "ABOOK_RUNTIME", "ABOOK_CORPUS", "ABOOK_PREFERENCES", "ABOOK_NET_TESTS",
    "ABOOK_REQUIRE_G2P_PARITY", "ABOOK_SEA_G2P_DICT", "ABOOK_SEA_G2P_LIB",
    "ABOOK_AUDIOCPP_VOICES", "ABOOK_VIENEU383_PRESETS", "ABOOK_VIENEU_GGUF_REFERENCE",
    "ABOOK_SUPERTONIC_MODEL", "ABOOK_WORD_ALIGN_TEST_DIR", "ABOOK_PQ_EVAL_ROOT",
    "ABOOK_MUSIC_STUDENT_DIR", "ABOOK_MUSIC_STUDENT_BACKEND",
    "HF_HOME", "HF_HUB_CACHE", "HF_DATASETS_CACHE", "HF_ASSETS_CACHE",
}
_TEST_ENV_DEFAULTS = {name: "0" for name in (
    "ABOOK_WORD_TIMING", "ABOOK_PRECAST_WATCH", "ABOOK_CAST_DISCOVERY",
    "ABOOK_MUSIC_STUDENT_DOWNLOAD", "ABOOK_FFMPEG_DOWNLOAD",
    "ABOOK_VIENEU_DOWNLOAD", "ABOOK_SUPERTONIC_DOWNLOAD",
)}


@pytest.fixture(scope="session", autouse=True)
def _private_runner_inputs_exist():
    """A stale explicit fixture is a harness failure, even in standalone pytest."""
    from scripts.private_test_inputs import preflight

    failures = [row["reason"] for row in preflight({"pytest"}) if row["status"] == "FAIL"]
    if failures:
        pytest.exit("PREFLIGHT FAIL: " + "; ".join(failures), returncode=2)


@pytest.fixture(autouse=True)
def _invalid_synthetic_executables_fail_without_a_loader_dialog(monkeypatch, tmp_path_factory):
    if os.name == "nt":
        import _winapi
        from tests.process_fakes import guarded_create_process

        monkeypatch.setattr(_winapi, "CreateProcess",
                            guarded_create_process(_winapi.CreateProcess, tmp_path_factory.getbasetemp()))


@pytest.fixture(autouse=True)
def _isolated_application_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in tuple(os.environ):
        if name.startswith(("HF_", "TRANSFORMERS_", "ABOOK_")) and name not in _RUNNER_ENV and not name.startswith("ABOOK_TEST_"):
            monkeypatch.delenv(name, raising=False)
    for name, value in _TEST_ENV_DEFAULTS.items():
        monkeypatch.setenv(name, value)


@pytest.fixture
def refused_tcp_port():
    """An OS-assigned TCP port kept bound but unlistening throughout the test."""
    import socket

    with socket.socket() as reserved:
        if os.name == "nt":
            reserved.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        reserved.bind(("127.0.0.1", 0))
        yield reserved.getsockname()[1]


def _tally(seconds: float) -> None:
    global _TOTAL_SECONDS, _CALLS
    _TOTAL_SECONDS += float(seconds)
    _CALLS += 1
    _BY_TEST[_CURRENT_TEST] = _BY_TEST.get(_CURRENT_TEST, 0.0) + float(seconds)


def _counting_sleep(seconds: float) -> None:
    _tally(seconds)
    _REAL_SLEEP(seconds)


def _skipping_sleep(seconds: float) -> None:
    _tally(seconds)


def pytest_configure(config: pytest.Config) -> None:
    # Đóng gói sách căn từng chữ (webui/word_timing.py) giải mã audio bằng ffmpeg: bài thử đóng gói không cần, bài của word_timing tự bật lại.
    os.environ.setdefault("ABOOK_WORD_TIMING", "0")
    # Người gác "Duyệt trước khi thu" (webui/precast.py) không chạy nền: bài của nó gọi từng vòng App._precast_tick.
    os.environ.setdefault("ABOOK_PRECAST_WATCH", "0")
    config.addinivalue_line(
        "markers",
        "real_sleep: test này cần time.sleep nguyên bản, đừng bọc nó",
    )
    config.addinivalue_line(
        "markers",
        "perf: đo hiệu năng bằng ngưỡng giờ thật cố định - ngoài cổng thường (bỏ qua trừ khi chạy `pytest -m perf`)",
    )
    config.addinivalue_line(
        "markers",
        "real_resources: AdaptiveResourceManager.snapshot() đo máy thật (tắt fixture _ample_machine_resources)",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Test `perf` (ngưỡng giờ thật cố định) chỉ chạy khi người chạy chọn nó bằng `-m perf`: ngoài ra là cổng thường."""
    if "perf" in (config.getoption("-m") or ""):
        return
    skip = pytest.mark.skip(reason="test đo hiệu năng: chạy bằng `pytest -m perf`")
    for item in items:
        if item.get_closest_marker("perf") is not None:
            item.add_marker(skip)


@pytest.fixture(autouse=True, scope="session")
def _app_data_in_a_temporary_folder(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """Dữ liệu của app mà test không tự chỉ chỗ - nhất là khoá mã sách (webui/library.book_id: `book_ids.key` cạnh
    preferences.json, tạo lần đầu cần tới) - nằm trong thư mục tạm của phiên test, không bao giờ ở %LOCALAPPDATA%/ABook
    thật của người chạy test. Test tự đặt biến này (monkeypatch) thì theo test."""
    previous = os.environ.get("ABOOK_PREFERENCES")
    os.environ["ABOOK_PREFERENCES"] = str(tmp_path_factory.mktemp("app-data") / "preferences.json")
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("ABOOK_PREFERENCES", None)
        else:
            os.environ["ABOOK_PREFERENCES"] = previous


@pytest.fixture(autouse=True, scope="session")
def _no_cast_discovery() -> Iterator[None]:
    """App không tìm loa / TV (webui/cast.py - M-SEARCH multicast ra mọi card mạng) trong bài thử: không gửi gì ra mạng
    của người chạy test, và một TV thật trong nhà không lọt vào danh sách máy mà bài thử đếm. Thử DLNA thì dùng loa giả
    (scripts/fake_renderer.py, tests/test_cast.py)."""
    previous = os.environ.get("ABOOK_CAST_DISCOVERY")
    os.environ["ABOOK_CAST_DISCOVERY"] = "0"
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("ABOOK_CAST_DISCOVERY", None)
        else:
            os.environ["ABOOK_CAST_DISCOVERY"] = previous


@pytest.fixture(autouse=True, scope="session")
def _no_music_model_download() -> Iterator[None]:
    """Bộ phân tích nhạc chỉ-nghe (webui/music_student.py) không tải gói model từ Hugging Face trong bài thử: bài cần model
    trỏ ABOOK_MUSIC_STUDENT_DIR vào gói có sẵn, còn lại thì bài nhập ở trạng thái "chưa phân tích" như máy chưa tải gói."""
    previous = os.environ.get("ABOOK_MUSIC_STUDENT_DOWNLOAD")
    os.environ["ABOOK_MUSIC_STUDENT_DOWNLOAD"] = "0"
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("ABOOK_MUSIC_STUDENT_DOWNLOAD", None)
        else:
            os.environ["ABOOK_MUSIC_STUDENT_DOWNLOAD"] = previous


@pytest.fixture(autouse=True, scope="session")
def _no_ffmpeg_download() -> Iterator[None]:
    """Bộ đọc nhạc (webui/ffmpeg_setup.py) không tải ffmpeg từ PyPI trong bài thử: máy thử có imageio_ffmpeg nên không cần tải;
    bài thử nào cần đường tải thì thay studio_setup.download bằng bản giả."""
    previous = os.environ.get("ABOOK_FFMPEG_DOWNLOAD")
    os.environ["ABOOK_FFMPEG_DOWNLOAD"] = "0"
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("ABOOK_FFMPEG_DOWNLOAD", None)
        else:
            os.environ["ABOOK_FFMPEG_DOWNLOAD"] = previous


@pytest.fixture(autouse=True, scope="session")
def _no_vieneu_download() -> Iterator[None]:
    """Mô-đun "Giọng VieNeu" (webui/vieneu_module.py) không tải gì trong bài thử; bài cần đường tải thì thay studio_setup.download bằng bản giả."""
    previous = os.environ.get("ABOOK_VIENEU_DOWNLOAD")
    os.environ["ABOOK_VIENEU_DOWNLOAD"] = "0"
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("ABOOK_VIENEU_DOWNLOAD", None)
        else:
            os.environ["ABOOK_VIENEU_DOWNLOAD"] = previous


@pytest.fixture(autouse=True, scope="session")
def _no_supertonic_download() -> Iterator[None]:
    """Mô-đun "Giọng Supertonic" (webui/supertonic_module.py) không tải gì trong bài thử; bài cần đường tải thì thay studio_setup.download bằng bản giả."""
    previous = os.environ.get("ABOOK_SUPERTONIC_DOWNLOAD")
    os.environ["ABOOK_SUPERTONIC_DOWNLOAD"] = "0"
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("ABOOK_SUPERTONIC_DOWNLOAD", None)
        else:
            os.environ["ABOOK_SUPERTONIC_DOWNLOAD"] = previous


@pytest.fixture(autouse=True)
def _count_sleeping(request: pytest.FixtureRequest) -> Iterator[None]:
    """Bọc `time.sleep` để đếm. Vẫn ngủ thật, trừ khi có người bật công tắc đo.

    Vá thẳng vào module `time` chứ không vá `abook.pipeline.time`, vì hai cái là **một
    đối tượng**: `import time` trong pipeline trỏ tới chính module ấy. Ghi ra đây để lần sau
    không ai tưởng mình đang vá hẹp hơn thực tế.
    """
    global _CURRENT_TEST
    if request.node.get_closest_marker("real_sleep") is not None:
        yield
        return
    _CURRENT_TEST = request.node.nodeid
    if os.environ.get("EBOOK_TESTS_REAL_SLEEP_OFF"):
        time.sleep = _skipping_sleep
    else:
        time.sleep = _counting_sleep
    try:
        yield
    finally:
        time.sleep = _REAL_SLEEP


_RAM_FLOOR = 8 * 1024**3


@pytest.fixture(autouse=True)
def _enough_ram_for_the_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cổng tài nguyên của pipeline đọc RAM thật: khi máy chạy test đang bận (huấn luyện chiếm RAM, còn dưới
    `min_free_ram_gb` 3,5) thì test_pipeline_mock chờ mãi và cả bộ đứng ở 63% (11-10, hai lần). Mọi test thấy ít nhất
    8 GB khả dụng; bài nào cần số RAM riêng thì tự `monkeypatch.setattr(psutil, "virtual_memory", ...)` - đặt sau
    fixture này nên thắng."""
    import psutil

    real = psutil.virtual_memory

    def virtual_memory():  # noqa: ANN202
        memory = real()
        if memory.available >= _RAM_FLOOR:
            return memory
        return memory._replace(available=_RAM_FLOOR, free=max(memory.free, _RAM_FLOOR))

    monkeypatch.setattr(psutil, "virtual_memory", virtual_memory)


# Một máy rảnh, đủ chỗ - hằng số. Cùng số với `snapshot()` trong tests/test_resource_manager.py và `resource_snapshot()` trong
# tests/test_pipeline_mock.py; ổ trống bằng DISK_FREE_BYTES của `_roomy_disk` bên dưới.
AMPLE_RESOURCES = dict(
    cpu_percent=20.0,
    free_ram_gb=12.0,
    disk_free_gb=512.0,
    disk_active_percent=5.0,
    gpu_temp_c=70,
    gpu_free_mb=6000,
    gpu_total_mb=8151,
    foreground_cpu_percent=5.0,
    foreground_gpu_percent=0.0,
    seconds_since_user_input=30.0,
)


@pytest.fixture(autouse=True)
def _ample_machine_resources(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Cổng tài nguyên của pipeline (`BookPipeline._resource_gate`) không được đọc máy đang chạy test. Nó lặp `sleep(2)` không hạn
    giờ tới khi `AdaptiveResourceManager.decide` cho phép, và `snapshot()` thật đọc nhiệt độ GPU + VRAM (nvidia-smi), % GPU/CPU
    của cửa sổ đang đứng trước, CPU toàn máy, ổ bận - `_enough_ram_for_the_gate` mới che RAM, `_roomy_disk` mới che chỗ trống.
    18-11 cả bộ đứng ở 56 % (test_locked_name_repair_alternates_canonical_then_source_and_promotes, qua `_verify_chapter_audio`)
    khi máy gánh Gradle + việc GPU: GPU >= 86 °C hay cửa sổ trước dùng GPU >= 25 % là cổng chờ mãi, CPU phẳng, không lỗi.
    Mọi `AdaptiveResourceManager.snapshot()` trả AMPLE_RESOURCES, không gọi nvidia-smi hay psutil. Bài kiểm cổng thì tự đặt số của
    nó lên chính đối tượng (`monkeypatch.setattr(pipeline.resources, "snapshot", ...)`) - vá trên thể hiện nên thắng vá trên lớp
    này. Bài cần phép đo thật: `@pytest.mark.real_resources`."""
    if request.node.get_closest_marker("real_resources") is not None:
        return
    from abook.resource_manager import AdaptiveResourceManager, ResourceSnapshot

    def snapshot(self, force: bool = False) -> ResourceSnapshot:  # noqa: ANN001, ARG001
        return ResourceSnapshot(**AMPLE_RESOURCES)

    monkeypatch.setattr(AdaptiveResourceManager, "snapshot", snapshot)


# Ổ đĩa mà mọi bài thử nhìn thấy: 1 TB, còn trống một nửa - hằng số, không đọc gì của máy đang chạy test.
DISK_TOTAL_BYTES = 1024 * 1024**3
DISK_FREE_BYTES = 512 * 1024**3
_ShutilUsage = namedtuple("usage", "total used free")
_PsutilUsage = namedtuple("sdiskusage", "total used free percent")


@pytest.fixture(autouse=True)
def _roomy_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    """Không bài thử nào được đổi kết quả theo chỗ trống thật của ổ đĩa: 11-11, ổ D: còn 17 GB thì 16 bài cài Studio đỏ
    (`studio_setup.MIN_FREE_BYTES` 35 GB), và cổng tài nguyên của pipeline (`resources.min_free_disk_gb` 12) cũng đọc ổ thật.
    Mọi `shutil.disk_usage` / `psutil.disk_usage` trả một ổ rộng cố định, với mọi đường dẫn. Vá thẳng hai module ấy (mã app
    gọi `shutil.disk_usage(...)` qua chính module, nên một chỗ vá phủ hết). Bài chủ đích thử ổ đầy thì tự
    `monkeypatch.setattr(shutil, "disk_usage", ...)` với số nhỏ - đặt sau fixture này nên thắng.
    tests/test_disk_independent.py chạy lại các bài cài Studio với ổ thật giả 1 GB và 100 GB."""
    import shutil

    import psutil

    used = DISK_TOTAL_BYTES - DISK_FREE_BYTES
    monkeypatch.setattr(shutil, "disk_usage", lambda _path: _ShutilUsage(DISK_TOTAL_BYTES, used, DISK_FREE_BYTES))
    monkeypatch.setattr(psutil, "disk_usage", lambda _path: _PsutilUsage(DISK_TOTAL_BYTES, used, DISK_FREE_BYTES, 50.0))


@pytest.fixture(autouse=True)
def _no_real_bluetooth(monkeypatch: pytest.MonkeyPatch) -> None:
    """Không bài thử nào được chạm Bluetooth thật của máy đang chạy test: liệt kê thiết bị đã ghép trả rỗng, tra SDP / nối RFCOMM
    thật báo lỗi. Bài nào cần thì tự đặt (`monkeypatch.setattr(bluetooth, "paired_devices", ...)`) hay đưa bộ giả qua `dll=` /
    `ws2=` / `connect=`, như tests/test_bluetooth_desktop_client.py."""
    from abook.webui import bluetooth

    real_paired, real_connect, real_find = bluetooth.paired_devices, bluetooth.connect_rfcomm, bluetooth.find_channel

    def paired_devices(*, dll: object = None, ws2: object = None) -> list:
        return real_paired(dll=dll, ws2=ws2) if dll is not None else []

    def connect_rfcomm(address: str, *, ws2: object = None, service_uuid=bluetooth.SERVICE_UUID):  # noqa: ANN202
        if ws2 is None:
            raise OSError("Bài thử không được nối Bluetooth thật")
        return real_connect(address, ws2=ws2, service_uuid=service_uuid)

    def find_channel(address: str, *, ws2: object = None, service_uuid=bluetooth.SERVICE_UUID) -> int:
        if ws2 is None:
            raise OSError("Bài thử không được tra SDP thật")
        return real_find(address, ws2=ws2, service_uuid=service_uuid)

    monkeypatch.setattr(bluetooth, "paired_devices", paired_devices)
    monkeypatch.setattr(bluetooth, "connect_rfcomm", connect_rfcomm)
    monkeypatch.setattr(bluetooth, "find_channel", find_channel)


@pytest.fixture(autouse=True)
def _whole_voice_database() -> None:
    """`TTSCoordinator` chỉ nhận một DB có ĐỦ mọi phép đọc nó gọi (danh sách rút từ mã nguồn: tests/voice_db_surface.py). Bản giả
    chỉ có `list_pronunciations` chạy được tới ngày bộ đọc tên hỏi thêm sổ nhân vật, rồi đỏ ở một chỗ không nêu tên bản giả
    (11-11: 3 bài thử, cùng lúc với "Nghe thử" trả 422 vì `ReadOnlyVoiceDB` thiếu `list_characters`). Bọc một lần, ngay khi
    `abook.tts` đã được nạp; không nạp nó thay cho bài thử không dùng tới."""
    module = sys.modules.get("abook.tts")
    if module is None or getattr(module.TTSCoordinator.__init__, "whole_database_only", False):
        return
    from tests.voice_db_surface import whole_database_only

    module.TTSCoordinator.__init__ = whole_database_only(module.TTSCoordinator.__init__)


@pytest.fixture
def names_only_models(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mô-đun giọng / nhạc coi một phần là đã tải khi file ĐÚNG bản ghim (`studio_setup.intact`: cỡ + SHA-256). Bài thử về luồng tải dùng
    file giả không có băm thật, nên chúng chỉ cần file có mặt; bài thử về file hỏng (test_module_files_intact.py) KHÔNG dùng fixture này."""
    from abook.webui import studio_setup

    monkeypatch.setattr(studio_setup, "intact", lambda folder, files: folder is not None and all((folder / item.name).is_file() for item in files))


def pytest_terminal_summary(terminalreporter, exitstatus, config) -> None:  # noqa: ANN001
    if not _CALLS:
        return
    skipped = bool(os.environ.get("EBOOK_TESTS_REAL_SLEEP_OFF"))
    terminalreporter.write_line("")
    terminalreporter.write_line(
        f"[conftest] {'BỎ QUA' if skipped else 'ngồi chờ'} {_TOTAL_SECONDS:.0f} giây "
        f"trong {_CALLS} lần time.sleep."
        + ("  (đây là phép đo, không phải cách chạy nhanh hơn)" if skipped else "")
    )
    worst = sorted(((sec, test) for test, sec in _BY_TEST.items() if sec >= 5), reverse=True)[:10]
    for seconds, test in worst:
        terminalreporter.write_line(f"[conftest]   {seconds:7.0f} giây  {test or '(ngoài test)'}")
