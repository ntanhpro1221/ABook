"""Luật R2 (soát thiết kế 10-11, DESIGN.md 5.5) cho Qt: chữ số đều độ rộng (`tnum`) chỉ cho số đổi tại chỗ và cột số của bảng.

Gắn `tnum` vào chữ chạy làm "1" hở hai bên ("1 0 phút", "còn 2 9 phút", "4/1 0 chương"). Số đổi tại chỗ đi qua ClockLabel.qml; mọi chỗ
khác phải nằm trong danh sách có tên dưới đây VÀ dòng ấy mang chú thích `// tnum-ok: <lý do>`.
"""
from __future__ import annotations

import re
from pathlib import Path

QML = Path(__file__).resolve().parents[1] / "desktop_qt" / "qml"

CLOCK = "ClockLabel.qml"
# File: lý do. Mỗi dòng tnum trong các file này còn phải tự ghi `// tnum-ok:`.
ALLOWED = {
    "ImportChapters.qml": "cột số thứ tự và số chữ của bảng chương nhập",
    "NewChapters.qml": "cột số thứ tự và số chữ / ký tự của bảng tệp",
    "StudioChapterRow.qml": "cột số chương, độ dài, đã xong của bảng chương Studio",
    "ProjectRow.qml": "cột 'cập nhật' của bảng dự án",
    "ProjectScreen.qml": "cột giờ của nhật ký việc",
    "Button.qml": "nhãn nút mang phần trăm tự đổi (tabular: true), không phải chữ chạy",
}
# Chỗ bật chế độ tabular của VoiceNote: chỉ cho chữ có phần trăm tự đổi.
TABULAR_USERS = {"VoiceModule.qml": "phần trăm tải giọng đổi tại chỗ", "MusicTrackDetail.qml": "phần trăm tải nhạc trên nút Dừng tải đổi tại chỗ"}

TNUM = re.compile(r'"tnum"')
TABULAR = re.compile(r"\btabular\s*:\s*true\b")


def code(line: str) -> str:
    return line.split("//", 1)[0]



# Lead34 approved these exact changing-number bindings. A named file alone
# grants no exception: owner, shown value, font property and review must match.
IN_PLACE = {'BookPage.qml': {'23424f81d057f105a213efd01a5f6cf2f7ed3ca6cb7aef0d4783b86cdec1780b': 'heard and remaining listening time'}, 'FindInBook.qml': {'8f44caa1ea7a4032bffb887d84f81bbf722b0115e514c88772045f44fd50cc51': 'asynchronous search scanned and found counts'}, 'OtherComputersRow.qml': {'821e548ed5dab81723283aaff1a92859aec895b2f550d04ba5b506ab7bffb43f': 'paired-device wake countdown', '41bce95c282110e59b2ff6e4b95027c6032f67831cec10ea88393bd381bbd3ce': 'paired-device last-seen clock', '19064ad994e68e1d4d112e59aa8f0e0a69fbb7d3d63f70c2b034b3a415e222fd': 'book download percentage'}, 'PhoneSyncDevice.qml': {'ce9c0e0f6bba08c3871cc091a206708b8f4b02d878596bca781d7ccfc02bb3b1': 'last-seen summary on this paired device only', 'e554b952ba9b0bc6cd88913ce932221d94a139841e9cdfeaac755e01d59ff25d': 'paired-device last-seen clock'}, 'SettingsDevices.qml': {'955339c0306cea469f9c553164b0129e7273e88a71aa76d8cc9656490d29911e': 'remote playback volume percentage'}}

def in_place_lines(name: str, text: str) -> set[int]:
    import hashlib
    import importlib.util
    import sys
    detector = Path(__file__).resolve().parents[1] / "desktop_qt/tools/check_ticks.py"
    spec = importlib.util.spec_from_file_location("reviewed_ticks", detector)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(detector.parent))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
    allowed = IN_PLACE.get(name, {})
    found = set()
    for node in module.walk(module.tree(text)):
        if node.kind != "type" or node.name not in ("Text", "DevicesFold"):
            continue
        shown = "text" if node.name == "Text" else "summary"
        value = node.props.get(shown, ("", 0))[0]
        for feature in ("font.features", "summaryFont.features"):
            expression, line = node.props.get(feature, ("", 0))
            key = "\0".join((node.name, shown, value, feature, expression))
            if hashlib.sha256(key.encode("utf-8")).hexdigest() in allowed:
                found.add(line)
    return found

def offenders(name: str, text: str) -> list[str]:
    if name == CLOCK:
        return []
    found = []
    reviewed = in_place_lines(name, text) if name in IN_PLACE else set()
    for number, line in enumerate(text.split("\n"), 1):
        if TNUM.search(code(line)) and not ((name in ALLOWED or number in reviewed) and "// tnum-ok:" in line):
            found.append(f"{name}:{number}: {line.strip()[:100]}")
        if TABULAR.search(code(line)) and name not in TABULAR_USERS:
            found.append(f"{name}:{number}: tabular: true ngoài danh sách - {line.strip()[:80]}")
    return found


def test_tnum_only_in_clock_label_and_named_table_cells():
    found = [o for path in sorted(QML.rglob("*.qml")) for o in offenders(path.relative_to(QML).as_posix(), path.read_text(encoding="utf-8"))]
    assert found == [], "tnum ngoài ClockLabel và cột số có tên (số trong câu phải là số tỉ lệ):\n" + "\n".join(found)


def test_named_exceptions_still_use_tnum():
    for name in [*ALLOWED, CLOCK]:
        text = (QML / name).read_text(encoding="utf-8")
        assert TNUM.search(text), f"{name} không còn tnum: bỏ khỏi ALLOWED"
    for name in TABULAR_USERS:
        assert TABULAR.search((QML / name).read_text(encoding="utf-8")), f"{name} không còn tabular: true"


def test_rule_sees_tnum_and_nothing_else():
    assert offenders("BookPage.qml", 'Text {\n    font.features: { "tnum": 1 }\n}') == ['BookPage.qml:2: font.features: { "tnum": 1 }']
    assert offenders("NewChapters.qml", 'font.features: { "tnum": 1 }') != []           # có tên nhưng thiếu chú thích
    assert offenders("NewChapters.qml", 'font.features: { "tnum": 1 }   // tnum-ok: cột số') == []
    assert offenders("BookPage.qml", '// tnum chỉ ở ClockLabel\nText { text: "tnumber" }') == []
    assert offenders(CLOCK, 'font.features: {"tnum": 1}') == []
    assert offenders("SleepWindow.qml", "Select { tabular: true }") != []


def test_reviewed_live_bindings_do_not_allow_unreviewed_prose():
    for name, bindings in IN_PLACE.items():
        text = (QML / name).read_text(encoding="utf-8")
        lines = in_place_lines(name, text)
        assert len(lines) == len(bindings)
        assert all("// tnum-ok:" in text.splitlines()[line - 1] for line in lines)
        assert not offenders(name, text)
        assert offenders(name, text.replace("// tnum-ok:", "// removed review:"))
    assert offenders("BookPage.qml", 'Text { font.features: {"tnum": 1}; text: "12 chapters" } // tnum-ok: live')
    assert offenders("Unreviewed.qml", 'Text { font.features: {"tnum": 1}; text: Math.floor(progress * 100) + "%" } // tnum-ok: live')
