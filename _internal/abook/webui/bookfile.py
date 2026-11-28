"""Một cuốn sách nói đã làm xong trong MỘT file: đầu ra của máy sản xuất, mở bằng app trên Windows và Android.

Chủ sách, 27-09: *"loại file mà sẽ dành riêng cho app của tôi, chứa mọi thứ về sách sau khi đã xử lý, từ bìa, text với
các tag, âm thanh các thứ... giống như photoshop có file psb"*.

Hình dạng - một gói ZIP:

    mimetype                 MIMETYPE, mục ĐẦU TIÊN, không nén: nhận ra loại file mà không phải mở gói (như EPUB)
    book.json                gói sách của app: đúng `book.json` điện thoại tải qua Wi-Fi (`sync.manifest`), cộng mục
                             `package` (phiên bản định dạng, ai làm ra, cỡ + mã băm từng file)
    manifest.json            cùng cuốn sách theo chuẩn mở Readium Audiobook: app sách nói khác (Thorium...) đọc được
                             phần audio, nếu sau này cần đưa sách ra ngoài
    cover.jpg                bìa thật, nếu có
    cast.json                dàn nhân vật
    chapters/<tên>.mp3       audio chương, KHÔNG nén: phát và tua thẳng trong gói, không phải giải nén
    scripts/<chương>.json    từng câu: chữ, loại (kể/thoại/nội tâm/tiêu đề), người nói, cảm xúc, cường độ, nhịp, âm
                             lượng, mốc thời gian trong MP3 - cho đọc theo và chế độ đọc
    samples/<câu>.wav        câu mẫu giọng của từng nhân vật
    texts/<chương>.txt       phiên bản 5 (03-10): chữ của chương - sách CHỈ CÓ CHỮ (nhập từ EPUB / DOCX / PDF / TXT, chưa có audio) hay chương
                             chưa có audio; `chapters[i].state` = "text", `chapters[i].text` = tên mục (docs/LISTEN_ANYTHING.md mục 1)
    music/<sha1>.<đuôi>      nhạc nền người sản xuất đã gắn (02-10; mốc từng chương ở mục `music` của book.json,
                             music_plan.package) - chỉ khi cuốn có rãnh nhạc; KHÔNG nén như audio chương
    edits.json               phiên bản 4 (03-10): LỚP SỬA của người nghe - tên sách, bìa, tên nhân vật, tên chương, nhạc nền
    edits/cover.jpg          (book_edits.py, docs/EDITING.md); chỉ có khi người nghe đã sửa gì. Lớp sách ở trên không bao giờ
                             bị sửa tại chỗ - bìa mới nằm ở edits/cover.jpg chứ không đè cover.jpg (mã băm của nó giữ nguyên)

Phiên bản 4 chỉ ghi khi file mang lớp sửa (`repack`); `.abook` không bao giờ chứa `project/`, `sources/`, `views/` (của
`.abookproj`). Phiên bản 3 (02-10, `pack_series`): CẢ BỘ nhiều phần trong một file. Audio nằm ở `chapters/<phần>/<tên>.mp3` (hai phần
có thể trùng tên file), mã chương = phần x 100000 + mã chương trong phần (nên `scripts/<mã>.json` và mốc nhạc dùng mã
chung của cả bộ), một `cast.json` gộp theo tên nhân vật, câu mẫu đánh số lại 1..K, một bìa (của phần đầu), mục `parts`
trong book.json. Chi tiết: docs/ABOOK_FILE_FORMAT.md.

Đường dẫn giữ y như gói điện thoại đang tải, nên nhập một file chỉ là giải nén vào chỗ sách tải về.

KHÔNG chứa dữ liệu nghe (chỗ đang nghe, lịch sử) và KHÔNG mang mã sách nào (chủ sách 27-09: sách và dữ
liệu nghe độc lập, không biết đến mã; app giữ liên kết giữa chúng) - kể cả mục `series` của gói điện thoại, vì nó mang mã
của máy làm ra file. Muốn biết hai file có phải cùng một lần sản xuất, app so mã băm audio từng chương
(`fingerprints.py`) - chính mã băm dùng để kiểm file hỏng, không phải thêm gì.

Mở một file là mở dữ liệu của người khác: mọi tên mục phải thuộc đúng danh sách trên (không đường dẫn tuyệt đối, không
`..`), số mục và cỡ có trần, mọi file phải có cỡ và mã băm khớp `book.json`, định dạng mới hơn app thì từ chối kèm lời
nhắc cập nhật. Trong gói không có gì được "chạy".

    python -m abook.webui.bookfile pack <thư mục sách> [-o file]
    python -m abook.webui.bookfile repack <thư mục sách đã nhập> -o file
    python -m abook.webui.bookfile inspect <file>
    python -m abook.webui.bookfile verify <file>
"""
from __future__ import annotations

from collections.abc import Collection, Container
import argparse
import contextlib
import hashlib
import json
import math
import os
import re
import secrets
import shutil
import sys
import time
import warnings
import zipfile
import zlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable, Self, Sequence

from .. import avatars, continuation
from . import audio_coverage, book_edits, covers, music_plan, store, sync, word_timing
from .fingerprints import content_key, identity_prints
from .library import book_id

# Đuôi file - chủ sách chốt `.abook` 27-09. `.audiobook` là của chuẩn Readium (Thorium mở được), `.ab` là file sao lưu
# `adb backup` của Android, `.vbook` trùng app đọc truyện vBook, `.aubook` trùng app AuBook - không cái nào độc quyền
# được; `.abook` chưa thấy ai dùng. Sau bản phát hành đầu tiên thì không đổi được nữa: file đã nằm trên máy người khác.
EXTENSION = ".abook"
MIMETYPE = "application/vnd.ngdtuanh.abook+zip"
FORMAT = "abook"

MISSING_COVER = "Chưa có bìa. Chọn ảnh trong Studio trước khi chia sẻ file .abook."


class MissingCoverWarning(UserWarning):
    """A book can be exported without artwork, but must say so."""


def cover_warnings(book: dict[str, Any], files: Container[str], edits: dict[str, Any] | None = None) -> list[str]:
    """Report the effective cover, including a listener's replacement or removal."""
    if edits is not None and "cover" in edits:
        present = bool(edits["cover"]) and book_edits.EDITS_COVER in files
    else:
        present = bool(book.get("cover")) and covers.COVER_FILE in files
    return [] if present else [MISSING_COVER]


# Luật gói người nghe - một nguồn cho máy tính và điện thoại (assets/listener_package.json, BookDocumentWriter.seal đọc cùng file).
# Dấu nội bộ (QA, mã câu, mã lỗi máy, nhãn vai cục bộ thô) KHÔNG BAO GIỜ vào chữ người nghe thấy - luật chủ sách 15-11: "Cần nghe lại"
# từng thành tên phụ của sáu chương Hello trong file đã phát hành. `seal` chặn mọi gói (đóng mới, đóng lại, file dự án) có dấu ấy.
# Các trường chữ người nghe thấy (danh sách trắng): tên sách, tác giả, người kể, tên quyển/phần/chương, tên phụ; ở cast.json là tên
# hiện, chương đầu, giới, tuổi, tên giọng và tên chương của người kể. Tên người hiện ra (cast.json, người nói trên dòng đọc theo của
# scripts/) không mang dấu NPC: "NPC X" là vai trong sổ, người nghe thấy "X" (humanize.person_name) - chỉ xét tên người, "NPC" có thể
# đứng trong tên sách, tên chương thật. Trường của `book.json` trong gói theo danh sách trắng: trạng thái QA (qualityPassed,
# qualityWarning, failedLines, levelQa) và mọi trường nội bộ chỉ thuộc sổ dự án. Bước xuất bỏ chúng (`listener_book`),
# `seal` từ chối gói còn trường ngoài danh sách. Cây con không mang QA (bìa, nhạc, ảnh, sharedWords, package) không xét sâu.
_RULES = json.loads((Path(__file__).with_name("assets") / "listener_package.json").read_text(encoding="utf-8"))
INTERNAL_MARKER = re.compile(_RULES["internalMarker"])
STATUS_LABEL = re.compile(_RULES["statusLabel"])
NPC_SHOWN = re.compile(_RULES["npcShown"], re.IGNORECASE)
LISTENER_BOOK_FIELDS = tuple(_RULES["listenerBookFields"])
LISTENER_CHAPTER_FIELDS = tuple(_RULES["listenerChapterFields"])
LISTENER_PERSON_FIELDS = tuple(_RULES["listenerPersonFields"])
LISTENER_NAME_FIELDS = tuple(_RULES["listenerNameFields"])
SCRIPT_SPEAKER = re.compile(rb'"speaker":\s*"((?:[^"\\]|\\.)*)"')
PACKAGE_BOOK_KEYS, PACKAGE_CHAPTER_KEYS, PACKAGE_VOLUME_KEYS, PACKAGE_PART_KEYS, PACKAGE_COVERAGE_KEYS, PACKAGE_EXPECTED_KEYS, \
    PACKAGE_MISSING_KEYS = (frozenset(_RULES["keys"][name]) for name in ("book", "chapter", "volume", "part", "coverage", "expected", "missing"))


def _package_fields(book: dict[str, Any], strip: bool) -> list[str]:
    found: list[str] = []

    def keep(where: str, item: Any, allowed: frozenset[str]) -> None:
        if not isinstance(item, dict):
            return
        extra = [key for key in item if key not in allowed]
        found.extend(f"{where}.{key}" for key in extra)
        if strip:
            for key in extra:
                del item[key]

    keep("book", book, PACKAGE_BOOK_KEYS)
    for chapter in book.get("chapters") or []:
        keep(f"chapters[{chapter.get('id') if isinstance(chapter, dict) else '?'}]", chapter, PACKAGE_CHAPTER_KEYS)
    for volume in book.get("volumes") or []:
        keep("volumes", volume, PACKAGE_VOLUME_KEYS)
        for chapter in (volume.get("chapters") or []) if isinstance(volume, dict) else []:
            if isinstance(chapter, dict):
                keep(f"chapters[{chapter.get('id')}]", chapter, PACKAGE_CHAPTER_KEYS)
    for part in book.get("parts") or []:
        keep("parts", part, PACKAGE_PART_KEYS)
    coverage = book.get("audioCoverage")
    keep("audioCoverage", coverage, PACKAGE_COVERAGE_KEYS)
    if isinstance(coverage, dict):
        for item in coverage.get("expected") or []:
            keep("audioCoverage.expected", item, PACKAGE_EXPECTED_KEYS)
        for item in coverage.get("missing") or []:
            keep("audioCoverage.missing", item, PACKAGE_MISSING_KEYS)
    return found


def package_field_problems(book: dict[str, Any]) -> list[str]:
    """Trường của `book.json` ngoài danh sách trắng của gói người nghe (QA, nội bộ), dạng "chỗ.trường" - rỗng là sạch."""
    return _package_fields(book, strip=False)


def listener_book(book: dict[str, Any]) -> dict[str, Any]:
    """Bỏ tại chỗ mọi trường ngoài danh sách trắng của gói người nghe (trạng thái QA, trường nội bộ); trả lại chính `book`."""
    _package_fields(book, strip=True)
    return book


def _listener_objects(value: Any) -> list[dict[str, Any]]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def listener_text_problems(book: dict[str, Any], cast: dict[str, Any] | None) -> list[str]:
    """Các chữ người nghe thấy có dấu nội bộ, dạng "chỗ: chữ" - rỗng là sạch."""
    found: list[str] = []

    def check(where: str, value: Any) -> None:
        if isinstance(value, str) and (INTERNAL_MARKER.search(value) or (where.endswith(".subtitle") and STATUS_LABEL.fullmatch(value))):
            found.append(f"{where}: {value}")

    for field in LISTENER_BOOK_FIELDS:
        check(f"book.{field}", book.get(field))
    for group in ("chapters", "volumes", "parts"):
        for item in _listener_objects(book.get(group)):
            if not isinstance(item, dict):
                continue
            for field in LISTENER_CHAPTER_FIELDS:
                identity = next((item[key] for key in ("id", "number", "part") if item.get(key) is not None), "")
                check(f"{group}[{identity}].{field}", item.get(field))
            for chapter in _listener_objects(item.get("chapters")):
                if isinstance(chapter, dict):
                    for field in LISTENER_CHAPTER_FIELDS:
                        check(f"chapters[{chapter.get('id')}].{field}", chapter.get(field))
    if isinstance(cast, dict):
        narrator = cast.get("narrator") if isinstance(cast.get("narrator"), dict) else {}
        check("cast.narrator.voice", narrator.get("voice"))
        for voice in _listener_objects(narrator.get("chapterVoices")):
            if isinstance(voice, dict):
                check("cast.narrator.chapterVoices.voice", voice.get("voice"))
                for chapter in _listener_objects(voice.get("chapters")):
                    check("cast.narrator.chapterVoices.chapters", chapter.get("title") if isinstance(chapter, dict) else None)
        for chapter in _listener_objects(narrator.get("exceptChapters")):
            check("cast.narrator.exceptChapters", chapter.get("title") if isinstance(chapter, dict) else None)
        for group in ("characters", "extras", "carried"):
            for person in _listener_objects(cast.get(group)):
                if isinstance(person, dict):
                    for field in LISTENER_PERSON_FIELDS:
                        check(f"cast.{group}.{field}", person.get(field))
                    for field in LISTENER_NAME_FIELDS:
                        value = person.get(field)
                        if isinstance(value, str) and NPC_SHOWN.search(value):
                            found.append(f"cast.{group}.{field}: {value}")
    return found


def script_speaker_problems(name: str, data: bytes) -> list[str]:
    """Người nói trên dòng đọc theo (`scripts/<chương>.json`, người nghe thấy cạnh câu) có dấu nội bộ hay dấu NPC - rỗng là sạch.
    Quét byte thô, không dựng JSON: cuốn nghìn chương vẫn rẻ."""
    found = []
    for raw in set(SCRIPT_SPEAKER.findall(data)):
        speaker = json.loads(b'"' + raw + b'"')
        if INTERNAL_MARKER.search(speaker) or NPC_SHOWN.search(speaker):
            found.append(f"{name}.speaker: {speaker}")
    return found


def listener_package_problems(book: dict[str, Any], names: Collection[str], read: Callable[[str], bytes]
                              ) -> tuple[list[str], list[str]]:
    """(chữ người nghe thấy có dấu nội bộ, trường book.json ngoài danh sách trắng) của một gói - đúng phép `seal` từ chối, dùng
    chung cho dây chuyền khi xét gói đang có còn dùng được không (pipeline._export_book_file). Rỗng cả hai là sạch."""
    cast_view = None
    if "cast.json" in names:
        try:
            cast_view = json.loads(read("cast.json"))
        except (OSError, ValueError):
            cast_view = None
    leaked = listener_text_problems(book, cast_view)
    for name in names:
        if name.startswith("scripts/") and name.endswith(".json") and not leaked:
            leaked += script_speaker_problems(name, read(name))
    return leaked, package_field_problems({key: value for key, value in book.items() if key != "package"})


def clean_listener_layer(book: dict[str, Any], files: dict[str, Path | bytes], known: dict[str, dict[str, Any]]) -> None:
    """Clean an imported listening layer for saving; story text, audio and the listener's edit layer stay byte-for-byte."""
    listener_book(book)

    def clean(value: str, person: bool = False) -> str:
        changed = INTERNAL_MARKER.sub("", value)
        if person and NPC_SHOWN.search(changed):
            changed = re.sub(r"^\s*npc\b[\s_:：-]*", "", changed, flags=re.IGNORECASE)
        return changed.strip(" ·|;:") if changed != value else value

    def fields(item: Any, names: tuple[str, ...], person: bool = False) -> None:
        if isinstance(item, dict):
            for name in names:
                if isinstance(item.get(name), str):
                    item[name] = "" if name == "subtitle" and STATUS_LABEL.fullmatch(item[name]) else clean(item[name], person and name in LISTENER_NAME_FIELDS)

    fields(book, LISTENER_BOOK_FIELDS)
    for group in ("chapters", "volumes", "parts"):
        for item in _listener_objects(book.get(group)):
            fields(item, LISTENER_CHAPTER_FIELDS)
            if isinstance(item, dict):
                for chapter in _listener_objects(item.get("chapters")):
                    fields(chapter, LISTENER_CHAPTER_FIELDS)
    if "cast.json" in files:
        original = files["cast.json"].read_bytes() if isinstance(files["cast.json"], Path) else files["cast.json"]
        try:
            parsed_cast = json.loads(original)
        except ValueError:
            parsed_cast = None
        cast = parsed_cast if isinstance(parsed_cast, dict) else {}
        before = json.dumps(cast, ensure_ascii=False)
        narrator = cast.get("narrator") if isinstance(cast.get("narrator"), dict) else {}
        fields(narrator, ("voice",))
        for voice in _listener_objects(narrator.get("chapterVoices")):
            fields(voice, ("voice",))
            for chapter in _listener_objects(voice.get("chapters")):
                fields(chapter, ("title",))
        for chapter in _listener_objects(narrator.get("exceptChapters")):
            fields(chapter, ("title",))
        for group in ("characters", "extras", "carried"):
            for person in _listener_objects(cast.get(group)):
                fields(person, LISTENER_PERSON_FIELDS, person=True)
        if isinstance(parsed_cast, dict) and json.dumps(cast, ensure_ascii=False) != before:
            files["cast.json"] = json_bytes(cast)
            known.pop("cast.json", None)
    for name in list(files):
        if name.startswith("scripts/") and name.endswith(".json"):
            original = files[name].read_bytes() if isinstance(files[name], Path) else files[name]
            def clean_speaker(match: re.Match[bytes]) -> bytes:
                speaker = json.loads(b'"' + match[1] + b'"')
                shown = clean(speaker, True)
                return match[0] if shown == speaker else b'"speaker": ' + json.dumps(shown, ensure_ascii=False).encode("utf-8")
            changed = SCRIPT_SPEAKER.sub(clean_speaker, original)
            # Preserve already-clean script bytes and their verified hash.
            if script_speaker_problems(name, original) and changed != original:
                files[name] = changed
                known.pop(name, None)


# Every book.json stores the volume tree. Chapter arrays are runtime projections only.
FORMAT_VERSION = 6
MANIFEST = "book.json"
READIUM_MANIFEST = "manifest.json"
TEXT_STATE = sync.TEXT_STATE  # `chapters[i].state` của chương chỉ có chữ (các giai đoạn khác: docs/LISTEN_ANYTHING.md mục 1)
MAX_ENTRIES = 20_000
MAX_JSON_BYTES = 32 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024**3
PART_SPAN = 100_000  # mã chương trong bộ = số phần x PART_SPAN + mã chương trong phần
_COMMON = r"cast\.json|cover\.jpg|scripts/\d+\.json|samples/\d+\.wav|" + music_plan.TRACK_FILE.pattern
_CONTENT = re.compile(_COMMON + r"|chapters/[0-9A-Za-z_.\-]+\.mp3")
# Phiên bản 3 thêm thư mục phần: chapters/<phần>/<tên>.mp3 (phiên bản 1-2 không có - gặp thì là mục lạ).
_CONTENT_V3 = re.compile(_COMMON + r"|chapters/(?:\d{1,4}/)?[0-9A-Za-z_.\-]+\.mp3")
# Phiên bản 4 thêm lớp sửa của người nghe (book_edits.py).
_CONTENT_V4 = re.compile(_COMMON + r"|chapters/(?:\d{1,4}/)?[0-9A-Za-z_.\-]+\.mp3|edits\.json|edits/cover\.jpg")
# Phần nghe của một file dự án `.abookproj` (projectfile.py) có đúng các tên mục của một file sách mới nhất (kể cả lớp sửa);
# chép hai lần cùng một audio thì không - mục nào trùng byte với mục khác của gói chỉ là bí danh (projectfile.py).
# Phiên bản 5 thêm chữ của chương: texts/<mã chương>.txt (mã chương cả bộ có thể tới 9 chữ số).
TEXT_ENTRY = re.compile(r"texts/\d{1,9}\.txt")
_CONTENT_V5 = re.compile(_CONTENT_V4.pattern + "|" + TEXT_ENTRY.pattern)
AVATAR_ENTRY = re.compile(r"avatars/[0-9a-f]{64}\.webp")
_CONTENT_V6 = re.compile(_CONTENT_V5.pattern + "|" + AVATAR_ENTRY.pattern + r"|covers/[1-9][0-9]{0,8}\.jpg")
LISTENING_ENTRY = _CONTENT_V6
# Chỗ trống dư ngoài cỡ giải nén (thư mục tạm, book.json): không cần sát từng byte, chỉ cần không để ổ đĩa đầy giữa chừng.
_ROOM_MARGIN = 64 * 1024 * 1024
_STORED = (".mp3", ".jpg", ".wav", ".m4a", ".ogg", ".opus", ".flac", ".webp")
_CHUNK = 1024 * 1024
_TICK = 8 * _CHUNK  # băm / ghi một file lớn: báo tiến độ (và cho dừng) mỗi ngần này byte, không chờ hết cả file


class BookFileError(Exception):
    """File không mở được như một cuốn sách của app. Câu chữ để người dùng đọc."""


class _NoListening:
    """Gói không mang chỗ đang nghe của ai: `listen_view` nhận trạng thái rỗng."""

    def get(self, _book: str) -> dict[str, Any]:
        return {}


def default_name(title: str) -> str:
    """Tên file từ tên sách, giữ tiếng Việt, bỏ ký tự Windows cấm."""
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", str(title)).strip(" .") or "Sách nói"
    return " ".join(name.split())[:150] + EXTENSION


def _packaged_book(project_root: Path) -> dict[str, Any]:
    """`book.json` của một dự án như điện thoại tải (`sync.manifest`), bỏ những gì là của máy này: mã (đường dẫn thư
    mục), mục `series` (nó mang mã của phần đầu) và `wordsVersion` (dấu bộ nhớ đệm mốc chữ của máy này).

    Mốc từng chữ (`words` trong từng câu, word_timing.py) được căn ở đây - lúc đóng gói, ngoài dây chuyền khoá, TRƯỚC khi hỏi manifest để
    `version` của gói đã tính cả chúng - và nhớ theo dự án, nên đóng gói lại không căn lại; `store.chapter_script` đọc chúng. Không căn được
    (máy chưa có Studio...) thì sách vẫn đóng gói, chỉ không có `words`."""
    word_timing.prepare(project_root)
    book = sync.manifest(project_root, book_id(project_root), _NoListening())
    for key in ("id", "series", "wordsVersion"):
        book.pop(key, None)
    listener_book(book)  # trạng thái QA và trường nội bộ chỉ thuộc dự án, không vào gói
    # Chương chờ thu lại theo sửa của người nghe vẫn mang bản thu cũ: file có audio của mọi chương là cuốn trọn vẹn, không phải
    # "chỉ có các chương đã làm" (soát UX a25 T7 - file ghi "3/3 chương có audio" mà vẫn "Chưa hoàn thành").
    if book["chaptersTotal"] and book["chaptersAvailable"] == book["chaptersTotal"]:
        book["complete"] = True
    return book


def _add_chapters(project_root: Path, book: dict[str, Any], files: dict[str, Path | bytes], *,
                  part: int | None = None, tick: Callable[[int, int], None] | None = None) -> None:
    """Audio + chữ đọc theo của từng chương vào `files`. `part` (cả bộ): chương `book["chapters"]` được sửa tại chỗ sang
    mã chung của bộ, đường dẫn nằm trong thư mục phần, và mang số phần. `tick(đã gom, tổng)` gọi trước mỗi chương (ném thì dừng)."""
    paths = store.chapter_audio_paths(project_root)
    people = avatars.cast(project_root)
    for done, chapter in enumerate(book["chapters"]):
        if tick is not None:
            tick(done, len(book["chapters"]))
        local = chapter["id"]
        audio = paths.get(local) if chapter.get("file") else None
        script = avatars.script(store.chapter_script(project_root, local), people)
        if part is not None:
            if not 0 < local < PART_SPAN:
                raise BookFileError(f"Mã chương {local} vượt cỡ một phần của bộ.")
            chapter["id"] = part * PART_SPAN + local
            chapter["part"] = part
            if chapter.get("file"):
                chapter["file"] = f"chapters/{part}/{chapter['file'].split('/', 1)[1]}"
            chapter["script"] = f"scripts/{chapter['id']}.json"
            if script is not None:
                script = {**script, "chapterId": chapter["id"]}
        if audio is not None:
            files[chapter["file"]] = audio
        if script is not None:
            files[chapter["script"]] = json_bytes(script)


def _add_texts(project_root: Path, book: dict[str, Any], files: dict[str, Path | bytes]) -> None:
    """Cuốn chưa có chương nào xong audio: chương nào còn đọc được chữ nguồn thì thành chương CHỈ-CHỮ (`sync.text_layer`) - sách vẫn
    đóng gói, mở, đọc được. Chương không còn file nguồn thì để nguyên (không chữ, không audio)."""
    files.update(sync.text_layer(project_root, book["chapters"]))
    for chapter in book["chapters"]:
        # Chương chỉ-chữ không mang khoá `script` (JSON null thì `optString` của Android đọc ra chữ "null") trừ khi chữ đọc theo đã vào gói.
        if chapter.get("text") and chapter.get("script") not in files:
            chapter.pop("script", None)


def listening_layer(project_root: Path, music_track: Callable[[str], Path | None] | None = None,
                    progress: Callable[[str, int, int], None] | None = None
                    ) -> tuple[dict[str, Any], dict[str, Path | bytes]]:
    """Phần NGHE của một cuốn: `book.json` (chưa có mục `package`) + các file đi cùng (`cast.json`, bìa, `chapters/`,
    `scripts/`, `samples/`, nhạc nền) - dùng chung cho file `.abook` (`pack`) và phần nghe nằm trong file dự án
    (projectfile.pack; audio chương và câu mẫu là file của dự án, nên trong gói chúng là bí danh chứ không chép hai lần).
    `music_track(link)` -> file của một bài nhạc nền (bộ đệm của máy, tải khi cần); có thì kèm rãnh nhạc.
    `progress("listen", chương đã gom, tổng)` báo tiến độ gom chương (projectfile.pack); nó ném thì việc dừng."""
    # Hỏi sổ theo từng chương suốt cả cuốn (căn chữ, chữ đọc theo, audio): giữ một kết nối mở cho mỗi lần mở sổ rẻ.
    with store.held_open(project_root):
        book = _packaged_book(project_root)
        from ..cast_operations import with_history

        recorded = avatars.recorded_cast(project_root)
        files: dict[str, Path | bytes] = {"cast.json": json_bytes(with_history(project_root, book_edits.shared_cast(recorded)))}
        files.update(avatars.image_files(project_root, recorded))
        # Báo cáo QA mức âm (output/reports/levelQa.json) là của dự án: không đi theo cuốn (PACKAGE_BOOK_KEYS).
        # Phán quyết tầng hai của chữ trùng Việt / Anh và gốc từng tên (readaloud/shared_rulings.py): đi theo cuốn để máy nghe
        # không có model (điện thoại) đọc chương chỉ-chữ đúng như Studio đã quyết.
        from ..readaloud import shared_rulings

        rulings = shared_rulings.finished(shared_rulings.read(Path(project_root) / shared_rulings.FILE))  # nửa bộ không đi theo cuốn
        if rulings is not None:
            book["sharedWords"] = shared_rulings.shared(rulings)
        cover = covers.cover_file(project_root)
        if cover is not None:
            files[covers.COVER_FILE] = cover
        from .. import book_volumes
        files.update(book_volumes.cover_files(project_root, book_volumes.volumes_of(book)))
        _add_chapters(project_root, book, files, tick=None if progress is None else lambda done, total: progress("listen", done, total))
        if not any(chapter.get("file") for chapter in book["chapters"]):
            _add_texts(project_root, book, files)
        samples = []
        for name in book["samples"]:
            path = store.sample_audio_path(project_root, int(name.split("/")[1].split(".")[0]))
            if path is not None:
                files[name] = path
                samples.append(name)
        book["samples"] = samples
        music = None
        if music_track is not None:
            music = music_plan.package(project_root, [c["id"] for c in book["chapters"] if c.get("file")], music_track)
        if music is not None:
            book["music"], tracks = music
            files.update(tracks)
    return book, files


def _require_voice_integrity(project_root: Path) -> None:
    from ..voice_integrity import require

    chapters = set(store.chapter_audio_paths(project_root))
    if chapters:
        try:
            require(project_root, chapter_ids=chapters)
        except ValueError as exc:
            raise BookFileError(str(exc)) from exc


def pack(project_root: Path, out: Path | None = None, *, producer: str = "ABook",
         music_track: Callable[[str], Path | None] | None = None,
         progress: Callable[[str, int, int], None] | None = None, partial: bool = False) -> Path:
    """Gói một cuốn thành một file; ghi file tạm cạnh đích rồi thay nguyên tử. Trả đường dẫn file.

    `music_track(link)` -> file của một bài nhạc nền (bộ đệm của máy, tải khi cần); có thì gói kèm rãnh nhạc.
    `progress(pha, đã, tổng)`: như `projectfile.Progress` - "prepare", "listen" (chương đã gom), "write" (byte đã ghi); ném thì dừng."""
    project_root = Path(project_root)
    if progress is not None:
        progress("prepare", 0, 0)
    _require_voice_integrity(project_root)
    book, files = listening_layer(project_root, music_track, progress)
    with contextlib.closing(store.connect(project_root)) as connection:
        recorded = connection.execute("SELECT COUNT(*) FROM segments WHERE status NOT IN ('pending','analyzed') OR COALESCE(wav_sha256,'')<>''").fetchone()[0]
    coverage_checked = False
    if recorded or any(c.get("file") for c in book["chapters"]) or store.summarize(project_root).get("phase") == "done":
        try:
            audio_coverage.project(project_root, book, files, partial=partial)
            coverage_checked = True
        except ValueError as exc:
            raise BookFileError(str(exc)) from exc
    out = Path(out) if out is not None else project_root / "output" / default_name(book["title"])
    # Coverage has just checked these chapter bytes against the durable manifest.
    # Reuse that content hash only for this export; write_entries hashes the bytes
    # again while writing and rejects changes before the atomic replacement.
    known = {
        chapter["file"]: {"size": files[chapter["file"]].stat().st_size, "sha256": chapter["sha256"]}
        for chapter in book["chapters"]
        if chapter.get("file") in files and isinstance(files[chapter["file"]], Path)
        and coverage_checked
    }
    sealed = seal(book, files, out, producer=producer, version=package_version(book), known=known, progress=progress)
    from .export_jobs import remember_export
    with BookFile(sealed) as opened:
        prints = opened.chapter_prints
        snapshot = {str(c["id"]): prints[c["file"]]["sha256"] for c in book["chapters"] if c.get("file") in prints}
    remember_export(project_root, "abook", str(sealed), snapshot)
    return sealed


def book_layer(folder: Path) -> tuple[dict[str, Any], dict[str, Path | bytes], dict[str, dict[str, Any]], dict[str, Any]]:
    """Lớp sách của một cuốn ĐÃ NHẬP (thư mục trong thư viện, giải nén từ file `.abook` hay phần nghe của `.abookproj`) cộng lớp
    sửa của người nghe: (`book.json` bỏ mục `package`, {tên mục: file hay byte}, {tên mục: cỡ + mã băm đã biết}, lớp sửa). Dùng
    chung cho `repack` (file `.abook`) và `projectfile.repack` (file `.abookproj`) - hai nơi chỉ khác phần còn lại của gói."""
    folder = Path(folder)
    try:
        book = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BookFileError("Không đọc được thư mục sách này.") from exc
    package = book.get("package") if isinstance(book, dict) else None
    if not isinstance(package, dict) or not isinstance(package.get("files"), dict):
        raise BookFileError("Đây không phải một cuốn đã nhập từ file sách.")
    files: dict[str, Path | bytes] = {}
    known: dict[str, dict[str, Any]] = {}
    for name, meta in package["files"].items():
        if name in (book_edits.EDITS_FILE, book_edits.EDITS_COVER):
            continue  # lớp sửa suy lại từ phần sửa hiện có, không từ danh sách cũ
        source = folder.joinpath(*name.split("/"))
        if not source.is_file():
            raise BookFileError(f"Thư mục sách thiếu file {name}.")
        files[name], known[name] = source, meta
    book.pop("package", None)
    edits = book_edits.load(folder)
    try:
        layer = book_edits.layer_files(folder, edits)
    except book_edits.EditsError as exc:
        raise BookFileError(str(exc)) from exc
    for name, item in layer.items():  # bài nhạc của người nghe đã ghim đi theo file như bài của người làm sách (đã có thì giữ)
        files.setdefault(name, item)
    clean_listener_layer(book, files, known)
    return book, files, known, edits


def repack(folder: Path, out: Path, *, producer: str = "ABook") -> Path:
    """Đóng lại một cuốn ĐÃ NHẬP thành một file, giữ lớp sửa người nghe. Chỉ bỏ trường QA và dấu kiểm tra của app khỏi phần nghe;
    chữ truyện, audio và mọi file sạch giữ nguyên byte và mã băm đã kiểm.
    Không có lớp sửa thì ra file như người làm sách đã đóng, ở phiên bản thấp nhất đủ chứa nó. Thư mục dự án (Studio) thì
    dùng `pack`, không phải hàm này. Cuốn nhập từ `.abookproj` cũng ra `.abook` (phần xưởng - `project/`, `sources/`,
    `views/` - không nằm trong `package.files` nên không đi theo)."""
    book, files, known, edits = book_layer(folder)
    return seal(book, files, Path(out), producer=producer, version=layer_version(book, files, edits), known=known, edits=edits)


def layer_version(book: dict[str, Any], files: dict[str, Path | bytes], edits: dict[str, Any]) -> int:
    """All listening layers use the current volume-tree format."""
    return FORMAT_VERSION


def package_version(book: dict[str, Any]) -> int:
    """The current on-disk format, independent of the number of volumes."""
    return FORMAT_VERSION


def pack_series(parts: Sequence[tuple[int, Path] | Path], out: Path, *, producer: str = "ABook",
                music_track: Callable[[str], Path | None] | None = None,
                progress: Callable[[str, int, int], None] | None = None, partial: bool = False) -> Path:
    """Cả bộ nhiều phần ("Làm tiếp cuốn này") trong MỘT file, phiên bản 3. `parts`: (số phần, thư mục dự án) theo thứ tự
    - hay chỉ thư mục, số phần là vị trí từ 1. Số phần là số của bộ nên phần bị bỏ qua không làm các phần sau đổi mã.
    Xuất một phần vẫn mang danh sách mọi chương nguồn, kể cả phần chưa có audio."""
    books: list[tuple[int, Path, dict[str, Any]]] = []
    musics: list[tuple[int, dict[str, Any]]] = []
    files: dict[str, Path | bytes] = {}
    if progress is not None:
        progress("prepare", 0, 0)
    for number, root in _numbered(parts):
        if progress is not None:
            progress("listen", len(books), len(parts))
        _require_voice_integrity(root)
        book = _packaged_book(root)
        local_files: dict[str, Path | bytes] = {}
        _add_chapters(root, book, local_files)
        try:
            coverage = audio_coverage.project(root, book, local_files, partial=partial)
        except ValueError as exc:
            raise BookFileError(str(exc)) from exc
        playable = [chapter["id"] for chapter in book["chapters"] if chapter.get("file")]
        packed = music_plan.package(root, playable, music_track) if music_track is not None else None
        _add_chapters(root, book, files, part=number, tick=None if progress is None else
                      lambda done, total: progress("listen", done, total))
        for item in coverage["expected"] + coverage["missing"]:
            item["id"] += number * PART_SPAN
            item["title"] = f"Phần {number}: {item['title']}"
        books.append((number, root, book))
        if packed is not None:
            musics.append((number, packed[0]))
            files.update(packed[1])
    if not books:
        raise BookFileError("Sách chưa có chương nào nghe được để xuất.")
    first_root, first = books[0][1], books[0][2]
    cover = covers.cover_file(first_root)
    if cover is not None:
        files[covers.COVER_FILE] = cover
    cast, samples = _merge_cast([(number, root) for number, root, _ in books], files,
                                chapters={number: book["chapters"] for number, _, book in books})
    for _, root, _ in books:
        files.update(avatars.image_files(root, cast))
    files["cast.json"] = json_bytes(book_edits.shared_cast(cast))
    merged: dict[str, Any] = {
        "format": first["format"],
        "title": continuation.base_title(first["title"]),
        "narrator": first["narrator"],
        "duration": round(sum(float(book["duration"]) for _, _, book in books), 1),
        "chaptersTotal": sum(int(book["chaptersTotal"]) for _, _, book in books),
        "chaptersAvailable": sum(int(book["chaptersAvailable"]) for _, _, book in books),
        "complete": all(book["complete"] for _, _, book in books),
        "version": hashlib.sha256("".join(str(book["version"]) for _, _, book in books).encode()).hexdigest()[:16],
        "sourceFingerprint": hashlib.sha256(json.dumps([book["sourceFingerprint"] for _, _, book in books]).encode()).hexdigest() if all(book.get("sourceFingerprint") for _, _, book in books) else "",
        "audioUpdatedAt": max((book.get("audioUpdatedAt", "") for _, _, book in books), default=""),
        "chapters": [{**chapter, "volumeId": number} for number, _, book in books for chapter in book["chapters"]],
        "cast": "cast.json",
        "samples": samples,
        "cover": first.get("cover") if cover is not None else None,
        # Each linked part becomes one volume of the series file; covers stay the book cover.
        "volumes": [{"id": number, "number": number, "title": continuation.continued_title(book["title"], number), "cover": None}
                    for number, _, book in books],
        "parts": [{"part": number, "title": continuation.continued_title(book["title"], number),
                   "chapters": [book["chapters"][0]["id"], book["chapters"][-1]["id"]],
                   "duration": round(float(book["duration"]), 1), "narrator": book["narrator"]}
                  for number, _, book in books],
        "audioCoverage": {
            "expected": [c for _, _, b in books for c in b["audioCoverage"]["expected"]],
            "missing": [c for _, _, b in books for c in b["audioCoverage"]["missing"]],
            "partial": bool(partial),
        },
    }
    music = _merge_music(musics)
    from .. import book_metadata
    merged.update(book_metadata.present(first))
    if music is not None:
        merged["music"] = music
    sealed = seal(merged, files, Path(out), producer=producer, version=3, progress=progress)
    from .export_jobs import remember_export
    with BookFile(sealed) as opened:
        prints = opened.chapter_prints
        for number, project, book in books:
            snapshot = {str(c["id"] - number * PART_SPAN): prints[c["file"]]["sha256"] for c in book["chapters"] if c.get("file") in prints}
            remember_export(project, "abook", str(sealed), snapshot)
    return sealed


def _numbered(parts: Sequence[tuple[int, Path] | Path]) -> list[tuple[int, Path]]:
    numbered = [(item if isinstance(item, tuple) else (index, item)) for index, item in enumerate(parts, start=1)]
    numbers = [number for number, _ in numbered]
    if any(not 0 < number < 10_000 for number in numbers) or len(set(numbers)) != len(numbers):
        raise ValueError("Số phần của bộ phải khác nhau và nằm trong 1..9999")
    return [(number, Path(root)) for number, root in numbered]


def _merge_cast(parts: list[tuple[int, Path]], files: dict[str, Path | bytes], *,
                chapters: dict[int, list[dict[str, Any]]]) -> tuple[dict[str, Any], list[str]]:
    """Dàn nhân vật của cả bộ: gộp theo tên chuẩn (`name`), cộng số câu, `parts` = phần nào người ấy lên tiếng. Câu mẫu
    đánh số lại 1..K theo thứ tự gặp (mã câu của hai dự án có thể trùng nhau) và `sampleId` trỏ theo số mới; file mẫu vào
    `files`. Người là nhân vật chính ở phần này, vai phụ ở phần kia: tính là nhân vật chính."""
    people: dict[str, dict[str, Any]] = {}
    section: dict[str, str] = {}
    carried: dict[str, dict[str, Any]] = {}
    narrator: dict[str, Any] | None = None
    narrator_voices: dict[str, dict[str, Any]] = {}
    all_chapters: dict[int, dict[str, Any]] = {}
    samples: list[str] = []
    for number, root in parts:
        cast = avatars.recorded_cast(root)
        part_narrator = cast["narrator"]
        if narrator is None:
            narrator = {**part_narrator, "lines": 0, "seconds": 0.0, "voiceLines": 0, "voiceSeconds": 0.0,
                        "chapterVoices": [], "exceptChapters": [], "redo": 0}
        # Use the already-packaged names and global ids, including chapters without audio.
        chapter_refs = {chapter["id"]: {"id": chapter["id"], "title": chapter["title"]}
                        for chapter in chapters[number]}
        all_chapters.update(chapter_refs)
        excluded = {number * PART_SPAN + item["id"] for item in part_narrator["exceptChapters"]}
        main = {"voice": part_narrator["voice"], "profile": part_narrator["profile"],
                "lines": part_narrator["voiceLines"], "seconds": part_narrator["voiceSeconds"],
                "chapters": [item for key, item in chapter_refs.items() if key not in excluded]}
        alternates = [{**entry, "chapters": [chapter_refs[number * PART_SPAN + item["id"]]
                                            for item in entry["chapters"]]}
                      for entry in part_narrator["chapterVoices"]]
        # A later part's main narrator may be an earlier part's alternate (or vice versa).
        for entry in [main, *alternates]:
            merged_voice = narrator_voices.setdefault(entry["voice"], {
                "voice": entry["voice"], "profile": entry["profile"], "chapters": [], "lines": 0, "seconds": 0.0})
            merged_voice["lines"] += entry["lines"]
            merged_voice["seconds"] = round(merged_voice["seconds"] + entry["seconds"], 1)
            seen = {item["id"] for item in merged_voice["chapters"]}
            merged_voice["chapters"].extend(item for item in entry["chapters"] if item["id"] not in seen)
        narrator["lines"] += part_narrator["lines"]
        narrator["seconds"] = round(narrator["seconds"] + part_narrator["seconds"], 1)
        narrator["redo"] += part_narrator["redo"]
        for kind in ("characters", "extras"):
            for person in cast[kind]:
                name = person["name"]
                entry = people.get(name)
                if entry is None:
                    entry = people[name] = {**person, "lines": 0, "seconds": 0.0, "recorded": 0, "parts": [],
                                            "sampleId": None}
                    section[name] = kind
                elif kind == "characters":
                    section[name] = kind
                entry["lines"] += person["lines"]
                entry["seconds"] = round(entry["seconds"] + person["seconds"], 1)
                entry["recorded"] += person["recorded"]
                entry["parts"].append(number)
                entry["voice"] = entry.get("voice") or person.get("voice")
                if entry["sampleId"] is None and person.get("sampleId"):
                    path = store.sample_audio_path(root, int(person["sampleId"]))
                    if path is not None:
                        samples.append(f"samples/{len(samples) + 1}.wav")
                        files[samples[-1]] = path
                        entry["sampleId"] = len(samples)
        for person in cast.get("carried") or []:
            carried.setdefault(person["name"], {**person, "parts": []})

    def ordered(kind: str) -> list[dict[str, Any]]:
        return sorted((entry for name, entry in people.items() if section[name] == kind),
                      key=lambda entry: (-entry["lines"], entry["displayName"]))

    if narrator is not None:
        main = narrator_voices[narrator["voice"]]
        narrator["voiceLines"], narrator["voiceSeconds"] = main["lines"], main["seconds"]
        narrator["chapterVoices"] = [entry for voice, entry in narrator_voices.items()
                                    if voice != narrator["voice"] and entry["lines"]]
        main_chapters = {item["id"] for item in main["chapters"]}
        narrator["exceptChapters"] = [item for key, item in all_chapters.items() if key not in main_chapters]

    return ({"narrator": narrator or {}, "characters": ordered("characters"), "extras": ordered("extras"),
             "carried": sorted((entry for name, entry in carried.items() if name not in people),
                               key=lambda entry: entry["displayName"])}, samples)


def _merge_music(parts: list[tuple[int, dict[str, Any]]]) -> dict[str, Any] | None:
    """Mục `music` của cả bộ: bài trùng giữa các phần chỉ một mục (tên file là sha1 của link), mốc theo mã chương chung."""
    if not parts:
        return None
    tracks: dict[str, Any] = {}
    chapters: dict[str, Any] = {}
    for number, music in parts:
        for name, info in music["tracks"].items():
            tracks.setdefault(name, info)
        for local, cues in music["chapters"].items():
            chapters[str(number * PART_SPAN + int(local))] = cues
    return {"levelDb": parts[0][1]["levelDb"], "tracks": tracks, "chapters": chapters}


def seal(book: dict[str, Any], files: dict[str, Path | bytes], out: Path, *, producer: str, version: int,
         known: dict[str, dict[str, Any]] | None = None, edits: dict[str, Any] | None = None,
         progress: Callable[[str, int, int], None] | None = None) -> Path:
    """Ghi `book.package` (cỡ + mã băm từng file) rồi gói ZIP: file tạm cạnh đích, thay nguyên tử. Sách phải có gì để nghe hay
    để đọc: audio chương, hay (phiên bản 5) chữ chương - sách chỉ-chữ không có audio nào vẫn là sách.
    `known`: cỡ + mã băm đã biết của một số file (sách đã nhập, đã kiểm lúc giải nén) - file đúng cỡ ấy khỏi băm lại.
    `edits`: lớp sửa của người nghe - `manifest.json` (Readium, cho app khác) mang tên sách / tên chương đã sửa.
    `progress("write", byte đã ghi, tổng byte)` trước mỗi mục và giữa file lớn (ném thì dừng, file tạm bị xoá); byte ra y hệt."""
    if not any(name.startswith(("chapters/", "texts/")) for name in files):
        coverage = book.get("audioCoverage")
        raise BookFileError("Sách chưa có chương nào nghe được hay đọc được để xuất."
                            + (" " + audio_coverage.summary(coverage) if coverage else ""))
    if any(AVATAR_ENTRY.fullmatch(name) for name in files):
        version = max(version, 6)  # ảnh nhân vật (avatars/<sha256>.webp) có từ phiên bản 6
    known = known or {}
    for message in cover_warnings(book, files, edits):
        warnings.warn(message, MissingCoverWarning, stacklevel=2)
    leaked, internal = listener_package_problems(
        book, files, lambda name: files[name].read_bytes() if isinstance(files[name], Path) else files[name])
    if leaked or internal:
        raise BookFileError(_RULES["refusal"])
    described_files = {}
    total_hash = sum(source.stat().st_size if isinstance(source, Path) else len(source) for source in files.values())
    hashed = 0
    for name, source in sorted(files.items()):
        if progress is not None:
            progress("hash", hashed, total_hash)
        described_files[name] = described(name, source, known, None if progress is None else
                                          lambda inside: progress("hash", hashed + inside, total_hash))
        hashed += int(described_files[name]["size"])
    if progress is not None:
        progress("hash", hashed, total_hash)
    from .. import book_volumes
    if "chapters" not in book:
        book_volumes.flatten(book)
    from .. import book_metadata
    book = book_metadata.overlay(book, edits or {})
    version = FORMAT_VERSION
    book["package"] = {
        "format": FORMAT,
        "version": version,
        "createdAt": datetime.now(UTC).isoformat(timespec="microseconds"),
        "producer": producer,
        "files": described_files,
    }
    allowed = content_pattern(version)
    unknown = [name for name in files if not allowed.fullmatch(name)]
    if unknown:
        raise BookFileError(f"Không gói được các file có tên ngoài định dạng: {unknown[:3]}")
    out.parent.mkdir(parents=True, exist_ok=True)
    temporary = out.with_name(f".{out.name}.{secrets.token_hex(4)}.part")
    try:
        with zipfile.ZipFile(temporary, "w", allowZip64=True) as archive:
            archive.writestr(_entry("mimetype", stored=True), MIMETYPE)
            archive.writestr(_entry(MANIFEST), json_bytes(book_volumes.nested(book)))
            archive.writestr(_entry(READIUM_MANIFEST), json_bytes(_readium(book_edits.apply_manifest(book, edits or {}))))
            if progress is None:
                write_entries(archive, files, order=_order, expected=described_files)
            else:
                sizes = {name: int(meta["size"]) for name, meta in book["package"]["files"].items()}
                total, written = sum(sizes.values()), 0

                def before(name: str) -> None:
                    nonlocal written
                    progress("write", written, total)
                    written += sizes[name]

                write_entries(archive, files, order=_order, before=before, expected=described_files,
                              during=lambda name, inside: progress("write", written - sizes[name] + inside, total))
                progress("write", total, total)
        with temporary.open("rb+") as handle:
            os.fsync(handle.fileno())
        if progress is not None:
            progress("write", total, total)
        os.replace(temporary, out)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return out


def content_pattern(version: int) -> re.Pattern[str]:
    """Tên mục hợp lệ của một file `.abook` phiên bản `version` (thư mục phần từ 3, lớp sửa từ 4, chữ chương từ 5)."""
    return (_CONTENT_V6 if version >= 6 else _CONTENT_V5 if version >= 5 else _CONTENT_V4 if version >= 4
            else _CONTENT_V3 if version >= 3 else _CONTENT)


def described(name: str, source: Path | bytes, known: dict[str, dict[str, Any]], tick: Callable[[int], None] | None = None) -> dict[str, Any]:
    """Cỡ + mã băm của một mục: lấy từ `known` nếu file còn đúng cỡ ấy (đã kiểm lúc giải nén), không thì băm (`tick`: xem `describe`)."""
    meta = known.get(name)
    if isinstance(source, Path) and isinstance(meta, dict) and meta.get("size") == source.stat().st_size and isinstance(meta.get("sha256"), str):
        return {"size": meta["size"], "sha256": meta["sha256"]}
    return describe(source, tick)


def write_entries(archive: zipfile.ZipFile, files: dict[str, Path | bytes], *, order: Callable[[str], Any],
                  stored_suffixes: tuple[str, ...] = _STORED, before: Callable[[str], None] | None = None,
                  during: Callable[[str, int], None] | None = None,
                  expected: dict[str, dict[str, Any]] | None = None) -> None:
    """Ghi từng mục vào gói theo `order`: audio và ảnh KHÔNG nén (phát thẳng trong gói), còn lại nén. `before(tên mục)`
    gọi trước mỗi mục (báo tiến độ; ném thì dừng giữa hai mục). `during(tên mục, byte đã ghi của mục)`: mỗi `_TICK` byte trong
    một file lớn (ném thì dừng giữa file); byte ra y hệt `ZipFile.write`."""
    for name in sorted(files, key=order):
        if before is not None:
            before(name)
        source = files[name]
        stored = name.lower().endswith(stored_suffixes)
        if isinstance(source, Path) and (during is not None or expected is not None):
            # Keep compressed entries on the standard writer's block size for
            # byte parity. Stored entries can use larger blocks without changing
            # their bytes, metadata, checksum, or cancellation boundary.
            info = zipfile.ZipInfo.from_file(source, name)
            info.compress_type = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
            copied = reported = 0
            digest = hashlib.sha256() if expected is not None else None
            block_size = _CHUNK if stored else 8192
            with source.open("rb") as handle, archive.open(info, "w") as sink:
                while chunk := handle.read(block_size):
                    sink.write(chunk)
                    copied += len(chunk)
                    if digest is not None:
                        digest.update(chunk)
                    if during is not None and copied - reported >= _TICK:
                        reported = copied
                        during(name, copied)
            if expected is not None and (copied != expected[name]["size"] or digest.hexdigest() != expected[name]["sha256"]):
                raise BookFileError(f"Nguồn {name} đã thay đổi trong lúc đóng gói; bạn hãy đợi thu xong rồi xuất lại.")
        elif isinstance(source, Path):
            archive.write(source, name, compress_type=zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED)
        else:
            archive.writestr(_entry(name, stored=stored), source)


DAMAGED = "File sách bị hỏng hoặc chép chưa xong - chép lại từ nguồn."
UNREADABLE = "File sách này hỏng hoặc không đọc được. Bạn hãy xin người gửi gửi lại"
# Cái gói zip của người lạ có thể làm ném: json lồng sâu (RecursionError), cờ mã hoá hay kiểu nén lạ (RuntimeError, NotImplementedError), trường sai
# kiểu (TypeError, AttributeError, KeyError...). Người dùng chỉ cần biết "file này hỏng", không cần tên lỗi Python.
FOREIGN_FAILURES = (RecursionError, TypeError, KeyError, AttributeError, IndexError, OverflowError, RuntimeError, NotImplementedError)
UNSUPPORTED_ZIP = (RuntimeError, NotImplementedError)  # zip mã hoá / kiểu nén lạ: lúc đọc ruột


@contextlib.contextmanager
def refuse_unreadable(error: type[Exception] = BookFileError, kinds: tuple[type[BaseException], ...] = FOREIGN_FAILURES):
    """Trong khối này, lỗi lạ của `kinds` thành `error` kèm lời tiếng Việt (`UNREADABLE`). Dùng chung cho `.abook` và `.abookproj`."""
    try:
        yield
    except kinds as exc:
        raise error(f"{UNREADABLE}.") from exc


def looks_cut(path: Path) -> bool:
    """Gói zip bị cắt (còn chữ ký "PK" ở đầu) hay file rỗng - khác một file lạ đổi đuôi."""
    try:
        with Path(path).open("rb") as handle:
            head = handle.read(2)
    except OSError:
        return False
    return head in (b"", b"PK")
# Lỗi khi đọc ruột gói hỏng (lật bit, cụt giữa chừng): "Bad CRC-32 for file ...", dữ liệu nén hỏng, hết file sớm.
ZIP_DAMAGE = (zipfile.BadZipFile, zlib.error, EOFError)


class BookFile:
    """Một file sách đã mở và đã kiểm hình dạng (chưa kiểm mã băm - `verify()`; `extract()` tự kiểm)."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.last_merge: dict[str, Any] | None = None
        # Bài nhạc nền hỏng trong gói (sai cỡ lúc mở, sai mã băm lúc giải nén): bỏ bài ấy, sách vẫn mở - đoạn ấy im lặng (soát a26 L4).
        self.broken_music: set[str] = set()
        self._edits: dict[str, Any] = book_edits.empty()
        self._names: set[str] = set()
        try:
            self._zip = zipfile.ZipFile(self.path)
        except zipfile.BadZipFile as exc:
            # Gói không đọc được mà đầu file là gói zip (hay file 0 byte): file của app chép / tải chưa xong (soát a28 lỗi 7). Zip lạ đổi đuôi
            # thì mở được và `_validate` nói "không phải file sách"; file chữ đổi đuôi thì không phải gói.
            raise BookFileError(DAMAGED if looks_cut(self.path) else "Đây không phải file sách của app.") from exc
        except OSError as exc:
            raise BookFileError(f"Không đọc được file sách này ({exc.strerror or exc}).") from exc
        try:
            with refuse_unreadable():
                self.book = self._validate()
        except BaseException:
            self._zip.close()
            raise

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._zip.close()

    @property
    def chapter_prints(self) -> dict[str, dict[str, Any]]:
        """Cỡ + mã băm audio từng chương - app so với sách đã có để nhận ra cùng một lần sản xuất (fingerprints.py). Cuốn chưa có
        audio nào thì mã băm chữ từng chương."""
        return identity_prints(self.book["package"]["files"])

    @property
    def content_key(self) -> str:
        """Tên thư mục app đặt cho cuốn này khi mở từ file - suy từ nội dung, không phải mã nằm trong sách."""
        return content_key({name: meta["sha256"] for name, meta in self.chapter_prints.items()})

    @property
    def content(self) -> list[str]:
        return sorted(self.book["package"]["files"])

    def read(self, name: str) -> bytes:
        if name not in self.book["package"]["files"] and name not in (MANIFEST, READIUM_MANIFEST):
            raise KeyError(name)
        return self._zip.read(name)

    def verify(self) -> None:
        """Mọi file đúng cỡ và mã băm ghi trong `book.json` - file tải dở hay bị sửa thì không được vào thư viện."""
        with refuse_unreadable(BookFileError, UNSUPPORTED_ZIP):
            self._verify()

    def _verify(self) -> None:
        for name, expected in self.book["package"]["files"].items():
            digest = hashlib.sha256()
            size = 0
            with self._zip.open(name) as handle:
                while chunk := handle.read(_CHUNK):
                    digest.update(chunk)
                    size += len(chunk)
            if size != expected["size"] or digest.hexdigest() != expected["sha256"]:
                raise BookFileError(f"File sách bị hỏng hoặc bị sửa ({name}). Hãy chép lại file từ nguồn.")
        if "audioCoverage" in self.book:
            self.verify_audio_coverage()

    def verify_audio_coverage(self) -> None:
        # Giải mã toàn bộ vào thư mục tạm riêng, không dựa vào đuôi hay header MP3.
        import tempfile
        from ..io_utils import sha256_file
        with tempfile.TemporaryDirectory(prefix="abook-verify-") as folder:
            hashes: dict[str, str] = {}
            durations: dict[str, float] = {}
            def decode(name: str) -> bool:
                if name in hashes:
                    return True
                path = Path(folder) / "chapter.mp3"
                with self._zip.open(name) as source, path.open("wb") as target:
                    shutil.copyfileobj(source, target)
                valid, _diagnostic, duration = audio_coverage.inspect_audio(path)
                if not valid or duration is None:
                    return False
                hashes[name] = sha256_file(path)
                durations[name] = duration
                return True
            try:
                audio_coverage.verify(self.book, self._zip.read, decode, audio_hash=hashes.__getitem__, audio_duration=durations.__getitem__)
            except (ValueError, KeyError, TypeError, RuntimeError, OSError) as exc:
                raise BookFileError(str(exc)) from exc

    def extract(self, library: Path, folder: str | None = None) -> Path:
        with refuse_unreadable(BookFileError, UNSUPPORTED_ZIP):
            return self._extract(library, folder)

    def _extract(self, library: Path, folder: str | None = None) -> Path:
        """Giải nén vào `library/<folder>/` (mặc định: tên suy từ nội dung), kiểm cỡ + mã băm TRONG LÚC chép - một lần đọc,
        không đọc cả file hai lượt (cả bộ có thể vài GB). Thư mục tạm rồi đổi tên: hỏng giữa chừng thì không có gì vào
        thư viện, không bao giờ để lại nửa cuốn. Thư mục ấy đã có thì được thay - app chọn `folder` là cuốn cùng lần sản
        xuất đã có. Ổ đĩa không đủ chỗ thì từ chối TRƯỚC khi chép gì. Thư mục ấy đã có phần sửa của người nghe (edits.json) thì
        phần sửa KHÔNG mất: nó được hợp với phần sửa của file (`book_edits.merge`: bên máy này thắng), báo cáo ở `last_merge`."""
        library = Path(library)
        library.mkdir(parents=True, exist_ok=True)
        self.require_room(library)
        name = folder or self.content_key
        target = library / name
        staging = library / f".{name}.{secrets.token_hex(4)}.part"
        files = self.book["package"]["files"]
        try:
            described = [MANIFEST, *([READIUM_MANIFEST] if READIUM_MANIFEST in self._names else [])]  # manifest.json tuỳ chọn (điện thoại cũng vậy)
            for entry in [*described, *self.content]:
                if entry in self.broken_music:
                    continue
                destination = staging.joinpath(*entry.split("/"))
                destination.parent.mkdir(parents=True, exist_ok=True)
                from .audio_revision import matches
                expected = files.get(entry)  # book.json / manifest.json không nằm trong danh sách mã băm
                previous = target.joinpath(*entry.split("/"))
                reuse = entry.startswith("chapters/") and expected is not None and matches(previous, expected["size"], expected["sha256"])
                digest = hashlib.sha256()
                size = 0
                with self._zip.open(entry) as source, (contextlib.nullcontext(None) if reuse else destination.open("wb")) as sink:
                    while chunk := source.read(_CHUNK):
                        digest.update(chunk)
                        if sink is not None:
                            sink.write(chunk)
                        size += len(chunk)
                if expected is not None and (size != expected["size"] or digest.hexdigest() != expected["sha256"]):
                    if not _is_music(entry):
                        raise BookFileError(f"File sách bị hỏng hoặc bị sửa ({entry}). Hãy chép lại file từ nguồn.")
                    destination.unlink()
                    self.broken_music.add(entry)
                elif reuse:
                    try:
                        os.link(previous, destination)
                    except OSError:
                        shutil.copy2(previous, destination)
            if self.broken_music:
                _drop_tracks(self.book, self.broken_music)
            from .audio_revision import version as audio_version
            for chapter in self.book.get("chapters", []):
                meta = files.get(chapter.get("file"), {})
                chapter["sha256"] = meta.get("sha256", "")
                chapter["size"] = meta.get("size", 0)
            self.book["audioVersion"] = audio_version(self.book.get("chapters", []))
            staging.joinpath(MANIFEST).write_bytes(json_bytes(self.book))
            keep_local_files(target, staging)
            self.last_merge = self._keep_local_edits(target, staging) if target.exists() else None
            history = target / "export_history.json"
            if history.is_file():
                shutil.copy2(history, staging / history.name)
            # Publish cover metadata in the same swap as the image and book.json.
            cover = self.book.get("cover")
            if isinstance(cover, dict) and (staging / covers.COVER_FILE).is_file():
                (staging / covers.META_FILE).write_bytes(json_bytes(covers.stored_meta(cover)))
            swap_in(staging, target)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        return target

    def _keep_local_edits(self, target: Path, staging: Path) -> dict[str, Any] | None:
        """Thư mục cũ có phần sửa của người nghe: hợp nó vào bản vừa giải nén (trước khi bản cũ bị thay)."""
        return keep_local_edits(target, staging, self.edits)

    def require_room(self, library: Path) -> None:
        """Ổ chứa `library` còn đủ chỗ cho cả cuốn khi giải nén? Không thì `BookFileError` nói cần bao nhiêu, còn bao nhiêu."""
        ensure_room(library, sum(info.file_size for info in self._zip.infolist()))

    def _validate(self) -> dict[str, Any]:
        infos = self._zip.infolist()
        if not infos or infos[0].filename != "mimetype" or infos[0].compress_type != zipfile.ZIP_STORED:
            raise BookFileError("Đây không phải file sách của app.")
        if not exact_mime(self._zip, infos[0], MIMETYPE):
            raise BookFileError("Đây không phải file sách của app.")
        if len(infos) > MAX_ENTRIES:
            raise BookFileError("File sách có quá nhiều mục.")
        names: set[str] = set()
        total = 0
        for info in infos:
            name = info.filename
            if name in names or info.is_dir():
                raise BookFileError(f"Gói có mục trùng hay thư mục lạ: {name!r}.")
            names.add(name)
            total += info.file_size
        self._names = names
        if total > MAX_TOTAL_BYTES:
            raise BookFileError("File sách quá lớn.")
        check_expansion(infos, BookFileError)
        check_distinct(sorted(names), BookFileError)
        if MANIFEST not in names:
            raise BookFileError("File sách thiếu phần mô tả (book.json).")
        book = self._json(MANIFEST)
        package = book.get("package") if isinstance(book, dict) else None
        if not isinstance(package, dict) or package.get("format") != FORMAT:
            raise BookFileError("Đây không phải file sách của app.")
        version = package.get("version")
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            raise BookFileError("File sách có phiên bản định dạng không hợp lệ.")
        if version > FORMAT_VERSION:
            raise BookFileError("Sách này được làm bằng bản app mới hơn. Hãy cập nhật app để mở.")
        from .. import book_volumes
        if version != FORMAT_VERSION or "volumes" not in book or "chapters" in book:
            raise BookFileError("File sách không dùng cấu trúc quyển hiện hành. Hãy dựng lại từ nguồn.")
        try:
            book_volumes.flatten(book)
        except ValueError as error:
            raise BookFileError("Quyển hoặc chương trong file sách không hợp lệ. Bạn hãy kiểm tra lại file nguồn.") from error
        check_shape(book)
        files = package.get("files")
        content = names - {"mimetype", MANIFEST, READIUM_MANIFEST}
        # thư mục phần chỉ có từ phiên bản 3, lớp sửa (edits.json, edits/cover.jpg) từ phiên bản 4, chữ chương (texts/) từ phiên bản 5
        allowed = content_pattern(version)
        for name in content:
            if not allowed.fullmatch(name):
                raise BookFileError(f"Gói có mục lạ: {name!r}.")
        if not isinstance(files, dict) or set(files) != content:
            raise BookFileError("Danh sách file trong sách không khớp nội dung gói.")
        for name, meta in files.items():
            if not isinstance(meta, dict) or not isinstance(meta.get("sha256"), str):
                raise BookFileError(f"Mô tả file {name!r} không khớp gói.")
            if self._zip.getinfo(name).file_size != meta.get("size"):
                if not _is_music(name):
                    raise BookFileError(f"Mô tả file {name!r} không khớp gói.")
                self.broken_music.add(name)
        music = book.get("music")
        if music is not None:
            tracks = music.get("tracks") if isinstance(music, dict) else None
            if not isinstance(tracks, dict) or not isinstance(music.get("chapters"), dict):
                raise BookFileError("Phần nhạc nền của sách bị hỏng.")
            for name, track in tracks.items():
                if (not music_plan.TRACK_FILE.fullmatch(name) or not isinstance(track, dict)
                        or track.get("file") != name or name not in content):
                    raise BookFileError("Sách thiếu file nhạc nền.")
        for chapter in book.get("chapters") or []:
            reference = chapter.get("file") if isinstance(chapter, dict) else None
            if reference and reference not in content:
                raise BookFileError("File sách thiếu audio của một chương.")
            written = chapter.get("text") if isinstance(chapter, dict) else None
            if written and (not isinstance(written, str) or written not in content):
                raise BookFileError("File sách thiếu chữ của một chương.")
        for volume in book_volumes.volumes_of(book):
            if volume.get("cover") and volume["cover"]["file"] not in content:
                raise BookFileError("File sách thiếu bìa quyển.")
        self._check_edits(content)
        return book

    def _check_edits(self, content: set[str]) -> None:
        """Lớp sửa (phiên bản 4): kiểm bằng `book_edits.read_layer` - cùng cổng với gói điện thoại gửi về."""
        try:
            self._edits, _ = book_edits.read_layer(self._zip, content)
        except book_edits.EditsError as exc:
            raise BookFileError(str(exc)) from exc

    @property
    def edits(self) -> dict[str, Any]:
        """Lớp sửa của người nghe mà file mang theo (đã kiểm); rỗng khi file không có."""
        return self._edits

    def copy_member(self, name: str, target: Path) -> None:
        """Chép một mục của gói ra `target` (nguyên tử): bài nhạc người nghe đã ghim, khi nhập lại vào cuốn đã có (`book_edits.adopt`)."""
        target = Path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(f".{target.name}.{secrets.token_hex(4)}.part")
        try:
            with self._zip.open(name) as source, part.open("wb") as sink:
                shutil.copyfileobj(source, sink, _CHUNK)
            os.replace(part, target)
        finally:
            part.unlink(missing_ok=True)

    def edits_cover(self) -> bytes | None:
        """Byte ảnh bìa sửa của file (edits/cover.jpg), hay None."""
        return self._zip.read(book_edits.EDITS_COVER) if book_edits.EDITS_COVER in self.book["package"]["files"] else None

    def _json(self, name: str) -> Any:
        if self._zip.getinfo(name).file_size > MAX_JSON_BYTES:
            raise BookFileError(f"{name} quá lớn.")
        try:
            return json.loads(self._zip.read(name).decode("utf-8"))
        except (UnicodeDecodeError, ValueError, RecursionError) as exc:
            raise BookFileError(f"{UNREADABLE} ({name} hỏng).") from exc


# Kiểu của những trường book.json mà phía nghe đọc thẳng (`packages.listen`, `_parts`, `skip`...). Sai kiểu thì `listen()` ném TypeError và
# kéo sập cả thư viện: từ chối ngay lúc nhập. None (thiếu / null) luôn được. "number" = số hữu hạn, không phải True/False.
_BOOK_FIELDS = {"title": str, "author": str, "narrator": str, "cast": str, "chaptersTotal": int, "chaptersAvailable": int,
                "duration": "number", "complete": bool, "chapters": list, "parts": list, "samples": list, "sharedWords": dict}
_CHAPTER_FIELDS = {"id": int, "index": int, "part": int, "title": str, "subtitle": str, "fullTitle": str, "file": str, "text": str,
                   "script": str, "state": str, "duration": "number", "available": bool, "skip": list}
_PART_FIELDS = {"part": int, "title": str, "narrator": str, "duration": "number", "chapters": list}


def _fits(value: Any, kind: Any) -> bool:
    if value is None:
        return True
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    return isinstance(value, kind) and (kind is bool or not isinstance(value, bool))


def check_shape(book: dict[str, Any]) -> None:
    """Các trường book.json đúng kiểu mà phía nghe trông đợi - không thì `BookFileError` (xem `_BOOK_FIELDS`)."""
    def check(item: Any, fields: dict[str, Any], where: str) -> None:
        if not isinstance(item, dict):
            raise BookFileError(f"{UNREADABLE} ({where} sai dạng).")
        for key, kind in fields.items():
            if not _fits(item.get(key), kind):
                raise BookFileError(f"{UNREADABLE} ({where}: «{key}» sai kiểu).")

    check(book, _BOOK_FIELDS, "book.json")
    from .. import book_metadata
    try:
        book_metadata.validate({key: book[key] for key in book_metadata.FIELDS if key in book})
    except ValueError as exc:
        raise BookFileError(f"{UNREADABLE} (book metadata).") from exc
    for chapter in book.get("chapters") or []:
        check(chapter, _CHAPTER_FIELDS, "một chương")
    for part in book.get("parts") or []:
        check(part, _PART_FIELDS, "một phần")


# Bom nén: âm thanh / ảnh thật gần như không nén được (mp3 ~1:1), chữ nén vài chục lần là cùng. Mục nào "phồng" hơn trần dưới đây (và đủ lớn
# để đáng kể) thì từ chối cả file TRƯỚC khi giải ra. Điện thoại dùng đúng các con số này (BookFileImport.kt MEDIA_RATIO...).
MEDIA_RATIO = 20
TEXT_RATIO = 100
_MEDIA_FLOOR = 1024 * 1024
_TEXT_FLOOR = 16 * 1024 * 1024


def check_expansion(infos: Sequence[zipfile.ZipInfo], error: type[Exception], *, text: bool = True) -> None:
    """Mục nào nén quá mức một file thật có thể (`MEDIA_RATIO` cho âm thanh / ảnh, `TEXT_RATIO` cho phần còn lại; `text=False`: chỉ kiểm
    media - sổ SQLite của dự án có thể thưa) thì ném `error`. Dùng chung cho `.abook` và `.abookproj`."""
    for info in infos:
        packed, size = max(info.compress_size, 1), info.file_size
        media = info.filename.lower().endswith(_STORED)
        if (media and size >= _MEDIA_FLOOR and size > packed * MEDIA_RATIO) or (
                text and not media and size >= _TEXT_FLOOR and size > packed * TEXT_RATIO):
            raise error("Gói nén có thể gây hại hoặc bị hỏng — bạn xin người gửi gửi lại.")


def exact_mime(archive: zipfile.ZipFile, info: zipfile.ZipInfo, mime: str) -> bool:
    expected = mime.encode("ascii")
    if info.file_size != len(expected):
        return False
    with archive.open(info) as source:
        return source.read(len(expected) + 1) == expected


def check_distinct(names: Sequence[str], error: type[Exception]) -> None:
    """Hai mục khác tên mà cùng một file trên đĩa Windows / macOS (khác hoa-thường, hay chỉ khác dấu chấm / khoảng trắng cuối từng phần) thì ném
    `error`: giải nén sẽ để mục sau đè mục trước, chương này phát âm thanh của chương kia mà không ai báo."""
    seen: dict[str, str] = {}
    for name in names:
        key = "/".join(part.rstrip(". ").casefold() for part in name.split("/"))
        if seen.setdefault(key, name) != name:
            raise error("Gói có mục trùng tên — bạn xin người gửi gửi lại.")


def _is_music(name: str) -> bool:
    """Mục là một bài nhạc nền của gói - thứ duy nhất được bỏ khi hỏng (audio, chữ, phụ đề chương hỏng thì từ chối cả file)."""
    return bool(music_plan.TRACK_FILE.fullmatch(name))


def _drop_tracks(book: dict[str, Any], names: set[str]) -> None:
    """Bỏ các bài `names` khỏi mô tả sách: danh sách file, danh sách bài, và mốc nhạc trỏ tới chúng (đoạn ấy im lặng)."""
    for name in names:
        book["package"]["files"].pop(name, None)
    music = book.get("music")
    if isinstance(music, dict):
        for name in names:
            music["tracks"].pop(name, None)
        for chapter, cues in music["chapters"].items():
            if isinstance(cues, list):
                music["chapters"][chapter] = [cue for cue in cues if not (isinstance(cue, dict) and cue.get("track") in names)]


IN_USE = "Cuốn này đang mở hoặc phát — bạn dừng phát rồi mở lại file để cập nhật."


def swap_in(staging: Path, target: Path) -> None:
    """Đặt thư mục vừa giải nén `staging` vào chỗ `target` (thay bản cũ nếu có, rồi dọn nó). Windows không cho đổi tên thư mục có file
    đang mở (chương đang phát): nói đúng việc ấy thay vì "thư mục chỉ đọc", và bản cũ còn nguyên. Dùng chung cho `BookFile.extract`
    và `ProjectFile.extract`."""
    if not target.exists():
        os.replace(staging, target)
        return
    retired = target.with_name(f".{target.name}.{secrets.token_hex(4)}.old")
    try:
        os.replace(target, retired)
    except PermissionError as exc:
        raise BookFileError(IN_USE) from exc
    try:
        os.replace(staging, target)
    except BaseException:
        os.replace(retired, target)  # bản mới không vào được: trả bản cũ về chỗ cũ
        raise
    shutil.rmtree(retired, ignore_errors=True)


def base_layer(book: dict[str, Any], edits: dict[str, Any]) -> dict[str, Any]:
    """Compare the book layer, ignoring packaging timestamps, listener edits and locally derived audio fields."""
    base = json.loads(json.dumps(book))
    from .. import book_volumes
    if "chapters" not in base:
        book_volumes.flatten(base)
    package = base.pop("package", {})
    for key in ("id", "audioVersion", "chaptersAvailable"):
        base.pop(key, None)
    for chapter in base.get("chapters", []):
        for key in ("sha256", "size"):
            chapter.pop(key, None)
    for volume in base.get("volumes", []):
        volume["chapters"] = [chapter.get("id") for chapter in volume.get("chapters", [])]  # the projection above holds them
    listener_files = {book_edits.EDITS_FILE, book_edits.EDITS_COVER}
    listener_files.update(set(book_edits.pinned_files(edits)) - set((base.get("music") or {}).get("tracks", {})))
    base["package"] = {"files": {name: meta for name, meta in package.get("files", {}).items() if name not in listener_files}}
    return base


def keep_local_files(target: Path, staging: Path) -> None:
    """Keep local sidecars/workshop when refreshing a listening package; old package members must disappear."""
    if not (target / MANIFEST).is_file():
        return
    old = json.loads((target / MANIFEST).read_bytes())
    members = set((old.get("package") or {}).get("files", {}))
    members.update((MANIFEST, READIUM_MANIFEST, covers.COVER_FILE, covers.META_FILE,
                    book_edits.EDITS_FILE, book_edits.EDITS_COVER))
    for source in target.rglob("*"):
        name = source.relative_to(target).as_posix()
        destination = staging / name
        if source.is_file() and name not in members and not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)


def keep_local_edits(target: Path, staging: Path, incoming: dict[str, Any]) -> dict[str, Any] | None:
    """Thư mục cũ `target` của cuốn có phần sửa của người nghe: hợp nó với phần sửa của file (`incoming`) vào bản vừa giải nén
    `staging` (máy này thắng), kể cả bìa sửa và file bài nhạc đã ghim - trước khi bản cũ bị thay. Báo cáo của `merge`, hay None
    khi thư mục cũ chưa sửa gì. Dùng chung cho `BookFile.extract` và `ProjectFile.extract`."""
    local = book_edits.load(target)
    if book_edits.is_empty(local):
        return None
    merged, report = book_edits.merge(local, incoming)
    book_edits.save(staging, merged)
    if report["cover"] == "local":
        destination = staging / book_edits.EDITS_COVER
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target / book_edits.EDITS_COVER, destination)
    for name in book_edits.pinned_files(merged):  # bài người nghe đã ghim ở máy này: file của nó không mất khi nhập lại
        kept, fresh = target.joinpath(*name.split("/")), staging.joinpath(*name.split("/"))
        if kept.is_file() and not fresh.exists():
            fresh.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(kept, fresh)
    return report


def _readium(book: dict[str, Any]) -> dict[str, Any]:
    """Cùng cuốn sách theo Readium Web Publication Manifest, hồ sơ Audiobook
    (https://readium.org/webpub-manifest/profiles/audiobook.html): chỉ phần audio có thật trong gói."""
    order = [
        {"href": chapter["file"], "type": "audio/mpeg", "title": chapter.get("fullTitle") or chapter.get("title") or "",
         **({"duration": chapter["duration"]} if chapter.get("duration") else {})}
        for chapter in book["chapters"] if chapter.get("file")
    ]
    manifest: dict[str, Any] = {
        "@context": "https://readium.org/webpub-manifest/context.jsonld",
        "metadata": {
            "@type": "http://schema.org/Audiobook",
            "conformsTo": "https://readium.org/webpub-manifest/profiles/audiobook",
            "title": book["title"],
            "language": "vi",
            "readBy": book.get("narrator") or "",
            "duration": round(sum(float(item.get("duration") or 0) for item in order), 3),
            "modified": book["package"]["createdAt"],
        },
        "readingOrder": order,
        "toc": [{"href": item["href"], "title": item["title"]} for item in order],
    }
    if book.get("cover"):
        manifest["resources"] = [{"href": covers.COVER_FILE, "type": "image/jpeg", "rel": "cover"}]
    return manifest


def ensure_room(library: Path, size: int) -> None:
    """Ổ chứa `library` còn đủ chỗ cho `size` byte giải nén (cộng chút dư)? Không thì `BookFileError` nói cần bao nhiêu, còn bao nhiêu.
    Dùng chung cho `BookFile` và `ProjectFile` (nhập `.abookproj` thành sách)."""
    need = size + _ROOM_MARGIN
    free = shutil.disk_usage(library).free
    if free < need:
        raise BookFileError(f"Thiếu chỗ mở sách (cần {_gigabytes(need)}, còn {_gigabytes(free)}) — bạn dọn ổ rồi thử lại.")


def _gigabytes(size: int) -> str:
    return f"{size / 1024**3:.1f}\u00a0GB".replace(".", ",")


def _order(name: str) -> tuple[int, str]:
    """Phần nhỏ trước, audio sau cùng: đọc mô tả, bìa, chữ mà không phải lướt qua hàng trăm MB audio."""
    rank = ("edits", "cover.jpg", "covers/", "cast.json", "avatars/", "scripts/", "texts/", "samples/", "chapters/", "music/")
    return next(index for index, prefix in enumerate(rank) if name.startswith(prefix)), name


def _entry(name: str, *, stored: bool = False) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, date_time=time.localtime()[:6])  # ZIP ghi giờ địa phương
    info.compress_type = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
    return info


def json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, indent=1).encode("utf-8")


def describe(source: Path | bytes, tick: Callable[[int], None] | None = None) -> dict[str, Any]:
    """Cỡ + sha256. `tick(byte đã băm)`: mỗi `_TICK` byte trong một file lớn (ném thì dừng giữa file)."""
    digest = hashlib.sha256()
    if isinstance(source, Path):
        size = reported = 0
        with source.open("rb") as handle:
            while chunk := handle.read(_CHUNK):
                digest.update(chunk)
                size += len(chunk)
                if tick is not None and size - reported >= _TICK:
                    reported = size
                    tick(size)
        return {"size": size, "sha256": digest.hexdigest()}
    digest.update(source)
    return {"size": len(source), "sha256": digest.hexdigest()}


def main(argv: list[str] | None = None) -> int:
    # Tên sách tiếng Việt: console Windows mặc định cp1252 thì print vỡ (UnicodeEncodeError) - in UTF-8, thay ký tự lạ.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    pack_command = commands.add_parser("pack", help="gói một cuốn sách thành một file")
    pack_command.add_argument("project", type=Path)
    pack_command.add_argument("-o", "--out", type=Path, default=None)
    pack_command.add_argument("--partial", action="store_true", help="xuất một phần, ghi rõ chương thiếu")
    repack_command = commands.add_parser("repack", help="đóng lại một cuốn đã nhập (kèm phần sửa của người nghe)")
    repack_command.add_argument("folder", type=Path)
    repack_command.add_argument("-o", "--out", type=Path, required=True)
    for name in ("inspect", "verify"):
        commands.add_parser(name).add_argument("file", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "pack":
            path = pack(args.project, args.out, partial=args.partial)
            print(path)
            with BookFile(path) as opened:
                if "audioCoverage" in opened.book:
                    print(audio_coverage.summary(opened.book["audioCoverage"]))
            return 0
        if args.command == "repack":
            print(repack(args.folder, args.out))
            return 0
        with BookFile(args.file) as book:
            if args.command == "verify":
                book.verify()
                if any(name.startswith("chapters/") for name in book.content) and "audioCoverage" not in book.book:
                    book.verify_audio_coverage()
            chapters = book.book.get("chapters") or []
            print(f"{book.book['title']} · {book.content_key} · {sum(1 for c in chapters if c.get('file'))}/{len(chapters)}"
                  f" chương có audio · {len(book.content)} file{' · mã băm khớp' if args.command == 'verify' else ''}")
            if "audioCoverage" in book.book:
                print(audio_coverage.summary(book.book["audioCoverage"]))
        return 0
    except BookFileError as exc:
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
