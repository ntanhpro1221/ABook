"""Sách trên máy tính KHÁC - mạng trạm, bước 3: máy tính nghe thẳng thư viện của máy tính khác (chủ sách 27-09).

Máy này ghép với cổng đồng bộ của máy kia bằng đúng mã 6 số điện thoại dùng (`sync.Devices.pair`), rồi thấy thư viện của
máy kia như những cuốn "đã nhập" ảo: `<thư viện>/Trên máy khác/<máy>/<sách>/book.json` là manifest máy kia phục vụ cho
điện thoại (`sync.manifest`) kèm mục `package.remote`. File - chương, văn bản đọc theo, nhân vật, câu mẫu - được tải từ máy
kia LẦN ĐẦU có người mở tới rồi giữ lại (`fetch`), hay cả cuốn một lượt khi người dùng bấm "Tải về máy" (`Downloads`). Nhờ
vậy mọi thứ phía Nghe đã làm cho sách nhập từ file (chương, đọc theo, hồ sơ nghe, hẹn giờ) dùng nguyên được, và phần
đã tải vẫn nghe được khi máy kia đã tắt.

Cuốn của một MÁY TÍNH đã ghép sửa được ở máy này như cuốn điện thoại tải từ máy tính: lớp sửa (book_edits.py) nằm trong thư mục
cuốn ảo, rồi gửi về máy kia đúng đường điện thoại gửi (`send_edits` -> sync.py `receive_edits` -> edits_inbox.py). Ngoài việc ghép,
chỗ nghe và phần sửa ấy, máy này không ghi gì lên máy kia; mã thiết bị máy kia cấp nằm trong `computers.json` cạnh tuỳ chọn
của app (dữ liệu cá nhân - không đồng bộ, không đưa lên đâu), cùng vân tay chứng chỉ TLS của máy kia (tls.py): lúc ghép máy này
nhận chứng chỉ của máy kia và ghi vân tay lại; từ đó mọi yêu cầu chỉ nhận ĐÚNG chứng chỉ ấy. Vân tay đổi là lỗi bảo ghép lại.

Không chung Wi-Fi thì đi Bluetooth (webui/bluetooth.py `Gateway`): máy ghép bằng địa chỉ Bluetooth ("bt:AA:BB:...") hay có trường `bt`
(máy kia báo lúc ghép Wi-Fi) thì gốc https là cổng cục bộ của đường hầm; Wi-Fi trước, hỏng thì Bluetooth (route.py, như Route.kt
của điện thoại). Đổi host sang 127.0.0.1 không làm lỏng gì: TLS đi nguyên vẹn qua đường hầm và vân tay ghim vẫn kiểm.
"""
from __future__ import annotations

import hashlib
import http.client
import ipaddress
import json
import re
import secrets
import shutil
import socket
import ssl
import threading
import time
import zipfile
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FuturesTimeout
from pathlib import Path
from typing import Any, Callable, Iterator, NamedTuple
from urllib.parse import quote

from ..io_utils import _replace_with_retry, atomic_write_bytes, atomic_write_json
from . import bluetooth, book_edits, covers, route, tls, peer_addresses, peer_routing
from .peer_endpoints import RELEASE, DEBUG

REMOTE_FOLDER = "Trên máy khác"
MANIFEST = "book.json"
TIMEOUT = 4
FILE_TIMEOUT = 60
PAIR_BLUETOOTH_TIMEOUT = 45  # ghép qua Bluetooth: tra SDP + nối RFCOMM + bắt tay TLS, người dùng đang chờ ở một yêu cầu riêng
REVOKE_TIMEOUT = 3  # báo thôi ghép ở nền: máy kia tắt thì thôi, lần hỏi thư viện sau báo lại
LIBRARY_PORT = RELEASE["port"]
_COMPUTERS: "Computers | None" = None
_ROUTE_POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="peer-discovery")
_ROUTES = peer_routing.Resolver()


class RemoteError(Exception):
    """Máy kia không trả lời hay từ chối - thông điệp đọc được cho người dùng. `status`: mã HTTP khi máy kia trả lỗi (404: máy
    kia không có file ấy), None khi không tới được máy kia."""

    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


# ---- ghép gắn với chứng chỉ (soát bảo mật 12-11) ----------------------------------------------------------------------------
# Mã 6 số một mình không nói gì về chứng chỉ: máy chen giữa trong Wi-Fi nhận mã rồi chuyển sang máy thật. Nên mã chỉ được gửi tới
# đúng chứng chỉ của máy đang hiện mã: hoặc "chuỗi ghép" (mã + ĐỦ vân tay SHA-256) dán từ máy kia, hoặc - nhập mã tay - người dùng
# so "mã nhận máy" (4 nhóm đầu vân tay, 64 bit) máy này thấy với mã hiện trên máy kia rồi bấm "Đúng, ghép". Không dùng HMAC(mã, vân
# tay): một triệu khả năng, bẻ offline được. Chữ chung với Android / Qt / web: ui_strings/vi.json (`pair_fingerprint_*`).
SHORT_GROUPS = 4
PAIR_CONFIRM = "Bạn so mã nhận máy với mã trên máy kia rồi bấm “Đúng, ghép”."
PAIR_MISMATCH = "Chứng chỉ máy kia không khớp chuỗi ghép nên chưa gửi mã — có thể bị chen mạng. Bạn kiểm tra địa chỉ rồi thử lại."
_PAIRING = re.compile(r"([0-9]{6})([0-9a-f]{64})")
_FINGERPRINT = re.compile(r"[0-9a-f]{64}")


class PairConfirm(RemoteError):
    """Nhập mã tay: chưa gửi mã - người dùng phải so `short_fingerprint(fingerprint)` với máy kia trước."""

    def __init__(self, fingerprint: str) -> None:
        super().__init__(PAIR_CONFIRM, status=409)
        self.fingerprint = fingerprint


def short_fingerprint(fingerprint: str) -> str:
    """4 nhóm đầu của vân tay, nhóm 4 ký tự hoa - "3FA2 9C01 77DE B410" (Kotlin: Pin.short)."""
    return tls.display(str(fingerprint or "")[: 4 * SHORT_GROUPS])


def pairing_string(code: str, fingerprint: str) -> str:
    """Chuỗi ghép máy hiện cạnh mã: mã 6 số + đủ vân tay (Kotlin: Pin.pairingString)."""
    return f"{code}-{str(fingerprint).upper()}"


def parse_pairing(text: str) -> tuple[str, str | None]:
    """(mã 6 số, vân tay hay None) từ thứ người dùng gõ / dán: chuỗi ghép thì có vân tay; mã trơn ("482 913") thì không."""
    compact = re.sub(r"[\s-]", "", text or "").lower()
    found = _PAIRING.fullmatch(compact)
    if found:
        return found.group(1), found.group(2)
    return (compact if re.fullmatch(r"[0-9]{6}", compact) else ""), None


def _probe(endpoint: Endpoint, timeout: float) -> str:
    """Vân tay chứng chỉ máy ở `endpoint` - chỉ bắt tay TLS, không gửi byte HTTP nào (mã ghép không rời máy này)."""
    try:
        connection = _connect(endpoint, timeout)
    except (OSError, http.client.HTTPException) as error:
        raise RemoteError(_unreachable(endpoint, error)) from error
    try:
        return connection.peer_fingerprint
    finally:
        connection.close()


def configure(computers: "Computers | None") -> None:
    """App gọi lúc dựng: `packages` hỏi module này khi cần tải một file của sách trên máy khác."""
    global _COMPUTERS
    _COMPUTERS = computers


def _folder(name: str, key: str) -> str:
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", name or "").strip(" .")
    clean = " ".join(clean.split())[:50].rstrip(" .") or "Máy tính"
    return f"{clean} ({key[:8]})"


def broken_note(kept: str | None) -> str:
    """Một dòng cho người dùng khi danh sách máy đã ghép hỏng và được làm lại (`Computers.broken`: tên bản hỏng giữ bên cạnh)."""
    return (f"Danh sách máy ghép bị hỏng; đã giữ bản cũ ({kept}) — bạn ghép lại các máy."
            if kept else "")


class Computers:
    """Máy tính khác đã ghép: địa chỉ, tên, mã thiết bị máy kia cấp, lần thấy cuối."""

    READ_ATTEMPTS = 12  # như io_utils._replace_with_retry: ~0,6 giây cho lúc tiến trình khác đang đổi tên đè lên file
    READ_RETRY_SECONDS = 0.05

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()
        self._revoking = threading.Lock()  # một lượt báo thôi ghép mỗi lúc
        self.broken: str | None = None  # tên bản hỏng đã giữ lại (`broken_note`), None = không có gì hỏng
        self._refreshing: dict[str, int] = {}

    def _read(self) -> dict[str, Any]:
        """Chưa có file = chưa ghép máy nào. Đọc không được (Windows: đang có người đổi tên đè lên file) thì thử lại một thoáng rồi
        nâng lỗi - KHÔNG coi là rỗng, vì lần ghi kế tiếp sẽ xoá sạch danh sách. File hỏng (ghi dở, không phải JSON) thì giữ nó sang
        bên (`computers.json.hong-<lúc>`) trước khi làm lại từ đầu, và báo người dùng (`broken`)."""
        for attempt in range(self.READ_ATTEMPTS):
            try:
                raw = self.path.read_bytes()
                break
            except FileNotFoundError:
                return {"computers": {}}
            except OSError:
                if attempt == self.READ_ATTEMPTS - 1:
                    raise
                time.sleep(self.READ_RETRY_SECONDS)
        try:
            data = json.loads(raw.decode("utf-8"))
        except ValueError:
            data = None
        if isinstance(data, dict) and isinstance(data.get("computers"), dict):
            changed = False
            damaged = False
            for key, entry in list(data["computers"].items()):
                if not isinstance(entry, dict):
                    del data["computers"][key]
                    changed = damaged = True
                    continue
                normalized = peer_addresses.normalize(entry)
                changed = normalized or changed
                damaged = normalized or damaged
                if normalized and not peer_addresses.ordered(entry) and not _bluetooth_of(entry):
                    del data["computers"][key]
                    changed = damaged = True
            if damaged:
                kept = self.path.with_name(f"{self.path.name}.hong-{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(4)}")
                atomic_write_bytes(kept, raw)
                self.broken = kept.name
            if changed:
                self._write(data)
            return data
        kept = self.path.with_name(f"{self.path.name}.hong-{time.strftime('%Y%m%d-%H%M%S')}")
        _replace_with_retry(self.path, kept)
        self.broken = kept.name
        return {"computers": {}}

    def _write(self, data: dict[str, Any]) -> None:
        atomic_write_json(self.path, data)

    def get(self, computer: str) -> dict[str, Any] | None:
        with self._lock:
            entry = self._read()["computers"].get(computer)
        return {"id": computer, **entry} if isinstance(entry, dict) else None

    def list(self) -> list[dict[str, Any]]:
        """Cho giao diện: không bao giờ kèm mã thiết bị."""
        with self._lock:
            entries = self._read()["computers"]
            refreshing = set(self._refreshing)
        return [{"id": key, **{field: value for field, value in entry.items() if field != "token"},
                 **({"refreshing": True} if key in refreshing else {}),
                 **({"waking": now} if (now := waking(key)) else {})}
                for key, entry in sorted(entries.items(), key=lambda item: str(item[1].get("name", "")).casefold())]

    def own_id(self) -> str:
        """Mã của CHÍNH máy này, gửi lúc ghép (sync.py `Devices.pair` `ident`): máy kia nhận ra cùng máy ghép lại thì thay dòng cũ."""
        with self._lock:
            data = self._read()
            if not re.fullmatch(r"[0-9a-f]{16}", str(data.get("self") or "")):
                data["self"] = secrets.token_hex(8)
                self._write(data)
            return str(data["self"])

    def note(self, computer: str, **fields: Any) -> None:
        with self._lock:
            data = self._read()
            if computer in data["computers"]:
                entry = data["computers"][computer]
                entry.update(fields)
                # Explicit address changes must update routing history too.
                # Empty history remains authoritative at the read boundary.
                if "host" in fields or "port" in fields:
                    host = entry.get("host")
                    target = (peer_addresses.discovery_endpoint(host, entry.get("port"), advertised=False)
                              if isinstance(host, str) else None)
                    if target:
                        history = peer_addresses.records(entry.get("addresses"))
                        entry["addresses"] = ([next((item for item in history if item["address"] == target),
                                                     {"address": target, "lastSuccess": 0})]
                                              + [item for item in history if item["address"] != target])[:peer_addresses.LIMIT]
                self._write(data)

    def learn(self, computer: str, values: Any, seen: str, *, success: str = "") -> None:
        with self._lock:
            data = self._read()
            entry = data["computers"].get(computer)
            if entry is not None and peer_addresses.learn(entry, values, seen, success=success, at=time.time()):
                self._write(data)
                _ROUTES.invalidate((str(entry.get("fingerprint") or ""), computer))

    def pair(self, address: str, code: str, device_name: str, *, own_port: int | None = None,
             fingerprint: str | None = None) -> dict[str, Any]:
        """Ghép với máy ở `address` ("192.168.1.20" hay "192.168.1.20:47630"; "AA:BB:CC:DD:EE:FF" hay "bt:AA:BB:..." là địa chỉ
        Bluetooth của máy đã ghép trong Cài đặt Windows - không cần chung Wi-Fi) bằng mã 6 số đang hiện trên máy ấy.
        `own_port`: cổng đồng bộ của CHÍNH máy này - địa chỉ của máy này kèm cổng ấy là ghép với chính mình (thư viện nhân đôi).
        Mã chỉ được gửi tới chứng chỉ đã biết trước: `code` là chuỗi ghép (mang vân tay), hay `fingerprint` là vân tay người dùng vừa
        xác nhận. Không có cả hai: `PairConfirm` mang vân tay thấy được, mã chưa gửi."""
        digits, pinned = parse_pairing(code)
        chosen = str(fingerprint or "").strip().lower()
        expected = pinned or (chosen if _FINGERPRINT.fullmatch(chosen) else None)
        dev = (address or "").strip().lower().endswith("@dev")
        raw_address = (address or "").strip()[:-4] if dev else address
        by_bluetooth = bluetooth.normalize_address(re.sub(r"(?i)^\s*bt:", "", raw_address or ""))
        match = None if by_bluetooth or re.match(r"(?i)\s*bt:", address or "") else re.fullmatch(
            r"\s*\[?([A-Za-z0-9.\-:]+?)\]?(?::(\d{2,5}))?\s*", address or "")  # "bt:..." hỏng không phải tên máy
        if (not match and not by_bluetooth) or len(digits) != 6:
            raise RemoteError("Bạn nhập địa chỉ Wi-Fi hoặc Bluetooth và mã 6 số trên máy kia.")
        host, port = (f"bt:{by_bluetooth}", DEBUG["port"] if dev else LIBRARY_PORT) if by_bluetooth else (match.group(1), int(match.group(2) or LIBRARY_PORT))
        if not by_bluetooth and own_port is not None and port == own_port and is_own_host(host):
            raise RemoteError("Đây là địa chỉ của chính máy này - nhập địa chỉ máy kia")
        timeout = PAIR_BLUETOOTH_TIMEOUT if by_bluetooth else TIMEOUT
        target = by_bluetooth + ("@dev" if dev else "")
        probe = _tunnel(target, None) if by_bluetooth else Endpoint(host, port, None)
        shown = _probe(probe, timeout)
        if expected is None:
            raise PairConfirm(shown)  # nhập mã tay: người dùng so mã nhận máy trước, mã chưa rời máy này
        if shown != expected:
            raise RemoteError(PAIR_MISMATCH)
        # Mã đi trên kết nối GHIM đúng vân tay ấy: máy chen vào giữa lần dò và lần gửi cũng không nhận được mã.
        first = probe._replace(fingerprint=expected)
        reply, seen = _exchange(first, "POST", "/sync/v1/pair", "", {"code": digits, "fingerprint": expected, "device": device_name or "Máy tính", "id": self.own_id()},
                                timeout)
        try:
            reply_data = json.loads(reply.decode("utf-8"))
            token, name = str(reply_data["token"]), str(reply_data.get("name") or host)
            claimed = str(reply_data["fingerprint"]).lower()
        except (ValueError, KeyError) as error:
            raise RemoteError("Máy kia trả lời lạ - có phải ABook không?") from error
        if not seen or claimed != seen:
            raise RemoteError("Chứng chỉ không khớp nên chưa ghép — bạn thử lại; vẫn lỗi thì kiểm tra mạng.")
        with self._lock:
            data = self._read()
            # Ghép lại cùng một máy thì thay chỗ cũ: sách đã tải và chỗ nghe giữ nguyên. Máy được nhận ra bằng vân tay chứng chỉ
            # (đổi IP <-> tên .local <-> Tailscale vẫn là máy ấy: địa chỉ/mã mới ghi đè vào dòng cũ), rồi mới đến cùng địa chỉ.
            # Máy đã từng thôi ghép (cùng vân tay chứng chỉ, dù đổi địa chỉ) lấy lại mã cũ: mã sách ở máy này theo mã ấy, nên chỗ
            # nghe của các cuốn ấy hiện lại, không mất khi ghép lại.
            former = data.get("former", {}).pop(seen, None)
            key = (next((existing for existing, entry in data["computers"].items()
                         if str(entry.get("fingerprint") or "").lower() == seen), None)
                   or next((existing for existing, entry in data["computers"].items()
                            if entry.get("host") == host and int(entry.get("port") or 0) == port), None)
                   or former or secrets.token_hex(6))
            entry = {"name": name, "host": host, "port": port, "token": token, "fingerprint": seen,
                     "pairedAt": time.time(), "lastSeen": time.time(), "error": ""}
            previous = data["computers"].get(key, {})
            if str(previous.get("fingerprint") or "").lower() != seen:
                previous = {}
            entry["addresses"] = previous.get("addresses", [])
            peer_addresses.learn(entry, reply_data.get("addresses"), seen,
                                 success="" if by_bluetooth else peer_addresses.endpoint(host, port), at=time.time())
            # Đường Bluetooth dự phòng: máy kia báo trong lời đáp ghép (sync.py `routes`); không báo thì giữ cái đã biết.
            if known := (_routes_bluetooth(reply_data) or previous.get("bt") or ""):
                entry["bt"] = known
            # Tên Bluetooth điện thoại báo (khác tên máy ở Wi-Fi): để tự khớp với thiết bị đã ghép ở Windows.
            if known_name := (_bluetooth_name(reply_data) or previous.get("btName") or ""):
                entry["btName"] = known_name
            data["computers"][key] = entry
            self._write(data)
        return {"id": key, "name": name, "host": host, "port": port}

    def set_bluetooth(self, computer: str, address: str) -> None:
        """Người dùng chọn thiết bị Bluetooth của máy đã ghép qua Wi-Fi (`bluetooth.paired_devices`); "" bỏ chọn. Máy ghép bằng
        địa chỉ Bluetooth thì địa chỉ nằm sẵn ở host."""
        clean = bluetooth.normalize_address(address) if address else ""
        if address and not clean:
            raise RemoteError("Địa chỉ Bluetooth phải có dạng AA:BB:CC:DD:EE:FF")
        with self._lock:
            data = self._read()
            entry = data["computers"].get(computer)
            if not isinstance(entry, dict):
                raise RemoteError("Máy này không còn ghép")
            if str(entry.get("host") or "").startswith("bt:"):
                raise RemoteError("Máy này đã ghép qua Bluetooth rồi")
            old = bluetooth.normalize_address(str(entry.get("bt") or ""))
            if clean:
                entry["bt"] = clean
            else:
                entry.pop("bt", None)
            self._write(data)
        if old and old != clean:
            _release_bluetooth({"bt": old, "port": entry.get("port")}, data["computers"].values())

    def forget(self, computer: str, library_root: Path, *, discard: bool = False) -> None:
        """Thôi ghép: bỏ mã thiết bị và thư mục đệm của máy ấy (tải lại được khi ghép lại). Thư mục đệm mang cả phần sửa chưa gửi của
        người nghe: còn sửa mà `discard` = False thì từ chối (`UnsentEdits`), không đổi gì - gửi trước (`send_unsent`) hay chọn bỏ."""
        if not discard:
            refuse_if_unsent(library_root, computer)
        with self._lock:
            data = self._read()
            gone = data["computers"].pop(computer, None) or {}
            if gone.get("fingerprint"):
                data.setdefault("former", {})[str(gone["fingerprint"])] = computer
            # Máy kia thu hồi mã của máy này ở đó (`POST /sync/v1/unpair`): ghi lại trước, báo ở nền - máy kia đang tắt thì lần hỏi thư
            # viện sau (`refresh`) báo lại, tới khi nó nghe. Chỉ qua mạng: đường hầm Bluetooth của máy ấy đóng ngay dưới đây.
            if gone.get("token") and gone.get("fingerprint") and not str(gone.get("host") or "").startswith("bt:"):
                data.setdefault("revoke", []).append({key: gone[key] for key in ("host", "port", "fingerprint", "token", "addresses")})
            self._write(data)
        _release_bluetooth(gone, data["computers"].values())
        threading.Thread(target=self.revoke_pending, name="remote-unpair", daemon=True).start()
        root = Path(library_root).expanduser() / REMOTE_FOLDER
        for child in (root.iterdir() if root.is_dir() else []):
            if child.is_dir() and child.name.endswith(f"({computer[:8]})"):
                shutil.rmtree(child, ignore_errors=True)


    def revoke_pending(self) -> None:
        """Báo những máy đã thôi ghép mà chưa báo được (`forget`): máy ấy trả lời (kể cả "chưa ghép" - đã tự bỏ) thì xong; không
        trả lời thì giữ để lần sau."""
        with self._revoking:
            with self._lock:
                pending = list(self._read().get("revoke") or [])
            done = []
            for item in pending:
                peer_addresses.normalize(item)
                endpoint = _base(item)
                try:
                    _request(endpoint, "POST", "/sync/v1/unpair", str(item["token"]), {}, timeout=REVOKE_TIMEOUT)
                except RemoteError as error:
                    if error.status is None or error.status >= 500:
                        continue  # không tới được máy ấy: để lần sau
                done.append(item)
            if done:
                with self._lock:
                    data = self._read()
                    data["revoke"] = [item for item in data.get("revoke") or [] if item not in done]
                    if not data["revoke"]:
                        data.pop("revoke")
                    self._write(data)

    def has_pending_revokes(self) -> bool:
        with self._lock:
            return bool(self._read().get("revoke"))


class UnsentEdits(RemoteError):
    """Thôi ghép sẽ làm mất phần sửa chưa gửi về máy kia (nói số cuốn và số thay đổi)."""


def unsent_edits(library_root: Path, computer: str) -> list[dict[str, Any]]:
    """Phần sửa chưa gửi của các cuốn của máy `computer` trong thư mục đệm - thứ `Computers.forget` xoá cùng thư mục:
    [{package, title, changes}], ổn định theo tên thư mục. Cuốn không sửa gì thì không có mặt."""
    root = Path(library_root).expanduser() / REMOTE_FOLDER
    found = []
    for folder in sorted(root.iterdir()) if root.is_dir() else []:
        if not (folder.is_dir() and folder.name.endswith(f"({computer[:8]})")):
            continue
        for package, manifest in sorted(_manifests(folder), key=lambda item: item[0].name):
            edits = book_edits.load(package)
            changes = pending_changes(package, edits)
            if changes:
                # Tên người nghe THẤY (đã sửa), không phải tên gốc trong gói: hộp gỡ ghép nói cuốn nào sẽ mất phần sửa.
                title = book_edits.apply_manifest(manifest, edits).get("title")
                found.append({"package": package, "title": str(title or package.name), "changes": changes})
    return found


def cached_books(library_root: Path, computer: str) -> list[dict[str, Any]]:
    """Các cuốn ảo của máy `computer` trong thư mục đệm - thứ `Computers.forget` xoá: [{package, bytes}], `bytes` là phần đã tải về
    máy này (chương, chữ đọc theo, nhạc... - không tính book.json và bìa). Hộp thôi ghép nói số cuốn và dung lượng sẽ mất."""
    root = Path(library_root).expanduser() / REMOTE_FOLDER
    found = []
    for folder in sorted(root.iterdir()) if root.is_dir() else []:
        if not (folder.is_dir() and folder.name.endswith(f"({computer[:8]})")):
            continue
        for package, _manifest in sorted(_manifests(folder), key=lambda item: item[0].name):
            size = 0
            for file in package.rglob("*"):
                if file.is_file() and file.relative_to(package).as_posix() not in (MANIFEST, "cover.jpg", "cover.json"):
                    try:
                        size += file.stat().st_size
                    except OSError:
                        continue
            found.append({"package": package, "bytes": size})
    return found


def refuse_if_unsent(library_root: Path, computer: str) -> None:
    left = unsent_edits(library_root, computer)
    if left:
        raise UnsentEdits(f"Còn {sum(item['changes'] for item in left)} sửa đổi chưa gửi — bạn gửi hoặc chọn bỏ trước khi thôi ghép.")


def send_unsent(library_root: Path, computer: str) -> None:
    """Gửi hết phần sửa chưa gửi của máy `computer` về máy ấy trước khi thôi ghép (`send_edits` từng cuốn; lỗi dừng ngay, cuốn ấy và
    các cuốn sau giữ nguyên). Gửi xong mà vẫn còn sửa (vd sửa thêm giữa chừng) cũng là lỗi - không coi là xong khi còn thứ sẽ mất."""
    for item in unsent_edits(library_root, computer):
        send_edits(item["package"])
    refuse_if_unsent(library_root, computer)


def own_addresses() -> set[str]:
    """Địa chỉ của chính máy này: các địa chỉ LAN (`sync.local_addresses`) và vòng lặp."""
    from .sync import local_addresses

    return set(local_addresses()) | {"127.0.0.1"}


def own_ipv6_addresses() -> set[str]:
    """Địa chỉ IPv6 của chính máy này (dạng gọn, không vùng `%`)."""
    found: set[str] = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET6):
            found.add(str(ipaddress.ip_address(info[4][0].partition("%")[0])))
    except (OSError, ValueError):
        pass
    return found


def is_own_host(host: str) -> bool:
    """`host` (địa chỉ hay tên) là chính máy này: vòng lặp (127.x, ::1, ::ffff:127.x), địa chỉ LAN / IPv6 của máy, "localhost",
    tên máy hay "<tên máy>.local" (mDNS). Chỉ so với tên máy hệ điều hành báo - không tra DNS (chậm, và tên lạ không phải máy này)."""
    clean = host.strip().strip("[]").partition("%")[0].rstrip(".").lower()
    if not clean:
        return False
    name = socket.gethostname().lower()
    if clean in ("localhost", name, f"{name}.local"):
        return True
    try:
        address = ipaddress.ip_address(clean)
    except ValueError:
        return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    if address.is_loopback:
        return True
    return str(address) in own_addresses() or str(address) in own_ipv6_addresses()


def discover(*, timeout: float = 1.5, exclude_port: int | None = None, targets: list[str] | None = None,
             port: int | None = None) -> list[dict[str, Any]]:
    """Máy tính ABook khác trong cùng mạng: gửi đúng lời tìm điện thoại gửi (UDP broadcast - `sync.Discovery` của máy kia
    trả tên + cổng đồng bộ), gom trả lời trong `timeout` giây. Phát tới 255.255.255.255 và địa chỉ broadcast /24 của
    từng card mạng (Windows chỉ đẩy 255.255.255.255 ra một card). Bỏ chính máy này (địa chỉ của máy + cổng đồng bộ
    của máy). Máy kia phải đang bật kết nối - như điện thoại tìm nó."""
    from .sync import DISCOVERY_PORT, DISCOVERY_PROBE

    own = own_addresses()
    if targets is None:
        targets = ["255.255.255.255"] + sorted({address.rsplit(".", 1)[0] + ".255" for address in own
                                                if address.count(".") == 3 and not address.startswith("127.")})
    found: dict[tuple[str, int], dict[str, Any]] = {}
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        probe.settimeout(0.2)
        for target in targets:
            for discovery_port in ([port] if port is not None else [DISCOVERY_PORT, DEBUG["discoveryPort"]]):
                try:
                    probe.sendto(DISCOVERY_PROBE, (target, discovery_port))
                except OSError:
                    continue  # card mạng không có đường tới địa chỉ này
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                data, (host, _source_port) = probe.recvfrom(4096)
            except (TimeoutError, OSError):
                continue
            try:
                reply = json.loads(data.decode("utf-8"))
                raw_port = reply["port"]
            except (ValueError, KeyError, TypeError, OverflowError):
                continue
            if not isinstance(reply, dict) or reply.get("app") != "abook":
                continue
            # Broadcast discovery accepts the same numeric scopes as Android. Explicit
            # local targets remain available for loopback diagnostics/tests.
            address = peer_addresses.discovery_endpoint(host, raw_port, advertised=host not in targets)
            if address is None:
                continue
            _, sync_port = peer_addresses.split(address)
            if host in own and exclude_port is not None and sync_port == exclude_port:
                continue  # chính máy này trả lời
            # Điện thoại cũng trả lời khi bật "Cho máy khác nghe thư viện này" (LibraryServer.kt, cùng giao thức).
            found[(host, sync_port)] = {"name": str(reply.get("name") or host), "host": host, "port": sync_port,
                                        "fingerprint": str(reply.get("fingerprint") or "").lower(),
                                        "kind": "phone" if reply.get("kind") == "phone" else "computer",
                                        **({"btName": name} if (name := _bluetooth_name(reply)) else {})}
    finally:
        probe.close()
    if _COMPUTERS is not None:
        pending = []
        paired = _COMPUTERS.list()
        for candidate in list(found.values())[:peer_addresses.LIMIT]:
            for entry in paired:
                if not entry.get("fingerprint") or candidate["fingerprint"] != entry["fingerprint"].lower():
                    continue
                pending.append(_ROUTE_POOL.submit(_remember_discovered, _COMPUTERS, candidate, entry))
                break
        try:
            for done in as_completed(pending, timeout=3):
                try:
                    done.result()
                except Exception:
                    continue  # one malformed/unreachable responder cannot discard other peers
        except FuturesTimeout:
            pass
        finally:
            for job in pending:
                job.cancel()
    for candidate in found.values():
        candidate.pop("fingerprint", None)  # discovery claims are never shown as a pinned identity
    return sorted(found.values(), key=lambda item: (item["name"].casefold(), item["host"]))


def _remember_discovered(computers: Computers, candidate: dict[str, Any], entry: dict[str, Any]) -> None:
    """An unauthenticated discovery claim never authorizes a route; verify the actual certificate before storing it."""
    address = peer_addresses.valid(peer_addresses.endpoint(candidate["host"], candidate["port"]))
    if address is None:
        return
    try:
        connection = _dial(Endpoint(candidate["host"], candidate["port"], entry.get("fingerprint") or ""), route.PROBE_SECONDS)
    except (OSError, tls.PinError, ValueError, OverflowError):
        return
    try:
        address = peer_addresses.endpoint(candidate["host"], candidate["port"])
        computers.learn(entry["id"], [address], connection.peer_fingerprint, success=address)
    finally:
        connection.close()


class Endpoint(NamedTuple):
    """Một máy đã ghép: địa chỉ + vân tay chứng chỉ phải gặp. `fingerprint` None: chưa có (lần ghép đầu). Còn lại là đường đi
    (`_base`): `target` "host:cổng" của đường Wi-Fi (để route.py nhớ thông/hỏng), `fallback` địa chỉ Bluetooth thử khi nối Wi-Fi
    hỏng, `bluetooth` địa chỉ Bluetooth của máy mà endpoint này (127.0.0.1:<cổng đường hầm>) dẫn tới."""

    host: str
    port: int
    fingerprint: str | None
    target: str = ""
    fallback: str = ""
    bluetooth: str = ""
    computer: str = ""  # mã máy trong computers.json: Wi-Fi hỏng mà chưa biết địa chỉ Bluetooth thì tìm theo tên (`_look_for_bluetooth`)
    alternatives: tuple[str, ...] = ()


# Tên công tắc ở Cài đặt của máy kia - đúng chuỗi của ui/src/shared/syncSwitch.ts (tests/test_sync_switch_label.py giữ hai bên không lệch).
SYNC_SWITCH = "Kết nối Wi-Fi"
UNREACHABLE = f"Chưa nối được máy kia — bạn mở ABook, kiểm tra cùng Wi-Fi và bật “{SYNC_SWITCH}”."
UNREACHABLE_BLUETOOTH = ("Chưa nối được Bluetooth — bạn bật ABook, Bluetooth và đưa hai máy lại gần.")


# Máy có ở địa chỉ ấy nhưng cái trả lời không phải cổng ghép của ABook (gõ nhầm cổng giao diện, cổng của phần mềm khác), hay không có gì
# nghe ở cổng ấy: khác hẳn "máy tắt" - người dùng cần sửa địa chỉ hay mở ABook bên kia, không phải chờ (soát a27 lỗi 9).
NOT_ABOOK = "Địa chỉ chưa đúng — bạn chép lại “Địa chỉ máy này” cạnh mã ghép trên máy kia."
REFUSED = f"Chưa nối được máy kia — bạn mở ABook, bật “{SYNC_SWITCH}” và chép lại địa chỉ ghép."


def _unreachable(endpoint: Endpoint, error: BaseException | None = None) -> str:
    """Lời báo không tới được máy kia: đi Bluetooth (hay lùi về Bluetooth) thì nói lý do đường hầm đã ghi. `error`: lỗi lúc nối - phân
    biệt "không phải ABook" (bắt tay TLS gặp thứ không nói TLS) và "không có gì ở cổng ấy" với "không trả lời"."""
    address = endpoint.bluetooth or endpoint.fallback
    if not address:
        name = _peer_name(endpoint)
        message = NOT_ABOOK if _not_tls(error) else REFUSED if isinstance(error, ConnectionRefusedError) else UNREACHABLE
        return message.replace("máy kia", _called(name), 1) if name else message
    return bluetooth.last_error(address) or UNREACHABLE_BLUETOOTH


def _not_tls(error: BaseException | None) -> bool:
    """Bắt tay TLS hỏng vì bên kia nói thứ khác (HTTP thường, giao thức khác) - không phải lệch vân tay, không phải bị cắt giữa chừng."""
    return (isinstance(error, ssl.SSLError)
            and not isinstance(error, (tls.PinError, ssl.SSLEOFError, ssl.SSLZeroReturnError, ssl.SSLSyscallError)))


def _peer_name(endpoint: Endpoint) -> str:
    """Tên máy đã ghép mà `endpoint` dẫn tới ("" khi chưa biết - lúc đang ghép): lời báo nói tên máy, không nói "máy kia"."""
    entry = _COMPUTERS.get(endpoint.computer) if _COMPUTERS is not None and endpoint.computer else None
    return str(entry.get("name") or "") if entry else ""


def _called(name: str) -> str:
    """"máy <tên>" - tên đã mở đầu bằng "Máy" (vd "Máy kia") thì không thêm chữ máy nữa."""
    return name[:1].lower() + name[1:] if name.casefold().startswith("máy ") else f"máy {name}"


def _cut(endpoint: Endpoint) -> str:
    """Lời báo khi máy kia đang trả lời thì ngừng giữa chừng (tắt máy, rớt mạng): nói đúng điều người dùng thấy."""
    phrase = _called(_peer_name(endpoint) or "kia")
    return f"{phrase[:1].upper()}{phrase[1:]} không trả lời (tắt hay mất mạng)"


def _tunnel(address: str, fingerprint: str | None, computer: str = "") -> Endpoint:
    """Gốc https của máy ở địa chỉ Bluetooth `address`: cổng cục bộ của đường hầm (mở RFCOMM ở nền nếu chưa mở). Vân tay giữ
    nguyên - TLS đi hết đường hầm tới máy kia, nên chứng chỉ vẫn phải khớp."""
    entry = _COMPUTERS.get(computer) if computer and _COMPUTERS is not None else None
    if entry is not None and entry.get("port") == DEBUG["port"] and not address.endswith("@dev"):
        address += "@dev"
    link = bluetooth.gateway(address)
    link.warm()
    return Endpoint("127.0.0.1", link.port, fingerprint, bluetooth=address, computer=computer)


# ---- điện thoại đang ngủ ---------------------------------------------------------------------------------------------------
# Đo 08-10 (docs/BLUETOOTH.md): ColorOS đóng băng ABook ~30 giây sau khi rời màn hình. Hệ điều hành vẫn nhận kết nối (TCP, RFCOMM)
# nhưng app không bắt tay TLS cho tới khi tự dậy: Wi-Fi ~19 giây (gói TCP tới làm nó dậy), Bluetooth có khi 224 giây (không gì
# đánh thức được). Nối lại không giúp gì - kết nối đang chờ xong ngay khi app dậy - nên tầng dưới đã nối thì cứ chờ, nói cho
# người dùng biết, và cho họ thôi chờ. Chỉ coi là xong khi bắt tay TLS + vân tay đã ghim xong.

WAKE_BLUETOOTH_SECONDS = 300
WAKE_WIFI_SECONDS = 60
SLEEPY_SECONDS = 3  # tầng dưới đã nối mà ngần này chưa bắt tay xong: báo "đang ngủ"
QUIET_SECONDS = 600  # thôi chờ / chờ hết hạn: ngần này không tự chờ lại ở nền (người dùng bấm hỏi lại thì vẫn chờ)
STILL_ASLEEP = "Điện thoại chưa trả lời — bạn mở ABook rồi bấm “Hỏi lại thư viện”."
STOPPED_WAITING = "Đã thôi chờ - mở ABook trên điện thoại rồi bấm “Hỏi lại thư viện”"
_WAKE_LOCK = threading.Lock()
_waits: dict[str, list["_Wait"]] = {}  # máy -> các lần nối đang chờ nó dậy
_quiet: dict[str, float] = {}  # máy -> lúc thôi chờ / chờ hết hạn


class _Wait:
    """Một lần nối được phép chờ máy kia dậy: tầng dưới (TCP, hay cổng đường hầm) nối với hạn thường như mọi lần, bắt tay TLS
    thì chờ tới `limit`, từng nhịp ngắn để thôi chờ là thôi ngay. Kiểm vân tay vẫn là của PinnedHTTPSConnection."""

    STEP = 0.5

    def __init__(self, endpoint: Endpoint) -> None:
        self.computer = endpoint.computer
        self.bluetooth = endpoint.bluetooth
        self.limit = WAKE_BLUETOOTH_SECONDS if endpoint.bluetooth else WAKE_WIFI_SECONDS
        self.started = time.time()
        self.asleep = False
        self.cancelled = False
        self.finished = threading.Event()

    def handshake(self, sock: Any) -> None:
        """Bắt tay TLS trên `sock` (SSLSocket chưa bắt tay); hết hạn hay bị thôi chờ: TimeoutError."""
        with _WAKE_LOCK:
            _waits.setdefault(self.computer, []).append(self)
        threading.Thread(target=self._watch, name="remote-wake", daemon=True).start()
        deadline = time.monotonic() + self.limit
        usual = sock.gettimeout()
        sock.settimeout(self.STEP)
        try:
            while True:
                try:
                    sock.do_handshake()
                    return
                except TimeoutError:  # OpenSSL giữ trạng thái bắt tay: gọi lại là làm tiếp
                    if self.cancelled or time.monotonic() > deadline:
                        raise
        finally:
            sock.settimeout(usual)
            self.done()

    def _lower_layer_up(self) -> bool:
        """Wi-Fi: TCP đã nối là xong tầng dưới. Bluetooth: cổng cục bộ luôn nối được, phải chờ RFCOMM của đường hầm lên."""
        return not self.bluetooth or bluetooth.gateway(self.bluetooth).up

    def _watch(self) -> None:
        if self.finished.wait(SLEEPY_SECONDS):
            return
        while not self.finished.is_set():
            if self._lower_layer_up():
                self.asleep = True
                return
            self.finished.wait(0.5)

    def cancel(self) -> None:
        self.cancelled = True

    def done(self) -> None:
        self.finished.set()
        with _WAKE_LOCK:
            mine = _waits.get(self.computer, [])
            if self in mine:
                mine.remove(self)
            if not mine:
                _waits.pop(self.computer, None)

    def reason(self, error: BaseException) -> str:
        """Câu cho người dùng khi lần chờ này hỏng; "" nếu không phải chuyện điện thoại ngủ (lỗi thường xử như cũ)."""
        if self.cancelled:
            return STOPPED_WAITING
        if self.asleep and isinstance(error, TimeoutError):
            with _WAKE_LOCK:
                _quiet[self.computer] = time.monotonic()
            return STILL_ASLEEP
        return ""


class _WakingContext:
    """SSLContext của PinnedHTTPSConnection, chỉ khác ở chỗ bắt tay do `_Wait` làm (http.client gọi `wrap_socket` ngay sau khi
    nối TCP xong)."""

    def __init__(self, context: Any, wait: _Wait) -> None:
        self.context, self.wait = context, wait

    def wrap_socket(self, sock: Any, server_hostname: str | None = None) -> Any:
        wrapped = self.context.wrap_socket(sock, server_hostname=server_hostname, do_handshake_on_connect=False)
        self.wait.handshake(wrapped)
        return wrapped


def waking(computer: str) -> dict[str, Any] | None:
    """Máy đang được chờ dậy (cho giao diện): lúc bắt đầu chờ, hạn chờ, đi đường nào."""
    with _WAKE_LOCK:
        asleep = [wait for wait in _waits.get(computer, []) if wait.asleep]
    if not asleep:
        return None
    first = min(asleep, key=lambda wait: wait.started)
    return {"since": first.started, "until": first.started + first.limit, "via": "bluetooth" if first.bluetooth else "wifi"}


def stop_waiting(computer: str) -> None:
    """Người dùng thôi chờ máy này dậy: bỏ các lần nối đang chờ, và một lúc không tự chờ lại ở nền."""
    with _WAKE_LOCK:
        _quiet[computer] = time.monotonic()
        pending = list(_waits.get(computer, []))
    for wait in pending:
        wait.cancel()


def _quiet_now(computer: str) -> bool:
    with _WAKE_LOCK:
        return time.monotonic() - _quiet.get(computer, -QUIET_SECONDS) < QUIET_SECONDS


class _HandshakeTimeout(TimeoutError):
    """TCP connected, but the quick TLS probe ran out of time."""


class _ProbeContext:
    def __init__(self, context: Any) -> None:
        self.context = context

    def wrap_socket(self, sock: Any, server_hostname: str | None = None) -> Any:
        try:
            return self.context.wrap_socket(sock, server_hostname=server_hostname)
        except TimeoutError as error:
            raise _HandshakeTimeout(str(error)) from error


def _dial(endpoint: Endpoint, timeout: float, *, wake: bool = False) -> tls.PinnedHTTPSConnection:
    """Nối + bắt tay + kiểm vân tay, CHƯA gửi byte nào. `wake`: máy kia có thể đang ngủ - xem `_Wait`."""
    if endpoint.fingerprint == "":
        raise tls.PinError("Máy đã ghép chưa có vân tay chứng chỉ")
    connection = tls.PinnedHTTPSConnection(endpoint.host, endpoint.port, expected=endpoint.fingerprint, timeout=timeout)
    wait = _Wait(endpoint) if wake and endpoint.computer else None
    if wait is not None:
        connection.handshake_budget = wait.limit
        connection._context = _WakingContext(connection._context, wait)  # type: ignore[attr-defined] - SSLContext của http.client
    else:
        connection._context = _ProbeContext(connection._context)
    try:
        connection.connect()
        if endpoint.target:
            route.mark_up(endpoint.target)
            if endpoint.computer and _COMPUTERS is not None:
                _COMPUTERS.learn(endpoint.computer, [], connection.peer_fingerprint, success=endpoint.target)
    except BaseException as error:
        connection.close()
        if wait is not None and (reason := wait.reason(error)):
            raise RemoteError(reason) from error
        raise
    return connection


def _connect(endpoint: Endpoint, timeout: float, *, wake: bool = False) -> tls.PinnedHTTPSConnection:
    """Select pinned TLS before HTTP; share failures/selection, never requests or sockets."""
    sleepy: list[Endpoint] = []

    def dial(target: str) -> tls.PinnedHTTPSConnection:
        host, port = peer_addresses.split(target)
        candidate = endpoint._replace(host=host, port=port, target=target, alternatives=())
        try:
            connection = _dial(candidate, min(timeout, route.PROBE_SECONDS), wake=False)
        except _HandshakeTimeout:
            sleepy.append(candidate)
            raise
        except (OSError, tls.PinError):
            route.mark_down(target)
            raise
        try:
            connection.timeout = timeout
            if connection.sock is not None:
                connection.sock.settimeout(timeout)
            return connection
        except BaseException:
            connection.close()
            raise

    def selected(connection, target):
        try:
            _ROUTES.invalidate((endpoint.fingerprint or "", endpoint.computer or endpoint.fingerprint or endpoint.target))
            if endpoint.computer and _COMPUTERS is not None:
                _COMPUTERS.note(endpoint.computer, connectedVia=target)
            return connection
        except BaseException:
            connection.close()
            raise

    # Keep the existing Bluetooth and explicit sleeping-device wake behavior.
    if not endpoint.target or (wake and not endpoint.alternatives):
        try:
            return selected(_dial(endpoint, timeout, wake=wake), endpoint.target or "bluetooth")
        except tls.PinError:
            raise
        except OSError:
            if endpoint.target:
                route.mark_down(endpoint.target)
            if not endpoint.fallback:
                raise
            return selected(_dial(_tunnel(endpoint.fallback, endpoint.fingerprint, endpoint.computer), timeout, wake=wake), "bluetooth")

    targets = (endpoint.target, *endpoint.alternatives)
    identity = (endpoint.fingerprint or "", endpoint.computer or endpoint.fingerprint or endpoint.target)
    if wake:
        _ROUTES.invalidate(identity)  # A quick question's failure must not suppress a wake attempt.
    try:
        # Interface enumeration is local only; changing Wi-Fi/VPN invalidates the short failure cache.
        import psutil
        network = tuple(sorted((name, str(value.family), value.address)
                               for name, values in psutil.net_if_addrs().items() for value in values))
        connection, target = _ROUTES.connect(identity, targets, dial, route.PROBE_SECONDS, network=network)
        return selected(connection, target)
    except tls.PinError:
        raise
    except OSError:
        # Fast selection is complete. Only a route whose TCP connected may spend
        # the cancellable wake budget; HTTP still waits for pinned TLS.
        if wake and sleepy:
            candidate = sleepy[0]
            return selected(_dial(candidate, timeout, wake=True), candidate.target)
        if not endpoint.fallback:
            if endpoint.computer:
                _look_for_bluetooth(endpoint.computer)
            raise
        return selected(_dial(_tunnel(endpoint.fallback, endpoint.fingerprint, endpoint.computer), timeout, wake=wake), "bluetooth")


LOOK_SECONDS = 120  # tìm địa chỉ Bluetooth theo tên: mỗi máy không quá hai phút một lần
_looked: dict[str, float] = {}


def _look_for_bluetooth(computer: str) -> None:
    """Máy đã ghép qua Wi-Fi mà Wi-Fi vừa hỏng, chưa biết địa chỉ Bluetooth của nó (điện thoại Android 8+ không tự báo được):
    ở nền, tìm trong thiết bị đã ghép ở Windows cái trùng tên máy ấy rồi ghi `bt` vào computers.json - từ lần sau Wi-Fi hỏng
    thì đi Bluetooth. Không bao giờ chặn người gọi."""
    if _COMPUTERS is None:
        return
    with _RECORD_LOCK:
        now = time.monotonic()
        if now - _looked.get(computer, -LOOK_SECONDS) < LOOK_SECONDS:
            return
        _looked[computer] = now
    threading.Thread(target=_match_paired, args=(computer,), name="bt-paired-lookup", daemon=True).start()


def _match_paired(computer: str) -> None:
    entry = _COMPUTERS.get(computer) if _COMPUTERS is not None else None
    if entry is None or _bluetooth_of(entry):
        return
    try:
        devices = bluetooth.paired_devices()
        # Windows lưu tên Bluetooth người dùng đặt cho điện thoại, thường khác tên máy ở Wi-Fi: khớp tên Bluetooth điện thoại báo
        # trước, tên máy sau.
        address = ""
        for name in (str(entry.get("btName") or ""), str(entry.get("name") or "")):
            if address := bluetooth.match_by_name(name, devices):
                break
    except Exception:  # noqa: BLE001 - danh sách của Windows hỏng kiểu gì cũng chỉ là "chưa tìm ra"
        return
    if address:
        _COMPUTERS.note(computer, bt=address)


def _read(response: http.client.HTTPResponse, size: int | None = None, *, limit: int | None = None) -> bytes:
    """Đọc thân trả lời; đứt giữa chừng (máy kia tắt, rớt mạng) là `RemoteError` như lúc không kết nối được."""
    try:
        if size is not None:
            return response.read(size)
        from .peer_limits import JSON_BYTES
        cap = JSON_BYTES if limit is None else limit
        announced = response.getheader("Content-Length")
        if announced is not None:
            try:
                declared = int(announced)
            except ValueError as error:
                raise RemoteError("Cỡ dữ liệu không hợp lệ; bạn hãy kiểm tra lại máy gửi.", status=413) from error
            if declared < 0 or declared > cap:
                raise RemoteError("Dữ liệu trả về quá lớn; bạn hãy kiểm tra lại máy gửi.", status=413)
        if response.length is not None and response.length > cap:
            raise RemoteError("Dữ liệu trả về quá lớn; bạn hãy kiểm tra lại máy gửi.", status=413)
        data = bytearray()
        while chunk := response.read(min(64 * 1024, cap - len(data) + 1)):
            if len(chunk) > cap - len(data):
                raise RemoteError("Dữ liệu trả về quá lớn; bạn hãy kiểm tra lại máy gửi.", status=413)
            data.extend(chunk)
        return bytes(data)
    except (OSError, http.client.HTTPException) as error:
        raise RemoteError(UNREACHABLE) from error


@contextmanager
def _open(endpoint: Endpoint, method: str, path: str, token: str, body: dict[str, Any] | None = None,
          timeout: float = TIMEOUT, upload: tuple[Path, str] | None = None,
          wake: bool = False, extra: dict[str, str] | None = None, raw: bytes | None = None, passthrough: bool = False,
          read_timeout: float | None = None) -> Iterator[tuple[http.client.HTTPResponse, str]]:
    """Một yêu cầu qua TLS ghim vân tay, thân trả lời CHƯA đọc: (trả lời, vân tay chứng chỉ máy kia đã đưa ra). Máy kia trả lỗi
    thì `RemoteError` mang câu của nó và mã trạng thái - trừ khi `passthrough` (cầu nối Studio, peer_studio.py: trả nguyên lỗi
    cho trang). `upload`: (file, kiểu nội dung) gửi làm thân thay cho JSON; `raw`: thân JSON đã mã hoá sẵn. `wake`: máy kia đang
    ngủ thì chờ nó dậy (`_Wait`). `read_timeout`: chờ trả lời lâu hơn lúc nối (`timeout`) - máy tắt thì biết sau `timeout` giây."""
    if endpoint.fingerprint == "":
        raise RemoteError("Máy này chưa ghi vân tay của máy kia - ghép lại với máy kia")
    data = raw if raw is not None else json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    headers.update(extra or {})
    if data is not None:
        headers["Content-Type"] = "application/json"
    connection: tls.PinnedHTTPSConnection | None = None
    try:
        for attempt in range(3):
            try:
                connection = _connect(endpoint, timeout, wake=wake)
                if read_timeout is not None and connection.sock is not None:
                    connection.sock.settimeout(read_timeout)
                if upload is not None:
                    headers.update({"Content-Type": upload[1], "Content-Length": str(upload[0].stat().st_size)})
                    with upload[0].open("rb") as handle:
                        connection.request(method, path, body=handle, headers=headers)
                else:
                    connection.request(method, path, body=data, headers=headers)
                response = connection.getresponse()
                if method != "GET" or response.status != 503 or attempt == 2:
                    break
            except tls.PinError as error:
                raise RemoteError("Chứng chỉ đổi, có thể bị chen mạng — chỉ khi máy kia cài lại ABook, bạn Thôi ghép rồi ghép lại.") from error
            except (OSError, http.client.HTTPException) as error:
                if (method != "GET" or attempt == 2
                        or not isinstance(error, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError,
                                                  http.client.RemoteDisconnected, ssl.SSLEOFError))):
                    raise RemoteError(_unreachable(endpoint, error)) from error
            if connection is not None:
                connection.close()
                connection = None
            time.sleep((0.2, 0.8)[attempt])
        if response.status >= 400 and not passthrough:
            try:
                from .peer_limits import ERROR_BYTES, check_json
                data = _read(response, limit=ERROR_BYTES)
                check_json(data)
                message = json.loads(data.decode("utf-8")).get("error")
            except (ValueError, AttributeError):
                message = ""
            raise RemoteError(message or f"Máy kia trả lỗi {response.status}", status=response.status)
        yield response, connection.peer_fingerprint
    finally:
        if connection is not None:
            connection.close()


def _exchange(endpoint: Endpoint, method: str, path: str, token: str, body: dict[str, Any] | None = None,
              timeout: float = TIMEOUT, wake: bool = False) -> tuple[bytes, str]:
    """Một yêu cầu qua TLS ghim vân tay: (thân trả lời, vân tay chứng chỉ máy kia đã đưa ra)."""
    with _open(endpoint, method, path, token, body, timeout, wake=wake) as (response, seen):
        from .peer_limits import COVER_BYTES
        cover = path.split("?")[0].endswith("/files/cover.jpg")
        data = _read(response, limit=COVER_BYTES if cover else None)
        if not cover:
            from .peer_limits import check_json
            try:
                check_json(data)
            except ValueError as error:
                raise RemoteError(str(error)) from error
            if endpoint.computer and _COMPUTERS is not None:
                try:
                    reply = json.loads(data)
                    if isinstance(reply, dict) and str(reply.get("fingerprint", seen)).lower() == seen.lower():
                        _COMPUTERS.learn(endpoint.computer, reply.get("addresses"), seen)
                except (ValueError, UnicodeDecodeError):
                    pass
            if path.split("?", 1)[0].endswith("/state"):
                reply = json.loads(data)
                if isinstance(reply, dict):
                    reply.pop("addresses", None)  # transport metadata must never enter listening records
                    data = json.dumps(reply, ensure_ascii=False).encode("utf-8")
        return data, seen


def _request(endpoint: Endpoint, method: str, path: str, token: str, body: dict[str, Any] | None = None,
             timeout: float = TIMEOUT, wake: bool = False) -> bytes:
    return _exchange(endpoint, method, path, token, body, timeout, wake=wake)[0]


def _bluetooth_of(entry: dict[str, Any]) -> str:
    """Địa chỉ Bluetooth của máy đã ghép: host "bt:<địa chỉ>" (ghép qua Bluetooth) hay trường `bt` (máy kia báo lúc ghép Wi-Fi)."""
    host = str(entry.get("host") or "")
    address = bluetooth.normalize_address(host.removeprefix("bt:") if host.startswith("bt:") else str(entry.get("bt") or ""))
    return address + ("@dev" if entry.get("port") == DEBUG["port"] else "") if address else ""


def _bluetooth_name(reply: Any) -> str:
    """Tên Bluetooth máy kia báo (`bluetoothName`: BluetoothAdapter.name của điện thoại, cần quyền "Thiết bị ở gần"); "" nếu không có."""
    value = reply.get("bluetoothName") if isinstance(reply, dict) else None
    return " ".join(value.split())[:80] if isinstance(value, str) else ""


def _routes_bluetooth(reply: Any) -> str:
    """Địa chỉ Bluetooth máy kia báo trong lời đáp ghép / thư viện (`routes.bluetooth`, hay `bt`); "" nếu không có."""
    if not isinstance(reply, dict):
        return ""
    routes = reply.get("routes")
    value = (routes.get("bluetooth") if isinstance(routes, dict) else None) or reply.get("bt")
    return bluetooth.normalize_address(value) if isinstance(value, str) else ""


def _release_bluetooth(gone: dict[str, Any], rest: Any) -> None:
    """Thôi ghép một máy: đóng đường hầm của nó, trừ khi máy khác đã ghép còn dùng đúng địa chỉ ấy."""
    address = _bluetooth_of(gone)
    if address and not any(_bluetooth_of(other) == address for other in rest):
        bluetooth.forget(address)


def _base(entry: dict[str, Any]) -> Endpoint:
    """Non-blocking cached choice; _connect verifies all candidate IP routes before falling back to Bluetooth.

    Read fresh routing history even when a download retained its original peer snapshot.
    """
    if entry.get("id") and _COMPUTERS is not None:
        current = _COMPUTERS.get(entry["id"])
        if current is not None and current.get("fingerprint") == entry.get("fingerprint") and current.get("token") == entry.get("token"):
            entry = current
    fingerprint = str(entry.get("fingerprint") or "")
    computer = str(entry.get("id") or "")
    address = _bluetooth_of(entry)
    lan = peer_addresses.ordered(entry)
    choice = route.pick(lan, address) if address or len(lan) > 1 else route.choose(lan, None, lambda _: None)
    if choice.lan is None:
        if not address:
            raise RemoteError("Máy đã ghép chưa có địa chỉ; bạn hãy ghép lại")
        return _tunnel(address, fingerprint, computer)
    host, port = peer_addresses.split(choice.lan)
    return Endpoint(host, port, fingerprint, target=choice.lan, fallback=address, computer=computer,
                    alternatives=tuple(target for target in lan if target != choice.lan))


def refresh(library_root: Path, computers: Computers, *, asked: bool = False) -> dict[str, Any]:
    """Hỏi mọi máy đã ghép thư viện của nó (cùng lúc - một điện thoại đang ngủ không giữ chân máy khác), dựng / cập nhật các
    cuốn ảo. Máy không trả lời: giữ nguyên những gì đã có. Máy đang ngủ thì chờ nó dậy (`_Wait`); vừa thôi chờ / chờ hết hạn
    thì lần hỏi nền bỏ qua máy ấy một lúc, `asked` (người dùng bấm hỏi lại, vừa ghép) thì chờ lại."""
    report: dict[str, Any] = {}
    workers = []
    if computers.has_pending_revokes():
        threading.Thread(target=computers.revoke_pending, name="remote-unpair", daemon=True).start()
    for public in computers.list():
        if asked:
            with _WAKE_LOCK:
                _quiet.pop(public["id"], None)
        elif _quiet_now(public["id"]):
            continue
        worker = threading.Thread(target=_refresh_computer, args=(library_root, computers, public["id"], report),
                                  name="remote-library", daemon=True)
        worker.start()
        workers.append(worker)
    for worker in workers:
        worker.join()
    return report


def _refresh_computer(library_root: Path, computers: Computers, computer: str, report: dict[str, Any]) -> None:
    with computers._lock:
        computers._refreshing[computer] = computers._refreshing.get(computer, 0) + 1
    try:
        _refresh_computer_inner(library_root, computers, computer, report)
    finally:
        with computers._lock:
            count = computers._refreshing[computer] - 1
            if count:
                computers._refreshing[computer] = count
            else:
                del computers._refreshing[computer]


def _refresh_computer_inner(library_root: Path, computers: Computers, computer: str, report: dict[str, Any]) -> None:
    entry = computers.get(computer)
    if entry is None:
        return
    try:
        library = json.loads(_request(_base(entry), "GET", "/sync/v1/library", entry["token"], wake=True).decode("utf-8"))
        folder = Path(library_root).expanduser() / REMOTE_FOLDER / _folder(str(library.get("name") or entry["name"]), computer)
        listed = [str(book["id"]) for book in library.get("books") or [] if isinstance(book, dict) and book.get("id")]
        built = {remote["book"]: child for child, manifest in _manifests(folder)
                 if (remote := remote_of(manifest)) and remote["computer"] == computer}
        books = 0
        for book in listed:
            _refresh_book(entry, computer, folder, book, built.get(book))
            books += 1
        # Làm mới THÀNH CÔNG: cuốn chưa tải gì về mà máy kia không còn thì bỏ (vỏ nghe thẳng); cuốn đã tải / có phần sửa giữ nguyên.
        if isinstance(library.get("books"), list):
            gone = set(built) - set(listed)
            for book in gone:
                _drop_if_empty(built[book])
        # `kind`: máy tính nhận phần sửa của cuốn (POST .../edits, như từ điện thoại); điện thoại chia sẻ thư viện thì không.
        reported = {} if str(entry["host"]).startswith("bt:") else {"bt": _routes_bluetooth(library)}  # máy báo đường Bluetooth của nó
        reported["btName"] = _bluetooth_name(library)
        computers.note(computer, lastSeen=time.time(), error="", name=str(library.get("name") or entry["name"]),
                       kind="computer" if library.get("kind") == "computer" else "phone",
                       **{key: value for key, value in reported.items() if value})
        report[computer] = {"books": books}
    except RemoteError as error:
        computers.note(computer, error=str(error))
        report[computer] = {"error": str(error)}


def _drop_if_empty(package: Path) -> None:
    """Xoá cuốn ảo chỉ có sổ + bìa (chưa tải chương, chữ đọc theo, nhạc hay lớp sửa nào về); có gì khác thì giữ."""
    keep = (MANIFEST, "cover.jpg", "cover.json")
    try:
        if any(file.is_file() and file.relative_to(package).as_posix() not in keep for file in package.rglob("*")):
            return
        shutil.rmtree(package)
    except OSError:
        pass


def _manifests(folder: Path, suffix: str = "") -> list[tuple[Path, dict[str, Any]]]:
    """(thư mục, book.json) các cuốn ảo trong `folder` - chỉ những thư mục có tên kết thúc bằng `suffix` nếu có."""
    found = []
    for child in folder.iterdir() if folder.is_dir() else []:
        if suffix and not child.name.endswith(suffix):
            continue
        try:
            manifest = json.loads((child / MANIFEST).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(manifest, dict):
            found.append((child, manifest))
    return found


def _write_manifest(target: Path, manifest: dict[str, Any]) -> None:
    atomic_write_json(target / MANIFEST, manifest)


def _refresh_book(entry: dict[str, Any], computer: str, folder: Path, book: str, built: Path | None = None) -> None:
    """`built`: thư mục cuốn ảo đã dựng cho sách này."""
    manifest = json.loads(_request(_base(entry), "GET", f"/sync/v1/books/{book}/manifest", entry["token"]).decode("utf-8"))
    from .peer_paths import check_manifest
    try:
        check_manifest(manifest)
    except ValueError as error:
        raise RemoteError(str(error)) from error
    title = str(manifest.get("title") or "Sách")
    target = built or folder / _folder(title, hashlib.sha256(book.encode()).hexdigest())
    target.mkdir(parents=True, exist_ok=True)
    previous: dict[str, Any] = {}
    try:
        previous = json.loads((target / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    manifest["package"] = {"remote": {"computer": computer, "book": book}, "files": {}}
    new_cover = manifest.get("cover") if isinstance(manifest.get("cover"), dict) else None
    old_cover = previous.get("cover") if isinstance(previous.get("cover"), dict) else None
    # Bìa: nhỏ, cần ngay cho thư viện - tải luôn (khi đổi phiên bản), không đợi người mở. Tải TRƯỚC khi ghi sổ: sổ nói "bìa đang giữ là bìa này",
    # nên lỗi mạng một lần không được làm lượt sau tưởng bìa đã có (bìa mới vĩnh viễn không về, máy hiện bìa cũ mãi).
    if new_cover and (new_cover != old_cover or not (target / "cover.jpg").is_file()):
        try:
            data = _request(_base(entry), "GET", f"/sync/v1/books/{book}/files/cover.jpg", entry["token"],
                            timeout=FILE_TIMEOUT)
            # Ghi tạm rồi đổi tên: bìa ghi dở (tắt máy giữa chừng) không bao giờ bị coi là đã có.
            atomic_write_bytes(target / "cover.jpg", data)
            meta = covers.stored_meta(new_cover)
            atomic_write_json(target / "cover.json", meta)
        except RemoteError:
            manifest = {key: value for key, value in manifest.items() if key != "cover"}  # sổ vẫn nhận bìa của lần trước (nếu có)
            if old_cover is not None:
                manifest["cover"] = old_cover
    from .. import book_volumes, book_paths
    old_volumes = {v["id"]: v for v in previous.get("volumes", [])}
    for volume in book_volumes.volumes_of(manifest):
        image = volume.get("cover")
        if not image:
            continue
        name = image.get("file")
        if not isinstance(name, str) or not book_volumes.COVER_FILE.fullmatch(name):
            raise RemoteError("Đường dẫn bìa quyển không hợp lệ.")
        destination = book_paths.inside(target, str((target / name).resolve()))
        old = old_volumes.get(volume["id"], {}).get("cover")
        if image != old or not destination.is_file():
            try:
                data = _request(_base(entry), "GET", f"/sync/v1/books/{book}/files/{name}", entry["token"], timeout=FILE_TIMEOUT)
                destination.parent.mkdir(parents=True, exist_ok=True)
                atomic_write_bytes(destination, data)
            except RemoteError:
                volume["cover"] = old
    if manifest != previous:
        _write_manifest(target, manifest)


def player(entry: dict[str, Any], *, timeout: float = 2.0) -> dict[str, Any]:
    """Trình phát của máy đã ghép lúc này (`GET /sync/v1/player`, mạng trạm bước 4): máy tính hay điện thoại chia sẻ thư
    viện đều trả cùng hình dạng thân báo điện thoại gửi máy tính - đọc bằng `sync._presence`."""
    reply = json.loads(_request(_base(entry), "GET", "/sync/v1/player", entry["token"], timeout=timeout).decode("utf-8"))
    if not isinstance(reply, dict):
        raise RemoteError("Máy kia trả lời lạ - có phải ABook không?")
    return reply


def reachable(entry: dict[str, Any], *, timeout: float = 2.0) -> bool:
    """Máy đã ghép có trả lời ngay lúc này không (cùng lời hỏi nhẹ của `player`; không chờ máy ngủ dậy)."""
    try:
        player(entry, timeout=timeout)
    except (RemoteError, OSError, ValueError):
        return False
    return True


def player_command(entry: dict[str, Any], command: dict[str, Any], *, timeout: float = 5.0) -> dict[str, Any]:
    """Gửi một lệnh (đã qua `sync.remote_command`) cho trình phát của máy đã ghép. Máy tính trả `id` rồi làm sau (kết
    quả về trong `acks`); điện thoại làm ngay và trả luôn `ok`/`message`."""
    reply = json.loads(_request(_base(entry), "POST", "/sync/v1/player", entry["token"], command,
                                timeout=timeout).decode("utf-8"))
    return reply if isinstance(reply, dict) else {}


DIAGNOSTICS_LINES = 2000  # đuôi nhật ký mặc định; điện thoại cũng cắt ở trần này (Diagnostics.kt MAX_LINES)
DIAGNOSTICS_MAX_LINES = 20_000
DIAGNOSTICS_TIMEOUT = 20  # điện thoại gom nhật ký + logcat rồi mới trả lời: lâu hơn một lời hỏi thường


def diagnostics(device_id: str, lines: int = DIAGNOSTICS_LINES) -> dict[str, Any]:
    """Bản chẩn đoán của điện thoại đã ghép `device_id` (`GET /sync/v1/diagnostics`, Diagnostics.kt): phiên bản app, pin, mạng, việc nền,
    lần chết gần nhất và `lines` dòng nhật ký cuối - đúng đường `player`/`library` (TLS ghim vân tay, cùng mã thiết bị), nên đi được qua LAN, Tailscale
    hay 4G mà không cần adb. Lỗi nói cho người dùng: máy không với tới, chưa bật "Cho máy khác nghe thư viện này" (cổng đóng), mã bị thu hồi."""
    entry = _COMPUTERS.get(device_id) if _COMPUTERS is not None else None
    if entry is None:
        raise RemoteError("Máy này không ghép với máy ấy")
    wanted = max(1, min(int(lines), DIAGNOSTICS_MAX_LINES))
    name = str(entry.get("name") or "máy kia")
    try:
        data = _request(_base(entry), "GET", f"/sync/v1/diagnostics?lines={wanted}", entry["token"],
                        timeout=DIAGNOSTICS_TIMEOUT, wake=True)
    except RemoteError as error:
        if error.status == 401:
            raise RemoteError(f"{name} đã thôi ghép với máy này — bạn ghép lại để dùng tiếp.", status=401) from error
        raise
    try:
        reply = json.loads(data.decode("utf-8"))
    except ValueError as error:
        raise RemoteError("Máy kia trả lời lạ - có phải ABook không?") from error
    if not isinstance(reply, dict):
        raise RemoteError("Máy kia trả lời lạ - có phải ABook không?")
    reply["fetchedAt"] = time.time()
    from .diagnostics import redact_report
    return redact_report(reply)


def local_book(library_root: Path, computer: str, book: str) -> Path | None:
    """Cuốn ảo của máy này cho sách `book` của máy `computer` (đã dựng bởi `refresh`), None nếu chưa có."""
    root = Path(library_root).expanduser() / REMOTE_FOLDER
    mark = f"({hashlib.sha256(book.encode()).hexdigest()[:8]})"
    for folder in root.glob(f"*({computer[:8]})") if root.is_dir() else []:
        # thư mục mang dấu của mã trước (nhanh: giao diện hỏi mỗi 1,5 giây)
        for suffix in (mark, ""):
            for child, manifest in _manifests(folder, suffix):
                if remote_of(manifest) == {"computer": computer, "book": book}:
                    return child
    return None


def remote_of(manifest: dict[str, Any]) -> dict[str, str] | None:
    package = manifest.get("package") if isinstance(manifest.get("package"), dict) else {}
    remote = package.get("remote") if isinstance(package, dict) else None
    return remote if isinstance(remote, dict) and remote.get("computer") and remote.get("book") else None


def _paired_entry(manifest: dict[str, Any]) -> dict[str, Any] | None:
    remote = remote_of(manifest)
    return _COMPUTERS.get(remote["computer"]) if remote and _COMPUTERS is not None else None


def computer_name(manifest: dict[str, Any]) -> str:
    entry = _paired_entry(manifest)
    return str(entry.get("name") or "") if entry else ""


def computer_kind(manifest: dict[str, Any]) -> str:
    """"computer" / "phone" của máy giữ cuốn này ("" khi chưa biết): chỉ máy tính có Studio để mở (peer_studio.py)."""
    entry = _paired_entry(manifest)
    return str(entry.get("kind") or "") if entry else ""


def exchange_state(manifest: dict[str, Any], state: dict[str, Any], *, timeout: float = TIMEOUT) -> dict[str, Any] | None:
    """Gửi chỗ nghe của máy này cho máy kia và nhận bản đã gộp - đúng đường điện thoại dùng (POST .../state). `state` là thân
    `Listening.sync_request`: có mã hồ sơ, nên máy kia gộp vào đúng hồ sơ ấy (`merge_record`), không phải hồ sơ nó đang chọn.
    Máy kia không trả lời: None, lần sau gửi lại."""
    remote = remote_of(manifest)
    entry = _COMPUTERS.get(remote["computer"]) if remote and _COMPUTERS is not None else None
    if entry is None:
        return None
    # Cả phiên nghe và đêm nghe, như điện thoại (Store.kt): máy kia gộp theo id, thống kê nghe hai máy khớp nhau.
    try:
        reply = json.loads(_request(_base(entry), "POST", f"/sync/v1/books/{remote['book']}/state", entry["token"], state,
                                    timeout=timeout).decode("utf-8"))
    except (RemoteError, ValueError):
        return None
    return reply if isinstance(reply, dict) else None


def fetch(package: Path, relative: str, manifest: dict[str, Any], *, quiet: bool = True) -> Path | None:
    """Tải một file của sách trên máy khác vào thư mục đệm của nó, trả đường dẫn; máy kia không trả lời thì None (`quiet` False:
    `RemoteError` đi lên - lời báo nói tên máy và lý do)."""
    try:
        files = (manifest.get("package") or {}).get("files") or {}
        item = files.get(relative) if isinstance(files, dict) else None
        if not isinstance(item, dict):
            item = next((c for c in manifest.get("chapters", []) if c.get("file") == relative), None)
        size = item.get("size") if isinstance(item, dict) else None
        size = size if type(size) is int and size >= 0 else None
        return _save(Path(package), relative, manifest, size=size)
    except RemoteError:
        if not quiet:
            raise
        return None


_SOON: set[str] = set()


def fetch_soon(package: Path, relatives: list[str], manifest: dict[str, Any]) -> None:
    """Đệm ở nền các file `relatives` (chữ đọc theo của chương vừa nghe) - không chặn người gọi, mỗi file một lượt đang chạy."""
    for relative in relatives:
        key = str(Path(package) / relative)
        with _RECORD_LOCK:
            if key in _SOON:
                continue
            _SOON.add(key)

        def run(relative: str = relative, key: str = key) -> None:
            try:
                fetch(package, relative, manifest)
            finally:
                with _RECORD_LOCK:
                    _SOON.discard(key)

        threading.Thread(target=run, name="remote-fetch-soon", daemon=True).start()


# ---- tải trọn cuốn về máy này ("Tải về máy", như điện thoại) ---------------------------------------------------------------

DOWNLOAD_FILE = "download.json"  # file nào đã tải theo phiên bản nào của sách (file không có cỡ trong book.json), file máy kia không có
CHUNK = 64 * 1024  # nhỏ: mạng nhỏ giọt thì cờ huỷ vẫn được kiểm sau mỗi ngần ấy byte
_RECORD_LOCK = threading.Lock()
_FILE_LOCKS: dict[str, threading.Lock] = {}


class Cancelled(Exception):
    """Người dùng bấm dừng giữa lúc đang tải một file."""


def _entry_of(book: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """(máy đã ghép giữ cuốn này, mã cuốn ở máy ấy); thôi ghép rồi thì `RemoteError`."""
    remote = remote_of(book)
    entry = _COMPUTERS.get(remote["computer"]) if remote and _COMPUTERS is not None else None
    if entry is None:
        raise RemoteError("Máy này không còn ghép với máy giữ cuốn này - ghép lại rồi thử lại")
    return entry, remote["book"]


def _record(package: Path) -> dict[str, Any]:
    try:
        data = json.loads((package / DOWNLOAD_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data = data if isinstance(data, dict) else {}
    return {key: data[key] if isinstance(data.get(key), dict) else {} for key in ("files", "absent")}


def _note(package: Path, relative: str, version: Any, *, absent: bool = False) -> None:
    """Ghi file `relative` đã tải (hay máy kia không có) ở phiên bản `version` của sách."""
    with _RECORD_LOCK:
        data = _record(package)
        data["absent" if absent else "files"][relative] = version
        data["files" if absent else "absent"].pop(relative, None)
        atomic_write_json(package / DOWNLOAD_FILE, data)


def _etag_file(temporary: Path) -> Path:
    """Nơi ghi phiên bản (ETag) của file nguồn mà phần `.part` đang giữ - `<tên>.part.etag`, cạnh nó."""
    return temporary.with_name(temporary.name + ".etag")


def _resume_point(temporary: Path, size: int | None) -> tuple[int, str]:
    """(số byte, ETag) của phần `.part` dở có thể tải tiếp; (0, "") khi không: không biết `size`, phần dở rỗng / đã đủ, hoặc không rõ nó
    thuộc phiên bản nào của file (không có ETag ghi cạnh - không ai bảo đảm đuôi tải sau khớp với đầu này)."""
    try:
        have = temporary.stat().st_size
        tag = _etag_file(temporary).read_text(encoding="utf-8").strip()
    except OSError:
        return 0, ""
    return (have, tag) if size is not None and tag and 0 < have < size else (0, "")


def _save(package: Path, relative: str, book: dict[str, Any], *, size: int | None = None,
          progress: Callable[[int], None] | None = None, cancelled: Callable[[], bool] | None = None) -> Path:
    """Tải một file của sách trên máy khác vào thư mục của cuốn: ghi ra `<tên>.part` từng khúc rồi mới đổi tên - đứt giữa chừng thì
    file cũ (nếu có) vẫn nguyên, không bao giờ có file dở mang tên thật. `size`: cỡ book.json ghi (khác thì không nhận). Biết `size` thì
    phần `.part` dở (máy kia tắt giữa chừng, người dùng bấm dừng) được GIỮ và lần sau tải tiếp bằng `Range` + `If-Range` (ETag lưu cạnh
    phần dở) - chương lớn trên Wi-Fi yếu không phải tải lại từ đầu, và file nguồn đã đổi (máy kia dựng lại chương) thì tải lại từ đầu thay
    vì ghép đầu cũ với đuôi mới; máy kia không hiểu `Range` thì cũng tải lại từ đầu. `progress(số byte vừa nhận)` (âm: bỏ phần dở đã tính),
    `cancelled()`: cho việc tải cả cuốn. Lỗi: `RemoteError` (hay `Cancelled`); máy kia ngừng trả lời giữa chừng thì nói tên máy ấy (`_cut`)."""
    from .peer_paths import canonical, safe_relative
    if not safe_relative(relative):
        raise RemoteError("Tên file lạ trong sách")
    from .peer_limits import DISK_MARGIN, file_budget
    try:
        limit = file_budget(relative, size)
    except ValueError as error:
        raise RemoteError(str(error), status=413) from error
    entry, book_key = _entry_of(book)
    target = canonical(package / relative)
    if not target.is_relative_to(canonical(package)):
        raise RemoteError("Tên file lạ trong sách")
    with _RECORD_LOCK:
        lock = _FILE_LOCKS.setdefault(str(target), threading.Lock())
    with lock:  # bấm nghe đúng chương đang tải nền: một người ghi file `.part`
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".part")
        endpoint = _base(entry)
        keep = False
        try:
            have, tag = _resume_point(temporary, size)
            for _attempt in range(2):
                again = False
                with _open(endpoint, "GET", f"/sync/v1/books/{book_key}/files/{quote(relative)}", entry["token"], timeout=FILE_TIMEOUT,
                           extra={"Range": f"bytes={have}-", "If-Range": tag} if have else None, passthrough=bool(have)) as (response, _seen):
                    if response.status >= 400:
                        if response.status == 416:
                            # Phần dở không còn là đầu của file nào bên máy kia (dài hơn file hiện có): bỏ, hỏi lại cả file.
                            if progress is not None:
                                progress(-have)
                            have, tag = 0, ""
                            continue
                        try:
                            from .peer_limits import ERROR_BYTES, check_json
                            data = _read(response, limit=ERROR_BYTES)
                            check_json(data)
                            message = json.loads(data.decode("utf-8")).get("error")
                        except (ValueError, AttributeError):
                            message = ""
                        raise RemoteError(message or f"Máy kia trả lỗi {response.status}", status=response.status)
                    sent = (response.getheader("ETag") or "").strip()
                    if have and not (response.status == 206 and re.match(rf"bytes {have}-", response.getheader("Content-Range") or "")
                                     and sent == tag):
                        # Máy kia gửi cả file (không hiểu Range, hay file đã đổi): bỏ phần dở, tải từ đầu. Nó trả đuôi 206 mà ETag
                        # không khớp (bỏ qua If-Range) thì đuôi ấy là của file khác - bỏ luôn, hỏi lại không kèm Range.
                        if progress is not None:
                            progress(-have)
                        again = response.status == 206
                        have, tag = 0, ""
                    if again:
                        continue
                    expected = response.length
                    received = 0
                    if expected is not None and expected > limit - have:
                        raise RemoteError("File vượt giới hạn tải; bạn hãy kiểm tra lại máy gửi sách.", status=413)
                    try:
                        with temporary.open("ab" if have else "wb") as sink:
                            if not have:
                                if sent:  # ghi SAU khi cắt `.part`: dở dang rồi thì phần cũ không bao giờ mang ETag mới
                                    _etag_file(temporary).write_bytes(sent.encode("utf-8"))
                                else:
                                    _etag_file(temporary).unlink(missing_ok=True)
                            while chunk := _read(response, min(CHUNK, limit - have - received + 1)):
                                if cancelled is not None and cancelled():
                                    keep = size is not None
                                    raise Cancelled
                                if len(chunk) > limit - have - received:
                                    raise RemoteError("File vượt giới hạn tải; bạn hãy kiểm tra lại máy gửi sách.", status=413)
                                if shutil.disk_usage(target.parent).free < DISK_MARGIN + len(chunk):
                                    raise RemoteError("Máy không đủ chỗ trống; bạn hãy dọn bớt rồi tải lại.", status=507)
                                sink.write(chunk)
                                received += len(chunk)
                                if progress is not None:
                                    progress(len(chunk))
                    except RemoteError as problem:
                        if problem.status is None:
                            keep = size is not None
                            raise RemoteError(_cut(endpoint)) from problem
                        raise
                    if received < expected if expected is not None else size is not None and have + received < size:
                        keep = size is not None  # đứt giữa chừng mà máy kia đóng êm (tắt máy): phần đã nhận giữ lại cho lần tải tiếp
                        raise RemoteError(_cut(endpoint))
                break
            if size is not None and temporary.stat().st_size != size:
                raise RemoteError("File tải về không đủ - thử lại")
            from .audio_revision import expected, matches
            if not matches(temporary, size, expected(book, relative)):
                raise RemoteError("Bản thu đã đổi trong lúc tải; bạn hãy tải lại.")
            _replace_with_retry(temporary, target)
        finally:
            if not keep:
                temporary.unlink(missing_ok=True)
                _etag_file(temporary).unlink(missing_ok=True)
    _note(package, relative, book.get("version"))
    return target


def wanted(book: dict[str, Any]) -> list[tuple[str, int | None]]:
    """Mọi file cuốn này cần để nghe trọn khi máy kia đã tắt, kèm cỡ book.json ghi (None khi không ghi): audio + chữ đọc theo của các
    chương đã có, chữ các chương chỉ-có-chữ, dàn nhân vật, câu mẫu giọng, bài nhạc nền. Bìa đã tải lúc dựng cuốn (`_refresh_book`)."""
    files: dict[str, int | None] = {}

    def add(name: Any, size: Any = None) -> None:
        if isinstance(name, str) and name and name not in files:
            from .peer_paths import safe_relative
            if not safe_relative(name):
                raise RemoteError("Đường dẫn trong sách không hợp lệ; bạn hãy kiểm tra lại máy gửi sách.")
            files[name] = int(size) if isinstance(size, (int, float)) and not isinstance(size, bool) and size > 0 else None

    for chapter in book.get("chapters") or []:
        if not isinstance(chapter, dict):
            continue
        if chapter.get("available") and chapter.get("file"):
            add(chapter["file"], chapter.get("size"))
            add(chapter.get("script"))
        add(chapter.get("text"))
    add(book.get("cast"))
    for sample in book.get("samples") or []:
        add(sample)
    from .. import book_volumes
    for volume in book_volumes.volumes_of(book):
        if volume.get("cover"):
            name = volume["cover"].get("file")
            if not isinstance(name, str) or not book_volumes.COVER_FILE.fullmatch(name):
                raise RemoteError("Đường dẫn bìa quyển không hợp lệ.")
            add(name)
    music = book.get("music") if isinstance(book.get("music"), dict) else {}
    for name, info in (music.get("tracks") or {}).items() if isinstance(music.get("tracks"), dict) else ():
        add(name, info.get("size") if isinstance(info, dict) else None)
    from .peer_limits import JOB_BYTES, JOB_FILES, file_budget
    try:
        if len(files) > JOB_FILES or sum(file_budget(name, size) for name, size in files.items()) > JOB_BYTES:
            raise ValueError("Cuốn sách vượt giới hạn tải; bạn hãy kiểm tra lại máy gửi sách.")
    except ValueError as error:
        raise RemoteError(str(error), status=413) from error
    return list(files.items())


def missing(package: Path, book: dict[str, Any]) -> list[tuple[str, int | None]]:
    """Các file trong `wanted` máy này còn thiếu: chưa có, khác cỡ book.json ghi (chương thu lại), hay - file không ghi cỡ - tải
    từ phiên bản trước của sách. File máy kia báo không có (ở đúng phiên bản này) thì thôi."""
    record, version = _record(package), book.get("version")
    out = []
    for relative, size in wanted(book):
        if record["absent"].get(relative, ...) == version:
            continue
        try:
            found = (package / relative).stat().st_size
        except OSError:
            out.append((relative, size))
            continue
        from .audio_revision import expected, matches
        digest = expected(book, relative)
        stale = not matches(package / relative, size, digest) if digest else ((found != size) if size is not None else record["files"].get(relative, ...) != version)
        if stale:
            out.append((relative, size))
    return out


def _part_size(package: Path, relative: str, size: int | None) -> int:
    """Phần `.part` dở của một file (lần tải trước đứt giữa chừng, `_save` giữ lại để tải tiếp bằng Range; chỉ tính khi còn biết nó thuộc phiên bản nào): số byte đã có, 0 khi không dùng được."""
    return _resume_point(package / (relative + ".part"), size)[0]


def _bytes_done(package: Path, files: list[tuple[str, int | None]], left: list[tuple[str, int | None]]) -> int:
    """Byte đã có thật: các file đủ + phần dở của các file còn thiếu."""
    total = sum(size or 0 for _name, size in files)
    return total - sum(size or 0 for _name, size in left) + sum(_part_size(package, name, size) for name, size in left)


class Downloads:
    """Tải trọn những cuốn "Trên máy khác" về máy này ở nền ("Tải về máy" - như điện thoại tải sách của máy tính): từng file một,
    file đã có (đúng cỡ, đúng phiên bản) thì bỏ qua, nên dừng giữa chừng - người dùng bấm dừng, máy kia tắt, app đóng - rồi bấm tải
    tiếp chỉ lấy phần còn thiếu. Xong thì cuốn nghe được trọn khi máy kia đã tắt (`packages._file` thấy file trên đĩa)."""

    def __init__(self) -> None:
        self._jobs: dict[str, dict[str, Any]] = {}
        self._auto: dict[str, int] = {}  # số lần tự tải tiếp của mỗi cuốn (từ lần người dùng bấm gần nhất)
        self._lock = threading.Lock()

    def status(self, package: Path) -> dict[str, Any]:
        """{"state": "none" | "running" | "done" | "failed" | "cancelled", "files", "filesDone", "bytes", "bytesDone", "error"}.
        Không đang tải: tính theo đĩa - đủ file là "done" kể cả sau khi mở lại app."""
        from .packages import manifest

        package = Path(package).resolve()
        with self._lock:
            job = self._jobs.get(str(package))
            if job is not None and job["state"] == "running":
                return {key: value for key, value in job.items() if key not in ("stop", "computer")}
        book = manifest(package)
        files, left = wanted(book), missing(package, book)
        total = sum(size or 0 for _name, size in files)
        state = "done" if not left else job["state"] if job is not None and job["state"] in ("failed", "cancelled") else "none"
        return {"state": state, "files": len(files), "filesDone": len(files) - len(left), "bytes": total,
                "bytesDone": _bytes_done(package, files, left), "error": job["error"] if state == "failed" else "",
                # đứt vì mất kết nối với máy kia (không phải lỗi ổ đĩa): máy kia lên lại thì tự tải tiếp (`resume_interrupted`)
                "retry": state == "failed" and bool(job.get("retry"))}

    def start(self, package: Path, *, wait: bool = False, auto: bool = False) -> dict[str, Any]:
        """Bắt đầu (hay tải tiếp) cả cuốn; đang tải thì thôi. `wait`: tải ngay trong luồng này (bài thử). `auto`: máy tự tải tiếp
        (`resume_interrupted`), không phải người dùng bấm."""
        from .packages import manifest

        package = Path(package).resolve()
        if not auto:
            self._auto.pop(str(package), None)
        book = manifest(package)
        _entry_of(book)  # thôi ghép rồi: nói ngay, không mở việc nền
        with self._lock:
            running = self._jobs.get(str(package))
            if running is not None and running["state"] == "running":
                return {key: value for key, value in running.items() if key not in ("stop", "computer")}
            files, left = wanted(book), missing(package, book)
            total = sum(size or 0 for _name, size in files)
            job = {"state": "running", "files": len(files), "filesDone": len(files) - len(left), "bytes": total,
                   "bytesDone": _bytes_done(package, files, left), "error": "", "stop": threading.Event(),
                   "computer": (remote_of(book) or {}).get("computer", "")}
            self._jobs[str(package)] = job
        if wait:
            self._run(package, book, left, job)
        else:
            threading.Thread(target=self._run, args=(package, book, left, job), name="remote-download", daemon=True).start()
        return self.status(package)

    def resume_interrupted(self, package: Path, reachable: Callable[[str], bool], *, every: float = 10.0, limit: int = 5) -> bool:
        """Lần tải đứt vì mất kết nối với máy kia (`retry`): máy kia trả lời lại (`reachable(mã máy)`) thì tải tiếp luôn, không đợi người dùng
        bấm - như phần sửa tự gửi lại khi tới được máy ấy. Hỏi nhiều nhất mỗi `every` giây, và tối đa `limit` lần tự tải tiếp cho tới khi người
        dùng bấm. Trả True nếu vừa bắt đầu tải tiếp."""
        key = str(Path(package).resolve())
        with self._lock:
            job = self._jobs.get(key)
            if job is None or job["state"] != "failed" or not job.get("retry") or self._auto.get(key, 0) >= limit:
                return False
            if time.monotonic() - job.get("probed", float("-inf")) < every:
                return False
            job["probed"] = time.monotonic()
            computer = job["computer"]
        if not reachable(computer):
            return False
        self._auto[key] = self._auto.get(key, 0) + 1
        try:
            self.start(Path(key), auto=True)
        except RemoteError:
            return False
        return True

    def cancel(self, package: Path) -> dict[str, Any]:
        """Dừng tải: các file đã xong giữ lại, file đang tải dở giữ phần đã nhận để tải tiếp."""
        with self._lock:
            job = self._jobs.get(str(Path(package).resolve()))
            if job is not None:
                job["stop"].set()
        return self.status(package)

    def cancel_computer(self, computer: str) -> None:
        """Thôi ghép một máy: dừng mọi cuốn của máy ấy đang tải (thư mục của chúng sắp bị xoá)."""
        with self._lock:
            for job in self._jobs.values():
                if job["computer"] == computer:
                    job["stop"].set()

    def _run(self, package: Path, book: dict[str, Any], left: list[tuple[str, int | None]], job: dict[str, Any]) -> None:
        def received(count: int) -> None:
            job["bytesDone"] += count

        state, error = "done", ""
        try:
            for relative, size in left:
                if job["stop"].is_set():
                    raise Cancelled
                before = job["bytesDone"] - _part_size(package, relative, size)  # `bytesDone` đã tính phần dở của file này
                try:
                    _save(package, relative, book, size=size, progress=received, cancelled=job["stop"].is_set)
                except RemoteError as problem:
                    if problem.status != 404:
                        raise
                    _note(package, relative, book.get("version"), absent=True)  # máy kia không có file này: thiếu nó vẫn nghe được
                job["bytesDone"] = before + (size or 0)
                job["filesDone"] += 1
        except Cancelled:
            state = "cancelled"
        except RemoteError as problem:
            state, error = "failed", str(problem)
            job["retry"] = problem.status is None  # không tới được / đứt giữa chừng: thử lại được khi máy kia lên
        except OSError as problem:
            state, error = "failed", f"Không ghi được vào ổ đĩa của máy này ({problem.strerror or problem})"
        with self._lock:
            job["state"], job["error"] = state, error


# ---- gửi phần sửa về máy giữ sách (như điện thoại gửi về máy tính - EditsSync.kt, edits_inbox.py) -----------------------

EDITS_STATE = "sync_edits.json"  # = EditsSync.STATE_FILE: kết quả lần gửi gần nhất
_SEND_LOCK = threading.Lock()


def sends_edits(book: dict[str, Any]) -> bool:
    """Cuốn này của một MÁY TÍNH đã ghép: sửa được ở máy này, phần sửa gửi về máy ấy (máy ấy nhận như từ điện thoại - hộp thư,
    xung đột, quyền điều khiển sản xuất). Cuốn của điện thoại chia sẻ thư viện thì không: sửa ở điện thoại ấy."""
    remote = remote_of(book)
    entry = _COMPUTERS.get(remote["computer"]) if remote and _COMPUTERS is not None else None
    return bool(entry) and entry.get("kind") == "computer"


def _last_sent(package: Path) -> dict[str, Any] | None:
    try:
        data = json.loads((package / EDITS_STATE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def edits_state(package: Path) -> dict[str, Any]:
    """`editsSync` của cuốn (cùng hình dạng điện thoại trả - ui/src/shared/editsSync.ts): số thay đổi CHƯA gửi (gửi xong là gỡ khỏi
    lớp sửa, nên số còn lại chính là phần chưa tới máy kia) và kết quả lần gửi gần nhất."""
    last = _last_sent(package)
    return {"pending": pending_changes(package), "last": {key: value for key, value in last.items() if key != "kept"} if last else None}


def _sent_marks(package: Path) -> dict[str, Any]:
    """`book_edits.sent_marks` của các lần gửi trước (nằm trong `sync_edits.json`, khoá `kept`): cách đọc, danh sách phát đã tới máy kia mà vẫn nằm ở đây."""
    kept = (_last_sent(package) or {}).get("kept")
    return kept if isinstance(kept, dict) else {}


def pending_changes(package: Path, edits: dict[str, Any] | None = None) -> int:
    """Số thay đổi CHƯA tới máy kia: lớp sửa trừ phần đã gửi mà vẫn giữ lại ở đây (cách đọc, nhạc đã chọn), cộng phần đã gửi rồi người nghe
    bỏ đi mà máy kia chưa biết (`book_edits.removed_marks`)."""
    edits = book_edits.load(package) if edits is None else edits
    marks = _sent_marks(package)
    return book_edits.count(book_edits.unmarked(edits, marks)) + book_edits.count_removed(book_edits.removed_marks(edits, marks))


def sent_wish_marks(package: Path, section: str, keys: list[str], requested_at: float | None = None) -> dict[str, float]:
    """{khoá: lần bấm} của các thao tác ĐÃ GỬI về máy giữ sách mà máy này còn giữ biên nhận (sổ `wishes` của `book_edits.sent_marks`).
    `requested_at` cho trước: chỉ những khoá đúng lần bấm ấy."""
    receipts = (_sent_marks(package).get("wishes") or {}).get(section) or {}
    return {key: float(receipts[key]) for key in dict.fromkeys(keys)
            if key in receipts and (requested_at is None or abs(float(receipts[key]) - requested_at) < 1e-6)}


def retract_wish(package: Path, section: str, keys: list[str], requested_at: float | None = None) -> list[str]:
    """Người nghe hoàn tác một thao tác đã gửi đi (và vì thế đã gỡ khỏi lớp sửa): đổi biên nhận của nó thành lời nhờ máy giữ sách rút đúng
    thao tác ấy (`book_edits.retract_sent`) - đi theo lần gửi kế. `requested_at` trống: lần bấm đang ghi trong biên nhận. Trả các khoá
    đã nhận; rỗng = không có biên nhận khớp (đã bị lần bấm sau thay, hay chưa từng gửi)."""
    with _SEND_LOCK:
        marks = _sent_marks(package)
        done: list[str] = []
        here = (book_edits.load(package).get("wishes") or {}).get(section) or {}  # lần bấm sau của chính khoá này còn ở đây: nó mới là cái đang chờ, không rút nhầm
        for key, at in sent_wish_marks(package, section, [key for key in keys if key not in here], requested_at).items():
            marks, took = book_edits.retract_sent(marks, section, [key], at)
            done.extend(took)
        if done:
            _remember_send(package, {**(_last_sent(package) or {}), "kept": marks})
        return done


def _remember_send(package: Path, state: dict[str, Any]) -> None:
    if "kept" not in state and _sent_marks(package):
        state = {**state, "kept": _sent_marks(package)}  # lần gửi lỗi không làm quên cái đã gửi trước đó
    atomic_write_json(package / EDITS_STATE, state)


def send_edits(package: Path) -> dict[str, Any]:
    """Gửi lớp sửa của cuốn về máy giữ nó - đúng gói điện thoại gửi (edits.json, bìa, bài nhạc ghim; edits_inbox.read_package kiểm)
    qua `POST /sync/v1/books/<mã>/edits`. Máy kia nhận xong: lấy lại bản mới của sách (đã mang các sửa ấy) rồi gỡ đúng những gì đã gửi
    khỏi lớp sửa của máy này (`book_edits.subtract`). Lỗi: ghi lại (lớp sửa giữ nguyên, lần sau gửi lại) rồi `RemoteError`.
    Trả `edits_state` mới."""
    from .edits_inbox import MAX_PACKAGE_BYTES, sender_label
    from .packages import manifest

    package = Path(package).resolve()
    with _SEND_LOCK:
        book = manifest(package)
        edits = book_edits.load(package)
        marks = _sent_marks(package)
        removed = book_edits.removed_marks(edits, marks)  # đã gửi rồi người nghe bỏ đi: báo máy kia gỡ theo
        if book_edits.is_empty(edits) and not removed:
            return edits_state(package)
        outgoing = package / ".edits_out.zip"
        try:
            try:
                entry, book_key = _entry_of(book)
                members = book_edits.layer_files(package, edits)
                if removed:
                    members[book_edits.REMOVED_FILE] = book_edits.dump_removed(removed)
                cover = members[book_edits.EDITS_COVER].read_bytes() if book_edits.EDITS_COVER in members else None
                with zipfile.ZipFile(outgoing, "w", zipfile.ZIP_STORED) as archive:
                    for name, item in members.items():
                        if isinstance(item, bytes):
                            archive.writestr(name, item)
                        else:
                            archive.write(item, name)
                if outgoing.stat().st_size > MAX_PACKAGE_BYTES:
                    raise RemoteError("Phần sửa quá lớn để gửi một lần - bớt bài nhạc đã chọn rồi gửi lại")
                with _open(_base(entry), "POST", f"/sync/v1/books/{book_key}/edits", entry["token"], timeout=120,
                           upload=(outgoing, "application/zip")) as (response, _seen):
                    from .peer_limits import check_json
                    data = _read(response)
                    check_json(data)
                    reply = json.loads(data.decode("utf-8"))
                if not isinstance(reply, dict):
                    raise ValueError
            except book_edits.EditsError as error:
                raise RemoteError(str(error)) from error
            except (ValueError, UnicodeDecodeError) as error:
                raise RemoteError("Máy kia trả lời không hiểu được") from error
            except OSError as error:
                raise RemoteError(f"Không đóng được gói phần sửa ({error.strerror or error})") from error
        except RemoteError as error:
            _remember_send(package, {"state": "error", "at": time.time(), "error": str(error)})
            raise
        finally:
            outgoing.unlink(missing_ok=True)
        # Bản mới của máy kia đã mang các sửa: lấy về TRƯỚC khi gỡ lớp sửa để không chớp bản cũ. Không lấy được (mạng đứt ngay sau lúc gửi) thì
        # lớp sửa ở LẠI - gỡ đi là sách quay về tên / bìa cũ, trông như phần sửa của người nghe biến mất; lần gửi kế (máy kia nhận lại thì
        # chỉ bỏ qua những gì đã giống) lấy được bản mới rồi mới gỡ.
        fetched = _reload(package, entry, book)
        if fetched:
            book_edits.subtract(package, edits, cover)
        _remember_send(package, {
            "state": "sent", "at": time.time(), "fetched": fetched,
            "kept": book_edits.sent_marks(edits, book_edits.forget_marks(marks, removed)),
            **{key: int(reply.get(key) or 0) for key in ("applied", "skipped", "requests", "waiting", "studio", "skippedWishes", "withdrawn")},
            "conflicts": [sender_label(item, entry["name"]) for item in reply.get("conflicts") or [] if isinstance(item, dict) and item.get("label")],
        })
        return edits_state(package)


def _reload(package: Path, entry: dict[str, Any], book: dict[str, Any]) -> bool:
    """Lấy lại book.json + bìa của cuốn từ máy kia, và chữ đọc theo / dàn nhân vật đã giữ trên máy này (tên nhân vật, tên chương
    trong đó vừa đổi theo phần sửa). Không tới được máy kia thì thôi (False) - lần làm mới thư viện sau lấy. True: lấy đủ."""
    remote = remote_of(book) or {}
    try:
        _refresh_book(entry, remote["computer"], package.parent, remote["book"], package)
        fresh = json.loads((package / MANIFEST).read_text(encoding="utf-8"))
    except (RemoteError, ValueError, KeyError, OSError):
        return False
    for relative, size in wanted(fresh):
        if size is None and (package / relative).is_file():
            try:
                _save(package, relative, fresh)
            except RemoteError:
                return False
    return True
