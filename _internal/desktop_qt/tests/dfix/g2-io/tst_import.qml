import QtQuick
import QtTest
import ABook
import "../../../qml" as App
import "../../width/VisualReady.js" as VisualReady

Item {
    id: host
    width: 1280; height: 800
    Rectangle { anchors.fill: parent; color: Theme.bg }
    Component { id: addFactory; App.AddBook {} }
    Component { id: checkFactory; App.ImportCheck { width: 320; label: "Include chapter" } }
    TestCase {
        id: test
        name: "G2Import"
        when: windowShown
        function init() {
            DesktopApi.reset(); Api.bind(DesktopApi, Theme); Api.loaded = true; Nav.layers = []
            Platform.reset()
            verify(Platform.keyboardNav, "Run focus probes with the explicit keyboard Platform fixture")
        }
        function cleanup() { Nav.layers = []; Theme.mode = "auto" }
        function make() {
            const p = createTemporaryObject(addFactory, host, {width: host.width, height: host.height})
            verify(p)
            const chapters = [1, 2, 3].map(i => ({index: i, title: "Chapter " + i + " long title ".repeat(10), firstLine: "", words: 300, included: true}))
            DesktopApi.responses = {"/api/listen/import/preview": {status: 200, data: {title: "Book title", sourceFingerprint: "fixture", chapters: chapters, totals: {chapters: 3, words: 900}, notes: [], hasCover: false}}}
            p.begin(["D:/fixture/book.epub"])
            VisualReady.waitForSettledFrame(test, host.Window.window, host, qtVisualReady)
            return p
        }
        function luminance(c) {
            const a = [c.r, c.g, c.b].map(v => v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4))
            return a[0] * 0.2126 + a[1] * 0.7152 + a[2] * 0.0722
        }
        function contrast(a, b) { const x = luminance(a), y = luminance(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05) }
        function test_titleBorderAndNarrowLayout_data() {
            const rows = [], scale = host.Screen.devicePixelRatio
            for (const mode of ["light", "dark"]) {
                for (const size of [[1280,800], [1920,1080], [2560,1440], [760,600]])
                    rows.push({tag: mode + "-" + size[0], mode: mode, w: Math.floor(size[0]/scale), h: Math.floor(size[1]/scale)})
                rows.push({tag: mode + "-small-workarea-budget", mode: mode, w: 853, h: 480})
            }
            return rows
        }
        function test_titleBorderAndNarrowLayout(data) {
            host.width = data.w; host.height = data.h; Theme.mode = data.mode
            const p = make(), field = findChild(p, "importTitle")
            verify(field); findChild(p, "importSelectAll").forceActiveFocus(Qt.TabFocusReason)
            VisualReady.waitForSettledFrame(test, host.Window.window, host, qtVisualReady)
            verify(!field.activeFocus); compare(field.background.border.color, Theme.controlLine)
            const img = qtG2Raster.capture(host.Window.window), dpr = img.width / host.Window.window.width
            if (qtWideShotDir) img.save(qtWideShotDir + "/g2-window-" + data.tag + ".png")
            console.log("G2_FIELD", JSON.stringify({pos: field.mapToItem(host.Window.window.contentItem, 0, 0), size: [field.width, field.height], scroll: [p.scroll.contentY, p.scroll.height], visible: field.visible, shown: p.shown}))
            const at = field.mapToItem(host.Window.window.contentItem, field.width / 2, 0)
            const border = img.pixel(Math.round(at.x * dpr), Math.floor((at.y + field.background.border.width / 2) * dpr))
            const inside = img.pixel(Math.round(at.x * dpr), Math.round((at.y + 4) * dpr))
            console.log("G2_BORDER_STRIP", JSON.stringify([-1,0,1,2,3].map(offset => String(img.pixel(Math.round(at.x * dpr), Math.round(at.y * dpr) + offset)))))
            const ratio = contrast(border, inside)
            console.log("G2_BORDER", JSON.stringify({theme: data.mode, viewport: [data.w, data.h], dpr: dpr, ratio: ratio, border: String(border), inside: String(inside)}))
            verify(ratio >= 3, "Rasterized control border must reach 3:1")
            const all = findChild(p, "importSelectAll"), none = findChild(p, "importSelectNone")
            verify(all.width >= 32 && all.height >= 32); verify(none.width >= 32 && none.height >= 32)
            verify(all.mapToItem(host, 0, 0).x >= 0); verify(all.mapToItem(host, all.width, 0).x <= host.width)
            field.forceActiveFocus(Qt.TabFocusReason)
            VisualReady.waitForSettledFrame(test, host.Window.window, host, qtVisualReady)
            verify(field.activeFocus); compare(field.background.border.color, Theme.focus)
            verify(contrast(field.background.border.color, field.background.color) >= 3)
        }
        function test_selectorEdgesAndKeyboard() {
            host.width = 900; host.height = 800
            const p = make(), none = findChild(p, "importSelectNone"), all = findChild(p, "importSelectAll")
            for (const point of [[2,2], [none.width-2,2], [2,none.height-2], [none.width-2,none.height-2]]) {
                all.clicked(); compare(p.picked.length, 3)
                mouseClick(none, point[0], point[1]); compare(p.picked.length, 0)
            }
            all.forceActiveFocus(Qt.TabFocusReason); keyClick(Qt.Key_Space); compare(p.picked.length, 3)
            none.forceActiveFocus(Qt.TabFocusReason); keyClick(Qt.Key_Return); compare(p.picked.length, 0)
        }
        function test_checkBoxDoesNotDoubleToggle() {
            const p = createTemporaryObject(checkFactory, host)
            let count = 0
            p.toggled.connect(value => { ++count; p.checked = value })
            VisualReady.waitForSettledFrame(test, host.Window.window, host, qtVisualReady)
            mouseClick(p, 2, 7); compare(count, 1); verify(p.checked)
            mouseClick(p, 30, 35); compare(count, 2); verify(!p.checked)
            mouseClick(p, 90, 15); compare(count, 3); verify(p.checked)
        }
    }
}
