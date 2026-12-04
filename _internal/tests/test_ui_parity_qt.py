"""docs/UI_PARITY_QT.md (bảng lệch chữ / icon / bo góc giữa web máy tính và bản Qt) phải khớp mã nguồn - sinh bằng scripts/ui_parity_qt.py.

Chữ và icon lệch được báo cáo trong file chứ không làm test hỏng; riêng bo góc là luật cứng như web (radiusRules.test.ts) và điện thoại
(RadiusRulesTest.kt): QML chỉ dùng token của Theme.qml, tròn hay không bo.
"""
import importlib.util
import sys
import time
from dataclasses import replace
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "ui_parity_qt.py"


def _tool():
    spec = importlib.util.spec_from_file_location("ui_parity_qt", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["ui_parity_qt"] = module  # @dataclass tra cứu module của lớp qua sys.modules
    spec.loader.exec_module(module)
    return module


def test_ui_parity_qt_doc_is_up_to_date():
    tool = _tool()
    assert tool.main(["--check"]) == 0, "docs/UI_PARITY_QT.md lệch mã nguồn: chạy scripts/ui_parity_qt.py"


def test_ui_parity_qt_doc_uses_lf_and_keeps_markers():
    tool = _tool()
    raw = tool.DOC.read_bytes()
    assert b"\r" not in raw
    text = raw.decode("utf-8")
    assert text.count(tool.BEGIN) == 1 and text.count(tool.END) == 1


@pytest.mark.parametrize("side", ["Web", "Qt", "Android"])
def test_cast_history_copy_drift_fails_even_after_report_regeneration(side):
    tool = _tool()
    scans = {"Web": tool.web_scan(), "Qt": tool.qt_scan(), "Android": tool.up.native_scan()}
    scan = scans[side]
    file = {"Web": "ui/src/studio/CastHistory.tsx", "Qt": "desktop_qt/qml/CastHistory.qml",
            "Android": tool.up.NATIVE_ROOT + "studio/CastHistoryPanel.kt"}[side]
    assert any(item.file == file and item.text == "Hoàn tác" for item in scan.items)
    scan.items = [replace(item, text="Sai nhãn") if item.file == file and item.text == "Hoàn tác" else item for item in scan.items]
    findings = tool.action_findings(scans["Web"], scans["Qt"], scans["Android"])
    assert any("cast-history" in finding and side in finding for finding in findings)


def test_qt_end_ellipsis_is_a_hard_rule_even_for_status_and_placeholder_copy():
    tool = _tool()
    qt = tool.QtScan()
    qt.items = [tool.Item("qt", "Example.qml", i, text, "text") for i, text in enumerate(
        ("Loading…", "Save as...", "Find…", "…", "Ready"), 1)]
    findings = tool.ellipsis_findings(qt)
    assert len(findings) == 3
    assert all(any(label in p for p in findings) for label in ("Loading…", "Save as...", "Find…"))


def test_ui_parity_qt_is_deterministic():
    tool = _tool()
    assert tool.render_body() == tool.render_body()


def test_qt_scan_keeps_snapshots_fresh_after_a_file_changes(tmp_path, monkeypatch):
    tool = _tool()
    monkeypatch.setattr(tool, "QML", tmp_path)
    source = tmp_path / "Example.qml"
    source.write_text('import QtQuick\nText { text: "First label" }', encoding="utf-8")
    first = tool.qt_scan()
    assert "First label" in {item.text for item in first.items}
    source.write_text('import QtQuick\nText { text: "Second label" }', encoding="utf-8")
    second = tool.qt_scan()
    assert "Second label" in {item.text for item in second.items}
    assert "First label" not in {item.text for item in second.items}
    assert "First label" in {item.text for item in first.items}


def test_qt_scan_parses_each_source_once(tmp_path, monkeypatch):
    tool = _tool()
    monkeypatch.setattr(tool, "QML", tmp_path)
    (tmp_path / "Example.qml").write_text('import QtQuick\nText { text: "Label" }', encoding="utf-8")
    parse = tool.parse_qml
    calls = []

    def observed(source):
        calls.append(source)
        return parse(source)

    monkeypatch.setattr(tool, "parse_qml", observed)
    assert "Label" in {item.text for item in tool.qt_scan().items}
    assert len(calls) == 1


def test_main_reuses_each_platform_scan_for_report_and_hard_rules(tmp_path, monkeypatch):
    tool = _tool()
    calls = {side: 0 for side in ("web", "qt", "native")}

    def scan(side, kind):
        calls[side] += 1
        return kind()

    monkeypatch.setattr(tool, "web_scan", lambda: scan("web", tool.Scan))
    monkeypatch.setattr(tool, "qt_scan", lambda: scan("qt", tool.QtScan))
    monkeypatch.setattr(tool.up, "native_scan", lambda: scan("native", tool.Scan))
    monkeypatch.setattr(tool, "mode_switch_findings", lambda: ({}, []))
    monkeypatch.setattr(tool, "ACTION_CONTRACTS", ())
    document = tmp_path / "parity.md"
    document.write_bytes(tool.render_doc(None).encode("utf-8"))
    monkeypatch.setattr(tool, "DOC", document)
    calls.update(dict.fromkeys(calls, 0))
    assert tool.main(["--check"]) == 0
    assert calls == {"web": 1, "qt": 1, "native": 1}


@pytest.mark.perf
def test_ui_parity_qt_renders_fast():
    tool = _tool()
    start = time.monotonic()
    tool.render_body()
    assert time.monotonic() - start < 30  # wallclock-ok: perf marker, off the normal gate (pytest -m perf)


def test_qml_radius_uses_tokens_only():
    tool = _tool()
    assert tool.qt_scan().radii == [], "bo góc QML ngoài Theme.radiusControl / Cover / Sheet, tròn, 0 - xem docs/UI_PARITY_QT.md mục d"


def test_extracts_qt_text_and_pairs_icons():
    tool = _tool()
    qt = tool.qt_scan()
    pairs = {(p.label, p.icon) for p in qt.pairs}
    assert ("Thư viện", "library") in pairs                       # NavItem: text + icon cùng đối tượng
    assert {("Tạm dừng", "pause"), ("Phát", "play")} <= pairs      # PlayButton: hai nhánh `?:` cùng điều kiện, ghép theo thứ tự
    assert ("Thu nhỏ", "chevron-down") in pairs                    # IconButton: tip bỏ phần "(Esc)"
    assert ("Tới câu đang nghe", "locate") in pairs                # Icon cạnh Text trong một Row
    assert ("Về Thư viện", "arrow-left") in pairs                  # ScreenHeader { backLabel } -> IconButton của ScreenHeader
    texts = {i.text for i in qt.items}
    assert {"Chưa có sách", "Số chương", "Tốc độ đọc"} <= texts      # "Chưa có sách": EmptyLibrary của desktop/App.tsx
    assert not any(i.file.endswith("BenchScenario.qml") for i in qt.items)
    assert all(not t.startswith("Ctrl+") for t in texts)


def test_web_side_reads_labels_and_back_button():
    tool = _tool()
    web = tool.web_scan()
    assert any(p.label == "Về Thư viện" and p.icon == "arrow-left" for p in web.pairs)
    assert any(i.file.endswith("listen/labels.ts") and i.text == "Tạm dừng" for i in web.items)
    assert any(i.file.endswith("shared/SettingsNav.tsx") and i.text == "Nâng cao" for i in web.items)
    assert any(i.text == "Hẹn giờ đã tắt tiếng lúc" for i in web.items)   # chữ JSX trong JSX của thuộc tính `idle={...}`


def test_nested_buffering_label_keeps_its_transport_icon():
    tool = _tool()
    pairs = tool.pair_up('playing ? (buffering ? "Đang tải…" : "Tạm dừng (Space)") : "Phát (Space)"',
                         'playing ? "pause" : "play"')
    assert pairs == [("Đang tải…", "pause"), ("Tạm dừng", "pause"), ("Phát", "play")]


@pytest.mark.parametrize("kind", ["Icon", "StateIcon"])
def test_shared_state_icons_keep_their_buffering_and_transport_pairs(tmp_path, kind):
    tool = _tool()
    qml = tmp_path / "Transport.qml"
    qml.write_text('import QtQuick\nInteractive { tip: buffering ? "Đang đệm" : playing ? "Tạm dừng" : "Phát"; '
                   + kind + ' { name: buffering ? "play" : playing ? "pause" : "play" } }', encoding="utf-8")
    scan = tool.QtScan()
    tool.qml_scan_file(qml, scan)
    assert {(pair.label, pair.icon) for pair in scan.pairs} == {
        ("Đang đệm", "play"), ("Tạm dừng", "pause"), ("Phát", "play")}


def test_tray_and_mini_shared_labels_are_detected():
    tool = _tool()
    texts = {item.text for item in tool.qt_scan().items}
    assert {"Mở ABook", "Mở rộng", "Phát", "Tạm dừng", "Lùi {} giây", "Tới {} giây",
            "Chương trước", "Chương sau", "Cửa sổ mini", "Thoát ABook", "Ghim trên cùng",
            "Đóng vào khay", "Tự mở mini"} <= texts


def test_detector_catches_each_kind(tmp_path):
    tool = _tool()
    qml = tmp_path / "Probe.qml"
    qml.write_text(
        'import QtQuick\n'
        'Item {\n'
        '    Rectangle { radius: 6 }\n'
        '    Rectangle { radius: Theme.radiusControl - 2 }\n'
        '    Rectangle { radius: height / 2 }\n'
        '    Rectangle { radius: framed ? Theme.radiusSheet : 0 }\n'
        '    Rectangle { radius: big ? Theme.radiusSheet : 5 }\n'
        '    Text { text: "Nghe " + person.name + " nói" }\n'
        '    IconButton { icon: "moon"; tip: "Hẹn giờ  (Ctrl+T)" }\n'
        '    Row {\n'
        '        Icon { name: "check" }\n'
        '        Text { text: qsTr("Đã xong") }\n'
        '    }\n'
        '    property string note: "Hoà giải"\n'
        '    Text { text: state === "busy" ? "Đang mở..." : "Sẵn sàng" }\n'
        '}\n', encoding="utf-8")
    scan = tool.QtScan()
    tool.qml_scan_file(qml, scan)
    assert [r[2] for r in scan.radii] == ["6", "Theme.radiusControl - 2", "big ? Theme.radiusSheet : 5"]
    assert ("Hẹn giờ", "moon") in {(p.label, p.icon) for p in scan.pairs}
    assert ("Đã xong", "check") in {(p.label, p.icon) for p in scan.pairs}
    assert [s[0] for s in scan.spaced] == ["Hẹn giờ  (Ctrl+T)"]
    assert ("Hẹn giờ", "Ctrl+T") in {(s[0], s[1]) for s in scan.shortcuts}
    texts = {i.text for i in scan.items}
    assert {"Hoà giải", "Đang mở...", "Sẵn sàng", "Đã xong", "Nghe {} nói"} <= texts and "busy" not in texts
    assert "Nghe " not in texts and " nói" not in texts
    js = tmp_path / "ProbeLogic.js"
    js.write_text('function label(p) { return "Bỏ gộp " + p.from + " vào " + p.into }\nvar KEY = "cast"\n', encoding="utf-8")
    scan = tool.QtScan()
    tool.js_scan_file(js, scan)
    assert [i.text for i in scan.items] == ["Bỏ gộp {} vào {}"]
    assert tool.template_hit("Lùi 15 giây", ["Lùi {} giây"]) and not tool.template_hit("Lùi 15 giây", ["Tới {} giây"])


def test_mode_switch_labels_agree_on_all_three_platforms():
    tool = _tool()
    found, problems = tool.mode_switch_findings()
    assert problems == [], problems
    assert found["Android"] == found["Web"] == [["Nghe"], ["Đọc theo"]]
    assert found["Qt"][0] == ["Nghe"] and "Đọc theo" in found["Qt"][1]   # ô 2 của Qt đổi sang "Chương" khi sách chưa có mốc thời gian


def test_reviewed_actions_reject_changed_word_icon_or_missing_control():
    tool = _tool()
    web, qt, native = tool.web_scan(), tool.qt_scan(), tool.up.native_scan()
    assert tool.action_findings(web, qt, native) == []
    altered = tool.QtScan(items=[replace(i, text="Tạo và nghe từ đầu") if i.file.endswith("RecordLogic.js") and i.text == "Tạo và nghe" else i for i in qt.items], pairs=qt.pairs)
    assert any("record-create" in problem for problem in tool.action_findings(web, altered, native))
    altered = tool.QtScan(items=qt.items, pairs=[replace(p, icon="x") if p.file.endswith("NowPlaying.qml") and p.label == "Cửa sổ mini" else p for p in qt.pairs])
    assert any("mini-enter" in problem for problem in tool.action_findings(web, altered, native))
    absent = tool.up.Scan(items=[i for i in native.items if not (i.file.endswith("ListenExtras.kt") and i.text == "Chuyển")], pairs=native.pairs)
    assert any("record-move" in problem for problem in tool.action_findings(web, qt, absent))


def test_mode_switch_rule_goes_red_when_one_platform_changes_a_word():
    """Kiểm lực: chính lỗi "Bìa" -> "Nghe" của Qt (các mục a-c không bắt được) và cùng lỗi ở hai nền kia phải thành vấn đề."""
    tool = _tool()
    qt, android, web = (tool.up.expand(path.read_bytes().decode("utf-8"), language) for path, language in zip((tool.QT_PLAYER, tool.ANDROID_PLAYER, tool.WEB_PLAYER), ("qml", "kt", "ts")))
    assert 'labels: ["Nghe",' in qt and 'listOf("Nghe", "Đọc theo")' in android and '["Nghe", false]' in web
    assert tool.mode_switch_findings()[1] == []
    qt_bad = tool.mode_switch_findings(qt_src=qt.replace('labels: ["Nghe",', 'labels: ["Bìa",'))[1]
    assert qt_bad and "Bìa" in qt_bad[0]
    android_bad = tool.mode_switch_findings(android_src=android.replace('listOf("Nghe", "Đọc theo")', 'listOf("Nghe", "Đọc chữ")'))[1]
    assert android_bad and "Đọc chữ" in android_bad[0]
    web_bad = tool.mode_switch_findings(web_src=web.replace('["Đọc theo", true]', '["Theo chữ", true]'))[1]
    assert web_bad
    # Bộ đọc không tìm thấy công tắc (đổi tên hàm) cũng là đỏ, không phải im lặng.
    assert tool.mode_switch_findings(web_src=web.replace("function PlayerModeSwitch", "function ModeSwitchRenamed"))[1]
