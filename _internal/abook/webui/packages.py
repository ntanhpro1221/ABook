"""Sách mở từ file `.abook` trên máy tính: giải nén vào thư viện, nghe như sách tự làm.

Chủ sách 27-09: một cuốn là một file, bấm đúp là ABook mở. Điện thoại đã mở được (BookFileImport.kt); ở máy tính file
được kiểm từng phần rồi giải nén (`bookfile.extract`) vào `<thư viện>/Sách đã nhập/`. `book.json` của gói mang sẵn
hình dạng phía nghe (`sync.manifest` dựng từ `listen_view`), nên thư viện chỉ việc đọc nó: không SQLite, không Studio.

Cùng một lần sản xuất không thành hai cuốn (dấu vân tay audio, `fingerprints.py`): file do chính máy này xuất ra - có
chung một chương audio với một dự án trong thư viện - mở ra đúng dự án ấy; mở lại một cuốn đã nhập thì về cuốn ấy, và
bản nào nhiều chương hơn thì giữ bản ấy (thay tại chỗ, nên dữ liệu nghe gắn với cuốn vẫn nguyên).
"""
from __future__ import annotations

import functools
import json
import re
import threading
import time
from collections.abc import Callable, Container, Iterable, Iterator
from pathlib import Path
from typing import Any

from .. import continuation, book_volumes
from ..io_utils import atomic_write_bytes
from ..cast_contract import valid_cast
from . import book_edits, covers, humanize, listing_cache, project_views, store
from .fingerprints import Fingerprints, base_name, identity_prints, is_text_identity
from .listen_view import FORMAT
from .listening import HEAVY_KEYS, book_progress, text_book_progress
from .peer_paths import safe_relative

TEXT_STATE = "text"  # = bookfile.TEXT_STATE
MANIFEST = "book.json"  # = bookfile.MANIFEST (bookfile nhập library, library nhập module này - nên không nhập ở đây)
IMPORTED_FOLDER = "Sách đã nhập"
PROJECT_MARKER = "project.json"  # = projectfile.MANIFEST: có trong thư mục một cuốn nhập từ file `.abookproj` (xưởng đang chờ hay đi theo)

_CACHE: dict[str, tuple[tuple[int, int, int], dict[str, Any]]] = {}
# Same rule as audio_revision._SETTLE_NS: the file clock is coarse, so two writes of the same size close together can share an
# mtime ("racily clean", as in git). Gate 2 of 0.4.176: a retake's book.json (same size as the old one, replaced within one tick)
# came back as the cached old manifest and the import answered "existing" instead of "older".
_SETTLE_NS = 3_000_000_000


def _cache_stamp(stat: Any) -> tuple[int, int, int] | None:
    """Stamp a write cache can trust: mtime, size and file id (an atomic replace changes the id); None while the file is
    still within the settle window of its last write, so the caller reads it again instead of caching."""
    if time.time_ns() - stat.st_mtime_ns <= _SETTLE_NS:
        return None
    return (stat.st_mtime_ns, stat.st_size, stat.st_ino)


def manifest(path: Path) -> dict[str, Any]:
    """`book.json` của một cuốn đã nhập, đệm theo lần ghi - thư viện hỏi lại mỗi vài giây."""
    file = Path(path) / MANIFEST
    stamp = _cache_stamp(file.stat())
    cached = _CACHE.get(str(file))
    if stamp is not None and cached and cached[0] == stamp:
        return cached[1]
    data = json.loads(file.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("book.json không phải một đối tượng")
    book_volumes.flatten(data)
    if stamp is not None:
        _CACHE[str(file)] = (stamp, data)
    return data


_EDITED: dict[str, tuple[Any, dict[str, Any]]] = {}
_WORKSHOP: dict[str, tuple[tuple[int, int, int], str | None]] = {}


def workshop_state(path: Path) -> str | None:
    """Cuốn này đến từ một file `.abookproj` (có `project.json`) thì "present" (xưởng đi theo cuốn: `project/` + `sources/` nằm
    trong thư mục, để lưu lại) hay "pending" (chỉ có phần nghe, chờ "Dựng xưởng" ở máy có Studio); cuốn từ `.abook`: None. Đệm
    theo lần ghi - `project.json` của dự án lớn liệt kê hàng chục nghìn file."""
    file = Path(path) / PROJECT_MARKER
    try:
        stat = file.stat()
    except OSError:
        return None
    stamp = _cache_stamp(stat)
    cached = _WORKSHOP.get(str(file))
    if stamp is not None and cached and cached[0] == stamp:
        return cached[1]
    try:
        value = json.loads(file.read_text(encoding="utf-8")).get("workshop")
    except (OSError, ValueError, AttributeError):
        value = None
    state = value if value in ("present", "pending") else None
    if stamp is not None:
        _WORKSHOP[str(file)] = (stamp, state)
    return state


def project_file(path: Path) -> dict[str, Any] | None:
    """Giao diện hỏi gì về nguồn gốc `.abookproj` của một cuốn: {"workshop": "present" | "pending", "views": [tên bản chụp]}; cuốn
    từ file `.abook` thì None. "Lưu" giữ đúng loại file này; "Dựng xưởng" chỉ mời với "pending"."""
    state = workshop_state(path)
    return None if state is None else {"workshop": state, "views": project_views.available(path)}


def view(path: Path, name: str) -> Any | None:
    """Bản chụp chỉ đọc của xưởng (`views/<name>.json`, project_views.py) trong cuốn nhập từ `.abookproj`, hay None."""
    return project_views.load(path, name)


def edited_manifest(path: Path) -> dict[str, Any]:
    """`book.json` như NGƯỜI NGHE thấy: lớp sách (`manifest`) cộng lớp sửa của họ (`book_edits`: tên sách, tên chương, bìa,
    nhạc). Đệm theo lần ghi của cả hai file. Chỗ nào cần lớp sách nguyên (mã băm, danh sách file, sách của máy khác) dùng `manifest`."""
    base = manifest(path)
    edits = book_edits.stamp(path)
    now = time.time_ns()
    racy = any(mtime and now - mtime <= _SETTLE_NS for mtime in edits[::2])
    base_stamp = _cache_stamp((Path(path) / MANIFEST).stat())
    stamp = None if racy or base_stamp is None else (base_stamp, edits)
    cached = _EDITED.get(str(path))
    if stamp is not None and cached and cached[0] == stamp:
        return cached[1]
    result = book_edits.apply_manifest(base, book_edits.load(path))
    originals = {chapter["id"]: chapter.get("fullTitle") or chapter.get("title") or ""
                 for chapter in base.get("chapters") or []}
    result = {**result, "chapters": [{**chapter, "sourceTitle": originals.get(chapter["id"], "")}
                                   for chapter in result.get("chapters") or []]}
    from .listen_view import metadata_version
    result = {**result, "metaVersion": metadata_version(result)}
    if stamp is not None:
        _EDITED[str(path)] = (stamp, result)
    return result


def is_package(path: Path) -> bool:
    """Thư mục là một cuốn đã nhập từ file: có `book.json` mang mục "package", và không phải dự án sản xuất."""
    path = Path(path)
    if not (path / MANIFEST).is_file() or store.is_project(path):
        return False
    try:
        return isinstance(manifest(path).get("package"), dict)
    except (OSError, ValueError):
        return False


# Thư mục con đã xét: đường dẫn -> (mốc sửa của thư mục, đường đã `resolve` nếu là cuốn đã nhập, không thì None). Nhập một cuốn đổi mốc sửa
# thư mục "Sách đã nhập" nên danh sách phải dựng lại, nhưng chỉ cuốn vừa đổi phải xét lại: trước đây mỗi lần nhập xét lại cả thư viện
# (`is_package` + `resolve` từng cuốn), 300 cuốn ~100 ms mỗi lần (soát a29).
_CHILDREN: dict[str, tuple[int, Path | None]] = {}


def _packages_in(candidates: Iterable[Path], stamps: dict[str, int] | None = None) -> list[Path]:
    """Các cuốn đã nhập trong `candidates`. `stamps` (listing_cache.stamps): mốc sửa của từng thư mục - thư mục chưa đổi (và đã cũ hơn
    nhịp đồng hồ thô) dùng lại kết quả lần trước. Thêm / xoá / thay `book.json` (ghi nguyên tử) đều đổi mốc sửa thư mục chứa nó."""
    found = []
    for child in candidates:
        stamp = (stamps or {}).get(str(child))
        known = _CHILDREN.get(str(child)) if stamp is not None and listing_cache.settled(stamp) else None
        if known is not None and known[0] == stamp:
            result = known[1]
        else:
            result = child.resolve() if child.is_dir() and not child.name.startswith(".") and is_package(child) else None
            if stamp is not None:
                if len(_CHILDREN) > 65536:
                    _CHILDREN.clear()
                _CHILDREN[str(child)] = (stamp, result)
        if result is not None:
            found.append(result)
    return found


def local_folders(library_root: Path) -> list[Path]:
    """Chỉ các cuốn người dùng nhập từ file, dưới `<thư viện>/Sách đã nhập/` - KHÔNG kể cuốn ảo của máy khác. Phần máy này chia sẻ
    cho máy đã ghép (sync.py) dùng đúng danh sách này: cuốn ảo mà cũng chia sẻ thì máy A soi sách của B, B lại thấy bản soi ấy của A..."""
    imported = Path(library_root).expanduser() / IMPORTED_FOLDER

    current = listing_cache.signature(imported)

    def build() -> list[Path]:
        try:
            return _packages_in(sorted(imported.iterdir()) if imported.is_dir() else [], listing_cache.stamps(imported, current))
        except OSError:
            return []

    return list(listing_cache.cached(("local", str(imported)), current, build))


def folders(library_root: Path) -> list[Path]:
    """Các cuốn đã nhập dưới `<thư viện>/Sách đã nhập/` (bỏ thư mục tạm của lần giải nén đang dở: tên bắt đầu bằng "."),
    và các cuốn ảo của máy tính khác dưới `<thư viện>/Trên máy khác/<máy>/` (remote_books.py)."""
    from .remote_books import REMOTE_FOLDER

    root = Path(library_root).expanduser()
    remote = root / REMOTE_FOLDER

    current = listing_cache.signature(remote, 2)

    def build() -> list[Path]:
        candidates: list[Path] = []
        try:
            for computer in sorted(remote.iterdir()) if remote.is_dir() else []:
                candidates += sorted(computer.iterdir()) if computer.is_dir() else []
        except OSError:
            candidates = []
        return _packages_in(candidates, listing_cache.stamps(remote, current))

    return local_folders(root) + listing_cache.cached(("remote", str(remote)), current, build)


def chapter_prints(book: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Cỡ + mã băm audio từng chương, ghi trong gói lúc xuất (như `BookFile.chapter_prints`); cuốn chưa có audio: mã băm chữ."""
    return identity_prints((book.get("package") or {}).get("files") or {})


def _prints_by_file(prints: dict[str, dict[str, Any]]) -> set[tuple[str, Any, Any]]:
    """Chương theo (tên file, cỡ, mã băm), không kể thư mục phần: cuốn nhập từ file một phần và file cả bộ đặt cùng một
    audio ở hai đường dẫn khác nhau mà vẫn là một lần sản xuất."""
    return {(base_name(name), meta.get("size"), meta.get("sha256")) for name, meta in prints.items()}


_LOCATORS: dict[Path, tuple[float, store.AudioLocator]] = {}
LOCATOR_SECONDS = 2.0


def _locator(root: Path) -> store.AudioLocator:
    """Bộ tìm file của một cuốn, sống vài giây: thư viện 300 cuốn hỏi ~2.000 file trong MỘT lần liệt kê (`listen`), mỗi lần `resolve` lại thư mục
    cuốn và file (2 -> 4 lần gọi hệ thống) là 1 giây của 1,7 giây. Hết hạn thì dựng lại - thư mục bị thay giữa hai lần hỏi vẫn đúng sau vài giây."""
    now = time.monotonic()
    entry = _LOCATORS.get(root)
    if entry is None or now - entry[0] > LOCATOR_SECONDS:
        if len(_LOCATORS) > 1024:
            _LOCATORS.clear()
        entry = _LOCATORS[root] = (now, store.AudioLocator(root))
    return entry[1]


def _inside(root: Path, relative: Any) -> Path | None:
    """Đường dẫn trong gói - tên lấy từ `book.json`, nên không cho nó trỏ ra ngoài thư mục của cuốn."""
    if not safe_relative(relative):
        return None
    locator = _locator(Path(root))
    candidate, is_file = locator.probe(locator.root / relative)
    if not is_file:
        return None
    if locator.within_root(candidate):
        return candidate
    from .peer_paths import canonical
    return candidate if canonical(candidate).is_relative_to(canonical(root)) else None


def _present(root: Path, relative: Any) -> bool:
    """File trong gói có trên đĩa và không rỗng (0 byte: chép hỏng / tắt ngang - có tên mà không nghe được, soát a28 lỗi 9)."""
    found = _inside(root, relative)
    return found is not None and not _locator(Path(root)).empty(found)


def damaged_files(folder: Path) -> list[str]:
    """File `book.json` của cuốn đã nhập hứa mà trên đĩa mất hay sai cỡ (xoá tay, ổ hỏng, chép thiếu - soát a28 lỗi 9). Mở lại đúng file
    sách ấy thì chép bù (`import_opened`). Lớp sửa (edits.json, edits/cover.jpg) không tính: người nghe sửa tại chỗ nên cỡ đổi là bình
    thường; file ấy hỏng thì book_edits.load coi như rỗng chứ không làm hỏng thư viện (soát a99 V2)."""
    files = (manifest(folder).get("package") or {}).get("files") or {}
    damaged = []
    for name, expected in files.items() if isinstance(files, dict) else ():
        if name in (book_edits.EDITS_FILE, book_edits.EDITS_COVER):
            continue
        found = _inside(folder, name)
        try:
            size = found.stat().st_size if found is not None else None
        except OSError:
            size = None
        if not isinstance(expected, dict) or size != expected.get("size"):
            damaged.append(name)
    return damaged


def _file(path: Path, relative: Any, *, strict: bool = False) -> Path | None:
    """File trong gói; sách của máy tính khác thì tải về lần đầu cần tới (remote_books.fetch) rồi dùng như file đã có. `strict`: máy kia
    không trả lời thì để `RemoteError` đi lên (người gọi nói đúng lý do), không thì None như file không có."""
    found = _inside(path, relative)
    if not isinstance(relative, str):
        return found
    from .remote_books import fetch, remote_of

    book = manifest(path)
    if remote_of(book) is None:
        return found
    from .audio_revision import expected, matches
    digest = expected(book, relative)
    if found is not None and (not digest or matches(found, None, digest)):
        return found
    fetch(path, relative, book, quiet=not strict)
    found = _inside(path, relative)
    return found if found is not None and matches(found, None, digest) else None


def has(path: Path, relative: Any) -> bool:
    """File `relative` của cuốn có trên đĩa (không tải gì từ máy khác)."""
    return _inside(path, relative) is not None


def music_file(path: Path, name: str) -> Path | None:
    """File nhạc nền mang theo trong gói (music/<sha1>.<đuôi>, chỉ tên có trong mục `music` của book.json - kể cả bài người nghe
    đã ghim, `book_edits.apply_music`)."""
    from .music_plan import TRACK_FILE

    if not TRACK_FILE.fullmatch(name):
        return None
    music = edited_manifest(path).get("music")
    tracks = music.get("tracks") if isinstance(music, dict) else None
    if (not isinstance(tracks, dict) or name not in tracks) and name not in book_edits.pinned_files(book_edits.load(path)):
        return None  # cũng nhận bài của "Nhạc của tôi" mà sách chữ mang theo (edits.json): sách chữ không có mục `music`
    return _file(path, name)


def _remote(path: Path) -> bool:
    from .remote_books import remote_of

    return remote_of(manifest(path)) is not None


def _chapter(book: dict[str, Any], chapter_id: int) -> dict[str, Any] | None:
    return next((chapter for chapter in book.get("chapters") or []
                 if isinstance(chapter, dict) and chapter.get("id") == chapter_id), None)


def chapter_file(path: Path, chapter_id: int) -> Path | None:
    book = manifest(path)
    chapter = _chapter(book, chapter_id)
    found = _file(path, chapter.get("file")) if chapter and chapter.get("available") else None
    if found is not None and _remote(path):
        # Sách của máy khác: chữ đọc theo của chương đang nghe đệm cùng lúc (ở nền) - máy kia tắt sau đó thì "Đọc theo" vẫn mở được
        # chương đã nghe (soát a27 lỗi 12).
        from .remote_books import fetch_soon

        fetch_soon(path, [name for name in (chapter.get("script"), chapter.get("text")) if isinstance(name, str) and not has(path, name)], book)
    return found


def sample_file(path: Path, sample_id: int) -> Path | None:
    name = f"samples/{int(sample_id)}.wav"
    return _file(path, name) if name in (manifest(path).get("samples") or []) else None


def text_book(book: dict[str, Any]) -> bool:
    """Sách CHỈ CÓ CHỮ: có chương và mọi chương là chữ không audio (giai đoạn 0, docs/LISTEN_ANYTHING.md mục 1)."""
    chapters = [chapter for chapter in book.get("chapters") or [] if isinstance(chapter, dict)]
    return bool(chapters) and all(chapter.get("text") and not chapter.get("file") for chapter in chapters)


def chapter_text(path: Path, chapter_id: int) -> str | None:
    """Chữ của một chương chỉ-chữ (`texts/<mã>.txt`), hay None khi chương không có chữ."""
    return _chapter_text(path, _chapter(manifest(path), chapter_id))


def _chapter_text(path: Path, chapter: dict[str, Any] | None) -> str | None:
    file = _file(path, chapter.get("text")) if chapter else None
    return file.read_text(encoding="utf-8") if file else None


def script(path: Path, chapter_id: int, *, strict: bool = False) -> Any | None:
    """Chữ đọc theo của một chương, đã qua lớp sửa (tên người nói, tên chương). `strict`: như `_file`."""
    return _script(path, _chapter(manifest(path), chapter_id), book_edits.load(path), lambda: raw_cast(path), strict=strict)


def _script(path: Path, chapter: dict[str, Any] | None, edits: dict[str, Any], cast: Callable[[], Any], *,
            strict: bool = False) -> Any | None:
    """`script` với mục chương của book.json, lớp sửa và dàn nhân vật gốc (`cast()`, chỉ đọc khi cần) đã có sẵn - `search_texts`
    đọc chúng một lần cho cả lô."""
    file = _file(path, chapter.get("script"), strict=strict) if chapter else None
    if not file:
        return None
    result = json.loads(file.read_text(encoding="utf-8"))
    if book_edits.is_empty(edits) or not isinstance(result, dict):
        return result
    return book_edits.apply_script(result, cast(), edits, chapter)


def search_texts(path: Path, chapter_ids: Iterable[int], text_ids: Container[int]) -> Iterator[tuple[int, list[dict[str, Any]] | str | None]]:
    """Ô "Tìm trong sách" (server `get_search_texts`): chữ của nhiều chương, book.json + lớp sửa đọc MỘT lần. Chương trong `text_ids` (giao
    diện coi là chỉ-có-chữ) cho chữ thô như `chapter_text` - giao diện tự chia đoạn như màn đọc (textScript.ts); chương khác cho các câu của
    `script` (`store.search_segments`), cùng chỉ số câu với màn đọc. Chương không đọc được: None. Lần lượt, theo thứ tự xin."""
    book = manifest(path)
    chapters: dict[Any, dict[str, Any]] = {}
    for chapter in book.get("chapters") or []:
        if isinstance(chapter, dict):
            chapters.setdefault(chapter.get("id"), chapter)  # như `_chapter`: mục đầu tiên mang mã ấy
    edits = book_edits.load(path)
    cast = functools.cache(lambda: raw_cast(path))
    for chapter_id in chapter_ids:
        chapter = chapters.get(chapter_id)
        found: list[dict[str, Any]] | str | None
        try:
            found = (_chapter_text(path, chapter) if chapter_id in text_ids
                     else store.search_segments(_script(path, chapter, edits, cast)))
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            found = None  # file hỏng / không đọc được: chương ấy báo hỏng, cả lô vẫn đi tiếp
        yield chapter_id, found


def raw_cast(path: Path) -> Any:
    """`cast.json` của lớp sách, chưa qua lớp sửa."""
    file = _file(path, manifest(path).get("cast") or "cast.json")
    if file:
        return json.loads(file.read_text(encoding="utf-8"))
    return {"narrator": {"voice": "", "lines": 0, "seconds": 0, "chapterVoices": [], "exceptChapters": [], "voiceLines": 0, "voiceSeconds": 0},
            "characters": [], "extras": []}  # sách chỉ-chữ: chưa phân vai


def cast(path: Path) -> Any:
    """Dàn nhân vật như người nghe thấy (tên đã đổi, chương đầu theo tên chương mới)."""
    try:
        result = raw_cast(path)
    except (ValueError, OSError):
        return {"error": "cast_invalid"}
    if not valid_cast(result):
        return {"error": "cast_invalid"}
    edits = book_edits.load(path)
    if not (book_edits.is_empty(edits) or not isinstance(result, dict)):
        result = book_edits.apply_cast(result, edits, manifest(path))
    return humanize.label_cast_voices(result)


def listen(path: Path, book_id: str, state: dict[str, Any], *, with_chapters: bool = True) -> dict[str, Any]:
    """Cùng hình dạng với `listen_view.book` của một dự án - giao diện Nghe không phân biệt hai loại."""
    book = edited_manifest(path)
    edits = book_edits.load(Path(path))
    remote = _remote(path)
    items = []
    for chapter in book.get("chapters") or []:
        if not isinstance(chapter, dict):
            continue
        # Sách của máy tính khác: chương máy kia có là nghe được - file tải về lúc bấm nghe. Chương file sách có mà trên đĩa mất / 0 byte:
        # không nghe được, nhưng cũng không phải "file sách chỉ có các chương đã làm" (`lost` - soát a28 lỗi 9).
        promised = bool(chapter.get("available"))
        available = promised and (remote or _present(path, chapter.get("file")))
        lost = (promised and not available) or bool(chapter.get("text") and not remote and not _present(path, chapter["text"]))
        # Dấu QA không bao giờ thành tên phụ người nghe thấy (xem listen_view._chapters).
        subtitle = chapter.get("subtitle") or ""
        items.append({
            "id": chapter.get("id"),
            "index": chapter.get("index"),
            "volumeId": chapter.get("volumeId"),
            "title": chapter.get("title") or "",
            "subtitle": subtitle,
            "fullTitle": chapter.get("fullTitle") or chapter.get("title") or "",
            "duration": round(float(chapter.get("duration") or 0), 1) if available else 0.0,
            "available": available,
            "part": chapter.get("part") if isinstance(chapter.get("part"), int) else None,
            # Chương chỉ có chữ: đọc được, chưa nghe được ("state" của book.json; chương cũ không có trường này).
            "state": TEXT_STATE if chapter.get("text") and not available else None,
            # Dòng người nghe bỏ khỏi phần đọc (lớp sửa `skip`): màn đọc và đọc to bỏ qua chúng; chữ của sách không đổi.
            **({"skip": list(chapter["skip"])} if chapter.get("skip") else {}),
            **({"lost": True} if lost else {}),
        })
    available = [chapter for chapter in items if chapter["available"]]
    lost_count = sum(1 for chapter in items if chapter.get("lost"))
    complete = bool(book.get("complete")) and all(chapter["available"] or chapter.get("lost") for chapter in items)
    state = {key: value for key, value in state.items() if key not in HEAVY_KEYS}
    result: dict[str, Any] = {
        "format": FORMAT,
        "id": book_id,
        "title": str(book.get("title") or Path(path).name),
        "author": str(book.get("author") or ""),  # tác giả trong file sách (EPUB / DOCX / PDF) - sách chỉ-chữ có, sách nói thường không
        "narrator": str(book.get("narrator") or ""),
        "duration": round(sum(chapter["duration"] for chapter in available), 1),
        "chaptersTotal": max(int(book.get("chaptersTotal") or 0), len(items)),
        "chaptersAvailable": len(available),
        "complete": complete,
        # Chương có trong sách mà mất file trên máy này: thêm lại file gốc để chép bù (sách chữ: EPUB / DOCX / TXT…).
        "missingFiles": lost_count,
        # Giai đoạn của cả cuốn: "text" = chỉ có chữ (chưa chương nào có audio); None = như mọi sách nghe được.
        "stage": TEXT_STATE if text_book(book) else None,
        "producing": False,
        "paused": False,
        "imported": True,
        "remote": _remote_view(Path(path)) if remote else None,
        "updatedAt": max((Path(path) / MANIFEST).stat().st_mtime, book_edits.stamp(Path(path))[0] / 1e9),
        # Lúc sách vào thư viện ("Mới thêm"): Windows ghi st_ctime là lúc tạo file; nơi khác là lần đổi gần nhất - vẫn không sớm hơn thật.
        "addedAt": (Path(path) / MANIFEST).stat().st_ctime,
        "state": state,
        "progress": (text_book_progress(state, items) if text_book(book) else book_progress(state, available, complete=complete)),
        "cover": book_edits.cover_view(Path(path), book_id),
        # Liên kết bộ truyện ("Làm tiếp cuốn này") của cuốn máy khác: giữ nguyên qua máy nhận, đổi mã gốc sang mã trong thư viện này.
        "series": _series_view(Path(path), book),
        # Số thay đổi của người nghe trên cuốn này (lớp sửa): giao diện ghi "N thay đổi" và mời lưu thành file. `wishes`: trong
        # số ấy, bao nhiêu là ý muốn chờ Studio (book_wishes.py) - chưa áp vào audio.
        "edits": book_edits.count(edits),
        # Trong số ấy, phần chưa nằm trong file nào (nút "Lưu (N thay đổi)"): sửa có sẵn trong file vừa nhập không tính (soát a70).
        "unsaved": book_edits.unsaved(Path(path), edits),
        "wishes": book_edits.count_wishes(edits),
        "projectFile": project_file(Path(path)),
        "lastChapterTitle": next((chapter["fullTitle"] for chapter in items
                                  if chapter["id"] == (state.get("last") or {}).get("chapterId")), ""),
        # Cả bộ trong một file (bookfile.pack_series): các phần theo thứ tự; sách một phần thì rỗng.
        "parts": _parts(book),
    }
    from .. import book_metadata
    result.update(book_metadata.present(book))
    result["volumes"] = book_volumes.group(items, book_volumes.volumes_of(book))
    for volume in result["volumes"]:
        if volume.get("cover"):
            volume["cover"] = {**volume["cover"], "url": f"/media/books/{book_id}/volumes/{volume['id']}/cover?v={volume['cover'].get('version', 0)}"}
    if with_chapters:
        result["chapters"] = items
    return result


def _series_view(path: Path, book: dict[str, Any]) -> dict[str, Any] | None:
    """`series` {root, part} của book.json (máy nguồn gửi: sync.book_manifest), với `root` là mã cuốn gốc TRONG THƯ VIỆN NÀY: cuốn ảo
    của chính cuốn gốc nếu đã dựng (`remote_books.local_book`), không thì mã của máy kia kèm tên máy (không bao giờ lẫn vào mã cục bộ).
    Nhờ vậy đổi tên một phần không làm mất nhóm - giao diện không phải đoán chuỗi từ hậu tố "Phần N" (soát a97 V2)."""
    from .library import book_id
    from .remote_books import REMOTE_FOLDER, local_book, remote_of

    raw = book.get("series")
    if not (isinstance(raw, dict) and isinstance(raw.get("root"), str) and raw["root"]
            and isinstance(raw.get("part"), int) and not isinstance(raw["part"], bool)):
        return None
    remote = remote_of(book)
    root = raw["root"]
    if remote is not None:
        shelf = path.parent.parent
        found = local_book(shelf.parent, remote["computer"], root) if shelf.name == REMOTE_FOLDER else None
        root = book_id(found) if found is not None else f"{remote['computer']}:{root}"
    return {"root": root, "part": raw["part"]}


def _parts(book: dict[str, Any]) -> list[dict[str, Any]]:
    """Mục `parts` của book.json, chỉ giữ những gì giao diện dùng (số phần, tên, mã chương đầu/cuối, thời lượng, người đọc)."""
    out = []
    for part in book.get("parts") or []:
        span = part.get("chapters") if isinstance(part, dict) else None
        if not isinstance(span, list) or len(span) != 2 or not isinstance(part.get("part"), int):
            continue
        out.append({"part": part["part"], "title": str(part.get("title") or ""), "chapters": span,
                    "duration": float(part.get("duration") or 0), "narrator": str(part.get("narrator") or "")})
    return out


def _remote_view(path: Path) -> dict[str, Any]:
    from .remote_books import computer_kind, computer_name, missing, remote_of

    book = manifest(path)
    # `device`: máy đã ghép giữ cuốn này - "Phát trên <máy ấy>" chỉ hiện với đúng máy phát được nó. `downloaded`: đủ mọi file để nghe khi
    # máy kia tắt (audio, chữ đọc theo, nhạc - như "Tải về máy" đếm) - Thư viện ghi "Đã tải" (soát a27 lỗi 8).
    # `book`: mã cuốn ở máy kia khi nó là dự án Studio ở máy ấy (`studio` của sync.book_manifest), `kind`: máy ấy là máy tính hay điện
    # thoại - "Mở Studio" của máy tính ấy ngay tại cuốn này (peer_studio.py).
    remote = remote_of(book) or {}
    return {"computer": computer_name(book), "device": remote.get("computer", ""), "book": remote.get("book", "") if book.get("studio") else "",
            "kind": computer_kind(book), "downloaded": not missing(path, book)}


def _folder_name(title: str, key: str) -> str:
    """Tên thư mục đọc được trong Explorer: tên sách (bỏ ký tự Windows cấm) + 8 ký tự đầu của khoá nội dung."""
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", title or "").strip(" .")
    clean = " ".join(clean.split())[:60].rstrip(" .") or "Sách"
    return f"{clean} ({key.removeprefix('f-')[:8]})"


def _write_cover_meta(target: Path, book: dict[str, Any]) -> None:
    """Màu và cỡ bìa đi trong `book.json`; `covers.cover_meta` đọc chúng từ `cover.json` như ở dự án."""
    cover = book.get("cover")
    if isinstance(cover, dict) and (target / covers.COVER_FILE).is_file():
        meta = covers.stored_meta(cover)  # màu trong file của người khác chỉ nhận dạng #rrggbb, không thành CSS tuỳ ý
        atomic_write_bytes(target / covers.META_FILE, json.dumps(meta).encode("utf-8"))


def same_book(prints: dict[str, dict[str, Any]], theirs: dict[str, dict[str, Any]]) -> bool:
    """Hai bộ mã băm là cùng một cuốn? Audio: chung một chương là cùng một lần sản xuất. Chữ: hai cuốn có thể chung một chương
    ngắn ("Lời nói đầu") mà là hai cuốn khác nhau, nên cuốn chỉ-chữ phải trùng cả bộ chữ."""
    wanted = _prints_by_file(prints)
    return wanted == _prints_by_file(theirs) if is_text_identity(prints) else bool(wanted & _prints_by_file(theirs))


def find_imported(prints: dict[str, dict[str, Any]], library_root: Path) -> Path | None:
    """Cuốn trong thư viện cùng nội dung với `prints` (như `import_opened` sẽ thấy), không có thì None - "Thêm sách từ file…" hỏi
    người dùng ngay ở bước xem trước."""
    return next((folder for folder in folders(library_root) if same_book(prints, chapter_prints(manifest(folder)))), None)


def _free_folder(parent: Path, name: str) -> str:
    """`name`, hay "name 2", "name 3"… - tên chưa có trong `parent` (bản riêng của một cuốn đã có)."""
    candidate, number = name, 2
    while (parent / candidate).exists():
        candidate, number = f"{name} {number}", number + 1
    return candidate


def import_file(source: Path, library_root: Path, projects: Iterable[Path],
                fingerprints: Fingerprints, report: dict[str, Any] | None = None, *, separate: bool = False, allow_older: bool = False,
                refresh_base: bool = True) -> tuple[Path, str]:
    """Nhập một file `.abook` (hay `.abookproj` mà máy chỉ nhập như một cuốn sách - xem `import_opened`). File hỏng, bị sửa hay
    không phải sách: `bookfile.BookFileError` / `projectfile.ProjectFileError`.
    `refresh_base=False` chỉ giữ lớp nền của chữ nhập lại từ EPUB/TXT; gói có audio luôn so và cập nhật lớp nền."""
    from . import bookfile, projectfile

    opened = (projectfile.ProjectFile(Path(source)) if str(source).lower().endswith(projectfile.EXTENSION)
              else bookfile.BookFile(Path(source)))
    with opened:
        return import_opened(opened, library_root, projects, fingerprints, report, separate=separate, allow_older=allow_older, refresh_base=refresh_base)


_IMPORTING_GUARD = threading.Lock()
_IMPORTING: dict[str, threading.Lock] = {}


def import_opened(opened: Any, library_root: Path, projects: Iterable[Path], fingerprints: Fingerprints,
                  report: dict[str, Any] | None = None, *, separate: bool = False, allow_older: bool = False,
                  refresh_base: bool = True) -> tuple[Path, str]:
    """Nhập một file đã mở, MỘT lần cho mỗi cuốn: mở cùng file hai lần liền (đúp chuột hai lần, hai bản gửi cùng lúc) thì lượt sau chờ lượt
    trước xong rồi thấy cuốn đã có ("existing") thay vì tranh nhau cùng một thư mục (`_import_opened` nói rõ các kết quả)."""
    if getattr(opened, "book", True) is None:  # file dự án đang làm dở: chưa có chương nào xong thì chưa có gì để nghe
        from .projectfile import ProjectFileError

        raise ProjectFileError("Dự án chưa có chương nghe được — bạn mở bằng ABook Studio.")
    with _IMPORTING_GUARD:
        lock = _IMPORTING.setdefault(f"{Path(library_root).expanduser()}|{opened.content_key}", threading.Lock())
    with lock:
        return _import_opened(opened, library_root, projects, fingerprints, report, separate=separate, allow_older=allow_older, refresh_base=refresh_base)


def _import_opened(opened: Any, library_root: Path, projects: Iterable[Path], fingerprints: Fingerprints,
                   report: dict[str, Any] | None = None, *, separate: bool = False, allow_older: bool = False,
                   refresh_base: bool = True) -> tuple[Path, str]:
    """Nhập một file đã mở (`bookfile.BookFile` hay `projectfile.ProjectFile`: cùng giao diện - chapter_prints, edits,
    extract...). Trả (thư mục cuốn trong thư viện, cách): "project" - file do chính máy này xuất, mở
    dự án ấy; "existing" - đã nhập rồi, bản đã có đủ chương bằng hoặc hơn; "updated" - đã nhập rồi, bản mới nhiều
    chương hơn nên thay tại chỗ; "new" - cuốn mới.

    File phiên bản 4 mang lớp sửa của người nghe (book_edits.py): cuốn đã nhập thì phần sửa được HỢP với phần sửa trên máy
    (máy này thắng, không bị xoá); cuốn là dự án của chính máy này thì phần sửa được cất chờ người dùng đồng ý áp vào dự án
    (`book_edits.fold`). `report` (nếu có) nhận {"edits": số thay đổi trong file, "merge": báo cáo hợp, "brokenMusic": số bài nhạc nền hỏng đã bỏ}. `separate`: người dùng
    chọn "Thêm bản riêng" dù cuốn đã có - không tìm cuốn trùng, luôn là cuốn mới ở thư mục riêng."""
    report = report if report is not None else {}
    prints = opened.chapter_prints
    report["edits"] = book_edits.count(opened.edits)
    # File cả bộ chung chương với nhiều dự án (mỗi phần một dự án): mở phần đầu của bộ.
    mine = [] if separate else [project for project in projects if fingerprints.shares_a_chapter(project, prints)]
    if mine:
        project = Path(min(mine, key=continuation.part_number))
        if report["edits"]:
            book_edits.stash_incoming(project, opened.edits, opened.edits_cover(), opened.copy_member)
        return project, "project"
    imported = Path(library_root).expanduser() / IMPORTED_FOLDER
    for existing in [] if separate else folders(library_root):
        current = manifest(existing)
        theirs = chapter_prints(current)
        same_source = bool(opened.book.get("sourceFingerprint")) and opened.book.get("sourceFingerprint") == current.get("sourceFingerprint")
        if same_source or same_book(prints, theirs):
            from .audio_revision import import_state
            disposition = import_state(theirs, prints, current.get("audioUpdatedAt") or (current.get("package") or {}).get("createdAt", ""),
                                       opened.book.get("audioUpdatedAt") or (opened.book.get("package") or {}).get("createdAt", ""))
            if disposition in {"older", "conflict"} and not allow_older:
                return existing, disposition
            # Cuốn đã nhập từ file `.abook`, nay gặp file `.abookproj` của nó: nhập lại để cuốn mang phần xưởng (project.json).
            gains_workshop = hasattr(opened, "workshop") and not (existing / PROJECT_MARKER).is_file()
            # Cuốn trên máy mất / hỏng file mà file này đủ chương: giải nén lại tại chỗ (phần sửa của người nghe được giữ) - mở lại đúng file
            # sách là cách sửa (soát a28 lỗi 9: trước đây "đã có trong thư viện" và chương mất file mất luôn).
            repair = len(prints) >= len(theirs) and not _remote(existing) and bool(damaged_files(existing))
            from .bookfile import base_layer
            # Only generated text imports may retain the old base. Audio equality identifies a book,
            # not its cover, metadata, cast, scripts or music.
            refresh = refresh_base or any(name.startswith("chapters/") for name in prints)
            changed = refresh and base_layer(current, book_edits.load(existing)) != base_layer(opened.book, opened.edits)
            if not repair and disposition == "existing" and not gains_workshop and not changed:
                if report["edits"]:
                    report["merge"] = book_edits.adopt(existing, opened.edits, opened.edits_cover(), opened.copy_member)
                elif not book_edits.is_empty(local := book_edits.load(existing)):
                    # File không mang thay đổi nào, nhưng cuốn trên máy có: báo "giữ nguyên N thay đổi" cho người dùng.
                    report["merge"] = book_edits.merge(local, book_edits.empty())[1]
                _note_other_title(opened, existing, report)
                return existing, "existing"
            target = opened.extract(imported, existing.name)
            report["merge"] = opened.last_merge
            _note_broken_music(opened, report)
            _write_cover_meta(target, opened.book)
            return target.resolve(), "repaired" if repair and len(prints) == len(theirs) else "updated"
    name = _folder_name(str(opened.book.get("title") or ""), opened.content_key)
    target = opened.extract(imported, _free_folder(imported, name) if separate else name)
    _note_broken_music(opened, report)
    _write_cover_meta(target, opened.book)
    book_edits.mark_saved(target)  # phần sửa có sẵn trong file không phải "thay đổi chưa lưu"
    return target.resolve(), "new"


def _note_other_title(opened: Any, existing: Path, report: dict[str, Any]) -> None:
    """Cuốn đã có giữ nguyên tên: file mới cùng âm thanh mà mang TÊN KHÁC thì `report["otherTitle"]` = tên trong file - người dùng được báo
    tên ấy không được lấy (họ đổi tên trong Sửa sách nếu muốn), thay vì thấy "đã có" mà không hiểu vì sao tên không đổi."""
    theirs = str(opened.book.get("title") or "").strip()
    mine = str(edited_manifest(existing).get("title") or "").strip()
    if theirs and theirs != mine:
        report["otherTitle"] = theirs


def _note_broken_music(opened: Any, report: dict[str, Any]) -> None:
    """Bài nhạc nền hỏng mà `extract` đã bỏ (`bookfile.BookFile.broken_music`; file dự án không có) -> `report["brokenMusic"]`."""
    if broken := len(getattr(opened, "broken_music", ())):
        report["brokenMusic"] = broken
