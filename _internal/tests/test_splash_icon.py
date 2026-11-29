"""The bare cream book-speaker glyph uses the icon background in every startup theme."""
import math
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "mobile" / "android" / "app" / "src" / "main" / "res"
SPLASHES = {"light": RES / "drawable" / "splash_icon.xml", "night": RES / "drawable-night" / "splash_icon.xml"}
FOREST = ("#1f4c3c", "#0e2a21")
DESIGN = ROOT / "docs" / "DESIGN.md"
MIN_CONTRAST = 3.0
BRAND = json.loads((ROOT / "ui_design/tokens.json").read_text(encoding="utf-8"))["brand"]


def _make_icons():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import make_icons
    finally:
        sys.path.pop(0)
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    return make_icons


def _design_bg():
    return {"light": BRAND["iconBackground"], "night": BRAND["iconBackground"]}


def _app_bg(folder):
    text = (RES / folder / "colors.xml").read_text(encoding="utf-8")
    return re.search(r'<color name="app_bg">(#[0-9a-fA-F]{6})</color>', text).group(1).lower()


def _luminance(hex_colour):
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def _over(colour, alpha, under):
    return "#" + "".join(f"{round(int(colour[i:i + 2], 16) * alpha + int(under[i:i + 2], 16) * (1 - alpha)):02x}"
                         for i in (1, 3, 5))


def _contrast(a, b):
    lo, hi = sorted((_luminance(a), _luminance(b)))
    return (hi + 0.05) / (lo + 0.05)


def splash_inks(make_icons, *, night, bg):
    """{(vai, màu đã trộn alpha, tỉ lệ tương phản với nền)} của từng nét / mặt trong hình màn chờ, trừ bìa cam (Lead giữ nguyên).

    Gân trang nằm TRÊN giấy nên trộn alpha trên giấy. Ở bản tối gân là chi tiết bên trong giấy kem - mặt chạm nền là giấy, nên đo
    giấy; ở bản sáng giấy kem gần trùng nền, mặt chạm nền là viền xanh rừng, nên đo viền.
    """
    cover = {make_icons.TERRACOTTA.lower(), make_icons.TERRACOTTA_LIGHT.lower()}
    papers = {make_icons.PAPER.lower(), make_icons.PAPER_SHADE.lower()}
    inks = set()
    for node in ET.fromstring(make_icons._svg(make_icons.splash_body(night=night))).iter():
        alpha = float(node.get("opacity", "1"))
        stroke, fill = (node.get("stroke") or "").lower(), (node.get("fill") or "").lower()
        if stroke and stroke not in cover:
            if fill in papers:
                role, under = "viền giấy", bg
            elif fill == "none":
                role, under = "sóng", bg
            else:
                role, under = "gân giấy", make_icons.PAPER.lower()
            if not (night and role == "gân giấy"):
                inks.add((role, _over(stroke, alpha, under)))
        if fill in papers and night:
            inks.add(("giấy", _over(fill, alpha, bg)))
    return sorted((role, colour, round(_contrast(colour, bg), 2)) for role, colour in inks)


@pytest.mark.parametrize("theme", ["light", "night"])
def test_splash_drawable_has_no_background_disc(theme):
    text = SPLASHES[theme].read_text(encoding="utf-8").lower()
    assert "<gradient" not in text and "aapt:attr" not in text, "màn chờ lại có nền gradient"
    assert FOREST[1] not in text, "màn chờ dùng màu đáy nền icon app"
    # Không path nào là hình tròn phủ cả khung (vòng nền cũ: M0,512A512,512 ...), không mặt nào tô bằng màu nền icon app.
    assert not re.search(r'pathdata="m0,512a512,512', text)
    assert f'fillcolor="{FOREST[0]}"' not in text


def test_splash_keeps_identical_cream_glyph_in_both_themes():
    night = SPLASHES["night"].read_text(encoding="utf-8").lower()
    light = SPLASHES["light"].read_text(encoding="utf-8").lower()
    assert night == light
    assert FOREST[0] not in night and BRAND["iconInk"] in night
    assert "#e0764f" in night and "#f3a383" in night


def test_splash_theme_uses_icon_background_in_both_modes():
    styles = (RES / "values/styles.xml").read_text(encoding="utf-8")
    launch = styles[styles.index('<style name="AppTheme.NoActionBarLaunch"'):]
    assert '<item name="windowSplashScreenAnimatedIcon">@drawable/splash_icon</item>' in launch
    for name in ("windowSplashScreenBackground", "windowSplashScreenIconBackgroundColor", "android:windowBackground",
                 "android:statusBarColor", "android:navigationBarColor"):
        assert f'<item name="{name}">@color/icon_background</item>' in launch
    assert '@style/AppTheme.Startup' in launch
    assert '<style name="AppTheme.Startup" parent="AppTheme">' in styles
    night = (RES / "values-night/styles.xml").read_text(encoding="utf-8")
    assert "windowSplashScreen" not in night and "icon_background" not in night
    assert not list(RES.glob('values-night/*brand*'))


@pytest.mark.parametrize("theme", ["light", "night"])
def test_splash_drawable_is_what_make_icons_writes(theme):
    make_icons = _make_icons()
    assert SPLASHES[theme].read_text(encoding="utf-8") == make_icons.splash_icon(night=theme == "night")


@pytest.mark.parametrize("theme", ["light", "night"])
def test_splash_glyph_fits_the_160dp_safe_circle_and_fills_it(theme):
    make_icons = _make_icons()
    size = 1024
    image = make_icons.rasterize(make_icons._svg(make_icons.splash_body(night=theme == "night")), size)
    alpha = image.getchannel("A").load()
    centre = size / 2
    reach = max(math.hypot(x + 0.5 - centre, y + 0.5 - centre)
                for y in range(size) for x in range(size) if alpha[x, y] > 8)
    safe = size / 2 * make_icons.SPLASH_LOGO_DP / make_icons.SPLASH_FRAME_DP
    assert reach <= safe, f"hình bị Android cắt: mực tới {reach:.0f}, vòng an toàn {safe:.0f}"
    assert reach >= 0.88 * safe, f"hình quá nhỏ trong vòng an toàn: {reach:.0f} / {safe:.0f}"
    # Góc khung trong suốt: nền là app_bg của theme, không phải ô màu riêng.
    assert alpha[0, 0] == alpha[size - 1, size - 1] == 0
    assert alpha[int(centre), int(centre * 0.2)] == 0


@pytest.mark.parametrize("theme", ["light", "night"])
def test_splash_ink_contrasts_with_its_theme_background(theme):
    make_icons = _make_icons()
    bg = _design_bg()[theme]
    inks = splash_inks(make_icons, night=True, bg=bg)
    roles = {role for role, _, _ in inks}
    assert roles == {"sóng", "giấy"}, inks
    weak = [ink for ink in inks if ink[2] < MIN_CONTRAST]
    assert weak == [], f"nét màn chờ {theme} mờ trên nền {bg}: {weak}"


@pytest.mark.parametrize("name", ["ic_launcher_background.xml"])
def test_launcher_icon_still_has_its_background(name):
    text = (RES / "drawable" / name).read_text(encoding="utf-8").lower()
    assert '@color/icon_background"' in text and '@color/icon_background_bottom"' in text
    colors = (RES / 'values/brand.generated.xml').read_text(encoding='utf-8')
    assert BRAND['iconBackground'] in colors and BRAND['iconBackgroundBottom'] in colors
    assert '@color/icon_background</color>' in (RES / 'values/ic_launcher_background.xml').read_text(encoding='utf-8')
    svg = (ROOT / 'abook/assets/icon/app.svg').read_text(encoding='utf-8').lower()
    assert BRAND['iconBackground'] in svg and BRAND['iconBackgroundBottom'] in svg


def test_desktop_and_web_loading_screens_show_no_background_icon():
    """Trang chờ của vỏ máy tính (shell/loading) và trang web lúc tải chưa vẽ icon app có nền; nếu sau này thêm logo thì dùng
    hình trần (abook/assets/icon/glyph.svg), không dùng icon app / launcher."""
    boxed = re.compile(r"app\.(ico|png|svg)|app_small\.svg|icon-(192|512)\.png|apple-touch-icon|#1f4c3c|#0e2a21", re.I)
    pages = [ROOT / "shell" / "loading" / "index.html", ROOT / "ui" / "index.html"]
    hits = []
    for page in pages:
        text = page.read_text(encoding="utf-8")
        body = text[text.lower().index("<body"):]  # <head> giữ favicon / icon cài lên màn hình chính - những icon đó cần nền
        hits += [f"{page.relative_to(ROOT).as_posix()}: {m.group(0)}" for m in boxed.finditer(body)]
    assert hits == [], f"màn chờ dùng icon có nền: {hits}"


def test_design_describes_theme_independent_startup_branding():
    text = DESIGN.read_text(encoding="utf-8")
    assert 'brand.iconBackground' in text and 'independent of the UI theme' in text
    assert 'AppNightMode' in text and 'no background disc' in text


def test_installed_web_app_splash_is_the_bare_glyph_on_the_app_background():
    """Soát tapthru5 S3: Chrome trên Android dựng màn chờ của trang web đã cài từ manifest (background_color + icon "any"). Nền là
    --bg sáng của app (không phải #0e1115), icon "any" là hình trần nền trong suốt; "maskable" (launcher tự cắt) giữ ô xanh rừng."""
    import json
    from abook.webui import remote_studio
    make_icons = _make_icons()
    public = ROOT / "ui" / "public"
    manifest = json.loads((public / "manifest.webmanifest").read_text(encoding="utf-8"))
    bg = _design_bg()["light"]
    assert manifest["background_color"].lower() == bg and manifest["theme_color"].lower() == bg
    by_purpose = {}
    for icon in manifest["icons"]:
        by_purpose.setdefault(icon["purpose"], []).append(icon["src"])
    assert sorted(by_purpose["any"]) == sorted(name for name, _ in make_icons.WEB_GLYPHS)
    assert sorted(by_purpose["maskable"]) == ["icon-192.png", "icon-512.png"]
    for icon in manifest["icons"]:  # trình duyệt chưa ghép vẫn tải được mọi icon của manifest
        assert "/" + icon["src"] in remote_studio.PUBLIC_STATIC
    from PIL import Image, ImageChops
    for name, size in make_icons.WEB_GLYPHS:
        image = Image.open(public / name)
        assert image.size == (size, size) and image.mode == "RGBA"
        alpha = image.getchannel("A")
        assert alpha.getpixel((0, 0)) == alpha.getpixel((size - 1, size - 1)) == 0, "icon màn chờ web có nền"
        expected = make_icons.rasterize(make_icons.web_glyph(), size)
        assert ImageChops.difference(image, expected).getbbox() is None, f"{name} không phải bản make_icons.py ghi"
        # Không ô xanh rừng: pixel đục ở góc ô nội dung không có
        assert alpha.getpixel((size // 10, size // 10)) == 0
    for name in ("icon-192.png", "icon-512.png"):
        image = Image.open(public / name).convert("RGB")
        assert image.getpixel((0, 0)) != (0, 0, 0) and image.getpixel((2, 2))[1] > image.getpixel((2, 2))[0], "icon maskable mất ô xanh rừng"
    assert "on_light" not in make_icons.web_glyph() and make_icons._placed(make_icons.glyph(), 512 * make_icons.WEB_GLYPH_FILL / make_icons.GLYPH_REACH) in make_icons.web_glyph()
