"""Generate qml/Theme.qml from the shared ui_design/tokens.json.

Colors, type scale, spacing, radius, widths, motion, easing, reading surfaces and
cover palettes use the same values as Compose and web. DESIGN.md supplies the
checked specification and desktop-only component measurements.

--check compares the generated file without writing it. The common prepare_ui.py
entry validates the shared JSON against DESIGN.md before calling this generator.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                      # _internal/desktop_qt
INTERNAL = ROOT.parent                  # _internal
DESIGN = INTERNAL / "docs" / "DESIGN.md"
MOTION_TS = INTERNAL / "ui" / "src" / "shared" / "motion.ts"
COVER_TS = INTERNAL / "ui" / "src" / "shared" / "cover.ts"
STYLES_CSS = INTERNAL / "ui" / "src" / "styles.css"
OUT = ROOT / "qml" / "Theme.qml"
NATIVE_TOKENS = INTERNAL / "scripts" / "gen_native_tokens.py"

# Tên token DESIGN.md -> tên thuộc tính QML (camelCase). Chỉ là đặt tên; giá trị luôn đọc từ DESIGN.md.
COLOR_NAMES = {
    "bg": "bg", "panel": "panel", "bg-sunken": "sunken", "line": "line", "text": "text", "text-2": "text2",
    "text-3": "text3", "fg-3": "faint", "accent": "accent", "accent-ink": "accentInk", "accent-text": "accentText",
    "accent-soft": "accentSoft", "success": "success", "success-ink": "successInk", "danger": "danger", "warning": "warning", "warning-soft": "warningSoft",
    "info-soft": "infoSoft", "focus": "focus",
    "switch-off": "switchOff", "switch-thumb": "switchThumb",
    "hover": "hover", "control-line": "controlLine", "danger-soft": "dangerSoft", "scrim": "scrim",
}
# Cụm mô tả cỡ chữ trong DESIGN.md 5.5 -> tên thuộc tính.
TYPE_NAMES = {
    "phụ chú": "caption", "thân phụ": "bodySmall", "thân": "body", "tiêu đề mục": "section",
    "tiêu đề màn điện thoại": "titlePhone", "tiêu đề màn máy tính": "titleDesktop", "chữ đọc theo": "reading",
}
EASE_NAMES = {"standard": "Standard", "decelerate": "Decelerate", "accelerate": "Accelerate", "emphasized": "Emphasized"}
MOTION_NAMES = {"fast": "Fast", "fastOut": "FastOut", "medium": "Medium", "mediumOut": "MediumOut", "slow": "Slow", "slowOut": "SlowOut"}


def width_classes(design: str) -> list[tuple[str, int]]:
    """Bảng "Khổ cửa sổ" của DESIGN.md 5.5 - cùng một bộ đọc với Tokens.kt và widthClass.generated.ts (scripts/gen_native_tokens.py)."""
    spec = importlib.util.spec_from_file_location("gen_native_tokens", NATIVE_TOKENS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.width_classes(design)


class Missing(SystemExit):
    def __init__(self, what: str) -> None:
        super().__init__(f"gen_theme: không tìm thấy {what} - DESIGN.md / motion.ts / cover.ts đổi dạng? Sửa gen_theme.py cho khớp.")


def section(text: str, start: str, end: str) -> str:
    i = text.find(start)
    if i < 0:
        raise Missing(f"mục '{start}'")
    j = text.find(end, i + len(start))
    return text[i:j if j > 0 else len(text)]


WEB_ONLY_COLORS = ("select-chevron", "shadow", "shadow-lg")  # same list as scripts/gen_native_tokens.py: CSS image + box-shadows


def resolve(theme: dict[str, str], name: str) -> str:
    value = theme[name].strip()
    while value.startswith("var(--"):
        value = theme[value[6:-1]].strip()
    return value


def to_qt_color(value: str) -> str:
    value = value.strip()
    if value == "transparent":
        return "#00000000"
    if value.startswith("#"):
        return value.lower()
    m = re.fullmatch(r"rgb\(\s*(\d+)\s+(\d+)\s+(\d+)\s*/\s*([\d.]+)\s*\)", value)
    if not m:
        raise Missing(f"màu hiểu được ('{value}')")
    r, g, b, a = int(m[1]), int(m[2]), int(m[3]), float(m[4])
    return f"#{round(a * 255):02x}{r:02x}{g:02x}{b:02x}"  # Qt: #AARRGGBB


def colors(design: str) -> dict[str, tuple[str, str]]:
    block = section(design, "### 5.1", "### 5.2")
    found: dict[str, tuple[str, str]] = {}
    for line in block.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4 or not cells[0].startswith("`--"):
            continue
        names = re.findall(r"`--([a-z0-9-]+)`", cells[0].split("(")[0])
        light, dark = cells[1], cells[2]
        if len(names) > 1:
            lights, darks = [v.strip() for v in light.split(" / ")], [v.strip() for v in dark.split(" / ")]
        else:
            lights, darks = [light], [dark]
        if not (len(names) == len(lights) == len(darks)):
            raise Missing(f"đủ giá trị cho hàng {names}")
        for n, lv, dv in zip(names, lights, darks):
            found[n] = (to_qt_color(lv), to_qt_color(dv))
    for n in COLOR_NAMES:
        if n not in found:
            raise Missing(f"token màu --{n}")
    return found


def scale(design: str) -> dict:
    block = section(design, "### 5.5", "## 6.")
    out: dict = {}
    m = re.search(r"\*\*Khoảng cách\*\*:\s*([\d ·]+?)\s*px", block)
    if not m:
        raise Missing("dòng Khoảng cách")
    out["space"] = [int(x) for x in re.findall(r"\d+", m[1])]
    m = re.search(r"Lề màn: điện thoại (\d+), máy tính (\d+)\.\s+Giữa các phần của một màn:\s+(\d+)\s+\(điện thoại\)\s+/\s+(\d+)\s+\(máy tính\)", block)
    if not m:
        raise Missing("dòng Lề màn / Giữa các phần")
    out["marginDesktop"], out["sectionGapDesktop"] = int(m[2]), int(m[4])
    m = re.search(r"\*\*Chữ\*\* \(([^)]+)\):\s*(.+?)\.\s+Đậm:\s*([\d /]+?)\s+-", block, re.S)
    if not m:
        raise Missing("dòng Chữ")
    out["family"] = m[1].strip()
    out["weights"] = [int(x) for x in re.findall(r"\d+", m[3])]
    sizes: dict[str, tuple[int, float | None]] = {}
    for item in re.sub(r"\s+", " ", m[2]).split(" · "):
        mm = re.fullmatch(r"\s*(\d+)(?:/([\d.]+))?\s+(.+?)\s*", item)
        if not mm:
            raise Missing(f"cỡ chữ ('{item}')")
        name = TYPE_NAMES.get(mm[3])
        if name is None:
            raise Missing(f"tên cỡ chữ '{mm[3]}' trong TYPE_NAMES")
        sizes[name] = (int(mm[1]), float(mm[2]) if mm[2] else None)
    for name in TYPE_NAMES.values():
        if name not in sizes:
            raise Missing(f"cỡ chữ {name}")
    out["sizes"] = sizes
    m = re.search(r"\*\*Bo góc\*\*:\s*(\d+) điều khiển · (\d+) bìa/ảnh · (\d+) bảng trượt/hộp thoại", block)
    if not m:
        raise Missing("dòng Bo góc")
    out["radii"] = {"control": int(m[1]), "cover": int(m[2]), "sheet": int(m[3])}
    m = re.search(r"(\d+)×\d+ \(máy tính", block)
    if not m:
        raise Missing("vùng chạm máy tính")
    out["hitDesktop"] = int(m[1])
    comps = section(design, "## 6. Thành phần", "## 7.")
    m = re.search(r"nền hổ phách, cao (\d+) / (\d+)", comps)
    if not m:
        raise Missing("chiều cao nút chính")
    out["buttonDesktop"] = int(m[2])
    m = re.search(r"hàng tiêu đề cao (\d+) / (\d+),\s+tiêu đề (\d+)\s+/\s+(\d+)", comps)
    if not m:
        raise Missing("hàng tiêu đề màn")
    out["headerRowDesktop"] = int(m[2])
    m = re.search(r"máy tính tự giãn (\d+)-(\d+) px", comps)
    if not m:
        raise Missing("lưới bìa 160-200")
    out["coverMin"], out["coverMax"] = int(m[1]), int(m[2])
    m = re.search(r"bìa (\d+):(\d+), bo (\d+)", comps)
    if not m:
        raise Missing("tỉ lệ bìa 2:3")
    out["coverRatio"] = int(m[2]) / int(m[1])
    return out


def motion(ts: str) -> tuple[dict[str, int], dict[str, str]]:
    m = re.search(r"export const MOTION = \{(.*?)\}", ts, re.S)
    if not m:
        raise Missing("MOTION")
    ms = {k: int(v) for k, v in re.findall(r"(\w+):\s*(\d+)", m[1])}
    m = re.search(r"export const EASE = \{(.*?)\}", ts, re.S)
    if not m:
        raise Missing("EASE")
    ease = dict(re.findall(r'(\w+):\s*"(cubic-bezier\([^"]+\))"', m[1]))
    for k in MOTION_NAMES:
        if k not in ms:
            raise Missing(f"MOTION.{k}")
    for k in EASE_NAMES:
        if k not in ease:
            raise Missing(f"EASE.{k}")
    return ms, ease


def palettes(ts: str) -> list[tuple[str, str, str]]:
    m = re.search(r"const PALETTES[^=]*=\s*\[(.*?)\n\];", ts, re.S)
    if not m:
        raise Missing("PALETTES")
    rows = re.findall(r'\["(#[0-9a-fA-F]{6})",\s*"(#[0-9a-fA-F]{6})",\s*"(#[0-9a-fA-F]{6})"\]', m[1])
    if not rows:
        raise Missing("hàng PALETTES")
    return [(a.lower(), b.lower(), c.lower()) for a, b, c in rows]


# Mặt đọc: tên trong styles.css -> khoá của Theme.read. `along` / `word`: phần trăm màu nhấn của lớp tô câu / chữ đang đọc.
SURFACES = ("paper", "ivory", "night")
SURFACE_KEYS = {"read-bg": "bg", "read-fg": "fg", "read-fg-2": "fg2", "read-accent-text": "accentText", "read-accent": "accent",
                "read-focus": "focus"}


def surfaces(css: str) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for name in SURFACES:
        m = re.search(r':root\[data-surface="' + name + r'"\]\s*\{(.*?)\}', css, re.S)
        if not m:
            raise Missing(f"mặt đọc '{name}' trong styles.css")
        values = dict(re.findall(r"--([a-z0-9-]+):\s*([^;]+);", m[1]))
        row: dict[str, str] = {}
        for key, qn in SURFACE_KEYS.items():
            if key not in values:
                raise Missing(f"--{key} của mặt đọc '{name}'")
            row[qn] = f'"{to_qt_color(values[key])}"'
        for key, qn in (("read-along", "along"), ("read-along-word", "word")):
            mm = re.fullmatch(r"color-mix\(in oklab, var\(--read-accent\) (\d+)%, transparent\)", values.get(key, "").strip())
            if not mm:
                raise Missing(f"--{key} của mặt đọc '{name}'")
            row[qn] = fmt(int(mm[1]) / 100)
        if values.get("read-scheme", "").strip() not in ("light", "dark"):
            raise Missing(f"--read-scheme của mặt đọc '{name}'")
        row["dark"] = "true" if values["read-scheme"].strip() == "dark" else "false"
        out[name] = row
    return out


def bezier(css: str) -> list[float]:
    nums = [float(x) for x in re.findall(r"[\d.]+", css)]
    if len(nums) != 4:
        raise Missing(f"đường cong '{css}'")
    return nums + [1.0, 1.0]  # Qt BezierSpline: điểm điều khiển 1, 2 rồi điểm cuối (1,1)


def fmt(x: float) -> str:
    return f"{x:g}"


def render() -> str:
    design = DESIGN.read_text(encoding="utf-8")
    data=json.loads((INTERNAL/'ui_design/tokens.json').read_text(encoding='utf-8'))
    col={name:tuple(to_qt_color(data['colors'][theme][name]) for theme in ('light','dark')) for name in COLOR_NAMES}
    sc=scale(design)
    size=data['sizes']
    sc['space']=size['SPACING']
    sc['radii']=dict(zip(('control','cover','sheet'),size['RADIUS']))
    for name,key in [('caption','CAPTION'),('bodySmall','BODY_SMALL'),('body','BODY'),('section','SECTION_TITLE'),('titlePhone','SCREEN_TITLE_PHONE'),('titleDesktop','SCREEN_TITLE_DESKTOP'),('reading','READING')]:
        sc['sizes'][name]=(size[key],size['READING_LEADING'] if key=='READING' else None)
    ms=data['motion']
    ease={name:'cubic-bezier('+', '.join(f'{n:g}' for n in values)+')' for name,values in data['easing'].items()}
    pal=data['coverPalettes']
    surface_css='\n'.join(':root[data-surface="'+name+'"] {\n'+'\n'.join(f'--{k}: {v};' for k,v in values.items())+'\n}' for name,values in data['surfaces'].items())
    surf=surfaces(surface_css)
    L: list[str] = []
    a = L.append
    a("// GENERATED by desktop_qt/tools/gen_theme.py from ui_design/tokens.json; checked against docs/DESIGN.md.")
    a("// Không sửa tay: đổi token ở nguồn rồi chạy lại gen_theme.py (build.bat tự kiểm).")
    a("pragma Singleton")
    a("import QtQuick")
    a("")
    a("QtObject {")
    a(f'    readonly property color iconBackground: "{data["brand"]["iconBackground"]}"')
    a('    // "auto" theo Windows; "light" / "dark" để thử')
    a('    property string mode: "auto"')
    a("    readonly property bool dark: mode === \"dark\" || (mode === \"auto\" && Qt.styleHints.colorScheme === Qt.Dark)")
    a("    // Windows > Trợ năng > Hiệu ứng động tắt: bỏ trượt / bay, giữ mờ <= 120 ms (DESIGN.md 5.2). Main.qml gán từ Platform.")
    a("    property bool reduceMotion: false")
    a("")
    a("    // ---- Khổ cửa sổ: CONTENT width, after the sidebar ----")
    classes = data['widthClasses']
    prop = [f"width{name[0].upper()}{name[1:]}" for name, _ in classes]  # compact không có mốc riêng (bắt đầu từ 0)
    for name, (_, px) in zip(prop[1:], classes[1:]):
        a(f"    readonly property int {name}: {px}")
    ladder = str(len(prop) - 1)
    for i in range(len(prop) - 2, -1, -1):
        ladder = f"w < {prop[i + 1]} ? {i} : {ladder}"
    a(f"    function widthClass(w) {{ return {ladder} }}")
    measure = re.search(r"giữ cả hàng rộng tối đa (\d+) px", design)
    if not measure:
        raise Missing("khổ hàng danh sách")
    a(f"    readonly property int listMeasure: {measure.group(1)}")
    a("    // Bề ngang một danh sách chữ: tối đa listMeasure trên trang tự do; trong cột đã có trần riêng mà mọi hàng chạy hết cột (nội dung Cài đặt khai")
    a("    // `wholeRows: true`) thì chạy hết cột như các hàng quanh nó - không để mép phải lởm chởm (DESIGN.md \"Danh sách chữ\").")
    a("    function listWidth(column, available) { for (let p = column; p; p = p.parent) if (p.wholeRows === true) return available; return Math.min(available, listMeasure) }")
    a("")
    a("    // ---- màu (DESIGN.md 5.1) ----")
    for dm, qn in COLOR_NAMES.items():
        light, dark = col[dm]
        a(f'    readonly property color {qn}: dark ? "{dark}" : "{light}"')
    # Every other colour token of tokens.json (web-only CSS images/shadows aside): same values as the web and Compose.
    themes = {theme: {**data['colors']['light'], **data['colors'][theme]} for theme in ('light', 'dark')}
    for dm in data['colors']['light']:
        if dm in COLOR_NAMES or dm in WEB_ONLY_COLORS:
            continue
        qn = re.sub(r"-([a-z0-9])", lambda m: m.group(1).upper(), dm)
        light, dark = (resolve(themes[t], dm) for t in ('light', 'dark'))
        if re.fullmatch(r"[0-9.]+", light):
            a(f'    readonly property real {qn}: dark ? {dark} : {light}')
        else:
            a(f'    readonly property color {qn}: dark ? "{to_qt_color(dark)}" : "{to_qt_color(light)}"')
    a("")
    a("    // ---- mặt đọc theo (styles.css [data-surface]; Cài đặt › Giao diện › \"Nền đọc\"): \"auto\" = Giấy khi sáng, Đêm khi tối ----")
    a("    // Trong vùng đọc theo, chữ / chữ phụ / màu nhấn / lớp tô câu (along) và chữ (word) theo MẶT ĐỌC, không theo giao diện của app.")
    a('    property string readingSurface: "auto"')
    a("    readonly property var readingSurfaces: ({")
    for i, name in enumerate(SURFACES):
        fields = ", ".join(f"{k}: {v}" for k, v in surf[name].items())
        a(f'        {name}: ({{{fields}}}){"," if i < len(SURFACES) - 1 else ""}')
    a("    })")
    a('    readonly property var read: readingSurfaces[readingSurface] || readingSurfaces[dark ? "night" : "paper"]')
    a("")
    a("    // ---- khoảng cách, bo góc, kích thước (5.5, 6) ----")
    for v in sc["space"]:
        a(f"    readonly property int s{v}: {v}")
    a(f"    readonly property int margin: {sc['marginDesktop']}")
    a(f"    readonly property int sectionGap: {sc['sectionGapDesktop']}")
    a(f"    readonly property int radiusControl: {sc['radii']['control']}")
    a(f"    readonly property int radiusCover: {sc['radii']['cover']}")
    a(f"    readonly property int radiusSheet: {sc['radii']['sheet']}")
    a(f"    readonly property int hit: {sc['hitDesktop']}")
    a(f"    readonly property int buttonHeight: {sc['buttonDesktop']}")
    a(f"    readonly property int headerRow: {sc['headerRowDesktop']}")
    a(f"    readonly property int coverMin: {sc['coverMin']}")
    a(f"    readonly property int coverMax: {sc['coverMax']}")
    a(f"    readonly property real coverRatio: {fmt(sc['coverRatio'])}   // cao / rộng")
    a("")
    a("    // ---- chữ (5.5) ----")
    a(f'    readonly property string family: "{sc["family"]}"')
    w = sc["weights"]
    a(f"    readonly property int weightRegular: {w[0]}")
    a(f"    readonly property int weightMedium: {w[1]}")
    a(f"    readonly property int weightBold: {w[2]}")
    for name, (size, lh) in sc["sizes"].items():
        a(f"    readonly property int size{name[0].upper()}{name[1:]}: {size}")
        if lh is not None:
            a(f"    readonly property real lineHeight{name[0].upper()}{name[1:]}: {fmt(lh)}")
    a("    // Tên một dòng (OneLineFit.qml): thu cỡ tới tỉ lệ này cho vừa một dòng, không vừa thì xuống dòng ở cỡ gốc")
    a(f"    readonly property real oneLineMinScale: {fmt(data['sizes']['ONE_LINE_MIN_SCALE'])}")
    a("")
    a("    // ---- chuyển động (5.2; cùng số với motion.ts) ----")
    for k, v in data["timing"].items():
        qn = "motionReduced" if k == "reducedFadeMs" else k
        a(f"    readonly property {'real' if isinstance(v, float) else 'int'} {qn}: {v}")
    a("    readonly property int skeletonHalf: skeletonPeriodMs / 2")
    for k, qn in MOTION_NAMES.items():
        a(f"    readonly property int motion{qn}: Nav.uiVisible ? {ms[k]} : 0")
    for k, qn in EASE_NAMES.items():
        a(f"    readonly property var ease{qn}: [{', '.join(fmt(x) for x in bezier(ease[k]))}]")
    a("    // Nhấn: thu 0,97 + tối nền 6 % trong 90 ms, thả về trong 120 ms (5.2)")
    a("    readonly property real pressScale: 0.97")
    a("    readonly property real pressShade: 0.06")
    a("    // Thanh tiến độ dưới 2 % không vẽ phần đã tô (DESIGN.md §6 Trạng thái nhỏ; web PROGRESS_FILL_MIN, Android ProgressFill.MIN)")
    a("    readonly property real progressFillMin: 0.02")
    a("")
    a("    // ---- bìa tự sinh khi sách chưa có ảnh (cover.ts PALETTES: từ, đến, mực) ----")
    a("    readonly property var coverPalettes: [")
    for i, (f, t, ink) in enumerate(pal):
        a(f'        ["{f}", "{t}", "{ink}"]{"," if i < len(pal) - 1 else ""}')
    a("    ]")
    a("}")
    return "\n".join(L) + "\n"


def main() -> int:
    text = render()
    if "--check" in sys.argv:
        current = OUT.read_bytes() if OUT.exists() else b""
        if current != text.encode("utf-8"):
            print("Theme.qml cũ so với token. Chạy: python -X utf8 tools/gen_theme.py", file=sys.stderr)
            return 1
        print("Theme.qml khớp token.")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    encoded=text.encode("utf-8")
    if not OUT.exists() or OUT.read_bytes()!=encoded:
        OUT.write_bytes(encoded)
    print(f"đã ghi {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
