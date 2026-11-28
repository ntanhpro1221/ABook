"""Server HTTP cục bộ cho giao diện: JSON API + audio (có Range để tua) + frontend đã build.

Chỉ nghe trên 127.0.0.1. Mọi `/api` và `/media` cần mã phiên (header `X-Ebook-Token` hoặc `?t=`), và `Host`
phải là chính server - không thì một trang web bất kỳ trong trình duyệt của người dùng gọi được
`127.0.0.1:<cổng>` (hoặc qua DNS rebinding) để đọc sách hay bấm "Bắt đầu" thay họ.
"""
from __future__ import annotations

import base64
import binascii
import collections
import contextlib
import functools
import hashlib
import http.client
import json
import logging
import math
import mimetypes
import os
import re
import secrets
import select
import shutil
import socket
import ssl
import sqlite3
import tempfile
import threading
import time
import uuid
import urllib.error
import urllib.request
from contextlib import closing
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
from pathlib import Path, PureWindowsPath
from typing import Any, Callable, Iterable, Iterator, Protocol
from urllib.parse import parse_qs, quote, unquote, urlsplit

from .. import aliases, avatars as portraits, bracket_rule, cast_operations, continuation, importers, listener_overrides, power_source
from ..io_utils import FileLockUnavailable, atomic_write_bytes, atomic_write_json, file_lock, project_write_lock
from ..readaloud import azure as readaloud_azure
from ..readaloud import keys as readaloud_keys
from ..readaloud import service as readaloud
from ..readaloud.model import VoiceError
from ..voice_catalog import engine_voice
from . import (actions, book_edits, book_wishes, bookfile, cover_search, covers, diagnostics, edits_inbox, export_jobs, export_leftovers, ffmpeg_setup, humanize, listen_view,
               listen_export, music_bounds, music_catalog, music_export, music_cache, music_library, music_local, music_module, music_moods, music_nnlite, music_nnscene, music_plan, music_playlist, music_select, music_student, music_valence, notices, package_share, packages, project_views,
               projectfile, reading_preview, remote_config, shared_readings, store, supertonic_module, textbook, trash_pending, vieneu_module, voice_module, voice_pick, voice_speed, volumes, word_timing, workshop, zerotts_module)
from .fingerprints import Fingerprints
from .library import (NUMBER_RANGES, READING_SURFACES, SLEEP_RANGES, on_grid, BookTemplateError, Library, Preferences, apply_book_template_op, book_id, clean_last_sleep, clean_sleep_schedule)
from .listening import HEAVY_KEYS, RECORD_ID, Listening, RecordGone, StalePlayback
from .opened_events import OpenedEvents
from . import audio_revision, bluetooth, cancelled, import_jobs, name_rules, peer_studio, precast, remote_books, spelling, teller_mode, tls, workshop_merge
from .. import names as renames
from .remote_studio import LENGTH_REQUIRED, REMOTE_HEADER, StudioGate, lacks_length
from .reviews import Reviews, review_view
from .casting_review import casting_chapter, casting_stamp, casting_view
from .package_scope import package_chapter, package_contents
from .name_readings import name_readings_view, never_text, package_reading_reach, reading_reach
from .voice_picker import (
    cancel_engine_module,
    engine_installed,
    engine_module_status,
    engine_use,
    preview_file,
    start_engine_module,
    voice_choices,
    waiting_voice,
)
from . import narrator_cards, remote_sources
from .work_items import card_examples, for_page, open_count, work_view
from .cast import CastError, CastPlayers
from .cast import search as cast_search
from .gcast import discover as gcast_discover
from .peer_players import PeerPlayers
from .sync import (LOCAL_PLAYER, SYNC_PORT, Devices, ExclusiveHTTPServer, Remote, SyncApp, SyncServer, away_addresses,
                   local_addresses, remote_command)

log = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent / "static"
MISSING_UI_PAGE = (
    "<!doctype html><html lang='vi'><meta charset='utf-8'><title>ABook</title>"
    "<body style='font-family:system-ui,sans-serif;background:#0e1115;color:#e8eaed;padding:48px;line-height:1.6'>"
    "<h1 style='font-size:22px'>Chưa dựng giao diện của ABook</h1>"
    "<p>Chạy <code>npm run build</code> trong thư mục <code>_internal\\ui</code> rồi mở lại ABook.</p>"
    "<p>Trong lúc chờ, giao diện cũ vẫn mở được: <code>app.py --classic</code>.</p></body></html>"
)
CHUNK = 256 * 1024
MUSIC_UNAVAILABLE_SECONDS = 24 * 3600  # bài tải hỏng (nguồn gỡ, 404...) nghỉ 24 giờ rồi thử lại
MUSIC_OFFLINE_SECONDS = 300            # tải hỏng vì mạng: nguồn (host) ấy nghỉ 5 phút; từ 2 nguồn hỏng mà chưa nguồn nào tải được thì cả máy offline
MUSIC_OFFLINE_HOSTS = 2                # bấy nhiêu nguồn cùng hỏng vì mạng (và không nguồn nào vừa tải được) = máy mất mạng
MY_MUSIC_IMPORT_LIMIT = 500             # số file tối đa trong một lượt nhập "Nhạc của tôi"
MUSIC_WARM_QUEUE = 4                   # hàng tải sẵn bài kế (`music_warm`): đầy thì bài chờ lâu nhất bị bỏ - người nghe đã đi xa hơn
MUSIC_WARM_ROUNDS = 3                  # tải sẵn rồi chọn lại bài thay cho bài hỏng: tối đa 3 vòng
MUSIC_RESUME_TRIES = 8                 # một lượt tải: nguồn đứt sau khi đã gửi thêm byte thì tải tiếp (Range) ngay, tối đa bấy nhiêu lần liền
# Bài nhạc nền lớn hơn thế (bản dài 30-50 phút, có bài 110 MB) máy này coi như không dùng được: rãnh nhạc chọn bài khác, không
# tải (soát UX a23: tải trước cả cuốn mất 190 MB). Cỡ lấy từ danh mục (`bytes`), không có thì Content-Length / số byte đếm được.
MUSIC_TRACK_MAX_MB = 40
MUSIC_TRACK_MAX_BYTES = MUSIC_TRACK_MAX_MB * 1024 * 1024
MUSIC_OFFLINE_MESSAGE = "Không tải được nhạc vì mất mạng - giữ nguyên nhạc hiện tại, bạn thử lại sau nhé"
TOO_BIG_TRACK = f"Bài nhạc này quá lớn (trên {MUSIC_TRACK_MAX_MB}\u00a0MB) nên máy này không dùng - máy chọn bài khác"
MAX_BODY = 1024 * 1024
REFRESH_PATIENCE_SECONDS = 8  # "Hỏi lại thư viện": máy thức trả lời trong ngần này; máy đang ngủ thì chờ tiếp ở nền
# "Tìm trong sách" (get_search_texts): một lần hỏi tối đa ngần này chương (= bookSearch.ts BULK); chữ quá ngần này ký tự thì trả trước phần đã đọc.
SEARCH_TEXT_CHAPTERS = 64
SEARCH_TEXT_CHARS = 2_000_000
TYPES = {
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".webmanifest": "application/manifest+json",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
}


class Dialogs(Protocol):
    def pick_folder(self, title: str, start: str) -> str | None: ...
    def pick_files(self, title: str, start: str, kind: str = "chapters") -> list[str]: ...
    def pick_book_file(self, title: str, start: str) -> str | None: ...


# Câu chữ cho người đọc của các mã từ chối. listener_overrides.py giữ mã (file khoá chất lượng), câu chữ ở đây để sửa
# chữ không đổi hash chất lượng.
PRONUNCIATION_PROBLEMS = {
    listener_overrides.MULTI_WORD: "Chỉ sửa được cách đọc của MỘT từ - cách đọc lưu theo từng từ.",
    listener_overrides.NOT_VIETNAMESE: "Cách đọc phải là các âm tiết tiếng Việt nối bằng gạch nối, ví dụ Hên-khơ.",
}
LINE_PROBLEMS = {
    listener_overrides.UNKNOWN_LINE: "Không còn câu này trong sách.",
    listener_overrides.SOURCE_CHANGED: "Chữ của câu này đã đổi - tải lại chương.",
    listener_overrides.BAD_KIND: "Loại đoạn phải là lời kể, lời thoại hay nội tâm.",
    listener_overrides.BAD_EMOTION: "Cảm xúc này không có trong bộ giọng.",
    listener_overrides.NOT_SPEECH: "Lời kể không có người nói - đổi thành lời thoại trước.",
    listener_overrides.NO_VOICE: "Người này chưa có giọng trong sách (chưa nói câu nào) - chưa gán được.",
    listener_overrides.BAD_TEXT: "Chữ đem đọc phải có chữ cái, không ký tự lạ, và không dài quá bốn lần câu gốc.",
}

VOICE_PROBLEMS = {
    listener_overrides.UNKNOWN_CHARACTER: "Không có nhân vật này trong sách.",
    listener_overrides.NOT_A_CHARACTER: "Giọng người kể chọn khi tạo sách, không đổi ở đây.",
    listener_overrides.NARRATOR_VOICE_ONLY: "Người kể chỉ đổi được giọng, không có giới để đổi.",
    listener_overrides.NO_VOICE: "Nhân vật này chưa có giọng (chưa qua bước phân vai) - chưa đổi được.",
    listener_overrides.UNKNOWN_PRESET: "Giọng này không dùng được ở đây (không có, hay đang là giọng người kể).",
    listener_overrides.BAD_GENDER: "Giới phải là nam hoặc nữ.",
    listener_overrides.VOICE_TAKEN: "Giọng này đang là giọng của một nhân vật - người kể cần giọng riêng.",
    store.NARRATOR_WISHED: "Bạn đã chọn giọng này cho người kể (chờ áp dụng) - nhân vật cần giọng khác.",
}
# "Hoàn tác" tới sau khi dây chuyền đã đưa quyết định vào sách (ranh giới chương rơi đúng mấy giây ấy).
WITHDRAW_APPLIED = {
    "speakers": "Đã áp vào sách — bạn đổi người nói ở tab Kịch bản.",
    "pronunciations": "Máy vừa đưa cách đọc này vào sách nên không hoàn tác được nữa.",
    "voices": "Đã áp vào sách — bạn đổi giọng ở tab Nhân vật.",
    "lines": "Đã áp vào sách, không hoàn tác được — bạn sửa cách đọc câu ở tab Kịch bản.",
}

SPEAKER_PROBLEMS = {
    listener_overrides.UNKNOWN_LINE: "Không còn câu này trong sách.",
    listener_overrides.SOURCE_CHANGED: "Chữ của câu này đã đổi từ lúc máy chấm - tải lại danh sách việc.",
    listener_overrides.NOT_SPEECH: "Câu này là lời kể, không có người nói để đổi.",
    listener_overrides.NO_VOICE: "Người này chưa có giọng trong sách (chưa nói câu nào) - chưa gán được.",
}

NOT_CAST_YET = ("Sách chưa phân vai xong — bạn chờ xong để gán người nói.")

UNNAMED_PROBLEM = ("Chưa có vai vô danh — bạn chọn nhân vật hoặc “Người khác…” để tạo giọng riêng.")


CLOSE_SECONDS = 3.0  # `App.close` chờ các lượt xuất dọn file tạm tới chừng này (cả lượt đóng phải xong trong 5 giây của vỏ Tauri)
QUEUE_FILE = "production-queue.json"  # hàng đợi sản xuất (mã sách theo thứ tự), cạnh file tuỳ chọn
# Người gác mốc "Duyệt trước khi thu" (App._precast_tick): từ mốc phân tích xong tới lúc thu xong chương đầu là vài phút.
PRECAST_POLL_SECONDS = 10.0
# Cuốn bật "Chờ tôi duyệt": supervisor giữ trong nhịp kiểm nguồn điện (5 giây) - chờ ngần này trước khi báo dù chưa thấy giữ.
PRECAST_HOLD_GRACE_SECONDS = 30.0


def _desktop_toast(title: str, message: str) -> None:
    """Thông báo Windows (notifier.py, như lúc dây chuyền tự dừng) trên luồng riêng: hiện toast mất tới vài giây."""
    from ..notifier import WindowsNotifier

    threading.Thread(target=lambda: WindowsNotifier().notify(title, message), name="precast-toast", daemon=True).start()


class ApiError(Exception):
    """`extra`: trường gửi kèm lời báo lỗi để giao diện làm được gì đó với nó (`suggestion` của một cách đọc bị từ chối)."""

    def __init__(self, status: int, message: str, **extra: Any) -> None:
        super().__init__(message)
        self.status = status
        self.message = message
        self.extra = extra


def _job_problem(error: Exception) -> str:
    """Lời của một lượt thêm sách bị lỗi, như giao diện vẫn hiện (ApiError mang sẵn câu cho người dùng)."""
    return error.message if isinstance(error, ApiError) else (str(error) or type(error).__name__)


def _quietly(work: Callable[[], Any]) -> None:
    """Lượt chạy lại ở nền ("Thử lại"): lỗi đã ghi vào sổ lượt (import_jobs), không còn ai chờ để nhận nó."""
    with contextlib.suppress(Exception):
        work()


def _typed(rule: Callable[[Any], str], raw: Any) -> str:
    """Chữ người nghe gõ qua phép kiểm của `name_rules` (NFC, bỏ ký tự vô hình, giới hạn dài báo rõ); không đạt thì 400 kèm lời tiếng Việt."""
    try:
        return rule(raw)
    except name_rules.NameProblem as problem:
        raise ApiError(HTTPStatus.BAD_REQUEST, str(problem)) from problem


def _typed_surface(raw: Any) -> str:
    """Chữ cần đổi cách đọc đã làm sạch; "" khi người gõ chưa gõ gì (nơi gọi tự nói "thiếu")."""
    return _typed(name_rules.surface, raw) if isinstance(raw, str) and raw.strip() else ""


def _needs_download(preset: str) -> bool:
    """Giọng của máy đọc khác mà máy này chưa tải (mô-đun tải thêm): chưa chọn, chưa nghe thử được."""
    other_engine = engine_voice(preset) if preset else None
    return other_engine is not None and not engine_installed(str(other_engine["engine"]))


def _held_record(body: dict[str, Any]) -> str | None:
    """Hồ sơ nghe mà trình phát đang phát (nó ghi vào đúng hồ sơ ấy, xem `Listening._held`); không có thì None."""
    record = body.get("record")
    return record if isinstance(record, str) and RECORD_ID.fullmatch(record) else None


def index_part(chain: list[Path], project: Path) -> int:
    """Số phần của `project` trong chuỗi (phần đầu = 1)."""
    return chain.index(project) + 1


def _cast_discovery() -> bool:
    return os.environ.get("ABOOK_CAST_DISCOVERY") != "0"


class MusicOffline(music_catalog.CatalogError):
    """Dựng lại rãnh nhạc sẽ mất nhạc chỉ vì nguồn nhạc đang hỏng mạng: không ghi, giữ plan cũ (503 như danh mục không đọc được)."""


class TrackMismatch(OSError):
    """Bài nhạc tải về (nguồn gốc hay bản sao dự phòng) không khớp danh mục (sha1 / số byte) - không phải lỗi mạng."""


class DownloadCut(ConnectionError):
    """Tải bài nhạc đứt giữa chừng (nguồn đóng kết nối trước khi đủ Content-Length, khúc chunked cụt) - lỗi mạng. Phần đã tải nằm lại
    trong `.part` (tên cố định theo bài) để lần sau tải tiếp bằng Range, không bao giờ thành file bộ đệm khi chưa khớp danh mục."""


class TrackTooBig(OSError):
    """Bài nhạc lớn hơn MUSIC_TRACK_MAX_MB (Content-Length hay số byte đã đếm) - dừng tải, không phải lỗi mạng."""

    def __init__(self, size: int) -> None:
        super().__init__(f"bài nhạc {size} byte, quá {MUSIC_TRACK_MAX_MB}\u00a0MB")
        self.size = size


class LiveTrack:
    """Bài nhạc đang tải vào bộ đệm (`App.music_track_file`), cho các yêu cầu GET /api/music/track đọc theo (`chunks`): byte tới đâu
    gửi tới đó, cả bài chỉ tải một lần. `size` = `bytes` danh mục ghi: người đọc báo trước Content-Length và giữ byte cuối tới khi bài
    đã khớp danh mục, nên bài sai sha1 không bao giờ tới tay trình phát trọn vẹn. Mỗi lượt thử (một nguồn, hay tải tiếp sau khi đứt) là
    một `attempt` mới ghi vào `.part` của bài từ byte `start`: tải tiếp (start > 0) giữ nguyên phần đầu của file, nên người đọc đã gửi
    tới không quá `start` cứ đọc tiếp. Mọi lần mở `.part` để đọc, đổi tên nó thành file bộ đệm và xoá nó đều nằm dưới `cond`: trên
    Windows file đang mở thì không đổi tên / xoá được."""

    IDLE_SECONDS = 90.0  # urlopen chờ mỗi khúc 60 s; quá lâu không thêm byte nào (kể cả lúc đổi sang bản sao) thì người đọc bỏ

    def __init__(self, size: int | None) -> None:
        self.cond = threading.Condition()
        self.size = size
        self.path: Path | None = None
        self.copied = 0
        self.start = 0
        self.attempt = 0
        self.state = "pending"  # pending (chưa nối / giữa hai nguồn) | running | ok | failed
        self.error: ApiError | None = None

    def begin(self, part: Path, start: int = 0) -> None:
        with self.cond:
            self.path, self.copied, self.start, self.state = part, start, start, "running"
            self.attempt += 1
            self.cond.notify_all()

    def grew(self, copied: int) -> None:
        with self.cond:
            self.copied = copied
            self.cond.notify_all()

    def discard(self, part: Path, keep: bool = False) -> None:
        """Lượt thử này hỏng / huỷ (hay `.part` đã thành file bộ đệm): người đọc chờ lượt sau. `keep`: phần đã tải còn tải tiếp được
        (đứt mạng giữa chừng) - để lại file dở; không thì xoá."""
        with self.cond:
            if not keep:
                with contextlib.suppress(OSError):
                    part.unlink(missing_ok=True)
            if self.state == "running" and self.path == part:
                self.state = "pending"
                self.cond.notify_all()

    def finish(self, target: Path, part: Path | None = None) -> None:
        """Bài đã khớp danh mục: `part` (nếu có) thành `target`, người đọc gửi nốt từ `target`. Đã xong / đã hỏng thì thôi."""
        with self.cond:
            if part is not None:
                os.replace(part, target)
            if self.state in ("ok", "failed"):
                return
            self.path, self.copied, self.state = target, target.stat().st_size, "ok"
            self.cond.notify_all()

    def fail(self, error: ApiError) -> None:
        with self.cond:
            if self.state in ("ok", "failed"):
                return
            self.state, self.error = "failed", error
            self.cond.notify_all()

    def chunks(self, idle: float | None = None) -> Iterator[bytes]:
        """Các khúc của bài từ byte 0, khúc nào đã ghi thì trả khúc ấy; hết khi bài đã tải xong và khớp danh mục. Tải hỏng, đổi sang
        bản sao sau khi đã trả byte của nguồn trước, hay quá `idle` giây không thêm byte nào: ném ApiError - người gửi cắt kết nối, trình
        phát không nhận bài cụt như bài trọn. Lượt tải tiếp bắt đầu ở byte không quá chỗ đã gửi thì người đọc cứ đọc tiếp."""
        idle = self.IDLE_SECONDS if idle is None else idle
        sent, attempt = 0, 0
        while True:
            with self.cond:
                while True:
                    if self.state == "failed":
                        raise self.error or ApiError(HTTPStatus.BAD_GATEWAY, "Không tải được bài nhạc từ nguồn - kiểm tra mạng")
                    if self.attempt != attempt and sent > self.start:
                        raise ApiError(HTTPStatus.BAD_GATEWAY, "Nguồn nhạc hỏng giữa bài - bài tải lại từ bản sao")
                    if self.state in ("running", "ok"):
                        attempt = self.attempt
                        limit = self.copied if self.state == "ok" or self.size is None else min(self.copied, self.size - 1)
                        if sent < limit:
                            break
                        if self.state == "ok":
                            return
                    if not self.cond.wait(idle):
                        raise ApiError(HTTPStatus.GATEWAY_TIMEOUT, "Nguồn nhạc quá lâu không gửi thêm gì - kiểm tra mạng")
                assert self.path is not None
                with self.path.open("rb") as handle:
                    handle.seek(sent)
                    chunk = handle.read(min(CHUNK, limit - sent))
            if not chunk:  # không xảy ra: `copied` chỉ tăng sau khi khúc đã ghi xuống file (buffering=0)
                raise ApiError(HTTPStatus.BAD_GATEWAY, "Bài nhạc đang tải bị cụt")
            sent += len(chunk)
            yield chunk



HELD_TEXT = ("Sổ làm việc đang bị chương trình khác khoá — bạn chờ một lát rồi bấm Thử lại")


def broken_reason(error: Exception) -> str:
    """Vì sao một dự án không mở được, bằng lời người dùng hiểu: sổ làm việc (SQLite) của sách đang bị giữ, hỏng hay do bản app khác ghi - không
    để lộ tên cột / lỗi kỹ thuật. Lỗi khác giữ nguyên câu của nó."""
    if isinstance(error, sqlite3.OperationalError) and "locked" in str(error).lower():
        return HELD_TEXT
    if isinstance(error, sqlite3.DatabaseError):
        return "Sổ làm việc bị hỏng hoặc không hợp bản ABook này nên chưa mở được"
    return str(error)


def _held_elsewhere(project: Path) -> bool:
    """File sổ làm việc đang bị chương trình khác khoá kiểu Windows (mở không chia sẻ - diệt virus, sao lưu): chính việc mở để đọc bị từ chối."""
    try:
        with (project / store.DB_NAME).open("rb"):
            return False
    except PermissionError:
        return True
    except OSError:
        return False


def project_problem(project: Path, error: Exception) -> dict[str, Any]:
    """Dòng "không đọc được" của một dự án trong danh sách Studio. `brokenKind`: "busy" (chương trình khác đang giữ - tự hết, KHÔNG phải hỏng:
    đừng dụ người dùng xoá - soát a28 lỗi 5), "damaged" (hỏng thật; `backup`: có bản sao cũ cạnh đó, khôi phục được - lỗi 13), "unfinished"
    (tạo dở - lỗi 15), "other"."""
    if isinstance(error, store.ProjectUnfinished):
        return {"broken": str(error), "brokenKind": "unfinished"}
    if _held_elsewhere(project) or (isinstance(error, sqlite3.OperationalError) and "locked" in str(error).lower()):
        return {"broken": HELD_TEXT, "brokenKind": "busy"}
    if isinstance(error, sqlite3.DatabaseError):
        backup = bool(store.db_backups(project))
        text = "Sổ làm việc bị hỏng hoặc không hợp bản ABook này nên chưa mở được"
        return {"broken": text + (" - có bản sao cũ hơn nằm cạnh nó, khôi phục được" if backup else ""), "brokenKind": "damaged", "backup": backup}
    return {"broken": broken_reason(error), "brokenKind": "other"}


class App:
    def __init__(
        self,
        *,
        preferences: Preferences,
        runner: actions.Runner,
        token: str | None,
        dialogs: Dialogs | None = None,
        read_only: bool = False,
        static_dir: Path = STATIC_DIR,
        version: str = "",
        listening: Listening | None = None,
    ) -> None:
        self.preferences = preferences
        self.listening = listening or Listening(preferences.path.with_name("listening.json"))
        self.fingerprints = Fingerprints(self.listening.path.with_name("fingerprints.json"))
        self.devices = Devices(preferences.path.with_name("devices.json"))
        self.shared_readings = shared_readings.SharedReadings(preferences.path.with_name(shared_readings.FILE_NAME))
        self.remote = Remote()
        # Trình phát trong giao diện CHÍNH máy này: giao diện báo lên (`report_player`), máy đã ghép xem và điều khiển nó
        # qua cổng đồng bộ (sync.py, /sync/v1/player) - mạng trạm bước 4.
        self.player = Remote()
        self.sync_server: SyncServer | None = None
        # Cổng đồng bộ qua Bluetooth (webui/bluetooth.py): bật/tắt cùng cổng Wi-Fi, mang đúng giao thức ấy.
        self.bluetooth: bluetooth.BluetoothServer | None = None
        self.sync_host = "0.0.0.0"
        self.sync_port = SYNC_PORT
        self.sync_error = ""
        self.library = Library(preferences)
        # Lượt thêm sách là việc của máy chủ, không của màn "Thêm sách" (import_jobs.py); lượt dở của lần chạy trước hiện lại kèm Thử lại.
        self.import_jobs = import_jobs.ImportJobs(preferences.path.with_name(import_jobs.FILE_NAME))
        if self.import_jobs.interrupted and not self.library.root_missing():
            import_jobs.sweep_parts(self.library.root, self.import_jobs.interrupted)
        # Chỗ chờ "Hoàn tác" trước Thùng rác (trash_pending.py): xoá sách / dự án đổi tên vào `<thư viện>/.trash-pending`, hết hạn mới vào Thùng rác.
        self.trash = trash_pending.TrashPending()
        self._trash_sweeper = trash_pending.SweepTimer(self.sweep_trash)
        self.jobs = actions.Jobs(runner)
        self.runner = runner
        self.token = token
        self.dialogs = dialogs
        self.read_only = read_only
        self.static_dir = static_dir
        self.version = version
        self.reviews = Reviews()  # phán quyết "Cần nghe lại" nằm trong thư mục từng dự án (reviews.REVIEWS_NAME)
        # Nhạc nền (webui/music_*.py): địa chỉ danh mục lấy từ cấu hình từ xa có chữ ký (remote_config.py), không ghi cứng.
        self.remote_config = remote_config.RemoteConfig(preferences.path.with_name("remote"))
        self.music_dir = preferences.path.with_name("music")
        # "Nhạc của tôi" (music_local.py): nhạc người dùng tự nhập, của riêng máy này; file bài sách mang theo nằm trong files/.
        # ABOOK_PRIVATE_MUSIC_DIR (music_local.library_root) trỏ kho này tới một kho riêng dựng sẵn - chỉ cho sách làm cho riêng mình, mặc định tắt.
        self.my_music = music_local.LocalMusic(music_local.library_root(self.music_dir / "mine"), self.music_dir / "files")
        # Bộ đệm bài nhạc (music_dir/files) có trần: bài sách mang theo ghi vào sổ riêng, không bao giờ bị dọn (music_cache.py).
        self.music_cache = music_cache.MusicCache(self.music_dir / "files", self.music_dir / "files_owned.json")
        # Mô-đun "Phân tích nhạc" (music_module.py): ffmpeg + thư viện + model, người dùng bấm mới tải (không bao giờ tự tải). Thư viện đã tải
        # lần trước vào sys.path TRƯỚC khi cắm bộ phân tích; không thì bài nhập ở "chưa phân tích" và nhập vẫn chạy (thẻ đọc bằng tinytag).
        ffmpeg_setup.configure(self.music_dir.parent / ffmpeg_setup.FOLDER)
        music_module.configure(self.music_dir, after_install=self._music_module_installed)
        music_student.configure(self.music_dir / music_student.PACKAGE_FOLDER)
        music_student.register()
        # "Đo cảm xúc nhạc chính xác hơn" (music_valence.py): tuỳ chọn, mặc định tắt; bật rồi thì mở app là làm tiếp các bài chưa đo (không hại nếu đã xong).
        music_valence.configure(self.my_music, lambda: bool(self.preferences.get().get("preciseMusicMood")),
                                lambda value: self.preferences.update({"preciseMusicMood": value}))
        music_valence.kick()
        self._music_catalog: music_catalog.MusicCatalog | None = None
        # Kho nhạc (màn "Nhạc", music_library.py): sổ bài người dùng lưu (bài ghim: bộ dọn bộ đệm không xoá) + hàng tải của chúng.
        self.music_saved = music_library.SavedTracks(self.music_dir / "saved.json")
        self.music_downloads = music_library.Downloads(self.music_track_file, export_jobs.Cancelled)
        self._music_index: tuple[str, dict[str, dict[str, Any]], dict[str, str]] | None = None  # (revision, bài, link -> tên file đệm)
        self._music_lock = threading.Lock()
        # Mốc của mỗi yêu cầu Hoàn tác được (`request_stamp`): tăng ngặt, kể cả khi đồng hồ Windows nhảy 15,6 ms một lần.
        self._stamp_lock = threading.Lock()
        self._last_stamp = 0.0
        # Thao tác bìa của từng cuốn xếp theo lúc BẮT ĐẦU (`cover_ticket`): ảnh mạng tải chậm về sau một ảnh khác đã đặt xong thì bị bỏ.
        self._cover_lock = threading.Lock()
        self._cover_turns: dict[str, int] = {}
        # Plan nhạc theo cảnh của sách chỉ có chữ (music_nnscene.py), đệm theo cuốn: {mã sách: (khoá, SceneBook)}.
        self._scene_books: dict[str, tuple[tuple[str, str, str], music_nnscene.SceneBook]] = {}
        self._scene_builder = music_nnscene.Builder()
        # "Tính lại cảm xúc nhạc" (music_moods.py): việc nền theo từng cuốn {đường dẫn: {running, error}}.
        self._moods_jobs: dict[str, dict[str, Any]] = {}
        self._moods_lock = threading.Lock()
        # mỗi bài đang tải một khoá + số người đang dùng nó: luồng tải sẵn và trình phát không ghi đè nhau; người cuối bỏ khoá (`_music_fetch`)
        self._music_fetching: dict[str, tuple[threading.Lock, int]] = {}
        # bài đang tải, cho trình phát đọc theo trong lúc tải (`music_track_stream`); người tải gỡ khi xong / hỏng
        self._music_live: dict[str, LiveTrack] = {}
        # Hàng tải sẵn bài kế của trình phát máy tính (`music_warm`): MỘT luồng nền, FIFO, bỏ trùng.
        self._music_warm_lock = threading.Lock()
        self._music_warm_queue: collections.deque[str] = collections.deque()
        self._music_warm_thread: threading.Thread | None = None
        self._music_warm_active: str | None = None
        # Bài nào dùng được là chuyện của TỪNG MÁY (bộ đệm + mạng của máy này): sổ bài tải hỏng và cửa sổ "đang offline".
        self._music_clock: Callable[[], float] = time.time
        self._music_unavailable = self._read_unavailable()
        self._music_too_big = self._read_unavailable("too_big.json")  # {link: số byte}: bài quá MUSIC_TRACK_MAX_MB, không tải
        self._music_checked: dict[str, tuple[int, int]] = {}  # link -> (cỡ, giờ sửa) của file bộ đệm đã kiểm khớp danh mục (`_music_cache_matches`)
        self._music_check_after = 0.0  # danh mục chưa đọc được: tới giờ này mới kiểm bộ đệm tiếp
        self._music_sized: set[str] = set()  # bài đã tra cỡ trong danh mục (`music_track_available`) và không quá trần: khỏi tra lại
        self._music_uncredited: set[str] = set()  # bài danh mục phải ghi công mà thiếu tác giả (`music_catalog.lacks_credit`): không chọn, không ghim
        # Nguồn nhạc (host) nào vừa hỏng / vừa tải được: {host: (hỏng?, giờ)}. Một nguồn chết không chặn nguồn khác.
        self._music_hosts: dict[str, tuple[bool, float]] = {}
        self.library_move_recovery: dict[str, Any] | None = None
        if not read_only:
            try:
                self._recover_library_move()
            except OSError as error:
                self.library_move_recovery = {
                    "message": "Chuyển thư viện chưa xong; hồ sơ vẫn còn — bạn xử lý ở Cài đặt → Thư viện.",
                    "currentRoot": str(self.library.root),
                }
                notices.NOTICES.add(self.library_move_recovery["message"])
                log.warning("Library move needs recovery: %s", error)
        # Thư mục đã xuất trong phiên này - chỉ những thư mục này được mở bằng "Mở thư mục" sau khi xuất.
        self.exports: set[str] = set()
        # Xuất .abook / .abookproj có nhạc nền chưa tải thì tải ngầm vài phút: tiến độ + Huỷ theo từng cuốn (`music_exporting`).
        self._music_exports: dict[str, dict[str, Any]] = {}
        self._music_exports_lock = threading.Lock()
        # Lượt tải sẵn nhạc dừng vì mất mạng (giữ plan cũ): lời báo cho tab Nhạc, {khoá "warm": (lời, giờ)}; hết hạn cùng cửa sổ offline.
        self._music_warm_notice: dict[str, tuple[str, float]] = {}
        # "Xuất file sách" chạy nền, mỗi cuốn nhớ lần xuất gần nhất (export_jobs.py) - tải lại trang vẫn thấy tiến độ / kết quả.
        self.bookfile_jobs = export_jobs.BookFileJobs()
        # "Xuất M4B" cũng chạy nền, bản ghi riêng: đang đóng gói file sách vẫn xuất M4B được và ngược lại.
        self.m4b_jobs = export_jobs.BookFileJobs()
        # "Xuất MP3" của Studio (thư mục MP3, hay cả bộ) cũng chạy nền, bản ghi riêng: tiến độ + Huỷ sống sau khi đóng hộp Xuất.
        self.mp3_jobs = export_jobs.BookFileJobs()
        # "Xuất sách nói" của sách Nghe ngay (listen_export.py): bản ghi riêng có tiến độ + huỷ; chương đã ghép dở nằm trong `export_work` để làm tiếp.
        self.listen_exports = export_jobs.BookFileJobs()
        self.opened_events = OpenedEvents()
        # "Xuất cả dự án (.abookproj)" cũng chạy nền, có tiến độ (pha + đã/tổng) và Huỷ; đóng app thì huỷ gọn (`close`).
        self.projectfile_jobs = export_jobs.BookFileJobs()
        # Đóng app lúc đang gói dự án quá vài giây (hay máy tắt đột ngột) để lại file `.part` / thư mục tạm: nhớ nơi đã xuất, lần mở sau dọn.
        self.export_folders = export_leftovers.ExportFolders(preferences.path.with_name("export-folders.json"))
        self.export_work_dir = preferences.path.with_name(listen_export.WORK_FOLDER)
        if not read_only:
            # Sau `export_work_dir` + `listen_exports`: luồng dọn Thùng rác chờ còn dọn cả chương đã ghép (`_sweep_listen_work`),
            # thả sớm hơn thì nó văng AttributeError trong host.log (0.4.174, 24-11).
            if not self.library_move_recovery:
                self._sweep_trash_at_start()
            self._sweep_export_leftovers_at_start()
        # Hàng đợi sản xuất: hai cuốn chạy cùng lúc tranh nhau GPU (phân tích cần ~6,2 GB trên card 8 GB), nên cuốn
        # thứ hai xếp hàng và tự bắt đầu khi cuốn đang chạy xong. Hàng đợi ghi ra file mỗi lần đổi (QUEUE_FILE): đóng app rồi
        # mở lại thì hàng còn nguyên và tự chạy tiếp khi cuốn đang chạy (worker sống ngoài app) xong.
        self.queue: list[str] = []
        self._queue_lock = threading.RLock()  # summary() lấy lại khoá này từ trong start/stop
        self._deleting: set[str] = set()  # sách đang được xoá (delete): Bắt đầu / hàng đợi không giữ lượt khởi động của chúng; ghi dưới _queue_lock
        self._queue_thread: threading.Thread | None = None
        self._queue_path = preferences.path.with_name(QUEUE_FILE)
        if not read_only:
            self._restore_queue()
        # Cổng của chính máy chủ giao diện này (Server đặt) - Studio từ xa chuyển tiếp API về đây. 0: chưa chạy.
        self.local_port = 0
        # Máy tính khác đã ghép (remote_books.py): thư viện của chúng hiện thành sách "Trên máy khác".
        self.computers = remote_books.Computers(preferences.path.with_name("computers.json"))
        remote_books.configure(self.computers)
        # Dấu băm audio nhớ qua lần khởi động lại: thư viện lớn không bị băm lại cả GB mỗi lần mở app (audio_revision.py).
        audio_revision.configure(preferences.path.with_name("audio_digests.json"))
        self.peer_players = PeerPlayers(self.computers)
        # Loa / TV trong mạng nhà (DLNA - webui/cast.py, Google Cast - webui/gcast.py): hiện trong danh sách máy như điện
        # thoại, máy này phục vụ audio. ABOOK_CAST_DISCOVERY=0 tắt việc tìm cả hai (bài thử - tests/conftest.py - không gửi
        # multicast ra mạng người chạy).
        self.cast = CastPlayers(self._cast_book, self._cast_audio, self._cast_save, cover=self._cast_cover, record=self._cast_record,
                                find=lambda: cast_search() if _cast_discovery() else [],
                                find_google=lambda: gcast_discover() if _cast_discovery() else [])
        self._remote_refreshed = 0.0
        self._remote_lock = threading.Lock()
        self._state_synced: dict[tuple[str, str], float] = {}
        # "Tải về máy" cho sách "Trên máy khác"; phần sửa các cuốn của máy tính khác tự gửi về máy ấy sau `edits_send_delay` giây
        # kể từ lần sửa cuối (như điện thoại - EditsSync.kt), và mỗi lần làm mới thư viện. None: chỉ gửi khi bấm (bài thử).
        self.remote_downloads = remote_books.Downloads()
        self.edits_send_delay: float | None = 4.0
        self._edits_timers: dict[str, threading.Timer] = {}
        # App Windows đóng gói (webui/host.py): vỏ Tauri báo có bản mới (`update`), nhận lệnh cài qua `shell`; Studio
        # (thư viện + model làm sách) tải thêm khi cần (`studio`, webui/studio_setup.py). Bản dev: cả ba là None.
        self.update: dict[str, Any] | None = None
        self.shell: Callable[[dict[str, Any]], None] | None = None
        self.studio: Any = None
        # "Nghe ngay" (abook/readaloud): giọng máy đọc chương chỉ-có-chữ; clip đã đọc nằm trong bộ đệm dưới thư mục dữ liệu của app.
        # Giọng trực tuyến dùng khoá của người dùng (readaloud/byok.py): khoá nằm trong file riêng cạnh file tuỳ chọn, giao diện chỉ thấy bản che.
        # Giọng VieNeu (vieneu_module.py): mô-đun tải khi người dùng bấm; tải rồi thì giọng của nó vào danh sách, tải xong tự đo vài giây.
        def model_mark(voice: str, tier: str) -> str:
            return (zerotts_module.model_mark() if voice.startswith("zerotts:") else "") or supertonic_module.model_mark(voice, tier) or vieneu_module.model_mark(voice)

        self.readaloud = readaloud.ReadAloud(preferences.path.with_name("readaloud-cache"),
                                             keys=readaloud_keys.KeyStore(preferences.path.with_name(readaloud_keys.FILE_NAME)),
                                             vieneu_locate=vieneu_module.installed, supertonic_locate=supertonic_module.installed, vieneu_engines=vieneu_module.make_engine,
                                             rtf=lambda voice: supertonic_module.rtf(voice) or vieneu_module.rtf(voice),
                                             # "Tốc độ giọng trên máy" (voice_speed.py): bậc "Nhanh hơn" của Supertonic khi nghe trực tiếp
                                             speed=voice_speed.live_tag, supertonic_fast_locate=supertonic_module.installed_fast,
                                             # dấu model trong khoá bộ đệm: cập nhật model / đổi lịch đọc thì đoạn đã đọc sẵn được đọc lại
                                             model_mark=model_mark,
                                             # nạp sẵn model lúc mở trang sách ([ReadAloud.preload]): không khi chạy pin yếu hay thiếu RAM
                                             spare=power_source.spare_for_preload,
                                             # giọng mặc định trên máy theo số đo của máy này (voice_pick.py)
                                             machine_pick=voice_pick.chosen, zerotts_locate=zerotts_module.installed)
        self.readaloud.rulings = self._shared_rulings  # phán quyết chữ trùng Việt / Anh đi theo cuốn làm từ Studio
        voice_speed.configure(preferences.path.with_name(voice_speed.FILE))
        vieneu_module.configure(preferences.path.with_name(vieneu_module.FOLDER), benchmark=lambda tier: self.readaloud.benchmark("vieneu", tier),
                                after_install=lambda: self.readaloud.forget("vieneu"))
        # Giọng Supertonic (supertonic_module.py): cùng khung với VieNeu, mười giọng nam nữ, gỡ được.
        supertonic_module.configure(preferences.path.with_name(supertonic_module.FOLDER), benchmark=lambda tier: self.readaloud.benchmark("supertonic", tier),
                                    after_install=lambda: self.readaloud.forget("supertonic"))
        # Giọng ZeroTTS (zerotts_module.py): máy đọc khác cho Studio, người nghe chọn tay ở "Đổi giọng"; tải khi bấm.
        zerotts_module.configure(preferences.path.with_name(zerotts_module.FOLDER))
        # "Giọng theo máy" (voice_pick.py): đo mọi máy đọc đã tải trên cùng bộ câu, chọn mặc định theo số đo; tự đo lại khi một mô-đun giọng vừa tải xong.
        voice_pick.configure(preferences.path.with_name(voice_pick.FILE), self.readaloud, marks=lambda voice: model_mark(voice, ""), studio=lambda: self.studio)
        voice_module.on_measured(voice_pick.module_measured)
        # Saved audio needs no speech providers. Enumerate voices on the first
        # request for them instead of spawning PowerShell during every launch.
        # Mốc từng chữ khi nghe (word_timing.py): app đóng gói không có numpy nên giao việc căn cho Python của Studio.
        word_timing.configure(lambda: self.studio)
        self.word_jobs = word_timing.Job()
        # "Nghe thử" một cách đọc tên trước khi lưu (reading_preview.py): một tiến trình giọng dùng chung, tắt trước khi cuốn nào chạy.
        self.previews = reading_preview.ReadingPreviews(
            preferences.path.with_name("reading-previews"), studio=lambda: self.studio, fake=self._fake_engine,
            busy=self.busy_book)
        # "Duyệt trước khi thu" (precast.py): người gác mốc phân tích xong sống khi có cuốn đang chạy; báo ra màn hình Windows
        # (giọng giả / bài thử: không báo gì).
        self._precast_lock = threading.RLock()
        self._precast_thread: threading.Thread | None = None
        self._precast_seen: dict[str, float] = {}  # lúc người gác thấy mốc lần đầu, theo cuốn (chờ supervisor giữ)
        self._battery_told: set[str] = set()  # cuốn đã báo "tạm dừng vì pin" trong lần dừng hiện tại (cắm sạc / làm tiếp thì xoá)
        self.notify_desktop: Callable[[str, str], None] = (
            (lambda _title, _message: None) if self._fake_engine() or read_only else _desktop_toast)

    def _fake_engine(self) -> bool:
        """Dựng giao diện / bài thử: runner giả thì "nghe thử" cũng dùng giọng giả (không đòi Studio hay card đồ hoạ)."""
        return isinstance(self.runner, actions.FakeRunner) or os.environ.get("ABOOK_FAKE_RUNNER") == "1"

    def _recover_library_move(self) -> None:
        """Lần chuyển thư viện dở (tắt ngang giữa chừng): làm nốt từ ý định đã ghi."""
        with file_lock(self._library_move_path()):
            self._finish_library_move()

    def _library_move_path(self) -> Path:
        return self.preferences.path.with_name("library-move.json")

    def _finish_library_move(self) -> None:
        """Idempotent replay: keep the durable intent until root, links and positions all commit."""
        path = self._library_move_path()
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            return
        except OSError as error:
            notices.unreadable("Nhật ký chuyển thư viện")
            raise notices.Unreadable("Chưa đọc được lần chuyển thư viện. Bạn hãy thử lại.") from error
        try:
            intent = json.loads(raw.decode("utf-8"))
            valid = (isinstance(intent, dict) and isinstance(intent.get("oldRoot"), str)
                     and isinstance(intent.get("newRoot"), str) and isinstance(intent.get("renamed"), dict)
                     and all(isinstance(k, str) and isinstance(v, str) for k, v in intent["renamed"].items())
                     and re.fullmatch(r"\.pre-move(?:-[0-9a-f]{32})?\.bak", intent.get("backupSuffix", ".pre-move.bak")))
        except (ValueError, TypeError):
            valid = False
        if not valid:
            notices.keep_broken(path, "Nhật ký chuyển thư viện", then="app giữ nguyên lần chuyển để bạn có thể khôi phục", copy_only=True)
            raise notices.Unreadable("Chưa hiểu được nhật ký chuyển thư viện. Bạn hãy giữ bản cũ để khôi phục hồ sơ.")
        current = str(self.library.root)
        if current not in (intent["oldRoot"], intent["newRoot"]):
            raise OSError("Chuyển thư viện chưa xong — bạn mở lại thư viện trước khi chọn nơi khác.")
        self.preferences.update({"libraryRoot": intent["newRoot"]})
        self._rename_book_ids(intent["renamed"], intent.get("backupSuffix", ".pre-move.bak"))
        os.remove(str(path.resolve()))

    def change_library_preferences(self, changes: dict[str, Any]) -> dict[str, Any]:
        path = self._library_move_path()
        with file_lock(path):
            if getattr(self, "library_move_recovery", None):
                raise notices.Unreadable("Chuyển thư viện chưa xong — bạn xử lý ở Cài đặt → Thư viện trước khi đổi nơi.")
            self._finish_library_move()
            old_root = self.library.root
            new_root = Path(changes["libraryRoot"]).expanduser()
            renamed = self._moved_library_ids(old_root, new_root)
            intent = {"oldRoot": str(old_root), "newRoot": str(new_root), "renamed": renamed,
                      "backupSuffix": ".pre-move-" + uuid.uuid4().hex + ".bak"}
            # Intent and mapping are durable BEFORE publishing the new root in preferences.
            atomic_write_json(path, intent)
            self.preferences.update(changes)
            self._finish_library_move()
            return self.preferences.get()

    def resolve_library_move(self, action: str, old_root: str, new_root: str) -> dict[str, Any]:
        """An explicit choice replaces an unreadable intent only after preserving its bytes.

        The replacement is itself replayable if any root/profile write fails. An ignore
        choice leaves profiles alone; finish/rollback rekey only books at the chosen root.
        """
        if action not in ("finish", "rollback", "ignore"):
            raise ValueError("Cách phục hồi thư viện không hợp lệ")
        old, new = Path(old_root).expanduser(), Path(new_root).expanduser()
        target = new if action == "finish" else old if action == "rollback" else self.library.root
        if not old_root.strip() or not new_root.strip() or not target.is_dir():
            raise ValueError("Bạn hãy chọn thư mục thư viện còn tồn tại trước khi phục hồi.")
        path = self._library_move_path()
        with file_lock(path):
            if not path.is_file():
                raise ValueError("Không còn lần chuyển thư viện cần phục hồi")
            kept = notices.keep_broken(path, "Nhật ký chuyển thư viện", then="bạn đã chọn cách phục hồi", copy_only=True)
            if kept is None:
                raise notices.Unreadable("Chưa giữ được nhật ký gốc. Bạn hãy thử lại.")
            renamed: dict[str, str] = {}
            if action != "ignore":
                from . import packages
                source = old if action == "finish" else new
                known = self._listened_ids()
                base = target.resolve()
                projects = [p for p in target.iterdir() if p.is_dir() and store.is_project(p)]
                for book in [*projects, *packages.folders(target)]:
                    relative = book.resolve().relative_to(base)
                    before, after = book_id(source / relative), book_id(book)
                    if before != after and before in known:
                        renamed[before] = after
            # Do not destroy the unknown original; the kept copy remains even after success.
            atomic_write_json(path, {"oldRoot": str(self.library.root), "newRoot": str(target), "renamed": renamed,
                                     "backupSuffix": ".pre-move-" + uuid.uuid4().hex + ".bak"})
            self._finish_library_move()
            self.library_move_recovery = None
            return self.preferences.get()

    def _listened_ids(self) -> set[str]:
        """Mã sách có dữ liệu nghe (hồ sơ nghe, chỗ nghe dở)."""
        positions = self.preferences.get().get("positions")
        return {*self.listening.books(), *(positions if isinstance(positions, dict) else {})}

    def _rename_book_ids(self, renamed: dict[str, str], backup_suffix: str, *, fresh_backup: bool = False) -> None:
        """Đổi khoá dữ liệu nghe {mã cũ: mã mới}, sao lưu từng file trước (`<file><backup_suffix>`; `fresh_backup`: thay bản sao cũ)."""
        if not renamed:
            return
        self.listening.compact()  # chỗ nghe còn trong nhật ký vào bản sao lưu
        for file in (self.listening.path, self.preferences.path):
            backup = file.with_name(file.name + backup_suffix)
            try:
                if file.is_file() and (fresh_backup or not backup.exists()):
                    # Do not publish a partially copied backup, even if space runs out.
                    atomic_write_bytes(backup, file.read_bytes())
            except OSError as error:
                raise OSError("Chưa giữ được bản hồ sơ trước khi chuyển thư viện. Bạn hãy thử lại.") from error
        self.listening.rename_books(renamed)
        self.preferences.rename_positions(renamed)

    def adopt_moved_library(self, old_root: Path) -> dict[str, str]:
        """Người dùng trỏ thư viện sang thư mục khác - thường là CHÍNH thư viện cũ đã chuyển chỗ / đổi tên (soát a28 lỗi 2). Mã sách là HMAC
        của đường dẫn nên mọi cuốn mang mã mới, chỗ nghe / lịch sử mồ côi. Cuốn ở cùng đường tương đối dưới thư viện cũ có dữ
        liệu nghe theo mã cũ: đổi khoá sang mã mới. Chỉ khi chỗ cũ ĐÃ TRỐNG (thư viện thật sự dời đi): cuốn cũ
        còn nằm nguyên chỗ cũ nghĩa là thư viện kia vẫn đó (đổi sang thư viện khác, hay bản sao) - tên thư mục trùng không chứng minh cùng
        nội dung, hồ sơ nghe ở lại mã cũ (soát a97 C1). Trả {mã cũ: mã mới}."""
        renamed = self._moved_library_ids(old_root, self.library.root)
        self._rename_book_ids(renamed, ".pre-move.bak", fresh_backup=True)
        return renamed

    def _moved_library_ids(self, old_root: Path, new_root: Path) -> dict[str, str]:
        if os.path.normcase(os.path.normpath(str(old_root))) == os.path.normcase(os.path.normpath(str(new_root))):
            return {}
        known = self._listened_ids()
        base = new_root.resolve()
        renamed: dict[str, str] = {}
        from . import packages
        projects = [p for p in new_root.iterdir() if p.is_dir() and store.is_project(p)] if new_root.is_dir() else []
        for path in [*projects, *packages.folders(new_root)]:
            try:
                relative = path.resolve().relative_to(base)
            except ValueError:
                continue  # cuốn mở ở nơi khác (gần đây): đường dẫn không đổi
            old, new = book_id(old_root / relative), book_id(path)
            if old != new and old in known and not (old_root / relative).exists():
                renamed[old] = new
        return renamed

    def restore_project_backup(self, value: str) -> dict[str, Any]:
        """Sổ làm việc hỏng thật: chỉ lấy bản sao có schema hiện hành (`store.db_backups`) làm sổ, sau khi
        GIỮ bản hỏng (`<tên>.hong-<giờ>`, cùng -wal / -shm của nó). Việc làm sau mốc bản sao mất - giao diện nói trước khi bấm."""
        self._mutating()
        path = self._book(value)
        if self.runner.running(path):
            raise ApiError(HTTPStatus.CONFLICT, "Sách này đang chạy - dừng trước khi khôi phục")
        backups = store.db_backups(path)
        if not backups:
            raise ApiError(HTTPStatus.NOT_FOUND, "Sách này không có bản sao cũ để khôi phục")
        stamp = time.strftime("%Y%m%d-%H%M%S")
        database = path / store.DB_NAME
        for suffix in ("", "-wal", "-shm"):
            current = database.with_name(store.DB_NAME + suffix)
            if current.exists():
                os.replace(current, current.with_name(f"{current.name}.hong-{stamp}"))
        shutil.copyfile(backups[0], database)  # mốc sửa mới: bộ đệm tóm tắt (theo mốc sửa sổ) không trả bản cũ
        from ..database import ProjectDB

        try:
            ProjectDB(database)  # validates the same-version snapshot; never upgrades it
        except Exception as error:  # bản sao cũng hỏng: nói thật, bản hỏng vẫn còn
            raise ApiError(HTTPStatus.CONFLICT, f"Bản sao cũng không mở được - bản hỏng vẫn được giữ ({store.DB_NAME}.hong-{stamp})") from error
        return {"ok": True, "kept": f"{store.DB_NAME}.hong-{stamp}"}

    def require_library_root(self) -> None:
        """Thư mục thư viện người dùng chọn không còn (ổ rời rút ra, bị đổi tên / xoá khi app đang chạy - soát a28 lỗi 6): nói ra, và KHÔNG
        để việc nhập / xuất tự tạo lại một thư mục rỗng ở chỗ cũ (thư viện tách đôi)."""
        if self.library.root_missing():
            raise ApiError(HTTPStatus.CONFLICT, f"Không thấy thư viện “{self.library.root.name}” — bạn cắm lại ổ hoặc chọn thư mục khác trong Cài đặt.")

    # ---- sách ------------------------------------------------------------------------------------------

    def _book(self, value: str) -> Path:
        path = self.library.resolve(value)
        if path is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Không tìm thấy sách này trong thư viện")
        return path

    def export_job_status(self, jobs: Any, value: str) -> dict[str, Any]:
        """Việc xuất chạy nền của một cuốn (dự án, hay cuốn nhận từ file: MP3 / M4B xuất được từ cả hai). Cuốn chưa có lượt nào trả "idle" - trang sách
        hỏi trạng thái này và không có gì để báo lỗi; không có cuốn này thật thì 404."""
        return jobs.status(str(self._listenable(value)))

    def running_exports(self) -> dict[str, list[dict[str, Any]]]:
        """Việc xuất đang chạy theo từng kiểu ("bookfile" | "m4b" | "mp3" | "audiobook" | "projectfile"): mỗi việc là trạng thái của `export_job_status` kèm `bookId`. Giao diện vừa
        mở (hay tải lại ở trang không phải trang sách) hỏi để hiện lại thông báo tiến độ - trước đây chỉ trang sách của cuốn đang xuất mới hỏi."""
        kinds = {"bookfile": self.bookfile_jobs, "m4b": self.m4b_jobs, "mp3": self.mp3_jobs, "audiobook": self.listen_exports, "projectfile": self.projectfile_jobs}
        return {kind: [{"bookId": book_id(Path(key)), **status} for key, status in jobs.running()] for kind, jobs in kinds.items()}

    def _listenable(self, value: str) -> Path:
        """Phía Nghe: dự án hoặc cuốn mở từ file `.abook` (webui/packages.py). Studio vẫn chỉ dùng `_book`."""
        path = self.library.resolve_listenable(value)
        if path is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Không tìm thấy sách này trong thư viện")
        return path

    def _shared_words(self, value: str) -> dict[str, Any] | None:
        """Mục `sharedWords` của cuốn nhập từ file `.abook` (Studio ghi: readaloud/shared_rulings.py), None khi cuốn không có hay mục sai dạng."""
        from ..readaloud import shared_rulings

        try:
            path = self._listenable(value)
        except ApiError:
            return None
        found = packages.manifest(path).get("sharedWords") if packages.is_package(path) else None
        return found if shared_rulings.valid(found) and found.get("complete", True) is True else None

    def _shared_rulings(self, value: str) -> Any:
        from ..readaloud import shared_rulings

        return shared_rulings.rulings_of(self._shared_words(value))

    def _editable(self, value: str) -> Path:
        """Sách người dùng sửa được ("áp ngay", docs/EDITING.md): dự án có xưởng, cuốn nhập từ file `.abook` (lớp sửa
        `book_edits`), hay cuốn của máy tính khác (lớp sửa, gửi về máy ấy - hẹn gửi ngay ở đây). Cuốn của điện thoại chia sẻ thư
        viện thì không - sửa ở điện thoại ấy."""
        path = self._listenable(value)
        if packages.is_package(path) and remote_books.remote_of(packages.manifest(path)) is not None:
            if not remote_books.sends_edits(packages.manifest(path)):
                raise ApiError(HTTPStatus.CONFLICT, "Sách này lấy từ máy tính khác - muốn sửa thì sửa ở máy ấy")
            self._schedule_send_edits(value)
        return path

    def cover_ticket(self, path: Path) -> int:
        """Số thứ tự của thao tác bìa vừa bắt đầu trên cuốn `path` (đặt ảnh, đặt ảnh mạng, bỏ ảnh)."""
        with self._cover_lock:
            self._cover_turns[str(path)] = ticket = self._cover_turns.get(str(path), 0) + 1
            return ticket

    @contextlib.contextmanager
    def cover_turn(self, path: Path, ticket: int) -> Iterator[None]:
        """Chỗ ghi bìa: chỉ thao tác MỚI NHẤT của cuốn được ghi. Ảnh mạng chọn trước nhưng về sau (mạng chậm) một ảnh khác đã đặt xong
        thì không được đè lên nó. Giữ khoá suốt lúc ghi nên hai lượt không ghi chồng nhau."""
        with self._cover_lock:
            if self._cover_turns.get(str(path)) != ticket:
                raise ApiError(HTTPStatus.CONFLICT, "Bạn vừa đổi bìa khác nên ảnh này không được đặt")
            yield

    def capabilities(self, path: Path | None = None) -> dict[str, bool]:
        """Máy này làm được gì với cuốn `path` (ui/src/shared/capabilities.ts): `toolchain` - Studio dùng được trên máy này
        (bản dev: luôn có; bản đóng gói: đã cài và không cũ); `workshop` - cuốn có dự án sản xuất ở đây; `link` - cuốn lấy từ
        thiết bị khác mà không sửa được ở đây (điện thoại chia sẻ thư viện); `sync` - cuốn của máy tính khác: sửa được ở đây,
        phần sửa gửi về máy ấy (như điện thoại với máy tính). Không có `path`: chỉ `toolchain` có nghĩa."""
        studio = self.studio
        toolchain = studio is None or bool(studio.installed() and not studio.outdated())
        workshop = path is not None and store.is_project(path)
        remote = (path is not None and not workshop and packages.is_package(path)
                  and remote_books.remote_of(packages.manifest(path)) is not None)
        sync = remote and remote_books.sends_edits(packages.manifest(path))
        return {"toolchain": toolchain, "workshop": workshop, "link": remote and not sync, "sync": sync}

    def install_update(self) -> dict[str, Any]:
        """Người dùng bấm "Cập nhật": vỏ tải gói đã ký, dừng server này, chạy bộ cài rồi mở lại app (docs/PACKAGING.md)."""
        if self.shell is None or not self.update:
            raise ApiError(HTTPStatus.CONFLICT, "Không có bản mới để cài")
        self.shell({"install_update": True})
        return {"installing": str(self.update.get("version") or "")}

    def check_for_update(self) -> dict[str, Any]:
        """Người dùng bấm "Kiểm tra bản mới" (lần tự kiểm lúc mở app im lặng khi mất mạng): nhờ vỏ hỏi lại; kết quả về trang
        qua sự kiện `abook-update-checked` của vỏ."""
        if self.shell is None:
            raise ApiError(HTTPStatus.CONFLICT, "Bản chạy từ mã nguồn không tự cập nhật")
        self.shell({"check_update": True})
        return {"checking": True}

    def open_book_file(self, path: str = "", *, allow_older: bool = False) -> dict[str, Any]:
        """Mở một file `.abook`: chọn bằng hộp thoại của cửa sổ app, hoặc đường dẫn có sẵn (bấm đúp file trong
        Explorer - desktop.py chuyển tới). Trả mã cuốn trong thư viện và cách mở (`packages.import_file`)."""
        self._mutating()
        if not path:
            if self.dialogs is None:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Mở file sách trong cửa sổ app ABook")
            path = self.dialogs.pick_book_file("Mở file sách", str(Path.home())) or ""
            if not path:
                return {"id": None}
        return self.import_jobs.run("book", Path(path).name, {"path": path, "allowOlder": allow_older},
                                    lambda: self._open_book_path(path, allow_older), _job_problem)

    def _open_book_path(self, path: str, allow_older: bool) -> dict[str, Any]:
        if not Path(path).is_file():
            raise ApiError(HTTPStatus.NOT_FOUND, "Không tìm thấy file sách này - có thể nó đã bị chuyển hay xoá")
        self.require_library_root()
        if path.lower().endswith(projectfile.EXTENSION):
            return self.open_project_file(Path(path))
        report: dict[str, Any] = {}
        try:
            target, how = packages.import_file(Path(path), self.library.root, self.library.projects(), self.fingerprints,
                                               report, allow_older=allow_older)
        except bookfile.BookFileError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        except bookfile.ZIP_DAMAGE as error:  # ruột gói hỏng: không dán "BadZipFile: Bad CRC-32 ..." (soát a28 lỗi 7)
            raise ApiError(HTTPStatus.BAD_REQUEST, bookfile.DAMAGED) from error
        except OSError as error:  # ổ đầy giữa chừng, thư viện không ghi được: nói thật thay vì "lỗi máy chủ"
            raise ApiError(HTTPStatus.INSUFFICIENT_STORAGE, humanize.write_error(error)) from error
        result: dict[str, Any] = {"id": book_id(target), "how": how}
        if how in {"older", "conflict"}:
            result["source"] = path
        if report.get("edits"):
            # File mang theo thay đổi của người nghe: cuốn của máy này thì chờ người dùng quyết áp vào dự án (`edits` =
            # số thay đổi, giao diện hiện thông báo có nút); cuốn nhập thì phần sửa đã được hợp vào máy (`merge`).
            result["edits"] = report["edits"]
        if report.get("merge"):
            result["merge"] = report["merge"]
        if report.get("brokenMusic"):  # bài nhạc nền hỏng đã bỏ - sách vẫn mở, đoạn ấy im lặng; giao diện nói một câu
            result["brokenMusic"] = report["brokenMusic"]
        if report.get("otherTitle"):  # cuốn đã có mang tên khác: tên trong file không được lấy - giao diện nói một câu
            result["otherTitle"] = report["otherTitle"]
        return result

    def _book_source(self, path: str) -> Path:
        """File sách (EPUB / DOCX / PDF / TXT) hay thư mục TXT người dùng chọn để thêm vào thư viện."""
        cleaned = str(path).strip().strip('"').strip("'").strip()
        source = Path(cleaned).expanduser()
        if not cleaned or not source.exists():
            raise ApiError(HTTPStatus.NOT_FOUND, "Không thấy file hay thư mục này - có thể nó đã bị chuyển hay xoá.")
        return source

    def preview_text_book(self, path: str, split_chapters: bool = False, footnotes: Any = None) -> dict[str, Any]:
        """"Thêm sách từ file…", bước xem trước: đọc file sách bằng `importers.import_text` và trả danh sách chương + gợi ý. Chưa
        ghi gì vào thư viện. `split_chapters`: người dùng tích "Tách thành N chương" cho file TXT cả truyện. `footnotes`: đề xuất về chú thích
        người dùng đã tích (`importers.footnote_choice_from_json`)."""
        source = self._book_source(path)
        try:
            digest = textbook.source_digest(source)
            book = importers.import_text(source, split_chapters=split_chapters, keep_short=True,
                                         footnotes=importers.footnote_choice_from_json(footnotes))
            if textbook.source_digest(source) != digest:
                raise importers.ImportFailed("File nguồn đã thay đổi. Bạn hãy xem lại danh sách chương rồi thêm sách.")
            previews = getattr(self, "_text_source_previews", {})
            previews[str(source.resolve())] = digest
            while len(previews) > 32:
                previews.pop(next(iter(previews)))
            self._text_source_previews = previews
            # Đúng bộ chữ này đã có trong thư viện: hỏi ngay ở đây ("Mở cuốn đó" / "Thêm bản riêng"), đừng để người dùng sửa tên
            # rồi mới biết lúc thêm.
            existing = textbook.find_existing(book, self.library.root)
            # Cũng đúng FILE này đã được thêm (chọn chương khác, tách hay không tách): nói ngay, đừng để thành cuốn trùng tên không ai báo.
            same = textbook.find_same_source(textbook.source_digest(source), self.library.root)
            return {**textbook.preview(book), "sourceFingerprint": digest, "existing": self._existing_view(existing) if existing else None,
                    "sameSource": {**self._existing_view(same), "chapters": int(packages.manifest(same).get("chaptersTotal") or 0)} if same else None}
        except importers.ImportFailed as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        except OSError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"Không đọc được file này ({error.strerror or error}).") from error

    def _existing_view(self, folder: Path) -> dict[str, Any]:
        """Cuốn đã có trong thư viện, như bước xem trước cần: mã và tên đang hiện (kể cả tên người nghe đã đặt)."""
        title = book_edits.load(folder).get("title") or packages.manifest(folder).get("title") or folder.name
        return {"id": book_id(folder), "title": str(title)}

    def add_text_book(self, path: str, title: str = "", separate: bool = False, split_chapters: bool = False,
                      chapters: Any = None, footnotes: Any = None, source_fingerprint: str | None = None) -> dict[str, Any]:
        """"Thêm sách từ file…": nhập thành sách CHỈ-CÓ-CHỮ trong thư viện (textbook.py) - đọc được ngay, chưa có audio. Nhập lại
        đúng file ấy thì về cuốn đã có (`how`: "new" / "existing"), trừ khi người dùng chọn "Thêm bản riêng" (`separate`). `split_chapters`: như bước xem trước.
        `chapters`: các chương người dùng tích ở bước xem trước, kèm tên mới (`textbook.picks_from_json`); không có thì các chương mặc định.
        `footnotes`: đề xuất về chú thích đã tích, như lúc xem trước."""
        self._mutating()
        params = {"path": path, "title": title, "separate": separate, "splitChapters": split_chapters, "chapters": chapters,
                  "footnotes": footnotes, "sourceFingerprint": source_fingerprint}
        name = (title or "").strip() or Path(str(path).strip().strip('"').strip("'")).name
        return self.import_jobs.run("text", name, params, lambda: self._add_text_book(path, title, separate, split_chapters, chapters, footnotes,
                                                                                    source_fingerprint), _job_problem)

    def _add_text_book(self, path: str, title: str, separate: bool, split_chapters: bool, chapters: Any, footnotes: Any,
                       source_fingerprint: str | None) -> dict[str, Any]:
        source = self._book_source(path)
        self.require_library_root()
        try:
            folder, how, book = textbook.add_to_library(source, title, self.library.root, self.library.projects(), self.fingerprints,
                                                        separate=separate, split_chapters=split_chapters,
                                                        picks=textbook.picks_from_json(chapters),
                                                        footnotes=importers.footnote_choice_from_json(footnotes),
                                                        expected_digest=source_fingerprint or getattr(self, "_text_source_previews", {}).get(str(source.resolve())))
        except (importers.ImportFailed, bookfile.BookFileError) as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        except OSError as error:
            raise ApiError(HTTPStatus.INSUFFICIENT_STORAGE, humanize.write_error(error)) from error
        return {"id": book_id(folder), "how": how, "chapters": len(book.chapters)}

    def retry_import(self, job_id: str) -> dict[str, Any]:
        """"Thử lại" ở hàng của một lượt lỗi / dở (kể cả lượt app thoát giữa chừng): chạy lại đúng lượt ấy ở nền, trả ngay mã lượt mới. Lượt cũ rời sổ."""
        self._mutating()
        job = self.import_jobs.get(job_id)
        if job is None or job["state"] not in {import_jobs.FAILED, import_jobs.INTERRUPTED}:
            raise ApiError(HTTPStatus.NOT_FOUND, "Không còn lượt này để thử lại.")
        params = job["params"]
        self.import_jobs.dismiss(job_id)
        if job["kind"] == "book":
            work = lambda: self._open_book_path(str(params.get("path") or ""), params.get("allowOlder") is True)
        else:
            work = lambda: self._add_text_book(str(params.get("path") or ""), str(params.get("title") or ""), params.get("separate") is True,
                                              params.get("splitChapters") is True, params.get("chapters"), params.get("footnotes"),
                                              params.get("sourceFingerprint"))
        # Publish before starting the thread: the immediate UI poll must see a running job and keep polling until it ends.
        next_id = self.import_jobs.begin(job["kind"], job["name"], params)
        before = self.import_jobs.revision
        run = lambda: self.import_jobs.run(job["kind"], job["name"], params, work, _job_problem, job_id=next_id)
        threading.Thread(target=_quietly, args=(run,), name="import-retry", daemon=True).start()
        return {"retrying": True, "revision": before}

    def open_project_file(self, path: Path) -> dict[str, Any]:
        """Mở một file `.abookproj` (projectfile.py). Máy có Studio và file mang xưởng: dự án này đã có ở đây thì KHÔNG tạo bản
        trùng (phần sửa trong file được cất chờ người dùng đồng ý áp), chưa có thì giải nén thành dự án MỚI và mở ở Studio.
        Còn lại - file chỉ có phần nghe ("chờ dựng xưởng"), hay máy chưa cài Studio - nhập như một cuốn sách để nghe (và sửa
        lớp sửa), giữ nguyên xưởng trong thư mục để lưu lại được."""
        try:
            with projectfile.ProjectFile(path) as opened:
                if opened.workshop == projectfile.PRESENT and self.capabilities()["toolchain"]:
                    return self._open_workshop(opened)
                report: dict[str, Any] = {}
                target, how = packages.import_opened(opened, self.library.root, self.library.projects(), self.fingerprints,
                                                     report)
        except (projectfile.ProjectFileError, bookfile.BookFileError) as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        except bookfile.ZIP_DAMAGE as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, "File dự án bị hỏng hoặc chép chưa xong - chép lại từ nguồn.") from error
        except OSError as error:
            raise ApiError(HTTPStatus.INSUFFICIENT_STORAGE, humanize.write_error(error)) from error
        result: dict[str, Any] = {"id": book_id(target), "how": how}
        if report.get("edits"):
            result["edits"] = report["edits"]
        if report.get("merge"):
            result["merge"] = report["merge"]
        if report.get("otherTitle"):
            result["otherTitle"] = report["otherTitle"]
        return result

    def _open_workshop(self, opened: projectfile.ProjectFile) -> dict[str, Any]:
        """File dự án có xưởng, máy có Studio. Cùng dự án đã có ở đây (mọi chương của file đều có y hệt trong dự án - file không
        mới hơn dự án) -> mở dự án ấy; file mang chương mà dự án này chưa có thì là bản KHÁC (làm tiếp ở nơi khác), thành dự án
        mới như trước. Phần sửa của người nghe trong file (điện thoại sửa rồi lưu) luôn được cất chờ người dùng quyết."""
        opened.validate_workshop_paths()
        prints = opened.chapter_prints
        edits = book_edits.count(opened.edits)
        same = [project for project in self.library.projects()
                if prints and self.fingerprints.shared_chapters(project, prints) == len(prints)]
        if same:
            project = Path(min(same, key=continuation.part_number))
            if edits:
                book_edits.stash_incoming(project, opened.edits, opened.edits_cover(), opened.copy_member)

            def member(name: str) -> bytes | None:
                try:
                    return opened.read(f"project/{name}")
                except KeyError:
                    return None

            # Sửa trong xưởng của file (máy kia sửa thêm): gộp, không bỏ im lặng (soát UX a25 T5) - và nói đã gộp gì.
            try:
                merged = workshop_merge.merge_workshop(project, member, self.reviews, time.time())
            except notices.Unreadable as error:
                raise _overrides_busy() from error
            self.library.preferences.add_recent(project)
            return {"id": book_id(project), "how": "project", **({"edits": edits} if edits else {}),
                    **({"workshop": merged} if any(merged.values()) else {})}
        target, report = opened.open_into(self.library.root)
        missing = len(opened.missing_sources)
        opened.copy_music(self.music_dir / "files")  # nhạc nền đi cùng gói: không phải tải lại
        self.music_cache.own(opened.music_names())  # ... và không bao giờ bị dọn khi bộ đệm quá trần
        if edits:
            book_edits.stash_incoming(target, opened.edits, opened.edits_cover(), opened.copy_member)
        self.library.preferences.add_recent(target)
        return {"id": book_id(target), "how": "studio", "missingSources": missing,
                **({"edits": edits} if edits else {})}

    def summary(self, path: Path) -> dict[str, Any]:
        running = self.runner.running(path)
        result = self.library.summary(path, running=running, starting=self.jobs.starting(path),
                                      lease_after=self.runner.lease_after(path))
        result["startError"] = self.jobs.error(path)
        # Đã bấm "Dừng": worker còn chạy tới checkpoint sạch kế (30 giây tới vài phút) - lúc ấy không tạm dừng hay làm tiếp được.
        result["stopping"] = bool(running and self.runner.stopping(path))
        # Tạm dừng mà tiến trình vẫn sống (power_source): "battery" / "listener". Dây chuyền chỉ đứng ở checkpoint kế -
        # tới đó sổ vẫn ghi pha đang làm, nên "đang tạm dừng" khác "đã tạm dừng".
        result["paused"] = self.runner.pause_reason(path) if running and not result["stopping"] else None
        result["canPause"] = bool(running and not result["stopping"] and self.runner.can_pause(path))
        # Nhật ký phụ của lượt chạy không ghi được (antivirus giữ file, đĩa đầy): sách vẫn chạy, trang báo để bạn biết còn kiểm đĩa.
        result["logLost"] = getattr(self.runner, "log_lost", lambda _path: None)(path) if running else None
        # Lượt chạy gần nhất chết vì sự cố (không phải bạn bấm Dừng): nguyên nhân do supervisor ghi, để trang sách nói ra.
        result["runEnd"] = None if running or result.get("starting") or result.get("phase") == "done" else self.runner.last_end(path)
        result["precast"] = precast.flags(path, result)
        if running:
            self._watch_precast()
        # Phần nối tiếp của "Làm tiếp cuốn này": danh sách Dự án gom theo chuỗi, không theo tên (soát UX 29-09, N10).
        place = continuation.series_of(path)
        result["series"] = {"root": book_id(place[0]), "part": place[1]} if place else None
        # Tập tạo cùng lúc với tập trước ("Tạo nhiều tập"): giọng và cách đọc tên sẽ gieo từ tập trước lúc nó bắt đầu chạy.
        result["seedPending"] = continuation.seed_pending(path)
        if result["stopping"]:
            result["statusLabel"] = humanize.STOPPING_LABEL
            result["eta"] = None
        elif result["paused"]:
            result["statusLabel"] = humanize.pause_label(result["paused"], reached=result.get("status") == "paused")
            result["eta"] = None
        result["cover"] = covers.cover_view(path, result["id"])
        result.pop("position", None)
        with self._queue_lock:
            result["queuePosition"] = self.queue.index(result["id"]) + 1 if result["id"] in self.queue else None
        # Cuốn xếp hàng mà cuốn đang giữ máy lại đang tạm dừng: hàng đứng yên cho tới khi người dùng làm tiếp / dừng nó (soát a88 T5).
        result["queueWaitsOn"] = self._queue_blocker(path) if result["queuePosition"] else None
        return result

    def _queue_blocker(self, path: Path) -> dict[str, Any] | None:
        """Cuốn đang giữ máy mà đang tạm dừng (người dùng bấm, hay máy chạy pin): {title, paused}; None khi nó đang chạy thật."""
        other = self._busy_elsewhere(path)
        if other is None:
            return None
        reason = self.runner.pause_reason(other)
        if not reason:
            return None
        try:
            title = store.summarize(other, running=True)["title"]
        except Exception:  # noqa: BLE001 - sổ đang bận: tên thư mục thay tên sách
            title = other.name
        return {"id": book_id(other), "title": str(title or other.name), "paused": reason}

    def busy_book(self) -> dict[str, Any] | None:
        """Cuốn đang chặn "nghe thử" (cuốn nào đang chạy / khởi động) - tên, mã và pha để lời từ chối nói đúng; None: máy rảnh."""
        path = self._busy_elsewhere()
        if path is None:
            return None
        try:
            summary = self.summary(path)
            return {"title": str(summary["title"]), "bookId": str(summary["id"]), "phase": str(summary["phase"])}
        except Exception:  # noqa: BLE001 - sổ hỏng cũng không được làm mất lời từ chối
            return {"title": path.name, "bookId": book_id(path), "phase": ""}

    def _busy_elsewhere(self, path: Path | None = None) -> Path | None:
        """Cuốn khác `path` đang chạy hay khởi động (không `path`: cuốn nào cũng tính)."""
        for other in self.library.projects():
            if other != path and (self.runner.running(other) or self.jobs.starting(other)):
                return other
        return None

    def _restore_queue(self) -> None:
        """Hàng đợi của lần mở trước (QUEUE_FILE): bỏ mục trỏ dự án đã mất hay đang chạy, còn gì thì người xếp hàng chạy tiếp."""
        try:
            saved = json.loads(self._queue_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(saved, list):
            return
        kept: list[str] = []
        for value in saved:
            path = self.library.resolve(value) if isinstance(value, str) else None
            if path is not None and value not in kept and not self.runner.running(path):
                kept.append(value)
        with self._queue_lock:
            self.queue = kept
            if kept != saved:
                self._save_queue()
            if kept:
                self._queue_thread = threading.Thread(target=self._drain_queue, name="production-queue", daemon=True)
                self._queue_thread.start()

    def _save_queue(self) -> None:
        """Ghi hàng đợi ra đĩa (nguyên tử) - gọi trong `_queue_lock` sau mỗi lần đổi. Ghi hỏng không làm hỏng việc xếp hàng."""
        try:
            atomic_write_json(self._queue_path, self.queue)
        except OSError:
            pass

    def _dequeue(self, value: str) -> bool:
        """Bỏ `value` khỏi hàng (và ghi lại); False: nó không có trong hàng."""
        with self._queue_lock:
            if value not in self.queue:
                return False
            self.queue.remove(value)
            self._save_queue()
            return True

    def _drain_queue(self) -> None:
        while True:
            time.sleep(15)
            with self._queue_lock:
                if not self.queue:
                    self._queue_thread = None
                    return
                head = self.queue[0]
            path = self.library.resolve(head)
            with self._queue_lock:
                if not self.queue or self.queue[0] != head:
                    continue
                if self.studio is not None and self.studio.running():
                    continue
                if path is None or self.runner.running(path):
                    self._dequeue(head)  # dự án đã mất, hay worker đã chạy bằng đường khác
                    continue
                if str(path.resolve()) in self._deleting:
                    continue  # đang xoá: để lệnh xoá bỏ nó khỏi hàng
                if self.jobs.starting(path) or self._busy_elsewhere(path) is not None or not self.jobs.reserve(path):
                    continue
            try:
                self._launch(path, reserved=True)
            except ApiError as error:
                self._dequeue(head)  # lỗi đã biết, nói ở trang sách; không tự thử vô hạn
                self.jobs.fail(path, error.message)

    def library_view(self) -> dict[str, Any]:
        books = []
        for path in self.library.projects():
            try:
                books.append(self.summary(path))
            except Exception as exc:  # noqa: BLE001 - một sách hỏng không được làm mất cả thư viện
                books.append({"id": book_id(path), "path": str(path), "title": path.name, **project_problem(path, exc)})
        books.sort(key=lambda book: book.get("updatedAt") or 0, reverse=True)
        return {"root": str(self.library.root), "rootMissing": self.library.root_missing(), "books": books}

    def book_view(self, value: str) -> dict[str, Any]:
        path = self._book(value)
        return {"book": self.summary(path), "chapters": store.chapters(path)}

    def request_stamp(self, clock: Callable[[], float] = time.time) -> float:
        """Mốc `requested_at` của một lần bấm, cũng là khoá Hoàn tác (`requestedAt`): hai lần sửa trong cùng một nhịp đồng hồ
        (time.time() trên Windows chỉ nhảy mỗi 15,6 ms) không được trùng mốc - trùng thì Hoàn tác lần đầu gỡ nhầm lần sau."""
        with self._stamp_lock:
            stamp = max(float(clock()), self._last_stamp + 0.001)
            self._last_stamp = stamp
            return stamp

    def _mutating(self) -> None:
        if self.read_only:
            raise ApiError(HTTPStatus.FORBIDDEN, "Giao diện đang ở chế độ chỉ xem")

    def start(self, value: str, *, now: bool = False) -> dict[str, Any]:
        self._mutating()
        path = self._book(value)
        with self._queue_lock:
            if self.studio is not None and self.studio.running():
                raise ApiError(HTTPStatus.CONFLICT, "Studio đang cập nhật. Bạn hãy chờ cập nhật xong rồi chạy sách.")
            if str(path.resolve()) in self._deleting:
                raise ApiError(HTTPStatus.CONFLICT, "Sách này đang được xoá - không bắt đầu được")
            if self.runner.running(path) or self.jobs.starting(path):
                return self.summary(path)
            if not now and self._busy_elsewhere(path) is not None:
                self._enqueue(value)
                return self.summary(path)
            if not self.jobs.reserve(path):
                return self.summary(path)
        self._launch(path, reserved=True)
        return self.summary(path)

    def _enqueue(self, value: str) -> None:
        with self._queue_lock:
            if value not in self.queue:
                self.queue.append(value)
                self._save_queue()
            if self._queue_thread is None:
                self._queue_thread = threading.Thread(target=self._drain_queue, name="production-queue", daemon=True)
                self._queue_thread.start()

    def _queue_successors(self, path: Path) -> None:
        """Các phần sau của "Tạo nhiều tập" còn chờ gieo (continuation.seed_pending) xếp hàng theo thứ tự sau phần vừa chạy,
        trừ phần đã xếp hàng / đang chạy. Hàng đợi còn sau khi mở lại app (`_restore_queue`); phần chờ gieo không nằm trong
        hàng (người dùng đã bỏ khỏi hàng, hay tạo mà không bấm chạy) thì bấm chạy một phần là các phần chờ sau nó vào hàng lại."""
        chain = continuation.series_parts(path, self.library.projects())
        here = path.resolve()
        for part in chain[chain.index(here) + 1:] if here in chain else []:
            if continuation.seed_pending(part) and not self.runner.running(part) and not self.jobs.starting(part):
                self._enqueue(book_id(part))

    def _launch(self, path: Path, *, reserved: bool = False) -> None:
        """Khởi động lượt chạy và ghi mốc (store.mark_run_started) - mốc lấy TRƯỚC khi khởi động: yêu cầu ghi trong lúc
        khởi động vẫn tính là đang chờ. Khởi động chạy nền (jobs.start) nên mốc chỉ ghi khi nó XONG VÀ KHÔNG LỖI: khởi
        động hỏng (chưa cài Studio, thiếu Ollama...) thì không ghi gì, sửa chờ áp vẫn còn nút "Áp dụng".

        Phần nối tiếp tạo cùng lúc với phần trước ("Tạo nhiều tập", continuation.link_pending) gieo ở đây: tới lượt chạy thì
        phần trước đã phân vai xong, và đây vẫn là sau `create` - trước mọi câu phân tích của phần này."""
        if not reserved:
            with self._queue_lock:
                if str(path.resolve()) in self._deleting or self.runner.running(path) or not self.jobs.reserve(path):
                    return
        try:
            self.previews.shutdown()  # nhả model nghe thử sau khi đã nhận lượt
            try:
                continuation.seed_when_ready(path)
            except continuation.ContinuationError as error:
                raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
            started_at = time.time()

            def mark_when_started() -> None:
                if not self.jobs.error(path):
                    store.mark_run_started(path, started_at)

            self.jobs.start(path, on_done=mark_when_started, reserved=True)
        except BaseException:
            self.jobs.unreserve(path)
            raise
        self._dequeue(book_id(path))  # jobs đã nhận start; host chết trước đây thì hàng trên đĩa còn để mở lại
        precast.release(path)  # "Thu âm" sau khi tiến trình giữ đã chết: bấm làm tiếp là cho thu, như nút Thu âm lúc đang giữ
        self._queue_successors(path)
        self._watch_precast()

    def pause(self, value: str, paused: bool) -> dict[str, Any]:
        """"Tạm dừng" / "Tiếp tục" cuốn đang chạy: tiến trình vẫn sống, dây chuyền đứng ở checkpoint kế rồi làm tiếp đúng
        chỗ ấy - an toàn cả giữa pha phân tích, nơi "Dừng" rồi chạy lại là ra một quyển sách khác. "Tiếp tục" lúc máy
        đang chạy pin = làm tiếp trên pin tới lần cắm sạc kế (background_runner._pause_reason)."""
        self._mutating()
        path = self._book(value)
        if not self.runner.running(path):
            raise ApiError(HTTPStatus.CONFLICT, "Sách này không đang chạy")
        if self.runner.stopping(path):
            raise ApiError(HTTPStatus.CONFLICT, "Sách đang dừng - đợi dừng xong rồi bấm “Tiếp tục” để chạy lại")
        try:
            self.runner.pause(path, paused)
        except RuntimeError as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        if not paused:
            precast.release(path)  # "Thu âm" ở màn duyệt cũng đi đường này: supervisor đã giữ một lần thì thôi
        # Supervisor đọc yêu cầu ở vòng kế (tới 0,25 giây): trả trạng thái SẼ có, không phải trạng thái vừa đọc.
        result = self.summary(path)
        result["paused"] = "listener" if paused else None
        if paused:
            result["statusLabel"] = humanize.pause_label("listener", reached=result.get("status") == "paused")
            result["eta"] = None
        return result

    # ---- Duyệt trước khi thu (precast.py) ----

    def precast_view(self, value: str) -> dict[str, Any]:
        path = self._book(value)
        return precast.view(path, self.summary(path))

    def set_precast_wait(self, value: str, wait: bool) -> dict[str, Any]:
        """Công tắc "Chờ tôi duyệt trước khi thu" của một cuốn. Bật sau khi đã qua mốc thì không tạm dừng gì - mốc chỉ
        báo một lần; muốn đứng lại lúc ấy thì bấm "Tạm dừng"."""
        self._mutating()
        precast.set_wait(self._book(value), wait)
        return self.precast_view(value)

    # ---- "Người kể xưng “tôi” tự kể chuyện" (teller_mode.py, B của teller_voice.py) ----

    def teller_mode_view(self, value: str) -> dict[str, Any]:
        path = self._book(value)
        if packages.is_package(path):
            return {"available": False, "mode": "narrator", "castLocked": True, "applied": False, "plan": None}
        return teller_mode.view(path)

    def set_teller_mode(self, value: str, mode: str) -> dict[str, Any]:
        """Bật / tắt B. Sách đã phân vai thì áp ngay (người dùng đã thấy số câu phải thu lại); sách đang chạy thì từ chối."""
        self._mutating()
        path = self._book(value)
        if packages.is_package(path):
            raise ApiError(HTTPStatus.CONFLICT, "Sách mở từ file không đổi được giọng người kể ở đây - mở dự án của nó")
        try:
            return teller_mode.set_mode(path, mode, running=self.runner.running(path) or self.jobs.starting(path))
        except teller_mode.Busy as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error

    def _watch_precast(self) -> None:
        # ABOOK_PRECAST_WATCH=0: bài thử (tests/conftest.py) gọi từng vòng `_precast_tick` - không luồng nền ngủ thay chúng.
        with self._precast_lock:
            if self.read_only or self._precast_thread is not None or os.environ.get("ABOOK_PRECAST_WATCH") == "0":
                return
            self._precast_thread = threading.Thread(target=self._precast_loop, name="precast-watch", daemon=True)
            self._precast_thread.start()

    def _precast_loop(self) -> None:
        while True:
            time.sleep(PRECAST_POLL_SECONDS)
            try:
                running = self._precast_tick()
            except Exception:  # noqa: BLE001 - người gác không bao giờ được làm hỏng app; vòng sau thử lại
                running = 1
            if not running:
                with self._precast_lock:
                    self._precast_thread = None
                return

    def _precast_tick(self, now: float | None = None) -> int:
        """Một vòng của người gác: cuốn đang chạy vừa qua mốc phân tích xong (precast.due) thì BÁO một lần. Giữ lại chờ duyệt
        không phải việc ở đây - supervisor của lượt chạy quyết (background_runner._hold_for_review), sống cả khi app đóng;
        cuốn bật "Chờ tôi duyệt" thì chờ nó giữ (tới PRECAST_HOLD_GRACE_SECONDS) để lời báo nói đúng sách đang chờ hay đang
        thu. Trả về số cuốn đang chạy (0: người gác nghỉ)."""
        now = time.monotonic() if now is None else now
        running = 0
        for path in self.library.projects():
            if not self.runner.running(path):
                self._battery_told.discard(str(path))
                continue
            running += 1
            try:
                summary = self.summary(path)
            except Exception:  # noqa: BLE001 - sổ đang ghi dở / sách hỏng: vòng sau
                continue
            self._tell_battery_pause(path, summary)
            with self._precast_lock:
                if not precast.due(path, summary):
                    continue
                record = precast.read(path)
                first = self._precast_seen.setdefault(str(path), now)
                if record["wait"] and record["heldAt"] is None and summary.get("canPause")                         and now - first < PRECAST_HOLD_GRACE_SECONDS:
                    continue
                precast.announce(path)
            held = record["heldAt"] is not None
            self.notify_desktop(
                f"“{summary.get('title') or path.name}” đã phân tích xong",
                "Sách đang chờ duyệt: xem giọng, cách đọc tên và người nói rồi bấm “Thu âm”." if held else
                "Bạn duyệt giọng, cách đọc và người nói trước khi thu để tránh thu lại.",
            )
        return running

    def _tell_battery_pause(self, path: Path, summary: dict[str, Any]) -> None:
        """Supervisor vừa tạm dừng cuốn vì máy rút sạc (power_source): báo ra màn hình Windows MỘT lần mỗi lần dừng - 24-09 sạc
        tuột 22:50 mà 00:07 mới có người thấy (điện thoại đã báo từ lâu, máy tính thì chưa - soát a88 V6)."""
        key = str(path)
        if summary.get("paused") != "battery":
            self._battery_told.discard(key)
            return
        if key in self._battery_told:
            return
        self._battery_told.add(key)
        self.notify_desktop(
            f"“{summary.get('title') or path.name}” tạm dừng vì máy chạy pin",
            "Studio tạm dừng trên pin — cắm sạc để tự làm tiếp hoặc bấm “Tiếp tục” ngay.",
        )

    def stop(self, value: str) -> dict[str, Any]:
        self._mutating()
        path = self._book(value)
        with self._queue_lock:
            if not self.jobs.starting(path) and self._dequeue(value):
                return self.summary(path)  # chưa nhận lượt: "Dừng" nghĩa là bỏ khỏi hàng
        try:
            self.jobs.stop(path)
        except actions.RunnerGone as error:
            # Tiến trình đã chết (hay sách đã xong) trước khi bấm: không còn gì để dừng. Trang tự làm mới thành "làm tiếp được".
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        result = self.summary(path)
        if result["running"]:
            # Supervisor đọc yêu cầu ở vòng kế (tới 0,25 giây): trả trạng thái SẼ có, như `pause`.
            result.update({"stopping": True, "paused": None, "canPause": False, "statusLabel": humanize.STOPPING_LABEL, "eta": None})
        return result

    def leave_queue(self, value: str) -> dict[str, Any]:
        """"Bỏ xếp hàng": CHỈ bỏ khỏi hàng. Cuốn đã được trao lượt (màn của người dùng cũ tới một nhịp poll) thì KHÔNG dừng - dừng
        giữa pha phân tích là đổi quyển sách (AGENTS.md); giao diện nhận 409 và nói đúng điều đã xảy ra. Soát a83 B1."""
        self._mutating()
        path = self._book(value)
        with self._queue_lock:
            if not self.jobs.starting(path) and self._dequeue(value):
                return self.summary(path)
            started = self.jobs.starting(path) or self.runner.running(path)
        if started:
            raise ApiError(HTTPStatus.CONFLICT, "Sách đã chạy — bạn dùng “Tạm dừng” hoặc “Dừng” ở trang sách.")
        return self.summary(path)  # đã không còn trong hàng (lệnh gửi hai lần): không có gì để bỏ

    def existing_projects(self, digests: list[str]) -> list[dict[str, Any]]:
        """Dự án đã làm từ chính những file vừa chọn - so NỘI DUNG (SHA-256), không so đường dẫn: truyện chép sang thư
        mục khác vẫn là một. Báo khi trùng từ nửa số file vừa chọn, hay từ nửa số chương của dự án cũ (chọn lại cả thư mục
        đã thêm chương mới). Soát UX 29-09: tạo lại cùng truyện không có lời nào, người dùng có hai dự án mà không biết."""
        wanted = {digest for digest in digests if digest}
        found: list[dict[str, Any]] = []
        if not wanted:
            return found
        for path in self.library.projects():
            try:
                have = store.source_digests(path)
            except Exception:  # noqa: BLE001 - một dự án hỏng không được chặn việc tạo sách
                continue
            shared = len(wanted & have)
            if shared and (shared * 2 >= len(wanted) or shared * 2 >= len(have)):
                try:
                    summary = self.summary(path)
                except Exception:  # noqa: BLE001
                    continue
                found.append({"id": summary["id"], "title": summary["title"], "statusLabel": summary["statusLabel"],
                              "shared": shared, "chapters": len(have)})
        found.sort(key=lambda item: -item["shared"])
        return found[:3]

    def rename(self, value: str, title: str) -> dict[str, Any]:
        """Đặt lại tên sách hiện trong thư viện, trên điện thoại và trong file xuất (store.TITLE_FILE) - thư mục dự án và
        sổ của dây chuyền giữ nguyên, nên đổi được cả lúc sách đang chạy."""
        self._mutating()
        path = self._editable(value)
        cleaned = store.clean_title(title)
        if not cleaned:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Tên sách không được để trống")
        if not store.is_project(path):
            # Cuốn nhập từ file: lớp sửa của người nghe (book_edits), lớp sách giữ nguyên.
            return {"title": book_edits.set_title(path, cleaned)}
        try:
            store.set_display_title(path, cleaned)
        except OSError as error:
            raise ApiError(HTTPStatus.CONFLICT, f"Không ghi được tên mới: {error}") from error
        return self.summary(path)

    def set_author(self, value: str, author: str) -> dict[str, Any]:
        """Update the author independently of story text and audio."""
        return self.set_metadata(value, {"author": book_edits.clean_text(author, book_edits.AUTHOR_MAX)})

    def set_metadata(self, value: str, changes: dict[str, Any]) -> dict[str, Any]:
        from .. import book_metadata
        self._mutating()
        path = self._editable(value)
        try:
            changes = book_metadata.clean(changes)
            return (book_metadata.save(path, changes) if store.is_project(path) else book_edits.set_metadata(path, changes))
        except ValueError as exc:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(exc)) from exc

    def delete(self, value: str, *, undo: bool = False) -> dict[str, Any]:
        """Xoá một dự án: chuyển CẢ thư mục dự án vào Thùng rác (khôi phục được). File truyện gốc người dùng chọn lúc tạo
        nằm ngoài thư mục ấy, không bị đụng tới. Sách đang chạy phải dừng trước; đang xếp hàng thì bỏ khỏi hàng.
        `undo` (nút Xoá của người dùng): thư mục nằm chờ `UNDO_SECONDS` giây để "Hoàn tác" (`undo_trash`) rồi mới vào Thùng rác;
        không thì vào Thùng rác ngay (cuốn cũ bị thay khi "làm lại" - người dùng không thấy gì để hoàn tác)."""
        self._mutating()
        path = self._book(value)
        resolved = path.resolve()
        if resolved == Path(resolved.anchor) or resolved == self.library.root.resolve() or not store.is_project(resolved):
            raise ApiError(HTTPStatus.CONFLICT, "Thư mục này không phải một dự án sách - không xoá")
        key = str(resolved)
        # Kiểm "đang chạy / đang khởi động" và đánh dấu "đang xoá" CÙNG MỘT khoá với Bắt đầu / hàng đợi (_queue_lock): Bắt đầu tới sau dấu này bị từ chối,
        # tới trước thì lệnh xoá thấy lượt khởi động và dừng - không còn kẽ giữa kiểm và dời thư mục (soát a97 V5).
        with self._queue_lock:
            if self.runner.running(path) or self.jobs.starting(path):
                raise ApiError(HTTPStatus.CONFLICT, "Sách đang chạy - dừng sách rồi mới xoá được")
            self._deleting.add(key)
        try:
            queued = self._dequeue(value)
            token = self._discard(
                resolved, "project", undo=undo, queued=queued,
                failure="Chưa đưa vào Thùng rác — bạn đóng file đang mở rồi thử lại. ({error})")
        finally:
            with self._queue_lock:
                self._deleting.discard(key)
        self.library.forget(path)
        return {"ok": True, "title": path.name, **({"undo": token} if token else {})}

    def _discard(self, folder: Path, kind: str, *, undo: bool, queued: bool, failure: str) -> str | None:
        """Đưa thư mục sách đã xoá ra khỏi thư viện: `undo` thì vào chỗ chờ (trả mã hoàn tác) và hẹn dọn vào Thùng rác lúc hết hạn;
        không (hay thư mục khác ổ với thư viện - đổi tên sẽ là chép) thì vào Thùng rác ngay như trước, trả None. Lỗi: 409 với
        lời `failure` ({error} là chi tiết)."""
        root = self.library.root.resolve()
        try:
            if undo and self.trash.fits(root, folder):
                token = self.trash.hold(root, folder, kind, queued=queued)
                self._schedule_trash_sweep(root)
                return token
            actions.move_to_recycle_bin(folder)
        except actions.RecycleCancelled as error:
            raise ApiError(HTTPStatus.CONFLICT, "Đã thôi xoá - cuốn vẫn ở chỗ cũ.") from error
        except OSError as error:
            raise ApiError(HTTPStatus.CONFLICT, failure.format(error=error)) from error
        return None

    def _schedule_trash_sweep(self, root: Path) -> None:
        """Hẹn dọn chỗ chờ ngay sau hạn "Hoàn tác". Bản dùng giọng giả / bài thử không hẹn (không luồng nào tự đẩy thư mục
        thử vào Thùng rác thật); đóng app thì `close` dọn nốt."""
        if self._fake_run():
            return
        self._trash_sweeper.schedule(root, trash_pending.UNDO_SECONDS + 1)

    def _fake_run(self) -> bool:
        return isinstance(self.runner, actions.FakeRunner) or os.environ.get("ABOOK_FAKE_RUNNER") == "1"

    def sweep_trash(self, root: Path | None = None, *, everything: bool = False, ask: bool = True) -> None:
        """Chuyển vào Thùng rác những cuốn đã xoá quá hạn "Hoàn tác" (`everything`: mọi cuốn, lúc app mở / đóng). Không văng:
        dọn không được thì cuốn còn nằm chờ, lần sau dọn tiếp. Không cho `root`: thư viện hiện tại và cả thư viện cũ còn cuốn
        nằm chờ (đổi thư viện giữa hạn). `ask=False`: không để Windows hiện hộp (lúc đóng app - xem `TrashPending.sweep`)."""
        if self.read_only:
            return
        roots = [root] if root else list(dict.fromkeys([self.library.root.resolve(), *self.trash.roots()]))
        for each in roots:
            try:
                self.trash.sweep(each, everything=everything, ask=ask)
            except Exception:  # noqa: BLE001 - dọn nền; hỏng thì để lần sau
                pass
        self._sweep_listen_work()  # sách vừa vào Thùng rác: chương đã ghép của lượt xuất bỏ dở đi theo

    def _sweep_listen_work(self) -> list[Path]:
        """Dọn `export_work` của sách không còn (đã vào Thùng rác) hay quá hạn; sách còn nằm chờ "Hoàn tác" và sách đang xuất thì giữ."""
        roots = list(dict.fromkeys([self.library.root.resolve(), *self.trash.roots()]))
        held = [path for each in roots for path in self.trash.held(each)]
        books = [book_id(path) for path in [*self.library.projects(), *self.library.packages(), *held]]
        return listen_export.sweep_work(self.export_work_dir, books, self._listen_exporting())

    def _sweep_trash_at_start(self) -> None:
        """Lúc mở app: cuốn còn nằm chờ từ phiên trước (app chết giữa hạn) vào Thùng rác. Luồng nền - cuốn lớn vào Thùng rác
        mất vài giây, cửa sổ không được chờ. Giọng giả / bài thử không tự dọn (bài thử gọi `sweep_trash` trực tiếp)."""
        if self._fake_run():
            return
        threading.Thread(target=lambda: self.sweep_trash(everything=True), name="trash-sweep", daemon=True).start()

    def _sweep_export_leftovers_at_start(self) -> None:
        """Lúc mở app: dọn file tạm của lượt gói / nhập / xuất / tải nhạc bị cắt ngang ở phiên trước (`export_leftovers`). Luồng nền - thư mục xuất có thể nằm
        trên ổ mạng chậm. Giọng giả / bài thử không tự dọn (bài thử gọi `sweep_export_leftovers` trực tiếp)."""
        if self._fake_run():
            return
        threading.Thread(target=self.sweep_export_leftovers, name="export-leftovers", daemon=True).start()

    def sweep_export_leftovers(self) -> list[Path]:
        root = Path(self.preferences.get()["libraryRoot"])
        # Chương đã ghép của "Xuất sách nói" bỏ dở (soát a62: chưa bao giờ được dọn): sách đã xoá, hay quá STALE_DAYS ngày không ai đụng tới.
        removed = self._sweep_listen_work()
        folders = [*self.export_folders.recent(), root / "Đã xuất"]
        removed += export_leftovers.sweep(folders, Path(tempfile.gettempdir()))
        # Nhập / mở / xuất sách, tải nhạc bị tắt ngang (soát a28 lỗi 12): tên tạm trong thư viện, "Sách đã nhập", %TEMP%, bộ đệm nhạc.
        return removed + export_leftovers.sweep_crashed(folders, [root, root / packages.IMPORTED_FOLDER], Path(tempfile.gettempdir()),
                                                        self.music_dir / "files")

    def undo_trash(self, token: str) -> dict[str, Any]:
        """"Hoàn tác" một lần xoá: thư mục về đường gốc hoặc tên anh em còn trống, thư viện thấy lại. Hàng chờ KHÔNG được xếp lại - ghi trong lời
        báo (`wasQueued`) để người dùng tự xếp nếu muốn.

        Tên anh em là một mã sách khác (mã = đường dẫn): chỗ nghe, hồ sơ, tốc độ, giọng và lượt xuất dở đi theo cuốn sang mã mới - cuốn
        đang chiếm đường gốc (ra đời sau lần xoá) không giữ dữ liệu của cuốn đã xoá. Cuốn chiếm chỗ có trước - xoá "X", thêm "X" mới, xoá
        luôn nó rồi hoàn tác cả hai (cũ trước): "X" cũ về chỗ mình - thì dữ liệu theo mã ấy là của nó, không chuyển. Dự án nằm trong một chuỗi phần (`continues.json` trỏ tới / từ nó) thì không đổi
        tên được: phần sau sẽ nối nhầm sang cuốn đang chiếm chỗ - từ chối như trước, người dùng bỏ cuốn kia rồi hoàn tác."""
        self._mutating()
        root = self.library.root.resolve()
        try:
            meta = self.trash.restore(self.trash.root_of(token, root), token,  # thư viện lúc xoá, nếu đã đổi giữa hạn
                                      may_rename=lambda held, item: not self._in_series(held, item))
        except trash_pending.NotPending as error:
            raise ApiError(HTTPStatus.NOT_FOUND, "Đã hết hạn hoàn tác — bạn khôi phục sách từ Thùng rác Windows.") from error
        except trash_pending.Occupied as error:
            raise ApiError(HTTPStatus.CONFLICT, "Trùng tên trong bộ — bạn dời cuốn mới rồi bấm Hoàn tác ngay để khôi phục.") from error
        except OSError as error:
            raise ApiError(HTTPStatus.CONFLICT, f"Không khôi phục được - có thể thư mục đích đang mở. ({error})") from error
        path = Path(meta["original"])
        result: dict[str, Any] = {"ok": True, "title": path.name, "renamed": bool(meta.get("renamedFrom")), "wasQueued": bool(meta.get("queued"))}
        if meta.get("renamedFrom") and meta.get("occupantIsNewer"):
            # Chỉ khi cuốn đang ở đường gốc ra đời sau lần xoá này: cuốn cũ hơn vừa hoàn tác về chỗ của nó giữ dữ liệu của nó.
            old, new = book_id(Path(meta["renamedFrom"])), book_id(path)
            if self._adopt_restored_id(old, new):
                result |= {"oldId": old, "newId": new}  # giao diện chuyển theo những gì nó nhớ theo mã sách
            else:
                result["dataLeft"] = True
        if meta["kind"] == "project" and path.parent.resolve() != root:
            self.preferences.add_recent(path)  # dự án mở từ nơi khác thư viện: hiện lại qua "gần đây"
        return result

    def _in_series(self, meta: dict[str, Any], item: Path) -> bool:
        """Dự án đang chờ hoàn tác (`item`) có nằm trong một chuỗi phần: nó nối tiếp một phần trước, hay một dự án của thư viện nối tiếp đường gốc của nó."""
        if meta.get("kind") != "project":
            return False
        if continuation.previous_path(item) is not None:
            return True
        original = Path(meta["original"])
        return any(continuation.previous_path(project) == original for project in self.library.projects())

    def _adopt_restored_id(self, old: str, new: str) -> bool:
        """Cuốn vừa hoàn tác về tên anh em: dữ liệu nghe và lượt xuất dở theo mã cũ (đường gốc) sang mã mới. False khi dữ liệu nghe không
        chuyển được (file đang bị giữ...): thư mục đã về và mã hoàn tác đã dùng, nên vẫn là hoàn tác xong - không văng thành lỗi mà bấm lại
        chỉ gặp "hết thời gian". Hồ sơ nghe (chỗ nghe) chuyển trước chỗ nghe kiểu cũ: hỏng giữa chừng thì phần chính đã đi."""
        try:
            self._rename_book_ids({old: new}, ".pre-undo.bak", fresh_backup=True)
        except Exception:  # noqa: BLE001 - cuốn đã về rồi; dữ liệu ở lại mã cũ, ghi lại để biết
            log.exception("Hoàn tác về tên anh em: không chuyển được dữ liệu nghe từ mã %s sang %s - cuốn đang ở đường gốc còn giữ nó", old, new)
            return False
        work = listen_export.work_folder(self.export_work_dir, old)
        if work.is_dir():
            try:
                os.replace(work, listen_export.work_folder(self.export_work_dir, new))
            except OSError:
                pass  # thư mục đích đã có / đang mở: lượt xuất làm lại từ đầu, không mất gì của sách
        return True

    def remove_imported(self, value: str, *, undo: bool = False) -> dict[str, Any]:
        """Bỏ một cuốn NHẬP TỪ FILE `.abook` khỏi thư viện: thư mục đã giải nén vào Thùng rác. File `.abook` gốc không bị
        đụng - mở lại là nhập lại. Dự án của Studio xoá trong Studio; sách của máy khác thôi hiện khi gỡ máy ấy."""
        from .remote_books import REMOTE_FOLDER

        self._mutating()
        path = self._listenable(value).resolve()
        root = self.library.root.resolve()
        if store.is_project(path):
            raise ApiError(HTTPStatus.CONFLICT, "Đây là dự án của Studio - xoá ở trang dự án trong Studio (nút …)")
        if path.parent.parent == (root / REMOTE_FOLDER).resolve():
            raise ApiError(HTTPStatus.CONFLICT,
                           "Sách ở máy khác — bạn gỡ máy ấy trong Cài đặt → Máy tính khác để ẩn sách.")
        if path.parent != (root / packages.IMPORTED_FOLDER).resolve() or not packages.is_package(path):
            raise ApiError(HTTPStatus.CONFLICT, "Cuốn này không phải sách đã nhập từ file")
        gone = book_id(path)
        token = self._discard(path, "imported", undo=undo, queued=False,
                              failure="Chưa đưa vào Thùng rác — bạn dừng nghe rồi thử lại. ({error})")
        # Chương đã ghép của lượt xuất sách nói bỏ dở đi theo sách - nhưng chỉ khi sách đã vào Thùng rác: còn "Hoàn tác" thì giữ (hoàn tác xong
        # xuất tiếp không phải đọc lại); hết hạn mà không hoàn tác thì lượt dọn lúc mở app (`sweep_work`, sách không còn) xoá.
        if token is None and gone not in self._listen_exporting():
            listen_export.remove_work(self.export_work_dir, gone)
        return {"ok": True, **({"undo": token} if token else {})}

    def _listen_exporting(self) -> set[str]:
        """Mã các sách đang có lượt "Xuất sách nói" chạy: thư mục làm việc của chúng không bị dọn."""
        return {book_id(Path(key)) for key, _state in self.listen_exports.running()}

    def _ollama_base(self) -> str:
        """Địa chỉ Ollama mà dây chuyền gọi: Ollama riêng của Studio (app đóng gói) hay Ollama của máy (chạy từ mã nguồn)."""
        from ..config import build_settings

        if self.studio is not None:
            return str((self.studio.settings_overrides().get("analysis") or {}).get("base_url"))
        return str(build_settings()["analysis"].get("base_url", ""))

    def analysis_models(self) -> dict[str, Any]:
        """Model đọc hiểu truyện chọn được cho MỘT cuốn (trình tạo sách): các model có trong Ollama mà dây chuyền sẽ gọi -
        Ollama riêng của Studio trong app đóng gói, Ollama của máy khi chạy từ mã nguồn - cùng model mặc định của app. Hỏi
        HTTP /api/tags (không gọi CLI `ollama`: khi máy chủ tắt nó tự mở app khay); Ollama tắt thì danh sách rỗng."""
        import urllib.request

        from ..config import build_settings
        from .studio_setup import analyzer_supports_critic

        analysis = build_settings()["analysis"]
        default = str(analysis.get("model", ""))
        base = self._ollama_base()
        models: list[dict[str, Any]] = []
        reachable = True
        try:
            with urllib.request.urlopen(f"{base.rstrip('/')}/api/tags", timeout=3) as reply:
                data = json.loads(reply.read().decode("utf-8"))
        except (OSError, ValueError):
            data, reachable = {}, False
        for item in data.get("models", []) if isinstance(data, dict) else []:
            name = str(item.get("name", ""))
            details = item.get("details") if isinstance(item.get("details"), dict) else {}
            if not name or "embed" in name.casefold() or "bert" in str(details.get("family", "")).casefold():
                continue
            models.append({"name": name, "size": int(item.get("size") or 0),
                           "director_critic_supported": analyzer_supports_critic(name),
                           "parameters": str(details.get("parameter_size", "")),
                           "quantization": str(details.get("quantization_level", ""))})
        bare = lambda name: name[:-len(":latest")] if name.endswith(":latest") else name  # noqa: E731
        models.sort(key=lambda model: (bare(model["name"]) != bare(default), model["name"].casefold()))
        return {"default": default, "models": models, "reachable": reachable,
                "default_director_critic_supported": analyzer_supports_critic(default)}

    def _analysis_overrides(self, chosen: str) -> dict[str, Any] | None:
        """Cài đặt riêng của cuốn mới: Ollama riêng của Studio (app đóng gói) và model đọc hiểu người dùng chọn (nếu khác
        mặc định) - model ấy phải có trong Ollama, không thì dây chuyền hỏng ngay bước đầu."""
        overrides = dict(self.studio.settings_overrides()) if self.studio is not None else {}
        chosen = chosen.strip()
        if chosen:
            listed = self.analysis_models()
            names = {model["name"] for model in listed["models"]}
            if chosen != listed["default"] and chosen not in names:
                raise ApiError(HTTPStatus.BAD_REQUEST, f"Model “{chosen}” không có trong Ollama của máy này")
            overrides["analysis"] = {**(overrides.get("analysis") or {}), "model": chosen}
        return overrides or None

    def _create_book(self, body: dict[str, Any], paths: list[str], title: str,
                     first_person_chapters: dict[str, str] | None, *, overrides: dict[str, Any] | None = None,
                     reuse_project: Path | None = None, in_order: bool = False) -> Path:
        """Tạo một dự án từ các lựa chọn của trình tạo sách - dùng chung cho sách thường và từng tập của "Tạo nhiều tập".
        `overrides`: cài đặt riêng đã kiểm sẵn (`_analysis_overrides`) - không có thì kiểm ở đây."""
        self.require_library_root()
        root = actions.create_book(
            self.library.root, paths, title, str(body.get("profile", "high_quality")),
            str(body.get("narrator", "")), str(body.get("firstPerson", "")),
            settings_overrides=overrides if overrides is not None else self._analysis_overrides(str(body.get("analysisModel", "") or "")),
            first_person_chapters=first_person_chapters,
            first_person_gender=str(body.get("firstPersonGender") or "").strip(),
            teller_mode=body.get("tellerMode") is True,
            drop_credit_lines=body["dropCreditLines"] if isinstance(body.get("dropCreditLines"), bool) else None,
            drop_tail_credit_lines=body["dropTailCreditLines"] if isinstance(body.get("dropTailCreditLines"), bool) else None,
            reuse_project=reuse_project,
            in_order=in_order,
        )
        if body.get("precastWait") is True:
            precast.set_wait(root, True)  # "Chờ tôi duyệt trước khi thu" chọn ngay lúc tạo (mỗi tập của "Tạo nhiều tập")
        self.preferences.add_recent(root)
        return root

    def _apply_shared_readings(self, root: Path, paths: list[str]) -> list[str]:
        """Cách đọc dùng chung: mục nào có trong truyện thì sách mới nhận luôn, như người dùng sửa từng tên (trước khi chạy -
        chưa có câu nào phải thu lại)."""
        return shared_readings.apply(root, shared_readings.present(self.shared_readings.entries(),
                                                                   shared_readings.file_texts(paths)))

    def _queue_position(self, root: Path) -> int:
        with self._queue_lock:
            return self.queue.index(book_id(root)) + 1 if book_id(root) in self.queue else 0

    @staticmethod
    def _first_person_chapters(body: dict[str, Any]) -> dict[str, str] | None:
        chapters = body.get("firstPersonChapters")
        return {str(key): str(value) for key, value in chapters.items()} if isinstance(chapters, dict) else None

    def create(self, body: dict[str, Any]) -> dict[str, Any]:
        self._mutating()
        paths = [str(item) for item in body.get("paths", [])]
        # Everything a volume split needs is checked BEFORE anything is created or moved to the Trash: a refusal later would
        # leave a half-made book behind (soát 0.4.173 B5/B6).
        volume_labels: list[str] = []
        try:
            split = volumes.split_paths(paths, body.get("volumeStarts"))
            in_order = len(split) > 1
            if in_order:
                # Cuts count chapters in the order the reader saw (folder by folder); the book keeps exactly that order
                # (actions.create_book `in_order`). An entry that is not exactly one chapter would make the cut ambiguous.
                actions.chapters_in_order(paths)
                volume_labels = volumes.check_labels(body.get("volumeLabels"), len(split))
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        # "Làm tiếp cuốn này": phần mới gieo từ phần trước (continuation.py) - tìm phần trước TRƯỚC khi tạo, để id sai
        # không để lại một dự án mồ côi.
        previous = self._book(str(body["seedFrom"])) if body.get("seedFrom") else None
        # "Sửa thiết lập" của sách chưa bắt đầu: cuốn cũ được thay - kiểm TRƯỚC khi tạo, như phần trước ở trên.
        replaces = str(body.get("replaces") or "")
        replaced = self._book(replaces) if replaces else None
        if replaced is not None and (self.runner.running(replaced) or self.jobs.starting(replaced)
                                     or not store.can_redo(replaced)):
            raise ApiError(HTTPStatus.CONFLICT, "Sách đã bắt đầu chạy — bạn tạo sách mới hoặc chọn “Làm tiếp cuốn này”.")
        kept_covers: dict[str, bytes] = {}
        held: str | None = None  # mã hoàn tác của bản dở đang nằm chờ (khôi phục nếu việc tạo cuốn mới hỏng)
        # Kiểm điều kiện của cuốn mới (model phân tích có trong Ollama...) TRƯỚC khi đụng tới bản cũ: lỗi ở đây không được
        # làm bản dở biến khỏi Studio (soát a88 V3).
        overrides = self._analysis_overrides(str(body.get("analysisModel", "") or ""))
        redo_sources = None
        redo_hint = None
        try:
            if replaced is not None and not store.not_started(replaced):
                # The selected sources may live inside the draft being moved.
                # Copy them before holding it; failure still restores the draft.
                redo_sources = tempfile.TemporaryDirectory(prefix="abook-redo-")
                copied = []
                for index, source in enumerate(actions.chapters_in_order(paths) if in_order else actions.input_files(paths)):
                    destination = Path(redo_sources.name) / str(index) / source.name
                    destination.parent.mkdir(parents=True)
                    shutil.copyfile(source, destination)
                    copied.append(str(destination))
                paths = copied
                hint = replaced / continuation.SOURCE_HINT_FILE
                if hint.is_file():
                    redo_hint = hint.read_bytes()
                for name in (covers.COVER_FILE, covers.META_FILE):
                    if (replaced / name).is_file():
                        kept_covers[name] = (replaced / name).read_bytes()
                held = self.delete(replaces, undo=True).get("undo")
                replaced = None
            with self._undo_new_books() as made:
                root = self._create_book(body, paths, str(body.get("title", "")), self._first_person_chapters(body),
                                         overrides=overrides, reuse_project=replaced, in_order=in_order)
                made.append(root)
                if in_order:
                    self._organize_split(root, [int(value) for value in body["volumeStarts"]], volume_labels)
        except BaseException:
            if held:
                try:
                    self.undo_trash(held)
                except ApiError:
                    pass  # không khôi phục được (thư mục đích bị chiếm): bản dở vẫn nằm trong chỗ chờ, sau đó vào Thùng rác
            raise
        finally:
            if redo_sources is not None:
                redo_sources.cleanup()
        for name, data in kept_covers.items():
            if not (root / name).exists():
                atomic_write_bytes(root / name, data)
        if redo_hint is not None:
            atomic_write_bytes(root / continuation.SOURCE_HINT_FILE, redo_hint)
        replace_error = ""
        unchanged = replaced is not None and root.resolve() == replaced.resolve()
        if unchanged:
            # Cùng tên, cùng chương, cùng thiết lập: dây chuyền mở lại ĐÚNG cuốn cũ (project.create_or_open_project) - không
            # có gì để thay, và tuyệt đối không bỏ chính nó vào Thùng rác (soát 01-10: lần thử đầu đã làm vậy).
            replaced = None
        if replaced is not None:
            # Bìa đã chọn cho cuốn cũ đi theo; cuốn cũ vào Thùng rác (khôi phục được). Không bỏ được thì cuốn mới vẫn còn,
            # lời báo nói rõ.
            for name in (covers.COVER_FILE, covers.META_FILE):
                if (replaced / name).is_file() and not (root / name).exists():
                    shutil.copy2(replaced / name, root / name)
            try:
                self.delete(replaces)
            except ApiError as error:
                replace_error = error.message
        if previous is not None:
            # Giữa lúc tạo và lúc chạy - sau khi chạy là quá muộn (đổi cách đọc tên làm trôi chữ dưới audio đã có).
            try:
                continuation.seed(previous, root)
            except continuation.ContinuationError as error:
                raise ApiError(HTTPStatus.CONFLICT,
                               f"Đã tạo sách nhưng không mang được gì từ phần trước: {error}") from error
        shared = self._apply_shared_readings(root, [str(path) for path in continuation._input_paths(root)])
        if body.get("start"):
            # Qua hàng đợi như nút "Bắt đầu": cuốn đang chạy thì cuốn mới xếp hàng, không tranh GPU (soát 28-09 - trước
            # đây "Tạo + bắt đầu ngay" chạy song song với cuốn đang sản xuất).
            self.start(book_id(root))
        # Đang có cuốn khác chạy thì cuốn mới vào hàng chờ: lời báo nói đúng thế, không "Đang khởi động" (soát UX a6 01-10).
        queued = self._queue_position(root)
        return {"id": book_id(root), "sharedReadings": shared, "queued": queued,
                **({"replaceError": replace_error} if replace_error else {}),
                **({"unchanged": True} if unchanged else {})}

    @contextlib.contextmanager
    def _undo_new_books(self) -> Iterator[list[Path]]:
        """A book creation of several steps: books appended to the yielded list that did not exist before go to the Trash again
        when a later step fails - a refusal never leaves a half-made book in the library (soát 0.4.173 B5/B6). A book that
        already existed (the same book reopened) is never touched."""
        existing = {path.resolve() for path in self.library.projects()}
        made: list[Path] = []
        try:
            yield made
        except BaseException:
            for root in made:
                if root.resolve() not in existing:
                    try:
                        self.delete(book_id(root))
                    except ApiError:
                        pass
            raise

    @staticmethod
    def _organize_split(root: Path, starts: list[int], labels: list[str]) -> None:
        """Volume boundaries of a split book: chapter N is the N-th chapter of the book (the reading order kept at creation)."""
        from .. import book_volumes
        with contextlib.closing(store.connect(root)) as connection:
            chapter_ids = [row[0] for row in connection.execute("SELECT id FROM chapters ORDER BY chapter_index")]
        if starts[-1] > len(chapter_ids):
            raise ApiError(HTTPStatus.BAD_REQUEST, f"Chỗ cắt chương {starts[-1]} vượt quá số chương ({len(chapter_ids)})")
        # A volume the import already named (Hako / EPUB / TXT headings) keeps its id, title and cover when a cut starts there.
        named = {volume["chapters"][0]["id"]: (volume["id"], volume["number"], volume["title"])
                 for volume in book_volumes.project(root, [{"id": identifier} for identifier in chapter_ids]) if volume["chapters"]}
        definitions, used = [], set()
        for position, (start, end) in enumerate(zip(starts, [*starts[1:], len(chapter_ids) + 1])):
            identifier, number, title = named.get(chapter_ids[start - 1], (None, position + 1, f"Quyển {position + 1}"))
            if position < len(labels) and labels[position]:
                title = labels[position]
            definitions.append({"id": identifier, "number": number, "title": title, "chapters": chapter_ids[start - 1:end - 1]})
            used.add(identifier)
        free = (candidate for candidate in range(1, 1000) if candidate not in used)
        for definition in definitions:
            definition["id"] = definition["id"] or next(free)
        book_volumes.organize(root, definitions)

    def shared_readings_view(self) -> dict[str, Any]:
        return {"entries": self.shared_readings.entries()}

    def put_shared_reading(self, body: dict[str, Any], source: str = "") -> dict[str, Any]:
        surface = _typed_surface(body.get("surface", ""))
        if body.get("remove"):
            return {"removed": self.shared_readings.remove(surface)}
        spoken = _typed(name_rules.spoken, body.get("spokenForm")) if name_rules.clean(body.get("spokenForm")) else ""
        if not surface or not spoken:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu từ hoặc cách đọc")
        try:
            return self.shared_readings.put(surface, spoken, source=source)
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, PRONUNCIATION_PROBLEMS.get(str(error), "Cách đọc này không dùng được")) from error

    def book_shared_readings(self, value: str, *, apply: bool) -> dict[str, Any]:
        """Mục của từ điển chung có trong cuốn này mà cuốn đang đọc khác; `apply` thì ghi chúng thành yêu cầu cách đọc."""
        path = self._book(value)
        waiting = shared_readings.differing(path, self.shared_readings.entries(), shared_readings.book_texts(path))
        if not apply:
            return {"entries": waiting}
        self._mutating()
        try:
            return {"applied": shared_readings.apply(path, waiting)}
        except notices.Unreadable as error:
            raise _overrides_busy() from error

    def _pinned_model(self, plan: dict[str, Any]) -> None:
        """Model đọc hiểu đã ghim của cuốn cũ: bỏ đi nếu là mặc định của app, chuyển sang `analysisModelMissing` nếu Ollama
        không còn model ấy (trình tạo nói ra thay vì hỏng lúc tạo)."""
        if not plan.get("analysisModel"):
            return
        try:
            listed = self.analysis_models()
        except Exception:  # noqa: BLE001 - Ollama tắt: giữ tên, bước tạo sách tự kiểm lại
            return
        if plan["analysisModel"] == listed["default"]:
            plan["analysisModel"] = ""
        elif plan["analysisModel"] not in {model["name"] for model in listed["models"]}:
            plan["analysisModelMissing"], plan["analysisModel"] = plan["analysisModel"], ""

    # ---- nhạc nền ------------------------------------------------------------------------------------------------
    def music_catalog(self) -> music_catalog.MusicCatalog:
        with self._music_lock:
            if self._music_catalog is None:
                self._music_catalog = music_catalog.MusicCatalog(self.music_dir / "catalog",
                                                                 self.remote_config.music_catalogs()[0])
            return self._music_catalog

    def music_view(self, value: str) -> dict[str, Any]:
        """Rãnh nhạc của cuốn + lựa chọn của người dùng. Chưa có thì dựng (cần danh mục: lần đầu cần mạng). Cuốn nhập từ
        file: các mốc nhạc người làm sách đã gắn + phần người nghe đã sửa (`book_edits.music_view`), không dựng gì."""
        path = self._listenable(value)
        if packages.is_package(path):
            return self._with_auto_playlist(value, path, book_edits.music_view(packages.manifest(path), book_edits.load(path)))
        plan = music_plan.read_plan(path)
        error = ""
        if plan is None:
            try:
                plan = self.music_rebuild(value)
            except music_catalog.CatalogError as exc:
                error = str(exc)
        return self._music_payload(path, plan, error)

    def _music_payload(self, path: Path, plan: dict[str, Any] | None, error: str) -> dict[str, Any]:
        overrides = music_plan.read_overrides(path)
        with self._moods_lock:
            moods = dict(self._moods_jobs.get(str(path)) or {"running": False, "error": ""})
        return {"plan": plan, "overrides": overrides, "error": error or self._music_warm_notice_of(path), "taxonomy": self._music_taxonomy(),
                "bannedTracks": self._banned_tracks(overrides["banned"], plan), "moods": moods,
                "download": self.music_export_status(self.music_key(path, "warm"))}

    def _music_warm_notice_of(self, path: Path) -> str:
        """Lời báo của lượt tải sẵn gần nhất của cuốn nếu nó dừng vì mất mạng (còn trong cửa sổ offline), không thì rỗng."""
        with self._music_exports_lock:
            message, when = self._music_warm_notice.get(self.music_key(path, "warm"), ("", 0.0))
        return message if message and self._music_clock() - when < MUSIC_OFFLINE_SECONDS else ""

    def _banned_tracks(self, banned: list[str], plan: dict[str, Any] | None) -> dict[str, dict[str, str]]:
        """Tên các bài đã bỏ ("Bài đã bỏ"): {link: {title, creator}} lấy từ danh mục; mất mạng / bài không còn thì bỏ qua
        (giao diện hiện tên file) - không bao giờ làm hỏng cả màn hình."""
        if not banned:
            return {}
        known = dict((plan or {}).get("tracks") or {})
        try:
            known.update(self._music_lookup(banned))
        except (music_catalog.CatalogError, OSError, ValueError):
            pass
        return {link: {key: known[link][key] for key in ("title", "creator")
                       if isinstance(known[link].get(key), str) and known[link][key]}
                for link in banned if isinstance(known.get(link), dict) and known[link].get("title")}

    def _music_taxonomy(self) -> dict[str, Any]:
        """Bảng phong cách / thể loại / tên 13 cảm xúc từ danh mục (đổi được không cần cập nhật app); mất mạng thì rỗng."""
        try:
            catalog = self.music_catalog()
            taxonomy = catalog.manifest().get("taxonomy")
            if not taxonomy:  # bản đệm từ trước khi danh mục có bảng phân loại: đọc lại một lần
                taxonomy = catalog.manifest(refresh=True).get("taxonomy")
            return dict(taxonomy or {})
        except music_catalog.CatalogError:
            return {}

    def _music_candidates(self, valence: float, arousal: float) -> Iterable[dict[str, Any]]:
        """Ứng viên tự động quanh một không khí: bài danh mục + bài "Nhạc của tôi" đã phân tích (chưa phân tích thì không)."""
        yield from self.music_catalog().near(valence, arousal, radius=1)
        yield from self.my_music.near(valence, arousal, radius=1)

    def _music_lookup(self, links: Iterable[str], project_root: Path | None = None) -> dict[str, dict[str, Any]]:
        """Thông tin các bài: danh mục cho link mạng, kho "Nhạc của tôi" cho link `local:`. Bài `local:` mà kho máy này không có
        (sách mở từ file, bài người làm sách tự nhập) thì lấy bản đã ghi trong rãnh nhạc của cuốn - tên bài không mất."""
        links = list(links)
        remote = [link for link in links if not music_plan.is_local(link)]
        found = self.music_catalog().lookup(remote) if remote else {}
        mine = [link for link in links if music_plan.is_local(link)]
        if mine:
            found.update(self.my_music.lookup(mine))
            lost = [link for link in mine if link not in found]
            kept = ((music_plan.read_plan(project_root) or {}).get("tracks") or {}) if project_root is not None and lost else {}
            found.update({link: kept[link] for link in lost if isinstance(kept.get(link), dict)})
        return found

    # ---- "Nhạc của tôi" (music_local.py) ---------------------------------------------------------------------------------
    def my_music_view(self) -> dict[str, Any]:
        """Danh sách bài đã nhập + có bộ phân tích âm thanh chưa (chưa có thì bài mới nhập ở trạng thái "chưa phân tích") + mô-đun "Phân tích
        nhạc" (tải một lần khi người dùng bấm; giao diện hỏi lại view này mỗi giây trong lúc tải). `stale`: số bài phân tích bằng bản model cũ."""
        return {"tracks": self.my_music.entries(), "analyzer": music_local.analyzer_available(),
                "module": music_module.status() | {"stale": self.my_music.stale_count(), "precise": music_valence.status()}}

    def my_music_precise(self, enabled: bool) -> dict[str, Any]:
        """Người dùng bật / tắt "Đo cảm xúc nhạc chính xác hơn": bật thì tải tháp MuQ (1,27 GB) nếu chưa có rồi đo nền các bài đã nhập; máy không đủ sức
        (dưới 8 GB RAM) hay chưa có "Phân tích nhạc" thì báo rõ, không bật."""
        self._mutating()
        if enabled:
            if not music_local.analyzer_available():
                raise ApiError(HTTPStatus.CONFLICT, "Cần tải Phân tích nhạc trước, rồi mới bật được đo cảm xúc chính xác hơn.")
            try:
                music_valence.enable()
            except ValueError as error:
                raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        else:
            music_valence.disable()
        return self.my_music_view()

    def my_music_module(self) -> dict[str, Any]:
        """Người dùng bấm "Phân tích nhạc": tải (hay cập nhật) mô-đun ở luồng nền rồi trả view. Đã đủ thì không làm gì."""
        self._mutating()
        music_module.start()
        return self.my_music_view()

    def my_music_cancel(self, what: str) -> dict[str, Any]:
        """Người dùng bấm "Huỷ" khi đang tải một mô-đun nhạc (`module`: Phân tích nhạc, `precise`: đo cảm xúc chính xác hơn): dừng
        giữa chừng, `.part` ở lại để lần tải sau làm tiếp. Không có lần tải nào thì không làm gì."""
        self._mutating()
        (music_valence.cancel if what == "precise" else music_module.cancel)()
        return self.my_music_view()

    def _music_module_installed(self) -> None:
        """Sau khi mô-đun tải/cập nhật xong: phân tích nốt bài CHƯA phân tích và đo độ to bù. Bài đã có kết quả của bản cũ KHÔNG bị phân tích
        lại (kết quả cũ vẫn dùng được) - người dùng bấm "Phân tích lại"."""
        try:
            self.my_music.measure_missing()
            self.my_music.analyze_pending()
            music_valence.kick()
        except Exception:  # noqa: BLE001 - việc bù không được làm hỏng mô-đun vừa tải xong
            pass

    def my_music_import(self, paths: list[str]) -> dict[str, Any]:
        """Nhập các file nhạc (đường dẫn trên máy này, từ hộp chọn file). Từng file một: file hỏng không làm hỏng cả lượt - kết
        quả nói rõ file nào đã nhập, file nào đã có sẵn trong kho, file nào không nhập được và vì sao. Không cần mô-đun "Phân tích nhạc":
        chưa có thì bài ở "chưa phân tích" và chưa có độ to đo (mức mặc định)."""
        self._mutating()
        added: list[dict[str, Any]] = []
        existing: list[dict[str, Any]] = []
        failed: list[str] = []
        for raw in paths[:MY_MUSIC_IMPORT_LIMIT]:
            try:
                if not isinstance(raw, str) or not Path(raw).is_absolute():
                    raise music_local.MusicImportError("Đường dẫn file không hợp lệ.")
                track, duplicate = self.my_music.import_file(Path(raw))
            except music_local.MusicImportError as exc:
                failed.append(str(exc))
                continue
            (existing if duplicate else added).append(track)
        if added:
            music_valence.kick()  # số của đầu trò đã ghi rồi; V hợp (nếu người dùng bật) ghi đè sau ở luồng nền
        return {"added": added, "existing": existing, "failed": failed, **self.my_music_view()}

    def my_music_remove(self, digest: str) -> dict[str, Any]:
        self._mutating()
        if not self.my_music.remove(digest):
            raise ApiError(HTTPStatus.NOT_FOUND, "Bài này không còn trong Nhạc của tôi")
        return self.my_music_view()

    def my_music_auto(self, digest: str, auto: str | None) -> dict[str, Any]:
        """Công tắc tự chọn của một bài: "on" (cho máy tự chọn dù có vẻ có lời), "off" (không bao giờ tự chọn), None (mặc định). Chỉ là khoá của bài trên máy này."""
        self._mutating()
        if not self.my_music.set_auto(digest, auto):
            raise ApiError(HTTPStatus.NOT_FOUND, "Bài này không còn trong Nhạc của tôi")
        return self.my_music_view()

    def my_music_analyze(self) -> dict[str, Any]:
        """Phân tích các bài chưa phân tích (khi bộ phân tích đã có); chưa có thì nói rõ, không bịa."""
        self._mutating()
        if not music_local.analyzer_available():
            raise ApiError(HTTPStatus.CONFLICT, "Chưa có bộ phân tích nhạc; bạn vẫn chọn bài thủ công được.")
        analysed = self.my_music.analyze_pending()
        music_valence.kick()
        return {"analysed": analysed, **self.my_music_view()}

    def my_music_reanalyse(self) -> dict[str, Any]:
        """Người dùng bấm "Phân tích lại N bài bằng bản mới" sau khi cập nhật mô-đun: ở luồng nền, không bao giờ tự chạy."""
        self._mutating()
        if not music_local.analyzer_available():
            raise ApiError(HTTPStatus.CONFLICT, "Chưa có bộ phân tích nhạc; bạn vẫn chọn bài thủ công được.")
        music_module.run_job(lambda: (self.my_music.reanalyse(), music_valence.kick()))
        return self.my_music_view()

    def my_music_precise_remove(self) -> dict[str, Any]:
        """Người dùng bấm "Xoá file (1,27 GB)" khi đã tắt tuỳ chọn: xoá file MuQ của gói nhạc, giữ nguyên phần còn lại."""
        self._mutating()
        try:
            music_valence.remove_files()
        except ValueError as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        return self.my_music_view()

    def my_music_file(self, digest: str) -> Path:
        """File bài của người dùng cho "Nghe thử" trên máy này (không qua Studio từ xa - đường theo sách lo phần phát)."""
        path = self.my_music.file(music_plan.LOCAL_PREFIX + digest)
        if path is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Không thấy bài này trong Nhạc của tôi")
        return path

    def music_rebuild(self, value: str, *, keep_scenes: bool = False, edited: set[str] | None = None,
                      warm_all: bool = False) -> dict[str, Any]:
        """Dựng lại rãnh nhạc. `keep_scenes`: chọn lại bài trên các đoạn plan hiện có (người dùng sửa một đoạn - không
        chia lại cả cuốn); mặc định chia lại đoạn ("Chọn lại nhạc", lần dựng đầu). `edited` (cần `keep_scenes`): các đoạn
        vừa bị sửa - khác None thì mọi đoạn KHÁC giữ bài cũ (trừ bài đã bị bỏ); None thì chọn lại tất cả. Tải sẵn: dựng cả
        cuốn (hay `warm_all` - vừa bật nhạc) thì mọi bài; sửa vài đoạn thì chỉ bài của đoạn đổi bài (soát UX a23: "Đổi bài"
        một đoạn tải lại cả cuốn)."""
        path = self._book(value)
        # "Chọn lại nhạc" = muốn dữ liệu mới nhất: đọc lại mục lục (nhỏ) thay vì bản đệm 24 giờ. Sửa một đoạn (ghim, im lặng,
        # bỏ bài) thì dùng bản đệm - mỗi lần bấm không chờ mạng.
        manifest = self.music_catalog().manifest(refresh=edited is None)
        previous = music_plan.read_plan(path) if keep_scenes else None
        plan = self._music_build(value, path, manifest, previous, edited, guard=True)
        with self._music_exports_lock:
            self._music_warm_notice.pop(self.music_key(path, "warm"), None)  # dựng lại được: lời báo cũ hết giá trị
        scenes: set[str] | None = None
        if edited is not None and not warm_all:
            before = {scene.get("key"): scene.get("link") for scene in (previous or {}).get("scenes") or []}
            scenes = {scene["key"] for scene in plan.get("scenes") or [] if before.get(scene.get("key")) != scene.get("link")}
        self._warm_music(plan, value, scenes)
        return plan

    def _music_build(self, value: str, path: Path, manifest: dict[str, Any], previous: dict[str, Any] | None,
                     edited: set[str] | None, *, guard: bool = False) -> dict[str, Any]:
        """Dựng + lưu rãnh nhạc, chỉ chọn bài dùng được TRÊN MÁY NÀY (`music_track_available`). `guard`: người dùng vừa bấm
        dựng lại - nếu plan mới mất nhạc CHỈ vì nguồn nhạc đang hỏng mạng (cùng cách chọn mà bỏ qua mạng thì còn nhạc) thì không ghi
        gì, giữ plan cũ và báo (`MusicOffline`), thay vì ghi một plan trống im lặng."""
        def build(available: Callable[[str], bool]) -> dict[str, Any]:
            return music_plan.build(path, self._music_candidates, lambda links: self._music_lookup(links, path),
                                    catalog_revision=str(manifest.get("revision") or ""), book_key=value,
                                    taxonomy=manifest.get("taxonomy"),
                                    scenes=music_plan.scenes_of(previous),
                                    keep=music_plan.kept_tracks(previous, edited) if edited is not None else None,
                                    kept_siblings=music_plan.kept_siblings(previous, edited) if edited is not None else None,
                                    available=available, persist=False)

        def linked(plan: dict[str, Any]) -> int:
            return sum(1 for scene in plan.get("scenes") or [] if scene.get("link"))

        def sized(**network: bool) -> dict[str, Any]:
            # Cỡ ĐÃ BIẾT khi xếp hạng, rồi tra cỡ các bài đã chọn một lượt (như plan theo cảnh): danh mục lạnh, tra từng ứng viên mất cả phút (soát UX a60).
            available = functools.partial(self.music_track_available, sizes=False, **network)
            return music_nnscene.sized_plan(lambda: build(available), lambda plan: music_nnscene.chosen_links(plan.get("scenes") or []),
                                            self.music_verify_sizes)

        plan = sized()
        if guard and self._music_degraded():
            wanted = sized(network=False)
            if linked(wanted) > linked(plan):
                raise MusicOffline(MUSIC_OFFLINE_MESSAGE)
        music_plan.save_plan(path, plan)
        return plan

    def music_update(self, value: str, body: dict[str, Any]) -> dict[str, Any]:
        """Người dùng sửa (bật/tắt, phong cách, âm lượng, ghim, im lặng, bỏ bài): lưu lựa chọn rồi dựng lại rãnh nhạc.
        Mất mạng thì lựa chọn vẫn được lưu, rãnh nhạc dựng lại lần sau."""
        self._mutating()
        path = self._editable(value)
        if packages.is_package(path):
            extra = set(body) - {"enabled", "levelDb", "silence", "pins", "playlist"}
            if extra:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Sách đóng gói chỉ đổi được bật/tắt, mức nhạc, đoạn im, bài và danh sách nhạc.")
            return self._with_auto_playlist(value, path, book_edits.set_music(path, body, self._my_track, self._my_mine))
        music_plan.write_overrides(path, body)
        if music_plan.read_plan(path) is None:
            return self.music_view(value)
        # Sửa một đoạn / một bài (ghim, im lặng, bỏ bài, bật/tắt, mức nhạc): các đoạn khác giữ bài cũ - chỉ đoạn vừa sửa
        # và đoạn đang dùng bài vừa bỏ mới chọn lại. Đổi thể loại / phong cách là đổi gu của cả cuốn: chọn lại tất cả.
        retaste = "genre" in body or "family" in body
        edited = None if retaste else {str(key) for part in ("pins", "silence") for key in (body.get(part) or {})}
        return self._music_after_change(value, edited, warm_all=body.get("enabled") is True)

    def _music_after_change(self, value: str, edited: set[str] | None = None, *, warm_all: bool = False) -> dict[str, Any]:
        path = self._book(value)
        error = ""
        try:
            self.music_rebuild(value, keep_scenes=True, edited=edited, warm_all=warm_all)
        except music_catalog.CatalogError as exc:
            error = str(exc)
        return self._music_payload(path, music_plan.read_plan(path), error)

    # ---- đọc không khí cả đoạn bằng AI (music_moods.py): model tuỳ chọn, người dùng bấm mới tải ----------------------------
    def music_moods_model(self) -> dict[str, Any]:
        """Model đọc không khí đã tải chưa. App đóng gói: Ollama riêng của Studio (tải được từ đây). Chạy từ mã nguồn: Ollama
        của máy - chỉ xem có chưa, người dùng tự kéo model (`downloadable` false)."""
        if self.studio is not None:
            return {**self.studio.optional_status(music_moods.MODEL), "downloadable": True}
        return {"installed": music_moods.model_digest(self._ollama_base()) is not None, "downloading": False,
                "progress": None, "error": None, "downloadable": False}

    def music_moods_model_download(self) -> dict[str, Any]:
        self._mutating()
        if self.studio is None:
            raise ApiError(HTTPStatus.CONFLICT, f"Bản chạy từ mã nguồn dùng Ollama của máy: kéo model {music_moods.MODEL} ở đó")
        try:
            return {**self.studio.pull_optional(music_moods.MODEL), "downloadable": True}
        except Exception as exc:  # noqa: BLE001 - SetupError: Studio chưa cài / đang cài
            raise ApiError(HTTPStatus.CONFLICT, str(exc)) from exc

    def music_moods_compute(self, value: str) -> dict[str, Any]:
        """Người dùng bấm "Tính lại cảm xúc nhạc": chia cảnh bằng LLM (`music_bounds.compute`) rồi `music_moods.compute` (model đọc không khí đã tải), rồi dựng lại rãnh nhạc
        (chia lại đoạn, học sinh NN-lite đóng sẵn trong app) ở luồng nền. Không chạy khi cuốn đang có dây chuyền (hai việc giành GPU) hay máy chưa tải model đọc."""
        self._mutating()
        path = self._editable(value)
        if packages.is_package(path):
            raise ApiError(HTTPStatus.CONFLICT, "Sách mở từ file đã mang sẵn nhạc của người làm sách - không tính lại ở đây")
        if self.runner.running(path) or self.jobs.starting(path):
            raise ApiError(HTTPStatus.CONFLICT, "Cuốn này đang được làm - đợi xong rồi hãy tính lại cảm xúc nhạc")
        base = self._ollama_base()
        if self.studio is not None:
            try:
                self.studio.ensure_ollama()  # Ollama riêng của Studio tự bật nếu đang tắt
            except Exception as exc:  # noqa: BLE001 - SetupError / OSError
                raise ApiError(HTTPStatus.CONFLICT, f"Không bật được Ollama của Studio: {exc}") from exc
        if music_moods.model_digest(base) is None:
            raise ApiError(HTTPStatus.CONFLICT, "Chưa tải model đọc không khí - bấm Tải trước")
        with self._moods_lock:
            if not (self._moods_jobs.get(str(path)) or {}).get("running"):
                self._moods_jobs[str(path)] = {"running": True, "error": ""}
                threading.Thread(target=self._moods_run, args=(value, path, base), name="music-moods", daemon=True).start()
        return self._music_payload(path, music_plan.read_plan(path), "")

    def _moods_run(self, value: str, path: Path, base: str) -> None:
        error = ""
        try:
            failure: Exception | None = None
            if music_moods.model_digest(base) is not None:
                for step in (music_bounds, music_moods):  # chia cảnh TRƯỚC: không khí đọc đúng các đoạn đã chia
                    try:
                        step.compute(path, base)
                    except Exception as exc:  # noqa: BLE001 - lỗi không chặn việc sau; báo sau khi đã dựng lại
                        failure = failure or exc
            self.music_rebuild(value)
            if failure is not None:
                raise failure
        except Exception as exc:  # noqa: BLE001 - việc nền: lỗi hiện ở tab Nhạc, không làm sập máy chủ
            error = str(getattr(exc, "message", None) or exc)
        finally:
            music_moods.release(base)
            with self._moods_lock:
                self._moods_jobs[str(path)] = {"running": False, "error": error}

    def _music_ranked(self, path: Path, scene_key: str, *, limit: int, exclude: Iterable[str] = (),
                      available: Callable[[str], bool] | None = None,
                      book_key: str | None = None, pool: str = "all") -> list[dict[str, Any]] | None:
        """Bài hợp nhất cho MỘT đoạn của plan (music_select.rank): cùng điểm và bộ lọc với lúc máy chọn, tôn trọng phong cách
        / thế giới của cuốn và bài đã bỏ. None = plan không có đoạn này. `pool`: "all" (danh mục + Nhạc của tôi đã phân tích,
        như lúc máy chọn), "catalog" hay "mine"."""
        plan = music_plan.read_plan(path)
        scenes = (plan or {}).get("scenes") or []
        index = next((i for i, scene in enumerate(scenes) if scene.get("key") == scene_key), None)
        if index is None:
            return None
        overrides = music_plan.read_overrides(path)
        catalog = self.music_catalog()
        genres = (catalog.manifest().get("taxonomy") or {}).get("genres") or {}
        genre_styles = (genres.get(overrides["genre"]) or {}).get("styles") if overrides["genre"] else None
        recent = music_select.played_links(scenes[:index])
        near = {"all": self._music_candidates, "catalog": lambda v, a: catalog.near(v, a, radius=1),
                "mine": lambda v, a: self.my_music.near(v, a, radius=1)}[pool]
        return music_select.rank(scenes[index], near, book_key=book_key or book_id(path),
                                 family=overrides["family"], banned=overrides["banned"], genre_styles=genre_styles,
                                 recent=recent, exclude=exclude, limit=limit, available=available)

    def _my_track(self, link: str) -> tuple[dict[str, Any], Path] | None:
        """(thông tin, file) của một bài trong "Nhạc của tôi" của máy này, hay None - cho `book_edits.set_music` (đổi bài một mốc của
        sách đóng gói sang bài của người nghe)."""
        info, path = self.my_music.lookup([link]).get(link), self.my_music.file(link)
        return (info, path) if info is not None and path is not None else None

    def _my_mine(self) -> list[tuple[dict[str, Any], Path]]:
        """Mọi bài đang có trong "Nhạc của tôi" của máy này (thông tin, file), cũ trước - cho `book_edits.set_music` khi người nghe chọn danh sách
        "Nhạc của tôi": đúng các bài ấy đi theo sách."""
        return [(info, path) for info in reversed(self.my_music.entries()) if (path := self.my_music.file(info["link"])) is not None]

    def _packaged_alternatives(self, path: Path, scene_key: str) -> dict[str, Any]:
        """"Đổi bài" của sách đóng gói: mốc nhạc người làm sách gắn không có "không khí" để chấm điểm, nên danh mục không đề xuất
        bài nào - chỉ có nhóm "Nhạc của tôi" (mọi bài đã nhập trừ bài đang dùng ở mốc này, bài chưa phân tích đi trước sau bài đã
        phân tích), cùng hình với nhóm của sách có xưởng."""
        view = book_edits.music_view(packages.manifest(path), book_edits.load(path))
        if not any(cue["key"] == scene_key for cue in view["cues"]):
            raise ApiError(HTTPStatus.NOT_FOUND, "Không thấy đoạn nhạc này trong sách.")
        edits = book_edits.load(path)
        current = ((edits.get("music") or {}).get("pins") or {}).get(scene_key) or book_edits.base_links(packages.manifest(path)).get(scene_key)
        items = []
        for track in self.my_music.entries():
            if track["link"] == current:
                continue
            items.append({"link": track["link"], "title": track["title"], "creator": track["creator"], "attribution": "",
                          "duration": track["duration"], "analysed": track["analysed"], "fits": False, **music_local.auto_keys(track)})
        items.sort(key=lambda item: (not item["analysed"], item["title"].lower()))
        return {"key": scene_key, "alternatives": [], "mine": items}

    def music_alternatives(self, value: str, scene_key: str, limit: int = 6) -> dict[str, Any]:
        """"Đổi bài": tối đa `limit` bài khác cho một đoạn, hợp nhất trước - cùng điểm và bộ lọc với lúc máy chọn
        (music_select.rank), tôn trọng phong cách / thế giới của cuốn, bỏ bài đã bỏ, bài đang chọn và bài máy này không lấy được."""
        listenable = self._listenable(value)
        if packages.is_package(listenable):
            return self._packaged_alternatives(listenable, scene_key)
        path = self._book(value)
        plan = music_plan.read_plan(path)
        current = next((scene.get("link") for scene in (plan or {}).get("scenes") or []
                        if scene.get("key") == scene_key), None)
        ranked = self._music_ranked(path, scene_key, limit=limit, exclude=[current] if current else [], book_key=value,
                                    available=self.music_track_available, pool="catalog")
        if ranked is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Không thấy đoạn nhạc này - hãy chọn lại nhạc rồi thử lại.")
        info = self.music_catalog().lookup([track["link"] for track in ranked]) if ranked else {}
        items = []
        for track in ranked:
            known = {**track, **info.get(track["link"], {})}
            item = {"link": track["link"], "title": known.get("title") or "", "creator": known.get("creator") or "",
                    "attribution": known.get("attribution") or "", "score": track["score"]}
            if known.get("duration"):
                item["duration"] = known["duration"]
            items.append(item)
        return {"key": scene_key, "alternatives": items, "mine": self._music_mine(path, scene_key, current, value)}

    def _music_mine(self, path: Path, scene_key: str, current: str | None, book_key: str) -> list[dict[str, Any]]:
        """Nhóm "Nhạc của tôi" trong "Đổi bài": MỌI bài người dùng đã nhập (trừ bài đang chọn và bài đã bỏ cho cuốn này) - ghim
        tay được kể cả bài chưa phân tích. Bài hợp không khí đoạn này (qua ngưỡng im lặng) đứng trước, kèm điểm."""
        banned = set(music_plan.read_overrides(path)["banned"])
        fits = {track["link"]: track["score"] for track in self._music_ranked(
            path, scene_key, limit=1_000_000, book_key=book_key, available=self.music_track_available, pool="mine") or []}
        items = []
        for track in self.my_music.entries():
            link = track["link"]
            if link == current or link in banned:
                continue
            item = {"link": link, "title": track["title"], "creator": track["creator"], "attribution": "",
                    "duration": track["duration"], "analysed": track["analysed"], "fits": link in fits, **music_local.auto_keys(track)}
            if link in fits:
                item["score"] = fits[link]
            items.append(item)
        items.sort(key=lambda item: (not item["fits"], not item["analysed"], item.get("score", 0.0), item["title"].lower()))
        return items

    def _music_alternatives(self, path: Path, scene_key: str, exclude: list[str], *, limit: int = 6,
                            available: Callable[[str], bool] | None = None) -> list[dict[str, Any]]:
        """Bài thay thế (kèm thông tin ghi công / độ to) cho một đoạn mà bài đã chọn không dùng được trên máy này; mất danh
        mục hay không có bài nào hợp thì rỗng - chỗ ấy im lặng."""
        try:
            ranked = self._music_ranked(path, scene_key, limit=limit, exclude=exclude, available=available) or []
            info = self._music_lookup([track["link"] for track in ranked]) if ranked else {}
        except (music_catalog.CatalogError, OSError, ValueError):
            return []
        return [{**track, **info.get(track["link"], {})} for track in ranked]

    def music_export_source(self) -> music_plan.TrackSource:
        """Nguồn file nhạc cho gói sách (.abook, .abookproj): lấy / tải bài đã chọn, không được thì bài thay thế dùng được
        trên máy này (music_plan.package)."""
        return music_plan.TrackSource(self.music_track_for_export, lambda root, key, exclude: self._music_alternatives(
            root, key, exclude, available=self.music_track_available))

    @contextlib.contextmanager
    def music_exporting(self, key: str, projects: list[Path],
                        fetching: Callable[[int, int], None] | None = None) -> Iterator[music_plan.TrackSource]:
        """Nguồn nhạc cho MỘT lượt xuất của cuốn `key` (đường dẫn dự án), kèm tiến độ tải ("Đang tải nhạc nền (k/n)…" trong hộp
        Xuất: `music_export_status`; `fetching(đã tải, tổng)` gọi trước mỗi bài phải tải - việc nền M4B ghi vào bản ghi của nó) và huỷ
        (`cancel_music_export`). Huỷ dừng ngay cả bài đang tải (ở khúc kế, `music_track_file`, file `.part` bị xoá); mọi
        file sách chỉ được ghi SAU khi nhạc đã gom xong (bookfile.listening_layer) nên huỷ ở đây không để lại file dở - việc ném
        `export_jobs.Cancelled` để chỗ gọi đổi thành lời báo. Xuất MP3 / M4B hỏi `cancelled()` của việc nền (export_jobs) giữa các bước trộn / ghép."""
        from .export import audio_bytes

        _size, pending = audio_bytes(projects, self.music_track_cached)
        state: dict[str, Any] = {"done": 0, "total": pending, "cancel": threading.Event(), "seen": set()}
        base = self.music_export_source()

        def file(link: str) -> Path | None:
            if state["cancel"].is_set():
                raise export_jobs.Cancelled()
            fresh = self.music_track_cached(link) is None and link not in state["seen"]
            if fresh and fetching is not None:
                fetching(state["done"], max(state["total"], state["done"] + 1))
            path = self.music_track_for_export(link, cancel=state["cancel"])  # = base.file, huỷ được giữa bài (như `_warm_run`)
            if fresh:
                state["seen"].add(link)
                state["done"] += 1
            return path

        with self._music_exports_lock:
            self._music_exports[key] = state
        try:
            yield music_plan.TrackSource(file, base.alternatives)
        finally:
            with self._music_exports_lock:
                if self._music_exports.get(key) is state:
                    del self._music_exports[key]

    @staticmethod
    def music_key(project: Path, kind: str = "bookfile") -> str:
        """Khoá `music_exporting` của MỘT kiểu xuất trên cuốn `project`: `.abook` và `.abookproj` có thể cùng chạy (hai việc nền riêng), mỗi bên
        một khoá nên không ghi đè trạng thái hay huỷ nhầm lượt của nhau. `.abook` giữ khoá cũ (đường dẫn dự án)."""
        return str(project) if kind == "bookfile" else f"{kind}:{project}"

    def music_export_status(self, key: str) -> dict[str, Any]:
        """{active, done, total}: lượt xuất của cuốn `key` đang tải nhạc nền để đóng kèm (bài thứ `done` trong `total` bài chưa có).
        Lượt tải sẵn (`_warm_run`, khoá kind "warm") thêm {doneBytes, totalBytes}: tab Nhạc báo MB."""
        with self._music_exports_lock:
            state = self._music_exports.get(key)
            if state is None or state["cancel"].is_set():  # đã huỷ: luồng tải dừng ở khúc kế, từ giờ không còn "đang tải"
                return {"active": False, "done": 0, "total": 0}
            status = {"active": True, "done": state["done"], "total": max(state["total"], state["done"])}
            if "totalBytes" in state:
                status.update(doneBytes=state["doneBytes"], totalBytes=max(state["totalBytes"], state["doneBytes"]))
            return status

    def cancel_music_export(self, key: str) -> bool:
        with self._music_exports_lock:
            state = self._music_exports.get(key)
        if state is not None:
            state["cancel"].set()
        return state is not None

    def music_sync_source(self) -> music_plan.TrackSource:
        """Nguồn file nhạc cho điện thoại nghe / đồng bộ (webui/sync.py): chỉ bài ĐÃ có trong bộ đệm (không tải trong lượt
        hỏi). Bài của plan mà máy này không dùng được (`music_track_available`) thì thay bằng bài kế dùng được - như
        `_music_playable` ở trình phát máy tính; bài chỉ mới chưa tải xong thì chờ đợt tải sẵn, không thay vội."""
        def alternatives(root: Path, key: str, exclude: list[str]) -> list[dict[str, Any]]:
            if any(self.music_track_available(link) for link in exclude):
                return []
            return self._music_alternatives(root, key, exclude, available=self.music_track_available)
        return music_plan.TrackSource(self.music_track_cached, alternatives)

    def music_cues(self, value: str, chapter_id: int) -> dict[str, Any]:
        """Nhạc của một chương cho trình phát: mốc thời gian + đường lấy file qua máy này (đệm, tua được)."""
        path = self._listenable(value)
        if packages.is_package(path):
            # Cuốn mở từ file `.abook`: nhạc người sản xuất đã gắn nằm sẵn trong gói (bookfile.py, music_plan.package).
            music = packages.edited_manifest(path).get("music")  # đã qua lớp sửa: tắt, mức mới, đoạn im lặng
            cues, level, by_link = music_plan.packaged_playable(music, chapter_id)
            cues = [dict(cue, src=f"/api/books/{quote(value, safe='')}/music/files/{cue['track'].split('/')[1]}") for cue in cues]
            if not cues and self._scene_mode(value, path):
                return self._scene_cues(value, path, chapter_id)
            return {"cues": cues, "levelDb": level, "credits": self._music_credits(cues, by_link)}
        plan = music_plan.read_plan(path)
        if plan is None:
            return {"cues": [], "levelDb": music_plan.DEFAULT_LEVEL_DB, "credits": {}}
        tracks = dict(plan.get("tracks") or {})
        cues = music_plan.chapter_cues(plan, chapter_id, music_plan.chapter_seconds(path, chapter_id))
        cues = [dict(cue, src=self._music_src(value, cue["link"])) for cue in self._music_playable(path, cues, tracks)]
        level = plan.get("levelDb", music_plan.DEFAULT_LEVEL_DB)
        music_plan.apply_gain(cues, level, tracks, self.music_track_cached)
        return {"cues": cues, "levelDb": level, "credits": self._music_credits(cues, tracks)}

    # ---- Kho nhạc: lướt / tìm / lưu cả danh mục (music_library.py) --------------------------------------------------------
    def _music_library_index(self) -> tuple[str, dict[str, dict[str, Any]], dict[str, str]]:
        """(revision, {link: thông tin bài}, {link: tên file trong bộ đệm}) của cả danh mục - dựng một lần mỗi revision."""
        catalog = self.music_catalog()
        revision = str(catalog.manifest().get("revision") or "")
        with self._music_lock:
            if self._music_index is not None and self._music_index[0] == revision:
                return self._music_index
        tracks = catalog.everything()
        names = {link: self._music_file(link).name for link in tracks}
        with self._music_lock:
            self._music_index = (revision, tracks, names)
        return self._music_index

    def _music_downloaded(self, names: dict[str, str]) -> set[str]:
        """Link các bài đã có file trong bộ đệm (một lần liệt kê thư mục, không stat từng bài)."""
        try:
            present = {path.name for path in (self.music_dir / "files").iterdir()}
        except OSError:
            return set()
        return {link for link, name in names.items() if name in present}

    def music_library_meta(self) -> dict[str, Any]:
        """Phần tĩnh của màn Kho nhạc: nhãn tiếng Việt của phong cách / cảm xúc (taxonomy của danh mục) và các danh sách phát."""
        try:
            manifest = self.music_catalog().manifest()
            playlists = self.music_catalog().playlists()
        except music_catalog.CatalogError as exc:
            return {"styles": [], "emotions": [], "playlists": [], "error": str(exc)}
        taxonomy = manifest.get("taxonomy") if isinstance(manifest.get("taxonomy"), dict) else {}
        styles = taxonomy.get("styles") if isinstance(taxonomy.get("styles"), dict) else {}
        emotions = taxonomy.get("emotions") if isinstance(taxonomy.get("emotions"), dict) else {}
        return {"styles": [{"id": key, "label": str(label)} for key, label in styles.items()],
                "emotions": [{"id": key, "label": str(label)} for key, label in emotions.items()],
                "playlists": [{"id": item["id"], "name": item["name"], "count": len(item.get("tracks") or [])} for item in playlists],
                "error": ""}

    def music_library(self, filters: dict[str, Any]) -> dict[str, Any]:
        """Danh sách Kho nhạc theo bộ lọc (music_library.select): dòng thu gọn + đã lưu / đã tải, đếm, MB đã lưu và MB còn phải tải
        của các bài đang hiện ("Tải cả playlist"). Mất mạng: dùng mảnh đã đệm; chưa từng tải danh mục thì `error`."""
        started = time.perf_counter()
        try:
            _revision, tracks, names = self._music_library_index()
            playlists = {item["id"]: list(item.get("tracks") or []) for item in self.music_catalog().playlists()}
        except music_catalog.CatalogError as exc:
            return {"tracks": [], "count": 0, "error": str(exc), "saved": {"count": 0, "bytes": 0}, "missingBytes": 0}
        downloaded = self._music_downloaded(names)
        saved = set(self.music_saved.links())
        links = music_library.select(tracks, filters, playlists, downloaded)
        if filters.get("saved"):  # phần "Đã lưu" của màn Nhạc: bài người dùng lưu, mới lưu trước
            order = {link: index for index, link in enumerate(reversed(self.music_saved.links()))}
            links = sorted((link for link in links if link in order), key=order.__getitem__)
        rows, missing = [], 0
        for link in links:
            item = music_library.row(link, tracks[link])
            item["saved"], item["downloaded"] = link in saved, link in downloaded
            if not item["downloaded"]:
                missing += int(tracks[link].get("bytes") or 0)
            rows.append(item)
        kept = [link for link in saved if link in downloaded]
        return {"tracks": rows, "count": len(rows), "error": "", "missingBytes": missing,
                "saved": {"count": len(kept), "bytes": sum(int(tracks.get(link, {}).get("bytes") or 0) for link in kept)},
                "elapsedMs": round((time.perf_counter() - started) * 1000, 2)}

    def music_library_track(self, link: str, book: str | None = None, scene: str | None = None) -> dict[str, Any]:
        """Sheet chi tiết bài: 13 cảm xúc, bpm, phong cách, giấy phép / ghi công / nguồn, danh sách phát chứa bài, đã lưu / đã tải.
        Mở từ bài đang phát hay "Nhạc trong sách" (`book` + `scene` = khoá đoạn): thêm `why` - cảm xúc máy đọc được ở đoạn ấy
        cạnh cảm xúc bài (music_library.why); sách đóng gói lấy cảm xúc cảnh từ mốc trong gói (`emotions`, music_plan.package).
        Đoạn không có dữ liệu cảm xúc thì không có `why`."""
        try:
            info = self.music_catalog().lookup([link]).get(link)
            playlists = self.music_catalog().playlists()
        except music_catalog.CatalogError as exc:
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, str(exc)) from exc
        if not isinstance(info, dict):
            raise ApiError(HTTPStatus.NOT_FOUND, "Bài này không có trong danh mục nhạc nền")
        out = music_library.detail(link, info, playlists)
        out["saved"] = link in self.music_saved.links()
        out["downloaded"] = self._music_file(link).is_file()
        if book and scene:
            with contextlib.suppress(ApiError, OSError, ValueError):
                path = self._listenable(book)
                if packages.is_package(path):  # khoá mốc (`book_edits.cue_key`), hay tên file bài - khoá đoạn của trình phát web
                    scenes = book_edits.packaged_scenes(packages.edited_manifest(path).get("music"))
                    found = next((item for item in scenes if scene in (item["key"], item["track"])), None)
                else:
                    found = next((item for item in (music_plan.read_plan(path) or {}).get("scenes") or [] if item.get("key") == scene), None)
                reason = music_library.why((found or {}).get("emotions"), info.get("emotions"), music_select.emotion_cosine)
                if reason is not None:
                    out["why"] = reason
        return out

    def music_library_downloads(self) -> dict[str, Any]:
        return self.music_downloads.state()

    def music_library_save(self, links: list[str]) -> dict[str, Any]:
        """"Tải về" / "Lưu": ghim các bài (bộ dọn bộ đệm không xoá) và tải bài chưa có. Chỉ bài có trong danh mục."""
        try:
            _revision, tracks, _names = self._music_library_index()
        except music_catalog.CatalogError as exc:
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, str(exc)) from exc
        wanted = [link for link in links if link in tracks]
        self.music_saved.add(wanted)
        self.music_downloads.enqueue([link for link in wanted if not self._music_file(link).is_file()])
        return self.music_downloads.state()

    def music_library_cancel(self, links: list[str]) -> dict[str, Any]:
        """Stop transfers without deleting a committed track or its saved selection."""
        self.music_downloads.cancel(links)
        with self._music_lock:
            for link in links:
                if link not in self._music_fetching:
                    with contextlib.suppress(OSError):
                        self._music_part(self._music_file(link)).unlink(missing_ok=True)
        return self.music_downloads.state()

    def music_library_unsave(self, links: list[str]) -> dict[str, Any]:
        """Explicitly remove the cached copy after UI confirmation; embedded book sources remain intact."""
        self.music_downloads.cancel(links)
        for link in links:
            with self._music_fetch(link):
                target = self._music_file(link)
                for path in (target, target.with_suffix(music_plan.LUFS_SIDECAR), target.with_suffix(music_plan.MEASURE_SIDECAR)):
                    try:
                        path.unlink(missing_ok=True)
                    except OSError as exc:
                        raise ApiError(HTTPStatus.CONFLICT, "Chưa xoá được bản tải. Bạn hãy dừng nghe rồi thử lại.") from exc
        self.music_saved.remove(links)
        return self.music_downloads.state()

    def music_book_tracks(self, value: str) -> dict[str, Any]:
        """"Nhạc trong sách" của trang sách: MỌI bài cuốn này dùng, theo thứ tự nghe (gộp trùng, đếm số đoạn), đã lưu / đã tải, MB còn phải tải
        để lưu tất cả. Bài kho nhạc không có (`local:` đóng gói kèm sách hay ghim từ "Nhạc của tôi", link danh mục kho không biết) là dòng
        `bundled`: tên + người sáng tác theo book.json / "Nhạc của tôi", `mood` = cảm xúc cảnh của đoạn đầu tiên dùng bài; không lưu, không tải."""
        path = self._listenable(value)
        scenes: list[dict[str, Any]] = []
        names: dict[str, dict[str, Any]] = {}
        if packages.is_package(path):
            music = packages.edited_manifest(path).get("music")
            scenes = book_edits.packaged_scenes(music)
            names = music_library.track_names(music)
        else:
            scenes = (music_plan.read_plan(path) or {}).get("scenes") or []
        used = music_library.book_tracks(scenes)
        catalog = [item["link"] for item in used if str(item["link"]).startswith("https://")]
        try:
            info = self.music_catalog().lookup(catalog) if catalog else {}
        except music_catalog.CatalogError:
            info = {}
        mine = self.my_music.lookup([item["link"] for item in used if item["link"] not in names and item["link"] not in info])
        moods = {scene.get("key"): music_plan.cue_emotions(scene.get("emotions")) for scene in scenes if isinstance(scene, dict)}
        saved = set(self.music_saved.links())
        rows, missing = [], 0
        for item in used:
            known = info.get(item["link"])
            if not isinstance(known, dict):
                rows.append(music_library.bundled_row(item, names.get(item["link"]) or mine.get(item["link"]) or {}, moods.get(item["scene"])))
                continue
            entry = {**music_library.row(item["link"], known), "scenes": item["scenes"], "scene": item["scene"],
                     "saved": item["link"] in saved, "downloaded": self._music_file(item["link"]).is_file()}
            if not entry["downloaded"]:
                missing += int(known.get("bytes") or 0)
            rows.append(entry)
        return {"tracks": rows, "missingBytes": missing,
                "unsaved": [row["link"] for row in rows if not row.get("bundled") and not row["saved"]]}

    # ---- danh sách phát cho sách nghe bằng "Nghe ngay" (music_playlist.py) ---------------------------------------------
    def music_playlists(self) -> dict[str, Any]:
        """Menu "Nhạc nền" của sách chỉ có chữ: các danh sách phát của danh mục + số bài trong "Nhạc của tôi". Chưa tải được
        danh mục (mất mạng lần đầu) thì không có danh sách nào, kèm lý do."""
        error = ""
        try:
            playlists = music_playlist.summaries(self.music_catalog().playlists())
        except music_catalog.CatalogError as exc:
            playlists, error = [], str(exc)
        return {"playlists": playlists, "mine": len(self.my_music.entries()), "error": error, "scene": {}}

    def music_playlist_queue(self, value: str) -> dict[str, Any]:
        """Hàng bài của danh sách phát người nghe đã chọn (`music.playlist` của lớp sửa): [{link, src, duration, gainDb}] theo thứ tự phát,
        kèm ghi công. Chưa chọn gì thì máy theo cảnh (`playlist` "scene", `playlistAuto` true, không bài: mốc nằm ở `music_cues`). Cuốn có
        nhạc của người làm sách (nhạc theo cảnh thắng), đã tắt ("off") hay danh mục không còn danh sách ấy: không bài nào. Bài máy này
        không dùng được (offline chưa có trong bộ đệm, nguồn hỏng) bị bỏ."""
        path = self._listenable(value)
        result: dict[str, Any] = {"playlist": None, "tracks": [], "levelDb": music_plan.DEFAULT_LEVEL_DB, "credits": {}, "error": ""}
        if not packages.is_package(path) or packages.manifest(path).get("music"):
            return result
        changes = book_edits.load(path).get("music") or {}
        choice = changes.get("playlist")
        if self._scene_mode(value, path):  # nhạc theo cảnh: không có hàng bài, trình phát lấy mốc từng chương (`music_cues`)
            return {**result, "playlist": music_playlist.SCENE, "levelDb": float(changes.get("levelDb", music_plan.DEFAULT_LEVEL_DB)),
                    **({"playlistAuto": True} if not choice else {})}
        if not choice or choice == music_playlist.OFF:  # chưa chọn gì mà không theo cảnh = "Tự chọn nhạc nền" đã tắt: không nhạc
            return result
        level = float(changes.get("levelDb", music_plan.DEFAULT_LEVEL_DB))
        result.update(playlist=choice, levelDb=level)
        if choice == music_playlist.MINE and changes.get("mine"):
            # Sách mang theo đúng các bài người nghe đã chọn (file nằm trong sách): phát bản của cuốn, không giải lại từ kho của máy này.
            carried = changes.get("tracks") or {}
            info = {}
            for sha in changes["mine"]:
                entry = carried.get(sha) or {}
                if (path / "music" / f"{sha}.{entry.get('ext')}").is_file():
                    info[music_plan.LOCAL_PREFIX + sha] = {"link": music_plan.LOCAL_PREFIX + sha, "title": entry.get("title", ""),
                                                           "creator": entry.get("creator", ""), "source": "local",
                                                           **{key: entry[key] for key in ("duration", "lufs") if key in entry}}
            links = list(info)
            tracks = music_playlist.queue(links, info)
            music_plan.apply_gain(tracks, level, info, lambda link: path / "music" / f"{music_plan.local_hash(link)}.{carried[music_plan.local_hash(link)]['ext']}")
            for track in tracks:
                sha = music_plan.local_hash(track["link"])
                track["src"] = f"/api/books/{quote(value, safe='')}/music/files/{sha}.{carried[sha]['ext']}"
            return {**result, "tracks": tracks, "credits": self._music_credits(tracks, info)}
        if choice == music_playlist.MINE:
            info = {entry["link"]: entry for entry in reversed(self.my_music.entries())}  # cũ trước: bài mới nhập nối vào cuối
            links = list(info)
        else:
            try:
                catalog = self.music_catalog()
                links = music_playlist.links_of(catalog.playlists(), choice)
                info = catalog.lookup(links) if links else {}
            except music_catalog.CatalogError as exc:
                return {**result, "error": str(exc)}
        tracks = music_playlist.queue(links, info, self.music_track_available)
        music_plan.apply_gain(tracks, level, info, self.music_track_cached)
        for track in tracks:
            digest = music_plan.local_hash(track["link"])
            track["src"] = (f"/api/music/local/{digest}/file" if digest is not None
                            else "/api/music/track?link=" + quote(track["link"], safe=""))
        return {**result, "tracks": tracks, "credits": self._music_credits(tracks, info)}

    def _with_auto_playlist(self, value: str, path: Path, view: dict[str, Any]) -> dict[str, Any]:
        """Màn "Nhạc nền" của sách đóng gói + danh sách máy chọn: sách chưa có lựa chọn nào (`playlist` không có khoá) và không có nhạc của
        người làm sách thì `playlist` là mã máy chọn, kèm `playlistAuto` true. Đã chọn (kể cả "off") thì giữ nguyên."""
        if "playlist" not in view and not packages.manifest(path).get("music"):
            if self._scene_mode(value, path):
                view.update(playlist=music_playlist.SCENE, playlistAuto=True)
            elif not self.preferences.get().get("autoMusic", True) and packages.text_book(packages.manifest(path)):
                view["autoOff"] = True  # cuốn chưa chọn nhạc và người dùng đã tắt "máy tự chọn" trong Cài đặt: nút nói đúng là chưa có nhạc
        return view

    def _scene_mode(self, value: str, path: Path) -> bool:
        """Sách CHỈ CÓ CHỮ không mang nhạc của người làm sách đang theo "Theo cảnh (máy tự dựng)" (music_nnscene.py): người nghe đã chọn nó
        (`music.playlist` = "scene"), hay chưa chọn gì ("Để máy chọn") và "Tự chọn nhạc nền" trong Cài đặt còn bật - đó là mặc định.
        Đã chọn danh sách khác, "Nhạc của tôi" hay tắt thì không (luật cũ giữ nguyên)."""
        if not packages.is_package(path):
            return False
        book = packages.manifest(path)
        if book.get("music") or not packages.text_book(book):
            return False
        choice = (book_edits.load(path).get("music") or {}).get("playlist")
        if choice:
            return choice == music_playlist.SCENE
        return bool(self.preferences.get().get("autoMusic", True))

    def _scene_book(self, value: str, path: Path, manifest: dict[str, Any]) -> music_nnscene.SceneBook:
        """Plan nhạc theo cảnh của cuốn: thư mục đệm theo mã sách, khoá = bản chữ của sách + bản danh mục nhạc + học sinh nào dựng (NN-lite theo mã model, hay
        "none" khi model hỏng): model đổi thì các chương chưa nghe dựng lại."""
        tag = music_nnscene.student_tag(music_nnlite.sha())
        key = (str(packages.manifest(path).get("version") or ""), str(manifest.get("revision") or ""), tag)
        cached = self._scene_books.get(value)
        if cached is None or cached[0] != key:
            book = music_nnscene.SceneBook(self.music_dir / "scene" / music_nnscene.scene_dir_name(value),
                                           {"book": key[0], "catalog": key[1], "student": key[2]})
            cached = self._scene_books[value] = (key, book)
        return cached[1]

    def _scene_job(self, value: str, path: Path, chapter_id: int, order: list[int], chapters: dict[int, dict[str, Any]],
                   scene_book: music_nnscene.SceneBook, manifest: dict[str, Any]) -> Callable[[Callable[[], bool]], None]:
        """Việc dựng plan của MỘT chương cho `music_nnscene.Builder`: học sinh NN-lite đóng sẵn trong app (ranh cảnh LB + mức chương LVJ), và chỉ khi model ấy hỏng thì đường N0."""
        lite = None if music_nnlite.model() is None else music_nnlite.student_items

        def sha_of(cid: int) -> str:
            return music_nnscene.text_sha(packages.chapter_text(path, cid) or "", chapters[cid].get("skip"))

        def job(_stop: Callable[[], bool]) -> None:
            text = packages.chapter_text(path, chapter_id)
            if text is None:
                return
            music_nnscene.build_chapter(
                scene_book, order, chapter_id, str(chapters[chapter_id].get("title") or ""), text, chapters[chapter_id].get("skip"),
                sha_of=sha_of, near=self._music_candidates, lookup=lambda links: self._music_lookup(links),
                catalog_revision=str(manifest.get("revision") or ""), taxonomy=manifest.get("taxonomy"), book_key=value,
                available=functools.partial(self.music_track_available, sizes=False), verify=self.music_verify_sizes,
                student=lite, bounds=None if lite is None else music_nnlite.scene_bounds)  # LB: ranh cảnh chỉ ở đường NN-lite

        return job

    def _scene_cues(self, value: str, path: Path, chapter_id: int) -> dict[str, Any]:
        """Mốc nhạc theo cảnh của một chương chữ. Plan dựng NỀN (`music_nnscene.Builder`): chương đang nghe trước, rồi vài chương kế. Chương chưa
        dựng xong thì `pending` true và chưa có mốc (giọng không chờ nhạc - trình phát hỏi lại). Danh mục chưa tải được: không nhạc kèm `unavailable` (lý do);
        chương không có chữ: không nhạc."""
        empty: dict[str, Any] = {"cues": [], "levelDb": music_plan.DEFAULT_LEVEL_DB, "credits": {}}
        book = packages.edited_manifest(path)
        chapters = {chapter["id"]: chapter for chapter in book.get("chapters") or [] if isinstance(chapter, dict) and isinstance(chapter.get("id"), int)}
        if chapter_id not in chapters:
            return empty
        order = list(chapters)
        try:
            manifest = self.music_catalog().manifest()
        except music_catalog.CatalogError as error:
            return {**empty, "unavailable": str(error)}  # lý do bằng lời (mất mạng lần đầu...): trình phát nói thay vì im lặng
        scene_book = self._scene_book(value, path, manifest)

        def ready(cid: int) -> dict[str, Any] | None:
            text = packages.chapter_text(path, cid)
            record = None if text is None else scene_book.read(cid, music_nnscene.text_sha(text, chapters[cid].get("skip")))
            if record is not None and any(self.music_track_too_big(cue["link"]) for cue in music_nnscene.chapter_cues(record)):
                scene_book.discard(cid)  # chương đã dựng với bài mà máy này không dùng (quá cỡ): bỏ bản ghi, dựng lại chọn bài khác
                return None
            return record

        self._scene_builder.cancel_others(value)  # đang nghe cuốn này: việc nền của cuốn khác không còn ai chờ
        record, waiting = ready(chapter_id), None
        for distance, cid in enumerate(order[order.index(chapter_id):][:music_nnscene.AHEAD_CHAPTERS + 1]):
            if (record if distance == 0 else ready(cid)) is not None:
                continue
            task = self._scene_builder.submit(value, cid, distance, self._scene_job(value, path, cid, order, chapters, scene_book, manifest))
            waiting = task if distance == 0 else waiting
        if record is None and waiting is not None:
            waiting.done.wait(music_nnscene.BUILD_WAIT_SECONDS)
            record = ready(chapter_id)
        if record is None:
            reason = {"unavailable": str(waiting.error)} if waiting is not None and isinstance(waiting.error, music_catalog.CatalogError) else {}
            # mục lục đã cất mà mảnh `ô` / `tracks/` không tải được (mất mạng sau lần đầu): cũng nói lý do, không im lặng
            return {**empty, "pending": waiting is not None and waiting.error is None, "scene": True, **reason}
        tracks = dict(record.get("tracks") or {})
        cues = [cue for cue in music_nnscene.chapter_cues(record) if self.music_track_available(cue["link"])]
        cues = [dict(cue, src=self._music_src(value, cue["link"])) for cue in cues]
        level = float((book_edits.load(path).get("music") or {}).get("levelDb", music_plan.DEFAULT_LEVEL_DB))
        music_plan.apply_gain(cues, level, tracks, self.music_track_cached)
        return {"cues": cues, "levelDb": level, "credits": self._music_credits(cues, tracks), "scene": True, "estSeconds": record["seconds"]}

    def _music_src(self, value: str, link: str) -> str:
        """Đường lấy file bài qua máy này. Bài danh mục: `/api/music/track?link=` (máy chủ chỉ tải bài CÓ trong danh mục); bài
        "Nhạc của tôi": đường THEO SÁCH như file trong gói - chỉ cuốn có đoạn dùng bài ấy mới lấy được."""
        path = self.music_track_cached(link) if music_plan.is_local(link) else None
        if path is None:
            if link.startswith("https://"):
                self.music_cache.touch(self._music_file(link))  # bài của chương đang nghe: không bị dọn trước các bài lâu không dùng
            return "/api/music/track?link=" + quote(link, safe="")
        return f"/api/books/{quote(value, safe='')}/music/files/{music_plan.track_name(link, path).split('/')[1]}"

    def _music_playable(self, path: Path, cues: list[dict[str, Any]], tracks: dict[str, Any]) -> list[dict[str, Any]]:
        """Mốc nhạc mà máy này phát được: mốc có bài không dùng được (offline và chưa có trong bộ đệm, hay nguồn đã hỏng) thì
        thay bằng bài hợp nhất dùng được cho đoạn ấy (`music_plan.substituted`: bỏ cờ `tail` và số đo của bài gốc); không có bài
        nào mới bỏ mốc (im lặng). Thông tin bài thay thế thêm vào `tracks` (ghi công, độ to, đoạn nghe được). Plan không đổi - chỉ
        lượt phát này."""
        playable = []
        for cue in cues:
            if self.music_track_available(cue["link"]):
                playable.append(cue)
                continue
            for other in self._music_alternatives(path, cue["key"], [cue["link"]], limit=1,
                                                  available=self.music_track_available):
                tracks[other["link"]] = {key: other[key] for key in music_plan.TRACK_INFO_KEYS if key in other}
                playable.append(music_plan.substituted(cue, other["link"]))
        return playable

    @staticmethod
    def _music_credits(cues: list[dict[str, Any]], tracks: dict[str, Any]) -> dict[str, dict[str, str]]:
        """Ghi công tác giả của các bài chương này dùng (CC BY đòi nêu tên ở nơi nhạc phát): {link: {title, creator,
        attribution, landing, license, licenseUrl}} - chỉ khoá nào có. `tracks`: dự án = plan["tracks"][link];
        gói sách = {link: tracks[tên]}."""
        credits: dict[str, dict[str, str]] = {}
        for cue in cues:
            info = tracks.get(cue["link"])
            if not isinstance(info, dict):
                continue
            credit = {key: info[key] for key in ("title", "creator", "attribution", "landing", "license", "licenseUrl")
                      if isinstance(info.get(key), str) and info[key]}
            if credit:
                credits[cue["link"]] = credit
        return credits

    def music_track_cached(self, link: str) -> Path | None:
        """Bài đã có trong bộ đệm của máy (không tải): cho gói điện thoại hỏi thường xuyên. Bài "Nhạc của tôi": file trong kho."""
        if music_plan.is_local(link):
            return self.my_music.file(link)
        target = self._music_file(link)
        return target if target.is_file() else None

    def _music_file(self, link: str) -> Path:
        """Chỗ của bài danh mục `link` trong bộ đệm nhạc (đã tải hay chưa)."""
        return self.music_dir / "files" / (hashlib.sha1(link.encode("utf-8")).hexdigest() + ".mp3")

    def _music_pinned_names(self) -> set[str]:
        """Tên file trong bộ đệm của các bài người nghe ghim vào đoạn của cuốn nào đó (music_overrides.json): bộ đệm quá trần cũng không dọn chúng."""
        names: set[str] = set()
        for project in self.library.projects():
            for link in music_plan.read_overrides(project)["pins"].values():
                if link.startswith("https://"):
                    names.add(self._music_file(link).name)
        return names | {self._music_file(link).name for link in self.music_saved.links()}  # bài người dùng lưu ở Kho nhạc

    def _music_prune(self, keep: Path | None = None) -> None:
        """Bộ đệm nhạc quá trần (music_cache.CAP_BYTES) thì dọn bài lâu không nghe; bài vừa tải (`keep`) và các bài được bảo vệ ở music_cache.py ở lại."""
        self.music_cache.prune(self._music_pinned_names, [keep] if keep is not None else [])

    def _warm_music(self, plan: dict[str, Any] | None, value: str | None = None, scenes: set[str] | None = None) -> None:
        """Tải sẵn các bài của rãnh nhạc vừa dựng (luồng nền): điện thoại và file sách lấy được nhạc ngay. Nhạc tắt thì không
        tải gì; `scenes` (khoá đoạn) khác None thì chỉ bài của các đoạn ấy."""
        if not (plan or {}).get("enabled"):
            return
        if any(scene.get("link") and (scenes is None or scene.get("key") in scenes) for scene in plan.get("scenes") or []):
            threading.Thread(target=self._warm_run, args=(plan, value, scenes), name="music-warm", daemon=True).start()

    def _warm_run(self, plan: dict[str, Any] | None, value: str | None, scenes: set[str] | None = None) -> None:
        """Tải từng bài của plan (chỉ các đoạn `scenes` nếu có); bài nào máy này không lấy được (mạng, nguồn hỏng, quá
        MUSIC_TRACK_MAX_MB) thì dựng lại plan với các đoạn khác giữ bài cũ - đoạn ấy lấy bài kế dùng được thay vì im lặng -
        rồi tải sẵn bài mới. Tối đa MUSIC_WARM_ROUNDS vòng. Tiến độ (bài, MB) ở `music_export_status(music_key(cuốn, "warm"))`
        - tab Nhạc hiện và huỷ được (`cancel_music_export`); các lượt cùng cuốn chạy chồng nhau dùng chung một trạng thái."""
        key: str | None = None
        if value is not None:
            with contextlib.suppress(ApiError):
                key = self.music_key(self._book(value), "warm")
        fresh = {"done": 0, "total": 0, "doneBytes": 0, "totalBytes": 0, "cancel": threading.Event(), "seen": set(), "runs": 0}
        with self._music_exports_lock:
            state = self._music_exports.get(key) if key is not None else None
            if state is None or state["cancel"].is_set():
                state = fresh
                if key is not None:
                    self._music_exports[key] = state
            state["runs"] += 1
            if key is not None:
                self._music_warm_notice.pop(key, None)  # lượt mới: lời báo của lượt trước hết giá trị
        try:
            self._warm_rounds(plan, value, scenes, state, key)
        finally:
            with self._music_exports_lock:
                state["runs"] -= 1
                if state["runs"] == 0 and key is not None and self._music_exports.get(key) is state:
                    del self._music_exports[key]

    def _warm_rounds(self, plan: dict[str, Any] | None, value: str | None, scenes: set[str] | None,
                     state: dict[str, Any], key: str | None = None) -> None:
        for _ in range(MUSIC_WARM_ROUNDS):
            # Theo thứ tự nghe (đoạn của plan xếp theo chương): bài đầu chương 1, 2... có trước - tải theo bảng chữ cái thì bài đầu chương kế
            # có thể nằm cuối hàng 100+ bài, người nghe gặp nhạc vào trễ 5-9 giây (soát UX a60).
            links = list(dict.fromkeys(scene["link"] for scene in (plan or {}).get("scenes") or []
                                       if scene.get("link") and (scenes is None or scene.get("key") in scenes)))
            sizes = self._music_sizes([link for link in links if self.music_track_cached(link) is None])
            with self._music_exports_lock:
                for link, size in sizes.items():
                    if link not in state["seen"]:
                        state["seen"].add(link)
                        state["total"] += 1
                        state["totalBytes"] += size or 0
            failed: set[str] = set()
            for link in links:
                if state["cancel"].is_set():
                    return  # người dùng huỷ: bài chưa tải để trình phát tải khi cần, không phải bài hỏng
                path = self.music_track_cached(link)
                if path is None and self.music_track_available(link):  # đang offline thì khỏi chờ mạng từng bài
                    try:
                        path = self._warm_fetch(link, sizes.get(link), state)
                    except export_jobs.Cancelled:
                        return
                if path is None:
                    failed.add(link)
                else:
                    music_plan.measured_track(path)  # đo sẵn độ to + đoạn nghe được của bài (thắng số danh mục), trình phát khỏi chờ
            if not failed or value is None or plan is None:
                return
            try:
                path = self._book(value)
                on_disk = music_plan.read_plan(path)
                if on_disk is None or on_disk.get("built") != plan.get("built"):
                    return  # người dùng đã sửa / dựng lại trong lúc tải: lần dựng ấy tự lo phần của nó
                lost = {scene["key"] for scene in plan["scenes"] if scene.get("link") in failed}
                # guard: bài hỏng VÌ MẠNG mà dựng lại sẽ ghi plan trống thì giữ plan cũ và báo, như lúc người dùng bấm.
                plan = self._music_build(value, path, self.music_catalog().manifest(), plan, lost, guard=True)
                scenes = lost  # vòng sau chỉ tải bài thay cho các đoạn ấy
            except MusicOffline as exc:
                if key is not None:
                    with self._music_exports_lock:
                        self._music_warm_notice[key] = (str(exc), self._music_clock())
                return
            except (ApiError, music_catalog.CatalogError, OSError, ValueError):
                return

    def _music_sizes(self, links: list[str]) -> dict[str, int | None]:
        """Cỡ (byte) theo danh mục của các bài sắp tải; không biết thì None (Content-Length bù khi bắt đầu tải)."""
        try:
            known = self.music_catalog().lookup([link for link in links if not music_plan.is_local(link)])
        except (music_catalog.CatalogError, OSError, ValueError):
            known = {}
        sizes: dict[str, int | None] = {}
        for link in links:
            size = (known.get(link) or {}).get("bytes")
            sizes[link] = size if isinstance(size, int) and 0 < size <= MUSIC_TRACK_MAX_BYTES else None
        return sizes

    def _warm_fetch(self, link: str, size: int | None, state: dict[str, Any]) -> Path | None:
        """Tải một bài cho lượt tải sẵn, cộng tiến độ MB vào `state`; hỏng thì bỏ phần của bài ấy khỏi tổng."""
        counted = {"length": size or 0, "copied": 0}

        def progress(copied: int, length: int | None) -> None:
            with self._music_exports_lock:
                if not counted["length"] and length:
                    counted["length"] = length
                    state["totalBytes"] += length
                state["doneBytes"] += copied - counted["copied"]
                counted["copied"] = copied

        path: Path | None = None
        try:
            path = self.music_track_for_export(link, progress=progress, cancel=state["cancel"])
        finally:
            with self._music_exports_lock:
                state["done"] += 1
                if path is None:
                    state["doneBytes"] -= counted["copied"]
                    state["totalBytes"] = max(0, state["totalBytes"] - counted["length"])
        return path

    def _read_unavailable(self, name: str = "unavailable.json") -> dict[str, float]:
        try:
            data = json.loads((self.music_dir / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        return {link: float(when) for link, when in data.items() if isinstance(when, (int, float))}

    def _music_mark(self, link: str, failed: bool) -> None:
        """Ghi / xoá dấu "máy này không tải được bài này" (music_dir/unavailable.json: {link: giờ hỏng}); dấu hết hạn sau 24 giờ."""
        with self._music_lock:
            now = self._music_clock()
            kept = {key: when for key, when in self._music_unavailable.items()
                    if now - when < MUSIC_UNAVAILABLE_SECONDS and key != link}
            if failed:
                kept[link] = now
            if kept == self._music_unavailable:
                return
            self._music_unavailable = kept
            with contextlib.suppress(OSError):
                atomic_write_json(self.music_dir / "unavailable.json", kept)

    def _music_mark_too_big(self, link: str, size: int) -> None:
        """Ghi "bài này quá MUSIC_TRACK_MAX_MB" (music_dir/too_big.json: {link: số byte}) - không hết hạn: cỡ bài không đổi."""
        with self._music_lock:
            if self._music_too_big.get(link) == size:
                return
            self._music_too_big = {**self._music_too_big, link: float(size)}
            with contextlib.suppress(OSError):
                atomic_write_json(self.music_dir / "too_big.json", self._music_too_big)

    def music_track_available(self, link: str, *, network: bool = True, sizes: bool = True) -> bool:
        """Bài này dùng được TRÊN MÁY NÀY không: có trong bộ đệm thì được (kể cả offline); nguồn của bài vừa hỏng vì mạng (5 phút
        qua) hay cả máy mất mạng (`_music_offline`), bài đã bị đánh dấu hỏng (chưa quá 24 giờ) hay quá MUSIC_TRACK_MAX_MB thì
        không; chưa biết thì cứ coi là được. `network` False: bỏ qua chuyện mạng (bài sẽ dùng được khi có mạng lại). `sizes` False:
        chỉ dùng cỡ ĐÃ BIẾT (sổ `too_big`), không tra mảnh `tracks/` - bộ chọn xếp hạng hỏi hàng trăm bài, mỗi bài một mảnh là hàng trăm lượt
        tải (`music_nnscene.build_chapter` tra cỡ riêng các bài đã chọn, một lượt - `music_verify_sizes`)."""
        if link in self._music_uncredited:
            return False  # ghi công thiếu tên tác giả vẫn vi phạm CC BY: bài này không vào sách dù đã có trong bộ đệm
        if self.music_track_cached(link) is not None:
            return True
        if music_plan.is_local(link):
            return False  # nhạc người dùng nhập không tải được từ đâu: không có file là không dùng được
        with self._music_lock:
            if self._music_too_big.get(link, 0) > MUSIC_TRACK_MAX_BYTES:
                return False
            now = self._music_clock()
            if network and (self._music_offline(now) or self._music_host_down(link, now)):
                return False
            failed_at = self._music_unavailable.get(link)
            if failed_at is not None and now - failed_at < MUSIC_UNAVAILABLE_SECONDS:
                return False
        return not sizes or not self.music_verify_sizes([link])

    def music_verify_sizes(self, links: Iterable[str]) -> bool:
        """Tra cỡ (`bytes` của danh mục) và ghi công của các bài trong MỘT lượt (mảnh `tracks/` tải song song): ghi sổ `too_big` bài nào quá
        MUSIC_TRACK_MAX_MB, ghi sổ `_music_uncredited` bài phải ghi công mà thiếu tác giả (`music_catalog.lacks_credit`, cả bài đã có trong
        bộ đệm). True khi VỪA phát hiện bài như thế (người gọi chọn lại: `music_track_available` từ đó loại nó). Ô `cells/` (cái `near` trả
        về) KHÔNG có cỡ lẫn ghi công, chỉ mảnh `tracks/` có. Bài đã tra (không vấn đề) khỏi tra lại; danh mục chưa đọc được / bài không ghi
        cỡ: chưa biết, coi là vừa (Content-Length bù khi tải)."""
        with self._music_lock:
            unknown = sorted({link for link in links if link not in self._music_sized and link not in self._music_uncredited
                              and not music_plan.is_local(link) and self._music_too_big.get(link, 0) <= MUSIC_TRACK_MAX_BYTES})
        if not unknown:
            return False
        try:
            found = self.music_catalog().lookup(unknown)
        except (music_catalog.CatalogError, OSError, ValueError):
            return False
        flagged = False
        for link in unknown:
            info = found.get(link)
            if music_catalog.lacks_credit(info):
                with self._music_lock:
                    self._music_uncredited.add(link)
                flagged = True
            elif self.music_track_cached(link) is None and music_catalog.over_size_cap(info, MUSIC_TRACK_MAX_BYTES):
                self._music_mark_too_big(link, int(info["bytes"]))  # type: ignore[index]
                flagged = True
            elif isinstance(info, dict):
                with self._music_lock:
                    self._music_sized.add(link)
        return flagged

    def music_track_too_big(self, link: str) -> bool:
        """Bài này đã biết là quá MUSIC_TRACK_MAX_MB (lần tra danh mục hay lần tải trước): vĩnh viễn trên máy này, khác chuyện mạng."""
        with self._music_lock:
            return self._music_too_big.get(link, 0) > MUSIC_TRACK_MAX_BYTES

    # Cờ mạng theo NGUỒN (host): một nguồn chết (hay bị chặn) chỉ khoá bài của nguồn ấy; cả máy chỉ coi là offline khi từ
    # MUSIC_OFFLINE_HOSTS nguồn cùng hỏng vì mạng mà chưa nguồn nào vừa tải được. Gọi khi đang giữ `_music_lock` (trừ `_music_note`).
    @staticmethod
    def _music_host(url: str) -> str:
        return urlsplit(url).netloc.lower()

    def _music_note(self, url: str, *, failed: bool) -> None:
        """Nguồn của `url` vừa tải hỏng vì mạng (`failed`) hay vừa trả lời được (tải xong, hay nguồn trả lỗi HTTP = vẫn nối được)."""
        host = self._music_host(url)
        with self._music_lock:
            self._music_hosts[host] = (failed, self._music_clock())

    def _music_host_down(self, link: str, now: float) -> bool:
        state = self._music_hosts.get(self._music_host(link))
        return state is not None and state[0] and now - state[1] < MUSIC_OFFLINE_SECONDS

    def _music_offline(self, now: float) -> bool:
        recent = [state for state in self._music_hosts.values() if now - state[1] < MUSIC_OFFLINE_SECONDS]
        return (len(recent) >= MUSIC_OFFLINE_HOSTS and all(failed for failed, _when in recent))

    def _music_degraded(self) -> bool:
        """Có nguồn nhạc nào đang nghỉ vì mạng không (dựng lại rãnh nhạc lúc này có thể mất nhạc oan)."""
        with self._music_lock:
            now = self._music_clock()
            return any(failed and now - when < MUSIC_OFFLINE_SECONDS for failed, when in self._music_hosts.values())

    @staticmethod
    def _music_network_failure(exc: OSError | http.client.HTTPException) -> bool:
        """Lỗi tầng mạng (không có mạng, DNS, hết giờ, đứt kết nối, trả lời HTTP cụt) - khác nguồn trả lỗi HTTP hay bản sao sai sha1."""
        if isinstance(exc, (urllib.error.HTTPError, TrackMismatch, TrackTooBig)):
            return False
        return isinstance(exc, (urllib.error.URLError, socket.timeout, socket.gaierror, ConnectionError, http.client.HTTPException))

    def music_track_for_export(self, link: str, **fetch: Any) -> Path | None:
        """Bài nhạc để gói vào file sách: lấy từ bộ đệm / tải về; không lấy được thì None (chỗ ấy im lặng). `fetch`: tiến độ /
        huỷ của `music_track_file` (huỷ thì ném export_jobs.Cancelled)."""
        if music_plan.is_local(link):
            return self.my_music.file(link)
        try:
            return self.music_track_file(link, **fetch)
        except (ApiError, OSError):
            return None

    @staticmethod
    def _music_copy(response: Any, sink: Any, progress: Callable[[int, int | None], None] | None,
                    cancel: threading.Event | None, start: int = 0) -> None:
        """Chép bài đang tải từng khúc: dừng khi quá MUSIC_TRACK_MAX_MB (Content-Length báo trước, hay đếm thật khi nguồn không
        báo) và khi người dùng huỷ; `progress(số byte đã có, cỡ cả bài hay None)` sau mỗi khúc. `start`: tải tiếp - file đã có
        bấy nhiêu byte đầu, Content-Length là phần còn lại."""
        headers = getattr(response, "headers", None)
        try:
            length = int(headers.get("Content-Length")) if headers is not None and headers.get("Content-Length") else None
        except (TypeError, ValueError):
            length = None
        if length is not None:
            length += start
        if length is not None and length > MUSIC_TRACK_MAX_BYTES:
            raise TrackTooBig(length)
        copied = start
        # read1 trả byte đã tới (kể cả nửa khúc chunked): read(n) của khúc chunked cụt ném IncompleteRead và mất phần đã nhận.
        read = getattr(response, "read1", response.read)
        while True:
            if cancel is not None and cancel.is_set():
                raise export_jobs.Cancelled()
            try:
                chunk = read(1 << 16)
            except http.client.HTTPException as exc:  # IncompleteRead của khúc chunked cụt: không phải OSError
                raise DownloadCut(f"tải đứt sau {copied} byte") from exc
            if not chunk:
                # http.client trả b"" khi nguồn đóng kết nối sớm, kể cả lúc chưa đủ Content-Length: không coi là xong.
                if length is not None and copied < length:
                    raise DownloadCut(f"tải đứt sau {copied}/{length} byte")
                return
            copied += len(chunk)
            if copied > MUSIC_TRACK_MAX_BYTES:
                raise TrackTooBig(copied)
            sink.write(chunk)
            if progress is not None:
                progress(copied, length)

    def music_warm(self, link: str) -> bool:
        """Xin tải sẵn bài `link` của danh mục (trình phát máy tính: bài của mốc kế, bài đầu chương kế) - trả ngay, tải ở MỘT luồng nền,
        lần lượt, bỏ trùng; bài đã có trong bộ đệm thì bỏ qua. Hỏng (mất mạng, nguồn hỏng, quá cỡ, ổ đầy) thì im lặng: mốc ấy tới thì
        tự tải và tự thử lại như cũ. True = đã xếp hàng."""
        if not link.startswith("https://"):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Link nhạc không hợp lệ")
        if self.music_track_cached(link) is not None:
            return False
        with self._music_warm_lock:
            if link in self._music_warm_queue or link == self._music_warm_active:
                return False
            self._music_warm_queue.append(link)
            while len(self._music_warm_queue) > MUSIC_WARM_QUEUE:
                self._music_warm_queue.popleft()
            if self._music_warm_thread is None:
                self._music_warm_thread = threading.Thread(target=self._music_warm_worker, name="music-warm-next", daemon=True)
                self._music_warm_thread.start()
        return True

    def _music_warm_worker(self) -> None:
        while True:
            with self._music_warm_lock:
                self._music_warm_active = None
                if not self._music_warm_queue:
                    # Gỡ luồng TRONG cùng khoá với lần thấy hàng rỗng: `music_warm` xếp bài sau đó sẽ mở luồng mới, không kẹt.
                    self._music_warm_thread = None
                    return
                link = self._music_warm_active = self._music_warm_queue.popleft()
            part = self._music_part(self._music_file(link))
            before = self._music_part_size(part)
            try:
                if self.music_track_available(link, sizes=False):  # đang offline / bài đã hỏng thì khỏi chờ mạng
                    self.music_track_file(link)
            except Exception as exc:  # noqa: BLE001 - luồng nền không được chết giữa hàng
                # Nguồn chậm / chập chờn vẫn gửi được thêm byte: bài về cuối hàng, lượt sau tải tiếp từ chỗ đã có. Không thêm byte
                # nào thì bỏ - mốc của bài tới thì tự tải (và báo lỗi) như cũ.
                grew = self._music_part_size(part) > before
                log.warning("tải sẵn nhạc %s hỏng (%s: %s)%s", link, type(exc).__name__, exc, " - xếp lại, tải tiếp sau" if grew else "")
                if grew:
                    with self._music_warm_lock:
                        if link not in self._music_warm_queue:
                            self._music_warm_queue.append(link)

    @contextlib.contextmanager
    def _music_fetch(self, link: str) -> Iterator[None]:
        """Giữ khoá tải của bài `link` trong lúc tải; người cuối cùng dùng khoá thì bỏ nó khỏi `_music_fetching` (soát a69: sổ chỉ thêm không bớt)."""
        with self._music_lock:
            lock, users = self._music_fetching.get(link) or (threading.Lock(), 0)
            self._music_fetching[link] = (lock, users + 1)
        try:
            with lock:
                yield
        finally:
            with self._music_lock:
                lock, users = self._music_fetching[link]
                if users > 1:
                    self._music_fetching[link] = (lock, users - 1)
                else:
                    del self._music_fetching[link]

    @staticmethod
    def _music_matches_catalog(path: Path, size: int | None, sha1: str | None) -> bool:
        """File nhạc khớp số byte và sha1 danh mục ghi (mục nào danh mục không ghi thì không kiểm)."""
        if size is not None and path.stat().st_size != size:
            return False
        if sha1 is None:
            return True
        with path.open("rb") as handle:
            return hashlib.file_digest(handle, "sha1").hexdigest() == sha1.lower()

    def _music_cache_matches(self, link: str, target: Path) -> bool:
        """Bài trong bộ đệm còn khớp danh mục không (như `MusicCatalog.dropIfCut` của Android): sai cỡ / sai hash thì xoá để tải lại. Mỗi bản (cỡ + giờ sửa) kiểm một lần
        mỗi lần chạy; danh mục chưa đọc được (mất mạng) thì giữ bài đang có và một phút sau mới hỏi lại - nghe offline không chờ mạng ở mỗi lượt xin file."""
        stat = target.stat()
        key = (stat.st_size, stat.st_mtime_ns)
        with self._music_lock:
            if self._music_checked.get(link) == key or self._music_check_after > self._music_clock():
                return True
        try:
            info = self.music_catalog().lookup([link]).get(link)
        except music_catalog.CatalogError:
            with self._music_lock:
                self._music_check_after = self._music_clock() + 60
            return True
        info = info if isinstance(info, dict) else {}
        size = info.get("bytes") if isinstance(info.get("bytes"), int) else None
        sha1 = info.get("sha1") if isinstance(info.get("sha1"), str) else None
        if not self._music_matches_catalog(target, size, sha1):
            log.warning("bộ đệm nhạc: %s khác danh mục - xoá, tải lại", target.name)
            with contextlib.suppress(OSError):
                target.unlink()
            return False
        with self._music_lock:
            self._music_checked[link] = key
        return True

    def music_track_file(self, link: str, *, progress: Callable[[int, int | None], None] | None = None,
                         cancel: threading.Event | None = None) -> Path:
        """File nhạc của một bài trong danh mục: tải một lần từ nguồn gốc vào bộ nhớ đệm, lần sau dùng lại. Chỉ bài CÓ
        trong danh mục - máy chủ này không thành chỗ tải hộ link tuỳ ý. Bài quá MUSIC_TRACK_MAX_MB thì không tải (ghi sổ
        `_music_mark_too_big`: rãnh nhạc chọn bài khác)."""
        if not link.startswith("https://"):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Link nhạc không hợp lệ")
        target = self._music_file(link)
        if target.is_file() and self._music_cache_matches(link, target):
            self.music_cache.touch(target)  # đang nghe: lần dùng gần nhất, để dọn bộ đệm xoá bài khác trước
            return target
        try:
            known = self.music_catalog().lookup([link])
        except music_catalog.CatalogError as exc:
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, str(exc)) from exc
        if link not in known:
            raise ApiError(HTTPStatus.NOT_FOUND, "Bài này không có trong danh mục nhạc nền")
        info = known[link] if isinstance(known[link], dict) else {}
        # Nguồn gốc trước; hỏng (mạng, 404, nguồn gỡ bài) thì sang bản sao dự phòng trên archive.org mà danh mục ghi ở
        # `mirrors`. Bản sao phải khớp `sha1` (và `bytes`) của bản gốc - bài không có `sha1` thì không dùng bản sao, không
        # phát nhầm bài.
        expected = info.get("sha1") if isinstance(info.get("sha1"), str) else None
        size = info.get("bytes") if isinstance(info.get("bytes"), int) else None
        mirrors = [url for url in info.get("mirrors") or [] if isinstance(url, str) and url.startswith("https://")
                   ] if expected else []
        if size is not None and size > MUSIC_TRACK_MAX_BYTES:
            self._music_mark_too_big(link, size)
            raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, TOO_BIG_TRACK)
        target.parent.mkdir(parents=True, exist_ok=True)
        # Cùng một bài đang được tải (luồng tải sẵn sau khi đổi nhạc, hay trình phát khác): chờ nó xong rồi dùng luôn.
        with self._music_fetch(link):
            with self._music_lock:
                live = self._music_live.setdefault(link, LiveTrack(size))
            try:
                path = self._music_download(link, target, mirrors, size, expected, live, progress, cancel)
            except ApiError as exc:
                live.fail(exc)
                raise
            except BaseException:  # huỷ (export_jobs.Cancelled), lỗi lạ: người đang đọc theo không chờ mãi
                live.fail(ApiError(HTTPStatus.BAD_GATEWAY, "Không tải được bài nhạc từ nguồn - kiểm tra mạng"))
                raise
            finally:
                with self._music_lock:
                    if self._music_live.get(link) is live:
                        del self._music_live[link]
            live.finish(path)
            return path

    def music_track_stream(self, link: str) -> Path | LiveTrack:
        """Nguồn của GET /api/music/track: file bộ đệm nếu đã có; chưa có thì bài đang tải (chưa ai tải thì bắt đầu tải ở luồng nền),
        để trình phát nhận byte đầu ngay khi chúng tới thay vì chờ trọn bài. Danh mục không ghi `bytes` của bài (không báo trước được
        Content-Length) hay bài quá cỡ thì đi `music_track_file` như trước. Link lạ / ngoài danh mục báo lỗi ngay."""
        if not link.startswith("https://"):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Link nhạc không hợp lệ")
        target = self._music_file(link)
        if target.is_file() and self._music_cache_matches(link, target):
            self.music_cache.touch(target)
            return target
        try:
            info = self.music_catalog().lookup([link])
        except music_catalog.CatalogError as exc:
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, str(exc)) from exc
        if link not in info:
            raise ApiError(HTTPStatus.NOT_FOUND, "Bài này không có trong danh mục nhạc nền")
        size = info[link].get("bytes") if isinstance(info[link], dict) else None
        if not isinstance(size, int) or not 0 < size <= MUSIC_TRACK_MAX_BYTES:
            return self.music_track_file(link)
        with self._music_lock:
            live = self._music_live.get(link)
            if live is None:
                live = self._music_live[link] = LiveTrack(size)
                threading.Thread(target=self._music_live_fetch, args=(link, live), name="music-track", daemon=True).start()
        return live

    def _music_live_fetch(self, link: str, live: LiveTrack) -> None:
        """Luồng tải cho `music_track_stream`: lỗi đi tới người đọc theo qua `live` (quá cỡ, nguồn hỏng...), không tới đây."""
        try:
            live.finish(self.music_track_file(link))
        except ApiError as exc:
            live.fail(exc)
        except Exception:  # noqa: BLE001 - luồng nền: người đọc phải nhận lỗi thay vì chờ tới hết hạn
            log.exception("tải nhạc %s", link)
            live.fail(ApiError(HTTPStatus.BAD_GATEWAY, "Không tải được bài nhạc từ nguồn - kiểm tra mạng"))
        finally:
            with self._music_lock:
                if self._music_live.get(link) is live:
                    del self._music_live[link]

    @staticmethod
    def _music_part(target: Path) -> Path:
        """File dở của bài: tên cố định theo bài, để lần tải sau (lượt khác, nguồn khác cùng sha1) tải tiếp từ phần đã có."""
        return target.with_name(target.name + ".part")

    @staticmethod
    def _music_part_size(part: Path) -> int:
        try:
            return part.stat().st_size
        except OSError:
            return 0

    @staticmethod
    def _music_resumed(response: Any, start: int) -> bool:
        """Nguồn trả đúng phần còn lại từ byte `start` (206 + Content-Range bắt đầu ở `start`). 200 (nguồn bỏ qua Range) = cả bài từ 0."""
        if getattr(response, "status", None) != HTTPStatus.PARTIAL_CONTENT:
            return False
        headers = getattr(response, "headers", None)
        match = re.match(r"bytes\s+(\d+)-", (headers.get("Content-Range") if headers is not None else None) or "")
        return match is not None and int(match.group(1)) == start

    def _music_download(self, link: str, target: Path, mirrors: list[str], size: int | None, expected: str | None, live: LiveTrack,
                        progress: Callable[[int, int | None], None] | None, cancel: threading.Event | None) -> Path:
        """Phần tải của `music_track_file`, đã giữ khoá tải của bài: từng nguồn một, byte nào ghi xong thì `live` báo cho người đọc theo.
        Đứt mạng giữa chừng không bỏ phần đã có: `.part` của bài nằm lại, lượt sau (hay ngay đây, khi nguồn vừa gửi thêm byte) tải tiếp
        bằng Range; nguồn không trả 206 thì tải lại từ 0. Bài chỉ thành file bộ đệm khi cả file khớp `bytes` / `sha1` danh mục."""
        if target.is_file():
            return target
        part = self._music_part(target)
        failure: OSError | http.client.HTTPException | None = None
        network_only, gained_any = True, False

        def copied(count: int, length: int | None) -> None:
            live.grew(count)
            if progress is not None:
                progress(count, length)

        for url in [link, *mirrors]:
            tries = 0
            while True:
                if cancel is not None and cancel.is_set():
                    live.discard(part)
                    raise export_jobs.Cancelled()
                start = self._music_part_size(part)
                if start and size is not None and start >= size:
                    if start == size and self._music_matches_catalog(part, size, expected):
                        live.begin(part, start)
                        live.finish(target, part)
                        self._music_mark(link, failed=False)
                        self._music_prune(target)
                        return target
                    live.discard(part)  # dài quá / đủ cỡ mà sai sha1: không tải tiếp được
                    start = 0
                live.begin(part, start)
                keep = again = False
                try:
                    headers = {"User-Agent": music_catalog.USER_AGENT}
                    if start:
                        headers["Range"] = f"bytes={start}-"
                    request = urllib.request.Request(url, headers=headers)
                    with urllib.request.urlopen(request, timeout=60) as response:
                        if start and not self._music_resumed(response, start):
                            start = 0
                            live.begin(part, 0)  # nguồn gửi cả bài: người đọc đã nhận byte của lượt trước thì phải bỏ
                        # buffering=0: khúc nào đã chép là đã nằm trong file, người đọc theo (`LiveTrack.chunks`) thấy ngay
                        with part.open("ab" if start else "wb", buffering=0) as sink:
                            self._music_copy(response, sink, copied, cancel, start)
                    if cancel is not None and cancel.is_set():
                        raise export_jobs.Cancelled()
                    # Mọi nguồn (cả bản gốc) phải khớp `bytes` / `sha1` danh mục ghi: bài cụt hay bị đổi mà Content-Length tự nhất quán không được cất như bài tốt.
                    if not self._music_matches_catalog(part, size, expected):
                        raise TrackMismatch(f"bài tải về khác danh mục: {url}")
                    live.finish(target, part)
                    self._music_note(url, failed=False)  # tải được = nguồn ấy có mạng
                    self._music_mark(link, failed=False)
                    self._music_prune(target)
                    return target
                except TrackTooBig as exc:  # bản sao cùng cỡ: khỏi thử
                    self._music_note(url, failed=False)
                    self._music_mark_too_big(link, exc.size)
                    raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, TOO_BIG_TRACK) from exc
                except (OSError, http.client.HTTPException) as exc:  # HTTPException: dòng trạng thái hỏng, nguồn ngắt giữa chừng
                    failure = exc
                    gained = self._music_part_size(part) > start
                    if isinstance(exc, urllib.error.HTTPError) and exc.code == HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE and start:
                        again = True  # phần đã có không còn khớp nguồn: bỏ (xoá ở `finally`), tải lại từ 0
                    elif self._music_network_failure(exc) and gained:
                        # Nguồn chậm / chập chờn, không phải mất mạng: giữ phần đã có, tải tiếp ngay; nguồn vẫn trả lời nên không cho nghỉ.
                        gained_any = keep = True
                        self._music_note(url, failed=False)
                        tries += 1
                        again = tries < MUSIC_RESUME_TRIES
                    else:
                        keep = self._music_network_failure(exc)  # đứt khi chưa thêm byte nào: phần cũ vẫn tải tiếp được lần sau
                        network_only = network_only and keep
                        if isinstance(exc, urllib.error.HTTPError):
                            self._music_note(url, failed=False)  # nguồn trả lời (404...): nối được, chỉ bài hỏng
                finally:
                    # thành công thì part đã thành target; sai bài / huỷ / quá cỡ / chưa có byte nào: không để file dở
                    live.discard(part, keep=keep and self._music_part_size(part) > 0)
                if not again:
                    break
        have = self._music_part_size(part)
        log.warning("tải nhạc %s hỏng (%s: %s), %s", link, type(failure).__name__, failure,
                    f"giữ {have} byte để tải tiếp" if have else "không giữ gì")
        # Mọi nguồn hỏng vì mạng mà không gửi được byte nào: các nguồn ấy nghỉ 5 phút (không đánh dấu bài - bài vẫn tốt). Đã nhận
        # thêm byte (nguồn chậm, chập chờn): không nghỉ, lần sau tải tiếp. Còn lại: bài này hỏng.
        if network_only and not gained_any:
            for url in [link, *mirrors]:
                self._music_note(url, failed=True)
        elif not network_only:
            self._music_mark(link, failed=True)
        raise ApiError(HTTPStatus.BAD_GATEWAY, "Không tải được bài nhạc từ nguồn - kiểm tra mạng") from failure

    def redo(self, value: str) -> dict[str, Any]:
        """"Sửa thiết lập" (store.redo_plan): lựa chọn lúc tạo của một cuốn chưa bắt đầu, và phần trước nếu nó là phần
        nối tiếp - để cuốn làm lại vẫn mang dàn nhân vật của phần trước."""
        path = self._book(value)
        plan = store.redo_plan(path)
        plan["started"] = plan["started"] or self.runner.running(path) or self.jobs.starting(path)
        previous = continuation.previous_project(path)
        plan["seedFrom"] = book_id(previous) if previous is not None and store.is_project(previous) else ""
        self._pinned_model(plan)
        return plan

    def source_files(self, kind: str, value: str) -> list[Path]:
        """Contained sources for redo references. Display-only next references grant no source access."""
        project = self._book(value)
        return continuation._input_paths(project) if kind == "redo" else []

    def continuation(self, value: str) -> dict[str, Any]:
        """"Làm tiếp cuốn này": chương kế tiếp, cài đặt và thứ sẽ mang theo - trình tạo sách điền sẵn từ đây. Tính từ phần
        MỚI NHẤT của cuốn (bấm ở phần 1 khi đã có phần 2 thì nối sau phần 2); `sourceId` là phần ấy - gieo từ nó."""
        clicked = self._book(value).resolve()
        latest = continuation.latest_part(clicked, self.library.projects())
        plan = store.continuation_plan(latest)
        plan["sourceId"] = book_id(latest)
        self._pinned_model(plan)
        if latest != clicked:
            # Bấm ở phần cũ khi cuốn đã có phần sau (soát UX a6 01-10, B1): phần mới nối sau phần MỚI NHẤT - nói ra, không thì
            # người dùng tưởng máy bỏ qua một phần ("Phần 1" -> "Phần 3").
            def title(project: Path) -> str:
                try:
                    return str(store.summarize(project)["title"])
                except (OSError, ValueError, KeyError):
                    return project.name

            plan["clickedTitle"], plan["latestTitle"] = title(clicked), title(latest)
        return plan

    def parts(self, value: str) -> list[dict[str, Any]]:
        """Các phần của cuốn mà sách này thuộc về (chuỗi dài nhất qua nó, phần đầu trước) - trang dự án chỉ sang phần kia
        (soát UX 29-09: phần 1 không nói đã có phần 2, phần 2 không nói nối tiếp cuốn nào). Một phần lẻ thì rỗng."""
        here = self._book(value).resolve()
        chain = continuation.series_parts(here, self.library.projects())
        if len(chain) < 2:
            return []
        out = []
        for project in chain:
            try:
                title = str(store.summarize(project)["title"])
            except (OSError, ValueError, KeyError):
                title = project.name
            out.append({"id": book_id(project), "title": title, "part": index_part(chain, project),
                        "current": project == here})
        return out

    def open_existing(self, body: dict[str, Any]) -> dict[str, Any]:
        path = Path(str(body.get("path", ""))).expanduser()
        if not store.is_project(path):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Sai thư mục — bạn chọn dự án ABook; file .abook/.abookproj mở từ Thư viện.")
        self.preferences.add_recent(path.resolve())
        return {"id": book_id(path.resolve())}

    # ---- đồng bộ điện thoại ------------------------------------------------------------------------------

    def _pairing_view(self) -> dict[str, Any] | None:
        """Mã ghép đang hiện kèm chuỗi ghép (mã + ĐỦ vân tay chứng chỉ máy này): máy kia dán chuỗi thì ghim đúng chứng chỉ trước khi
        gửi mã (remote_books.parse_pairing)."""
        pairing = self.devices.pairing()
        if pairing is None or self.sync_server is None:
            return pairing
        return {**pairing, "pairString": remote_books.pairing_string(pairing["code"], self.sync_server.fingerprint)}

    def sync_view(self) -> dict[str, Any]:
        running = self.sync_server is not None
        addresses = local_addresses() if self.sync_host == "0.0.0.0" else [self.sync_host]
        return {
            "enabled": running,
            "wanted": bool(self.preferences.get().get("syncEnabled")),
            "error": self.sync_error,
            "name": socket_name(),
            "port": self.sync_server.port if running else self.sync_port,
            "addresses": addresses,
            # Địa chỉ trên card mạng riêng ảo (Tailscale, ZeroTier, WireGuard...): dùng khi ở ngoài nhà.
            "awayAddresses": away_addresses(addresses),
            "pairing": self._pairing_view() if running else None,
            "pairingBlocked": running and self.devices.blocked,
            # Vân tay chứng chỉ TLS của máy này (tls.py). `fingerprintShort` (4 nhóm đầu) hiện cạnh mã ghép: máy nhập mã tay hiện đúng
            # 4 nhóm ấy của chứng chỉ nó thấy, người dùng so hai màn trước khi mã được gửi (soát bảo mật 12-11).
            "fingerprint": tls.display(self.sync_server.fingerprint) if running else "",
            "fingerprintShort": remote_books.short_fingerprint(self.sync_server.fingerprint) if running else "",
            "devices": sorted(self.devices.list(), key=lambda device: -float(device.get("lastSeen") or 0)),
            # Studio từ xa (remote_studio.py): công tắc riêng, tách khỏi quyền nghe của điện thoại.
            "remoteStudio": bool(self.preferences.get().get("remoteStudio")),
            "bluetooth": self.bluetooth.view() if self.bluetooth is not None else None,
        }

    def set_remote_studio(self, enabled: bool) -> dict[str, Any]:
        """Cho / thôi cho thiết bị đã ghép điều khiển sản xuất. Cổng đồng bộ đọc lại công tắc mỗi yêu cầu: tắt là đóng
        ngay, kể cả với trang Studio đang mở trên điện thoại."""
        self.preferences.update({"remoteStudio": enabled})
        return self.sync_view()

    def set_sync(self, enabled: bool) -> dict[str, Any]:
        """Bật/tắt đồng bộ. Tuỳ chọn lưu Ý MUỐN của người dùng, không lưu kết quả: cổng bận một lần lúc khởi
        động không được tự tắt đồng bộ vĩnh viễn - lần mở sau thử lại."""
        if enabled and self.sync_server is None:
            try:
                studio = StudioGate(allowed=lambda: bool(self.preferences.get().get("remoteStudio")),
                                    port=lambda: self.local_port, token=self.token, static_dir=self.static_dir)
                app = SyncApp(self.library, self.listening, self.devices, socket_name(), self.remote, studio=studio,
                              routes=self.routes,
                              player=self.player, cast=self.cast, music_track=self.music_sync_source(), my_music=self.my_music,
                              after_edits=lambda value, _report: self._music_after_change(value), reviews=self.reviews)
                # Danh tính TLS sinh một lần, nằm cạnh tuỳ chọn: đổi nó là mọi thiết bị đã ghép phải ghép lại.
                identity = tls.load_or_create(self.preferences.path.with_name(tls.FILE_NAME))
                self.sync_server = SyncServer(app, host=self.sync_host, port=self.sync_port, identity=identity).start(warm=True)
                self.sync_error = ""
                if self.sync_host == "0.0.0.0":  # máy chủ thật (không phải bài thử chỉ nghe 127.0.0.1)
                    try:
                        self.bluetooth = bluetooth.BluetoothServer(self.sync_server.port, socket_name()).start()
                    except Exception:  # noqa: BLE001 - Bluetooth không bao giờ được làm hỏng đồng bộ qua Wi-Fi
                        self.bluetooth = None
            except OSError as error:
                self.sync_error = f"Không mở được cổng đồng bộ {self.sync_port}: {error.strerror or error}"
        elif not enabled:
            self.sync_error = ""
            self.devices.cancel_pairing()
            self._stop_sync()
        if self.preferences.get().get("syncEnabled") != enabled:
            self.preferences.update({"syncEnabled": enabled})
        return self.sync_view()

    def _stop_sync(self) -> None:
        # Trả lời ngay các lần "hỏi dài" đang treo, rồi mới tắt máy chủ - không để luồng nào đợi 25 giây vô ích.
        self.remote.reset()
        self.player.reset()
        if self.bluetooth is not None:
            self.bluetooth.stop()
            self.bluetooth = None
        if self.sync_server is not None:
            self.sync_server.stop()
            self.sync_server = None

    def close(self) -> None:
        """App đóng: tắt cổng đồng bộ nhưng giữ nguyên lựa chọn của người dùng cho lần mở sau.

        Vỏ Tauri cho host HOST_STOP_GRACE (5 giây, shell/src-tauri/src/main.rs) rồi giết - Windows tắt máy / đăng xuất cũng chỉ chờ cỡ ấy,
        nên nâng hạn ở vỏ không cứu được gì. Thay vào đó: mọi lượt xuất được bảo dừng CÙNG LÚC và chờ chung một hạn `CLOSE_SECONDS`
        (trước đây mỗi loại chờ riêng 3 giây, nối nhau quá 5 giây). Thùng rác cũng dọn nền trong cùng hạn; metadata còn lại
        giúp lần mở sau tiếp tục khi dọn chưa xong."""
        deadline = time.monotonic() + CLOSE_SECONDS
        # Đang gói dự án / xuất M4B / MP3: dừng ở file / khúc kế, dọn file tạm và bản xuất dở - bảo dừng ngay, chờ ở cuối.
        # Xuất .abook đang trộn nhạc nền: huỷ lượt trộn trước, rồi bảo mọi lượt xuất dừng cùng lúc.
        for key, _state in self.bookfile_jobs.running():
            self.cancel_music_export(self.music_key(Path(key)))
        stopping = [*self.projectfile_jobs.stop_all(), *self.m4b_jobs.stop_all(), *self.mp3_jobs.stop_all(),
                    *self.bookfile_jobs.stop_all(), *self.listen_exports.stop_all()]
        self._trash_sweeper.cancel()
        # Đang cài Studio (soát a92 V2): bảo lượt cài dừng cùng lúc - tiến trình con của nó (uv, python tải model) bị giết thay vì
        # sống tiếp mồ côi sau khi host chết, không còn tiến độ hay nút huỷ nào - và chờ chung hạn bên dưới. Lượt dở ghi lại
        # "Đã dừng - bấm Cài tiếp"; lần mở sau làm tiếp từ bước dở.
        studio = self.studio
        if studio is not None:
            studio.stop()
        # Hết hạn "Hoàn tác" hay chưa, đóng app là cuốn vừa xoá vào Thùng rác - trừ cuốn Thùng rác không nhận trọn (Windows sẽ hỏi
        # "xoá hẳn", mà đóng app không được chờ ai bấm): nó ở lại chỗ chờ tới lần mở sau.
        trash_thread = threading.Thread(target=lambda: self.sweep_trash(everything=True, ask=False), name="trash-close", daemon=True)
        trash_thread.start()
        self._stop_sync()
        self.cast.close()
        self.previews.shutdown()
        export_jobs.join_until([trash_thread, *stopping], deadline)
        if studio is not None:
            studio.wait(max(0.0, deadline - time.monotonic()))

    def routes(self) -> dict[str, Any]:
        """Các đường tới máy này cho thiết bị vừa ghép: địa chỉ LAN + cổng đồng bộ, và địa chỉ Bluetooth khi cổng
        Bluetooth đang nghe - điện thoại dùng Wi-Fi khi được, Bluetooth khi không (tự chọn đường)."""
        lan = local_addresses() if self.sync_host == "0.0.0.0" else [self.sync_host]
        port = self.sync_server.port if self.sync_server is not None else self.sync_port
        bluetooth = getattr(self, "bluetooth", None)
        address = str(bluetooth.view().get("address") or "") if bluetooth is not None and bluetooth.view().get("running") else ""
        return {"lan": [host for host in lan if host not in ("127.0.0.1", "0.0.0.0")], "port": int(port), "bluetooth": address}

    def remote_view(self) -> dict[str, Any]:
        """Máy khác đang có sách trên trình phát (PLAYER_RESEARCH #12), kèm những gì máy này biết về cuốn ấy: có trong
        thư viện không (để "Nghe trên máy này") và ảnh bìa. Hai nguồn: điện thoại báo lên cổng đồng bộ (`via` remote), và
        máy đã ghép ở "Máy tính khác" - máy tính hay điện thoại chia sẻ thư viện - do PeerPlayers hỏi nền (`via` peer; sách
        của chúng ở máy này là cuốn ảo, `localBookId`). Giao diện hỏi mỗi 1,5 giây nên ở đây không mở SQLite, không đợi mạng."""
        phones = []
        for phone in self.remote.view() if self.sync_server is not None else []:
            # Dự án hay cuốn nhập từ file (.abook): cả hai nghe được trên máy này ("Nghe trên máy này" + bìa - soát a68 lỗi 6).
            path = self.library.resolve_listenable(phone["bookId"]) if phone["bookId"] else None
            phone["known"] = path is not None
            # điện thoại chưa đổi khoá báo mã kiểu cũ: giao diện luôn nhận mã hiện hành của cuốn
            phone["localBookId"] = book_id(path) if path is not None else None
            phone["cover"] = covers.cover_view(path, phone["localBookId"]) if path is not None else None
            phones.append({**phone, "kind": "phone", "via": "remote"})
        # Điện thoại vừa báo lên đây vừa chia sẻ thư viện: một thanh là đủ. Nhận ra nó bằng tên VÀ đúng cuốn, đúng chương
        # đang phát - hai điện thoại cùng đời máy (cùng tên) đang nghe hai thứ khác nhau thì vẫn là hai thanh.
        reporting = {(phone["name"], phone["bookId"], phone["chapterId"]) for phone in phones}
        for peer in self.peer_players.view():
            if (peer["name"], peer["bookId"], peer["chapterId"]) in reporting:
                continue
            path = remote_books.local_book(self.library.root, peer["device"], peer["bookId"]) if peer["bookId"] else None
            local = book_id(path) if path is not None else None
            if path is None and peer["bookId"] and (own := self.library.resolve_listenable(peer["bookId"])) is not None:
                path, local = own, book_id(own)  # máy kia đang nghe thẳng sách của CHÍNH máy này
            peer["known"] = local is not None
            peer["localBookId"] = local
            peer["cover"] = covers.cover_view(path, local) if path is not None and local is not None else None
            phones.append(peer)
        for device in self.cast.view():
            path = self.library.resolve_listenable(device["bookId"]) if device["bookId"] else None
            device["known"] = path is not None
            device["localBookId"] = device["bookId"] if path is not None else None
            device["cover"] = covers.cover_view(path, device["bookId"]) if path is not None else None
            phones.append(device)
        return {"phones": phones}

    def remote_send(self, device: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            command = remote_command(body, cast=self.cast.owns(device))
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        if self.cast.owns(device):
            try:
                return self.cast.send(device, command)
            except CastError as error:
                raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        entry = self.computers.get(device)
        if entry is None or any(phone["device"] == device for phone in self.remote.view()):
            try:
                return {"id": self.remote.send(device, command)["id"]}
            except LookupError as error:
                raise ApiError(HTTPStatus.CONFLICT, "Máy kia không còn kết nối - mở ABook trên máy ấy rồi thử lại") from error
        if command["action"] == "load":
            # "Phát trên <máy kia>": giao diện gửi mã cuốn của MÁY NÀY; máy kia chỉ phát được sách của chính nó.
            path = self.library.resolve_listenable(command["bookId"])
            remote = remote_books.remote_of(packages.manifest(path)) if path is not None and packages.is_package(path) else None
            if remote is None or remote["computer"] != device:
                raise ApiError(HTTPStatus.CONFLICT, f"{entry['name']} không có cuốn này")
            command["bookId"] = remote["book"]
        try:
            reply = remote_books.player_command(entry, command)
        except remote_books.RemoteError as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        finally:
            self.peer_players.poke(device)
        if reply.get("ok") is False:
            raise ApiError(HTTPStatus.CONFLICT, f"{entry['name']}: {reply.get('message') or 'không làm được lệnh này'}")
        return {"id": str(reply.get("id") or "")}

    # ---- chẩn đoán (webui/diagnostics.py): đọc nhật ký điện thoại đã ghép, và gói nhật ký của chính máy này ----------------------

    def phone_diagnostics(self, device: str, lines: Any = None) -> dict[str, Any]:
        """Bản chẩn đoán của điện thoại đã ghép `device` (remote_books.diagnostics)."""
        if self.computers.get(device) is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Máy này không ghép với máy ấy")
        try:
            count = int(lines) if lines not in (None, "") else remote_books.DIAGNOSTICS_LINES
        except (TypeError, ValueError):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Số dòng nhật ký phải là một con số") from None
        try:
            return diagnostics.redact_report(remote_books.diagnostics(device, count))
        except remote_books.RemoteError as error:
            raise ApiError(HTTPStatus.BAD_GATEWAY, str(error)) from error

    def _diagnostics_folder(self, target: str) -> Path:
        """Nơi lưu file chẩn đoán: thư mục người dùng chọn, không thì "Đã xuất" trong thư viện (như các kiểu xuất)."""
        if target:
            root = Path(target)
        else:
            self.require_library_root()
            root = Path(self.preferences.get()["libraryRoot"]) / "Đã xuất"
        try:
            root.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise ApiError(HTTPStatus.CONFLICT, f"Không tạo được thư mục để lưu: {error.strerror or error}") from error
        return root

    def save_phone_diagnostics(self, device: str, lines: Any, target: str) -> dict[str, Any]:
        """"Lưu nhật ký" của điện thoại: hỏi lại điện thoại rồi ghi bản JSON vào thư mục (tên có tên máy + giờ). Trả {name, folder}."""
        self._mutating()
        report = self.phone_diagnostics(device, lines)
        entry = self.computers.get(device) or {}
        name = re.sub(r"[^\w.-]+", "-", str(entry.get("name") or "dien-thoai"), flags=re.UNICODE).strip("-.")[:40] or "dien-thoai"
        folder = self._diagnostics_folder(target)
        file = folder / f"abook-nhat-ky-{name}-{time.strftime('%Y%m%d-%H%M%S')}.json"
        atomic_write_bytes(file, json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8"))
        return {"name": file.name, "folder": str(folder)}

    def own_diagnostics(self) -> bytes:
        """Gói .zip chẩn đoán của chính máy này (diagnostics.bundle): thông tin máy + đuôi nhật ký, không mã / vân tay / địa chỉ."""
        paired = [{"name": str(item.get("name") or ""), "kind": str(item.get("kind") or ""), "lastSeen": item.get("lastSeen"),
                   "error": str(item.get("error") or "")} for item in self.computers.list()]
        library = self.preferences.get().get("libraryRoot")
        info = diagnostics.machine_info(self.version, Path(library) if library else None, {
            "sync": {"on": self.sync_server is not None, "error": self.sync_error, "devices": len(self.devices.list())},
            "pairedMachines": paired,
        })
        return diagnostics.bundle(info, self.preferences.path.parent / "logs")

    def save_own_diagnostics(self, target: str) -> dict[str, Any]:
        self._mutating()
        folder = self._diagnostics_folder(target)
        file = folder / diagnostics.file_name()
        atomic_write_bytes(file, self.own_diagnostics())
        return {"name": file.name, "folder": str(folder)}

    # Loa / TV (webui/cast.py) dùng đúng đường của trình phát trong app: sách nghe được, file chương, chỗ nghe, bìa.
    def _cast_book(self, value: str) -> dict[str, Any]:
        try:
            return self.listen_book(value)
        except ApiError as error:
            raise CastError(error.message) from None

    def _cast_audio(self, value: str, chapter: int) -> Path | None:
        book = self.library.resolve_listenable(value)
        if book is None:
            return None
        return packages.chapter_file(book, chapter) if packages.is_package(book) else store.chapter_audio_path(book, chapter)

    def _cast_save(self, value: str, chapter: int, seconds: float, duration: float, record: str | None = None) -> None:
        self.listening.progress(value, chapter, seconds, duration, record)  # hồ sơ chốt lúc load: đổi hồ sơ không kéo theo thiết bị
        self.sync_remote_state(value, wait=False)

    def _cast_record(self, value: str) -> str | None:
        return self.listening.active_record(value)

    def _cast_cover(self, value: str) -> Path | None:
        book = self.library.resolve_listenable(value)
        return self.cover_file(book) if book is not None else None

    @staticmethod
    def cover_file(path: Path) -> Path | None:
        """Ảnh bìa như người nghe thấy: dự án và sách của máy khác theo `covers`, cuốn nhập từ file theo lớp sửa."""
        return book_edits.cover_file(path) if packages.is_package(path) else covers.cover_file(path)

    def report_player(self, body: dict[str, Any]) -> dict[str, Any]:
        """Giao diện máy này báo trình phát của nó và treo tới `wait` giây chờ lệnh từ máy đã ghép (như điện thoại báo
        máy tính, sync.Remote). Đồng bộ tắt thì không ai gửi lệnh được: trả ngay `idle`, giao diện thưa lại."""
        if self.sync_server is None:
            return {"commands": [], "idle": True}
        commands = self.player.report(LOCAL_PLAYER, socket_name(), body, body.get("wait", 0))
        return {"commands": [{key: value for key, value in command.items() if key != "at"} for command in commands]}

    # ---- nghe ------------------------------------------------------------------------------------------

    def refresh_remote(self, *, wait: bool = False, patience: float | None = None) -> None:
        """Hỏi lại thư viện của các máy tính khác: chạy nền, tối đa mỗi phút một lần (thư viện được hỏi mỗi vài giây);
        `wait` - ngay (vừa ghép, người dùng bấm làm mới) và đợi xong, tối đa `patience` giây: điện thoại đang ngủ thì việc hỏi
        chạy tiếp ở nền (remote_books chờ nó dậy tới 5 phút) và giao diện xem `waking` của máy ấy."""
        if not self.computers.list():
            return
        finished = threading.Event()

        def run() -> None:
            try:
                remote_books.refresh(self.library.root, self.computers, asked=wait)
                self._send_pending_edits()
            finally:
                self._remote_lock.release()
                finished.set()
        if wait:
            if not self._remote_lock.acquire(timeout=-1 if patience is None else patience):
                return
        elif time.time() - self._remote_refreshed < 60 or not self._remote_lock.acquire(blocking=False):
            return
        self._remote_refreshed = time.time()
        threading.Thread(target=run, name="remote-books", daemon=True).start()
        if wait:
            finished.wait(patience)

    def stop_waiting_computer(self, computer: str) -> dict[str, Any]:
        """Người dùng thôi chờ điện thoại đang ngủ (remote_books.stop_waiting)."""
        remote_books.stop_waiting(computer)
        return self.computers_view()

    def sync_remote_state(self, value: str, *, wait: bool, record: str | None = None) -> None:
        """Chỗ nghe của một cuốn "Trên máy khác", hai chiều: gửi bản của máy này, gộp bản máy kia trả về (theo mốc thời gian
        từng phần, như điện thoại với máy tính). Mở sách: đợi, trần 1,5 giây (máy kia tắt thì trang không đứng chờ). Đang
        nghe / đánh dấu: chạy nền, tối đa mỗi 30 giây một lần - mọi phần mang mốc thời gian, gửi muộn vẫn gộp đúng.
        Gửi theo MÃ HỒ SƠ (`Listening.sync_request`): `record` là hồ sơ nơi gọi đã chốt (trình phát đang phát nó), không nói thì hồ
        sơ đang dùng lúc gọi; lời đáp gộp đúng mã ấy dù người dùng đã đổi hồ sơ trong lúc chờ mạng (`Listening.merge_reply`)."""
        path = self.library.resolve_listenable(value)
        if path is None or not packages.is_package(path):
            return
        book = packages.manifest(path)
        remote = remote_books.remote_of(book)
        if remote is None:
            return
        record = record or self.listening.active_record(value)  # chốt NGAY: thread nền chạy sau có thể gặp hồ sơ khác
        now = time.time()
        key = (value, record or "")
        if not wait and now - self._state_synced.get(key, 0.0) < 30:
            return
        self._state_synced[key] = now

        def resolve(remote_id: str) -> str | None:
            moved = remote_books.local_book(self.library.root, remote["computer"], remote_id)
            return book_id(moved) if moved is not None else None

        def run() -> None:
            # thân yêu cầu dựng lúc chạy (mang cả phần vừa sửa), nhưng của đúng hồ sơ đã chốt: đã xoá / chuyển sách thì không gửi
            request = self.listening.sync_request(value, remote["book"], record)
            if request is None:
                return
            reply = remote_books.exchange_state(book, request, timeout=1.5 if wait else 4)
            if reply is not None:
                self.listening.merge_reply(value, request["record"], reply, remote_book=remote["book"], resolve=resolve)
        if wait:
            run()
        else:
            threading.Thread(target=run, name="remote-state", daemon=True).start()

    def _remote_package(self, value: str) -> Path:
        """Cuốn "Trên máy khác" (cuốn ảo của remote_books); cuốn khác: 409."""
        path = self._listenable(value)
        if not packages.is_package(path) or remote_books.remote_of(packages.manifest(path)) is None:
            raise ApiError(HTTPStatus.CONFLICT, "Cuốn này đã nằm trên máy này")
        return path

    def remote_download(self, value: str, action: str) -> dict[str, Any]:
        """"Tải về máy" một cuốn của máy khác (remote_books.Downloads): `status`, `start` (hay tải tiếp), `cancel`."""
        path = self._remote_package(value)
        if action == "status":
            # Đứt vì máy kia tắt / mất mạng: máy kia lên lại thì tải tiếp luôn (giao diện hỏi tình trạng mỗi vài giây khi đang đứt).
            if not self.read_only:
                self.remote_downloads.resume_interrupted(path, self._computer_answers)
            return self.remote_downloads.status(path)
        self._mutating()
        if action == "cancel":
            return self.remote_downloads.cancel(path)
        try:
            return self.remote_downloads.start(path)
        except remote_books.RemoteError as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error

    def _computer_answers(self, computer: str) -> bool:
        """Máy đã ghép `computer` có trả lời ngay lúc này không (hỏi nhẹ, trần 1,5 giây - không chờ máy ngủ dậy)."""
        entry = self.computers.get(computer)
        return entry is not None and remote_books.reachable(entry, timeout=1.5)

    def computer_reachable(self, computer: str) -> dict[str, Any]:
        """{"reachable"}: máy đã ghép trả lời ngay lúc này không - màn nghe hỏi khi một chương của sách "Trên máy khác" không phát được,
        để nói đúng "máy ấy tắt hay mất mạng" thay vì "file có thể đã bị xoá"."""
        if self.computers.get(computer) is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Máy này không ghép với máy ấy")
        return {"reachable": self._computer_answers(computer)}

    def send_remote_edits(self, value: str) -> dict[str, Any]:
        """"Gửi về máy tính": phần sửa của cuốn của máy tính khác về máy ấy ngay (remote_books.send_edits). Trả `editsSync` mới."""
        self._mutating()
        path = self._remote_package(value)
        if not remote_books.sends_edits(packages.manifest(path)):
            raise ApiError(HTTPStatus.CONFLICT, "Sách này lấy từ máy tính khác - muốn sửa thì sửa ở máy ấy")
        try:
            return remote_books.send_edits(path)
        except remote_books.RemoteError as error:
            raise ApiError(HTTPStatus.BAD_GATEWAY, str(error)) from error

    def _schedule_send_edits(self, value: str) -> None:
        """Hẹn gửi phần sửa của cuốn sau `edits_send_delay` giây; mỗi lần sửa lại dời hẹn (người dùng đang sửa dở thì chưa gửi).
        Gửi hỏng thì thôi: lần làm mới thư viện sau gửi lại."""
        if self.edits_send_delay is None:
            return

        def run() -> None:
            self._edits_timers.pop(value, None)
            path = self.library.resolve_listenable(value)
            if path is not None and packages.is_package(path):
                try:
                    remote_books.send_edits(path)
                except remote_books.RemoteError:
                    pass
        previous = self._edits_timers.pop(value, None)
        if previous is not None:
            previous.cancel()
        timer = threading.Timer(self.edits_send_delay, run)
        timer.daemon = True
        self._edits_timers[value] = timer
        timer.start()

    def _send_pending_edits(self) -> None:
        """Vừa nói chuyện được với các máy đã ghép: gửi nốt phần sửa còn tồn của mọi cuốn của máy tính khác."""
        if self.edits_send_delay is None:
            return
        for path in packages.folders(self.library.root):
            try:
                book = packages.manifest(path)
                if remote_books.sends_edits(book) and remote_books.pending_changes(path):
                    remote_books.send_edits(path)
            except (remote_books.RemoteError, OSError, ValueError):
                continue

    def computers_view(self) -> dict[str, Any]:
        computers = self.computers.list()
        # Danh sách hỏng vừa được làm lại (bản hỏng giữ bên cạnh): nói một dòng thay vì để các máy đã ghép biến mất không lời.
        return {"name": socket_name(), "computers": computers, **({"broken": note} if (note := remote_books.broken_note(self.computers.broken)) else {})}

    def discover_computers(self) -> dict[str, Any]:
        """Máy tính ABook khác đang bật kết nối trong mạng (cùng cách điện thoại tìm máy tính) - để khỏi gõ địa chỉ."""
        paired = {(entry.get("host"), int(entry.get("port") or 0)) for entry in self.computers.list()}
        own_port = self.sync_port if self.sync_server is not None else None
        found = remote_books.discover(exclude_port=own_port)
        return {"found": [{**item, "paired": (item["host"], item["port"]) in paired} for item in found]}

    def pair_computer(self, address: str, code: str, fingerprint: str = "") -> dict[str, Any]:
        """`code`: mã 6 số hay chuỗi ghép (mang vân tay). Mã trơn mà chưa có `fingerprint` người dùng vừa xác nhận: 409 kèm `confirm`
        (vân tay thấy được + 4 nhóm đầu để so với máy kia) - mã chưa gửi đi (remote_books.PairConfirm)."""
        self._mutating()
        try:
            self.computers.pair(address, code, socket_name(),
                                own_port=self.sync_server.port if self.sync_server is not None else None,
                                fingerprint=fingerprint or None)
        except remote_books.PairConfirm as confirm:
            raise ApiError(HTTPStatus.CONFLICT, str(confirm), confirm={
                "fingerprint": confirm.fingerprint, "short": remote_books.short_fingerprint(confirm.fingerprint)}) from confirm
        except remote_books.RemoteError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        self.refresh_remote(wait=True)
        return self.computers_view()

    def paired_bluetooth(self) -> dict[str, Any]:
        """Điện thoại / máy tính đã ghép Bluetooth trong Cài đặt Windows - để chọn đường Bluetooth cho một máy đã ghép qua Wi-Fi."""
        return {"devices": bluetooth.paired_devices()}

    def set_computer_bluetooth(self, computer: str, address: str) -> dict[str, Any]:
        self._mutating()
        try:
            self.computers.set_bluetooth(computer, address)
        except remote_books.RemoteError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        return self.computers_view()

    def unsent_computer_edits(self, computer: str) -> dict[str, Any]:
        """Phần sửa chưa gửi của sách máy tính khác - thứ thôi ghép sẽ xoá (hộp xác nhận hỏi trước): từng cuốn, tổng, và `sendable` =
        máy kia là máy tính (nhận được sửa; điện thoại chia sẻ thư viện thì không). `reachable`: máy kia trả lời NGAY lúc hỏi (chỉ hỏi khi
        có gì để gửi) - trạng thái "thấy lần cuối" của danh sách máy có thể cũ cả phút, hộp nói "Gửi trước" mà máy kia đã tắt."""
        entry = self.computers.get(computer)
        if entry is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Máy này không ghép với máy ấy")
        books = [{"title": item["title"], "changes": item["changes"]} for item in remote_books.unsent_edits(self.library.root, computer)]
        sendable = entry.get("kind") == "computer"
        view: dict[str, Any] = {"books": books, "changes": sum(item["changes"] for item in books), "sendable": sendable}
        # Cái máy này sẽ quên khi thôi ghép (hộp xác nhận nói rõ): số cuốn, MB đã tải, số cuốn đang có chỗ nghe (giữ lại -
        # ghép lại đúng máy ấy là hiện lại, xem Computers.pair).
        cached = remote_books.cached_books(self.library.root, computer)
        places = 0
        for item in cached:
            state = self.listening.get(book_id(item["package"]))
            if state.get("chapters"):
                places += 1
        view["cache"] = {"books": len(cached), "bytes": sum(item["bytes"] for item in cached), "places": places}
        if books and sendable:
            view["reachable"] = remote_books.reachable(entry)
        return view

    def forget_computer(self, computer: str, edits: str = "") -> dict[str, Any]:
        """Thôi ghép. Còn sửa chưa gửi thì từ chối (409), trừ khi `edits` = "send" (gửi hết về máy ấy rồi mới gỡ; hỏng giữa chừng thì không
        gỡ, 502) hay "discard" (người dùng chọn bỏ)."""
        self._mutating()
        try:
            if edits == "send":
                remote_books.send_unsent(self.library.root, computer)
            self.remote_downloads.cancel_computer(computer)
            self.computers.forget(computer, self.library.root, discard=edits == "discard")
        except remote_books.UnsentEdits as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        except remote_books.RemoteError as error:
            raise ApiError(HTTPStatus.BAD_GATEWAY, str(error)) from error
        return self.computers_view()

    def listen_library(self) -> list[dict[str, Any]]:
        """Sách nghe được: mọi sách đã có ít nhất một chương xong - đang sản xuất cũng nghe được phần đã xong. Sách vừa
        tạo, đang làm mà chưa có chương nào, cũng có mặt (chưa nghe được) - người mới tạo sách hỏi "sách của tôi đâu?"."""
        self.refresh_remote()
        books = []
        toolchain = self.capabilities()["toolchain"]  # một lần cho cả danh sách

        def capabilities_of(path: Path) -> dict[str, bool]:
            return {**self.capabilities(path), "toolchain": toolchain}

        for path in self.library.projects():
            try:
                summary = self.summary(path)
            except Exception:  # noqa: BLE001 - sách hỏng thì phía Studio báo; phía Nghe bỏ qua
                continue
            if not listen_view.on_shelf(summary, bool(summary.get("running") or summary.get("starting"))):
                continue
            view = listen_view.book(path, summary["id"], summary, self.listening.get(summary["id"], omit=HEAVY_KEYS),
                                    with_chapters=False)
            view["eta"] = summary.get("eta")
            view["capabilities"] = capabilities_of(path)
            books.append(view)
        for path in self.library.packages():
            value = book_id(path)
            try:
                view = packages.listen(path, value, self.listening.get(value, omit=HEAVY_KEYS), with_chapters=False)
                self._built_workshop(view, path)
                view["capabilities"] = capabilities_of(path)
                if view["capabilities"].get("sync"):  # cuốn của máy tính khác: phần sửa chưa gửi về máy ấy, kết quả lần gửi trước
                    view["editsSync"] = remote_books.edits_state(path)
            except Exception:  # noqa: BLE001 - MỘT cuốn hỏng (book.json sai kiểu, file mất...) không được kéo sập cả thư viện
                log.warning("Bỏ qua cuốn không đọc được trong thư viện: %s", path, exc_info=True)
                continue
            books.append(view)
        books.sort(key=lambda item: ((item["state"].get("last") or {}).get("at") or 0, item.get("updatedAt") or 0),
                   reverse=True)
        return books

    def _built_workshop(self, view: dict[str, Any], path: Path) -> None:
        """Cuốn chờ xưởng đã được “Dựng xưởng”: `projectFile.built` = mã dự án (nếu dự án còn trong thư viện) - giao diện mời mở nó
        thay vì dựng thêm một cái nữa. Sách chỉ-chữ ("Làm sách nói từ cuốn này") thì `studioProject`."""
        info = view.get("projectFile")
        if isinstance(info, dict) and info.get("workshop") == "pending":
            made = workshop.built(path)
            info["built"] = made if made and self.library.resolve(made) is not None else None
        if view.get("stage") == packages.TEXT_STATE:
            made = workshop.built(path)
            view["studioProject"] = made if made and self.library.resolve(made) is not None else None

    def build_workshop(self, value: str) -> dict[str, Any]:
        """“Dựng xưởng” (workshop.py): cuốn sách đang chờ xưởng thành một dự án Studio mới, chưa chạy."""
        self._mutating()
        path = self._listenable(value)
        if not self.capabilities()["toolchain"]:
            raise ApiError(HTTPStatus.CONFLICT, "Cần cài Studio để dựng xưởng")
        try:
            with self._undo_new_books() as made:
                # Voices, names, cover and wishes are written after the project is made: a failure there removes it again.
                def create(paths: list[str], title: str, narrator: str) -> Path:
                    made.append(self._create_book({"narrator": narrator}, paths, title, None))
                    return made[-1]

                result = workshop.build(path, self.library.root, create)
        except workshop.WorkshopError as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        except ValueError as error:  # dây chuyền từ chối tạo (không có chữ nào dùng được...)
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        project = result.pop("project")
        return {"id": book_id(project), **result}

    def listen_book(self, value: str) -> dict[str, Any]:
        path = self._listenable(value)
        self.sync_remote_state(value, wait=True)
        if packages.is_package(path):
            view = packages.listen(path, value, self.listening.get(value))
            self._built_workshop(view, path)
            # Bản của máy này bị bản máy đã ghép gửi tới thay (người nói, cách đọc): báo cụ thể, Hoàn tác được (package_share.notices).
            view["editsNotices"] = package_share.notices(path)
        else:
            view = listen_view.book(path, value, self.summary(path), self.listening.get(value))
        view["records"] = self.listening.records(value)  # hồ sơ nghe gắn với cuốn này (webui/listening.py)
        view["capabilities"] = self.capabilities(path)
        if view["capabilities"].get("sync"):
            view["editsSync"] = remote_books.edits_state(path)
        return view

    def voices(self) -> list[dict[str, Any]]:
        from ..voice_catalog import DEFAULT_NARRATOR_BY_GENDER, narrator_presets

        defaults = set(DEFAULT_NARRATOR_BY_GENDER.values())
        return [
            {
                "name": preset["name"],
                "gender": {"male": "Nam", "female": "Nữ"}.get(preset["gender"], ""),
                "region": preset["region"],
                "style": {"tu_nhien": "Tự nhiên", "doc_truyen": "Kể chuyện"}.get(preset["style"], preset["style"]),
                "recommended": preset["name"] in defaults,
                "preview": preview_file(preset["name"]) is not None,
            }
            for preset in narrator_presets()
        ]

    def voice_file(self, name: str) -> Path | None:
        return preview_file(name)


# ---- HTTP ------------------------------------------------------------------------------------------------

Route = tuple[str, re.Pattern[str], Callable[..., Any]]


LOCAL_PATH = re.compile(r"^(?:[A-Za-z]:[\\/]|[\\/]{2})")


def is_local_path(value: Any) -> bool:
    """Chuỗi trông như đường dẫn tuyệt đối của Windows trên máy này (ổ đĩa hay UNC)."""
    return isinstance(value, str) and LOCAL_PATH.match(value) is not None


LOCAL_PATH_IN_TEXT = re.compile(r"""(?:[A-Za-z]:[\\/]|\\\\)[^\n'"“”]*""")


def without_local_text(text: str) -> str:
    """Câu báo cho thiết bị ở xa không mang đường dẫn trên máy này (có tên người dùng Windows): mỗi đường tìm thấy chỉ còn tên file / thư mục cuối."""
    return LOCAL_PATH_IN_TEXT.sub(lambda found: PureWindowsPath(found.group().rstrip(" .,;:)")).name, text)


def without_local_paths(value: Any) -> Any:
    """Lời đáp cho Studio từ xa không mang đường dẫn trên máy này (thư mục thư viện, thư mục từng dự án - có tên người dùng Windows):
    bỏ `path` của từng cuốn (mục có `id`), để trống `libraryRoot` / `libraryRootSeen` và `root` của thư viện (soát a27 lỗi 10), bỏ `folder`
    và chỉ giữ TÊN của `file` (kết quả xuất, tiến độ: thiết bị ở xa chỉ cần biết file nào, nó nằm ở máy tính - soát a33 lỗi 5). Chương nguồn
    thiết bị cần gửi lại để tạo sách là tham chiếu `up:` / `ref:` (remote_sources.py), không phải đường dẫn: các đường gửi lên / tách chương /
    quét tự đổi sang tham chiếu trước khi trả lời, nên đường dẫn nào còn sót ở đây là bị bỏ."""
    if isinstance(value, list):
        return [without_local_paths(item) for item in value]
    if not isinstance(value, dict):
        return value
    out: dict[str, Any] = {}
    for key, item in value.items():
        if key == "path" and "id" in value:
            continue
        if key == "folder" and is_local_path(item):
            continue
        out[key] = PureWindowsPath(item).name if key in {"file", "target"} and is_local_path(item) else without_local_paths(item)
    for key in ("libraryRoot", "libraryRootSeen", "root") if "libraryRoot" in out or "books" in out else ():
        if isinstance(out.get(key), str):
            out[key] = ""
    return out


def _overrides_busy() -> ApiError:
    return ApiError(HTTPStatus.SERVICE_UNAVAILABLE, "Yêu cầu cũ vẫn còn; danh sách bị khoá nên chưa lưu — bạn thử lại sau vài giây.")


def _serialized_per_book(method: Callable[..., None]) -> Callable[..., None]:
    """Đường ghi yêu cầu của người nghe (overrides.json, aliases.json): cả lần đọc-sửa-ghi chạy dưới khoá ghi của dự án, nên ba lần
    bấm sát nhau không nuốt nhau (soát UX a32, lỗi 9). Sách không tìm thấy thì để chính đường ấy báo lỗi."""

    @functools.wraps(method)
    def wrapper(self: Handler, query: dict[str, list[str]], value: str, *rest: str) -> None:
        try:
            path = self.app._book(value)
        except ApiError:
            method(self, query, value, *rest)
            return
        with listener_overrides.edit_turn(path):
            try:
                book_wishes.guard_overrides(path)
            except notices.Unreadable as error:
                raise _overrides_busy() from error
            method(self, query, value, *rest)

    return wrapper


CLIP_STREAM_TYPE = "application/vnd.abook.clipstream"


class ClipStream:
    """Phát một clip đang được đọc về trình phát (`POST /api/readaloud/clip` có `stream: true`, [readaloud.StreamListener]): lời đáp 200 `chunked` chỉ mở khi byte tiếng đầu tiên về
    (trước đó lỗi vẫn là JSON như thường). Mỗi bản ghi = 1 byte loại + 4 byte độ dài (big-endian) + nội dung, một khúc chunked một bản ghi, đẩy đi ngay:
    `A` byte MP3 (nối thẳng vào phần trước), `W` JSON `{"words", "duration_ms", "heard_ms"}` (mốc tạm, thay bản trước; `heard_ms` = mốc hết chữ thật cuối cùng - chữ bắt đầu từ đó trở đi là chữ chưa tới), `E` JSON `{"url", "duration_ms", "words"}` (cuối) rồi hết,
    `X` JSON `{"message", "reason"}` (lỗi sau khi đã phát) rồi hết, `C` JSON `{"word"}` (một mảnh giữa clip hỏng: tiếng sẽ dừng trước chữ hiện `word` của clip, phần trước vẫn về hết rồi mới tới X - uxfix63).
    Giọng trên máy (readaloud/local_stream.py, chỉ khi trình phát nói nhận được - `local`): `M` JSON `{"mime"}` trước `A` đầu = kiểu tiếng (không có = MP3 như Edge; giọng trên máy:
    FLAC trong MP4 phân mảnh), `E` có thêm `"exact": false` khi tiếng đã phát luồng khác clip cuối (bù độ to cả clip) - trình phát chuyển sang file cuối tại chỗ đang nghe.
    `speed`: tốc độ phát của người nghe (giọng trên máy chờ đủ tiếng để không đứt giữa chừng); `reach`: lúc (time.perf_counter) người nghe hết tiếng trước đoạn này -
    từ đó giọng trên máy gửi ngay khúc đã đọc xong (local_stream.LocalStream; inf = không biết).
    Người nghe đóng kết nối giữa chừng: thôi ghi, việc đọc vẫn làm xong (clip vào bộ đệm, đoạn ấy nghe lại được)."""

    def __init__(self, handler: Handler, *, local: bool = False, speed: float = 1.0, reach: float = math.inf) -> None:
        self.handler = handler
        self.local = local
        self.speed = speed
        self.reach = reach
        self.sent = False  # đã mở lời đáp 200 (từ đó chỉ còn bản ghi, không còn JSON thường)
        self.exact = True
        self._broken = False

    def started(self) -> None:
        self.sent = True
        h = self.handler
        try:
            h.send_response(HTTPStatus.OK)
            h.send_header("Content-Type", CLIP_STREAM_TYPE)
            h.send_header("Transfer-Encoding", "chunked")
            h.send_header("Cache-Control", "no-store")
            h.end_headers()
        except OSError:
            self._lost()

    def audio(self, data: bytes) -> None:
        self._record(b"A", data)

    def words(self, words: list[list[int]], duration_ms: int, heard_ms: int = 0) -> None:
        self._record(b"W", json.dumps({"words": words, "duration_ms": duration_ms, "heard_ms": heard_ms}, separators=(",", ":")).encode("utf-8"))

    def cut(self, word: int) -> None:
        self._record(b"C", json.dumps({"word": word}).encode("utf-8"))

    def format(self, mime: str) -> None:
        self._record(b"M", json.dumps({"mime": mime}).encode("utf-8"))

    def replaced(self) -> None:
        self.exact = False

    def finish(self, payload: dict[str, Any]) -> None:
        payload = payload if self.exact else {**payload, "exact": False}
        self._record(b"E", json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        self._chunk(b"")

    def fail(self, message: str, reason: str) -> None:
        self._record(b"X", json.dumps({"message": message, "reason": reason}, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        self._chunk(b"")

    def _record(self, kind: bytes, payload: bytes) -> None:
        self._chunk(kind + len(payload).to_bytes(4, "big") + payload)

    def _chunk(self, data: bytes) -> None:
        if self._broken:
            return
        try:
            self.handler.wfile.write(f"{len(data):x}\r\n".encode("ascii") + data + b"\r\n")  # data rỗng = khúc cuối (0\r\n\r\n)
            self.handler.wfile.flush()
        except OSError:
            self._lost()

    def _lost(self) -> None:
        self._broken = True
        self.handler.close_connection = True


def _package_texts(app: Any, book: str) -> Any:
    """Chữ từng chương của cuốn nhập từ file, theo thứ tự, đọc lười."""
    path = app._listenable(book)
    chapters = packages.edited_manifest(path).get("chapters") or [] if packages.is_package(path) else []
    ids = [chapter["id"] for chapter in chapters if isinstance(chapter, dict) and isinstance(chapter.get("id"), int)]
    return (text for text in (packages.chapter_text(path, chapter) for chapter in ids) if text)


class Handler(BaseHTTPRequestHandler):
    server_version = "ABook"
    protocol_version = "HTTP/1.1"
    app: App
    port: int

    # Không in log ra stderr: server sống trong pythonw, không có console.
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    # ---- khung chung -----------------------------------------------------------------------------------

    def _allowed_host(self) -> bool:
        host = (self.headers.get("Host") or "").lower()
        return host in {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}

    def _same_origin(self) -> bool:
        """Yêu cầu không đến từ trang web khác, ở MỌI chế độ (soát bảo mật 12-11): `--dev` không có mã phiên, nên trang lạ mở trong
        trình duyệt từng POST được vào đây. `Sec-Fetch-Site` (nếu trình duyệt gửi) phải là same-origin / none; `Origin` (nếu có) phải
        đúng máy chủ này - `null` (iframe sandbox, file://) cũng bị từ chối. Không có cả hai: không phải trình duyệt (Studio từ xa
        chuyển tiếp, công cụ dòng lệnh), không có gì tự gửi kèm để lợi dụng. Vite dev đổi Origin của chính nó (ui/vite.config.ts)."""
        fetch_site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
        if fetch_site and fetch_site not in ("same-origin", "none"):
            return False
        origin = self.headers.get("Origin")
        if origin is None:
            return True
        return origin.strip().lower().rstrip("/") in {f"http://127.0.0.1:{self.port}", f"http://localhost:{self.port}"}

    def _authorized(self, query: dict[str, list[str]]) -> bool:
        token = self.app.token
        if token is None:
            return True
        supplied = self.headers.get("X-Ebook-Token") or (query.get("t") or [""])[0]
        return secrets.compare_digest(supplied, token)

    def _send_json(self, status: int, payload: Any) -> None:
        if self._remote():
            payload = without_local_paths(payload)
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self, limit: int = MAX_BODY) -> dict[str, Any]:
        if not self._same_origin():
            raise ApiError(HTTPStatus.FORBIDDEN, "Yêu cầu không đến từ giao diện ABook")
        # Chỉ JSON, kể cả thân rỗng: `text/plain` / form là "simple request" trình duyệt gửi đi không cần hỏi trước (preflight) -
        # trang lạ dùng chúng để lén gửi lệnh (soát bảo mật 12-11). Giao diện luôn gửi application/json.
        if (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower() != "application/json":
            raise ApiError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Yêu cầu phải gửi dạng JSON")
        if lacks_length(self):  # chunked: không có Content-Length thì thân đọc ra rỗng và lời báo lỗi nói sai chỗ
            raise ApiError(HTTPStatus.LENGTH_REQUIRED, LENGTH_REQUIRED)
        length = int(self.headers.get("Content-Length") or 0)
        if length > limit:
            raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Yêu cầu quá lớn")
        if not length:
            return {}
        try:
            raw = self.rfile.read(length)
            self._body_read = True
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise ApiError(HTTPStatus.BAD_REQUEST, "JSON không hợp lệ") from exc
        return data if isinstance(data, dict) else {}

    def _send_file(self, path: Path, *, cache: bool = False) -> None:
        size = path.stat().st_size
        content_type = (TYPES.get(path.suffix.lower()) or music_plan.TRACK_TYPES.get(path.suffix.lower())
                        or mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        start, end = 0, size - 1
        status = HTTPStatus.OK
        match = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range") or "")
        if match and size:
            first, last = match.groups()
            if first:
                start = int(first)
                end = min(int(last), size - 1) if last else size - 1
            elif last:
                start = max(0, size - int(last))
            if start > end or start >= size:
                self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            status = HTTPStatus.PARTIAL_CONTENT
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if status == HTTPStatus.PARTIAL_CONTENT:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "public, max-age=31536000, immutable" if cache else "no-cache")
        self.end_headers()
        if self.command == "HEAD":
            return
        with path.open("rb") as handle:
            handle.seek(start)
            remaining = end - start + 1
            while remaining > 0:
                chunk = handle.read(min(CHUNK, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def _remote(self) -> bool:
        """Yêu cầu do Studio từ xa chuyển tới (remote_studio.forward gắn header): thiết bị ở xa không được chỉ đường
        dẫn tuỳ ý trên máy này - kể cả đường UNC, thứ khiến Windows tự nối SMB tới máy khác (soát bảo mật 28-09)."""
        return self.headers.get(REMOTE_HEADER) == "1"

    def _ref_sources(self, raw: Iterable[Any]) -> dict[str, str]:
        """{tham chiếu: đường thật} cho các `ref:...` / `up:...` trong `raw` (webui/remote_sources.py). `ref:`: máy tính tự liệt kê file của
        cuốn ấy (mỗi cuốn một lần) và kiểm tên file ở vị trí đó khớp: thư mục truyện đổi giữa hai lần bấm thì báo, không đọc nhầm chương
        khác. `up:`: nối vào thư mục tải lên (từng tầng đã được `parse` kiểm, nên không ra ngoài được)."""
        listed: dict[tuple[str, str], list[Path]] = {}
        out: dict[str, str] = {}
        for item in raw:
            found = remote_sources.parse(str(item))
            if found is None:
                continue
            kind, book, number, name = found
            if kind == remote_sources.UPLOAD:
                out[str(item)] = str(self._upload_source(name))
                continue
            files = listed.get((kind, book))
            if files is None:
                files = listed[(kind, book)] = self.app.source_files(kind, book)
            if number >= len(files) or files[number].name != name:
                raise ApiError(HTTPStatus.CONFLICT, "Các chương đã đổi — bạn mở lại trang rồi thử lại.")
            out[str(item)] = str(files[number])
        return out

    def _upload_source(self, relative: str) -> Path:
        """Đường thật của `up:<relative>`, đã kiểm nằm trong "Nguồn tải lên" của thư viện sau khi phân giải liên kết / junction (đích là thư mục thì
        cả các liên kết con trực tiếp của nó): 403 kèm lý do, trước khi chạm vào file."""
        try:
            path = remote_sources.upload_path(relative, self._uploads())
            if path.is_dir():
                actions.check_upload_folder(self._uploads(), path)
            return path
        except actions.UploadEscape as error:
            raise ApiError(HTTPStatus.FORBIDDEN, str(error)) from error

    def _upload_root(self, *folders: str) -> Path:
        """Thư mục ghi của nguồn tải lên (`folders` dưới "Nguồn tải lên"), đã phân giải và kiểm không ra ngoài thư viện."""
        try:
            return actions.contained_upload(self._uploads(), self._uploads().joinpath(*folders))
        except actions.UploadEscape as error:
            raise ApiError(HTTPStatus.FORBIDDEN, str(error)) from error

    def _uploads(self) -> Path:
        """Thư mục các chương thiết bị ở xa gửi lên / tách ra (actions.UPLOAD_FOLDER trong thư viện)."""
        return Path(self.app.preferences.get()["libraryRoot"]) / actions.UPLOAD_FOLDER

    def _source_paths(self, raw: Any) -> list[str]:
        """Các file nguồn của một lời gọi tạo sách. Từ xa: chỉ tham chiếu (remote_sources.py) - `up:...` cho file đã gửi lên máy tính, `ref:redo:...`
        cho chương của "Sửa thiết lập" (thiết bị không biết đường dẫn nào
        trên máy tính) - đổi ra đường thật ở đây. Đường dẫn trần, kể cả đường UNC, bị từ chối mà không chạm đĩa hay mạng."""
        paths = [str(item) for item in (raw or [])]
        if not self._remote():
            return paths
        refs = self._ref_sources(paths)
        if not all(path in refs for path in paths):
            raise ApiError(HTTPStatus.FORBIDDEN, "Từ xa chỉ dùng được các chương đã gửi lên máy tính")
        return [refs[path] for path in paths]

    def _source_ref(self, path: Path) -> str:
        """Thứ trả cho thiết bị về file / thư mục vừa ghi vào thư mục tải lên: đường thật cho cửa sổ app trên máy tính, `up:...`
        (remote_sources.py) cho thiết bị ở xa - nó gửi lại đúng chuỗi ấy để quét, tách chương, tạo sách."""
        if not self._remote():
            return str(path)
        found = remote_sources.make_upload(path, self._uploads())
        if found is None:  # tên tầng lạ: file đã ghi nhưng không nói được cho thiết bị
            raise ApiError(HTTPStatus.BAD_REQUEST, "Tên file hay thư mục này không dùng được - đổi tên rồi gửi lại")
        return found

    def _hide_sources(self, result: dict[str, Any], raw: Any) -> dict[str, Any]:
        """Kết quả quét cho thiết bị ở xa: chương nào đến từ một `ref:...` / `up:...` của yêu cầu thì trả lại đúng tham chiếu ấy thay cho
        đường thật; file / thư mục con khác nằm trong thư mục tải lên thành `up:...`; đường nào còn lại chỉ còn tên file."""
        refs = self._ref_sources(str(item) for item in (raw or []))
        uploads = self._uploads()
        back: dict[str, str] = {}
        for ref, real in refs.items():
            back[real] = back[os.path.normcase(str(Path(real).resolve()))] = ref

        def alias(text: Any) -> Any:
            if not isinstance(text, str):
                return text
            found = back.get(text) or back.get(os.path.normcase(str(Path(text).resolve())))
            if found:
                return found
            if not is_local_path(text):
                return text
            return remote_sources.make_upload(text, uploads) or PureWindowsPath(text).name

        for row in result.get("files", []):
            row["path"] = alias(row["path"])
        for key in ("missing", "skipped", "subfolders"):
            result[key] = [alias(item) for item in result.get(key, [])]
        for key in ("errors", "notes"):  # lời báo viết cho người đọc, nhưng lỗi hệ thống lạ vẫn có thể kèm đường dẫn của máy này
            result[key] = [without_local_text(item) if isinstance(item, str) else item for item in result.get(key, [])]
        proposal = result.get("volumes")
        if isinstance(proposal, dict):
            if proposal.get("order"):
                proposal["order"] = [alias(item) for item in proposal["order"]]
            for volume in proposal.get("volumes", []):
                volume["startPath"] = alias(volume.get("startPath"))
        return result

    def _target(self, body: dict[str, Any]) -> str:
        """Nơi xuất: từ xa luôn là thư mục mặc định trong thư viện, không bao giờ một đường do thiết bị ở xa chỉ."""
        return "" if self._remote() else str(body.get("target") or "").strip()

    def _export_root(self, body: dict[str, Any]) -> Path:
        """Thư mục mọi kiểu xuất ghi vào: nơi người dùng chọn (`target`), không thì "Đã xuất" trong thư viện. Ghi nhớ TRƯỚC khi ghi gì
        (`export_folders`): app tắt ngang giữa lượt xuất thì lần mở sau còn biết chỗ dọn file tạm (`sweep_export_leftovers`)."""
        target = self._target(body)
        if target:
            root = Path(target)
        else:
            self.app.require_library_root()
            root = Path(self.app.preferences.get()["libraryRoot"]) / "Đã xuất"
        self.app.export_folders.remember(root)
        return root

    def _static(self, path_text: str) -> None:
        root = self.app.static_dir
        relative = unquote(path_text).lstrip("/") or "index.html"
        if "\\" in relative or ":" in relative:
            relative = "index.html"  # `\\máy\share` thành đường UNC: Windows nối SMB trước khi `relative_to` kịp chặn
        candidate = (root / relative).resolve()
        try:
            candidate.relative_to(root.resolve())
        except ValueError:
            candidate = root / "index.html"
        if not candidate.is_file():
            candidate = root / "index.html"
        if not candidate.is_file():
            # Cửa sổ app (desktop.py) mở thẳng trang này: nói cách sửa bằng trang đọc được, không phải JSON thô.
            body = MISSING_UI_PAGE.encode("utf-8")
            self.send_response(HTTPStatus.SERVICE_UNAVAILABLE)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self._send_file(candidate, cache="/assets/" in candidate.as_posix())

    # ---- định tuyến ------------------------------------------------------------------------------------

    def _dispatch(self, method: str) -> None:
        self._body_read = False
        try:
            self._route(method)
        finally:
            self._drain_body()

    def _drain_body(self) -> None:
        """Thân yêu cầu mà handler không đọc (nút Huỷ, "Tải công cụ"... giao diện vẫn gửi `{}`) nằm lại trong kết nối giữ sống: không bỏ đi thì yêu cầu kế
        tiếp trên kết nối ấy đọc ra dòng đầu `{}GET /...` và nhận 501."""
        if self._body_read or lacks_length(self):  # chunked: không giải mã, không đọc - đóng kết nối sau câu trả lời
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY:
            self.close_connection = True  # thân lớn / hỏng: không đọc, đóng kết nối sau câu trả lời
        elif length:
            self.rfile.read(length)

    def _route(self, method: str) -> None:
        parts = urlsplit(self.path)
        query = parse_qs(parts.query)
        try:
            if not self._allowed_host():
                raise ApiError(HTTPStatus.FORBIDDEN, "Host không hợp lệ")
            if not self._same_origin():
                raise ApiError(HTTPStatus.FORBIDDEN, "Yêu cầu không đến từ giao diện ABook")
            path = parts.path
            if not (path.startswith("/api/") or path.startswith("/media/")):
                if method not in ("GET", "HEAD"):
                    raise ApiError(HTTPStatus.METHOD_NOT_ALLOWED, "Không hỗ trợ")
                self._static(path)
                return
            if not self._authorized(query):
                raise ApiError(HTTPStatus.UNAUTHORIZED, "Thiếu mã phiên")
            for verb, pattern, handler in ROUTES:
                if verb != method and not (verb == "GET" and method == "HEAD"):
                    continue
                match = pattern.fullmatch(path)
                if match:
                    groups = [unquote(group) for group in match.groups()]
                    handler(self, query, *groups)
                    return
            raise ApiError(HTTPStatus.NOT_FOUND, "Không có đường dẫn này")
        except ApiError as error:
            self._send_json(error.status, {"error": error.message, **error.extra})
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            return
        except FileNotFoundError as error:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Không thấy file: {error}"})
        except ValueError as error:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        except sqlite3.DatabaseError as error:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": broken_reason(error)})
        except (FileLockUnavailable, notices.Unreadable) as error:
            self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(error), "retryable": True})
        except OSError as error:
            # Thư viện / thư mục xuất chỉ đọc, ổ đầy (soát a28 lỗi 10): nói tên thư mục và việc nên làm, không dán lỗi Python.
            if not humanize.is_write_problem(error):
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"{type(error).__name__}: {error}"})
            else:
                self._send_json(HTTPStatus.INSUFFICIENT_STORAGE, {"error": humanize.write_error(error)})
        except Exception as error:  # noqa: BLE001 - lỗi bất kỳ vẫn phải về thành JSON cho giao diện
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"{type(error).__name__}: {error}"})

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_HEAD(self) -> None:  # noqa: N802
        self._dispatch("HEAD")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def do_PUT(self) -> None:  # noqa: N802
        self._dispatch("PUT")

    def do_DELETE(self) -> None:  # noqa: N802
        self._dispatch("DELETE")

    # ---- các đường dẫn ---------------------------------------------------------------------------------

    def get_app(self, query: dict[str, list[str]]) -> None:
        prefs = self.app.preferences.get()
        # `?book=<mã>`: khả năng của máy này với CUỐN ấy (workshop, link); không có thì chỉ `toolchain` có nghĩa.
        wanted = (query.get("book") or [""])[0]
        located = self.app.library.resolve_listenable(wanted) if wanted else None
        self._send_json(HTTPStatus.OK, {
            "capabilities": self.app.capabilities(located),
            "version": self.app.version,
            "readOnly": self.app.read_only,
            "dialogs": self.app.dialogs is not None,
            # App Windows đóng gói: bản mới vỏ tìm thấy ({version, notes}), hay None; Studio đã cài chưa (None: bản dev,
            # Studio chính là runtime cạnh mã nguồn).
            "update": self.app.update,
            "canCheckUpdate": self.app.shell is not None,
            "studio": None if self.app.studio is None else {"installed": self.app.studio.installed(),
                                                             "outdated": bool(self.app.studio.outdated()),
                                                             "damaged": bool(self.app.studio.damaged()),
                                                             # Bước nào mất file (id trong studio_setup.STEPS): lời lỗi phân biệt "mất model" với "Ollama chưa chạy".
                                                             "damagedSteps": self.app.studio.damaged()},
            "libraryRoot": prefs["libraryRoot"],
            "theme": prefs["theme"],
            "playbackRate": prefs["playbackRate"],
            "volume": prefs["volume"],
            "sleepFadeSeconds": prefs.get("sleepFadeSeconds", 30),
            "sleepExtendMinutes": prefs.get("sleepExtendMinutes", 10),
            "sleepSchedule": prefs.get("sleepSchedule"),
            "lastSleep": prefs.get("lastSleep"),
            # File trạng thái hỏng đã được giữ lại lúc mở app (notices.keep_broken): giao diện báo một lần.
            "notices": notices.NOTICES.all(),
            "libraryMoveRecovery": getattr(self.app, "library_move_recovery", None),
        })

    def get_library(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.library_view())

    def get_book(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.book_view(value))

    def get_pending_changes(self, _query: dict[str, list[str]], value: str) -> None:
        # Hộp xem trước của nút "Áp dụng N thay đổi": từng thay đổi, số câu / chương thu lại, thời gian ước (store.pending_details).
        # Cuốn không có xưởng: danh sách ý muốn đang chờ Studio trong lớp sửa (book_wishes.pending_details).
        project = self.app._editable(value)
        if packages.is_package(project):
            self._send_json(HTTPStatus.OK, book_wishes.pending_details(project, book_edits.load(project).get("wishes")))
            return
        with closing(store.connect(project)) as connection:
            row = connection.execute("SELECT updated_at FROM book WHERE id=1").fetchone()
        since = store.changes_since(project, float(row["updated_at"] or 0) if row is not None else 0.0)
        self._send_json(HTTPStatus.OK, store.pending_details(project, since))

    def get_wishes(self, _query: dict[str, list[str]], value: str) -> None:
        # Trang đọc của cuốn không có xưởng: câu nào đang có ý muốn chờ Studio (book_wishes.by_line). Cuốn có xưởng ghi thẳng
        # yêu cầu vào dự án (overrides.json) nên không có ý muốn nào ở đây.
        project = self.app._editable(value)
        wishes = book_edits.load(project).get("wishes") if packages.is_package(project) else None
        self._send_json(HTTPStatus.OK, book_wishes.by_line(project, wishes))

    @_serialized_per_book
    def post_pending_withdraw(self, _query: dict[str, list[str]], value: str) -> None:
        # Bỏ một thay đổi khỏi hộp "Áp dụng N thay đổi" trước khi áp (soát UX a6 01-10: muốn bỏ một mục thì phải đi tìm lại
        # đúng thẻ / đúng câu ở ba tab khác nhau). Bỏ được MỌI LÚC như "Hoàn tác" trên thông báo (soát a89 T2: trước đây đang chạy thì bắt bấm "Tạm
        # dừng"): dây chuyền chỉ đọc yêu cầu ở ranh giới chương, chụp một lần rồi áp từ bản chụp, nên yêu cầu đã rút thì lần quét sau không thấy;
        # còn yêu cầu nó đã đưa vào sách (chỉ có thể xảy ra lúc đang chạy) thì dưới đây hỏi sổ (`already_applied`) và nói thật, như `_withdraw`. Yêu cầu từng thay một yêu cầu cũ
        # thì yêu cầu cũ trở lại.
        self.app._mutating()
        path = self.app._editable(value)
        package = packages.is_package(path)
        body = self._body()
        section, key = str(body.get("section") or ""), str(body.get("key") or "")
        try:
            requested_at = float(body.get("requestedAt") or 0)
        except (TypeError, ValueError):
            requested_at = 0.0
        if section not in ("pronunciations", "speakers", "lines", "voices", "retakes", "cast_undos") or not key or requested_at <= 0:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu thay đổi cần bỏ")
        group = ([str(item) for item in body.get("keys") or [] if isinstance(item, str)][:5000]
                 if section in store.BY_CLICK else [])
        if package:
            mine = book_wishes.made_at(path, section, group or [key], requested_at)
        else:
            mine = listener_overrides.requests_made_at(listener_overrides.read_overrides(path), section, group or [key], requested_at)
        if not mine:
            raise ApiError(HTTPStatus.CONFLICT, "Thay đổi này vừa được thay bằng một lựa chọn sau - mở lại hộp để xem.")
        running = self.app.runner.running(path) or self.app.jobs.starting(path)
        if not package and running and section in WITHDRAW_APPLIED and store.already_applied(path, section, mine):
            raise ApiError(HTTPStatus.CONFLICT, WITHDRAW_APPLIED[section])  # máy vừa áp nó (ranh giới chương rơi đúng lúc này)
        if package:
            book_wishes.withdraw(path, section, list(mine), requested_at)  # cả bí danh của lần "Gộp vào…" ấy
        else:
            # "Thu lại cả chương" là một nhóm: bỏ cả nhóm - chỉ những câu còn đúng lần bấm ấy; "Gộp vào…" bỏ luôn bí danh cùng mốc.
            cancelled.withdraw_folded(path, section, list(mine), requested_at, now=time.time())
        self._send_json(HTTPStatus.OK, {"withdrawn": len(mine)})

    @_serialized_per_book
    def post_edits_notice(self, _query: dict[str, list[str]], value: str, verb: str) -> None:
        # Lời báo "máy kia đã đổi … từ X sang Y" của cuốn nhập từ file (package_share): "undo" đặt lại bản của máy này, "dismiss" chỉ bỏ lời báo
        # (`id` trống: bỏ hết).
        self.app._mutating()
        path = self.app._editable(value)
        if not packages.is_package(path):
            raise ApiError(HTTPStatus.NOT_FOUND, "Cuốn này không có lời báo nào")
        notice = str(self._body().get("id") or "")
        if verb == "undo":
            try:
                package_share.undo_notice(path, notice)
            except LookupError as error:
                raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
            except book_edits.EditsError as error:
                raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        else:
            package_share.dismiss_notice(path, notice or None)
        self._send_json(HTTPStatus.OK, {"notices": package_share.notices(path)})

    @_serialized_per_book
    def post_merge_character(self, _query: dict[str, list[str]], value: str) -> None:
        # Tab Nhân vật: "Gộp vào…" (soát UX a6 01-10: máy tách một người thành hai - "Lucien" và "Giáo sư Lucien" - mà Studio
        # chỉ sửa được từng câu). Đi đúng đường có sẵn: mọi câu nói của người này thành câu của người kia (overrides.json
        # `speakers`, một lần ghi, một mốc) + bí danh cấp TÊN (aliases.json) để phần sau của cuốn tự hiểu. Bỏ trong hộp
        # "Áp dụng" là bỏ cả hai.
        self.app._mutating()
        path = self.app._editable(value)
        body = self._body()
        source = str(body.get("from", "")).strip()[:200]
        target = str(body.get("into", "")).strip()[:200]
        if not source or not target or aliases.key(source) == aliases.key(target):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Chọn hai người khác nhau")
        operation = body.get("operationId")
        if operation is not None:
            try:
                cast_operations.operation_id(operation)
            except ValueError as error:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Mã thao tác không hợp lệ") from error
            previous = (listener_overrides.read_overrides(path).get("cast_operations") or {}).get(operation)
            if previous:
                intent = previous["intent"]
                if intent.get("source") != source or intent.get("target") != target:
                    raise ApiError(HTTPStatus.CONFLICT, "Mã thao tác đã dùng cho lựa chọn khác")
                self._send_json(HTTPStatus.OK, {"lines": len(intent["lines"]), "requestedAt": previous["requested_at"], "operationId": operation})
                return
        if packages.is_package(path):
            # Cuốn không có xưởng: mọi câu nói của người này thành ý muốn "là lời của người kia" + bí danh, chờ Studio.
            index, cast = book_wishes.Lines(path), book_wishes.people(path)
            found = book_wishes.speaker_lines(index, cast, source)
            if not found:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Người này không còn câu nói nào để gộp")
            problem = book_wishes.speaker_problem(index, cast, found[0][0], found[0][1], target)
            if problem is not None:
                raise ApiError(HTTPStatus.BAD_REQUEST, SPEAKER_PROBLEMS.get(problem, "Không gộp được vào người này"))
            now = self.app.request_stamp()
            book_wishes.request_merge(path, found, source, target, now=now)
            self._send_json(HTTPStatus.OK, {"lines": len(found), "requestedAt": now})
            return
        with closing(store.connect(path)) as connection:
            rows = connection.execute(
                "SELECT stable_id, text_sha256, speaker FROM segments WHERE kind IN ('dialogue', 'thought')"
                " AND stable_id IS NOT NULL AND text_sha256 IS NOT NULL ORDER BY chapter_id, seq"
            ).fetchall()
        lines = [(str(row["stable_id"]), str(row["text_sha256"])) for row in rows
                 if aliases.key(str(row["speaker"] or "")) == aliases.key(source)]
        if not lines:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Người này không còn câu nói nào để gộp")
        problem = store.speaker_request_problem(path, lines[0][0], lines[0][1], target, "")
        if problem is not None:
            raise ApiError(HTTPStatus.BAD_REQUEST, SPEAKER_PROBLEMS.get(problem, "Không gộp được vào người này"))
        now = self.app.request_stamp()
        op = cast_operations.request_batch(path, lines, target, now=now, source=source,
                                            op=body.get("operationId"))
        self._send_json(HTTPStatus.OK, {"lines": len(lines), "requestedAt": now, "operationId": op})

    def _checked_name(self, path: Path, raw: Any, *, mine: str = "", allow_empty: bool = False) -> str:
        """Tên người nghe gõ cho một người (đổi tên, "Người mới…") sau phép kiểm của name_rules; `mine` = người đang được đổi tên (không tính là "người khác")."""
        try:
            cast = packages.cast(path) if packages.is_package(path) else store.cast(path)
        except sqlite3.OperationalError as error:
            if "no such" not in str(error):
                raise
            cast = {}  # sách chưa qua bước phân tích nào: chưa có bảng nhân vật nên chưa có người nào để trùng
        others = [str(person.get("displayName") or person.get("name") or "")
                  for kind in ("characters", "extras", "carried") for person in (cast.get(kind) or [] if isinstance(cast, dict) else [])
                  if isinstance(person, dict) and not (mine and renames.name_key(str(person.get("name") or "")) == renames.name_key(mine))]
        return _typed(lambda typed: name_rules.person(typed, others, allow_empty=allow_empty), raw)

    @_serialized_per_book
    def post_rename_character(self, _query: dict[str, list[str]], value: str) -> None:
        # Tab Nhân vật: "Đổi tên" - chỉ cái tên trên màn hình (names.json cạnh sổ dự án), không đụng sổ nhân vật, giọng hay
        # audio, nên có hiệu lực ngay chứ không chờ "Áp dụng". Tên rỗng hay đúng tên gốc là trở về tên gốc.
        self.app._mutating()
        path = self.app._editable(value)
        body = self._body()
        character = str(body.get("character", "")).strip()[:200]
        if not character or character.upper() == "NARRATOR":
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu nhân vật")
        new_name = body.get("name")
        new_name = new_name if isinstance(new_name, str) else ""  # null / số / danh sách = bỏ tên đã đặt, không phải chữ "None"
        new_name = self._checked_name(path, new_name, mine=character, allow_empty=True)
        if packages.is_package(path):
            self._send_json(HTTPStatus.OK, book_edits.set_character_name(path, character, new_name))
            return
        original = store.original_name(path, character)
        if original is None:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Không có nhân vật này trong sách")
        renames.set_name(path, character, new_name, original)
        now_shown = renames.shown(path, character)
        self._send_json(HTTPStatus.OK, {"character": character, "name": now_shown or original,
                                        "original": original, "renamed": bool(now_shown)})

    @_serialized_per_book
    def post_chapter_retake(self, _query: dict[str, list[str]], value: str, chapter: str) -> None:
        # Menu "…" của một chương: thu lại MỌI câu đã thu của chương bằng hạt giống mới (soát UX a5/a6 01-10: cả chương nghe
        # không ổn thì phải bấm "Cần thu lại" từng câu). Cùng đường với "Cần thu lại" một câu (overrides.json `retakes`),
        # cùng một mốc thời gian để hộp "Áp dụng" coi là một thay đổi; dây chuyền áp ở ranh giới như mọi yêu cầu.
        self.app._mutating()
        path = self.app._editable(value)
        if packages.is_package(path):
            found = book_wishes.chapter_lines(book_wishes.Lines(path), int(chapter))
            if not found:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Chương này chưa có câu nào đã thu để thu lại.")
            now = self.app.request_stamp()
            book_wishes.request_retakes(path, found, now=now)
            self._send_json(HTTPStatus.OK, {"lines": len(found), "requestedAt": now})
            return
        with closing(store.connect(path)) as connection:
            rows = connection.execute(
                "SELECT stable_id, text_sha256 FROM segments WHERE chapter_id=? AND wav_path IS NOT NULL AND wav_path != ''"
                " AND stable_id IS NOT NULL AND text_sha256 IS NOT NULL ORDER BY seq",
                (int(chapter),),
            ).fetchall()
        if not rows:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Chương này chưa có câu nào đã thu để thu lại.")
        now = self.app.request_stamp()
        for row in rows:
            listener_overrides.request_retake(path, str(row["stable_id"]), str(row["text_sha256"]), now=now)
        self._send_json(HTTPStatus.OK, {"lines": len(rows), "requestedAt": now})

    def get_cast(self, _query: dict[str, list[str]], value: str) -> None:
        path = self.app._listenable(value)
        cast = packages.cast(path) if packages.is_package(path) else portraits.cast(path)
        history = cast_operations.history(path, package=packages.is_package(path))
        if history["items"]:
            cast["castHistory"] = history
        self._send_json(HTTPStatus.OK, cast)

    def get_cast_history(self, _query: dict[str, list[str]], value: str) -> None:
        path = self.app._listenable(value)
        self._send_json(HTTPStatus.OK, cast_operations.history(path, package=packages.is_package(path)))

    @_serialized_per_book
    def post_cast_undo(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._mutating()
        path = self.app._editable(value)
        original = str(self._body().get("operationId") or "")
        history = cast_operations.history(path, package=packages.is_package(path))
        if not any(item["operationId"] == original for item in history["items"]):
            raise ApiError(HTTPStatus.CONFLICT, "Không có trạng thái trước; hãy tách thủ công.")
        now = self.app.request_stamp()
        if packages.is_package(path):
            op = book_wishes.request_cast_undo(path, original, now=now)
        else:
            op = cast_operations.request_undo(path, original, now=now)
        self._send_json(HTTPStatus.OK, {"operationId": op, "state": "pending"})

    def get_avatar_status(self, query: dict[str, list[str]], value: str) -> None:
        from . import avatars
        self._send_json(HTTPStatus.OK, avatars.status(self.app._book(value), (query.get("character") or [""])[0]))

    def post_avatar(self, _query: dict[str, list[str]], value: str) -> None:
        from . import avatars
        self._send_json(HTTPStatus.OK, avatars.update(self.app._book(value), self._body(limit=6 * 1024 * 1024)))

    def get_avatar_image(self, query: dict[str, list[str]], value: str) -> None:
        import base64
        root = self.app._listenable(value)
        path = portraits.image_file(root, (query.get("file") or [""])[0])
        if path is None:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        self._send_json(HTTPStatus.OK, {"image": base64.b64encode(path.read_bytes()).decode("ascii")})

    def media_avatar(self, _query: dict[str, list[str]], value: str, digest: str) -> None:
        path = portraits.image_file(self.app._listenable(value), f"avatars/{digest}.webp")
        if path is None:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        self._send_file(path, cache=True)

    def media_voice_avatar(self, _query: dict[str, list[str]], filename: str) -> None:
        path = Path(__file__).parents[1] / "assets" / "voice_avatars" / filename
        if not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        self._send_file(path, cache=True)

    def get_activity(self, query: dict[str, list[str]], value: str) -> None:
        technical = (query.get("technical") or ["0"])[0] == "1"
        self._send_json(HTTPStatus.OK, store.activity(self.app._book(value), technical=technical))

    def get_script(self, _query: dict[str, list[str]], value: str, chapter: str) -> None:
        path = self.app._listenable(value)
        try:
            script = (packages.script(path, int(chapter), strict=True) if packages.is_package(path)
                      else store.chapter_script(path, int(chapter)))
        except remote_books.RemoteError as error:
            # Sách của máy khác, chữ chương này chưa đệm mà máy kia không trả lời: nói đúng thế, không phải "không có chương" (soát a27 lỗi 12).
            if error.status == HTTPStatus.NOT_FOUND:
                raise ApiError(HTTPStatus.NOT_FOUND, "Không có chương này") from error
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, f"{str(error).rstrip('.')}. Chữ chương này chưa có trên máy này") from error
        if script is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Không có chương này")
        self._send_json(HTTPStatus.OK, portraits.script(script, packages.cast(path) if packages.is_package(path) else portraits.cast(path)))

    def post_start(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.ACCEPTED, self.app.start(value))

    def post_stop(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.ACCEPTED, self.app.stop(value))

    def post_dequeue(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.ACCEPTED, self.app.leave_queue(value))

    def post_pause(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.ACCEPTED, self.app.pause(value, self._body().get("paused") is not False))

    def get_precast(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.precast_view(value))

    def get_narrator_mode(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.teller_mode_view(value))

    def put_narrator_mode(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.set_teller_mode(value, str(self._body().get("mode") or "")))

    def put_precast(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.set_precast_wait(value, self._body().get("wait") is True))

    def delete_listen_book(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.remove_imported(value, undo=True))

    def put_title(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.rename(value, str(self._body().get("title") or "")))

    def put_author(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.set_author(value, str(self._body().get("author") or "")))

    def put_metadata(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.set_metadata(value, self._body()))

    def put_chapter_title(self, _query: dict[str, list[str]], value: str, chapter: str) -> None:
        # Đổi tên một chương (trang nghe, điện thoại): `title` (nhãn, "Chương 12") và/hay `subtitle` (tên phụ, "" là bỏ);
        # `revert` hay cả hai trống là trở về tên gốc. Dự án: chapter_titles.json cạnh sổ; cuốn nhập từ file: lớp sửa.
        self.app._mutating()
        path = self.app._editable(value)
        body = self._body()
        title = None if body.get("revert") else body.get("title")
        subtitle = None if body.get("revert") else body.get("subtitle")
        if (title is not None and not isinstance(title, str)) or (subtitle is not None and not isinstance(subtitle, str)):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Tên chương phải là chữ")
        if packages.is_package(path):
            self._send_json(HTTPStatus.OK, book_edits.set_chapter_title(path, int(chapter), title, subtitle))
            return
        number = int(chapter)
        if not any(item["id"] == number for item in store.chapters(path)):
            raise ApiError(HTTPStatus.NOT_FOUND, "Không có chương này trong sách")
        clean_title = book_edits.clean_text(title, store.TITLE_MAX) if title is not None else ""
        clean_subtitle = book_edits.clean_text(subtitle, store.TITLE_MAX) if subtitle is not None else None
        store.set_chapter_title(path, number, clean_title, clean_subtitle)
        shown = next(item for item in store.chapters(path) if item["id"] == number)
        self._send_json(HTTPStatus.OK, {"chapterId": number, "title": shown["displayTitle"], "subtitle": shown["subtitle"],
                                        "fullTitle": shown["fullTitle"]})

    def get_edits(self, _query: dict[str, list[str]], value: str) -> None:
        # "N thay đổi" của người nghe: `applied` - đã áp trên cuốn nhập từ file (lớp sửa); `waiting` - phần sửa trong file
        # `.abook` vừa mở ra đúng dự án của máy này, chờ người dùng đồng ý áp (book_edits.fold).
        path = self.app._editable(value)
        if packages.is_package(path):
            edits = book_edits.load(path)
            self._send_json(HTTPStatus.OK, {"applied": book_edits.count_applied(edits), "waiting": 0,
                                            "wishes": book_edits.count_wishes(edits)})
        else:
            self._send_json(HTTPStatus.OK, {"applied": 0, "waiting": book_edits.count(book_edits.incoming(path))})

    def delete_edits(self, _query: dict[str, list[str]], value: str) -> None:
        # "Bỏ mọi thay đổi" của cuốn nhập từ file: sách trở về như người làm sách đã đóng gói. Dự án: bỏ phần sửa đang chờ.
        self.app._mutating()
        path = self.app._editable(value)
        if packages.is_package(path):
            book_edits.clear(path)
        else:
            book_edits.dismiss_incoming(path)
        self._send_json(HTTPStatus.OK, {"applied": 0, "waiting": 0})

    def post_edits_fold(self, _query: dict[str, list[str]], value: str) -> None:
        # Người dùng đồng ý "N thay đổi - áp vào dự án?": áp phần sửa của file `.abook` vào dự án bằng chính các hàm Studio dùng.
        self.app._mutating()
        path = self.app._editable(value)
        if not store.is_project(path):
            raise ApiError(HTTPStatus.CONFLICT, "Chỉ dự án trên máy này mới áp được thay đổi từ file")
        report = book_edits.fold(path, self.app.my_music)
        if report["music"]:
            try:
                self.app._music_after_change(value)
            except (music_catalog.CatalogError, OSError):
                pass  # mất mạng: lựa chọn đã lưu, rãnh nhạc dựng lại lần sau
        self._send_json(HTTPStatus.OK, report)

    def get_edits_inbox(self, _query: dict[str, list[str]], value: str) -> None:
        # Hộp thư thay đổi từ điện thoại (edits_inbox.py): ý muốn chờ Studio của thiết bị chưa được điều khiển sản xuất - chờ chủ
        # máy "Áp dụng" hay "Bỏ qua" từng mục / từng thiết bị. Dự án của máy này mới có.
        path = self.app._book(value)
        self._send_json(HTTPStatus.OK, edits_inbox.view(path))

    def _inbox_target(self, value: str) -> tuple[Path, str, list[str] | None]:
        self.app._mutating()
        path = self.app._book(value)
        body = self._body()
        device = str(body.get("device") or "")
        items = body.get("items")
        if not device:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu thiết bị")
        if items is not None and not (isinstance(items, list) and all(isinstance(item, str) for item in items)):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Danh sách mục không hợp lệ")
        return path, device, items

    def post_edits_inbox_apply(self, _query: dict[str, list[str]], value: str) -> None:
        # "Áp dụng" một mục (`items`) hay mọi mục của một thiết bị: thành yêu cầu của dự án, vào "Áp dụng N thay đổi" - chưa chạy gì.
        path, device, items = self._inbox_target(value)
        self._send_json(HTTPStatus.OK, edits_inbox.apply(path, device, items))

    def post_edits_inbox_skip(self, _query: dict[str, list[str]], value: str) -> None:
        path, device, items = self._inbox_target(value)
        self._send_json(HTTPStatus.OK, edits_inbox.skip(path, device, items))

    def post_edits_inbox_restore(self, _query: dict[str, list[str]], value: str) -> None:
        # Khay "đã bỏ qua": đem một mục (`items`) hay cả khay của thiết bị về hộp thư chờ duyệt.
        path, device, items = self._inbox_target(value)
        self._send_json(HTTPStatus.OK, edits_inbox.restore(path, device, items))

    def post_workshop(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.CREATED, self.app.build_workshop(value))

    def post_save(self, _query: dict[str, list[str]], value: str) -> None:
        # "Lưu" / "Lưu thành…" một cuốn nhập từ file: đóng lại thành file mới kèm thay đổi của người nghe. `as` "abook" (phiên bản
        # 4 nếu có thay đổi) hay "abookproj" (cuốn từ `.abookproj` giữ xưởng của nó, copy nguyên byte; cuốn từ `.abook` thành
        # file "chờ dựng xưởng"); không nói thì giữ đúng loại file cuốn đã đến. Ra thư mục xuất (như "Xuất"), hay `target`.
        path = self.app._editable(value)
        body = self._body()
        if not packages.is_package(path):
            raise ApiError(HTTPStatus.CONFLICT, "Dự án có xưởng: dùng nút Xuất (file sách .abook hay dự án .abookproj)")
        kind = str(body.get("as") or ("abookproj" if packages.workshop_state(path) else "abook"))
        if kind not in ("abook", "abookproj"):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Loại file không biết")
        from .export import free_path

        root = self._export_root(body)
        title = str(packages.edited_manifest(path).get("title") or path.name)
        try:
            # Không bao giờ ghi lên file đã có (kể cả file gốc cuốn này đến từ): tên trống kế tiếp "Tên (2).abook" (soát a99 C1).
            if kind == "abookproj":
                out = projectfile.repack(path, free_path(root / projectfile.default_name(title)))
            else:
                out = bookfile.repack(path, free_path(root / bookfile.default_name(title)))
        except (bookfile.BookFileError, projectfile.ProjectFileError) as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        self.app.exports.add(str(out.parent))
        book_edits.mark_saved(path)  # "Lưu (N thay đổi)" đếm lại từ đây
        self._send_json(HTTPStatus.OK, {"file": str(out), "folder": str(out.parent), "size": out.stat().st_size,
                                        "edits": book_edits.count(book_edits.load(path))})

    def delete_book(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.delete(value, undo=True))

    def post_trash_undo(self, _query: dict[str, list[str]], token: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.undo_trash(token))

    def post_reveal(self, _query: dict[str, list[str]], value: str) -> None:
        actions.reveal(self.app._book(value))
        self._send_json(HTTPStatus.OK, {"ok": True})

    def post_restore_backup(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.restore_project_backup(value))

    def _series_parts(self, value: str, body: dict[str, Any]) -> list[Path] | None:
        """"Cả bộ" trong hộp Xuất: các phần của cuốn (continuation.series_parts), None khi xuất riêng phần này."""
        if not body.get("series"):
            return None
        parts = continuation.series_parts(self.app._book(value), self.app.library.projects())
        if len(parts) < 2:
            raise ApiError(HTTPStatus.CONFLICT, "Cuốn này chưa có phần nào khác để xuất cùng")
        return parts

    def _music_fetching(self, jobs: Any, key: str) -> Callable[[int, int], None]:
        """"Đang tải nhạc nền k/n bài" của việc nền `jobs[key]` (M4B, MP3): bài chưa có trên máy tải trước khi trộn; Huỷ có hiệu lực trước mỗi bài."""
        def fetching(done: int, total: int) -> None:
            if jobs.cancelled(key):
                raise export_jobs.Cancelled()
            jobs.update(key, phase="music-fetch", done=done, total=total)

        return fetching

    @contextlib.contextmanager
    def _export_music(self, project: Path, kind: str, jobs: Any, key: str, projects: list[Path]) -> Iterator[Any]:
        """Nguồn bài nhạc của một lượt xuất MP3 / M4B: dự án tải bài còn thiếu (`music_exporting`); cuốn nhận từ file `.abook` đã mang nhạc trong
        gói - không có gì để tải (export.packaged_tracks)."""
        if packages.is_package(project):
            from .export import packaged_tracks

            yield packaged_tracks
        else:
            with self.app.music_exporting(self.app.music_key(project, kind), projects, self._music_fetching(jobs, key)) as source:
                yield source

    def post_mp3_job(self, _query: dict[str, list[str]], value: str) -> None:
        # Thư mục MP3 (hay cả bộ, mỗi phần một thư mục con) của Studio - việc nền như M4B: hộp Xuất đóng giữa chừng vẫn còn tiến độ và Huỷ ở
        # thông báo nổi. Hỏi trạng thái bằng GET; đang có lượt chạy cho cuốn này thì trả lượt ấy. Lỗi (sách chưa có chương nào...) là trạng thái
        # "error" kèm lời; Huỷ là "cancelled" và thư mục xuất dở đã bị xoá (export.export_book / export_series).
        from .export import export_book, export_series

        project = self.app._listenable(value)  # dự án, hay cuốn nhận từ file `.abook` (soát a99 V4)
        body = self._body()
        root = self._export_root(body)
        parts = self._series_parts(value, body)
        app = self.app
        key = str(project)
        wanted = body.get("music") is True

        def cancelled() -> bool:
            return app.mp3_jobs.cancelled(key)

        def writing(chapter: int, chapters: int) -> None:  # "Đang ghi chương i/N" (cả bộ: đếm lại ở mỗi phần)
            app.mp3_jobs.update(key, phase="chapters", chapter=chapter, chapters=chapters)

        def run() -> dict[str, Any]:
            # "Kèm nhạc nền": bài chưa có trên máy được tải như khi gói `.abook` (music_export.py), phase "music-fetch" k/n.
            with self._export_music(project, "mp3", app.mp3_jobs, key, (parts or [project]) if wanted else []) as source:
                music = source if wanted else None
                if parts is None:
                    result = export_book(project, root, cover=body.get("cover"), music=music, cancelled=cancelled, progress=writing,
                                         chapter_ids=body.get("chapterIds"), volume_id=body.get("volumeId"))
                else:
                    result = export_series(parts, root, lambda part, folder, label: export_book(
                        part, folder, cover=body.get("cover"), folder_name=label, music=music, cancelled=cancelled, progress=writing))
                    result["files"] = sum(part["files"] for part in result["parts"])
            app.exports.add(result["folder"])
            return result

        self._send_json(HTTPStatus.ACCEPTED, app.mp3_jobs.start(key, run))

    def get_mp3_job(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.export_job_status(self.app.mp3_jobs, value))

    def post_mp3_job_cancel(self, _query: dict[str, list[str]], value: str) -> None:
        # "Huỷ" như M4B: dừng ở khúc kế (bài nhạc đang tải, chương đang trộn), thư mục MP3 dở bị xoá.
        self.app._mutating()
        key = str(self.app._listenable(value))
        self.app.mp3_jobs.cancel(key)
        self.app.cancel_music_export(self.app.music_key(Path(key), "mp3"))
        self._send_json(HTTPStatus.OK, self.app.mp3_jobs.status(key))

    def _bookfile_packer(self, value: str, progress: Callable[[str, int, int], None] | None = None) -> Callable[[], dict[str, Any]]:
        """Đọc yêu cầu xuất `.abook` (thuộc luồng yêu cầu: thân, `target`, các phần của bộ) và trả việc đóng gói chưa chạy: gọi nó
        thì ghi file, trả {file, folder, size...} và ghi nhớ thư mục cho "Mở thư mục". Lỗi đóng gói/đầu vào ném ApiError 409.
        `progress(pha, đã, tổng)` (bookfile.pack): tiến độ đóng gói; bộ mỗi phần một file thì đếm lại ở mỗi phần."""
        # Một cuốn trong một file (bookfile.py) - mở bằng app ở máy khác, gửi cho người khác. Cả bộ: `single` (mặc định của
        # giao diện) gộp mọi phần vào MỘT file phiên bản 3 (bookfile.pack_series); không thì mỗi phần một file trong thư
        # mục bộ - cần khi thẻ nhớ / USB FAT32 không chứa nổi file trên 4 GiB.
        from .export import export_series, export_series_file, free_path

        project = self.app._book(value)
        body = self._body()
        root = self._export_root(body)
        parts = self._series_parts(value, body)
        single = bool(body.get("single"))
        partial = body.get("partial") is True
        app = self.app

        def run() -> dict[str, Any]:
            try:
                series_coverage = []
                if parts:
                    # Soát đủ bộ trước khi ghi file phần đầu, không để sót một bản xuất ngầm.
                    for part in parts:
                        checked_book, checked_files = bookfile.listening_layer(part)
                        series_coverage.append(bookfile.audio_coverage.project(part, checked_book, checked_files, partial=partial))
                with app.music_exporting(app.music_key(project), parts or [project]) as music:
                    def pack(part: Path, folder: Path, name: str) -> dict[str, Any]:
                        path = bookfile.pack(part, free_path(folder / bookfile.default_name(name)), music_track=music,
                                             progress=progress, partial=partial)
                        with bookfile.BookFile(path) as opened:
                            coverage = opened.book.get("audioCoverage")
                            available, total = opened.book["chaptersAvailable"], opened.book["chaptersTotal"]
                            notes = bookfile.cover_warnings(opened.book, opened.content, opened.edits)
                        return {"file": str(path), "size": path.stat().st_size,
                                "chaptersAvailable": available, "chaptersTotal": total,
                                "warnings": notes,
                                "coverage": bookfile.audio_coverage.summary(coverage) if coverage else ""}

                    if parts is None:
                        path = pack(project, root, store.summarize(project)["title"] or project.name)
                        result = {**path, "folder": str(Path(path["file"]).parent)}
                    elif single:
                        listed = [(index, part) for index, part in enumerate(parts, 1)]
                        path = bookfile.pack_series(listed, free_path(root / bookfile.default_name(bookfile.continuation.base_title(store.summarize(project)["title"]))),
                                                    music_track=music, progress=progress, partial=partial)
                        with bookfile.BookFile(path) as opened:
                            coverage = opened.book["audioCoverage"]
                            notes = bookfile.cover_warnings(opened.book, opened.content, opened.edits)
                        result = {"file": str(path), "folder": str(path.parent), "size": path.stat().st_size,
                                  "warnings": notes,
                                  "coverage": bookfile.audio_coverage.summary(coverage), "partsTotal": len(parts), "skipped": [],
                                  "parts": [{"part": index, "title": store.summarize(part)["title"]}
                                            for index, part in enumerate(parts, 1)]}
                    else:
                        folder = free_path(root / bookfile.default_name(bookfile.continuation.base_title(store.summarize(project)["title"])).removesuffix(".abook"))
                        done = [{"part": index, **pack(part, folder, f"Phần {index} - {bookfile.continuation.base_title(store.summarize(part)['title'])}")}
                                for index, part in enumerate(parts, 1)
                                if len(series_coverage[index - 1]['expected']) > len(series_coverage[index - 1]['missing'])]
                        if not done:
                            raise ValueError("Chưa phần nào có audio. " + "; ".join(
                                bookfile.audio_coverage.summary(c) for c in series_coverage))
                        result = {"folder": str(folder), "parts": done, "partsTotal": len(parts),
                                  "skipped": [{"part": index, "title": store.summarize(part)['title']}
                                              for index, part in enumerate(parts, 1) if not any(p['part'] == index for p in done)],
                                  "coverage": f"{sum(len(c['expected']) - len(c['missing']) for c in series_coverage)}/{sum(len(c['expected']) for c in series_coverage)} chương · "
                                              + "; ".join(f"Phần {index}: {bookfile.audio_coverage.summary(c)}" for index, c in enumerate(series_coverage, 1))}
                        result["size"] = sum(part["size"] for part in result["parts"])
                        result["warnings"] = list(dict.fromkeys(note for part in result["parts"] for note in part["warnings"]))
            except export_jobs.Cancelled as error:
                raise ApiError(HTTPStatus.CONFLICT, "Đã huỷ xuất.", reason="cancelled") from error
            except (bookfile.BookFileError, ValueError) as error:
                raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
            app.exports.add(result["folder"])
            return result

        return run

    def post_bookfile(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self._bookfile_packer(value)())

    def post_bookfile_job(self, _query: dict[str, list[str]], value: str) -> None:
        # Cùng việc đóng gói của `post_bookfile` nhưng chạy nền: trả ngay trạng thái (có mã), `get_bookfile_job` hỏi tiếp - tải lại
        # trang giữa chừng hay sau khi xong vẫn hỏi lại được (export_jobs.py). Đang có lượt chạy cho cuốn này thì trả lượt ấy.
        # Tiến độ "chương X/N" (rồi byte đã ghi) vào bản ghi của lượt - cùng đường với gói dự án (`_projectfile_packer`).
        jobs, key = self.app.bookfile_jobs, str(self.app._book(value))

        def progress(phase: str, done: int, total: int) -> None:
            if jobs.cancelled(key):
                raise export_jobs.Cancelled()
            jobs.update(key, phase=phase, done=done, total=total)

        pack = self._bookfile_packer(value, progress)

        def run() -> dict[str, Any]:
            try:
                return pack()
            except ApiError as error:  # huỷ (tải nhạc nền, đóng app): lượt kết thúc "cancelled", không phải lỗi
                if error.extra.get("reason") == "cancelled":
                    raise export_jobs.Cancelled() from error
                raise

        self._send_json(HTTPStatus.ACCEPTED, jobs.start(key, run))

    def get_bookfile_job(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.export_job_status(self.app.bookfile_jobs, value))

    def post_bookfile_job_cancel(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._mutating()
        project = self.app._book(value)
        self.app.bookfile_jobs.cancel(str(project))
        self.app.cancel_music_export(self.app.music_key(project))
        self._send_json(HTTPStatus.OK, self.app.bookfile_jobs.status(str(project)))

    def post_m4b_job(self, _query: dict[str, list[str]], value: str) -> None:
        # Cả cuốn thành một file `.m4b` có mục lục chương (export.export_m4b) - việc nền như "Xuất file sách": giải mã và mã
        # hoá lại cả cuốn mất vài phút với sách dài. Hỏi trạng thái bằng GET; đang có lượt chạy cho cuốn này thì trả lượt ấy.
        from .export import export_m4b

        project = self.app._listenable(value)  # dự án, hay cuốn nhận từ file `.abook` (soát a99 V4)
        body = self._body()
        root = self._export_root(body)
        app = self.app
        key = str(project)
        wanted = body.get("music") is True

        def cancelled() -> bool:
            return app.m4b_jobs.cancelled(key)

        def mixing(chapter: int, chapters: int) -> None:  # tiến độ "Đang trộn nhạc chương X/N"
            app.m4b_jobs.update(key, phase="music", chapter=chapter, chapters=chapters)

        def peaks(round_: int, over: int) -> None:  # "Đang kiểm đỉnh âm…" / "Mã hoá lại vì N chương vượt đỉnh (lượt k)"
            app.m4b_jobs.update(key, phase="reencode" if over else "peaks", peakRound=round_, peakOver=over)

        def run() -> dict[str, Any]:
            # Huỷ (`post_m4b_job_cancel`) có hiệu lực ở mọi pha: trước bài nhạc kế phải tải, giữa lúc trộn / ghép, trước mỗi chương đo đỉnh.
            with self._export_music(project, "m4b", app.m4b_jobs, key, [project] if wanted else []) as source:
                result = export_m4b(project, root, cover=body.get("cover"), music=source if wanted else None, progress=mixing, peaks=peaks,
                                    cancelled=cancelled, volume_id=body.get("volumeId"))
            app.exports.add(result["folder"])
            return result

        self._send_json(HTTPStatus.ACCEPTED, self.app.m4b_jobs.start(key, run))

    def get_m4b_job(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.export_job_status(self.app.m4b_jobs, value))

    def post_m4b_job_cancel(self, _query: dict[str, list[str]], value: str) -> None:
        # "Huỷ" như gói dự án: dừng sau bước đang làm (bài nhạc đang tải, khúc đang ghép), thư mục tạm `.m4b-*` bị xoá, không ghi file M4B nào.
        self.app._mutating()
        key = str(self.app._listenable(value))
        self.app.m4b_jobs.cancel(key)
        self.app.cancel_music_export(self.app.music_key(Path(key), "m4b"))
        self._send_json(HTTPStatus.OK, self.app.m4b_jobs.status(key))

    def get_export_music(self, _query: dict[str, list[str]], value: str) -> None:
        # Ô "Kèm nhạc nền" của hộp Xuất (MP3 / M4B): hiện khi cuốn có kế hoạch nhạc, mặc định theo công tắc Nhạc nền của cuốn.
        path = self.app._listenable(value)
        self._send_json(HTTPStatus.OK, music_export.packaged_state(path) if packages.is_package(path) else music_export.studio_state(path))

    # ---- xuất sách nói của sách Nghe ngay (listen_export.py) --------------------------------------------------------------

    def _audiobook_inputs(self, value: str, voice: Any, volume_id: Any = None) -> tuple[Path, listen_export.Reading, list[listen_export.Chapter]]:
        """Cuốn, cách đọc (giọng + gốc Nhật / Hàn + cách đọc riêng - đúng thứ trình phát dùng) và các chương của một lượt xuất sách nói. Chỉ sách Nghe ngay
        (chỉ có chữ, nằm trên máy này); sách Studio đã có audio thì xuất MP3 / M4B có sẵn."""
        path = self.app._listenable(value)
        if not packages.is_package(path) or not packages.text_book(packages.manifest(path)):
            raise ApiError(HTTPStatus.CONFLICT, "Chỉ sách chỉ có chữ (EPUB, TXT...) mới xuất sách nói ở đây")
        if remote_books.remote_of(packages.manifest(path)) is not None:
            raise ApiError(HTTPStatus.CONFLICT, "Sách này lấy từ máy tính khác - xuất sách nói ở máy ấy")
        if not isinstance(voice, str) or not voice:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu giọng đọc")
        try:
            self.app.readaloud._resolve(voice)
        except VoiceError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error), reason=error.reason) from error
        body = {"bookId": value}
        reading = listen_export.Reading(voice, self._reading_origin(body), self._book_readings(body))
        if volume_id is not None and (type(volume_id) is not int or volume_id <= 0):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Quyển được chọn không có trong sách.")
        try:
            chapters = listen_export.load_chapters(path, volume_id)
        except listen_export.ExportError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        return path, reading, chapters

    def get_audiobook_plan(self, query: dict[str, list[str]], value: str) -> None:
        # Cho hộp "Xuất sách nói": số chương / chữ / giờ nghe, ước thời gian máy làm (giọng đã đo tốc độ), phần đã có sẵn (chương đã ghép + clip trong bộ đệm Nghe ngay), và ffmpeg đã có chưa.
        voice = (query.get("voice") or [""])[0]
        selected = (query.get("volumeId") or [None])[0]
        try:
            volume_id = int(selected) if selected is not None else None
        except (TypeError, ValueError) as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Quyển được chọn không có trong sách.") from error
        path, reading, chapters = self._audiobook_inputs(value, voice, volume_id)
        book = book_id(path)
        info = listen_export.plan(chapters, reading, listen_export.work_folder(self.app.export_work_dir, book), self.app.readaloud.speed(voice),
                                  listen_export.cached_lookup(self.app.readaloud, reading, book))
        self._send_json(HTTPStatus.OK, {**info, "ffmpeg": ffmpeg_setup.status(), "music": music_export.packaged_state(path)})

    def post_audiobook_job(self, _query: dict[str, list[str]], value: str) -> None:
        # Việc nền như "Xuất M4B", có tiến độ (chương i/N, %, ước còn lại) và Huỷ; tải lại trang vẫn hỏi lại được. Đang có lượt cho cuốn này thì trả lượt ấy.
        self.app._mutating()
        body = self._body()
        fmt = body.get("format")
        if fmt not in listen_export.FORMATS:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Chỉ xuất được MP3 hoặc M4B")
        path, reading, chapters = self._audiobook_inputs(value, body.get("voice"), body.get("volumeId"))
        if not chapters:
            raise ApiError(HTTPStatus.CONFLICT, "Sách chưa có chương nào có chữ để đọc")
        if not ffmpeg_setup.ready():
            raise ApiError(HTTPStatus.CONFLICT, "Thiếu công cụ ghép âm thanh — bạn tải trong hộp Xuất sách nói rồi thử lại.")
        root = self._export_root(body)
        cover = body.get("cover") if isinstance(body.get("cover"), str) else None
        app = self.app
        jobs = app.listen_exports
        key = str(path)
        music = music_export.packaged_music(path, [chapter.id for chapter in chapters]) if body.get("music") is True else None

        def run() -> dict[str, Any]:
            result = listen_export.export_audiobook(
                app.readaloud, path, root, app.export_work_dir, fmt=fmt, reading=reading, book_id=book_id(path), cover_drawn=cover,
                progress=lambda **fields: jobs.update(key, **fields), cancelled=lambda: jobs.cancelled(key), music=music,
                volume_id=body.get("volumeId"))
            app.exports.add(result["folder"])
            return result

        self._send_json(HTTPStatus.ACCEPTED, jobs.start(key, run))

    def get_audiobook_job(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.listen_exports.status(str(self.app._listenable(value))))

    def post_audiobook_cancel(self, _query: dict[str, list[str]], value: str) -> None:
        # "Huỷ": việc dừng trong vòng một giây ở mọi pha (đoạn Edge đang đọc bị cắt, clip dở bỏ đi); clip và chương đã xong được giữ cho lần xuất sau.
        self.app._mutating()
        jobs = self.app.listen_exports
        key = str(self.app._listenable(value))
        jobs.cancel(key)
        self._send_json(HTTPStatus.OK, jobs.status(key))

    def get_export_jobs(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.running_exports())

    def get_ffmpeg(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, ffmpeg_setup.status())

    def post_ffmpeg(self, _query: dict[str, list[str]]) -> None:
        # Người dùng bấm tải công cụ ghép âm thanh (không bao giờ tự tải).
        self.app._mutating()
        ffmpeg_setup.start()
        self._send_json(HTTPStatus.OK, ffmpeg_setup.status())

    def post_ffmpeg_cancel(self, _query: dict[str, list[str]]) -> None:
        self.app._mutating()
        ffmpeg_setup.cancel()
        self._send_json(HTTPStatus.OK, ffmpeg_setup.status())

    def get_word_timings(self, _query: dict[str, list[str]], value: str) -> None:
        # "Căn từ cho sách đã làm": tiến độ + số câu đã có mốc chữ (word_timing.Job.status).
        self._send_json(HTTPStatus.OK, self.app.word_jobs.status(self.app._book(value)))

    def post_word_timings(self, _query: dict[str, list[str]], value: str) -> None:
        # Căn mọi chương của sách đã làm rồi đóng lại file sách trong `output/` kèm mốc chữ (việc nền; hỏi tiến độ bằng GET).
        project = self.app._book(value)
        if self.app.runner.running(project) or self.app.jobs.starting(project):
            raise ApiError(HTTPStatus.CONFLICT, "Sách đang chạy - căn từng chữ khi nó đã chạy xong hoặc đã dừng.")
        if not word_timing.enabled():
            raise ApiError(HTTPStatus.CONFLICT, "Căn từng chữ đang bị tắt trên máy này.")

        def repack() -> Path:
            return bookfile.pack(project, project / "output" / bookfile.default_name(store.summarize(project)["title"] or project.name),
                                 music_track=self.app.music_export_source())

        self._send_json(HTTPStatus.ACCEPTED, self.app.word_jobs.start(project, repack))

    def _music_key(self, query: dict[str, list[str]], value: str) -> str:
        """Khoá nhạc của lượt xuất đang hỏi: `?kind=projectfile` là `.abookproj`, không có là `.abook` (MP3 / M4B báo tải nhạc qua việc nền của chúng)."""
        kind = (query.get("kind") or [""])[0]
        return self.app.music_key(self.app._book(value), kind if kind == "projectfile" else "bookfile")

    def get_music_export(self, query: dict[str, list[str]], value: str) -> None:
        # Hộp Xuất hỏi giữa lúc đóng gói: đang tải nhạc nền bài thứ mấy / tổng số.
        self._send_json(HTTPStatus.OK, self.app.music_export_status(self._music_key(query, value)))

    def post_music_export_cancel(self, query: dict[str, list[str]], value: str) -> None:
        # "Huỷ" xuất có nhạc nền: dừng trước bài kế phải tải, không ghi file sách nào.
        self.app._mutating()
        self._send_json(HTTPStatus.OK, {"cancelling": self.app.cancel_music_export(self._music_key(query, value))})

    def get_export_history(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, export_jobs.export_history(self.app._book(value)))

    def get_export_size(self, query: dict[str, list[str]], value: str) -> None:
        # Cỡ ước lượng của bản xuất `.abook` (audio các chương nghe được; `series=1`: cả bộ) - hộp Xuất báo trước và cảnh
        # báo khi quá 4 GiB (thẻ nhớ / USB FAT32 không chứa nổi một file lớn hơn).
        from .export import audio_bytes

        projects = self._series_parts(value, {"series": (query.get("series") or ["0"])[0] == "1"}) or [self.app._book(value)]
        # Cỡ gồm cả nhạc nền đóng kèm (bài đã có trong bộ đệm - không tải trong lượt hỏi); `musicPending` = bài chưa tải.
        size, pending = audio_bytes(projects, self.app.music_track_cached)
        self._send_json(HTTPStatus.OK, {"bytes": size, "parts": len(projects), "musicPending": pending})

    def _projectfile_packer(self, value: str) -> Callable[[], dict[str, Any]]:
        """Đọc yêu cầu xuất `.abookproj` (thuộc luồng yêu cầu) và trả việc đóng gói chưa chạy: gọi nó thì ghi file, trả {file, folder, size,
        missingSources} và ghi nhớ thư mục cho "Mở thư mục". Hỏng thì ném `projectfile.ProjectFileError`, huỷ thì `export_jobs.Cancelled`
        (chỗ gọi đổi thành lời báo). Dùng chung cho `post_projectfile` (đồng bộ) và `post_projectfile_job` (nền, có tiến độ)."""
        from .export import free_path

        project = self.app._book(value)
        root = self._export_root(self._body())
        title = store.summarize(project)["title"] or project.name
        app = self.app
        key = str(project)
        music_key = app.music_key(project, "projectfile")

        def progress(phase: str, done: int, total: int) -> None:
            if app.projectfile_jobs.cancelled(key):
                raise export_jobs.Cancelled()
            app.projectfile_jobs.update(key, phase=phase, done=done, total=total)

        def run() -> dict[str, Any]:
            with app.music_exporting(music_key, [project]) as music:
                path = projectfile.pack(project, free_path(root / projectfile.default_name(title)),
                                        running=app.runner.running(project), music_track=music, progress=progress,
                                        verdicts=app.reviews.get(project))
            with projectfile.ProjectFile(path) as packed:
                missing = packed.missing_sources
            app.exports.add(str(path.parent))
            return {"file": str(path), "folder": str(path.parent), "size": path.stat().st_size, "missingSources": missing}

        return run

    def post_projectfile(self, _query: dict[str, list[str]], value: str) -> None:
        # Cả dự án trong một file (projectfile.py) - chuyển máy, sao lưu, làm tiếp ở chỗ khác.
        run = self._projectfile_packer(value)
        try:
            result = run()
        except export_jobs.Cancelled as error:
            raise ApiError(HTTPStatus.CONFLICT, "Đã huỷ xuất.", reason="cancelled") from error
        except projectfile.ProjectFileError as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        self._send_json(HTTPStatus.OK, result)

    def post_projectfile_job(self, _query: dict[str, list[str]], value: str) -> None:
        # Cùng việc đóng gói chạy nền: trả ngay trạng thái (có mã); hỏi tiếp bằng GET (pha + đã/tổng, hay file ra), Huỷ bằng POST .../cancel.
        # Dự án 400 chương mất ~1,5 phút - đồng bộ thì trình duyệt đứng chờ không biết tiến độ. Một-lúc-một-cuốn: đang chạy thì trả lượt ấy.
        self._send_json(HTTPStatus.ACCEPTED, self.app.projectfile_jobs.start(str(self.app._book(value)), self._projectfile_packer(value)))

    def get_projectfile_job(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.export_job_status(self.app.projectfile_jobs, value))

    def post_projectfile_job_cancel(self, _query: dict[str, list[str]], value: str) -> None:
        # "Huỷ": dừng ở điểm kiểm kế (giữa hai file; hay trước bài nhạc kế phải tải), không để lại file nào - cả file tạm.
        self.app._mutating()
        key = str(self.app._book(value))
        self.app.projectfile_jobs.cancel(key)
        self.app.cancel_music_export(self.app.music_key(Path(key), "projectfile"))  # chỉ nhạc của chính việc gói dự án, không đụng việc xuất .abook
        self._send_json(HTTPStatus.OK, self.app.projectfile_jobs.status(key))

    def get_review(self, query: dict[str, list[str]], value: str) -> None:
        project = self.app._book(value)
        verdicts = self.app.reviews.get(project)
        try:
            view = review_view(project, verdicts, include_minor=query.get("all") == ["1"],
                               filter=(query.get("filter") or ["all"])[0], cursor=(query.get("cursor") or [""])[0],
                               limit=int((query.get("limit") or ["600"])[0]))
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        self._send_json(HTTPStatus.OK, view)

    def _view(self, value: str, name: str, make: Callable[[Path], Any]) -> Any:
        """Một màn chỉ đọc của xưởng: dự án có xưởng trên máy này thì tính từ sổ dự án; cuốn nhập từ `.abookproj` thì đọc bản chụp
        trong file (project_views.py, cùng JSON) - 404 nếu file không mang bản chụp ấy."""
        path = self.app._listenable(value)
        if not packages.is_package(path):
            return make(self.app._book(value))
        data = packages.view(path, name)
        if data is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "File dự án này không kèm bản chụp của màn đó")
        return data

    def get_work(self, query: dict[str, list[str]], value: str) -> None:
        # "Việc cần duyệt" (docs/STUDIO_REVIEW.md): chỗ máy nghi ngờ, xếp theo lợi trên mỗi lần bấm.
        # Câu đã chấm ở "Cần nghe lại" không còn là việc (phán quyết nằm ở reviews.json của dự án, không trong sổ dự án).
        # Nhớ theo chữ ký dự án (work_items.work_view): nhãn tab (`?count=1`) và danh sách hỏi cùng lúc chỉ tính một lần.
        view = self._view(value, "work", lambda root: work_view(root, self.app.reviews.get(root)))
        if (query.get("count") or [""])[0] == "1":
            # Nhãn của tab chỉ cần con số (việc đã quyết đang chờ áp dụng không còn là việc cần làm): không gửi/đọc cả danh sách vài MB.
            self._send_json(HTTPStatus.OK, {"count": open_count(view)})
            return
        self._send_json(HTTPStatus.OK, for_page(view))

    def get_work_examples(self, query: dict[str, list[str]], value: str) -> None:
        # "Xem thêm" trên thẻ vai phụ cả cuốn: trang kế các câu của thẻ (`/work` chỉ gửi vài câu đầu - work_items.for_page).
        try:
            offset, limit = int((query.get("offset") or ["0"])[0]), int((query.get("limit") or ["100"])[0])
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, "offset / limit phải là số") from error
        view = self._view(value, "work", lambda root: work_view(root, self.app.reviews.get(root)))
        page = card_examples(view, (query.get("key") or [""])[0], offset, limit)
        if page is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Việc này không còn trong danh sách")
        self._send_json(HTTPStatus.OK, page)

    def get_music(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.music_view(value))

    def put_music(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.music_update(value, self._body()))

    def post_music_rebuild(self, _query: dict[str, list[str]], value: str) -> None:
        try:
            self.app.music_rebuild(value)
        except music_catalog.CatalogError as error:
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, str(error)) from error
        self._send_json(HTTPStatus.OK, self.app.music_view(value))

    def post_music_download_cancel(self, _query: dict[str, list[str]], value: str) -> None:
        # "Huỷ tải" ở tab Nhạc: dừng lượt tải sẵn nhạc nền của cuốn (bài đang tải dở bỏ đi; trình phát vẫn tải bài khi cần).
        self.app._mutating()
        self.app.cancel_music_export(self.app.music_key(self.app._book(value), "warm"))
        self._send_json(HTTPStatus.OK, self.app.music_view(value))

    def post_music_moods(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.music_moods_compute(value))

    def get_music_moods_model(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.music_moods_model())

    def post_music_moods_model(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.music_moods_model_download())

    def get_music_alternatives(self, _query: dict[str, list[str]], value: str, key: str) -> None:
        try:
            self._send_json(HTTPStatus.OK, self.app.music_alternatives(value, key))
        except music_catalog.CatalogError as error:
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, str(error)) from error

    def get_music_cues(self, _query: dict[str, list[str]], value: str, chapter: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.music_cues(value, int(chapter)))

    def get_music_playlist(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.music_playlist_queue(value))

    def get_music_playlists(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.music_playlists())

    def get_music_packaged(self, _query: dict[str, list[str]], value: str, name: str) -> None:
        path = self.app._listenable(value)
        # Sách mở từ file: bài trong gói. Dự án: bài "Nhạc của tôi" mà đoạn của chính cuốn này dùng (music_plan.track_file_named).
        target = (packages.music_file(path, f"music/{name}") if packages.is_package(path)
                  else music_plan.track_file_named(path, f"music/{name}", self.app.music_sync_source()))
        if target is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Không có bài nhạc này trong sách")
        self.app.music_cache.touch(target)
        self._send_file(target, cache=True)

    def get_music_library(self, query: dict[str, list[str]]) -> None:
        filters = {key: (query.get(key) or [""])[0] for key in ("q", "playlist", "style", "emotion", "tempo", "length")}
        filters["downloaded"] = (query.get("downloaded") or [""])[0] == "1"
        filters["saved"] = (query.get("saved") or [""])[0] == "1"
        self._send_json(HTTPStatus.OK, self.app.music_library(filters))

    def get_music_library_meta(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.music_library_meta())

    def get_music_library_track(self, query: dict[str, list[str]]) -> None:
        link = (query.get("link") or [""])[0]
        self._send_json(HTTPStatus.OK, self.app.music_library_track(link, (query.get("book") or [""])[0] or None,
                                                                    (query.get("scene") or [""])[0] or None))

    def get_music_library_downloads(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.music_library_downloads())

    def _music_links(self) -> list[str]:
        links = self._body().get("links")
        if not isinstance(links, list) or not all(isinstance(link, str) for link in links):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu danh sách bài (links)")
        return links

    def post_music_library_save(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.music_library_save(self._music_links()))

    def post_music_library_unsave(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.music_library_unsave(self._music_links()))

    def post_music_library_cancel(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.music_library_cancel(self._music_links()))

    def get_music_book_tracks(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.music_book_tracks(value))

    def get_my_music(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.my_music_view())

    def post_my_music_import(self, _query: dict[str, list[str]]) -> None:
        paths = self._body().get("paths")
        if not isinstance(paths, list):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu danh sách file nhạc")
        self._send_json(HTTPStatus.OK, self.app.my_music_import(paths))

    def post_my_music_module(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.my_music_module())

    def post_my_music_module_cancel(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.my_music_cancel("module"))

    def post_my_music_precise_cancel(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.my_music_cancel("precise"))

    def post_my_music_reanalyse(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.my_music_reanalyse())

    def post_my_music_precise(self, _query: dict[str, list[str]]) -> None:
        enabled = self._body().get("enabled")
        if not isinstance(enabled, bool):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu enabled (true / false)")
        self._send_json(HTTPStatus.OK, self.app.my_music_precise(enabled))

    def post_my_music_precise_remove(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.my_music_precise_remove())

    def post_my_music_auto(self, _query: dict[str, list[str]], digest: str) -> None:
        body = self._body()
        auto = body.get("auto")
        if "auto" not in body or (auto is not None and auto not in music_local.AUTO_VALUES):
            raise ApiError(HTTPStatus.BAD_REQUEST, "auto phải là \"on\", \"off\" hay null")
        self._send_json(HTTPStatus.OK, self.app.my_music_auto(digest, auto))

    def post_my_music_analyze(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.my_music_analyze())

    def delete_my_music(self, _query: dict[str, list[str]], digest: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.my_music_remove(digest))

    def get_my_music_file(self, _query: dict[str, list[str]], digest: str) -> None:
        self._send_file(self.app.my_music_file(digest), cache=True)

    def post_readaloud_warm(self, query: dict[str, list[str]]) -> None:
        # Nạp sẵn model giọng trên máy của cuốn vừa mở (trang sách / trình phát máy tính): trả ngay, nạp ở nền.
        self._send_json(HTTPStatus.OK, {"started": self.app.readaloud.preload((query.get("voice") or [""])[0])})

    def post_music_warm(self, query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, {"queued": self.app.music_warm((query.get("link") or [""])[0])})

    def get_music_track(self, query: dict[str, list[str]]) -> None:
        link = (query.get("link") or [""])[0]
        if (self.headers.get("Range") or "bytes=0-") != "bytes=0-":  # xin một đoạn giữa bài: chờ trọn bài như trước
            self._send_file(self.app.music_track_file(link), cache=True)
            return
        source = self.app.music_track_stream(link)
        if isinstance(source, Path):
            self._send_file(source, cache=True)
            return
        # Bài đang tải: Content-Length = `bytes` danh mục, gửi từng khúc đã ghi. Lỗi trước byte đầu là câu trả lời lỗi bình thường; lỗi
        # sau đó thì cắt kết nối trước khi đủ byte - trình phát (và Studio từ xa chuyển tiếp nguyên Content-Length) thấy tải hỏng.
        chunks = source.chunks()
        first = next(chunks, b"")
        suffix = self.app._music_file(link).suffix.lower()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", music_plan.TRACK_TYPES.get(suffix) or mimetypes.guess_type(f"x{suffix}")[0] or "application/octet-stream")
        self.send_header("Content-Length", str(source.size))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            self.wfile.write(first)
            for chunk in chunks:
                self.wfile.write(chunk)
        except ApiError as exc:
            log.warning("nhạc đang tải hỏng giữa chừng, cắt kết nối: %s", exc.message)
            self.close_connection = True

    def get_redo(self, _query: dict[str, list[str]], value: str) -> None:
        plan = self.app.redo(value)
        if self._remote():
            # Thiết bị ở xa không biết đường dẫn nào trên máy tính: chương nguồn chỉ là tham chiếu theo mã cuốn cũ, máy tính tự tìm lại file.
            plan["paths"] = [remote_sources.make("redo", value, number, path) for number, path in enumerate(plan["paths"])]
        self._send_json(HTTPStatus.OK, plan)

    def get_continuation(self, _query: dict[str, list[str]], value: str) -> None:
        plan = self.app.continuation(value)
        if self._remote():
            plan.pop("folder", None)  # The hint belongs to the host's picker, not a remote device.
        self._send_json(HTTPStatus.OK, plan)

    def get_parts(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, {"parts": self.app.parts(value)})

    def get_name_readings(self, _query: dict[str, list[str]], value: str) -> None:
        # Tab Nhân vật, mục "Cách đọc tên" (name_readings.py): mọi cách đọc của cuốn, kể cả cách máy chắc và cách đã ghim.
        self._send_json(HTTPStatus.OK, self._view(value, "names", name_readings_view))

    def get_casting(self, _query: dict[str, list[str]], value: str) -> None:
        # Tab "Kịch bản" (casting_review.py): chương nào bao nhiêu câu thoại, bao nhiêu chỗ máy nghi, bao nhiêu câu đã quyết.
        path = self.app._listenable(value)
        self._send_json(HTTPStatus.OK, package_contents(path) if packages.is_package(path) else casting_view(self.app._book(value)))

    def get_reading_reach(self, query: dict[str, list[str]], value: str) -> None:
        # Ô "Thêm cách đọc cho từ bất kỳ" (NameReadings.tsx), và "Đọc từ này là…" ở trang đọc của cuốn mở từ file (LineWishes.tsx):
        # trước khi lưu, nói cách đọc sẽ chạm tới bao nhiêu câu (name_readings.reading_reach / package_reading_reach).
        surface = _typed_surface((query.get("surface") or [""])[0])
        if not surface:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu chữ cần xem")
        path = self.app._listenable(value)
        reach = package_reading_reach if packages.is_package(path) else reading_reach
        self._send_json(HTTPStatus.OK, reach(path, surface))

    def get_casting_stamp(self, _query: dict[str, list[str]], value: str) -> None:
        # Hỏi nhẹ mỗi vài giây: lần ghi yêu cầu cuối (overrides.json) - đổi nghĩa là cửa sổ khác vừa sửa, tab Kịch bản tự làm mới (B19).
        path = self.app._listenable(value)
        if packages.is_package(path):
            data = json.dumps(book_edits.load(path), sort_keys=True, ensure_ascii=False).encode()
            stamp = int(hashlib.sha256(data).hexdigest()[:12], 16)
        else:
            stamp = casting_stamp(self.app._book(value))
        self._send_json(HTTPStatus.OK, {"stamp": stamp})

    def get_casting_chapter(self, _query: dict[str, list[str]], value: str, chapter: str) -> None:
        project = self.app._listenable(value)
        view = package_chapter(project, int(chapter)) if packages.is_package(project) else casting_chapter(self.app._book(value), int(chapter))
        if view is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Không có chương này")
        # Phán quyết "Nghe lại" của từng câu (reviews.json): "Thu lại" ở tab gửi nó làm `seen` (post_review), máy kia vừa quyết khác thì được hỏi.
        reviews = self.app.reviews.get(project)
        for line in view["lines"]:
            line["verdict"] = (reviews.get(line["stableId"]) or {}).get("verdict")
        self._send_json(HTTPStatus.OK, view)

    def _checked_reading(self, body: dict[str, Any], surface: str) -> str:
        """Cách đọc người nghe gửi (`spokenForm`) cho tên `surface`, sau phép kiểm của dây chuyền - dùng chung cho "Lưu" và
        "Nghe thử": nghe được là lưu được."""
        raw = body.get("spokenForm", "")
        if not surface or not isinstance(raw, str) or not raw.strip():
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu tên hoặc cách đọc")
        spoken = _typed(name_rules.spoken, raw)
        problem = listener_overrides.pronunciation_problem(surface, spoken)
        if problem is not None:
            # Gõ theo tai mà sai chính tả ("Hên-kơ"): nói đúng âm tiết sai và mời dùng bản sửa - bản sửa qua đúng phép kiểm
            # vừa từ chối thì mới mời (soát UX 29-09: câu báo chung không chỉ chỗ sửa).
            fixed = spelling.respelled(spoken)
            if problem == listener_overrides.NOT_VIETNAMESE and fixed != spoken and \
                    listener_overrides.pronunciation_problem(surface, fixed) is None:
                raise ApiError(HTTPStatus.BAD_REQUEST, f"{spelling.respelling_note(spoken, fixed)} Viết: “{fixed}”.",
                               suggestion=fixed)
            if problem == listener_overrides.NOT_VIETNAMESE:
                raise ApiError(HTTPStatus.BAD_REQUEST, spelling.not_vietnamese_note(surface, spoken))
            raise ApiError(HTTPStatus.BAD_REQUEST, PRONUNCIATION_PROBLEMS.get(problem, "Cách đọc này không dùng được"))
        return spoken

    def post_pronunciation_check(self, _query: dict[str, list[str]], value: str) -> None:
        # "Nghe thử" của cuốn mở từ file (giọng đọc của máy, không qua máy chủ): qua ĐÚNG phép kiểm của "Lưu" trước khi đọc - nghe được là lưu
        # được (soát a70: "Thoi" nghe thử được rồi Lưu mới báo lỗi). Không ghi gì.
        path = self.app._listenable(value)
        body = self._body()
        surface = _typed_surface(body.get("surface", ""))
        spoken = self._checked_reading(body, surface)
        if (package_reading_reach if packages.is_package(path) else reading_reach)(path, surface)["never"]:
            raise ApiError(HTTPStatus.BAD_REQUEST, never_text(surface))
        self._send_json(HTTPStatus.OK, {"surface": surface, "spokenForm": spoken})

    def post_pronunciation_preview(self, _query: dict[str, list[str]], value: str) -> None:
        # "Nghe thử" trước khi lưu: thu thử một câu có tên ấy với cách đọc đang gõ - không ghi gì vào sách (reading_preview.py).
        self.app._mutating()
        path = self.app._book(value)
        body = self._body()
        surface = _typed_surface(body.get("surface", ""))
        spoken = self._checked_reading(body, surface)
        segment = body.get("segmentId")
        try:
            result = self.app.previews.preview(path, book_id(path), surface, spoken,
                                               int(segment) if isinstance(segment, int) and not isinstance(segment, bool) else None)
        except reading_preview.PreviewError as error:
            raise ApiError(error.status, error.message, reason=error.reason, **error.extra) from error
        self._send_json(HTTPStatus.OK, result)

    def post_voice_preview(self, _query: dict[str, list[str]], value: str) -> None:
        # "Nghe thử bằng câu của sách" (hộp "Đổi giọng", hộp "Áp dụng"): một câu của nhân vật đọc bằng giọng đang cân nhắc -
        # cùng tiến trình, hàng chờ, phép nhường card cho sách và bản cất như nghe thử cách đọc tên (reading_preview.py).
        self.app._mutating()
        path = self.app._book(value)
        body = self._body()
        character = str(body.get("character", "")).strip()[:200]
        preset = str(body.get("preset", "") or "").strip()[:120]
        if not character:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu nhân vật")
        if _needs_download(preset):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Giọng này cần tải thêm trước khi nghe thử")
        segment = body.get("segmentId")
        try:
            result = self.app.previews.voice_preview(
                path, book_id(path), character, preset=preset, gender=str(body.get("gender", "") or "").strip()[:10],
                avoid=str(body.get("avoid", "") or "").strip()[:200],
                segment_id=int(segment) if isinstance(segment, int) and not isinstance(segment, bool) else None)
        except reading_preview.PreviewError as error:
            message = VOICE_PROBLEMS.get(error.reason, error.message) if error.status == HTTPStatus.BAD_REQUEST else error.message
            raise ApiError(error.status, message, reason=error.reason, **error.extra) from error
        self._send_json(HTTPStatus.OK, result)

    def media_reading_preview(self, _query: dict[str, list[str]], value: str, key: str) -> None:
        target = self.app.previews.file(book_id(self.app._book(value)), key)
        if target is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Bản nghe thử này không còn - bấm Nghe thử lại.")
        self._send_file(target, cache=True)

    @_serialized_per_book
    def post_pronunciation(self, _query: dict[str, list[str]], value: str) -> None:
        # Sửa cách đọc một tên. Giao diện KHÔNG ghi SQLite của sách: nó ghi mong muốn vào overrides.json, dây chuyền áp
        # ở ranh giới chương kế tiếp (hoặc lần chạy tới) và thu lại mọi câu đã thu có tên ấy - listener_overrides.py.
        self.app._mutating()
        path = self.app._editable(value)
        package = packages.is_package(path)  # không có xưởng: ý muốn vào lớp sửa (book_wishes), chờ Studio
        body = self._body()
        surface = _typed_surface(body.get("surface", ""))
        if body.get("withdraw") and package:
            self._withdraw(path, "pronunciations", [listener_overrides.surface_key(surface)] if surface else [], body)
            return
        if body.get("withdraw"):
            # Cách đọc chỉ sửa được trên thẻ, mà thẻ biến mất khi cách đọc đã vào sách: đã áp thì hoàn tác bằng cách xin
            # lại cách đọc cũ (`previous`, cách máy đọc lúc bấm) - câu có từ ấy được đọc lại như trước.
            previous = name_rules.clean(body.get("previous"))[:name_rules.SPOKEN_MAX]
            usable = bool(previous) and listener_overrides.pronunciation_problem(surface, previous) is None
            # Lần sửa ấy cũng đưa cách đọc vào từ điển chung ("Dùng cho mọi sách"): hoàn tác gỡ luôn mục ấy - nếu nó vẫn là
            # đúng cách đọc ấy (soát UX 01-10: hoàn tác xong, sách khác vẫn được mời dùng cách đọc vừa bỏ).
            shared = name_rules.clean(body.get("shared"))
            if shared and any(entry["surface"].casefold() == surface.casefold() and entry["spokenForm"] == shared
                              for entry in self.app.shared_readings.entries()):
                self.app.shared_readings.remove(surface)
            self._withdraw(path, "pronunciations", [listener_overrides.surface_key(surface)] if surface else [], body,
                           restore=(lambda now: listener_overrides.request_pronunciation(path, surface, previous, now=now))
                           if usable else None)
            return
        spoken = self._checked_reading(body, surface)
        # Cách đọc không bao giờ được dùng ("Mở/đóng"): giao diện tắt nút Lưu, gửi thẳng qua API cũng không được (soát UX a25 T2).
        reach = (package_reading_reach if package else reading_reach)(path, surface)
        if reach["never"]:
            raise ApiError(HTTPStatus.BAD_REQUEST, never_text(surface))
        # Chữ chưa có câu nào trong sách (gõ sai, hay chỉ có ở chương sau): vẫn ghi - nhưng nói để người nghe soát lại chữ đã gõ.
        warning = {} if reach.get("lines") else {"warning": f"Đã ghi nhưng chưa có câu chứa “{surface}” để đổi — bạn kiểm tra chữ đã gõ."}
        now = self.app.request_stamp()
        if package:
            book_wishes.request_pronunciation(path, surface, spoken, now=now)
            # Lời đáp của cuốn mở từ file giữ đúng hợp đồng với LocalStudio của điện thoại (test_book_edits): ở đó trang đọc tự hỏi `reading-reach` và nói trước khi lưu.
            self._send_json(HTTPStatus.OK, {"surface": surface, "spokenForm": spoken, "requestedAt": now})
            return
        # Như người nói (`_edited_elsewhere`): máy/cửa sổ khác vừa đổi cách đọc từ này khác điều giao diện đã thấy - vẫn ghi, báo lại.
        elsewhere = self._reading_elsewhere(path, surface, body.get("seen"))
        listener_overrides.request_pronunciation(path, surface, spoken, now=now)
        if body.get("everywhere") is True:
            # "Dùng cho mọi sách": cùng cách đọc vào từ điển chung - sách mới có từ này tự nhận nó.
            self.app.put_shared_reading({"surface": surface, "spokenForm": spoken}, source=store.summarize(path)["title"])
        self._send_json(HTTPStatus.OK, {"surface": surface, "spokenForm": spoken, "requestedAt": now, "elsewhere": elsewhere, **warning})

    @staticmethod
    def _reading_elsewhere(path: Path, surface: str, seen: Any) -> dict[str, str]:
        """{"spokenForm": cách đọc đang ghi ("" = chưa ai sửa)} khi nó khác cách đọc giao diện đã thấy (`seen`); không thì {}."""
        if not isinstance(seen, str):
            return {}
        recorded = {listener_overrides.surface_key(entry["surface"]): entry["spoken_form"]
                    for entry in listener_overrides.pronunciation_requests(listener_overrides.read_overrides(path))}
        actual = recorded.get(listener_overrides.surface_key(surface), "")
        return {"spokenForm": actual} if actual != " ".join(seen.split()) else {}

    def _withdraw(self, path: Path, section: str, keys: list[str], body: dict[str, Any], *,
                  restore: Callable[[float], None] | None = None) -> None:
        # "Hoàn tác" trên thông báo sau một quyết định trong hộp việc: bỏ yêu cầu của ĐÚNG lần bấm ấy (`requestedAt` do
        # lần bấm trả về) khi dây chuyền chưa đưa nó vào sách - thẻ hỏi lại như chưa bấm. Đã vào sách thì bỏ yêu cầu cũng
        # không đổi lại được gì: xin lại giá trị cũ nếu có cách (`restore`), không thì nói thật và giữ yêu cầu. "Giữ
        # nguyên" (`keep`) không đổi gì trong sách, áp hay chưa cũng bỏ được.
        try:
            requested_at = float(body.get("requestedAt") or 0)
        except (TypeError, ValueError):
            requested_at = 0.0
        if not keys or requested_at <= 0:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu quyết định cần hoàn tác")
        package = packages.is_package(path)
        mine = (book_wishes.made_at(path, section, keys, requested_at) if package
                else listener_overrides.requests_made_at(listener_overrides.read_overrides(path), section, keys, requested_at))
        if not mine and package:
            # Thao tác đã gửi về máy giữ sách (gửi xong là gỡ khỏi lớp sửa nên không còn ở đây): nhờ máy ấy rút đúng thao tác này.
            asked = remote_books.retract_wish(path, section, keys, requested_at)
            if asked:
                self._send_json(HTTPStatus.OK, {"undone": len(asked), "restored": False, "sent": True})
                return
        if not mine:
            raise ApiError(HTTPStatus.CONFLICT, "Quyết định này đã được thay bằng một lựa chọn sau - không còn gì để hoàn tác.")
        if package:
            # Ý muốn chờ Studio chưa vào sách bao giờ: rút là xong, ý muốn nó thay (`replaced`) trở lại.
            removed = book_wishes.withdraw(path, section, list(mine), requested_at)
            self._send_json(HTTPStatus.OK, {"undone": len(removed), "restored": False})
            return
        if not body.get("keep") and store.already_applied(path, section, mine):
            if restore is None:
                raise ApiError(HTTPStatus.CONFLICT, WITHDRAW_APPLIED[section])
            restore(time.time())
            self._send_json(HTTPStatus.OK, {"undone": len(mine), "restored": True})
            return
        # Cả mục đi kèm cùng mốc (người nói của sửa câu, bí danh của thẻ gộp tên) đi theo - như hộp "Áp dụng".
        removed = cancelled.withdraw_folded(path, section, list(mine), requested_at, now=time.time())
        self._send_json(HTTPStatus.OK, {"undone": len(removed), "restored": False})

    @_serialized_per_book
    def post_speaker(self, _query: dict[str, list[str]], value: str) -> None:
        # "Ai nói câu này": như cách đọc tên - ghi mong muốn vào overrides.json, dây chuyền áp ở ranh giới chương. Hỏi
        # SQLite (chỉ đọc) ngay bây giờ để từ chối tại chỗ những gì dây chuyền chắc chắn sẽ từ chối: câu đã đổi chữ, câu
        # không phải lời nói, người chưa có giọng.
        self.app._mutating()
        path = self.app._editable(value)
        package = packages.is_package(path)
        body = self._body()
        speaker = str(body.get("speaker", "")).strip()[:200]
        # Một câu ("Ai nói câu này") hay cả nhóm câu của một vai phụ; cả nhóm được nhận hoặc cả nhóm bị từ chối.
        raw_lines = body.get("lines") if isinstance(body.get("lines"), list) else [body]
        lines = [(str(line.get("stableId", "")).strip()[:120], str(line.get("textSha256", "")).strip()[:64])
                 for line in raw_lines if isinstance(line, dict)]
        if body.get("withdraw"):
            self._withdraw(path, "speakers", [stable_id for stable_id, _sha in lines if stable_id], body)
            return
        if not speaker or not lines or not all(stable_id and text_sha256 for stable_id, text_sha256 in lines):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu câu hoặc người nói")
        # "Người mới…": người nghe tạo người nói chưa có trong sách (tên + giới) - dây chuyền cấp giọng như bước phân vai.
        new_gender = str(body.get("newGender", "")).strip()
        if new_gender and new_gender not in listener_overrides.NEW_CHARACTER_GENDERS:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Giới của người mới không hợp lệ")
        if new_gender:
            speaker = self._checked_name(path, speaker)
        if package:
            index, cast = book_wishes.Lines(path), book_wishes.people(path)
            wishes = book_edits.load(path).get("wishes")
        for stable_id, text_sha256 in lines:
            problem = (book_wishes.speaker_problem(index, cast, stable_id, text_sha256, speaker, new_gender,
                                                   as_kind=book_wishes.pending_line_kind(wishes, stable_id, text_sha256)) if package
                       else store.speaker_request_problem(path, stable_id, text_sha256, speaker, new_gender))
            if problem is not None:
                if problem == listener_overrides.NO_VOICE and speaker == listener_overrides.UNNAMED:
                    # Sách chưa có nhóm "vai phụ không tên" nào để mượn giọng (nhóm ấy do bước phân tích tạo khi gặp vai như vậy).
                    raise ApiError(HTTPStatus.BAD_REQUEST, UNNAMED_PROBLEM)
                if problem == listener_overrides.NO_VOICE and not package and store.not_cast_yet(path):
                    # Chưa phân vai: chưa ai có giọng, không phải "người này chưa nói câu nào" (soát a83 B9).
                    raise ApiError(HTTPStatus.BAD_REQUEST, NOT_CAST_YET)
                raise ApiError(HTTPStatus.BAD_REQUEST, SPEAKER_PROBLEMS.get(problem, "Không đổi được người nói câu này"))
        now = self.app.request_stamp()
        # Cửa sổ khác (hay máy khác) vừa sửa chính câu này: `seen` là điều giao diện này tưởng đang ghi cho từng câu ("" = chưa ai quyết).
        # Khác với điều thật sự đang ghi thì báo lại để người nghe biết mình vừa ghi đè (soát UX a23 B19) - vẫn ghi, không bao giờ chặn.
        elsewhere = self._edited_elsewhere(path, lines, body.get("seen"))
        if package:
            alias = str(body.get("alias", "") or "").strip()[:200]
            if alias:
                book_wishes.request_merge(path, lines, alias, speaker, now=now, new_gender=new_gender)
            else:
                book_wishes.request_speakers(path, lines, speaker, now=now, new_gender=new_gender)
            remembered = bool(alias)
            # `elsewhere` chỉ khi lệch: lời đáp thường giữ đúng hợp đồng với LocalStudio của điện thoại (test_book_edits).
            self._send_json(HTTPStatus.OK, {"lines": len(lines), "speaker": speaker, "new": bool(new_gender),
                                            "alias": remembered, "requestedAt": now, **({"elsewhere": elsewhere} if elsewhere else {})})
            return
        alias = str(body.get("alias", "") or "").strip()[:200]
        if len(lines) > 1 or alias:
            cast_operations.request_batch(path, lines, speaker, now=now, source=alias, new_gender=new_gender,
                                           op=body.get("operationId"))
        else:
            listener_overrides.request_speakers(path, lines, speaker, now=now, new_gender=new_gender)
        # Thẻ "Một người hai tên": ngoài các câu này, ghi luôn cấp TÊN (aliases.py) - phần sau của cuốn tự hiểu.
        alias = str(body.get("alias", "") or "").strip()[:200]
        # Cùng mốc với các câu: hoàn tác lần bấm (`_withdraw`) bỏ luôn bí danh ghi đúng mốc ấy.
        remembered = bool(alias)
        # Thẻ 『』 với phạm vi "Cả cuốn": quy ước của cuốn (bracket_rule.py) - các phần sau tự áp trước khi phân vai.
        if body.get("bracketRule"):
            remembered = bracket_rule.save(path, speaker) or remembered
        self._send_json(HTTPStatus.OK, {"lines": len(lines), "speaker": speaker, "new": bool(new_gender),
                                        "alias": remembered, "requestedAt": now, "elsewhere": elsewhere})

    @staticmethod
    def _edited_elsewhere(path: Path, lines: list[tuple[str, str]], seen: Any) -> dict[str, str]:
        """{mã câu: người đang được ghi} cho những câu mà điều đang ghi (overrides.json; cuốn không có xưởng: ý muốn trong lớp sửa) khác
        điều giao diện đã thấy (`seen`)."""
        if not isinstance(seen, dict):
            return {}
        recorded = {entry["stable_id"]: entry for entry in listener_overrides.speaker_requests(Handler._requests_here(path))}
        out: dict[str, str] = {}
        for stable_id, text_sha256 in lines:
            if stable_id not in seen:
                continue
            now_there = recorded.get(stable_id)
            actual = now_there["speaker"] if now_there is not None and now_there["text_sha256"] == text_sha256 else ""
            if actual != str(seen[stable_id] or ""):
                out[stable_id] = actual
        return out

    @staticmethod
    def _requests_here(path: Path) -> dict[str, Any]:
        """Những gì đang ghi cho cuốn này, theo hình dạng overrides.json: cuốn không có xưởng giữ ý muốn trong lớp sửa (book_wishes) -
        cùng hình dạng mục, nên đọc bằng cùng các hàm `listener_overrides.*_requests`."""
        if packages.is_package(path):
            return book_edits.load(path).get("wishes") or {}
        return listener_overrides.read_overrides(path)

    @staticmethod
    def _delivery(entry: Any) -> dict[str, Any] | None:
        """Cách đọc một câu để so (`_line_elsewhere`): loại đoạn, cảm xúc, cường độ, chữ đem đọc; None = chưa ai sửa câu này."""
        if not isinstance(entry, dict):
            return None
        intensity = entry.get("intensity")
        return {"kind": str(entry.get("kind") or ""), "emotion": str(entry.get("emotion") or ""),
                "intensity": int(intensity) if isinstance(intensity, (int, float)) and not isinstance(intensity, bool) else None,
                "spoken": entry["spoken"] if isinstance(entry.get("spoken"), str) else None}

    @staticmethod
    def _line_elsewhere(path: Path, stable_id: str, text_sha256: str, body: dict[str, Any]) -> dict[str, Any]:
        """{"delivery": cách đọc đang ghi cho câu (None = chưa ai sửa)} khi nó khác điều giao diện đã thấy (`seen`: cách đọc ấy, null =
        chưa thấy ai sửa); không gửi `seen` (khách cũ) thì {}."""
        if "seen" not in body:
            return {}
        recorded = next((entry for entry in listener_overrides.line_requests(Handler._requests_here(path))
                         if entry["stable_id"] == stable_id and entry["text_sha256"] == text_sha256), None)
        actual = Handler._delivery(recorded)
        return {"delivery": actual} if actual != Handler._delivery(body["seen"]) else {}

    @staticmethod
    def _voice_elsewhere(path: Path, character: str, body: dict[str, Any]) -> dict[str, str]:
        """{"voice": giọng đang chờ ("" = để máy chọn / không có), "gender": giới đang chờ} khi lựa chọn giọng đang ghi cho nhân vật khác
        lựa chọn hộp "Đổi giọng" đã thấy. `seen` = mốc của lựa chọn đang chờ hộp thấy (0 = không có gì chờ): cùng mốc là cùng lựa chọn
        (dù dây chuyền đã áp nó); hộp không thấy gì chờ mà điều đang ghi đã áp rồi thì cũng không lệch."""
        seen = body.get("seen")
        if not isinstance(seen, (int, float)) or isinstance(seen, bool):
            return {}
        key = listener_overrides.character_key(character)
        recorded = (Handler._requests_here(path).get("voices") or {}).get(key)
        recorded = recorded if isinstance(recorded, dict) else None
        try:
            recorded_at = float(recorded.get("requested_at") or 0) if recorded else 0.0
        except (TypeError, ValueError):
            recorded_at = 0.0
        # Cuốn không có xưởng không bao giờ áp ý muốn: có là đang chờ.
        waiting = recorded if packages.is_package(path) else waiting_voice(path, key)
        if abs(recorded_at - float(seen)) < 1e-6 or (not seen and waiting is None):
            return {}
        preset = str((waiting or {}).get("preset") or "")
        return {"voice": humanize.voice_label(preset) if preset else "", "gender": str((waiting or {}).get("gender") or "")}

    def get_voice_choices(self, query: dict[str, list[str]], value: str) -> None:
        # Màn "Đổi giọng" của một nhân vật (voice_picker.py): mọi giọng dùng được, giọng máy gợi ý, ai đang dùng giọng nào.
        view = voice_choices(self.app._book(value), (query.get("character") or [""])[0][:200])
        if view is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Nhân vật này chưa có giọng trong sách")
        self._send_json(HTTPStatus.OK, view)

    @_serialized_per_book
    def post_line(self, _query: dict[str, list[str]], value: str) -> None:
        # Cách đọc một câu (tab Kịch bản): loại đoạn, cảm xúc, cường độ - và người nói khi câu từ lời kể thành lời thoại.
        # Như người nói: ghi mong muốn vào overrides.json, dây chuyền áp ở ranh giới chương; từ chối tại chỗ những gì dây
        # chuyền chắc chắn sẽ từ chối.
        self.app._mutating()
        path = self.app._editable(value)
        package = packages.is_package(path)
        body = self._body()
        stable_id = str(body.get("stableId", "")).strip()[:120]
        text_sha256 = str(body.get("textSha256", "")).strip()[:64]
        if body.get("withdraw"):
            # "Hoàn tác" trên thông báo: bỏ đúng lần sửa ấy (`requestedAt`), yêu cầu nó thay trở lại; đã vào sách thì nói thật (soát a89 V7).
            self._withdraw(path, "lines", [stable_id] if stable_id else [], body)
            return
        kind = str(body.get("kind") or "").strip()[:20]
        emotion = str(body.get("emotion") or "").strip()[:20]
        speaker = str(body.get("speaker") or "").strip()[:200]
        raw = body.get("intensity")
        intensity = int(raw) if isinstance(raw, (int, float)) and not isinstance(raw, bool) else None
        # Chữ đem đọc (STUDIO_REVIEW mục 7): None = không đụng, "" = trả về chữ của sách.
        spoken = str(body["spoken"])[:2200] if isinstance(body.get("spoken"), str) else None
        if not stable_id or not text_sha256 or not (kind or emotion or intensity is not None or speaker or spoken is not None):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu câu hoặc thay đổi")
        if package:
            if intensity is not None and not 0 <= intensity <= book_wishes.INTENSITY_MAX:
                raise ApiError(HTTPStatus.BAD_REQUEST, f"Cường độ phải từ 0 tới {book_wishes.INTENSITY_MAX}")
            problem = book_wishes.line_problem(book_wishes.Lines(path), book_wishes.people(path), stable_id, text_sha256,
                                               kind=kind, emotion=emotion, speaker=speaker, spoken=spoken)
        else:
            problem = store.line_request_problem(path, stable_id, text_sha256, kind=kind, emotion=emotion,
                                                 intensity=intensity, speaker=speaker, spoken=spoken)
        if problem is not None:
            raise ApiError(HTTPStatus.BAD_REQUEST, LINE_PROBLEMS.get(problem, "Không đổi được cách đọc câu này"))
        # Như người nói: máy/cửa sổ khác vừa đổi cách đọc câu này khác điều giao diện đã thấy - vẫn ghi, báo lại (chỉ khi lệch).
        elsewhere = self._line_elsewhere(path, stable_id, text_sha256, body)
        write = book_wishes.request_line if package else listener_overrides.request_line
        now = self.app.request_stamp()
        write(path, stable_id, text_sha256, kind=kind, emotion=emotion, intensity=intensity,
              speaker=speaker, spoken=spoken, now=now)
        self._send_json(HTTPStatus.OK, {"stableId": stable_id, "kind": kind, "emotion": emotion, "intensity": intensity,
                                        "spoken": spoken, "requestedAt": now, **({"elsewhere": elsewhere} if elsewhere else {})})

    def post_narrator_section(self, _query: dict[str, list[str]], value: str) -> None:
        # Thẻ "người kể của đoạn khác" (narrator_cards.py): quyết định lưu ở narrator_sections.json cạnh sổ dự án; dây chuyền
        # đọc lại ở mỗi lô phân tích chưa chạy. Chỉ dự án có xưởng trên máy này - cuốn nhập từ file không có phân tích để áp.
        self.app._mutating()
        path = self.app._book(value)
        try:
            result = narrator_cards.decide(path, self._body())
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        self._send_json(HTTPStatus.OK, result)

    @_serialized_per_book
    def post_voice(self, _query: dict[str, list[str]], value: str) -> None:
        # Giọng / giới của MỘT nhân vật (thẻ "Nam hay nữ", "Chung giọng"): như người nói - ghi mong muốn vào overrides.json,
        # dây chuyền áp ở ranh giới chương; hỏi SQLite chỉ đọc bằng đúng phép dây chuyền dùng để từ chối tại chỗ.
        self.app._mutating()
        path = self.app._editable(value)
        package = packages.is_package(path)
        body = self._body()
        character = str(body.get("character", "")).strip()[:200]
        if body.get("withdraw"):
            self._withdraw(path, "voices", [listener_overrides.character_key(character)] if character else [], body)
            return
        preset = str(body.get("preset", "") or "").strip()[:120]
        gender = str(body.get("gender", "") or "").strip()[:10]
        avoid = str(body.get("avoid", "") or "").strip()[:200]
        if not character:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu nhân vật")
        if _needs_download(preset):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Giọng này cần tải thêm trước khi chọn")
        if package and not (preset or gender or avoid):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu giọng hoặc giới tính")
        problem = (book_wishes.voice_problem(book_wishes.people(path), character, preset=preset, gender=gender, avoid=avoid) if package
                   else store.voice_request_problem(path, character, preset=preset, gender=gender, avoid=avoid))
        if problem is not None:
            raise ApiError(HTTPStatus.BAD_REQUEST, VOICE_PROBLEMS.get(problem, "Không đổi được giọng nhân vật này"))
        now = self.app.request_stamp()
        # Như người nói: máy/cửa sổ khác vừa chọn giọng khác cho người này - vẫn ghi, báo lại (chỉ khi lệch: lời đáp thường như cũ).
        elsewhere = self._voice_elsewhere(path, character, body)
        write = book_wishes.request_voice if package else listener_overrides.request_voice
        write(path, character, preset=preset, gender=gender, avoid=avoid, now=now)
        self._send_json(HTTPStatus.OK, {"character": character, "preset": preset, "gender": gender,
                                        "avoid": avoid, "requestedAt": now, **({"elsewhere": elsewhere} if elsewhere else {})})

    @_serialized_per_book
    def post_review(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._mutating()  # ghi reviews.json và (Cần thu lại) overrides.json - như mọi yêu cầu sửa khác
        body = self._body()
        verdict = body.get("verdict")
        if verdict not in (None, "ok", "redo"):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Phán quyết không hợp lệ")
        # Một câu (`stableId`) hay cả nhóm (`lines`: Shift-chọn ở tab Kịch bản) - cả nhóm cùng một mốc `now`, nên hộp "Áp dụng"
        # đếm một lần bấm là một thay đổi (store.BY_CLICK) và bỏ được cả nhóm.
        refs = body.get("lines")
        stable_ids = ([str(item.get("stableId", ""))[:80] for item in refs[:2000] if isinstance(item, dict)]
                      if isinstance(refs, list) else [str(body.get("stableId", ""))[:80]])
        project = self.app._editable(value)
        now = self.app.request_stamp()
        # Một câu: lời đáp `{ok}` như trước (điện thoại và hợp đồng ghi sẵn đáp y vậy); nhóm: thêm số câu + mốc để Hoàn tác.
        reply = (lambda count: {"ok": True, "lines": count, "requestedAt": now}) if isinstance(refs, list) else (lambda _count: {"ok": True})
        # Phán quyết máy/cửa sổ khác vừa ghi cho câu này khác điều giao diện đã thấy (`seen`: {mã câu: "ok" | "redo" | ""}): vẫn ghi, báo lại
        # để người dùng chọn giữ của mình hay lấy của máy kia (soát a27 lỗi 4). Cuốn không có xưởng chỉ có "Cần thu lại" (ý muốn chờ Studio).
        seen = body.get("seen")
        if packages.is_package(project):
            retakes = (self._requests_here(project).get("retakes") or {})
            before = {stable_id: {"verdict": "redo"} for stable_id in stable_ids if stable_id in retakes}
        else:
            before = self.app.reviews.get(project)
        elsewhere = {stable_id: str((before.get(stable_id) or {}).get("verdict") or "") for stable_id in stable_ids
                     if isinstance(seen, dict) and stable_id in seen
                     and str((before.get(stable_id) or {}).get("verdict") or "") != str(seen[stable_id] or "")}
        if packages.is_package(project):
            # Cuốn không có xưởng chưa có hàng đợi "Cần nghe lại": chỉ phần "Cần thu lại" - ý muốn chờ Studio.
            lines = book_wishes.Lines(project)
            asked: list[tuple[str, str]] = []
            sent: list[str] = []
            for stable_id in stable_ids:
                found = lines.get(stable_id)
                if verdict == "redo" and found is not None and found[1].get("textSha256"):
                    asked.append((stable_id, str(found[1]["textSha256"])))
                elif verdict != "redo":
                    book_wishes.cancel_retake(project, stable_id)
                    if stable_id not in retakes:
                        sent.extend(remote_books.retract_wish(project, "retakes", [stable_id]))  # đã gửi đi rồi: nhờ máy giữ sách rút
            if asked:
                book_wishes.request_retakes(project, asked, now=now)
            self._send_json(HTTPStatus.OK, {**reply(len(asked)), **({"sent": True} if sent else {}),
                                            **({"elsewhere": elsewhere} if elsewhere else {})})
            return
        chapter_id = int(body.get("chapterId", 0))
        asked_count = 0
        try:
            # Cả nhóm ghi MỘT lần (reviews.set_many): có câu đã đổi bản thu thì không câu nào được ghi (soát a89 V2).
            self.app.reviews.set_many(project, stable_ids, verdict, chapter_id, audio_sha256=body.get("audioSha256"))
        except ValueError as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        for stable_id in stable_ids:
            # "Cần thu lại" là một yêu cầu cho dây chuyền (overrides.json `retakes`: thu bằng hạt giống mới ở lần chạy tới -
            # sách đã xong: nút "Áp dụng thay đổi"); đổi ý thì bỏ yêu cầu chưa áp.
            # (Mỗi câu một lần ghi: gom lại cần `listener_overrides.request_retakes` - nhánh khoá; xem result.md.)
            text_sha256 = store.segment_text_sha256(project, stable_id)
            if verdict == "redo" and text_sha256:
                listener_overrides.request_retake(project, stable_id, text_sha256, now=now)
                asked_count += 1
            elif verdict != "redo":
                cancelled.cancel_retake(project, stable_id, now=now)
        self._send_json(HTTPStatus.OK, {**reply(asked_count), **({"elsewhere": elsewhere} if elsewhere else {})})

    def put_cover(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._mutating()
        path = self.app._editable(value)
        # Ảnh chụp điện thoại vài MB thành data URL còn to hơn 1/3: trần riêng cho đúng yêu cầu này.
        body = self._body(limit=covers.MAX_UPLOAD_BYTES * 4 // 3 + 4096)
        ticket = self.app.cover_ticket(path)  # theo lúc bắt đầu: ảnh mạng về chậm không đè lên ảnh đặt sau nó
        if packages.is_package(path):
            # Cuốn nhập từ file: bìa người nghe đặt nằm ở lớp sửa (edits/cover.jpg), bìa của người làm sách giữ nguyên.
            try:
                raw = (cover_search.download_image(str(body["url"])) if body.get("url")
                       else covers.decode_data_url(str(body.get("image", ""))))
                with self.app.cover_turn(path, ticket):
                    cover = book_edits.set_cover(path, raw)
            except covers.CoverError as exc:
                raise ApiError(HTTPStatus.BAD_REQUEST, str(exc)) from exc
            self._send_json(HTTPStatus.OK, {"cover": cover})
            return
        try:
            if body.get("url"):
                # Ảnh chọn từ kết quả "Tìm bìa trên mạng": máy chủ tự tải, chỉ từ các nguồn đã cho phép.
                raw = cover_search.download_image(str(body["url"]))
                with self.app.cover_turn(path, ticket):
                    covers.save_cover_bytes(path, raw)
            else:
                data = covers.decode_data_url(str(body.get("image", "")))
                with self.app.cover_turn(path, ticket):
                    covers.save_cover_bytes(path, data)
        except covers.CoverError as exc:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(exc)) from exc
        self._send_json(HTTPStatus.OK, {"cover": covers.cover_view(path, value)})

    def get_cover_search(self, query: dict[str, list[str]], value: str) -> None:
        self.app._book(value)
        self._send_json(HTTPStatus.OK, cover_search.search((query.get("q") or [""])[0]))

    def delete_cover(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._mutating()
        path = self.app._editable(value)
        with self.app.cover_turn(path, self.app.cover_ticket(path)):
            if packages.is_package(path):
                book_edits.remove_cover(path)
            else:
                covers.remove_cover(path)
        self._send_json(HTTPStatus.OK, {"cover": None})

    def media_cover(self, _query: dict[str, list[str]], value: str) -> None:
        path = self.app.cover_file(self.app._listenable(value))
        if path is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Sách này chưa có ảnh bìa")
        self._send_file(path, cache=True)

    def get_volumes(self, _query: dict[str, list[str]], value: str) -> None:
        from .. import book_volumes
        book = self.app.listen_book(value)
        self._send_json(HTTPStatus.OK, {"chapters": book.get("chapters", []), "volumes": book_volumes.volumes_of(book)})

    def put_volumes(self, _query: dict[str, list[str]], value: str) -> None:
        from .. import book_volumes
        self.app._mutating()
        root = self.app._editable(value)
        body = self._body()
        with self.app._queue_lock:
            if self.app._busy_elsewhere() is not None:
                raise ApiError(HTTPStatus.CONFLICT, "Đợi sách đang làm xong rồi sắp xếp quyển.")
            try:
                if packages.is_package(root):
                    candidate = book_volumes.rearrange(packages.manifest(root), body.get("volumes"))
                    atomic_write_bytes(root / packages.MANIFEST, bookfile.json_bytes(book_volumes.nested(candidate)))
                else:
                    book_volumes.organize(root, body.get("volumes"))
            except (ValueError, TypeError, KeyError) as error:
                raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        self._send_json(HTTPStatus.OK, {"ok": True})

    def put_volume_cover(self, _query: dict[str, list[str]], value: str, identifier: str) -> None:
        from .. import book_volumes
        self.app._mutating()
        root = self.app._editable(value)
        body = self._body(limit=covers.MAX_UPLOAD_BYTES * 4 // 3 + 4096)
        raw = covers.decode_data_url(str(body["image"])) if body.get("image") else None
        with self.app._queue_lock:
            if self.app._busy_elsewhere() is not None:
                raise ApiError(HTTPStatus.CONFLICT, "Đợi sách đang làm xong rồi đặt bìa quyển.")
            if packages.is_package(root):
                from .. import book_paths
                book = dict(packages.manifest(root))
                volume = next((v for v in book_volumes.volumes_of(book) if v["id"] == int(identifier)), None)
                if volume is None:
                    raise ApiError(HTTPStatus.NOT_FOUND, "Không có quyển này")
                volume = dict(volume)
                volume["cover"] = None
                if raw is not None:
                    jpeg, meta = covers.render_cover(raw)
                    name = f"covers/{int(identifier)}.jpg"
                    target = book_paths.inside(root, str((root / name).resolve()))
                    target.parent.mkdir(parents=True, exist_ok=True)
                    atomic_write_bytes(target, jpeg)
                    volume["cover"] = {**meta, "file": name, "version": covers.content_version(jpeg)}
                    book["package"] = {**book["package"], "files": {**book["package"]["files"], name: bookfile.describe(jpeg)}}
                book["volumes"] = [volume if v["id"] == int(identifier) else v for v in book_volumes.volumes_of(book)]
                atomic_write_bytes(root / packages.MANIFEST, bookfile.json_bytes(book_volumes.nested(book)))
            else:
                book_volumes.save_cover(root, int(identifier), raw)
        self._send_json(HTTPStatus.OK, {"ok": True})

    def media_volume_cover(self, _query: dict[str, list[str]], value: str, identifier: str) -> None:
        from .. import book_volumes
        root = self.app._listenable(value)
        if packages.is_package(root):
            volume = next((v for v in book_volumes.volumes_of(packages.manifest(root)) if v["id"] == int(identifier)), None)
            path = packages._file(root, volume["cover"]["file"]) if volume and volume.get("cover") else None
        else:
            volumes = book_volumes.project(root, listen_view.chapters(root))
            volume = next((v for v in volumes if v["id"] == int(identifier)), None)
            path = book_volumes.cover_files(root, [volume])[volume["cover"]["file"]] if volume and volume.get("cover") else None
        if path is None:
            path = self.app.cover_file(root)
        if path is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Quyển này chưa có ảnh bìa")
        self._send_file(path, cache=True)

    def post_reveal_export(self, _query: dict[str, list[str]]) -> None:
        folder = str(self._body().get("folder", ""))
        if folder not in self.app.exports:
            raise ApiError(HTTPStatus.FORBIDDEN, "Không mở được thư mục này")
        actions.reveal(Path(folder))
        self._send_json(HTTPStatus.OK, {"ok": True})

    def post_open_url(self, _query: dict[str, list[str]]) -> None:
        # Cửa sổ Tauri nuốt `target=_blank`: trang nhờ máy chủ mở liên kết ngoài. Chỉ http/https; đường này không có trong
        # remote_studio.ALLOWED nên thiết bị ở xa không bao giờ chạm tới.
        try:
            actions.open_url(str(self._body().get("url", "")))
        except ValueError as exc:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(exc)) from exc
        self._send_json(HTTPStatus.OK, {"ok": True})

    def get_sync(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.sync_view())

    def post_sync(self, _query: dict[str, list[str]]) -> None:
        self._mutating_guard()
        self._send_json(HTTPStatus.OK, self.app.set_sync(bool(self._body().get("enabled"))))

    def post_sync_studio(self, _query: dict[str, list[str]]) -> None:
        # Chỉ trên chính máy này: remote_studio.ALLOWED không có đường /api/sync nào.
        self._mutating_guard()
        self._send_json(HTTPStatus.OK, self.app.set_remote_studio(bool(self._body().get("enabled"))))

    def post_sync_pairing(self, _query: dict[str, list[str]]) -> None:
        self._mutating_guard()
        if self.app.sync_server is None:
            raise ApiError(HTTPStatus.CONFLICT, "Bật đồng bộ trước rồi mới ghép điện thoại")
        self.app.devices.start_pairing()
        self._send_json(HTTPStatus.OK, self.app.sync_view())

    def delete_sync_pairing(self, _query: dict[str, list[str]]) -> None:
        self.app.devices.cancel_pairing()
        self._send_json(HTTPStatus.OK, self.app.sync_view())

    def delete_sync_device(self, _query: dict[str, list[str]], device: str) -> None:
        self._mutating_guard()
        self.app.devices.revoke(device)
        self.app.remote.forget(device)
        self._send_json(HTTPStatus.OK, self.app.sync_view())

    def post_sync_device_name(self, _query: dict[str, list[str]], device: str) -> None:
        # Đổi tên thiết bị đã ghép ở máy này (soát a68 lỗi 16: "Google sdk_gphone64_x86_64"); điện thoại tự đổi tên mình thì báo qua /sync/v1/name.
        self._mutating_guard()
        if not self.app.devices.rename(device, str(self._body().get("name", ""))):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Tên thiết bị không được để trống")
        self._send_json(HTTPStatus.OK, self.app.sync_view())

    def post_sync_device_studio(self, _query: dict[str, list[str]], device: str) -> None:
        # Quyền Studio từ xa theo TỪNG thiết bị (soát 28-09). Chỉ trên chính máy này - không nằm trong ALLOWED.
        self._mutating_guard()
        if not self.app.devices.set_studio(device, bool(self._body().get("enabled"))):
            raise ApiError(HTTPStatus.NOT_FOUND, "Không có thiết bị này")
        self._send_json(HTTPStatus.OK, self.app.sync_view())

    def get_remote(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.remote_view())

    def post_player_report(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.report_player(self._body()))

    def post_cast_scan(self, _query: dict[str, list[str]]) -> None:
        self.app.cast.scan()
        self._send_json(HTTPStatus.OK, {"scanning": True})

    def post_remote(self, _query: dict[str, list[str]], device: str) -> None:
        self._mutating_guard()
        self._send_json(HTTPStatus.OK, self.app.remote_send(device, self._body()))

    def get_remote_diagnostics(self, query: dict[str, list[str]], device: str) -> None:
        # Nhật ký + trạng thái của điện thoại đã ghép, qua cổng đồng bộ của nó (remote_books.diagnostics). Chỉ trên chính máy này:
        # remote_studio.ALLOWED không có đường này - nhật ký điện thoại không ra khỏi máy bằng Studio từ xa.
        self._send_json(HTTPStatus.OK, self.app.phone_diagnostics(device, (query.get("lines") or [""])[0]))

    def post_remote_diagnostics_save(self, query: dict[str, list[str]], device: str) -> None:
        body = self._body()
        self._send_json(HTTPStatus.OK, self.app.save_phone_diagnostics(device, body.get("lines"), self._target(body)))

    def post_diagnostics_save(self, _query: dict[str, list[str]]) -> None:
        # "Gửi nhật ký" của chính máy tính: ghi gói .zip vào thư mục người dùng chọn; app không gửi đi đâu.
        self._send_json(HTTPStatus.OK, self.app.save_own_diagnostics(self._target(self._body())))

    def _mutating_guard(self) -> None:
        if self.app.read_only:
            raise ApiError(HTTPStatus.FORBIDDEN, "Giao diện đang ở chế độ chỉ xem")

    def get_computers(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.computers_view())

    def post_computers(self, _query: dict[str, list[str]]) -> None:
        # Ghép với máy tính khác bằng địa chỉ + mã 6 số đang hiện trên máy ấy (cùng mã điện thoại dùng).
        body = self._body()
        self._send_json(HTTPStatus.OK, self.app.pair_computer(str(body.get("address") or ""), str(body.get("code") or ""),
                                                             str(body.get("fingerprint") or "")))

    def get_computers_discover(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.discover_computers())

    def get_computers_bluetooth(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.paired_bluetooth())

    def post_computer_bluetooth(self, _query: dict[str, list[str]], computer: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.set_computer_bluetooth(computer, str(self._body().get("address") or "")))

    def post_computers_refresh(self, _query: dict[str, list[str]]) -> None:
        # Máy thức trả lời trong vài giây; máy đang ngủ thì trả về ngay với `waking`, việc hỏi chạy tiếp ở nền.
        self.app.refresh_remote(wait=True, patience=REFRESH_PATIENCE_SECONDS)
        self._send_json(HTTPStatus.OK, self.app.computers_view())

    def post_computer_stop_waiting(self, _query: dict[str, list[str]], computer: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.stop_waiting_computer(computer))

    def get_computer_reachable(self, _query: dict[str, list[str]], computer: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.computer_reachable(computer))

    def peer_studio(self, _query: dict[str, list[str]], computer: str, _path: str) -> None:
        # "Mở Studio" của máy tính đã ghép: máy chủ này chuyển tiếp sang máy ấy, mã thiết bị không xuống trang (peer_studio.py).
        self._body_read = True  # cầu nối tự đọc (hay tự từ chối) thân yêu cầu
        peer_studio.bridge(self, computer, self.app.computers, self.app.version)

    def get_computer_unsent(self, _query: dict[str, list[str]], computer: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.unsent_computer_edits(computer))

    def delete_computer(self, query: dict[str, list[str]], computer: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.forget_computer(computer, (query.get("edits") or [""])[0]))

    def get_listen_library(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.listen_library())

    def post_open_book_file(self, _query: dict[str, list[str]]) -> None:
        body = self._body()
        self._send_json(HTTPStatus.OK, self.app.open_book_file(str(body.get("path") or ""), allow_older=body.get("allowOlder") is True))

    def post_import_preview(self, _query: dict[str, list[str]]) -> None:
        body = self._body()
        self._send_json(HTTPStatus.OK, self.app.preview_text_book(str(body.get("path") or ""), body.get("splitChapters") is True, body.get("footnotes")))

    def post_import_book(self, _query: dict[str, list[str]]) -> None:
        body = self._body()
        self._send_json(HTTPStatus.OK, self.app.add_text_book(str(body.get("path") or ""), str(body.get("title") or ""),
                                                              body.get("separate") is True, body.get("splitChapters") is True,
                                                              body.get("chapters"), body.get("footnotes"), body.get("sourceFingerprint")))

    def get_import_jobs(self, _query: dict[str, list[str]]) -> None:
        # Người xem cấp app (Qt Api.qml, web useImportJobs): tiến độ khi màn Thêm sách đã đóng, làm mới thư viện khi một lượt xong.
        self._send_json(HTTPStatus.OK, self.app.import_jobs.view())

    def post_import_job_retry(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.retry_import(value))

    def delete_import_job(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._mutating()
        self._send_json(HTTPStatus.OK, {"removed": self.app.import_jobs.dismiss(value)})

    def get_chapter_text(self, _query: dict[str, list[str]], value: str, chapter: str) -> None:
        # Chữ của chương trong sách CHỈ-CÓ-CHỮ (texts/<mã>.txt): trang đọc dựng các đoạn từ đây (listen/textScript.ts).
        path = self.app._listenable(value)
        text = packages.chapter_text(path, int(chapter)) if packages.is_package(path) else None
        if not text and packages.is_package(path):
            book = packages.manifest(path)
            entry = next((item for item in book.get("chapters") or []
                          if isinstance(item, dict) and item.get("id") == int(chapter)), {})
            if entry.get("text") and remote_books.remote_of(book) is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "Mất chữ chương — bạn thêm lại đúng file sách gốc để chép bù.")
        if text is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Chương này không có chữ riêng")
        self._send_json(HTTPStatus.OK, {"chapterId": int(chapter), "text": text})

    def get_search_texts(self, query: dict[str, list[str]], value: str) -> None:
        # Ô "Tìm trong sách" (ui listen/bookSearch.ts): chữ của nhiều chương trong MỘT yêu cầu - sách 3000 chương từng phải hỏi 3000 lần
        # (~20 giây). `chapters`: mã chương theo thứ tự; `text`: những chương giao diện coi là chỉ-có-chữ - trả chữ thô như get_chapter_text,
        # giao diện chia đoạn như màn đọc; chương khác trả các câu của get_script (chữ + dấu ngăn cảnh), cùng chỉ số câu (`?at=`). Chương không
        # đọc được: `failed`. Chữ quá SEARCH_TEXT_CHARS thì trả trước các chương đã đọc - giao diện xin tiếp phần còn lại.
        path = self.app._listenable(value)
        ids = self._chapter_ids(query, "chapters")
        text_ids = set(self._chapter_ids(query, "text"))
        if not ids or len(ids) > SEARCH_TEXT_CHAPTERS:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"Cần từ 1 tới {SEARCH_TEXT_CHAPTERS} chương")
        found: Iterable[tuple[int, Any]]
        if not packages.is_package(path):
            # Dự án: chương chỉ-có-chữ không có ở đây (get_chapter_text cũng 404).
            found = ((chapter, None if chapter in text_ids else segments)
                     for chapter, segments in store.search_texts(path, ids))
        elif remote_books.remote_of(packages.manifest(path)) is not None:
            # Sách của máy khác: chữ chưa đệm phải hỏi máy ấy từng chương (get_script) - giao diện tìm từng chương như cũ.
            raise ApiError(HTTPStatus.CONFLICT, "Sách của máy khác: tìm từng chương")
        else:
            found = packages.search_texts(path, ids, text_ids)
        out: list[dict[str, Any]] = []
        size = 0
        for chapter, item in found:
            if isinstance(item, str):
                out.append({"id": chapter, "text": item})
                size += len(item)
            elif item is not None:
                out.append({"id": chapter, "segments": item})
                size += sum(len(segment["text"]) for segment in item)
            else:
                out.append({"id": chapter, "failed": True})
            if size >= SEARCH_TEXT_CHARS:
                break
        self._send_json(HTTPStatus.OK, {"chapters": out})

    @staticmethod
    def _chapter_ids(query: dict[str, list[str]], name: str) -> list[int]:
        """Danh sách mã chương `?name=1,2,3` (rỗng khi không có); sai dạng thì 400."""
        raw = ",".join(query.get(name) or [])
        try:
            return [int(item) for item in raw.split(",") if item.strip()]
        except ValueError:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Mã chương phải là số") from None

    def get_suggestions(self, _query: dict[str, list[str]], value: str) -> None:
        # Gợi ý của bộ nhập sách cho một cuốn chỉ-chữ (dòng ghi công ở đầu chương, dòng ủng hộ / nguồn ở cuối chương), kèm chúng đang bỏ khỏi phần đọc hay chưa -
        # trang sách hiện những gợi ý còn chờ để người nghe chấp nhận bất cứ lúc nào.
        path = self.app._listenable(value)
        out: list[dict[str, Any]] = []
        if packages.is_package(path):
            for chapter in packages.edited_manifest(path).get("chapters") or []:
                if not isinstance(chapter, dict) or not isinstance(chapter.get("id"), int):
                    continue
                text = packages.chapter_text(path, chapter["id"])
                skipped = set(chapter.get("skip") or [])
                for line, _at_end in importers.chapter_credit_suggestions(text) if text else []:
                    out.append({"chapter": chapter["id"], "title": chapter.get("fullTitle") or chapter.get("title") or "",
                                "line": line, "skipped": line in skipped})
        self._send_json(HTTPStatus.OK, {"suggestions": out})

    def put_skip_line(self, _query: dict[str, list[str]], value: str) -> None:
        # Người nghe chấp nhận (hay bỏ chấp nhận) một gợi ý: dòng `line` của các chương `chapters` bị bỏ khỏi phần đọc - biến đổi để
        # đọc trong lớp sửa, chữ của sách không đổi.
        self.app._mutating()
        path = self.app._editable(value)
        body = self._body()
        if not packages.is_package(path):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Chỉ sách nhập từ file mới bỏ được dòng khỏi phần đọc.")
        chapters = body.get("chapters")
        if not isinstance(body.get("line"), str):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Dòng cần bỏ phải là chữ.")
        if not isinstance(chapters, list) or any(not isinstance(item, int) or isinstance(item, bool) for item in chapters):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Không có chương này trong sách")
        self._send_json(HTTPStatus.OK, {"skip": book_edits.set_skip_line(path, chapters, body["line"], body.get("skip") is not False)})

    def get_readings(self, _query: dict[str, list[str]], value: str) -> None:
        # "Cách đọc tên" của hộp sửa sách: cách đọc riêng người nghe đặt cho cuốn nhập từ file (lớp sửa `readings`).
        path = self.app._listenable(value)
        self._send_json(HTTPStatus.OK, book_edits.readings_view(book_edits.load(path) if packages.is_package(path) else {}))

    def put_readings(self, _query: dict[str, list[str]], value: str) -> None:
        # "Đọc từ này là…": đặt (hay bỏ - `spoken` rỗng) cách đọc riêng của một từ cho cả cuốn. Chỉ giọng đọc đổi, chữ của sách không đổi.
        self.app._mutating()
        path = self.app._editable(value)
        body = self._body()
        if not packages.is_package(path):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Cuốn có xưởng sửa cách đọc tên ở Studio.")
        if not isinstance(body.get("surface"), str) or not isinstance(body.get("spoken", ""), str):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu từ hoặc cách đọc")
        self._send_json(HTTPStatus.OK, book_edits.set_reading(path, body["surface"], body.get("spoken", "")))

    def get_listen_book(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.listen_book(value))

    def get_remote_download(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.remote_download(value, "status"))

    def post_remote_download(self, _query: dict[str, list[str]], value: str) -> None:
        # "Tải về máy" cuốn của máy khác (hay tải tiếp phần còn thiếu) - chạy nền, giao diện hỏi tiến độ bằng GET.
        self._send_json(HTTPStatus.OK, self.app.remote_download(value, "start"))

    def delete_remote_download(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.remote_download(value, "cancel"))

    def post_send_edits(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.send_remote_edits(value))

    def post_progress_session(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._listenable(value)
        body = self._body()
        session = body.get("sessionId")
        if not isinstance(session, str) or not 1 <= len(session) <= 100:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu mã phiên nghe.")
        try:
            self.app.listening.begin_progress(value, session, _held_record(body))
        except StalePlayback as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        except OSError as error:
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, "Chưa mở được hồ sơ nghe. Bạn hãy thử lại.") from error
        self._send_json(HTTPStatus.OK, {"ok": True})

    def post_progress(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._listenable(value)
        body = self._body()
        self.app.sync_remote_state(value, wait=False, record=_held_record(body))
        try:
            state = self.app.listening.progress(
                value, int(body.get("chapterId", 0)), float(body.get("seconds", 0)), float(body.get("duration", 0)),
                record=_held_record(body),
                anchor=body.get("anchor"),
                session_id=body.get("sessionId"), revision=int(body.get("revision", 0)),
            )
        except StalePlayback as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        except OSError as error:
            raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, "Chưa lưu được chỗ nghe. Bạn hãy thử lại.") from error
        self._send_json(HTTPStatus.OK, state)

    def post_chapter_done(self, _query: dict[str, list[str]], value: str, chapter: str) -> None:
        self.app._listenable(value)
        body = self._body()
        self.app.sync_remote_state(value, wait=False, record=_held_record(body))
        try:  # hồ sơ của màn đang hiện: ghi đúng nó, đã xoá / chuyển thì từ chối rõ (như post_rate)
            state = self.app.listening.set_chapter_done(value, int(chapter), bool(body.get("done", True)), _held_record(body))
        except RecordGone as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        self._send_json(HTTPStatus.OK, state)

    def post_finished(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._listenable(value)
        body = self._body()
        self.app.sync_remote_state(value, wait=False, record=_held_record(body))
        try:
            state = self.app.listening.set_finished(value, bool(body.get("finished", True)), _held_record(body))
        except RecordGone as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        self._send_json(HTTPStatus.OK, state)

    def post_favorite(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._listenable(value)
        body = self._body()
        self.app.sync_remote_state(value, wait=False, record=_held_record(body))
        try:
            state = self.app.listening.set_favorite(value, bool(body.get("favorite", True)), _held_record(body))
        except RecordGone as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        self._send_json(HTTPStatus.OK, state)

    def post_rate(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._listenable(value)
        body = self._body()
        try:  # hồ sơ của phiên phát (cửa sổ khác có thể đã đổi hồ sơ đang dùng): ghi đúng nó, đã xoá / chuyển thì từ chối rõ
            self.app.listening.set_rate(value, float(body.get("rate", 1.0)), _held_record(body))
        except RecordGone as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        self._send_json(HTTPStatus.OK, {"ok": True})

    def post_listen_voice(self, _query: dict[str, list[str]], value: str) -> None:
        # Giọng Nghe ngay riêng của cuốn: đi theo hồ sơ nghe sang máy kia như tốc độ (soát a68 lỗi 8).
        self.app._listenable(value)
        body = self._body()
        try:
            self.app.listening.set_voice(value, str(body.get("voice", "")), _held_record(body))
        except RecordGone as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        self.app.sync_remote_state(value, wait=False, record=_held_record(body))
        self._send_json(HTTPStatus.OK, {"ok": True})

    # ---- hồ sơ nghe: độc lập với sách, app giữ liên kết (webui/listening.py) ----------------------------------------

    def _own_record(self, value: str, record: str) -> None:
        self.app._listenable(value)
        if self.app.listening.book_of(record) != value:
            raise ApiError(HTTPStatus.NOT_FOUND, "Không có hồ sơ nghe này")

    def get_records(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._listenable(value)
        self._send_json(HTTPStatus.OK, {"records": self.app.listening.records(value)})

    def post_record(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._listenable(value)
        self.app.listening.create_record(value, str(self._body().get("name", "")))
        self._send_json(HTTPStatus.CREATED, {"records": self.app.listening.records(value)})

    def post_record_activate(self, _query: dict[str, list[str]], value: str, record: str) -> None:
        self._own_record(value, record)
        self.app.listening.activate(value, record)
        self._send_json(HTTPStatus.OK, {"records": self.app.listening.records(value)})

    def put_record(self, _query: dict[str, list[str]], value: str, record: str) -> None:
        self._own_record(value, record)
        if not self.app.listening.rename_record(record, str(self._body().get("name", ""))):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Tên hồ sơ không được để trống")
        self._send_json(HTTPStatus.OK, {"records": self.app.listening.records(value)})

    def post_record_move(self, _query: dict[str, list[str]], value: str, record: str) -> None:
        self._own_record(value, record)
        target = str(self._body().get("book", ""))
        self.app._listenable(target)
        self.app.listening.move_record(record, target)
        self._send_json(HTTPStatus.OK, {"records": self.app.listening.records(value)})

    def delete_record(self, _query: dict[str, list[str]], value: str, record: str) -> None:
        self._own_record(value, record)
        self.app.listening.delete_record(record)
        self._send_json(HTTPStatus.OK, {"records": self.app.listening.records(value)})

    def get_sessions(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._listenable(value)
        self._send_json(HTTPStatus.OK, self.app.listening.sessions(value))

    def post_session(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._listenable(value)
        body = self._body()
        self.app.listening.add_session(value, body, record=_held_record(body))
        self._send_json(HTTPStatus.OK, {"ok": True})

    def post_reading(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._listenable(value)
        body = self._body()
        try:
            self.app.listening.set_reading(value, int(body.get("chapterId", 0)), int(body.get("index", 0)),
                                           at=body.get("at"), anchor=body.get("anchor"), record=_held_record(body), rev=body.get("rev"))
        except StalePlayback as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        self._send_json(HTTPStatus.OK, {"ok": True})

    def post_night(self, _query: dict[str, list[str]], value: str) -> None:
        self.app._listenable(value)
        body = self._body()
        try:
            self.app.listening.save_night(value, body, _held_record(body))
        except RecordGone as error:
            raise ApiError(HTTPStatus.CONFLICT, str(error)) from error
        self._send_json(HTTPStatus.OK, {"ok": True})

    def get_night(self, _query: dict[str, list[str]]) -> None:
        library = self.app.library
        self._send_json(HTTPStatus.OK, self.app.listening.latest_night(exists=lambda book: library.resolve_listenable(book) is not None))

    def post_night_dismiss(self, _query: dict[str, list[str]]) -> None:
        body = self._body()
        book = str(body.get("bookId", ""))
        self.app.listening.dismiss_night(book, str(body.get("id", "")))
        self._send_json(HTTPStatus.OK, {"ok": True})

    def post_open(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.open_existing(self._body()))

    def post_create(self, _query: dict[str, list[str]]) -> None:
        body = self._body()
        paths = self._source_paths(body.get("paths"))
        if self._remote():
            if body.get("replaces"):
                # Thay = bỏ cuốn cũ vào Thùng rác: như xoá, chỉ từ chính máy này.
                raise ApiError(HTTPStatus.FORBIDDEN, "Sửa thiết lập (làm lại sách) chỉ làm được trên máy tính")
            # "Sửa thiết lập" / "Làm lại phân tích" từ xa: thiết bị nói cuốn nào làm lại (`redoOf`), chương nguồn là các `ref:redo:...` của cuốn ấy.
            # Cuốn cũ vẫn chỉ vào Thùng rác khi nó còn làm lại được (App.create kiểm `can_redo`).
            redo_of = str(body.pop("redoOf", "") or "")
            refs = [found for found in map(remote_sources.parse, map(str, body.get("paths") or [])) if found is not None]
            if redo_of and any(found[0] != "redo" or found[1] != redo_of for found in refs):
                # Cuốn bỏ vào Thùng rác phải đúng là cuốn có các chương ấy.
                raise ApiError(HTTPStatus.BAD_REQUEST, "Các chương không thuộc cuốn đang làm lại - mở lại trang rồi làm lại.")
            body ={**body, "paths": paths, **({"replaces": redo_of} if redo_of else {})}
        self._send_json(HTTPStatus.CREATED, self.app.create(body))

    def post_scan(self, _query: dict[str, list[str]]) -> None:
        body = self._body()
        # EPUB tách vào thư viện (như "Nguồn tải lên"), không ghi cạnh file của người dùng. Từ xa: tách NGAY trong thư mục tải lên, để
        # chương của nó cũng có tham chiếu `up:...` mà thiết bị gửi lại khi tạo sách.
        epub_root = self._upload_root(actions.UPLOAD_EPUB_FOLDER) if self._remote() else self.app.library.root / "Nguồn EPUB"
        previous = self.app._book(str(body["seedFrom"])) if body.get("seedFrom") else None
        result = actions.scan_inputs(self._source_paths(body.get("paths")), epub_root=epub_root,
                                     continuation_from=previous)
        result["existing"] = self.app.existing_projects([str(row.get("sha256") or "") for row in result["files"]])
        self._send_json(HTTPStatus.OK, self._hide_sources(result, body.get("paths")) if self._remote() else result)

    def post_source_split(self, _query: dict[str, list[str]]) -> None:
        # Người dùng bấm "Tách thành N chương" (đề xuất của bước 1): các chương ghi vào thư mục mới trong thư viện, file
        # gốc giữ nguyên. Từ xa: nguồn phải là file đã gửi lên, và kết quả cũng nằm trong "Nguồn tải lên" để quét tiếp được.
        # `title`: Tên sách đang điền - dòng tên truyện đầu file trùng nó thì không thành chương "Mở đầu".
        from . import txt_split

        self.app._mutating()
        body = self._body()
        paths = self._source_paths([str(body.get("path") or "")])
        source = Path(paths[0].strip().strip('"').strip("'").strip()).expanduser()
        if not source.is_file() or source.suffix.casefold() != ".txt":
            raise ApiError(HTTPStatus.BAD_REQUEST, "Chỉ tách được một file .txt có sẵn trên máy này")
        library = Path(self.app.preferences.get()["libraryRoot"])
        root = self._upload_root() if self._remote() else library / actions.SPLIT_FOLDER
        try:
            folder = txt_split.split(source, root, str(body.get("title") or ""))
        except (OSError, ValueError) as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"Không tách được: {error}") from error
        self._send_json(HTTPStatus.OK, {"folder": self._source_ref(folder)})  # thiết bị gửi lại giá trị này để quét tiếp

    def post_source_upload(self, _query: dict[str, list[str]]) -> None:
        # Studio từ xa: điện thoại không có đường dẫn nào trên máy này để gõ - nó gửi từng chương TXT, rồi trình tạo sách
        # đi tiếp như khi chọn thư mục. Byte giữ nguyên (base64): dây chuyền tự nhận bảng mã như với file trên máy.
        self.app._mutating()
        body = self._body(limit=actions.MAX_SOURCE_UPLOAD * 4 // 3 + 4096)
        try:
            data = base64.b64decode(str(body.get("data", "")), validate=True)
        except (ValueError, binascii.Error) as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Dữ liệu file không hợp lệ") from error
        try:
            target = actions.upload_source(Path(self.app.preferences.get()["libraryRoot"]), str(body.get("folder", "")),
                                           str(body.get("name", "")), data)
        except actions.UploadEscape as error:
            raise ApiError(HTTPStatus.FORBIDDEN, str(error)) from error
        # `path`: file lẻ được quét như khi chọn từng file (tách một file cả truyện thì thư mục chương thay chỗ nó).
        self._send_json(HTTPStatus.OK, {"folder": self._source_ref(target.parent), "path": self._source_ref(target)})

    def post_first_person(self, _query: dict[str, list[str]]) -> None:
        body = self._body()
        self._send_json(HTTPStatus.OK, actions.first_person_hint(self._source_paths(body.get("paths"))))

    def get_voices(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.voices())

    def get_opened_events(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.opened_events.pending())

    def post_opened_ack(self, _query: dict[str, list[str]]) -> None:
        self.app.opened_events.ack(str(self._body().get("eventId") or ""))
        self._send_json(HTTPStatus.OK, {"ok": True})

    def get_listener_activity(self, _query: dict[str, list[str]]) -> None:
        from ipaddress import ip_address
        from .listener_activity import system_idle_ms
        local = ip_address(self.client_address[0]).is_loopback
        self._send_json(HTTPStatus.OK, {"idleMs": system_idle_ms() if local else None})

    def get_preferences(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.preferences.get())

    def post_library_move_recovery(self, _query: dict[str, list[str]]) -> None:
        self.app._mutating()
        body = self._body()
        self._send_json(HTTPStatus.OK, self.app.resolve_library_move(
            str(body.get("action") or ""), str(body.get("oldRoot") or ""), str(body.get("newRoot") or "")))

    def get_readaloud_voices(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.readaloud.voices())

    def _reading_origin(self, body: dict[str, Any]) -> str | None:
        """Gốc Nhật / Hàn để đọc tên ("ja" / "ko"/ None): `origin` trong yêu cầu thắng ("none" = không phiên âm); không có thì theo cuốn `bookId`
        (ghi đè của người dùng, không thì máy đoán từ các chương đầu và nhớ - readaloud/names.py)."""
        explicit = body.get("origin")
        if explicit in ("ja", "ko", "none"):
            return None if explicit == "none" else explicit
        book = body.get("bookId")
        if not isinstance(book, str) or not book:
            return None

        try:
            return self.app.readaloud.origins.origin(book, lambda: _package_texts(self.app, book))
        except ApiError:
            return None

    def _proven_names(self, body: dict[str, Any]) -> dict[str, str]:
        """Tên cuốn tự chứng minh (tên Nhật của cuốn gốc Nhật, tên bị hét viết HOA của mọi cuốn); cách đọc riêng của người nghe chồng lên trên."""
        book = body.get("bookId")
        if not isinstance(book, str) or not book:
            return {}
        try:
            return self.app.readaloud.origins.name_readings(book, lambda: _package_texts(self.app, book), self._reading_origin(body))
        except ApiError:
            return {}

    def _book_readings(self, body: dict[str, Any]) -> dict[str, str]:
        """Cách đọc riêng cho lần đọc này: `readings` trong yêu cầu ("Nghe thử" một cách đọc chưa lưu - kiểm như lớp sửa) thắng; không có thì
        của cuốn `bookId` (lớp sửa `readings` của cuốn nhập từ file)."""
        if "readings" in body:  # {} = nghe chữ của sách, không cách đọc riêng nào ("Nghe thử" khi ô cách đọc trống)
            return {**self._proven_names(body), **(book_edits.validate_readings(body["readings"]) if body["readings"] != {} else {})}
        book = body.get("bookId")
        if not isinstance(book, str) or not book:
            return {}
        try:
            path = self.app._listenable(book)
        except ApiError:
            return {}
        proven = self._proven_names(body)
        if not packages.is_package(path):
            return proven
        # gốc từng tên do Studio quyết (`sharedWords.readings`: "Chiaki" đọc kiểu Nhật trong cuốn không rõ gốc) đứng dưới cách đọc người nghe đặt,
        # trên tên cuốn tự chứng minh (cùng thứ tự với `ReadAloud.readingsOf` của Android)
        return {**proven, **((self.app._shared_words(book) or {}).get("readings") or {}), **(book_edits.load(path).get("readings") or {})}

    @staticmethod
    def _clip_book(body: dict[str, Any]) -> str | None:
        """Mã cuốn đang nghe (để tính clip vào "bản đọc đã làm" của cuốn), nếu yêu cầu có."""
        book = body.get("bookId")
        return book if isinstance(book, str) and book else None

    @staticmethod
    def _clip_rank(body: dict[str, Any]) -> int:
        """`rank` của yêu cầu (số đoạn người nghe phải nghe trước đoạn này, trình phát gửi); không có / không hợp lệ = việc nền."""
        rank = body.get("rank")
        return rank if isinstance(rank, int) and not isinstance(rank, bool) and 0 <= rank < readaloud.edge.RANK_BACKGROUND else readaloud.edge.RANK_BACKGROUND

    def _peer_gone(self) -> bool:
        """Người gọi đã đóng kết nối giữa lúc chờ (trình phát bỏ đoạn này: nhảy đi nơi khác, đổi giọng, đổi chương - ui httpSource huỷ lượt xin): tín hiệu bỏ
        lượt đọc của `ReadAloud.clip` (`cancelled`, uxfix70). Kết nối TLS (máy khác qua mạng) không nhìn trộm được: coi như còn."""
        sock = self.connection
        if isinstance(sock, ssl.SSLSocket):
            return False
        try:
            readable, _, _ = select.select([sock], [], [], 0)
            return bool(readable) and sock.recv(1, socket.MSG_PEEK) == b""  # có gì để đọc mà đọc ra rỗng = đầu kia đã đóng
        except (OSError, ValueError):
            return True

    def post_readaloud_clip(self, _query: dict[str, list[str]]) -> None:
        # Một đoạn chữ -> một clip (audio tốc độ 1,0 + mốc từng chữ). Lỗi nói đúng lý do (`reason`) để trình phát đổi sang giọng máy hay báo người nghe.
        body = self._body()
        text, voice = body.get("text"), body.get("voice")
        if not isinstance(text, str) or not isinstance(voice, str):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu giọng hay chữ")
        rank = self._clip_rank(body)
        # `stream: true` (trình phát gửi cho đoạn nó đang đứng chờ): clip chưa có trong bộ đệm thì phát luồng, còn lại JSON như thường (ReadAloud.clip tự bỏ qua `stream` khi không phát luồng được).
        # `localStream: true`: trình phát nhận được tiếng giọng trên máy phát luồng (FLAC, ClipStream; cả đoạn đọc trước - rank > 0 - vì giọng trên máy không có hàng chờ kết nối để nhường), `rate`: tốc độ nó đang phát.
        speed = body.get("rate")
        speed = float(speed) if isinstance(speed, (int, float)) and not isinstance(speed, bool) and 0.25 <= speed <= 4 else 1.0
        # `soundLeft`: giây người nghe còn nghe được trước đoạn này (0 = đang đứng chờ nó) - từ lúc ấy giọng trên máy không giữ khúc đã đọc xong nữa (ClipStream.reach).
        left = body.get("soundLeft")
        reach = time.perf_counter() + left if isinstance(left, (int, float)) and not isinstance(left, bool) and 0 <= left <= 3600 else math.inf
        stream = (ClipStream(self, local=body.get("localStream") is True, speed=speed, reach=reach)
                  if body.get("stream") is True and (rank == 0 or body.get("localStream") is True) and not body.get("cachedOnly") else None)
        try:
            # `cancelled`: trình phát đóng kết nối (bỏ đoạn này) thì lượt đọc dừng - mọi giọng, giọng trên máy dừng giữa các khúc / bước (uxfix70).
            clip = self.app.readaloud.clip(voice, text, cached_only=bool(body.get("cachedOnly")), origin=self._reading_origin(body),
                                           readings=self._book_readings(body), book=self._clip_book(body), rank=rank, stream=stream, cancelled=self._peer_gone)
        except Exception as error:  # đã phát thì chỉ còn nói lỗi bằng bản ghi X; lỗi bất kỳ không được rơi xuống JSON giữa lời đáp chunked
            if stream is not None and stream.sent:
                stream.fail(str(error), error.reason if isinstance(error, VoiceError) else "service")
                return
            if not isinstance(error, VoiceError):
                raise
            if error.reason == "uncached":
                # Chỉ tra bộ đệm mà chưa có là câu trả lời bình thường (trình phát hỏi hàng loạt lúc nạp chương), không phải lỗi: 200 để
                # console của trình duyệt không đầy dòng 404 đỏ.
                self._send_json(HTTPStatus.OK, {"cached": False, "reason": "uncached"})
                return
            if error.reason == "cancelled":  # người gọi đã đóng kết nối: không còn ai để trả lời
                self.close_connection = True
                return
            status = {"offline": HTTPStatus.SERVICE_UNAVAILABLE, "timeout": HTTPStatus.GATEWAY_TIMEOUT, "voice": HTTPStatus.BAD_REQUEST,
                      "empty": HTTPStatus.UNPROCESSABLE_ENTITY}.get(error.reason, HTTPStatus.BAD_GATEWAY)
            raise ApiError(status, str(error), reason=error.reason) from error
        done = {"url": f"/media/readaloud/{clip['file']}", "duration_ms": clip["duration_ms"], "words": clip["words"]}
        if stream is not None and stream.sent:
            stream.finish(without_local_paths(done) if self._remote() else done)
            return
        self._send_json(HTTPStatus.OK, done)

    def get_readaloud_vieneu(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, vieneu_module.status())

    def _start_voice_module(self, module: Any) -> None:
        # Người dùng bấm tải các lựa chọn đã đánh dấu (`choices`), hay "Cập nhật" (không có `choices`: chỉ các phần đã cũ của những gì đã tải).
        # Chung cho các mô-đun giọng tải thêm (vieneu_module, supertonic_module).
        self.app._mutating()
        choices = self._body().get("choices")
        if choices is not None and (not isinstance(choices, list) or not all(isinstance(item, str) for item in choices)):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Lựa chọn không hợp lệ")
        try:
            module.start(choices)
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        self._send_json(HTTPStatus.OK, module.status())

    def post_readaloud_vieneu(self, _query: dict[str, list[str]]) -> None:
        self._start_voice_module(vieneu_module)

    def get_readaloud_supertonic(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, supertonic_module.status())

    def post_readaloud_supertonic(self, _query: dict[str, list[str]]) -> None:
        self._start_voice_module(supertonic_module)

    def get_readaloud_voice_pick(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, voice_pick.status())

    def post_readaloud_voice_pick_measure(self, _query: dict[str, list[str]]) -> None:
        # "Đo": đo lại mọi giọng trên máy ở luồng nền (voice_pick.start).
        self.app._mutating()
        voice_pick.start()
        self._send_json(HTTPStatus.OK, voice_pick.status())

    def post_readaloud_voice_pick_choose(self, _query: dict[str, list[str]]) -> None:
        # Người dùng chọn tay giọng mặc định trên máy (`engine` "" = theo số đo).
        self.app._mutating()
        engine = self._body().get("engine")
        if not isinstance(engine, str):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu engine")
        try:
            voice_pick.set_override(engine)
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        self._send_json(HTTPStatus.OK, voice_pick.status())

    def get_readaloud_voice_speed(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, voice_speed.status())

    def post_readaloud_voice_speed(self, _query: dict[str, list[str]]) -> None:
        # "Tốc độ giọng trên máy" (voice_speed.py): Tự động / Chất lượng cao nhất / Nhanh hơn - áp từ đoạn đọc kế của Nghe ngay.
        self.app._mutating()
        choice = self._body().get("choice")
        try:
            voice_speed.set_choice(choice if isinstance(choice, str) else "")
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        self._send_json(HTTPStatus.OK, voice_speed.status())

    def post_readaloud_vieneu_accelerate(self, _query: dict[str, list[str]]) -> None:
        # Công tắc "Dùng bản tăng tốc" (vieneu_module.set_accelerate): tắt/bật cách đọc của giọng VieNeu Turbo; tự đo lại tốc độ sau đó.
        self.app._mutating()
        on = self._body().get("on")
        if not isinstance(on, bool):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu on (true/false)")
        try:
            vieneu_module.set_accelerate(on)
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        self._send_json(HTTPStatus.OK, vieneu_module.status())

    def post_readaloud_vieneu_cancel(self, _query: dict[str, list[str]]) -> None:
        # "Huỷ" khi đang tải: dừng giữa chừng, phần đã tải giữ để lần sau làm tiếp.
        self.app._mutating()
        vieneu_module.cancel()
        self._send_json(HTTPStatus.OK, vieneu_module.status())

    def post_readaloud_vieneu_remove(self, _query: dict[str, list[str]]) -> None:
        # "Gỡ": lấy lại chỗ của giọng VieNeu đã tải (Turbo / Nano / bản tăng tốc); bộ đọc chữ, bộ căn chữ và thư viện dùng chung nên ở lại.
        self.app._mutating()
        choice = self._body().get("choice")
        try:
            vieneu_module.remove(choice if isinstance(choice, str) else "")
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        self._send_json(HTTPStatus.OK, vieneu_module.status())

    def post_readaloud_supertonic_cancel(self, _query: dict[str, list[str]]) -> None:
        self.app._mutating()
        supertonic_module.cancel()
        self._send_json(HTTPStatus.OK, supertonic_module.status())

    def post_readaloud_supertonic_measure(self, _query: dict[str, list[str]]) -> None:
        self.app._mutating()
        supertonic_module.measure_again()
        self._send_json(HTTPStatus.OK, supertonic_module.status())

    def post_readaloud_supertonic_remove(self, _query: dict[str, list[str]]) -> None:
        # "Gỡ": lấy lại chỗ của giọng đã tải (thư viện dùng chung với mô-đun khác nên ở lại).
        self.app._mutating()
        choice = self._body().get("choice")
        try:
            supertonic_module.remove(choice if isinstance(choice, str) else supertonic_module.CHOICE)
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        self._send_json(HTTPStatus.OK, supertonic_module.status())

    def get_studio_engine(self, _query: dict[str, list[str]], engine: str) -> None:
        # Mô-đun tải thêm của máy đọc khác ở hộp "Đổi giọng" (voice_picker.engine_module_status): ZeroTTS, Supertonic.
        self._send_json(HTTPStatus.OK, engine_module_status(engine))

    def get_studio_engine_use(self, _query: dict[str, list[str]], engine: str) -> None:
        # Trước khi gỡ mô-đun giọng: những cuốn trong thư viện máy này đang dùng giọng của nó (voice_picker.engine_use) - nút "Gỡ" nói ra
        # rồi mới hỏi. Chỉ để nói; không chặn gỡ.
        try:
            self._send_json(HTTPStatus.OK, engine_use(self.app.library.projects(), engine))
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error

    def post_studio_engine(self, _query: dict[str, list[str]], engine: str) -> None:
        # "Tải giọng" ở hộp "Đổi giọng": tải phần còn thiếu / đã cũ ở luồng nền; hộp hỏi lại trạng thái mỗi giây.
        self.app._mutating()
        try:
            self._send_json(HTTPStatus.OK, start_engine_module(engine))
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error

    def post_studio_engine_cancel(self, _query: dict[str, list[str]], engine: str) -> None:
        # "Huỷ" khi hộp "Đổi giọng" đang tải giọng: dừng giữa chừng, phần đã tải giữ để lần sau làm tiếp.
        self.app._mutating()
        try:
            self._send_json(HTTPStatus.OK, cancel_engine_module(engine))
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error

    def post_studio_zerotts_remove(self, _query: dict[str, list[str]]) -> None:
        self.app._mutating()
        try:
            zerotts_module.remove()
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        self._send_json(HTTPStatus.OK, zerotts_module.status())

    def get_readaloud_prepare(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.readaloud.prepare.status())

    def post_readaloud_prepare(self, _query: dict[str, list[str]]) -> None:
        # "Làm trước": chữ các đoạn của những chương sắp nghe (đúng như trình phát chia) -> đọc sẵn vào bộ đệm ở luồng nền.
        self.app._mutating()
        body = self._body(limit=8 * 1024 * 1024)
        voice, texts = body.get("voice"), body.get("texts")
        if not isinstance(voice, str) or not isinstance(texts, list) or not all(isinstance(text, str) for text in texts):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu giọng hay chữ")
        try:
            self.app.readaloud._resolve(voice)
        except VoiceError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error), reason=error.reason) from error
        texts = [text for text in texts if len(text) <= readaloud.MAX_TEXT]
        self._send_json(HTTPStatus.OK, self.app.readaloud.prepare.start(voice, texts, str(body.get("label") or "")[:200], self._reading_origin(body),
                                                                         self._book_readings(body), self._clip_book(body)))

    def post_readaloud_prepare_plan(self, _query: dict[str, list[str]]) -> None:
        # Ước trước khi bấm "Làm trước": giao diện gửi số ký tự từng chương sắp nghe; máy chủ biết phần bộ đệm dành cho làm trước và tốc độ đo của giọng.
        body = self._body()
        voice, chars = body.get("voice"), body.get("chars")
        if not isinstance(voice, str) or not isinstance(chars, list) or not all(isinstance(n, int) and not isinstance(n, bool) and n >= 0 for n in chars):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu giọng hay số ký tự")
        try:
            self.app.readaloud._resolve(voice)
        except VoiceError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error), reason=error.reason) from error
        self._send_json(HTTPStatus.OK, self.app.readaloud.prepare.plan(voice, chars))

    def get_readaloud_cache(self, query: dict[str, list[str]]) -> None:
        # Bản đọc đã làm chiếm bao nhiêu: của cuốn `bookId` và cả bộ đệm.
        self._send_json(HTTPStatus.OK, self.app.readaloud.cache_usage((query.get("bookId") or [""])[0] or None))

    def delete_readaloud_cache(self, query: dict[str, list[str]]) -> None:
        # "Xoá bản đọc đã làm" của cuốn `bookId` (nghe tới đâu đọc lại tới đó); `all=1`: "Dọn bản đọc đã làm" của cả máy (Cài đặt > Giọng đọc).
        self.app._mutating()
        book = (query.get("bookId") or [""])[0]
        if not book and (query.get("all") or [""])[0] == "1":
            self._send_json(HTTPStatus.OK, self.app.readaloud.clear_all())
            return
        if not book:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu cuốn")
        self._send_json(HTTPStatus.OK, self.app.readaloud.clear_book(book))

    def delete_readaloud_prepare(self, _query: dict[str, list[str]]) -> None:
        self.app._mutating()
        self.app.readaloud.prepare.cancel()
        self._send_json(HTTPStatus.OK, self.app.readaloud.prepare.status())

    def post_readaloud_vieneu_measure(self, _query: dict[str, list[str]]) -> None:
        self.app._mutating()
        vieneu_module.measure_again()
        self._send_json(HTTPStatus.OK, vieneu_module.status())

    def get_readaloud_online(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.readaloud.online_providers())

    def put_readaloud_online(self, _query: dict[str, list[str]], provider: str) -> None:
        # Khoá đi trong THÂN yêu cầu (không bao giờ trong địa chỉ); trả về chỉ bản che.
        body = self._body()
        key, region = body.get("key"), body.get("region", "")
        if not isinstance(key, str) or len(key) > 512 or not isinstance(region, str):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Thiếu khoá")
        if provider == "azure" and not readaloud_azure.valid_region(region.strip().lower()):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Vùng Azure chưa đúng (ví dụ: southeastasia)")
        try:  # khoá rỗng = giữ khoá đã lưu, chỉ đổi vùng
            self._send_json(HTTPStatus.OK, self.app.readaloud.set_key(provider, key, region if provider == "azure" else ""))
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error

    def delete_readaloud_online(self, _query: dict[str, list[str]], provider: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.readaloud.remove_key(provider))

    def post_readaloud_online_check(self, _query: dict[str, list[str]], provider: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.readaloud.check_key(provider))

    def media_readaloud(self, _query: dict[str, list[str]], name: str) -> None:
        path = self.app.readaloud.cache.path(name)
        if path is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Không có clip này")
        self._send_file(path, cache=True)  # tên file là băm của giọng + chữ: nội dung không bao giờ đổi

    def get_analysis_models(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.analysis_models())

    def get_shared_readings(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.shared_readings_view())

    def post_shared_readings(self, _query: dict[str, list[str]]) -> None:
        self.app._mutating()
        self._send_json(HTTPStatus.OK, self.app.put_shared_reading(self._body()))

    def get_book_shared_readings(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.book_shared_readings(value, apply=False))

    def post_book_shared_readings(self, _query: dict[str, list[str]], value: str) -> None:
        self._send_json(HTTPStatus.OK, self.app.book_shared_readings(value, apply=True))

    def put_preferences(self, _query: dict[str, list[str]]) -> None:
        body = self._body()
        allowed = {key: body[key] for key in ("theme", "libraryRoot") if key in body}
        if "libraryRoot" in allowed and not (isinstance(allowed["libraryRoot"], str) and allowed["libraryRoot"].strip()):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Chọn một thư mục cho thư viện")
        if "libraryRoot" in allowed:
            from .install_paths import validate_library_folder

            try:
                validate_library_folder(Path(allowed["libraryRoot"]), getattr(self.app, "studio", None))
            except ValueError as error:
                raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        # Tốc độ và âm lượng là SỐ trong khoảng giao diện đưa ra (player.SPEEDS 0,75-3; âm lượng 0-1): trình phát nạp lại
        # chúng lúc mở app, và một giá trị hỏng (chuỗi, 5) từng được lưu nguyên.
        for key, (low, high) in NUMBER_RANGES.items():
            value = body.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and low <= float(value) <= high:
                allowed[key] = float(value)
        # Tuỳ chọn hẹn giờ ngủ chỉ nhận số trong miền của bộ chọn giá trị (cùng bảng với lúc đọc file: library.SLEEP_RANGES).
        for key, bounds in SLEEP_RANGES.items():
            if on_grid(body.get(key), bounds):
                allowed[key] = body[key]
        # Supervisor đọc thẳng khoá này (power_source.pause_on_battery_enabled) - chỉ nhận đúng True/False.
        if isinstance(body.get("pauseOnBattery"), bool):
            allowed["pauseOnBattery"] = body["pauseOnBattery"]
        if isinstance(body.get("autoMusic"), bool):
            allowed["autoMusic"] = body["autoMusic"]
        if isinstance(body.get("letterShortcuts"), bool):
            allowed["letterShortcuts"] = body["letterShortcuts"]
        if isinstance(body.get("touchSounds"), bool):
            allowed["touchSounds"] = body["touchSounds"]
        if body.get("readingSurface") in READING_SURFACES:
            allowed["readingSurface"] = body["readingSurface"]
        # Mặc định của trình tạo sách: chất lượng là một trong ba mức; giọng kể là tên giọng có thật ("" = máy đề xuất).
        if body.get("newBookProfile") in ("fast", "balanced", "high_quality"):
            allowed["newBookProfile"] = body["newBookProfile"]
        if isinstance(body.get("newBookNarrator"), str):
            narrator = body["newBookNarrator"].strip()[:80]
            if not narrator or narrator in {voice["name"] for voice in self.app.voices()}:
                allowed["newBookNarrator"] = narrator
        if "sleepSchedule" in body:
            schedule = body["sleepSchedule"]
            if schedule is None:
                allowed["sleepSchedule"] = None
            elif clean_sleep_schedule(schedule) is not None:
                allowed["sleepSchedule"] = clean_sleep_schedule(schedule)
        # Lần hẹn giờ cuối: trình phát ghi mỗi lần người nghe tự đặt hẹn giờ; giá trị hỏng bỏ qua (không có lệnh xoá - chỉ "chưa từng đặt" mới là None).
        if clean_last_sleep(body.get("lastSleep")) is not None:
            allowed["lastSleep"] = clean_last_sleep(body["lastSleep"])
        if "libraryRoot" in allowed:
            updated = self.app.change_library_preferences(allowed)
        else:
            updated = self.app.preferences.update(allowed)
        self._send_json(HTTPStatus.OK, updated)

    def post_book_templates(self, _query: dict[str, list[str]]) -> None:
        """Mẫu thiết lập có tên: MỘT thao tác (lưu / đổi tên / xoá / đặt lại) áp lên danh sách mới nhất, không ghi cả danh sách - hai thiết bị
        cùng sửa không đè mất nhau. Trả cả tuỳ chọn như PUT /api/preferences."""
        body = self._body()
        voices = {voice["name"] for voice in self.app.voices()}
        try:
            updated = self.app.preferences.modify(
                lambda prefs: {"bookTemplates": apply_book_template_op(prefs.get("bookTemplates") or [], body, voices)})
        except BookTemplateError as error:
            raise ApiError(error.status, str(error)) from error
        self._send_json(HTTPStatus.OK, updated)

    def post_app_update(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.install_update())

    def post_app_check_update(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self.app.check_for_update())

    def _studio_setup(self) -> Any:
        if self.app.studio is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Bản này không cài Studio từ trong app (Studio là runtime cạnh mã nguồn)")
        return self.app.studio

    def get_studio_setup(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self._studio_setup().status())

    def post_studio_setup(self, _query: dict[str, list[str]]) -> None:
        setup = self._studio_setup()
        with self.app._queue_lock:
            if self.app._busy_elsewhere() is not None:
                raise ApiError(HTTPStatus.CONFLICT, "Bạn chờ sách đang chạy, khởi động hoặc tạm dừng xong rồi cập nhật Studio.")
            setup.busy = self.app._busy_elsewhere
            self.app.previews.shutdown()
            result = setup.start()
        self._send_json(HTTPStatus.OK, result)

    def post_studio_setup_cancel(self, _query: dict[str, list[str]]) -> None:
        self._send_json(HTTPStatus.OK, self._studio_setup().cancel())

    def delete_studio_setup(self, _query: dict[str, list[str]]) -> None:
        setup = self._studio_setup()
        busy = self.app._busy_elsewhere()
        if busy is not None:
            raise ApiError(HTTPStatus.CONFLICT, f"Đang làm cuốn \"{busy.name}\" - dừng cuốn ấy trước khi gỡ Studio")
        self.app.previews.shutdown()
        self._send_json(HTTPStatus.OK, setup.remove())

    @staticmethod
    def _picker_start(value: Any) -> str:
        # Called only for an explicit picker request, never while loading a book.
        from ..book_paths import network

        text = str(value or "")
        if not text or network(text) or not Path(text).is_absolute() or network(os.path.normpath(text)):
            return ""
        try:
            return text if Path(text).is_dir() else ""
        except (OSError, ValueError):
            return ""

    def post_pick_folder(self, _query: dict[str, list[str]]) -> None:
        if self.app.dialogs is None:
            raise ApiError(HTTPStatus.NOT_IMPLEMENTED, "Không có hộp thoại chọn thư mục ở chế độ này")
        body = self._body()
        path = self.app.dialogs.pick_folder(str(body.get("title", "Chọn thư mục")), self._picker_start(body.get("start")))
        self._send_json(HTTPStatus.OK, {"path": path})

    def post_pick_files(self, _query: dict[str, list[str]]) -> None:
        if self.app.dialogs is None:
            raise ApiError(HTTPStatus.NOT_IMPLEMENTED, "Không có hộp thoại chọn file ở chế độ này")
        body = self._body()
        kind = "music" if body.get("kind") == "music" else "chapters"  # loại file hộp chọn cho xem: chương truyện hay nhạc
        paths = self.app.dialogs.pick_files(str(body.get("title", "Chọn file TXT")), self._picker_start(body.get("start")), kind)
        self._send_json(HTTPStatus.OK, {"paths": paths})

    def media_voice(self, _query: dict[str, list[str]], name: str) -> None:
        path = self.app.voice_file(name)
        if path is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Giọng này chưa có bản nghe thử trên máy này (bản nghe thử đi kèm Studio)")
        self._send_file(path, cache=True)

    def media_chapter(self, _query: dict[str, list[str]], value: str, chapter: str) -> None:
        book = self.app._listenable(value)
        path = (packages.chapter_file(book, int(chapter)) if packages.is_package(book)
                else store.chapter_audio_path(book, int(chapter)))
        if path is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Chương này chưa nghe được")
        self._send_file(path)

    def media_sample(self, _query: dict[str, list[str]], value: str, segment: str) -> None:
        book = self.app._listenable(value)
        path = (packages.sample_file(book, int(segment)) if packages.is_package(book)
                else store.sample_audio_path(book, int(segment)))
        if path is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Không có câu mẫu")
        self._send_file(path)


BOOK = r"/api/books/([A-Za-z0-9_-]+)"
LISTEN = r"/api/listen/books/([A-Za-z0-9_-]+)"
ROUTES: list[Route] = [
    ("GET", re.compile(r"/api/app"), Handler.get_app),
    ("POST", re.compile(r"/api/app/update"), Handler.post_app_update),
    ("POST", re.compile(r"/api/app/check-update"), Handler.post_app_check_update),
    ("GET", re.compile(r"/api/studio/setup"), Handler.get_studio_setup),
    ("POST", re.compile(r"/api/studio/setup"), Handler.post_studio_setup),
    ("POST", re.compile(r"/api/studio/setup/cancel"), Handler.post_studio_setup_cancel),
    ("GET", re.compile(r"/api/studio/(zerotts|supertonic)"), Handler.get_studio_engine),
    ("GET", re.compile(r"/api/studio/(zerotts|supertonic)/use"), Handler.get_studio_engine_use),
    ("POST", re.compile(r"/api/studio/(zerotts|supertonic)"), Handler.post_studio_engine),
    ("POST", re.compile(r"/api/studio/(zerotts|supertonic)/cancel"), Handler.post_studio_engine_cancel),
    ("POST", re.compile(r"/api/studio/zerotts/remove"), Handler.post_studio_zerotts_remove),
    ("DELETE", re.compile(r"/api/studio/setup"), Handler.delete_studio_setup),
    ("GET", re.compile(r"/api/library"), Handler.get_library),
    ("GET", re.compile(r"/api/voices"), Handler.get_voices),
    ("GET", re.compile(r"/api/readaloud/voices"), Handler.get_readaloud_voices),
    ("POST", re.compile(r"/api/readaloud/clip"), Handler.post_readaloud_clip),
    ("GET", re.compile(r"/api/readaloud/vieneu"), Handler.get_readaloud_vieneu),
    ("GET", re.compile(r"/api/readaloud/prepare"), Handler.get_readaloud_prepare),
    ("POST", re.compile(r"/api/readaloud/prepare"), Handler.post_readaloud_prepare),
    ("POST", re.compile(r"/api/readaloud/prepare/plan"), Handler.post_readaloud_prepare_plan),
    ("GET", re.compile(r"/api/readaloud/cache"), Handler.get_readaloud_cache),
    ("DELETE", re.compile(r"/api/readaloud/cache"), Handler.delete_readaloud_cache),
    ("DELETE", re.compile(r"/api/readaloud/prepare"), Handler.delete_readaloud_prepare),
    ("POST", re.compile(r"/api/readaloud/vieneu"), Handler.post_readaloud_vieneu),
    ("POST", re.compile(r"/api/readaloud/vieneu/measure"), Handler.post_readaloud_vieneu_measure),
    ("POST", re.compile(r"/api/readaloud/vieneu/cancel"), Handler.post_readaloud_vieneu_cancel),
    ("POST", re.compile(r"/api/readaloud/vieneu/remove"), Handler.post_readaloud_vieneu_remove),
    ("POST", re.compile(r"/api/readaloud/vieneu/accelerate"), Handler.post_readaloud_vieneu_accelerate),
    ("GET", re.compile(r"/api/readaloud/supertonic"), Handler.get_readaloud_supertonic),
    ("GET", re.compile(r"/api/readaloud/voice-speed"), Handler.get_readaloud_voice_speed),
    ("GET", re.compile(r"/api/readaloud/voice-pick"), Handler.get_readaloud_voice_pick),
    ("POST", re.compile(r"/api/readaloud/voice-pick/measure"), Handler.post_readaloud_voice_pick_measure),
    ("POST", re.compile(r"/api/readaloud/voice-pick/choose"), Handler.post_readaloud_voice_pick_choose),
    ("POST", re.compile(r"/api/readaloud/voice-speed"), Handler.post_readaloud_voice_speed),
    ("POST", re.compile(r"/api/readaloud/supertonic"), Handler.post_readaloud_supertonic),
    ("POST", re.compile(r"/api/readaloud/supertonic/measure"), Handler.post_readaloud_supertonic_measure),
    ("POST", re.compile(r"/api/readaloud/supertonic/cancel"), Handler.post_readaloud_supertonic_cancel),
    ("POST", re.compile(r"/api/readaloud/supertonic/remove"), Handler.post_readaloud_supertonic_remove),
    ("GET", re.compile(r"/api/readaloud/online"), Handler.get_readaloud_online),
    ("PUT", re.compile(r"/api/readaloud/online/(azure|google|fpt|viettel)"), Handler.put_readaloud_online),
    ("DELETE", re.compile(r"/api/readaloud/online/(azure|google|fpt|viettel)"), Handler.delete_readaloud_online),
    ("POST", re.compile(r"/api/readaloud/online/(azure|google|fpt|viettel)/check"), Handler.post_readaloud_online_check),
    ("GET", re.compile(r"/api/listener-activity"), Handler.get_listener_activity),
    ("GET", re.compile(r"/api/preferences"), Handler.get_preferences),
    ("POST", re.compile(r"/api/library-move/recovery"), Handler.post_library_move_recovery),
    ("GET", re.compile(r"/api/host/opened"), Handler.get_opened_events),
    ("POST", re.compile(r"/api/host/opened/ack"), Handler.post_opened_ack),
    ("PUT", re.compile(r"/api/preferences"), Handler.put_preferences),
    ("POST", re.compile(r"/api/book-templates"), Handler.post_book_templates),
    ("POST", re.compile(r"/api/scan"), Handler.post_scan),
    ("POST", re.compile(r"/api/sources/upload"), Handler.post_source_upload),
    ("POST", re.compile(r"/api/sources/split"), Handler.post_source_split),
    ("POST", re.compile(r"/api/first-person"), Handler.post_first_person),
    ("POST", re.compile(r"/api/books"), Handler.post_create),
    ("POST", re.compile(r"/api/books/open"), Handler.post_open),
    ("POST", re.compile(r"/api/dialog/folder"), Handler.post_pick_folder),
    ("POST", re.compile(r"/api/dialog/files"), Handler.post_pick_files),
    ("GET", re.compile(BOOK), Handler.get_book),
    ("GET", re.compile(BOOK + r"/cast"), Handler.get_cast),
    ("GET", re.compile(BOOK + r"/cast-history"), Handler.get_cast_history),
    ("POST", re.compile(BOOK + r"/cast-history/undo"), Handler.post_cast_undo),
    ("GET", re.compile(BOOK + r"/avatar"), Handler.get_avatar_status),
    ("POST", re.compile(BOOK + r"/avatar"), Handler.post_avatar),
    ("GET", re.compile(BOOK + r"/avatar-image"), Handler.get_avatar_image),
    ("GET", re.compile(BOOK + r"/activity"), Handler.get_activity),
    ("GET", re.compile(BOOK + r"/pending-changes"), Handler.get_pending_changes),
    ("GET", re.compile(BOOK + r"/wishes"), Handler.get_wishes),
    ("POST", re.compile(BOOK + r"/pending-changes/withdraw"), Handler.post_pending_withdraw),
    ("POST", re.compile(BOOK + r"/edits-notices/(undo|dismiss)"), Handler.post_edits_notice),
    ("POST", re.compile(BOOK + r"/chapters/(\d+)/retake"), Handler.post_chapter_retake),
    ("POST", re.compile(BOOK + r"/characters/merge"), Handler.post_merge_character),
    ("POST", re.compile(BOOK + r"/characters/rename"), Handler.post_rename_character),
    ("GET", re.compile(BOOK + r"/chapters/(\d+)/script"), Handler.get_script),
    ("POST", re.compile(BOOK + r"/start"), Handler.post_start),
    ("POST", re.compile(BOOK + r"/stop"), Handler.post_stop),
    ("POST", re.compile(BOOK + r"/dequeue"), Handler.post_dequeue),
    ("POST", re.compile(BOOK + r"/pause"), Handler.post_pause),
    ("GET", re.compile(BOOK + r"/precast"), Handler.get_precast),
    ("PUT", re.compile(BOOK + r"/precast"), Handler.put_precast),
    ("GET", re.compile(BOOK + r"/narrator-mode"), Handler.get_narrator_mode),
    ("PUT", re.compile(BOOK + r"/narrator-mode"), Handler.put_narrator_mode),
    ("POST", re.compile(BOOK + r"/reveal"), Handler.post_reveal),
    ("POST", re.compile(BOOK + r"/restore-backup"), Handler.post_restore_backup),
    # Đổi tên / tác giả chỉ nhận chữ: Studio từ xa (remote_studio.ALLOWED) có cả hai.
    ("PUT", re.compile(BOOK + r"/title"), Handler.put_title),
    ("PUT", re.compile(BOOK + r"/author"), Handler.put_author),
    ("PUT", re.compile(BOOK + r"/metadata"), Handler.put_metadata),
    ("PUT", re.compile(BOOK + r"/chapters/(\d+)/title"), Handler.put_chapter_title),
    ("GET", re.compile(BOOK + r"/suggestions"), Handler.get_suggestions),
    ("PUT", re.compile(BOOK + r"/skip"), Handler.put_skip_line),
    ("GET", re.compile(BOOK + r"/readings"), Handler.get_readings),
    ("PUT", re.compile(BOOK + r"/readings"), Handler.put_readings),
    ("GET", re.compile(BOOK + r"/edits"), Handler.get_edits),
    ("DELETE", re.compile(BOOK + r"/edits"), Handler.delete_edits),
    ("POST", re.compile(BOOK + r"/edits/fold"), Handler.post_edits_fold),
    ("GET", re.compile(BOOK + r"/edits-inbox"), Handler.get_edits_inbox),
    ("POST", re.compile(BOOK + r"/edits-inbox/apply"), Handler.post_edits_inbox_apply),
    ("POST", re.compile(BOOK + r"/edits-inbox/skip"), Handler.post_edits_inbox_skip),
    ("POST", re.compile(BOOK + r"/edits-inbox/restore"), Handler.post_edits_inbox_restore),
    ("POST", re.compile(BOOK + r"/save"), Handler.post_save),
    ("POST", re.compile(BOOK + r"/workshop"), Handler.post_workshop),
    ("DELETE", re.compile(BOOK), Handler.delete_book),
    # "Hoàn tác" xoá sách (trash_pending.py): đi cùng quyền với hai đường xoá - chỉ trên máy này, remote_studio.ALLOWED không có.
    ("POST", re.compile(r"/api/trash/([0-9a-f]{32})/undo"), Handler.post_trash_undo),
    ("POST", re.compile(BOOK + r"/mp3-job"), Handler.post_mp3_job),
    ("GET", re.compile(BOOK + r"/mp3-job"), Handler.get_mp3_job),
    ("POST", re.compile(BOOK + r"/mp3-job/cancel"), Handler.post_mp3_job_cancel),
    ("GET", re.compile(BOOK + r"/review"), Handler.get_review),
    ("GET", re.compile(BOOK + r"/work"), Handler.get_work),
    ("GET", re.compile(BOOK + r"/work/examples"), Handler.get_work_examples),
    ("GET", re.compile(BOOK + r"/casting"), Handler.get_casting),
    ("GET", re.compile(BOOK + r"/continuation"), Handler.get_continuation),
    ("GET", re.compile(BOOK + r"/redo"), Handler.get_redo),
    ("GET", re.compile(BOOK + r"/music"), Handler.get_music),
    ("PUT", re.compile(BOOK + r"/music"), Handler.put_music),
    ("POST", re.compile(BOOK + r"/music/rebuild"), Handler.post_music_rebuild),
    ("POST", re.compile(BOOK + r"/music/moods"), Handler.post_music_moods),
    ("POST", re.compile(BOOK + r"/music/download/cancel"), Handler.post_music_download_cancel),
    ("GET", re.compile(r"/api/music/moods-model"), Handler.get_music_moods_model),
    ("POST", re.compile(r"/api/music/moods-model"), Handler.post_music_moods_model),
    ("GET", re.compile(BOOK + r"/music/scenes/([^/]+)/alternatives"), Handler.get_music_alternatives),
    ("GET", re.compile(BOOK + r"/music/chapters/(\d+)"), Handler.get_music_cues),
    ("GET", re.compile(BOOK + r"/music/playlist"), Handler.get_music_playlist),
    ("GET", re.compile(r"/api/music/playlists"), Handler.get_music_playlists),
    ("GET", re.compile(BOOK + r"/music/files/(" + music_plan.TRACK_NAME + ")"), Handler.get_music_packaged),
    ("GET", re.compile(r"/api/music/track"), Handler.get_music_track),
    ("POST", re.compile(r"/api/music/warm"), Handler.post_music_warm),
    ("POST", re.compile(r"/api/readaloud/warm"), Handler.post_readaloud_warm),
    # "Nhạc của tôi": chỉ trên máy này (Studio từ xa không có các đường này - nhạc của người dùng không ra khỏi máy trừ qua sách).
    ("GET", re.compile(r"/api/music/library"), Handler.get_music_library),
    ("GET", re.compile(r"/api/music/library/meta"), Handler.get_music_library_meta),
    ("GET", re.compile(r"/api/music/library/track"), Handler.get_music_library_track),
    ("GET", re.compile(r"/api/music/library/downloads"), Handler.get_music_library_downloads),
    ("POST", re.compile(r"/api/music/library/save"), Handler.post_music_library_save),
    ("POST", re.compile(r"/api/music/library/unsave"), Handler.post_music_library_unsave),
    ("POST", re.compile(r"/api/music/library/cancel"), Handler.post_music_library_cancel),
    ("GET", re.compile(BOOK + r"/music/library"), Handler.get_music_book_tracks),
    ("GET", re.compile(r"/api/music/local"), Handler.get_my_music),
    ("POST", re.compile(r"/api/music/local/import"), Handler.post_my_music_import),
    ("POST", re.compile(r"/api/music/local/module"), Handler.post_my_music_module),
    ("POST", re.compile(r"/api/music/local/module/cancel"), Handler.post_my_music_module_cancel),
    ("POST", re.compile(r"/api/music/local/reanalyse"), Handler.post_my_music_reanalyse),
    ("POST", re.compile(r"/api/music/local/precise"), Handler.post_my_music_precise),
    ("POST", re.compile(r"/api/music/local/precise/remove"), Handler.post_my_music_precise_remove),
    ("POST", re.compile(r"/api/music/local/precise/cancel"), Handler.post_my_music_precise_cancel),
    ("POST", re.compile(r"/api/music/local/analyze"), Handler.post_my_music_analyze),
    ("POST", re.compile(r"/api/music/local/([0-9a-f]{40})/auto"), Handler.post_my_music_auto),
    ("DELETE", re.compile(r"/api/music/local/([0-9a-f]{40})"), Handler.delete_my_music),
    ("GET", re.compile(r"/api/music/local/([0-9a-f]{40})/file"), Handler.get_my_music_file),
    ("GET", re.compile(BOOK + r"/parts"), Handler.get_parts),
    ("GET", re.compile(BOOK + r"/pronunciations"), Handler.get_name_readings),
    ("GET", re.compile(BOOK + r"/pronunciations/reach"), Handler.get_reading_reach),
    ("GET", re.compile(BOOK + r"/casting/stamp"), Handler.get_casting_stamp),
    ("GET", re.compile(BOOK + r"/casting/(\d+)"), Handler.get_casting_chapter),
    ("POST", re.compile(BOOK + r"/review"), Handler.post_review),
    ("POST", re.compile(BOOK + r"/pronunciation"), Handler.post_pronunciation),
    ("POST", re.compile(BOOK + r"/pronunciation/preview"), Handler.post_pronunciation_preview),
    ("POST", re.compile(BOOK + r"/pronunciation/check"), Handler.post_pronunciation_check),
    ("POST", re.compile(BOOK + r"/voice/preview"), Handler.post_voice_preview),
    ("GET", re.compile(BOOK + r"/shared-readings"), Handler.get_book_shared_readings),
    ("POST", re.compile(BOOK + r"/shared-readings"), Handler.post_book_shared_readings),
    ("GET", re.compile(r"/api/readings"), Handler.get_shared_readings),
    ("GET", re.compile(r"/api/analysis-models"), Handler.get_analysis_models),
    ("POST", re.compile(r"/api/readings"), Handler.post_shared_readings),
    ("POST", re.compile(BOOK + r"/bookfile"), Handler.post_bookfile),
    ("POST", re.compile(BOOK + r"/bookfile-job"), Handler.post_bookfile_job),
    ("GET", re.compile(BOOK + r"/bookfile-job"), Handler.get_bookfile_job),
    ("POST", re.compile(BOOK + r"/bookfile-job/cancel"), Handler.post_bookfile_job_cancel),
    ("POST", re.compile(BOOK + r"/m4b-job"), Handler.post_m4b_job),
    ("GET", re.compile(BOOK + r"/m4b-job"), Handler.get_m4b_job),
    ("POST", re.compile(BOOK + r"/m4b-job/cancel"), Handler.post_m4b_job_cancel),
    ("GET", re.compile(BOOK + r"/export-music"), Handler.get_export_music),
    ("GET", re.compile(BOOK + r"/export-size"), Handler.get_export_size),
    ("GET", re.compile(BOOK + r"/export-history"), Handler.get_export_history),
    ("GET", re.compile(BOOK + r"/music-export"), Handler.get_music_export),
    ("POST", re.compile(BOOK + r"/music-export/cancel"), Handler.post_music_export_cancel),
    ("GET", re.compile(LISTEN + r"/audiobook/plan"), Handler.get_audiobook_plan),
    ("GET", re.compile(LISTEN + r"/audiobook"), Handler.get_audiobook_job),
    ("POST", re.compile(LISTEN + r"/audiobook"), Handler.post_audiobook_job),
    ("POST", re.compile(LISTEN + r"/audiobook/cancel"), Handler.post_audiobook_cancel),
    ("GET", re.compile(r"/api/export-jobs"), Handler.get_export_jobs),
    ("GET", re.compile(r"/api/ffmpeg"), Handler.get_ffmpeg),
    ("POST", re.compile(r"/api/ffmpeg"), Handler.post_ffmpeg),
    ("POST", re.compile(r"/api/ffmpeg/cancel"), Handler.post_ffmpeg_cancel),
    ("GET", re.compile(BOOK + r"/word-timings"), Handler.get_word_timings),
    ("POST", re.compile(BOOK + r"/word-timings"), Handler.post_word_timings),
    ("POST", re.compile(BOOK + r"/projectfile"), Handler.post_projectfile),
    ("POST", re.compile(BOOK + r"/projectfile-job"), Handler.post_projectfile_job),
    ("GET", re.compile(BOOK + r"/projectfile-job"), Handler.get_projectfile_job),
    ("POST", re.compile(BOOK + r"/projectfile-job/cancel"), Handler.post_projectfile_job_cancel),
    ("POST", re.compile(BOOK + r"/speaker"), Handler.post_speaker),
    ("POST", re.compile(BOOK + r"/narrator-section"), Handler.post_narrator_section),
    ("POST", re.compile(BOOK + r"/voice"), Handler.post_voice),
    ("POST", re.compile(BOOK + r"/line"), Handler.post_line),
    ("GET", re.compile(BOOK + r"/voices"), Handler.get_voice_choices),
    ("GET", re.compile(BOOK + r"/cover/search"), Handler.get_cover_search),
    ("PUT", re.compile(BOOK + r"/cover"), Handler.put_cover),
    ("GET", re.compile(BOOK + r"/volumes"), Handler.get_volumes),
    ("PUT", re.compile(BOOK + r"/volumes"), Handler.put_volumes),
    ("PUT", re.compile(BOOK + r"/volumes/(\d+)/cover"), Handler.put_volume_cover),
    ("DELETE", re.compile(BOOK + r"/cover"), Handler.delete_cover),
    ("POST", re.compile(r"/api/reveal-export"), Handler.post_reveal_export),
    ("POST", re.compile(r"/api/open-url"), Handler.post_open_url),
    ("GET", re.compile(r"/api/sync"), Handler.get_sync),
    ("POST", re.compile(r"/api/sync"), Handler.post_sync),
    ("POST", re.compile(r"/api/sync/pairing"), Handler.post_sync_pairing),
    ("POST", re.compile(r"/api/sync/studio"), Handler.post_sync_studio),
    ("GET", re.compile(r"/api/remote"), Handler.get_remote),
    ("POST", re.compile(r"/api/player/report"), Handler.post_player_report),
    ("POST", re.compile(r"/api/remote/([0-9a-f]{12})"), Handler.post_remote),
    ("GET", re.compile(r"/api/remote/([0-9a-f]{12})/diagnostics"), Handler.get_remote_diagnostics),
    ("POST", re.compile(r"/api/remote/([0-9a-f]{12})/diagnostics/save"), Handler.post_remote_diagnostics_save),
    ("POST", re.compile(r"/api/diagnostics/save"), Handler.post_diagnostics_save),
    ("POST", re.compile(r"/api/cast/scan"), Handler.post_cast_scan),
    ("DELETE", re.compile(r"/api/sync/pairing"), Handler.delete_sync_pairing),
    ("DELETE", re.compile(r"/api/sync/devices/([0-9a-f]+)"), Handler.delete_sync_device),
    ("POST", re.compile(r"/api/sync/devices/([0-9a-f]+)/studio"), Handler.post_sync_device_studio),
    ("POST", re.compile(r"/api/sync/devices/([0-9a-f]+)/name"), Handler.post_sync_device_name),
    ("GET", re.compile(r"/api/computers"), Handler.get_computers),
    ("POST", re.compile(r"/api/computers"), Handler.post_computers),
    ("POST", re.compile(r"/api/computers/refresh"), Handler.post_computers_refresh),
    ("GET", re.compile(r"/api/computers/discover"), Handler.get_computers_discover),
    ("GET", re.compile(r"/api/computers/bluetooth"), Handler.get_computers_bluetooth),
    ("POST", re.compile(r"/api/computers/([0-9a-f]{12})/bluetooth"), Handler.post_computer_bluetooth),
    ("POST", re.compile(r"/api/computers/([0-9a-f]{12})/stop-waiting"), Handler.post_computer_stop_waiting),
    ("GET", re.compile(r"/api/computers/([0-9a-f]{12})/unsent"), Handler.get_computer_unsent),
    ("GET", re.compile(r"/api/computers/([0-9a-f]{12})/reachable"), Handler.get_computer_reachable),
    ("DELETE", re.compile(r"/api/computers/([0-9a-f]{12})"), Handler.delete_computer),
    *((verb, peer_studio.PATH, Handler.peer_studio) for verb in ("GET", "POST", "PUT", "DELETE")),
    ("GET", re.compile(r"/api/listen/library"), Handler.get_listen_library),
    ("POST", re.compile(r"/api/listen/open-book-file"), Handler.post_open_book_file),
    # Thêm sách từ EPUB / DOCX / PDF / TXT: xem trước danh sách chương, rồi nhập thành sách chỉ-chữ (chỉ trên máy này).
    ("POST", re.compile(r"/api/listen/import/preview"), Handler.post_import_preview),
    ("POST", re.compile(r"/api/listen/import"), Handler.post_import_book),
    ("GET", re.compile(r"/api/listen/import/jobs"), Handler.get_import_jobs),
    ("POST", re.compile(r"/api/listen/import/jobs/([0-9a-f]{12})/retry"), Handler.post_import_job_retry),
    ("DELETE", re.compile(r"/api/listen/import/jobs/([0-9a-f]{12})"), Handler.delete_import_job),
    ("GET", re.compile(LISTEN + r"/chapters/(\d+)/text"), Handler.get_chapter_text),
    ("GET", re.compile(LISTEN + r"/search-texts"), Handler.get_search_texts),

    ("GET", re.compile(LISTEN), Handler.get_listen_book),
    ("GET", re.compile(LISTEN + r"/download"), Handler.get_remote_download),
    ("POST", re.compile(LISTEN + r"/download"), Handler.post_remote_download),
    ("DELETE", re.compile(LISTEN + r"/download"), Handler.delete_remote_download),
    ("POST", re.compile(LISTEN + r"/edits/send"), Handler.post_send_edits),
    # Chỉ trên máy này (remote_studio không có): bỏ một cuốn nhập từ file .abook khỏi thư viện.
    ("DELETE", re.compile(LISTEN), Handler.delete_listen_book),
    ("POST", re.compile(LISTEN + r"/progress"), Handler.post_progress),
    ("POST", re.compile(LISTEN + r"/progress/session"), Handler.post_progress_session),
    ("POST", re.compile(LISTEN + r"/chapters/(\d+)/done"), Handler.post_chapter_done),
    ("POST", re.compile(LISTEN + r"/finished"), Handler.post_finished),
    ("POST", re.compile(LISTEN + r"/favorite"), Handler.post_favorite),
    ("POST", re.compile(LISTEN + r"/rate"), Handler.post_rate),
    ("POST", re.compile(LISTEN + r"/voice"), Handler.post_listen_voice),
    ("GET", re.compile(LISTEN + r"/records"), Handler.get_records),
    ("POST", re.compile(LISTEN + r"/records"), Handler.post_record),
    ("POST", re.compile(LISTEN + r"/records/(r-[0-9a-f]{16})/activate"), Handler.post_record_activate),
    ("PUT", re.compile(LISTEN + r"/records/(r-[0-9a-f]{16})"), Handler.put_record),
    ("POST", re.compile(LISTEN + r"/records/(r-[0-9a-f]{16})/move"), Handler.post_record_move),
    ("DELETE", re.compile(LISTEN + r"/records/(r-[0-9a-f]{16})"), Handler.delete_record),
    ("POST", re.compile(LISTEN + r"/night"), Handler.post_night),
    ("POST", re.compile(LISTEN + r"/reading"), Handler.post_reading),
    ("GET", re.compile(LISTEN + r"/sessions"), Handler.get_sessions),
    ("POST", re.compile(LISTEN + r"/sessions"), Handler.post_session),
    ("GET", re.compile(r"/api/listen/night"), Handler.get_night),
    ("POST", re.compile(r"/api/listen/night/dismiss"), Handler.post_night_dismiss),
    ("GET", re.compile(r"/media/voices/([^/]+)"), Handler.media_voice),
    ("GET", re.compile(r"/media/voice-avatars/(voice-[0-9a-f]{8}\.webp)"), Handler.media_voice_avatar),
    ("GET", re.compile(r"/media/books/([A-Za-z0-9_-]+)/avatars/([0-9a-f]{64})\.webp"), Handler.media_avatar),
    ("GET", re.compile(r"/media/readaloud/([0-9a-f]{64}\.(?:mp3|wav))"), Handler.media_readaloud),
    ("GET", re.compile(r"/media/books/([A-Za-z0-9_-]+)/chapters/(\d+)"), Handler.media_chapter),
    ("GET", re.compile(r"/media/books/([A-Za-z0-9_-]+)/samples/(\d+)"), Handler.media_sample),
    ("GET", re.compile(r"/media/books/([A-Za-z0-9_-]+)/cover"), Handler.media_cover),
    ("GET", re.compile(r"/media/books/([A-Za-z0-9_-]+)/volumes/(\d+)/cover"), Handler.media_volume_cover),
    ("GET", re.compile(r"/media/books/([A-Za-z0-9_-]+)/reading-previews/([0-9a-f]{32})\.wav"), Handler.media_reading_preview),
]


class Server:
    """Server chạy trên một luồng nền; `url` là địa chỉ để cửa sổ (hoặc trình duyệt khi phát triển) mở."""

    def __init__(self, app: App, *, port: int = 0) -> None:
        handler = type("BoundHandler", (Handler,), {"app": app})
        self.httpd = ExclusiveHTTPServer(("127.0.0.1", port), handler)
        handler.port = self.httpd.server_address[1]
        self.app = app
        self.port = int(self.httpd.server_address[1])
        app.local_port = self.port
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        suffix = f"?t={self.app.token}" if self.app.token else ""
        return f"http://127.0.0.1:{self.port}/{suffix}"

    def start(self) -> "Server":
        self._thread = threading.Thread(target=self.httpd.serve_forever, name="webui", daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def new_token() -> str:
    return secrets.token_urlsafe(24)



def socket_name() -> str:
    """Tên máy hiện trên điện thoại khi tìm thấy nó."""
    import socket

    return socket.gethostname() or "Máy tính"
